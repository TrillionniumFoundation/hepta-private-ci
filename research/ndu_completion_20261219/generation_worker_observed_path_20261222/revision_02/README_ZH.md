# Worker 后继 v2 完整交付

运行根：/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2
源码根：/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2/source_v1

本包冻结 42 payload 加 SOURCE_FREEZE，共 43 实际装配文件，复用原 owner；Root 是唯一 host/H/ref 执行者。
唯一请求见 REQUESTS.json。旧依赖 2,268 件已有真实成功 H，本次仅复制到独立 cache，不再下载。
旧 assets、保留失败 v1、新 v2 三根全部计入。总上限 8 GiB/新根 6 GiB 是新合同，不承诺编译一定在帽内完成。
当前两次 /proc 观察是有界非原子关联观察，不恢复原 PID/PGID，不把旧 group_absent=false 改成 true。
原失败 3.6 MB RESULT 已全文核到 pin：外层 actual_expected_exit、原 command 的磁盘首错分列。

六 profile 测试与 worker-host 共同使用新 checkout/cache/target、同一个 450 秒编译窗口及原 540/580/600 秒总门。
其余四 rustc/四 worker 路径保持原检查；合计 14 项，新增六项尚无实际通过结果。
repository 的 finish 五项已由 Root 实测；本合并体的 finish 函数与其候选逐字相同，仍不能据此预告合并程序通过。
原 wrapper13 指原冻结包（含其清单）；新执行闭包复用其中 12 payload，及独立原 owner reuse patch，均逐字未改。

MATERIALIZATION_MAP.json 逐项提供 blob/byte/SHA。已有普通 ref 的三 wrapper Rust 和五 scalarization Rust 标记 f10639a7423c185d277c39a9b71375f44852fcbe 下实际源路径。
其中 529/780/713 行大源通过该普通 ref 复用，不要求新增超过 499 行的单次提交。
其余旧 Python/plan 直接复用原实际 v1 目录与原 manifest blob；不要把不可变 blob 本身说成新的普通分支发布。
PUBLICATION_PLAN.json 仅安排新 source/patch/metadata 分组；Root 应先正常 ref 核读每件复用来源，再发布新来源。
完整 overlay 与原 source/caller 不含安装、模型/AD/Native、生产采用或 decoder/MAC 物理测量。

作者只进行了文本/整文件身份/精确差分和不可变 blob 回读，0 AST/import/H/Cargo/Git ref。
