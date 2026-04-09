#!/usr/bin/env python3
"""
微信聊天记录蒸馏工具 - 赛博永生

用法:
    python main.py <聊天记录文件> --friend <好友名> --me <你的名字> [--output <输出目录>]

示例:
    python main.py chat.txt --friend 小明 --me 我
    python main.py chat.csv --friend "张三" --me "李四" --output ./output
    python main.py chat.html --friend 小明 --me 我
    python main.py chat.json --friend 小明 --me 我
"""

import argparse
import sys

from wechat_extractor.parser import WeChatParser
from wechat_extractor.analyzer import PersonaAnalyzer
from wechat_extractor.generator import PromptGenerator


def main():
    parser = argparse.ArgumentParser(
        description="微信聊天记录蒸馏 → 赛博永生",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py chat.txt --friend 小明 --me 我
  python main.py chat.csv --friend "张三" --me "李四" --output ./output

支持格式: .txt .html .csv .json
        """,
    )
    parser.add_argument("file", help="聊天记录文件路径")
    parser.add_argument("--friend", required=True, help="好友的名字/昵称 (在聊天记录中显示的)")
    parser.add_argument("--me", default="我", help="你自己的名字/昵称 (默认: 我)")
    parser.add_argument("--output", "-o", default="./output", help="输出目录 (默认: ./output)")
    parser.add_argument("--quiet", "-q", action="store_true", help="安静模式，不输出详细信息")

    args = parser.parse_args()

    if not args.quiet:
        print("=" * 50)
        print("  微信聊天记录蒸馏 → 赛博永生")
        print("=" * 50)
        print()

    # Step 1: 解析聊天记录
    if not args.quiet:
        print(f"[1/3] 解析聊天记录: {args.file}")

    wx_parser = WeChatParser(friend_name=args.friend, my_name=args.me)
    try:
        record = wx_parser.parse(args.file)
    except FileNotFoundError:
        print(f"错误: 文件不存在 - {args.file}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)

    if record.total_messages == 0:
        print("错误: 未解析到任何消息，请检查文件格式和好友名字是否正确", file=sys.stderr)
        sys.exit(1)

    if not args.quiet:
        print(f"  ✓ 共解析 {record.total_messages} 条消息")
        print(f"    {args.friend}: {record.friend_messages} 条")
        print(f"    {args.me}: {record.my_messages} 条")
        print()

    # Step 2: 人格蒸馏
    if not args.quiet:
        print(f"[2/3] 蒸馏「{args.friend}」的人格...")

    analyzer = PersonaAnalyzer()
    profile = analyzer.analyze(record)

    if not args.quiet:
        print(f"  ✓ 蒸馏完成!")
        if profile.personality_tags:
            print(f"  性格标签: {', '.join(profile.personality_tags)}")
        if profile.catchphrases:
            top3 = [f"「{p}」" for p, _ in profile.catchphrases[:3]]
            print(f"  口头禅: {', '.join(top3)}")
        print()

    # Step 3: 生成赛博永生
    if not args.quiet:
        print(f"[3/3] 生成赛博永生 Prompt...")

    generator = PromptGenerator()
    result = generator.save_all(profile, args.output)

    if not args.quiet:
        print(f"  ✓ 全部生成完毕!\n")
        print("输出文件:")
        for key, path in result.items():
            labels = {
                "system_prompt": "System Prompt (复制到 AI 对话即可使用)",
                "persona_report": "人格画像报告",
                "finetune_dataset": "微调数据集 (JSONL)",
                "profile_json": "完整画像数据 (JSON)",
            }
            print(f"  📄 {labels.get(key, key)}: {path}")

        print()
        print("=" * 50)
        print(f"  现在可以复制 {result['system_prompt']}")
        print(f"  粘贴到 ChatGPT / Claude 的 System Prompt 中")
        print(f"  开始和「{args.friend}」的赛博永生版本对话!")
        print("=" * 50)
    else:
        # 安静模式只输出 system prompt 路径
        print(result["system_prompt"])


if __name__ == "__main__":
    main()
