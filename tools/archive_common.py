from __future__ import annotations

import hashlib
import html
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]

SERIES = {
    "Turbulence_Github": {
        "series": "github-projects",
        "language": "zh-CN",
        "label": "GitHub 开源项目观察",
        "index_title": "GitHub 开源项目观察索引",
    },
    "Turbulence_Observations": {
        "series": "tech-observations",
        "language": "zh-CN",
        "label": "科技观察 · 中文",
        "index_title": "科技观察 · 中文索引",
    },
    "Turbulence_Observations_En": {
        "series": "technology-briefings-en",
        "language": "en",
        "label": "Technology Briefings · English",
        "index_title": "Technology Briefings · English Index",
    },
}

LEGACY_SERIES_DIRS = ("Turbulence_Gitgub",)
REQUIRED_FIELDS = ("title", "series", "language", "date", "status", "archive_id")
FIELD_ORDER = (
    "title",
    "excerpt",
    "series",
    "language",
    "date",
    "edition",
    "status",
    "archive_id",
    "original_filename",
    "keywords",
    "description",
    "tags",
)
ARTIFACT_PATTERNS = (
    "⚠️ 提取失败",
    "Calling Search_in_Tavily",
    "DSML",
    "reasoning_content",
    "chat.completion",
)
PLACEHOLDER_TITLES = {
    "未命名公众号文章",
    "未命名文章",
    "untitled",
    "无题",
    "<empty>",
}


@dataclass
class Article:
    path: Path
    rel_path: str
    directory: str
    metadata: dict
    body: str
    text: str
    raw: bytes


def yaml_quote(value: object) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def parse_list(value: str) -> list[str]:
    value = value.strip()
    if not (value.startswith("[") and value.endswith("]")):
        return [strip_quotes(value)] if value else []
    inner = value[1:-1].strip()
    if not inner:
        return []
    parts = re.split(r"[,，]", inner)
    return [strip_quotes(part.strip()) for part in parts if part.strip()]


def decode_scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)
        except Exception:
            return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    if value.startswith('"') and value.count('"') == 1:
        return value[1:]
    if value.startswith("'") and value.count("'") == 1:
        return value[1:]
    if value.endswith('"') and value.count('"') == 1:
        return value[:-1]
    if value.endswith("'") and value.count("'") == 1:
        return value[:-1]
    return value


def strip_quotes(value: str) -> str:
    return decode_scalar(value)


def frontmatter_region(text: str) -> tuple[list[str], str, bool]:
    """Return raw frontmatter lines and article body.

    Some legacy files opened YAML frontmatter but never closed it before the
    article body. For those files, a later horizontal rule must not be treated
    as the YAML terminator. We therefore consume only plausible YAML lines:
    top-level keys, indented block-scalar content, and blank lines. The first
    unindented non-key line is article body.
    """
    match = re.match(r"\A---[ \t]*\r?\n", text)
    if not match:
        return [], text, False
    lines = text[match.end():].splitlines(keepends=True)
    fm_lines: list[str] = []
    body_lines: list[str] = []
    i = 0
    closed = False
    while i < len(lines):
        line = lines[i]
        stripped_line = line.strip()
        if stripped_line == "---":
            closed = True
            body_lines = lines[i + 1:]
            break
        key_match = re.match(r"^([A-Za-z_][\w-]*):(?:\s*(.*))?\r?\n?$", line)
        if key_match:
            fm_lines.append(line)
            value = (key_match.group(2) or "").strip()
            i += 1
            if value in {"|-", "|", ">-", ">"}:
                while i < len(lines):
                    block_line = lines[i]
                    if block_line.strip() == "---" or re.match(r"^[A-Za-z_][\w-]*:", block_line):
                        break
                    if block_line.startswith((" ", "\t")) or not block_line.strip():
                        fm_lines.append(block_line)
                        i += 1
                        continue
                    break
            continue
        if line.startswith((" ", "\t")) or not stripped_line:
            fm_lines.append(line)
            i += 1
            continue
        body_lines = lines[i:]
        break
    else:
        body_lines = []
    if not closed and not body_lines and i < len(lines):
        body_lines = lines[i:]
    return [line.rstrip("\r\n") for line in fm_lines], "".join(body_lines), True


def parse_frontmatter(text: str) -> tuple[dict, str, bool]:
    if not text.startswith("---"):
        return {}, text, False
    lines, body, present = frontmatter_region(text)
    if not present:
        return {}, text, False
    data: dict[str, object] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        key_match = re.match(r"^([A-Za-z_][\w-]*):(?:\s*(.*))?$", line)
        if not key_match:
            i += 1
            continue
        key, value = key_match.group(1), (key_match.group(2) or "").strip()
        if value in {"|-", "|", ">-", ">"}:
            block_lines: list[str] = []
            i += 1
            while i < len(lines) and not re.match(r"^[A-Za-z_][\w-]*:", lines[i]):
                block_lines.append(re.sub(r"^\s{1,4}", "", lines[i]))
                i += 1
            data[key] = "\n".join(block_lines).strip()
            continue
        if value.startswith("[") and value.endswith("]"):
            data[key] = parse_list(value)
        else:
            data[key] = decode_scalar(value)
        i += 1
    return data, body, True


def scalar_value(value: object) -> str:
    text = str(value)
    if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", text):
        return text
    if re.fullmatch(r"[A-Za-z0-9_./-]+", text) and text.lower() not in {"true", "false", "null", "yes", "no", "on", "off"}:
        return text
    return yaml_quote(text)


def inline_value(value: object) -> str:
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(yaml_quote(item) for item in value) + "]"
    return scalar_value(value)


def format_frontmatter(metadata: dict) -> str:
    keys = [key for key in FIELD_ORDER if key in metadata and metadata[key] not in (None, "", [])]
    keys.extend(sorted(key for key in metadata if key not in FIELD_ORDER and metadata[key] not in (None, "", [])))
    lines = ["---"]
    for key in keys:
        lines.append(f"{key}: {inline_value(metadata[key])}")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def strip_markdown(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[#>*_`~\-]{1,}", " ", text)
    text = html.unescape(text)
    return normalize_space(text)


def clean_title(title: str) -> str:
    title = strip_markdown(title)
    bracketed = re.match(r"^\[湍流手记[:：]\s*(.*?)\]$", title)
    if bracketed:
        title = bracketed.group(1).strip()
    title = re.sub(r"^\[(?:🌊\s*)?湍流[·・][^\]]+\]\s*", "", title).strip()
    title = re.sub(r"^湍流[·・][^\s|｜]+\s*", "", title).strip()
    return title or "未命名文章"


def infer_title(body: str, existing: object = None) -> str:
    existing_text = clean_title(str(existing)) if existing else ""
    if existing_text and existing_text not in PLACEHOLDER_TITLES:
        return existing_text
    headings = re.findall(r"^#\s+(.+?)\s*$", body, flags=re.M)
    cleaned = [clean_title(h) for h in headings if clean_title(h)]
    substantial = [h for h in cleaned if len(h) >= 10]
    if substantial:
        return substantial[0]
    if cleaned:
        if len(cleaned[0]) >= 8:
            return cleaned[0]
        for line in body.splitlines()[:35]:
            raw = line.strip()
            if not raw or raw.startswith(("#", "!", "<", "---", "*[", "**摘要**")):
                continue
            candidate = clean_title(raw)
            if 10 <= len(candidate) <= 120:
                return candidate
        return cleaned[0]
    html_heading = re.search(r"<h[1-3][^>]*>(.*?)</h[1-3]>", body, flags=re.I | re.S)
    if html_heading:
        return clean_title(html_heading.group(1))
    for line in body.splitlines():
        stripped = strip_markdown(line)
        if stripped and not stripped.startswith("---"):
            return clean_title(stripped[:120])
    return existing_text or "未命名文章"


def infer_excerpt(body: str, existing: object = None, limit: int = 155, skip_text: str | None = None) -> str:
    existing_text = normalize_space(str(existing)) if existing else ""
    if existing_text:
        return existing_text[:limit].rstrip() + ("…" if len(existing_text) > limit else "")
    for chunk in re.split(r"\n\s*\n", body):
        raw = chunk.strip()
        if not raw or raw.startswith(("#", "!", "---")):
            continue
        candidate = strip_markdown(raw)
        candidate = re.sub(r"^摘要\s*[:：]\s*", "", candidate)
        if re.fullmatch(r"(?i)(?:湍流\s+)?turbulence(?:\s+(?:sunday|monday|tuesday|wednesday|thursday|friday|saturday).*)?", candidate):
            continue
        if "这里的每一条资讯" in candidate and len(candidate) < 180:
            continue
        if skip_text and candidate == strip_markdown(skip_text):
            continue
        if len(candidate) >= 35 and not candidate.startswith("编辑说明"):
            return candidate[:limit].rstrip() + ("…" if len(candidate) > limit else "")
    return ""


def parse_filename(name: str) -> tuple[str | None, str | None, bool]:
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})-daily-news(?:-(\d{2})-(\d{2}))?\.md", name)
    if not match:
        return None, None, False
    year, month, day = map(int, match.group(1, 2, 3))
    try:
        parsed_date = date(year, month, day).isoformat()
    except ValueError:
        return None, None, False
    edition = f"{match.group(4)}-{match.group(5)}" if match.group(4) else None
    return parsed_date, edition, True


def infer_date_from_body(body: str) -> str | None:
    match = re.search(r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", body)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
    except ValueError:
        return None


def archive_id(series: str, article_date: str, edition: str | None) -> str:
    return f"{series}/{article_date}/{edition or 'main'}"


MONTH_DIR_PATTERN = re.compile(r"^(\d{4})年(\d{2})月$")


def month_dir_name(article_date: str) -> str:
    year, month = article_date[:7].split("-")
    return f"{year}年{month}月"


def article_files(root: Path = ROOT, directories: Iterable[str] | None = None) -> list[Path]:
    files: list[Path] = []
    for directory in directories or SERIES:
        base = root / directory
        if not base.exists():
            continue
        files.extend(sorted(p for p in base.rglob("*.md") if p.name.lower() != "index.md"))
    return files


def load_article(path: Path, root: Path = ROOT) -> Article:
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    metadata, body, has_fm = parse_frontmatter(text)
    if has_fm:
        metadata = dict(metadata)
    else:
        metadata = {}
        body = text
    rel_parts = path.relative_to(root).parts
    rel_path = path.relative_to(root).as_posix()
    directory = rel_parts[0] if rel_parts else path.parent.name
    return Article(path, rel_path, directory, metadata, body, text, raw)


def load_articles(root: Path = ROOT, directories: Iterable[str] | None = None) -> list[Article]:
    return [load_article(path, root) for path in article_files(root, directories)]


def control_character_count(raw: bytes) -> int:
    return sum(1 for byte in raw if byte < 9 or (13 < byte < 32))


def failure_reasons(article: Article) -> list[str]:
    reasons: list[str] = []
    text = article.text
    body_start = text[:2000]
    if len(article.raw) < 200:
        reasons.append("文件小于 200 字节，疑似损坏或未完成")
    if control_character_count(article.raw) > 20:
        reasons.append("包含异常控制字符，疑似二进制损坏")
    if text.lstrip().startswith("⚠️ 提取失败"):
        reasons.append("提取失败残留")
    if "Calling Search_in_Tavily" in body_start or "DSML" in body_start:
        reasons.append("工具调用过程残留")
    if "chat.completion" in body_start and "reasoning_content" in text[:8000]:
        reasons.append("模型 API 响应包装残留")
    if not strip_markdown(article.body):
        reasons.append("正文为空")
    return reasons


def body_hash(article: Article) -> str:
    normalized = normalize_space(strip_markdown(article.body))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def markdown_link(path: str) -> str:
    return path.replace(" ", "%20")


def truncate(text: str, limit: int = 120) -> str:
    text = normalize_space(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
