"""
人格蒸馏分析器

从聊天记录中提取一个人的说话风格、性格特征、口头禅等，
用于构建"赛博永生"的人格画像。
"""

import re
from collections import Counter
from dataclasses import dataclass, field

from .parser import ChatRecord, WeChatParser


@dataclass
class PersonaProfile:
    """人格画像"""
    name: str

    # 基础统计
    total_messages: int = 0
    avg_message_length: float = 0.0
    max_message_length: int = 0

    # 说话风格
    catchphrases: list = field(default_factory=list)  # 口头禅 / 高频短语
    emoji_habits: list = field(default_factory=list)  # 常用表情
    sentence_endings: list = field(default_factory=list)  # 句尾习惯 (哈哈、呢、吧、~)
    punctuation_style: dict = field(default_factory=dict)  # 标点习惯

    # 对话风格
    avg_response_length: float = 0.0  # 平均回复长度
    question_ratio: float = 0.0  # 提问比例
    exclamation_ratio: float = 0.0  # 感叹句比例
    emoji_ratio: float = 0.0  # 使用表情的比例

    # 话题偏好
    frequent_topics: list = field(default_factory=list)  # 高频话题词

    # 典型对话样例
    typical_responses: list = field(default_factory=list)  # 典型回复样例
    typical_conversations: list = field(default_factory=list)  # 典型对话对

    # 性格特征标签
    personality_tags: list = field(default_factory=list)

    def to_summary(self) -> str:
        """生成人格画像摘要"""
        lines = [
            f"===== 「{self.name}」人格画像 =====",
            "",
            f"消息总数: {self.total_messages}",
            f"平均消息长度: {self.avg_message_length:.1f} 字",
            "",
        ]

        if self.personality_tags:
            lines.append(f"性格标签: {', '.join(self.personality_tags)}")
            lines.append("")

        if self.catchphrases:
            lines.append("口头禅 / 高频用语:")
            for phrase, count in self.catchphrases[:15]:
                lines.append(f"  「{phrase}」 × {count}")
            lines.append("")

        if self.sentence_endings:
            lines.append("句尾习惯:")
            for ending, count in self.sentence_endings[:10]:
                lines.append(f"  「{ending}」 × {count}")
            lines.append("")

        if self.emoji_habits:
            lines.append("常用表情 / 颜文字:")
            for emoji, count in self.emoji_habits[:10]:
                lines.append(f"  {emoji} × {count}")
            lines.append("")

        if self.frequent_topics:
            lines.append("高频话题词:")
            for word, count in self.frequent_topics[:20]:
                lines.append(f"  {word} × {count}")
            lines.append("")

        if self.punctuation_style:
            lines.append("标点使用习惯:")
            for p, ratio in sorted(self.punctuation_style.items(), key=lambda x: -x[1]):
                if ratio > 0.01:
                    lines.append(f"  {p}: {ratio:.1%}")
            lines.append("")

        lines.append(f"提问比例: {self.question_ratio:.1%}")
        lines.append(f"感叹句比例: {self.exclamation_ratio:.1%}")
        lines.append(f"表情使用比例: {self.emoji_ratio:.1%}")

        return "\n".join(lines)


class PersonaAnalyzer:
    """人格蒸馏分析器"""

    # 中文停用词（简化版）
    STOP_WORDS = {
        "的", "了", "在", "是", "我", "你", "他", "她", "它", "们",
        "这", "那", "有", "和", "与", "就", "不", "也", "都", "要",
        "会", "可以", "没有", "什么", "怎么", "吗", "呢", "吧", "啊",
        "哦", "嗯", "好", "对", "说", "去", "到", "看", "来", "得",
        "着", "过", "把", "被", "从", "让", "给", "向", "很", "太",
        "还", "又", "再", "已经", "一个", "一下", "上", "下", "里",
        "中", "大", "小", "多", "少", "个", "些", "为", "但", "而",
        "如果", "因为", "所以", "可能", "应该", "一", "不是", "没",
        "能", "想", "知道", "觉得", "时候",
    }

    # 句尾词
    ENDING_PATTERNS = [
        re.compile(r"(哈哈哈+)$"),
        re.compile(r"(嘿嘿嘿*)$"),
        re.compile(r"(呜呜呜*)$"),
        re.compile(r"(233+)$"),
        re.compile(r"(666+)$"),
        re.compile(r"(hhh+)$", re.IGNORECASE),
        re.compile(r"(haha+)$", re.IGNORECASE),
        re.compile(r"(lol+)$", re.IGNORECASE),
        re.compile(r"([~～]+)$"),
        re.compile(r"([。！？…]+)$"),
        re.compile(r"(呢)$"),
        re.compile(r"(吧)$"),
        re.compile(r"(啊+)$"),
        re.compile(r"(哦+)$"),
        re.compile(r"(嗯+)$"),
        re.compile(r"(呀)$"),
        re.compile(r"(哇+)$"),
        re.compile(r"(噢+)$"),
        re.compile(r"(耶+)$"),
        re.compile(r"(叭)$"),
        re.compile(r"(鸭)$"),
        re.compile(r"(捏)$"),
        re.compile(r"(嘛)$"),
        re.compile(r"(啦+)$"),
        re.compile(r"(咯)$"),
    ]

    # emoji / 颜文字模式
    EMOJI_PATTERN = re.compile(
        r"[\U0001F600-\U0001F64F"  # emoticons
        r"\U0001F300-\U0001F5FF"  # symbols & pictographs
        r"\U0001F680-\U0001F6FF"  # transport & map
        r"\U0001F1E0-\U0001F1FF"  # flags
        r"\U00002702-\U000027B0"
        r"\U0001f900-\U0001f9FF"
        r"\U0001FA00-\U0001FA6F"
        r"\U0001FA70-\U0001FAFF"
        r"\U00002600-\U000026FF"
        r"]+",
        re.UNICODE,
    )

    KAOMOJI_PATTERN = re.compile(
        r"[（(][^()（）]{1,10}[）)]"  # (╥_╥) 风格
        r"|[>＞<＜][_-][>＞<＜]"
        r"|[TQO][_-][TQO]"
        r"|orz|OTZ|ORZ"
        r"|\^_\^|\^-\^"
        r"|:-[)(/\\|]"
        r"|XD|xD|QAQ|QwQ|OwO|UwU|TAT|TvT",
        re.IGNORECASE,
    )

    def __init__(self):
        pass

    def analyze(self, record: ChatRecord) -> PersonaProfile:
        """分析聊天记录，提取人格画像"""
        parser = WeChatParser(record.friend_name, record.my_name)
        friend_texts = parser.get_friend_text_messages(record)
        conversation_pairs = parser.get_conversation_pairs(record)

        profile = PersonaProfile(name=record.friend_name)
        profile.total_messages = record.friend_messages

        if not friend_texts:
            return profile

        # 基础统计
        lengths = [len(t) for t in friend_texts]
        profile.avg_message_length = sum(lengths) / len(lengths)
        profile.max_message_length = max(lengths)

        # 分析说话风格
        profile.catchphrases = self._extract_catchphrases(friend_texts)
        profile.emoji_habits = self._extract_emoji_habits(friend_texts)
        profile.sentence_endings = self._extract_sentence_endings(friend_texts)
        profile.punctuation_style = self._analyze_punctuation(friend_texts)

        # 对话风格统计
        question_count = sum(1 for t in friend_texts if self._is_question(t))
        exclamation_count = sum(1 for t in friend_texts if self._is_exclamation(t))
        emoji_count = sum(1 for t in friend_texts if self._has_emoji(t))

        profile.question_ratio = question_count / len(friend_texts)
        profile.exclamation_ratio = exclamation_count / len(friend_texts)
        profile.emoji_ratio = emoji_count / len(friend_texts)

        # 话题分析
        profile.frequent_topics = self._extract_topics(friend_texts)

        # 提取典型回复
        profile.typical_responses = self._extract_typical_responses(friend_texts)

        # 提取典型对话对
        friend_pairs = [p for p in conversation_pairs if True]  # 包含双向对话
        profile.typical_conversations = self._select_typical_conversations(friend_pairs)

        # 性格标签推断
        profile.personality_tags = self._infer_personality(profile, friend_texts)

        return profile

    def _extract_catchphrases(self, texts: list[str]) -> list[tuple[str, int]]:
        """提取口头禅和高频短语"""
        # 提取2-6字的短语片段
        phrase_counter = Counter()

        for text in texts:
            text = text.strip()
            # 短消息本身就是口头禅候选
            if 1 <= len(text) <= 8:
                cleaned = re.sub(r"[，。！？、；：""''（）\[\]【】\s]", "", text)
                if cleaned and cleaned not in self.STOP_WORDS:
                    phrase_counter[cleaned] += 1

            # 提取重复出现的短片段
            for length in range(2, 7):
                for i in range(len(text) - length + 1):
                    phrase = text[i : i + length]
                    # 过滤纯标点或停用词
                    if re.match(r"^[\w\u4e00-\u9fff]+$", phrase):
                        if phrase not in self.STOP_WORDS and len(phrase) >= 2:
                            phrase_counter[phrase] += 1

        # 过滤：至少出现3次，且去掉子串重复
        filtered = {p: c for p, c in phrase_counter.items() if c >= 3}
        result = sorted(filtered.items(), key=lambda x: (-x[1], -len(x[0])))

        # 去除被更长短语包含的子串（如果频次相近）
        final = []
        seen = set()
        for phrase, count in result:
            is_sub = False
            for existing, _ in final:
                if phrase in existing and phrase != existing:
                    is_sub = True
                    break
            if not is_sub:
                final.append((phrase, count))
                seen.add(phrase)
            if len(final) >= 20:
                break

        return final

    def _extract_emoji_habits(self, texts: list[str]) -> list[tuple[str, int]]:
        """提取常用表情和颜文字"""
        emoji_counter = Counter()

        for text in texts:
            # Unicode emoji
            for match in self.EMOJI_PATTERN.finditer(text):
                emoji_counter[match.group()] += 1

            # 颜文字
            for match in self.KAOMOJI_PATTERN.finditer(text):
                emoji_counter[match.group()] += 1

            # 微信表情标签 [xxx]
            for match in re.finditer(r"\[[\u4e00-\u9fff\w]+\]", text):
                tag = match.group()
                # 排除已知的非文本消息标记
                if tag not in {"[图片]", "[语音]", "[视频]", "[链接]", "[文件]", "[位置]", "[红包]", "[转账]"}:
                    emoji_counter[tag] += 1

        return emoji_counter.most_common(15)

    def _extract_sentence_endings(self, texts: list[str]) -> list[tuple[str, int]]:
        """提取句尾习惯"""
        ending_counter = Counter()

        for text in texts:
            text = text.strip()
            if not text:
                continue
            for pattern in self.ENDING_PATTERNS:
                m = pattern.search(text)
                if m:
                    ending = m.group(1)
                    # 归一化（哈哈哈 -> 哈哈哈）
                    if len(ending) > 3 and len(set(ending)) == 1:
                        ending = ending[:3] + "+"
                    ending_counter[ending] += 1

        return ending_counter.most_common(15)

    def _analyze_punctuation(self, texts: list[str]) -> dict[str, float]:
        """分析标点使用习惯"""
        punct_counter = Counter()
        total = len(texts)
        if total == 0:
            return {}

        for text in texts:
            # 连续标点
            if "..." in text or "…" in text:
                punct_counter["省略号(…)"] += 1
            if "！！" in text or "!!" in text:
                punct_counter["连续感叹号(!!)"] += 1
            if "？？" in text or "??" in text:
                punct_counter["连续问号(??)"] += 1
            if "～" in text or "~" in text:
                punct_counter["波浪号(~)"] += 1

            # 末尾标点
            if text.endswith(("。", ".")):
                punct_counter["句号结尾"] += 1
            elif text.endswith(("！", "!")):
                punct_counter["感叹号结尾"] += 1
            elif text.endswith(("？", "?")):
                punct_counter["问号结尾"] += 1
            elif not re.search(r"[。！？!?.，,]$", text):
                punct_counter["无标点结尾"] += 1

        return {k: v / total for k, v in punct_counter.items()}

    def _is_question(self, text: str) -> bool:
        return bool(re.search(r"[？?]|吗$|呢$|么$|什么|怎么|为什么|哪里|哪个|几|多少", text))

    def _is_exclamation(self, text: str) -> bool:
        return bool(re.search(r"[！!]{1,}|哈哈|太|真的|天哪|卧槽|牛|绝了|厉害|好棒|666", text))

    def _has_emoji(self, text: str) -> bool:
        return bool(self.EMOJI_PATTERN.search(text) or self.KAOMOJI_PATTERN.search(text) or re.search(r"\[[\u4e00-\u9fff\w]+\]", text))

    def _extract_topics(self, texts: list[str]) -> list[tuple[str, int]]:
        """提取高频话题词（基于简单分词）"""
        word_counter = Counter()

        for text in texts:
            # 简单的中文"分词"：提取连续中文字符片段
            words = re.findall(r"[\u4e00-\u9fff]{2,6}", text)
            for word in words:
                if word not in self.STOP_WORDS and len(word) >= 2:
                    word_counter[word] += 1

            # 英文单词
            en_words = re.findall(r"[a-zA-Z]{3,}", text)
            for word in en_words:
                word_counter[word.lower()] += 1

        # 过滤低频词
        return [(w, c) for w, c in word_counter.most_common(50) if c >= 2]

    def _extract_typical_responses(self, texts: list[str], n: int = 30) -> list[str]:
        """提取典型回复样例（中等长度、有特色的消息）"""
        # 选择有代表性的消息
        candidates = []
        for text in texts:
            length = len(text)
            if 5 <= length <= 200:
                score = length  # 适中长度得分高
                if self._has_emoji(text):
                    score += 5
                if any(p.search(text) for p in self.ENDING_PATTERNS):
                    score += 3
                candidates.append((text, score))

        candidates.sort(key=lambda x: -x[1])

        # 去重并选取
        seen = set()
        result = []
        for text, _ in candidates:
            if text not in seen:
                seen.add(text)
                result.append(text)
                if len(result) >= n:
                    break

        return result

    def _select_typical_conversations(self, pairs: list[dict], n: int = 20) -> list[dict]:
        """选择有代表性的对话对"""
        # 按回复长度和丰富度排序
        scored = []
        for pair in pairs:
            resp = pair["response"]
            score = len(resp)
            if self._has_emoji(resp):
                score += 10
            scored.append((pair, score))

        scored.sort(key=lambda x: -x[1])

        seen = set()
        result = []
        for pair, _ in scored:
            key = pair["response"][:30]
            if key not in seen:
                seen.add(key)
                result.append(pair)
                if len(result) >= n:
                    break

        return result

    def _infer_personality(self, profile: PersonaProfile, texts: list[str]) -> list[str]:
        """基于统计数据推断性格标签"""
        tags = []

        # 话多 vs 话少
        if profile.avg_message_length > 30:
            tags.append("话多/善于表达")
        elif profile.avg_message_length < 8:
            tags.append("惜字如金")

        # 活泼 vs 沉稳
        if profile.exclamation_ratio > 0.3:
            tags.append("热情活泼")
        elif profile.exclamation_ratio < 0.05:
            tags.append("沉稳冷静")

        # 好奇
        if profile.question_ratio > 0.2:
            tags.append("好奇心强/爱提问")

        # 表情达人
        if profile.emoji_ratio > 0.3:
            tags.append("表情达人")

        # 省略号风格
        if profile.punctuation_style.get("省略号(…)", 0) > 0.1:
            tags.append("喜欢用省略号")

        # 波浪号
        if profile.punctuation_style.get("波浪号(~)", 0) > 0.05:
            tags.append("语气柔和/可爱风")

        # 不加标点
        if profile.punctuation_style.get("无标点结尾", 0) > 0.6:
            tags.append("不爱加标点")

        # 哈哈党
        haha_count = sum(c for p, c in profile.sentence_endings if "哈" in p or "hh" in p.lower())
        if haha_count > profile.total_messages * 0.1:
            tags.append("哈哈党")

        return tags
