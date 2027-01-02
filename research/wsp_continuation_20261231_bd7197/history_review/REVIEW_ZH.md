# R33 整包历史归档独审

方案和十一件历史索引通过。九个分片的原字 SHA-256、4,015 个唯一正常路径、94,745,713 B 合计，与未截断的原 Git study tree 全部一致。原 1,092,337 B 总清单全文读回并核 SHA，其 4,014 条文件声明与分片一致；总清单自身为第 4,015 项。未再次下载全部历史 payload，不能冒称又做了全量原字审计。

原 commit b16cf4f034fb422453d6751b27ba4113c2708f7d 的 root → research → study 链，实际指向 tree12053959c7fb9d0b1d78c66a7ec2ec8679dfb561。选定 main16b5b0e18cf217077402a5523f6c42deb2c5db6f 无此 study。保留旧父并将其他路径完整取自 main，可保持历史可达和上游修复；最终合并对象尚未提供，不能把方案当已实施。

已全文读固定 main 的大小门、比较范围脚本及两个工作流。大小门检查 BASE 到 HEAD 的新增/修改路径并读取 HEAD:path，限 512,000 B；PR 比较仍要求准确确定性合并与完整历史。原历史 38 个超限 blob 包括旧总清单；新索引最大 140,273 B，无超限。方案不修改规则、allowlist、范围选择或 required 汇总。原 blob-size-policy/codespell 和其他适用 CI 仍须在最终测试头真实通过，不能预报绿色或宣称每个研究程序自动执行。

整包归档保持旧 freeze/manifest 原字，并避免在当前目录留下半套历史 reader。原大对象仍在可达父历史，完整 clone 历史体积不会因此缩小。索引也不授权重放完成或 UNKNOWN 的任务。

[原完整 study](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b16cf4f034fb422453d6751b27ba4113c2708f7d/research/wsp_continuation_20261231_bd7197) 与 INDEX 的原路径、总清单及九分片足以导航。恢复应在独立目录取得精确 commit 的完整包和依赖，再核旧 freeze。原私有 Library 输入、主机绝对路径和运行时仍须原绑定；Git 索引不是可直接执行的环境。

本次确认的是方案和历史索引，不是最终 R33 源闭包、最终 merge 或 CI 结果。实施后仍要检查真实双父/旧父可达、study 外逐树等于选定 main、每个当前 R33 包闭合和适用 CI。分支合并双父与 GitHub PR 测试虚拟合并是两个对象，不能混称。

无 ref mutation、原字修改、CI 派发或科学执行。完整量化检查与来源分别见 INDEX_VALIDATION.json、PINNED_TOPOLOGY.json 和 SOURCE_REFERENCES.json。
