"""
微信聊天记录解析器

支持以下导出格式:
1. TXT 纯文本导出 (微信自带 / 留痕 / PyWxDump 等工具导出)
2. HTML 导出 (WeChatExporter / PyWxDump 等工具导出)
3. CSV 导出
"""

import csv
import re
import json
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class Message:
    """一条聊天消息"""
    timestamp: Optional[str]  # 时间戳字符串
    sender: str  # 发送者名称
    content: str  # 消息内容
    msg_type: str = "text"  # text / image / voice / video / link / system

    def to_dict(self):
        return asdict(self)


@dataclass
class ChatRecord:
    """一段完整的聊天记录"""
    friend_name: str  # 好友名称
    my_name: str  # 自己的名称
    messages: list = field(default_factory=list)
    total_messages: int = 0
    friend_messages: int = 0
    my_messages: int = 0

    def summary(self) -> str:
        return (
            f"好友: {self.friend_name}\n"
            f"总消息数: {self.total_messages}\n"
            f"  {self.friend_name} 发送: {self.friend_messages}\n"
            f"  {self.my_name} 发送: {self.my_messages}\n"
        )


class WeChatParser:
    """微信聊天记录解析器"""

    # 常见的 TXT 导出时间戳格式
    TXT_PATTERNS = [
        # "2024-01-15 14:30:25 好友名"  或 "2024-01-15 14:30:25 好友名:"
        re.compile(
            r"^(\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?)\s+(.+?)[:：]?\s*$"
        ),
        # "[2024-01-15 14:30:25] 好友名:"
        re.compile(
            r"^\[(\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?)\]\s+(.+?)[:：]?\s*$"
        ),
        # "好友名 2024/1/15 14:30:25"  (微信 PC 版导出格式)
        re.compile(
            r"^(.+?)\s+(\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?)\s*$"
        ),
    ]

    # 系统消息特征
    SYSTEM_MSG_PATTERNS = [
        re.compile(r".*撤回了一条消息.*"),
        re.compile(r".*加入了群聊.*"),
        re.compile(r".*退出了群聊.*"),
        re.compile(r".*你已添加了.*"),
        re.compile(r".*以上是打招呼的内容.*"),
        re.compile(r"^<msg>.*"),
    ]

    # 非文本消息特征
    NON_TEXT_PATTERNS = {
        "image": [re.compile(r"^\[图片\]$"), re.compile(r"^\[Image\]$")],
        "voice": [re.compile(r"^\[语音\]$"), re.compile(r"^\[Voice\]$")],
        "video": [re.compile(r"^\[视频\]$"), re.compile(r"^\[Video\]$")],
        "sticker": [re.compile(r"^\[表情\]$"), re.compile(r"^\[Sticker\]$"), re.compile(r"^\[动画表情\]$")],
        "link": [re.compile(r"^\[链接\]"), re.compile(r"^\[Link\]")],
        "file": [re.compile(r"^\[文件\]"), re.compile(r"^\[File\]")],
        "location": [re.compile(r"^\[位置\]"), re.compile(r"^\[Location\]")],
        "voip": [re.compile(r"^\[语音通话\]"), re.compile(r"^\[视频通话\]")],
        "red_packet": [re.compile(r"^\[红包\]"), re.compile(r".*收到红包.*")],
        "transfer": [re.compile(r"^\[转账\]")],
    }

    def __init__(self, friend_name: str, my_name: str = "我"):
        self.friend_name = friend_name
        self.my_name = my_name

    def parse(self, file_path: str) -> ChatRecord:
        """自动检测格式并解析聊天记录"""
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix == ".txt":
            return self.parse_txt(path)
        elif suffix in (".html", ".htm"):
            return self.parse_html(path)
        elif suffix == ".csv":
            return self.parse_csv(path)
        elif suffix == ".json":
            return self.parse_json(path)
        else:
            raise ValueError(f"不支持的文件格式: {suffix}，支持 .txt / .html / .csv / .json")

    def parse_txt(self, path: Path) -> ChatRecord:
        """解析 TXT 格式的聊天记录"""
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()

        messages = []
        current_sender = None
        current_time = None
        content_lines = []

        for line in lines:
            # 尝试匹配消息头（时间+发送者）
            matched = False

            for i, pattern in enumerate(self.TXT_PATTERNS):
                m = pattern.match(line)
                if m:
                    # 先保存之前的消息
                    if current_sender and content_lines:
                        msg = self._make_message(current_time, current_sender, "\n".join(content_lines))
                        if msg:
                            messages.append(msg)

                    if i == 2:  # 第三种模式: 名字在前，时间在后
                        current_sender = m.group(1).strip()
                        current_time = m.group(2).strip()
                    else:
                        current_time = m.group(1).strip()
                        current_sender = m.group(2).strip()

                    content_lines = []
                    matched = True
                    break

            if not matched:
                # 当前行是消息内容的一部分
                if current_sender is not None:
                    content_lines.append(line)

        # 保存最后一条消息
        if current_sender and content_lines:
            msg = self._make_message(current_time, current_sender, "\n".join(content_lines))
            if msg:
                messages.append(msg)

        return self._build_record(messages)

    def parse_html(self, path: Path) -> ChatRecord:
        """解析 HTML 格式的聊天记录（支持 WeChatExporter / PyWxDump 风格）"""
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            raise ImportError("请安装 beautifulsoup4: pip install beautifulsoup4 lxml")

        html = path.read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "lxml")
        messages = []

        # 尝试多种常见 HTML 结构

        # 格式1: PyWxDump 风格 - <div class="message">
        for msg_div in soup.select(".message, .msg, .chat-message"):
            sender_el = msg_div.select_one(".sender, .nickname, .name, .msg-sender")
            content_el = msg_div.select_one(".content, .text, .msg-content, .bubble")
            time_el = msg_div.select_one(".time, .timestamp, .msg-time, .date")

            if sender_el and content_el:
                sender = sender_el.get_text(strip=True)
                content = content_el.get_text(strip=True)
                timestamp = time_el.get_text(strip=True) if time_el else None

                msg = self._make_message(timestamp, sender, content)
                if msg:
                    messages.append(msg)

        # 格式2: WeChatExporter 风格 - <tr> 表格行
        if not messages:
            for row in soup.select("tr"):
                cells = row.select("td")
                if len(cells) >= 2:
                    # 通常: 时间 | 发送者 | 内容  或  发送者 | 内容
                    if len(cells) >= 3:
                        timestamp = cells[0].get_text(strip=True)
                        sender = cells[1].get_text(strip=True)
                        content = cells[2].get_text(strip=True)
                    else:
                        timestamp = None
                        sender = cells[0].get_text(strip=True)
                        content = cells[1].get_text(strip=True)

                    msg = self._make_message(timestamp, sender, content)
                    if msg:
                        messages.append(msg)

        return self._build_record(messages)

    def parse_csv(self, path: Path) -> ChatRecord:
        """解析 CSV 格式的聊天记录"""
        messages = []

        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            # 支持多种列名
            field_map = self._detect_csv_fields(reader.fieldnames or [])

            for row in reader:
                sender = row.get(field_map.get("sender", ""), "").strip()
                content = row.get(field_map.get("content", ""), "").strip()
                timestamp = row.get(field_map.get("timestamp", ""), "").strip()

                if sender and content:
                    msg = self._make_message(timestamp, sender, content)
                    if msg:
                        messages.append(msg)

        return self._build_record(messages)

    def parse_json(self, path: Path) -> ChatRecord:
        """解析 JSON 格式的聊天记录"""
        data = json.loads(path.read_text(encoding="utf-8"))
        messages = []

        # 支持数组格式 [{"sender": ..., "content": ...}, ...]
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            # 支持 {"messages": [...]} 格式
            items = data.get("messages", data.get("data", data.get("records", [])))
        else:
            items = []

        for item in items:
            if not isinstance(item, dict):
                continue
            sender = (
                item.get("sender", "")
                or item.get("nickname", "")
                or item.get("talker", "")
                or item.get("from", "")
            )
            content = (
                item.get("content", "")
                or item.get("message", "")
                or item.get("text", "")
                or item.get("msg", "")
            )
            timestamp = (
                item.get("timestamp", "")
                or item.get("time", "")
                or item.get("date", "")
                or item.get("createTime", "")
            )

            if sender and content:
                msg = self._make_message(str(timestamp), str(sender).strip(), str(content).strip())
                if msg:
                    messages.append(msg)

        return self._build_record(messages)

    def _detect_csv_fields(self, fieldnames: list) -> dict:
        """检测 CSV 列名映射"""
        mapping = {}

        sender_names = ["sender", "发送者", "发送人", "昵称", "nickname", "name", "talker", "from"]
        content_names = ["content", "内容", "消息", "message", "text", "msg"]
        time_names = ["timestamp", "time", "时间", "date", "createTime", "send_time"]

        for fn in fieldnames:
            fn_lower = fn.lower().strip()
            if fn_lower in sender_names:
                mapping["sender"] = fn
            elif fn_lower in content_names:
                mapping["content"] = fn
            elif fn_lower in time_names:
                mapping["timestamp"] = fn

        return mapping

    def _make_message(self, timestamp: Optional[str], sender: str, content: str) -> Optional[Message]:
        """创建消息对象，过滤系统消息并检测消息类型"""
        content = content.strip()
        if not content:
            return None

        # 过滤系统消息
        for pattern in self.SYSTEM_MSG_PATTERNS:
            if pattern.match(content):
                return None

        # 检测消息类型
        msg_type = "text"
        for mtype, patterns in self.NON_TEXT_PATTERNS.items():
            for pattern in patterns:
                if pattern.match(content):
                    msg_type = mtype
                    break

        return Message(
            timestamp=timestamp,
            sender=sender,
            content=content,
            msg_type=msg_type,
        )

    def _build_record(self, messages: list) -> ChatRecord:
        """构建聊天记录对象"""
        record = ChatRecord(
            friend_name=self.friend_name,
            my_name=self.my_name,
            messages=messages,
            total_messages=len(messages),
        )

        for msg in messages:
            if self._is_friend(msg.sender):
                record.friend_messages += 1
            else:
                record.my_messages += 1

        return record

    def _is_friend(self, sender: str) -> bool:
        """判断发送者是否是好友（而非自己）"""
        return sender != self.my_name

    def get_friend_text_messages(self, record: ChatRecord) -> list[str]:
        """提取好友的所有纯文本消息"""
        return [
            msg.content
            for msg in record.messages
            if self._is_friend(msg.sender) and msg.msg_type == "text"
        ]

    def get_conversation_pairs(self, record: ChatRecord) -> list[dict]:
        """提取对话对（一问一答），用于分析对话风格"""
        pairs = []
        msgs = record.messages

        for i in range(len(msgs) - 1):
            curr = msgs[i]
            next_msg = msgs[i + 1]

            # 找到 "我说 -> 好友回" 的对话对
            if not self._is_friend(curr.sender) and self._is_friend(next_msg.sender):
                if curr.msg_type == "text" and next_msg.msg_type == "text":
                    pairs.append({
                        "input": curr.content,
                        "response": next_msg.content,
                    })

            # 找到 "好友说 -> 我回" 的对话对
            elif self._is_friend(curr.sender) and not self._is_friend(next_msg.sender):
                if curr.msg_type == "text" and next_msg.msg_type == "text":
                    pairs.append({
                        "input": curr.content,
                        "response": next_msg.content,
                    })

        return pairs
