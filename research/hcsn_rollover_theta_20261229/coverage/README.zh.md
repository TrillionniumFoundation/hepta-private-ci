# 固定 main 快照的覆盖证据

本目录绑定 `TrillionniumFoundation/hepta-private-ci` 提交
`26b5b860643ba82f8ce475b364257d4a92e355b2`，树
`a474b0d5f624ec256488648ec7c3bd5122c76e6d`。它是本次审计的固定 main 快照，
不把后续提交自动纳入已经完成的内容扫描。

## 已完成范围

全树包含 22,789 个文件条目和 3,159 个 Git tree。声明的 UTF-8 后缀／大小范围内，
19,777 个路径、18,902 个 unique blob 全部完成字节读取和 Git blob SHA 校验，
未读 0，非文本 0。每文件上限为 2,000,000 字节，后缀集合完整记录在
`CURRENT_CENSUS.json` 的 `eligible_extensions`；本轮没有因大小而排除的匹配后缀文件。

其余 **3,012 个路径仅完成元数据盘点**，包括 `.sql`、`.bazel`、`.snap` 等文本格式；
不能将它们统称为二进制，也不能声称已经进行内容扫描。主题匹配为检索索引，
不代表逐文件语义正确性证明，更不代表全部 HCSN 研究 blocker 已闭合。

## 文件分工

- `CURRENT_CENSUS.json`：覆盖计数、范围、最终阶段状态、历史错误及输入／输出摘要。
- `remote_tree_sizes.json.gz`：完整固定树路径、类型、大小和 Git blob 身份。
- `CURRENT_TEXT_MANIFEST.json.gz`：已读文本路径、Git blob、SHA256、字节／行数和主题。
- `CURRENT_SOURCE_INDEX.json.gz`：上述 manifest 的非空主题子集。
- `blob_metadata.txt.gz`：原执行时本地对象可用性输入；不声称其他机器也具有这些对象。
- `audit_current_main.py`：原执行扫描脚本，保持原 SHA256。
- `CURRENT_CENSUS_SUMMARY.md`：原完成摘要，保持原字节。
- `CURRENT_SCAN_VALIDATION.json`、`CURRENT_SCAN_CACHE_COMPACTION.json`：元数据一致性与归档读回回执。
- 阶段、中断、损坏元数据行和归档事件压缩记录：保留执行与恢复历史。
- `audit_current_main_initial_executed.py.gz`：首次中断执行所用版本，供核对其原脚本摘要。

完整 `CURRENT_SCAN_CACHE.jsonl.gz` 不在本发布包中重复保存。已经检查其 18,902 条记录：
仅含固定公共仓库路径／blob 元数据、摘要、主题和执行来源，所有 blob 与路径均属于该固定树。
每路径内容摘要已在 text manifest 中，完整 cache 的原 SHA256 和读回记录仍保存在回执。
回执／原 SUMMARY 引用该未随包发布的 cache，不表示其 payload 位于本目录。
本目录不包含原始仓库文本、模型权重或新增训练数据副本。

## 复核与复跑

先按 `PUBLICATION_MANIFEST.json` 验证本包文件 SHA256，再比较完整树、text manifest
和主题子集的路径集合、blob 身份、字节数与统计量。要独立验证源码内容，需要从固定提交
重新读取对应 blob；仅凭索引不能重新证明其语义。

扫描脚本保留了原执行环境的路径布局和受信 CA 配置。若重跑，应在独立、可写的运行目录
复制两个压缩输入，并明确将脚本模块的 `ROOT`、`CACHE_PATH` 和 `REPO` 指向该运行目录、
新缓存及实际 Git checkout；同时采用有效的受信 CA。不要直接在本发布目录执行并覆盖
同名证据。脚本支持压缩缓存及每阶段远端对象上限；返回 2 表示仍有未完成对象，返回 0
才表示全部声明对象完成。不得关闭 TLS 校验。

本次一次运行中断留下元数据残片，恢复后对应对象已补齐；归档时的空间与连接恢复也保留
在事件记录。最终 scan、压缩和读回已经完成。`elapsed_seconds` 的 173.99 秒仅属于最后
一个续跑阶段，不能作为全程耗时。

本目录准备完毕本身不构成远端发布成功；GitHub 提交由主任务另行执行与读回。
