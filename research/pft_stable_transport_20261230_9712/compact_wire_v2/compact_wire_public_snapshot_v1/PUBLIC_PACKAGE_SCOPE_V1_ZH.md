# 公开 source/results 包范围

本包从已核验的私有执行封存包逐文件选取原字节，提供全部 63 frozen
source/proof 依赖、公开来源 metadata、ROOT_ACTUAL_REVIEW_V2、完整绑定索引、
新增文件身份索引，以及唯一实际执行的 public result / seal / operator receipt。

私有原四个 sealed JSON 输入/输出文档、实际 packet、Context bootstrap、
实际 full/withdrawn state 及实际 stdout/stderr 不在公开包中。
它们只保存在私有 Library ZIP。公开 seal/结果中的长度、SHA 和 trace 计数是
公开证据，不能用来声称这些私有载荷内容已公开。

RESULTS_V2_ZH.md 是实际执行前的历史资格说明，其中 actual=0 是该说明的
截点记录。之后根代理已唯一执行 actual 并成功退出；当前实际结果以
compact_wire_actual_v1 下的三个公开 JSON 为准。没有重跑该 actual 或旧资格。
本包不另行解释数值结论，由根代理核实实际指标、撰写中文结论并发布 Git。

最终 source/input context freeze 为
178d12270a2ad48537a6e101bb77572e69a454eb212db70825bee7ff49d9ffec。
唯一 actual operator receipt 为 22579 B /
d9c03ce15b8ba04c403b0a728c766bfe28b845d348725a189b96c5ef46a59e7e。
ROOT_ACTUAL_REVIEW_V2 为 3745 B /
968472124769b93d8c1488a1dbceffe8125e8cada3429ae6568b8675f62d765f。

源报告中的 16 原 binding 控制和 6 cleanup 补项是两次独立资格；
mock 使用的 CPU/RSS 不是实际资源测量。完整真实资格/执行成本保留在各自
operator receipt。此打包步骤只做文件选择、hash、ZIP 和字节核验，
没有新的 encode/decode、ledger apply、模型 forward 或候选构造。

PUBLIC_PACKAGE_MANIFEST_V1.json 列出本包全部成员原长度和 SHA；
SOURCE_INPUT_BINDINGS_V2.json 列出完整 75 keys / 71 paths；
NEW_FILES_IDENTITIES_V2.json 单列新增 wire 文件完整身份。
