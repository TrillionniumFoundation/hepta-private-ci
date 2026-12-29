## 二十四、外部可行性、信息价值、完整原生结果与新增边界

本节记录截至研究提交 `eff2d8d1391c75e60ee0434ca5a40609d4435a09` 的增量。main 已整合固定 `a2ec74eec54f9f2f5802e7535e8ba8601e2988ea`；前述历史身份保持不变。

### 24.1 外部 CE 可行性优化的完整负结果

完整外部 pooled CE 梯度已经接入真实 400 维图。新方法先修复相对同输入 Emit3 的可行性，再允许受约束 NDU 更新，保留两种目标的区别。r3 实际完成八段、32 次修复更新、65 次 fit 评估；终态为 `restoration_budget_exhausted_without_feasibility`，可行 NDU 更新为零。训练、选择和评价均保留原头、初态、费用与门槛。

| 64 行评价上的固定候选 | pooled CE | NDU | 平均 work |
| --- | ---: | ---: | ---: |
| Emit3 | 0.5150767327668339 | 0.5150767327668339 | 3 |
| 动态 anchor | 0.5041233149118083 | 0.45068519267247886 | 24.457267395507476 |
| 修复 update32 | 0.5045378173751406 | 0.4510152662102118 | 24.453050001401763 |

末次候选相对 anchor 提高 CE 约 0.0004145025，仍比 Emit3 低约 0.0105389154。32 行选择集保留 Emit3，评价没有重新选择。fit16 沿用原字节；selection/evaluation seed 为 20261225042/20261225043。未达到可行性入口的后续候选没有被制造出来。

新工作共 79 次完整树、5 次 Emit、488,960 row-ticks、32 次外部反向和 640 个 QVI 段反向。旧已执行的 84 次有限差分未重跑。八段训练约 43.69 秒，十二阶段约 56.88 秒，监督器组约 78.99 秒；这些均不是研究会话时长。

原 journal 参数冲突的首轮失败、已完成的梯度资格和科学前缀原样保留。r3 源于 `3f7b3450a43544e44a2bde86a1a76c3eb901e816`，清单为 `7c274ba20cd2455569b4d0bed76605b77d7bc35d9a792555872e27520f90abd6`。本轮明确使用 128 MiB 本地运输门，不改变旧轮超过 32 MiB 的失败。root 核验十二个原 ZIP 的 21,105 载荷、10,080 条路径、212,160 个初态/Emit F64 字及 6,456 个冻结参数字。[完整结果及原 NPZ](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8efb440f787c28bffaf5e0adbe3145badeb5ee79/experiments/multimodal_output_portfolio/external_feasibility_dynamics_20261225/results/complete_7c274ba2_20261225)

这说明本次补齐外部梯度仍不足以越过原门，尚不能推出全部 78 维合法参数都不可行。

### 24.2 固定头上界与信息价值

固定头外包络证明已独审：从实际 boundary 更新和值域得到各深度状态盒，再以固定头、联合目标原子、精确 simplex LP 和完整 4/22/40 对 Emit3 的费用得到指数矩下界。真实 F64 排除还需 raw 概率归一化、libm/BLAS/归约、MSE 和最终打分的统一方向误差合同；MPFR 正确舍入与有限差分都不能自动替代它。当前仅有条件证明，严格数值包络尚未执行；正在实现仅读取原 fit16 保存字的实数尾部区间程序，零模型、零 selection/evaluation 读取。[外包络证明及独审](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/377b5a654cb910c1fc79fecbcdfc18c0cd4aebeb/experiments/multimodal_output_portfolio/frozen_head_outward_enclosure_20261225)

信息价值推导区分完整 X 条件下的理论 oracle 与廉价 Emit3。给定 X 后独立于目标 Y 的内部随机 rollout 不创造新目标信息；但 oracle 可能计算昂贵，所以这不否定受预算约束的同输入 refinement、表示学习或更强输出头。存在明确通道 K(o|y,s) 时，事件概率与后验分别为 p(o)=ΣβK、β'=βK/p。完整反向需包含事件项、后验归一化中心项及后验到 child dynamics/terminal 两条路径；固定通道参数不代表 K 对状态的导数为零。

纯符号相消例证明：最终输出不使用观测时，事件项和后验项恰好抵消，漏一项会产生伪梯度。该完整导数还须进入原立方隐式 NDU 的反向。既有 joint_adjoint 原语被保留并复用；当前正在实现真实 parent16-tick→付费二元模拟观测→两个 child16-tick 的最小接线资格，不把新信息 law 当旧无观测类的性能结果。[信息价值与 Bayes 反向](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/596533a3467f54a8f409a167d5bc5272949d6c76/experiments/multimodal_output_portfolio/information_value_and_belief_20261225)

### 24.3 HIA 与 Rust 全 400 维状态的首次资格

新 cap40 profile 的源码在执行前发布为 `ff2a3a1c5882a8f931863ec4c6b67c8b066b6f0b`。九个新增 Rust 测试通过，365 个旧测试被筛除；180 请求含 172 正例及 8 拒绝/故障例。HIA ELF 实际进入并返回 352 次，Rust 完成 2,832 tick，总已付 work 为 3,884。root 独立重比 146,424 个保存的状态/头坐标，最大缩放误差 1.3877787807814457e−16；从原始记录重建了 176 个 session、全部 work 与已提交 tick。失败例保留已付成本和最后合法状态。

HIA 当前执行 floor_actor(u8)→u32；encoder、初始化、innovation、16-tick 段和 paired head 由 Rust F64 执行，Python 只处理 stdlib 传输和保存证据。本轮没有在线 NumPy 物理 forward。成功费用为 4/22/40，逻辑 work 不等于硬件时间。每个上下文保存 F64 质量的 fsum 为 1.0，其精确有理数总和为 1−2^-62，二者同时保留。

136,200,114 字节完整母档含 1,488 载荷加清单；内部 native 原档含 292 载荷加清单和完整 256,409,600 字节基线 TAR，root 与执行代理分别验证 SHA/CRC。规定的 scoped fix/fmt 完成，独审全文覆盖 1,179 行差异；除排版/排序，仅在立即返回分支去掉冗余 state.clone。tested 二进制 c0f588d4… 未变，最终源没有重编或重测。收尾第一次编排的 TypeError 发生于任何 fix/fmt 前，原失败保留。

该有限 profile 的 HIA 整数控制与实际 Rust 状态接线已验收；纯 HIA F64 全模型、学习收益和加速仍开放。现部署 HIA catalog 的浮点/向量能力另行只读核对，历史独立 F32 profile 不能代替当前入口能力。[原生完整结果与 root 回读](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/eff2d8d1391c75e60ee0434ca5a40609d4435a09/experiments/multimodal_output_portfolio/hia_rust_floor400_20261225/results/qualification_v1)

### 24.4 精确优化子问题、缓存与执行保全

精确 box-QP 首次有限资格完成 31 次求解，含 24 个有效及 7 个无效输入；12 个固定 fixture 实际维数至多 3。Fraction KKT、独立面枚举、可行混合和曲面回溯均保留。它尚未进入本轮 78 维真实模型优化。[QP 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5fa680e4071d2bd36e6c59541c42fef596f7985b)

缓存/完成后查询索引首轮保留 5 个 fixture、41 根、76 记录、1,054 查询；相同逻辑计费下 classic 58 与 reuse 10 次实际内核，48 次命中。原最终 Fraction→JSON 失败没有重标为成功，全部数值前缀保留；两行维护只运行六个纯 JSON 合同。31 节点可有 65,536 个互不支配政策的反例仍成立，缓存没有消除指数前沿。[首轮与回读](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4213b5e2a85aae445ac137274288559211641add)

ACT 返回/WSP 超时保全的十个虚拟返回与四个进程案例通过，实际模型调用为零。字节先落盘再语义校验；TimeoutExpired 原字节与后来完整捕获分开保存。后审发现日志 I/O 后缺少最后启动检查，独立 v2 在 Popen 紧前重读时钟；三个新 fake-clock 案例调用数为 0/1/0，旧 10+4 未重跑。该门属于观察时点准入与等待记账，不是父 I/O、调度和进程创建的硬实时保证。[首轮保全](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e5a3ad8d09d1479b1edd16e15673c85ad88481fb/research/wsp_continuation_20261225_3b67/evidence_retention_results_v1)、[v2 三个边界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/377b5a654cb910c1fc79fecbcdfc18c0cd4aebeb/research/wsp_continuation_20261225_3b67/evidence_retention_executor_v2_results)

### 24.5 新主线审计与当前开放项

main d6fe→a2ec 的 36 路径已审读并原样合入。ACT64 与可变 A/B 的排除限定于固定旧缓存、额外精确范数门和条件 F32 算术；约 183 倍是修复既有错误的必要预算下界，不是可行候选，没有自动扩预算。两个 law 的 437 条聚合边中，432 条精确为零、5 条终端残差非零；否定特定节点势，不否定全部共同策略。新终端缺陷 LP 仍是固定 hinge=(1,1) 的未执行设计。[增量审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8310788ed5a2bffd75abc18f0131d6f93329af96/experiments/multimodal_output_portfolio/main_a2ec_audit_20261225)

当前继续并行实现严格实数尾部包络、400 维观测/Bayes 全反向、HIA 最小可执行核心。2026-12-25 19:00:03 UTC，eff2d8d1 的九个 CI 检查均 queued、conclusion 为空。最近正常资源观察仍为 Colab 0/3 ready（AUTH_KEYRING_LOCKED）、Kaggle 0/3 ready（HTTP_ERROR）；本地实验没有被称为云实验，未绕过账户控制。

自然全模态实际收益、未见数据、基础模型规模、条件律校准、普通产品装配、完整浮点 HIA 与全局优化仍需继续解决。全部原目标和二十小时持续研究要求尚未宣称完成；没有创建周期续研任务。
