# 湍流手记 · Turbulence

**被理解的复杂性**

这里是 Lyra Celeste 的技术观察归档。AI 与科技资讯按日期存放，开源项目观察记录工具解决的问题、实现方式和使用中的取舍。隔一段时间再翻回来，能沿着同一个模型、产品或项目的名字回看变化。

## 阅读入口

先从自动生成的总索引进入：[INDEX.md](INDEX.md)。

| 归档 | 内容 | 索引 |
| --- | --- | --- |
| [科技观察 · 中文](Turbulence_Observations/) | AI 研究与产品进展、算力基础设施和科技行业动态。 | [索引](Turbulence_Observations/index.md) |
| [GitHub 开源项目观察](Turbulence_Github/) | 开源工具与工程项目，关注它们的使用场景、实现思路和局限。 | [索引](Turbulence_Github/index.md) |
| [Technology Briefings · English](Turbulence_Observations_En/) | English-language briefings on AI and technology. | [Index](Turbulence_Observations_En/index.md) |

> 目录 `Turbulence_Github` 于 2026-12-06 由早期拼写 `Turbulence_Gitgub` 更正而来。

## 仓库结构

```text
.
├── INDEX.md                       # 全站自动索引（生成文件）
├── ARCHIVE_SPEC.md                # 归档、元数据与质量规范
├── LICENSE                        # CC BY-NC-ND 4.0
├── Turbulence_Github/             # GitHub 开源项目观察
├── Turbulence_Observations/       # 中文科技观察
├── Turbulence_Observations_En/    # 英文科技观察
└── tools/                         # 标准化、索引与审计工具
```

## 归档规则

每篇正式文章都带有 YAML frontmatter，至少包括：

- `title`：展示标题
- `series`：所属栏目
- `language`：语言
- `date`：内容归属日期
- `edition`：当日收录次序（早期少数遗产文件可能没有）
- `status`：正式发布状态
- `archive_id`：稳定归档标识
- `excerpt`：索引摘要

完整规则见 [ARCHIVE_SPEC.md](ARCHIVE_SPEC.md)。索引文件由工具生成，请勿手工编辑。

## 维护命令

本仓库只依赖 Python 3 标准库，无需安装额外包。

```bash
# 检查标准化脚本是否会引入改动；不加 --dry-run 才会写入
python3 tools/normalize_archive.py --dry-run

# 重新生成根索引与三个栏目索引
python3 tools/build_index.py

# 审计文件名、frontmatter、正文完整性和索引新鲜度
python3 tools/audit_archive.py
```

建议每次新增或修改文章后依次运行：

```bash
python3 tools/normalize_archive.py
python3 tools/build_index.py
python3 tools/audit_archive.py
```

审计返回非零退出码表示存在必须处理的问题。

## 查阅往期

归档以 Markdown 保存。除了索引，也可以在仓库内搜索项目名、产品名或关键词。浏览项目观察时，可以从条目附带的仓库地址和参考链接继续读源码或文档。引用资讯中的数据与结论时，以原始发布为准。

## 版权与转载

除另有说明外，本仓库文字内容采用 [CC BY-NC-ND 4.0](LICENSE) 许可：

- 必须署名「Lyra Celeste / 湍流手记」并附上原文链接；
- 不得用于商业目的；
- 不得发布修改后的版本。

第三方项目、图片、商标、引用材料及其原始链接的权利仍归原权利人所有。
