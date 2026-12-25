# 最新细胞研究增量核读：固定三条研究尖端

日期：2026-12-25，America/New_York。本文只更新下列固定窗口，不替代全仓审计，也不把三个非累积分支拼成一条已通过的产品链。

| 研究线 | 已读基点 | 本次固定尖端 | GitHub compare 元数据 |
| --- | --- | --- | --- |
| NDU output | `2da76ba2706f226b9183ca3a16e3c7d138e5cf9d` | `9733331d821574d7f718f61cf384b88b87ac04c9` | ahead 43；返回 300 个文件条目 |
| NDU completion | `693c36af535b4dbaa6a2e7705b5eebf04da4392b` | `ca146412b2d949a075e1ea6011d8af2dfcd38d2d` | ahead 63；返回 240 个文件条目 |
| WSP evidence | `f414ff100fadc8b06df914f1b66d77802e781825` | `6ef3fd2293772f93f3978711d4a3821199a37785` | ahead 5；返回 300 个文件条目 |

两份 300 条响应可能达到 API 文件上限；本次采用 compare 元数据、固定路径正文、独立核验汇总和相关 Rust 源码定点阅读，不宣称枚举完每个改动或重跑实验。未读取封存敏感原件、原媒体/逐例目标数组，未访问本轮正在冻结执行的 R3 数据。主线和新 HCSN 的另一次增量审查不混入本文。

## 1. 对细胞进度判断的实际修订

| 范围 | 本增量能确认的进步 | 尚不能推出的结论 |
| --- | --- | --- |
| PERC／共享输入 | completion 新增由原 `SharedFeatureBatchV1` 到原 generation session 的身份绑定源码 | 新 encoder 训练、已测通的自然模态 decoder、默认产品入口接通 |
| PRED | 新联合目标/可见事件律的 Bayes VJP、有限终端求解及完整状态适配通过合成数值资格 | 现实后验已学得或已校准；新独立域上的预测品质提高 |
| CTRL | 固定真实保存表的整策略 LP 和输入条件组合有严格目标改善；新增 critic/tree 有真实拟合参数 | critic/tree 带来净控制收益；有限表最优等于神经策略或全局动态最优 |
| LEARN | 完整局部求导负对照更充分；WSP 生成真实候选 F32 head，强 PGD 对照也真实执行 | 已证明无需梯度、超越充分优化的训练，或改进器跨代能力持续增长 |

其余细胞维持各自已有证据范围。本增量没有把七个角色在同一 ordinary Agentd、同一参数世代和同一外部评估下全部闭合，也没有建立 RSI 的持续净收益证据。

## 2. NDU output：新控制参数存在，净收益仍为负结果

本节CE指certainty equivalent（确定性等价效用，越高越好），不是分类交叉熵。

风险 critic 的两种固定目标各拟合 96 个系数和 30 个归一化量，使用每 seed 的 384 fit / 128 calibration / 256 development 行。它们复用冻结生成器，**新增生成器更新为 0**。两个 seed 的九候选校准都选 `static_Emit`。seed71 风险 critic 的开发 CE 为 0.796343332302064，高于均值 critic 0.795445010136258，但低于静态 Emit 0.798020983329097；对应差值为 +0.000898322165806098 和 −0.0016776510270328。seed17 两 critic 路线相同且都低于 Emit。每 seed 实际记录 7,040 PNG、3,456 UTF8 输出，新增 tick-examples 分别为 110,688、111,808；毫秒级 ridge 求解不能替代这些实际计算及历史生成器训练成本。[O1]

后继付费树已完成两个真实 seed，不能继续引用早期“真实执行待进行”状态。十一候选校准仍均选 Emit，选择后的增益为 0。seed17 的均值树零分裂，物理路线等同 Emit；风险树相对 Emit 的 CE 为 −0.000820756793。seed71 风险树、均值树分别为 −0.004484300531、−0.005091959437。只从保存结果扣除树比较费的代数上界仍未得到正净收益，不能冒充重新执行的零费候选。新两树合计实际 1,536 输出上下文、2,128 tick-examples、1,538 内部比较，两个 seed 外层耗时分别 10.795230、16.237230 秒。这是看过旧负结果之后、沿用既有开发数据的探索性修订，不是独立确认。[O2]

新增 stage142 入口回顾了 All8 32 模型与连续份额 12 模型，但这些不是本窗口新增训练。对 `2da76…` 和 `973333…` 的两个 `results/colab_cohort_v1` 目录作固定 ref 元数据对照，全部六个直接子项的 Git SHA 相同，包括两 seed 子树和 `training_summaries`。All8 的 `PUBLIC_COHORT_RECEIPT.json` blob 为 `b0046f89b81d4e57301f96fafeede5714a5fb87e`，连续份额为 `a55eff903cfcb3737d659cf3703aa84d6f6997e4`，两个 ref 均一致。因此可保留历史真实训练，却不能把新增汇总文字再计作新 44 模型。[O3][O4]

### 数学及执行资格的新增范围

- 有限终端求解器：92/92 两步长差分通过，最大缩放误差 `1.30016997168525e-10`；24 项核前拒绝、4 项数值拒绝。完整有限迭代链、错误使用驻点 IFT、漏掉输入到目标律链均有负对照。它给定有限联合律和自由终端输出类，尚未证明真实 decoder 可达输出域或自然媒体收益。[O5]
- Bayes/联合律接口：100 次方向比较对 110 位 Decimal 参考，最大缩放误差 `1.4101517541165611e-11`；32 次稀有事件比较对 400 位参考，最大相对误差 `4.5264613332668466e-14`。它明确保留概率与 posterior 两条路径；真实数据行、媒体调用和训练更新均为 0。合法可见信息与总体后验校准仍是调用方/后续学习的责任。[O6]
- HCSN 完整状态适配：48 次差分，最大缩放误差 `1.472220738505342e-11`，5 个漏链负对照、29 个拒绝；实际调用原 QVI rollout/step/pullback 和原 joint terminal。输入、目标律和观测核仍是合成 fixture，资格检查 generation 1 continuation，不是从初态展开的完整两层 recursive root。4.634287 秒及 10,752 forward tick-examples 是整份资格的费用，不能当作单次推理费用。[O7]

### HIA 原生：两个小核已实际通过，完整模型接线未闭合

`route_quote_cap39` 与 `finite_binary64_le` 都完成 Core 准入、shared ELF、encoding check、独立 lowering refinement 及冻结负载评价。每核 256 个输入，由同一不可变 baseline/candidate 各执行一次；总计 **1,024 次 native + 1,024 次 VM 调用**，返回与预先冻结 Python 合同一致。baseline=candidate，结论是 unchanged，没有性能改善。[O8]

预算核穷举 u8；binary64 位序核只覆盖 16 位模式的 256 配对，不能称全 `2^128` 输入穷举。五条 SMT 查询的 refinement 结论限定于明确 Core/x86/ELF 模型、caller/loader 假设；当前安装 profile 仍是一无环标量函数、最多 64 ops / 16 blocks / 6 ABI words。完整 F64 critic、400-state 消费和 `Prepared400` 一次初始化后连续执行接口仍未由此实现；不得把这一标量资格等同于本目录的矩阵 ABI 或 ordinary native loader。

同一固定尖端中的 `RESEARCH_BLOCKERS_20261225.json` 仍把树和这两个核写成进行中，stage142 也早于上述最终结果。本文按相应 `RESULTS_ZH.md` / 实际资格汇总更新有限状态，保留这种文档时点差异，不把其他开放项一并关闭。[O2][O8]

## 3. NDU completion：真实有限表改进与尚未实测的接线源码

旧 `693c36…` 的入口是 V45；新 `ca1464…` 为 V47。新七固定终点在同一环境完整重评分，汇总核读确认 23 源文件、25 输入首末一致，所有终点参数及 buffers 未改变；实际 `4,877,975,872` forward linear MAC，训练、reverse、随机采样均为 0。它补齐真实评分证据，没有产生新一代神经权重。[C1][C2]

在 P1078 / C512 的固定 binary64 表上，七列整策略 LP 选 mean600 约 0.8644809293801553、full_root600 约 0.13551907061984472，其余为 0。P 平均风险 moment 从 0.1802862628785541 降至 0.14333698414003382，降低 **20.4947832123%**；C 上 2,048 项共同分布约束及 512 项原始 MAC 约束通过。BigInt primal/dual 的 gap 精确为 0，给出该有限目录唯一最优；一次 LP 的 464,848 次计数整数操作、13 determinant、159,708 次浮点操作必须与上述重评分成本分别保留。[C3]

合法可见 `x[64]` 将请求分为两状态后，12 变量组合进一步达到 moment 0.14332318459899082，相比最佳固定比例绝对改善 `0.000013799541043015738`，即约 **0.0096273416% 的表内 moment**。18,951 项 constant-collapse、2,062 原始/bound 行、512 raw MAC 行及同 μ ratio 检查通过；目标/标签不作为 gate 输入。这里的 20.49% 或 0.0096% 均不是通用质量或独立测试集提升，历史 validation 暴露仍保留。[C4]

固定比例 Q32 票数验收已经通过：mean600 3,712,917,320，full_root600 582,049,976，总计 `2^32`；相对精确目标损失 `9.363041015764065e-14`。其 `physical_mixture_verified=false`：物理 ticket 来源、条件版本整数分配、内部 soft law 量化和全部执行成本仍需实测，不能把保存表验算写成已经运行的随机 dispatcher。[C5]

新 `codex-rs/hepta-infer-worker-host/src/model_worker_encoder_completion.rs` 的 `GenerationEncoderBindingV1::from_shared_encoder`（第 41 行）检查 cell 在 batch 内，绑定 request/cell、encoder digest/generation、input/feature digest；`GenerationWorkerSessionV1::execute_with_shared_encoder`（第 155 行）核对 observation 和 canonical input identity 后，在第 170 行调用原 `self.execute`。原 `model_worker_generation.rs::execute`（第 170 行）继续检查 model/worker 世代、请求准入与单次使用，并由 task validator 验收输出及原 owner completion。[C6][C7]

这是可复用的原 session 窄接点；它不 dispatch encoder、不认证 backend、不创建新 owner，encoder 前置费用另计。新增八测试使用有限标量 `TestEncoder` / `SameInputDriver` fixture，并非自然媒体 decoder。固定尖端状态明确 **八测试尚未编译运行**；原 worker v9 是 6/40 通过、34 未运行，35 条宏歧义已修复且缓存隔离有独立实测，v10 还无成功包门禁。不能借本分支 affine/Reader 的 ROG 门禁替另一个 ref 宣称通过。[C1][C8]

## 4. WSP：真实 head 编辑成立，强 PGD 对照改变解释

新增匹配研究使用三个固定公开 MLP32 checkpoint：MNIST row7、Fashion row9/row2，每个 200 repair 样本。固定 encoder 与 bias，仅改全 head 320 或单行 32 权重；同目标、参数域、半径和验证槽比较直接解与 projected Adam。真实 Colab CPU 执行有 6,144 Adam 更新、978 原 F32 模型前向，另有 3 次共享特征提取和 3 次 no-op head；六项直接解确实产生保存后的候选 F32 参数，不是只有公式或日志。[W1]

固定验证门后，全 head 直接解接受 3/3，平均 validation BA +0.313575 pp、已暴露 test +0.244093 pp，但丢失 32 个原正确例、修正 106 个。单行接受 2/3，分别 +0.301468 pp、+0.239702 pp，丢失 0、修正 73；Fashion row2 单行回退。两个 Fashion 来源复用同一 test，不能当作独立额外样本。独立审计复核原 residual、范数、混淆矩阵与选择计数，但该审计本身新增模型调用/更新均为 0，不能当作新独立评估集。[W1][W2]

后继稳定 NumPy PGD 真正执行另 6,144 次梯度更新，其中 5,163 次投影后参数字节变化。**六个问题最终全部四个 F32 tensor 都与直接解逐字节相同**，独立 exact audit 的有效对偶 gap 为 `9.51718e-14` 至 `2.70808e-13`。同环境六个直接解重算也字节一致。因此早期弱 Adam 对照不能支持“直接编辑具备充分训练达不到的能力”；正结果是这个固定特征凸问题可由直接法有效求解，充分优化的强梯度法也到达同一物理权重。[W3][W4][W5]

PGD 本轮新模型前向为 0，因最终 tensor 全同而复用此前预测；原 test 早已暴露，先冻结新候选不会抹去历史曝光。该梯度法是显式梯度训练，不能称 gradient-free。它没有更新 Hepta 的生产模型、订单或完成 future-label/端到端前置条件。[W3]

费用保留真实环境和范围：最初 Colab 研究总计 32.088525 CPU / 137.592144 wall 秒；后继 NumPy PGD 在本地单线程为 26.612591 CPU / 67.435316 wall 秒。另行冻结的同环境直接求解成本补充为 1.173193 CPU / 1.385448 wall 秒，属于看到 PGD 结果后的成本补充。PGD 逐步持久化占 19.319427 CPU 秒，固定 1,024 步也可能多于到达所需精度的最小步数；不能由这些数字推出通用训练加速比，也不能把减去记账后的算术差冒充实测运行。[W1][W3]

## 5. 下一步对齐的具体接口与验收

CTRL 可沿用“合法可见分块 + 完整策略 + 同 μ 约束 + 全成本”的有限原型，下一步补物理分发和新确认数据；critic/tree 则须先超过同信息、同成本的强静态基线。PRED 下一步要把声明的联合律换成经新数据校准的现实估计，并验证完整 Bayes 梯度在真实参数更新中有效。LEARN 应保留 WSP 的强 PGD、精确舍入和逐例退化对照，再接同一原 owner/CURRENT/采用或保持/下一任务消费链。共享输入 Rust 接点必须在其精确源码上完成门禁和真实 driver 验收。

这些是可合并的局部进展及明确负结果，仍需在一个累积版本里做端到端证明和独立确认；三个研究分支不能相加当作已部署七细胞系统，更不能据此宣布所有 blocker 闭合。

## 固定来源

[O1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/hepta_risk_advantage_critic_20261225/RESULTS_ZH.md
[O2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/hepta_fee_aware_tree_20261225/RESULTS_ZH.md
[O3]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225/results/colab_cohort_v1
[O4]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/continuous_allocation_20261225/results/colab_cohort_v1
[O5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/finite_terminal_solver_20261225/RESULTS_ZH.md
[O6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/bayes_weighted_interface_20261225/RESULTS_ZH.md
[O7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/weighted_hcsn_integration_20261225/RESULTS_ZH.md
[O8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9733331d821574d7f718f61cf384b88b87ac04c9/experiments/multimodal_output_portfolio/hia_risk_control_20261225/results/qualification_v1/README_ZH.md
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/research/ndu_completion_20261219/seven_fixed_policy_catalog_20261222/rescore_v4/actual_v1/ROOT_REVIEW.json
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/research/ndu_completion_20261219/seven_fixed_policy_catalog_20261222/lp_v1/actual_seven_20261222/RESULT_ZH.md
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/research/ndu_completion_20261219/seven_fixed_policy_catalog_20261222/conditional12_visibility_v1/conditional12_actual_v1/RESULT_ZH.md
[C5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/research/ndu_completion_20261219/seven_fixed_policy_catalog_20261222/root_whole_policy_dispatch_v1/actual_v1/RESULT_ZH.md
[C6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/codex-rs/hepta-infer-worker-host/src/model_worker_encoder_completion.rs
[C7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/codex-rs/hepta-infer-worker-host/src/model_worker_generation.rs
[C8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca146412b2d949a075e1ea6011d8af2dfcd38d2d/codex-rs/hepta-infer-worker-host/tests/generation_execution/encoder_completion_tests.rs
[W1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ef3fd2293772f93f3978711d4a3821199a37785/research/wsp_diagnosis_matched_20261225/diagnosis_matched_cloud_v2/README.zh.md
[W2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ef3fd2293772f93f3978711d4a3821199a37785/research/wsp_diagnosis_matched_20261225/diagnosis_matched_cloud_v2/INDEPENDENT_AUDIT.json
[W3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ef3fd2293772f93f3978711d4a3821199a37785/research/wsp_diagnosis_matched_pgd_20261225/README.zh.md
[W4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ef3fd2293772f93f3978711d4a3821199a37785/research/wsp_diagnosis_matched_pgd_20261225/diagnosis_matched_numpy_review_v1/INDEPENDENT_EXACT_AUDIT.json
[W5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ef3fd2293772f93f3978711d4a3821199a37785/research/wsp_diagnosis_matched_pgd_20261225/diagnosis_matched_numpy_review_v1/INDEPENDENT_DIRECT_COST_AUDIT.json
