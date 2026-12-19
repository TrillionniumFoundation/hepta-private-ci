# HIA 在全局 NDU 多模态控制中的落点

本记录在纽约日期 2026-12-16 重新读取了 HeptaRuntime 的实际 HIA discovery manifest、backend、target 和 validation profile。完整机器可读观察见 [hia_runtime_profile.json](hia_runtime_profile.json)。这是当时配置的 profile，不代表所有 HIA 分支或未来能力；本次读取没有运行新的原生程序。

## 当前可依赖的接口

当前 catalog 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，后端 profile 为 `hepta.hia.program.direct-linux-x86_64.v1`。外部 ABI 只接受 integer/bool scalar inputs，至多返回一个 scalar/unit；目标为 Linux x86-64 / SysV AMD64。该 profile 支持整数计算、比较、select、内存/借用、buffer/chain 和 call。它声明 direct object emission 不调用外部 assembler，shared output 使用 GNU ld；同时明确 self_hosted=false。

独立原生 refinement 只覆盖给定 profile 内的单 unsigned scalar、acyclic function，且受 operations<=64、blocks<=16、参数字数<=6 等限制。证明绑定实际 retained Core/object/final ELF 与假设；一般 Core-to-machine refinement 仍为 unsupported。不能把这些局部机器码性质扩大为完整随机生成器、全模态模型或任意 HIA 程序的安全性。

## 对本研究的实现分工

| 层 | 可立即继承的工作 | 必须另外完成的验证 |
|---|---|---|
| 预算与停止 | emission reserve、动作可行域、整数资源账本、STOP 准入 | 精确动作/模态索引映射、溢出与边界、实际 decoder 结算 |
| 有限动作控制 | 有界固定点递归 backup、候选值比较、状态版本绑定 | 与所选 NDU backup 一致，量化误差及 solver 总成本 |
| 神经概率核 | 当前 Torch/NumPy fixed-gap law 作为第一阶参考 | 当前 profile 没有浮点 exp/log/erfc opcode，不能直接承诺 reset-law 原生重写已可运行 |
| 大型模型 | 调度已验证的模型与权重版本，保留共同状态与资源约束 | tensor/GPU/NPU 后端、自然模态 encoder/decoder 和训练闭环 |
| Agent 代码优化 | context/objective/workload/budget → candidate → verify → emit → evaluate → conditional adoption | 每个实际目标的质量、速度与全成本；保留较慢或失败候选 |

主仓 main 的 NDU Q32 和研究分支的 HIA reserve/NFE admission 记录已经提供预算执行的积木。训练桥的下一步应保持 `(N,U=b-V)` 固定支持、`dV/db=1`、联合 law score、广播求和和一阶阶数契约，再选择真正支持相应数值运算的后端。借助外部 Torch/Rust 调用可以形成混合实现，但必须标明调用边界，不能据此声称整个训练核心已经由 HIA 原生实现。

## 数值误差怎样进入全局目标

若所选离散 Bellman 算子对 continuation value 的统一 Lipschitz 常数为 q<1，每步固定点/数值实现的统一误差不超过 epsilon，且动作可行域与终端结算保持一致，则长度 H 的 value 误差有界于

`epsilon * (1 - q**H) / (1 - q)`。

这是由逐步误差递推直接得到的条件结论。q=1 时改为 H*epsilon。浮点与整数之间的溢出、饱和、动作切换或错误预算可以破坏上述前提；有限样本训练 MSE 也不能直接替代统一 epsilon。因此原生迁移需要比较同一状态、动作和成本口径的值及实际决策，而不只是比较一个 kernel 的速度。

## NDU 可以控制 Agent 的宏观优化行为

NDU 的控制动作可以包括选择更低成本的执行方案、搜索不同资源分配、请求更多验证或保留当前权重。这样的优化应把模型调用、工具、构建、候选评估和部署代价计入同一资源账本。manifest 对未知外部成本明确要求 null/incomplete，而非当作零。

采用候选必须绑定预期 generation/epoch 和已验证的候选字节；回滚只能恢复以后使用的版本，不能撤销已经完成的外部 I/O。这个机制适合可回滚的模型/代码候选管理。它提供执行和审计基础，数学上的最优控制、自然任务收益和相对其他后端的效率优势仍需相应证明与测量。
