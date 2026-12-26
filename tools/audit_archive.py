#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import urllib.parse
from collections import defaultdict
from pathlib import Path

from archive_common import (
    LEGACY_SERIES_DIRS,
    MONTH_DIR_PATTERN,
    PLACEHOLDER_TITLES,
    REQUIRED_FIELDS,
    ROOT,
    SERIES,
    archive_id,
    body_hash,
    failure_reasons,
    load_articles,
    month_dir_name,
    parse_filename,
)
from build_index import expected_indexes

VALID_STATUSES = {"published"}


def audit_local_links(root: Path) -> list[str]:
    errors: list[str] = []
    markdown_files = [
        root / "README.md",
        root / "INDEX.md",
        root / "Turbulence_Github" / "index.md",
        root / "Turbulence_Observations" / "index.md",
        root / "Turbulence_Observations_En" / "index.md",
    ]
    for path in markdown_files:
        if not path.exists():
            continue
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            local_target = urllib.parse.unquote(target.split("#", 1)[0])
            if local_target and not (path.parent / local_target).exists():
                errors.append(f"{path.relative_to(root).as_posix()}：本地链接不存在 `{target}`")
    return errors


def audit(root: Path = ROOT) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    for required in ("README.md", "ARCHIVE_SPEC.md", "LICENSE"):
        if not (root / required).exists():
            errors.append(f"缺少项目文件：{required}")
    errors.extend(audit_local_links(root))
    for legacy in LEGACY_SERIES_DIRS:
        if (root / legacy).exists():
            errors.append(f"遗留目录仍存在：{legacy}")

    for directory in SERIES:
        base = root / directory
        if not base.exists():
            continue
        for entry in sorted(base.iterdir()):
            if entry.is_file() and entry.name.lower() == "index.md":
                continue
            if entry.is_dir():
                if not MONTH_DIR_PATTERN.fullmatch(entry.name):
                    errors.append(f"栏目下存在非年月格式子目录：{entry.relative_to(root).as_posix()}")
                elif not any(entry.iterdir()):
                    warnings.append(f"空的年月子目录：{entry.relative_to(root).as_posix()}")
            elif entry.is_file() and entry.suffix.lower() != ".md":
                errors.append(f"栏目根目录存在非 Markdown 文件：{entry.relative_to(root).as_posix()}")

    articles = load_articles(root)
    seen_hashes: dict[str, list[str]] = defaultdict(list)
    for article in articles:
        rel = article.rel_path
        if article.directory not in SERIES:
            errors.append(f"未知栏目目录：{rel}")
            continue
        directory_meta = SERIES[article.directory]
        article_date, edition, valid_name = parse_filename(article.path.name)
        if not valid_name:
            errors.append(f"文件名不符合规范或日期非法：{rel}")
        elif not edition:
            warnings.append(f"遗产命名缺少 edition：{rel}")
        sub_parts = article.path.relative_to(root / article.directory).parts
        if len(sub_parts) != 2 or not MONTH_DIR_PATTERN.fullmatch(sub_parts[0]):
            expected_sub = f"{month_dir_name(article_date)}/{article.path.name}" if article_date else "<YYYY年MM月>/<文件名>"
            errors.append(f"未放入年月二级目录：{rel}（应为 {article.directory}/{expected_sub}）")
        elif article_date and sub_parts[0] != month_dir_name(article_date):
            errors.append(f"所在年月目录 `{sub_parts[0]}` 与文件名日期 `{article_date}` 不一致：{rel}")

        for reason in failure_reasons(article):
            errors.append(f"{rel}：{reason}")

        if not article.text.startswith("---"):
            errors.append(f"缺少 frontmatter：{rel}")
            continue
        meta = article.metadata
        for field in REQUIRED_FIELDS:
            if not meta.get(field):
                errors.append(f"{rel}：缺少必填字段 `{field}`")
        if meta.get("series") != directory_meta["series"]:
            errors.append(f"{rel}：series 应为 `{directory_meta['series']}`，实际为 `{meta.get('series')}`")
        if meta.get("language") != directory_meta["language"]:
            errors.append(f"{rel}：language 应为 `{directory_meta['language']}`，实际为 `{meta.get('language')}`")
        if meta.get("status") not in VALID_STATUSES:
            errors.append(f"{rel}：status 必须为 `published`，实际为 `{meta.get('status')}`")
        if article_date and meta.get("date") != article_date:
            errors.append(f"{rel}：frontmatter 日期 `{meta.get('date')}` 与文件名日期 `{article_date}` 不一致")
        if edition and meta.get("edition") != edition:
            errors.append(f"{rel}：edition `{meta.get('edition')}` 与文件名 `{edition}` 不一致")
        if article_date and meta.get("series"):
            expected_id = archive_id(str(meta["series"]), article_date, edition)
            if meta.get("archive_id") != expected_id:
                errors.append(f"{rel}：archive_id 应为 `{expected_id}`，实际为 `{meta.get('archive_id')}`")
        title = str(meta.get("title", "")).strip()
        if not title or title in PLACEHOLDER_TITLES or len(title) < 4:
            warnings.append(f"{rel}：标题可能是占位或过短：`{title}`")
        if not meta.get("excerpt"):
            warnings.append(f"{rel}：缺少 excerpt")
        if len(article.body.strip()) < 500:
            errors.append(f"{rel}：正文少于 500 字符")
        seen_hashes[body_hash(article)].append(rel)

    for paths in seen_hashes.values():
        if len(paths) > 1:
            warnings.append("内容完全重复：" + "、".join(paths))

    for path, expected in expected_indexes(root).items():
        rel = path.relative_to(root).as_posix()
        if not path.exists():
            errors.append(f"索引不存在：{rel}")
        elif path.read_text(encoding="utf-8") != expected:
            errors.append(f"索引不是最新生成结果：{rel}")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="审计 Turbulence 归档质量。")
    parser.add_argument("--strict-warnings", action="store_true", help="将警告也视为失败。")
    args = parser.parse_args()
    errors, warnings = audit(ROOT)
    for message in errors:
        print(f"ERROR {message}")
    for message in warnings:
        print(f"WARN  {message}")
    print(f"\n审计完成：{len(errors)} 个错误，{len(warnings)} 个警告。")
    if errors or (args.strict_warnings and warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
