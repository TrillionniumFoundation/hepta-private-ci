# 冻结来源清单的显式更正

访问日期：2026-12-30。

v1 的 `source_manifest.json` 将 Git commit SHA 误填到了 `tree_sha` 字段。该文件已经嵌入正式提交的 v1 payload，因此保留原始 bytes，SHA-256 为 `18f7faf5e2aa2334b87446ab3399f6f455dae560245deb2efc12fa6878137964`，不覆盖或追溯更改。

已直接取得官方 Git commit 对象：

https://api.github.com/repos/y3nk0/weight-space-programming-study/git/commits/82a218c340b4ba32b5f224d552100090cd70a69e

| 标识 | 正确值 |
|---|---|
| Git commit | `82a218c340b4ba32b5f224d552100090cd70a69e` |
| Git tree | `2e5f9ece62d4fb5d623c827b79c104d87bf72ce9` |

官方响应原文保存于 `official_git_commit_object.json`；更正投影为 `source_manifest_corrected_v2.json`，其中记录原文件摘要、错误字段、官方证据摘要和来源 URL。文件列表、每个 blob SHA、每个文件 bytes 完全不变。

v1 runner 用 commit 与逐 blob 摘要验证实际代码；`tree_sha` 不是该 runner 的执行分支或文件读入依据。这项元数据错误应被披露，但不能据此声称已经执行的代码被替换。v1 实际仅运行到准备阶段，未进入模型前向。

v2 协议引用新的更正投影，保留相同科学数据、模型、delta、评分、随机种子及预算。除来源元数据外，v2 的代码修复仅将准备脚本的 `event(name, **fields)` 改成 `event(event_name, **fields)`，解决记录文件名时重复传入 `name` 的已观测异常。
