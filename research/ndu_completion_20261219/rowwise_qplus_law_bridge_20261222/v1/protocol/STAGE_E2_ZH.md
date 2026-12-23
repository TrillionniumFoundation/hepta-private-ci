# E2：metadata 与单 worker 入口（SOURCE ONLY）

prepare_identity 与 run_once 分开。两者在 main 入口开始计 wall/CPU；解析参数之前发生的进程启动或语法失败由真实 H 请求/终态保存。任何源/文件/首次导入失败均保持实际失败，不因没有科学记录而宣称成功。

metadata 固定 SOURCE_PLAN、bootstrap SHA、root/output/cache。只执行标准库身份检查与 AST literal PLAN 读取；运行时与原 V3/q+ 保存证据前后相等后，才 create-only 写 RUNTIME_EXTRA 和 SOURCE_FREEZE。没有 NumPy/Torch import、数组解码、模型构造、q+ 编表或数学资格调用。其部分文件在失败时原位保留，不能补写假完成；metadata H 实际 exit 0 与完整 streams 另行保存。

worker 的首次科学导入先通过 E1，显式设置固定 source/reference/SITE。导入后核 NumPy/Torch entry、PCG64/SeedSequence 实际 module 路径和 `fegetround()==0`。这只是核 RNG 实现身份；本轮科学没有抽样，不声称库初始化没有内部 RNG。

run_bridge 仍按原 A–D：先模型加载与 30 个有向真实选择路径；精确 seed/arm/route/input 组合门成功后才解码 targets/labels；随后 1536 行完整 counterfactual law 审计。每条 live 路径只执行所选 refinement。模型所有参数/缓冲和 observer binding 的恢复由原完整身份检查证明，不能用无条件布尔值代替。

科学入口的合作 deadline 是实际 launch monotonic + 900 秒，固定 1 Torch intra/inter-op thread；owner 和 H 的外部限制另见 E3。每个 phase 进入/返回都检查 deadline 与 64 MiB 剩余空间；不能宣称任意阻塞函数可被合作检查抢占。源与输入首末检查同样计入这个 child 时间窗。

worker 的 passed 只表示固定计划执行、算术一致性与证据写入完成；不要求三个 seed 的 transferred lower 全为正。`all_seed_bridge_positive`、每 seed gate、逐行负项、质量/费用变化另行保存。矛盾、身份或 I/O 错误直接失败。不得用 pooled 值替换独立三个 seed 的门。

`RESULT.json` 的 `io` 与 `elapsed_before_result_*` 是最终 RESULT 写入前快照。DRIVER_RESULT 的 `before_final_artifacts_*` 也在其最终写入前。collector 最终 stdout 的 `closed_artifacts` 才覆盖 RESULT/MANIFEST 写完及最终文件 hash；H 终态再覆盖进程退出与双流关闭。这些嵌套窗口不得相加，也不是无记录的部署延迟。

DRIVER_RESULT/MANIFEST 最后写入或 flush/fsync 出错会使真实进程非零，即使先前内存或部分 JSON 已写 `passed:true`。成功必须同时要求实际 child/outer/H exit 0、完整 streams、最终清单和 E3 的保存结构核验；部分 JSON 不能替代实际退出。
