# Batch 32 独立元数据接收计划

已全文读 B31 的 ROOT_RECEIVE.py（9317 B）与 ROOT_TRANSFER_DD25.py（5900 B），再全文审 B32 的 verify_metadata.py、报告和普通修复设计。新的 receive_metadata.py 不导入它们，也不执行任何被审 Rust/Python 项目源码；它只复用已经看清的字节、分段和集合验证逻辑，在独立目录写自己的回执。

固定原树为 9b849 / 87bc796d；指定映射树为 dd25ea192c1be82044066706d38d894f74865ee6 / 7dbed7e3。正式前置保持 1543 / 1545，成功元数据核验只证明待 ROOT 接收的 1593 / 1595 候选并集。没有查询或声明实时 main 的新 tip。

## 固定范围

1. 正常 Git 全文取回的 B32 DELIVERY 118b3c24… 与本地原字相等；完整核其 36 payload、50 raw source 的 bytes/SHA-256/Git object/行数、唯一名称和来源路径。
2. 验证 source note、identity、初始 scope、fetch ledger、分类和 raw 清单的精确集合。fetch 自身零语义信用；新的 receiver 同样零额外语义信用。
3. 205 attempt 的每个原字节切片、计划、tool ID 与状态均核。201 完整段须覆盖每文件从第1行到 EOF 且无重叠/缺口。4 个截断保留零信用，7 个补读须精确拼回其原范围。
4. 补充 7 文件／8 范围保持零新覆盖；不把整文件传输当全文展示。
5. 验证 B31 正常 ROOT 原回执、完整前置集合及原树条目；重构 B32 全1593固定并集，保留旧行所有字段，并独立核剩余分类/目录计数。
6. 继承正常 ROOT 已完整重建的四文件树转换 proof，核原 root/new root、四变化路径、全部1545原 DD25行及新50不在变更集合中。重建1595候选并集，绝不把改过 blob 当旧字节迁移。
7. 下一50个762263 B路径仍未读、无重叠且零信用。完整核所有输入后像。

脚本固定15 CPU秒／30 wall秒、8MiB单文件、64MiB累计读、8MiB输出。只写本目录 actual_one；若失败保留 FAILURE，不覆盖或重放。ROOT 已明确允许本地 metadata/hash 执行，本脚本不需要或使用 H、项目测试、科学作业或 ref 操作。

输出 RESULT、VERIFIED_UNIONS、READ_COVERAGE、INPUT_POSTIMAGES 与 MANIFEST。checkcount 包含重复 JSON 键、身份、范围和集合核验，不是模型或测试数量。最终正式接受与 Git 发布仍由 ROOT 完成。
