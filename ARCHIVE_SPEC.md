# 湍流手记归档规范

本规范定义 Turbulence 仓库的目录、元数据、文件名、索引和质量检查规则。目标是让归档可以长期维护、自动校验，并区分正式内容与自动化失败残留。

## 1. 目录与栏目

| 目录 | series | 语言 | 内容 |
| --- | --- | --- | --- |
| `Turbulence_Github/` | `github-projects` | `zh-CN` | GitHub 开源项目观察与深度拆解 |
| `Turbulence_Observations/` | `tech-observations` | `zh-CN` | 中文科技观察、每日风向 |
| `Turbulence_Observations_En/` | `technology-briefings-en` | `en` | 英文科技长文与 X/Twitter 分发稿 |

`Turbulence_Github` 是修正后的目录名。旧目录名 `Turbulence_Gitgub` 不再使用。

## 2. 文件命名

正式文章优先使用：

```text
YYYY-MM-DD-daily-news-HH-MM.md
```

规则：

- `YYYY-MM-DD` 必须是可以解析的真实日期。
- `HH-MM` 表示该稿件在当日的收录次序或生成时间，不声称一定是精确发布时间。
- 早期没有时间的遗产文件可以保留 `YYYY-MM-DD-daily-news.md`，但审计会标记为遗产命名。
- 同一天可以有多个独立选题；不要因为日期相同就合并或互相覆盖。

## 3. Frontmatter

每篇正式文章必须以 YAML frontmatter 开头。最小必填字段：

```yaml
---
title: "文章标题"
series: "github-projects"
language: "zh-CN"
date: 2026-12-06
status: "published"
archive_id: "github-projects/2026-12-06/06-21"
---
```

字段定义：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `title` | 是 | 对外展示标题，应尽量避免“未命名公众号文章”等占位文本。 |
| `series` | 是 | 栏目标识，必须与本文件所在目录匹配。 |
| `language` | 是 | `zh-CN` 或 `en`。 |
| `date` | 是 | 内容归属日期，格式 `YYYY-MM-DD`。 |
| `edition` | 否 | 当日版本/收录时间，格式 `HH-MM`；来自文件名，不虚构精度。 |
| `status` | 是 | 正式归档中只应出现 `published`。失败稿不进入正式目录。 |
| `archive_id` | 是 | 稳定归档标识：`series/date/edition`；无时间遗产稿使用 `series/date/main`。 |
| `excerpt` | 建议 | 160 字以内的摘要，用于索引。 |
| `original_filename` | 否 | 自动化系统原始文件名，保留追溯能力。 |
| `keywords` | 否 | 关键词列表。 |
| `description` | 否 | 早期稿件中已有的描述字段，可保留。 |
| `tags` | 否 | 早期稿件中已有的标签，可保留。 |

## 4. 多版本与同日多条目

- `edition` 是排序字段，不是删除旧稿的依据。
- 同一天出现多篇不同选题时，索引逐条列出。
- 同一日期存在多篇内容时，排序最前者标记为“当日最后收录”（英文索引为 “Last collected today”），仅表示收录顺序，不表示其他文章失效。
- 内容完全相同的重复文件应在审计中报告，并由人工确认后处理。
- 自动重写产生的新稿如果不能明确覆盖旧稿，默认作为独立条目保留。

## 5. 失败稿与自动化残留

以下内容不得留在正式栏目目录：

- 只有几个字节的损坏或乱码文件。
- 以 `⚠️ 提取失败` 为主体的文件。
- 只包含工具调用过程的文件，例如 `Calling Search_in_Tavily`。
- 包含完整模型 API 响应包装而非成稿的文件，例如带有 `chat.completion`、`choices`、`reasoning_content` 的外层 JSON。
- 空索引、空正文或未完成的占位稿。

这些文件按照当前项目决策直接从工作区删除；如需追溯，可通过 Git 历史查找。

## 6. 索引

索引必须由工具生成，不手工维护：

- 根目录 `INDEX.md`：全仓库总索引。
- `Turbulence_Github/index.md`：开源项目观察索引。
- `Turbulence_Observations/index.md`：中文科技观察索引。
- `Turbulence_Observations_En/index.md`：英文科技观察索引。

索引按日期倒序排列；同一日期内按 `edition` 倒序排列。索引文件本身不纳入文章统计。

## 7. 质量检查

仓库提供两个可重复运行的工具：

```bash
python3 tools/build_index.py
python3 tools/audit_archive.py
```

`build_index.py` 负责从文章 frontmatter 重建索引。`audit_archive.py` 至少检查：

- 文件名日期是否合法。
- frontmatter 是否存在且必填字段完整。
- `series`、`language`、`status` 是否合法。
- 正文是否为空或过短。
- 是否残留提取失败、工具调用或模型 API 响应包装。
- 是否存在内容完全相同的重复文件。
- 索引是否为最新生成结果。

审计输出非零退出码表示存在必须处理的问题。
