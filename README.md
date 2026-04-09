# VIBE - 微信聊天记录蒸馏 / 赛博永生

从微信聊天记录中蒸馏出好友的人格画像，生成 System Prompt，让 AI 扮演 TA —— 赛博永生。

## 工作原理

```
聊天记录 → 解析提取 → 人格蒸馏 → 生成 Prompt → 赛博永生!
```

1. **解析** - 支持 TXT / HTML / CSV / JSON 多种微信聊天导出格式
2. **蒸馏** - 分析好友的说话风格、口头禅、句尾习惯、标点偏好、性格特征
3. **生成** - 输出 System Prompt + 人格画像报告 + 微调数据集

## 快速开始

```bash
# 安装依赖 (仅 HTML 格式需要)
pip install -r requirements.txt

# 运行蒸馏
python main.py <聊天记录文件> --friend <好友名> --me <你的名字>

# 试试 demo
python main.py examples/demo_chat.txt --friend 小明 --me 我
```

## 输出文件

| 文件 | 说明 |
|------|------|
| `xxx_system_prompt.txt` | 复制到 ChatGPT/Claude 即可开始对话 |
| `xxx_persona_report.txt` | 人格画像分析报告 |
| `xxx_finetune.jsonl` | 微调训练数据集 (JSONL) |
| `xxx_profile.json` | 完整画像数据 |

## 如何导出微信聊天记录

### 方法一: PyWxDump (推荐, PC 端)
```bash
pip install pywxdump
wxdump
# 按界面指引导出为 TXT/HTML/CSV
```

### 方法二: 微信自带导出
- 手机微信 → 聊天记录 → 迁移与备份 → 备份到电脑

### 方法三: 手动复制
- 在微信聊天窗口全选复制，粘贴到 TXT 文件

## 支持的聊天记录格式

**TXT** (最常见):
```
2024-03-15 09:12:05 小明
你好呀~

2024-03-15 09:13:22 我
你好
```

**CSV**:
```csv
timestamp,sender,content
2024-03-15 09:12:05,小明,你好呀~
```

**JSON**:
```json
[{"timestamp": "2024-03-15 09:12:05", "sender": "小明", "content": "你好呀~"}]
```

## 使用生成的 Prompt

将 `xxx_system_prompt.txt` 的内容复制到:
- **Claude**: 在新对话中作为第一条消息发送，或设置为 System Prompt
- **ChatGPT**: 自定义 GPT 的 Instructions，或直接粘贴到对话开头
- **其他 LLM**: 作为 System Prompt 使用

然后就可以开始和"TA"聊天了!

## 项目结构

```
VIBE/
├── main.py                      # CLI 入口
├── wechat_extractor/
│   ├── __init__.py
│   ├── parser.py                # 聊天记录解析器
│   ├── analyzer.py              # 人格蒸馏分析器
│   └── generator.py             # Prompt 生成器
├── examples/
│   └── demo_chat.txt            # 示例聊天记录
└── requirements.txt
```
