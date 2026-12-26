#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from archive_common import (
    ROOT,
    SERIES,
    archive_id,
    article_files,
    failure_reasons,
    format_frontmatter,
    infer_date_from_body,
    infer_excerpt,
    infer_title,
    load_article,
    parse_filename,
)

TITLE_OVERRIDES = {
    "Turbulence_Observations_En/2026-12-06-daily-news-01-41.md": "140 Times “I Don’t Recall”: Nvidia, Power, and the Quantum Scare Shaking Tech This Week",
    "Turbulence_Observations_En/2026-12-08-daily-news-11-58.md": "They Voted 3–0 for a Neighborhood That Does Not Exist",
    "Turbulence_Observations_En/2026-12-24-daily-news-07-19.md": "The Truce Is Not Peace. It Is a Six-Month Fuse.",
    "Turbulence_Github/2026-02-10-daily-news-06-16.md": "Kafka 的换心手术：去 ZooKeeper 化之后，流式数据巨兽如何守住护城河？",
    "Turbulence_Github/2026-02-22-daily-news-06-16.md": "Prettier 的强权美学：终结前端语法战争后，如何面对 Rust 工具链围剿？",
    "Turbulence_Github/2026-03-16-daily-news-06-17.md": "末位淘汰的 React 组件榜单：用零和博弈对抗前端生态熵增",
}

EXCERPT_OVERRIDES = {
    "Turbulence_Github/2025-12-27-daily-news-13-55.md": "Papers We Love 用社区策展过滤计算机科学经典论文，帮助开发者绕过注水教程，直接阅读分布式系统、人工智能与编程语言理论的源头文献。",
    "Turbulence_Observations/2026-02-13-daily-news-07-18.md": "苹果因 FTC 反垄断审查与 Siri AI 升级延期传闻遭遇重挫，同时发布推理深度与 Computer Use 智能体研究；本期还聚焦英伟达与 Cursor 的工程提效动态。",
    "Turbulence_Observations/2026-06-11-daily-news-07-17.md": "Oracle 2026 财年 Q4 营收 191.8 亿美元超预期，但追加 200 亿美元资本募集引发稀释与杠杆担忧；云基础设施扩建与债务压力成为焦点。",
    "Turbulence_Observations/2026-11-30-daily-news-07-17.md": "在慕尼黑 Open Innovation Platform 论坛上，台积电公布更新工艺路线图：多数客户跳过 A16 节点，在 2nm 家族（N2P → N2U）打磨后直奔 2028 年的 A14。",
    "Turbulence_Observations/2026-11-30-daily-news-10-37.md": "华盛顿进一步收紧先进芯片出口渠道，中国大模型实验室面临算力硬件与高质量训练数据双通道挤压，旗舰模型研发周期拉长，全球低成本采用率仍逆势走高。",
    "Turbulence_Observations/2026-12-01-daily-news-11-09.md": "Anthropic 数学家借助 Claude 与 Lean 形式化验证完成黎曼猜想证明；同时公司年化营收预计年内突破 1000 亿美元并推进 IPO，OpenAI 与 Apple 诉讼亦在升温。",
    "Turbulence_Observations/2026-12-02-daily-news-07-18.md": "AWS re:Invent 2026 开幕，Sam Altman 压轴宣布扩大与 AWS 合作，OpenAI 网络安全模型向 AWS 客户开放，并承诺未来 GPT-6.2 Cyber 同步上线。",
    "Turbulence_Observations/2026-12-04-daily-news-07-19.md": "Anthropic 发布四篇论文，披露未公开 Claude 模型在格密码研究中发现理论攻击路径，虽不具当下现实影响，仍动摇后量子加密安全前提；本期并跟进英伟达听证会等动态。",
    "Turbulence_Observations/2026-12-06-daily-news-07-22.md": "OpenAI 与 Anthropic 主动披露密码学新进展，触发 NSA 等机构敦促企业立即加速向后量子加密迁移；同日比特币跌破 4.1 万美元，恐慌踩踏蔓延。",
    "Turbulence_Observations_En/2026-12-06-daily-news-01-41.md": "A week of closed-door testimony, grid constraints, quantum panic, and the fight over open-weight AI, retold as a concise English briefing.",
    "Turbulence_Observations_En/2026-12-06-daily-news-07-22.md": "AI-assisted cryptographic progress moves post-quantum migration onto quarterly plans, while leverage rather than quantum computing drives Bitcoin’s selloff.",
    "Turbulence_Observations_En/2026-12-08-daily-news-11-58.md": "Two briefings: Kingsland, Georgia repealing an AI-drafted data center ordinance citing nonexistent districts, and Nvidia's split congressional testimony exposing compliance gaps.",
}


def lookup_override(mapping: dict[str, str], article) -> str | None:
    return mapping.get(article.rel_path) or mapping.get(f"{article.directory}/{article.path.name}")


def normalized_metadata(article, directory_meta: dict, article_date: str, edition: str | None) -> dict:
    old = dict(article.metadata)
    title = lookup_override(TITLE_OVERRIDES, article) or infer_title(article.body, old.get("title"))
    excerpt = lookup_override(EXCERPT_OVERRIDES, article) or infer_excerpt(article.body, old.get("excerpt") or old.get("description"), skip_text=title)
    metadata = dict(old)
    metadata.update(
        {
            "title": title,
            "excerpt": excerpt,
            "series": directory_meta["series"],
            "language": directory_meta["language"],
            "date": article_date,
            "status": "published",
            "archive_id": archive_id(directory_meta["series"], article_date, edition),
        }
    )
    if edition:
        metadata["edition"] = edition
    else:
        metadata.pop("edition", None)
    return metadata


def normalize_file(path: Path, dry_run: bool = False) -> tuple[bool, str]:
    article = load_article(path, ROOT)
    if article.directory not in SERIES:
        return False, f"跳过未知目录：{article.rel_path}"
    reasons = failure_reasons(article)
    if reasons:
        return False, f"跳过失败残留：{article.rel_path}（{'；'.join(reasons)}）"

    article_date, edition, valid_name = parse_filename(path.name)
    rename_to: Path | None = None
    if not valid_name:
        inferred = infer_date_from_body(article.body)
        if inferred:
            article_date = inferred
            edition = None
            rename_to = path.with_name(f"{inferred}-daily-news.md")
        else:
            return False, f"无法解析日期：{article.rel_path}"

    metadata = normalized_metadata(article, SERIES[article.directory], article_date, edition)
    output = format_frontmatter(metadata) + article.body.lstrip("\n")
    changed = output != article.text or rename_to is not None
    if changed and not dry_run:
        target = rename_to or path
        if rename_to and rename_to.exists() and rename_to != path:
            return False, f"无法重命名，目标已存在：{rename_to.name}"
        path.write_text(output, encoding="utf-8")
        if rename_to:
            shutil.move(str(path), str(target))
    action = "会更新" if dry_run else "已更新"
    if rename_to:
        return changed, f"{action}并重命名：{article.rel_path} -> {rename_to.name}"
    return changed, f"{action}：{article.rel_path}" if changed else f"无需修改：{article.rel_path}"


def main() -> int:
    parser = argparse.ArgumentParser(description="标准化 Turbulence 归档文章的 frontmatter。")
    parser.add_argument("--dry-run", action="store_true", help="只报告将要修改的文件，不写入。")
    args = parser.parse_args()

    changed = 0
    skipped = 0
    unchanged = 0
    messages: list[str] = []
    for path in article_files(ROOT, SERIES):
        did_change, message = normalize_file(path, args.dry_run)
        if message.startswith("跳过") or message.startswith("无法"):
            skipped += 1
            messages.append(message)
        elif did_change:
            changed += 1
        else:
            unchanged += 1
    print(f"标准化完成：更新 {changed}，无需修改 {unchanged}，跳过 {skipped}。")
    if messages:
        print("\n需要后续处理的文件：")
        for message in messages:
            print("-", message)
    return 0 if skipped == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
