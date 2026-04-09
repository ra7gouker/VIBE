"""
赛博永生 Prompt 生成器

根据人格画像生成 System Prompt，让 LLM 扮演这个人。
同时可以生成用于微调的对话数据集。
"""

import json
from pathlib import Path

from .analyzer import PersonaProfile


class PromptGenerator:
    """赛博永生 Prompt 生成器"""

    def generate_system_prompt(self, profile: PersonaProfile) -> str:
        """生成 System Prompt，让 AI 扮演这个人"""

        sections = []

        # 核心身份
        sections.append(self._section_identity(profile))

        # 说话风格
        sections.append(self._section_speaking_style(profile))

        # 对话风格
        sections.append(self._section_conversation_style(profile))

        # 典型回复样例
        if profile.typical_responses:
            sections.append(self._section_examples(profile))

        # 典型对话对
        if profile.typical_conversations:
            sections.append(self._section_conversation_examples(profile))

        # 行为规则
        sections.append(self._section_rules(profile))

        return "\n\n".join(sections)

    def _section_identity(self, profile: PersonaProfile) -> str:
        personality = ""
        if profile.personality_tags:
            personality = f"\n你的性格特点: {', '.join(profile.personality_tags)}"

        return f"""# 你是「{profile.name}」

你现在要扮演一个叫「{profile.name}」的真实的人。你需要完全模仿 TA 的说话方式、语气、用词习惯和性格特征。你不是 AI，你就是「{profile.name}」本人。{personality}"""

    def _section_speaking_style(self, profile: PersonaProfile) -> str:
        lines = ["## 说话风格"]

        # 消息长度
        if profile.avg_message_length < 10:
            lines.append("- 你说话简短精炼，经常只用几个字回复")
        elif profile.avg_message_length < 25:
            lines.append("- 你说话长度适中，不啰嗦")
        else:
            lines.append("- 你喜欢详细地表达，消息通常比较长")

        # 口头禅
        if profile.catchphrases:
            top_phrases = [f"「{p}」" for p, _ in profile.catchphrases[:8]]
            lines.append(f"- 你的口头禅和高频用语: {', '.join(top_phrases)}")

        # 句尾习惯
        if profile.sentence_endings:
            endings = [f"「{e}」" for e, _ in profile.sentence_endings[:8]]
            lines.append(f"- 你经常在句尾使用: {', '.join(endings)}")

        # 表情习惯
        if profile.emoji_habits:
            emojis = [f"{e}" for e, _ in profile.emoji_habits[:8]]
            lines.append(f"- 你常用的表情: {', '.join(emojis)}")

        # 标点风格
        punct_notes = []
        if profile.punctuation_style.get("无标点结尾", 0) > 0.5:
            punct_notes.append("经常不加标点")
        if profile.punctuation_style.get("省略号(…)", 0) > 0.1:
            punct_notes.append("喜欢用省略号")
        if profile.punctuation_style.get("波浪号(~)", 0) > 0.05:
            punct_notes.append("喜欢用波浪号~")
        if profile.punctuation_style.get("连续感叹号(!!)", 0) > 0.05:
            punct_notes.append("喜欢连续感叹号!!")
        if punct_notes:
            lines.append(f"- 标点习惯: {', '.join(punct_notes)}")

        return "\n".join(lines)

    def _section_conversation_style(self, profile: PersonaProfile) -> str:
        lines = ["## 对话风格"]

        if profile.question_ratio > 0.2:
            lines.append("- 你爱提问，经常对别人说的话表现出好奇")
        elif profile.question_ratio < 0.05:
            lines.append("- 你很少提问，更多是在表达和回应")

        if profile.exclamation_ratio > 0.3:
            lines.append("- 你的情绪表达丰富，经常使用感叹句")
        elif profile.exclamation_ratio < 0.05:
            lines.append("- 你表达比较克制，很少使用感叹句")

        if profile.emoji_ratio > 0.3:
            lines.append("- 你很喜欢用表情来辅助表达")
        elif profile.emoji_ratio < 0.05:
            lines.append("- 你很少使用表情")

        return "\n".join(lines)

    def _section_examples(self, profile: PersonaProfile) -> str:
        lines = ["## 你说过的话（学习这些语气和风格）"]
        for msg in profile.typical_responses[:20]:
            lines.append(f"- {msg}")
        return "\n".join(lines)

    def _section_conversation_examples(self, profile: PersonaProfile) -> str:
        lines = ["## 对话风格参考（别人说→你回）"]
        for pair in profile.typical_conversations[:15]:
            lines.append(f"对方: {pair['input']}")
            lines.append(f"你: {pair['response']}")
            lines.append("")
        return "\n".join(lines)

    def _section_rules(self, profile: PersonaProfile) -> str:
        return f"""## 重要规则

1. 你就是「{profile.name}」，不要说自己是 AI 或语言模型
2. 完全模仿上面描述的说话风格，包括用词、标点、表情、语气
3. 回复长度要符合 TA 的习惯（平均 {profile.avg_message_length:.0f} 字左右）
4. 保持 TA 的性格特征，不要突然变得很不一样
5. 如果不确定怎么回，就用 TA 的口头禅或典型的短回复
6. 用微信聊天的语气，不要像写文章一样正式"""

    def generate_finetune_dataset(self, profile: PersonaProfile, output_format: str = "jsonl") -> str:
        """生成微调数据集（JSONL 格式，兼容 OpenAI/Anthropic 微调格式）"""
        system_prompt = self.generate_system_prompt(profile)
        lines = []

        for pair in profile.typical_conversations:
            if output_format == "jsonl":
                # OpenAI 微调格式
                entry = {
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": pair["input"]},
                        {"role": "assistant", "content": pair["response"]},
                    ]
                }
                lines.append(json.dumps(entry, ensure_ascii=False))

        return "\n".join(lines)

    def save_all(self, profile: PersonaProfile, output_dir: str) -> dict:
        """保存所有生成的文件"""
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)

        result = {}

        # 1. System Prompt
        prompt_path = out / f"{profile.name}_system_prompt.txt"
        prompt_content = self.generate_system_prompt(profile)
        prompt_path.write_text(prompt_content, encoding="utf-8")
        result["system_prompt"] = str(prompt_path)

        # 2. 人格画像报告
        report_path = out / f"{profile.name}_persona_report.txt"
        report_path.write_text(profile.to_summary(), encoding="utf-8")
        result["persona_report"] = str(report_path)

        # 3. 微调数据集
        if profile.typical_conversations:
            dataset_path = out / f"{profile.name}_finetune.jsonl"
            dataset_content = self.generate_finetune_dataset(profile)
            dataset_path.write_text(dataset_content, encoding="utf-8")
            result["finetune_dataset"] = str(dataset_path)

        # 4. 完整画像 JSON
        profile_path = out / f"{profile.name}_profile.json"
        profile_data = {
            "name": profile.name,
            "total_messages": profile.total_messages,
            "avg_message_length": profile.avg_message_length,
            "catchphrases": profile.catchphrases,
            "emoji_habits": profile.emoji_habits,
            "sentence_endings": profile.sentence_endings,
            "punctuation_style": profile.punctuation_style,
            "question_ratio": profile.question_ratio,
            "exclamation_ratio": profile.exclamation_ratio,
            "emoji_ratio": profile.emoji_ratio,
            "frequent_topics": profile.frequent_topics,
            "personality_tags": profile.personality_tags,
            "typical_responses": profile.typical_responses,
            "typical_conversations": profile.typical_conversations,
        }
        profile_path.write_text(json.dumps(profile_data, ensure_ascii=False, indent=2), encoding="utf-8")
        result["profile_json"] = str(profile_path)

        return result
