#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from archive_common import (
    ROOT,
    SERIES,
    archive_id,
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
    "Turbulence_Github/2026-02-10-daily-news-06-16.md": "Kafka 的换心手术：去 ZooKeeper 化之后，流式数据巨兽如何守住护城河？",
    "Turbulence_Github/2026-02-22-daily-news-06-16.md": "Prettier 的强权美学：终结前端语法战争后，如何面对 Rust 工具链围剿？",
    "Turbulence_Github/2026-03-16-daily-news-06-17.md": "末位淘汰的 React 组件榜单：用零和博弈对抗前端生态熵增",
}

EXCERPT_OVERRIDES = {
    "Turbulence_Github/2025-12-27-daily-news-13-55.md": "Papers We Love 用社区策展过滤计算机科学经典论文，帮助开发者绕过注水教程，直接阅读分布式系统、人工智能与编程语言理论的源头文献。",
    "Turbulence_Observations_En/2026-12-06-daily-news-01-41.md": "A week of closed-door testimony, grid constraints, quantum panic, and the fight over open-weight AI, retold as a concise English briefing.",
    "Turbulence_Observations_En/2026-12-06-daily-news-07-22.md": "AI-assisted cryptographic progress moves post-quantum migration onto quarterly plans, while leverage rather than quantum computing drives Bitcoin’s selloff.",
}


def normalized_metadata(article, directory_meta: dict, article_date: str, edition: str | None) -> dict:
    old = dict(article.metadata)
    title = TITLE_OVERRIDES.get(article.rel_path) or infer_title(article.body, old.get("title"))
    excerpt = EXCERPT_OVERRIDES.get(article.rel_path) or infer_excerpt(article.body, old.get("excerpt") or old.get("description"), skip_text=title)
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
    for directory in SERIES:
        base = ROOT / directory
        if not base.exists():
            continue
        for path in sorted(p for p in base.glob("*.md") if p.name.lower() != "index.md"):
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
