# 由失败证据到受保护的局部权重编辑：有限问题、保持条件与采用边界

固定源码基线：hepta-private-ci@ff7a0dc462821bdfc168728f29168cc189846fab。本稿只审查有界数值编辑、状态与所有权合同；不把有限控制器修复称为通用 foundation model 训练或完整 RSI。

## 1. 应直接复用的已实现部分

| 已有模块 | 已经实现的合同 | 本轮不能扩大的结论 |
|---|---|---|
| [ProgramCell repair.propose](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/hcsn/program_cell_20261231/repair.py) | 固定维度、初态、守卫和优先级；按有限整数坐标求满足义务的最小 entrywise L1 改动 | 不从失败自动决定正确目标；不提供未来任务净收益或 owner 采用 |
| [protected linear editor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/hcsn/foundation_20261227/editor.py) | 在保护子空间内求读出修改，检查实际 F32/F64 物化后的目标和保持残差 | 使用数值秩与容差；并非任意网络的精确全域保持证明 |
| [linear feasibility verifier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/parameter_field/linear_feasibility.py) | 对固定 binary64 系数作精确有理乘子核验 | 不搜索乘子，核验失败不代表可行 |
| [KL minimax F32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/parameter_field/kl_minimax_f32.py) | 在给定精确区间内选实际正有限 F32 网格的最坏端点 KL 最优值；未决比较拒绝 | 不是实际预测风险最优、旧任务保持或自动采用 |
| [safe binary64 blend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/hcsn/phase_context_owner_20270101/safe_binary_blend.py) | 对实际 p 与 fl64(1−p) 作有理保持比较，搜索父到提议区间最远可行存储点 | 它保护二值输出，不编辑 cell 权重；目标收益另需条件 |
| [Temporal V2 credit R2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/research/cell_system_review_20261231/temporal_v2_credit_r2/temporal_v2_credit.py) | 绑定原动作及完整前缀，候选 τ 从首事件重新演算；量化响应与连续 shadow 分开 | 不可把旧 checkpoint 换 τ 后直接续跑；调用方摘要一致不等于 owner 认证 |
| [Program exact clone](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/codex-rs/hepta-neuron/src/program_cell_clone.rs) / [Pair clone](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/codex-rs/hepta-neuron/src/phase_pair_clone.rs) | 同数值模型、同任务语义下复制完整状态，generation+1，重新绑定子身份 | 不允许编辑后的数值模型借 exact-clone 接到旧历史；分支不是新增两份已执行资源 |
| [Pair value head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/codex-rs/hepta-neuron/src/phase_pair_gate_value.rs) | advice 绑定新 head/config/checkpoint/clock 和准确状态时刻 | 不授予设备动作权限；不能给旧 posterior 改时间戳再使用 |

这些方法分别处理参数可行性、存储、时序及身份。最小整合应连接已有合同，不新造同义求解器。本轮新内容是失败证据到显式义务的接线，以及独立的有限域/组合验证。

## 2. 失败不是唯一的编辑目标

固定失败记录证明：父模型在一次真实明确抑制的非派发之后，收到 no_effect，随后进入失败状态。它没有唯一确定应该重试、等待、退出还是请求新观测，也没有授予更多尝试预算。目标转移必须来自单独声明的任务合同。

本轮外部合同选择：在 armed+pending、未 done/failed 的状态收到确认无效果后，清除 pending、保持 armed、请求重新观测；不直接动作，不标记完成，不重置原 Session 的总 attempts。这个选择与不确定物理效果不同：uncertain 仍属于保护域。原 trace 的证明边界仍是明确 non-dispatch 加后继像素和 PRIMARY 一致，不能把“没看到目标结果”当作无效果。

失败投影独立复核使用原 TRACE 的 79–84 六行，逐行 SHA 包含 LF，并检查原 Proposal、frame、uid、point、floor、时钟、后继 revision、独立 dispatch 与反馈副本、pending 单派发及父整数转移。它复用已完成的整条 trace 审计，不把只有 digest 的 X11 树当成新取得的原树。原 TRACE SHA 为 474cf49fdd2aa39c095e0434c2ae7693a85e7a932bb57dd7bb2a799a0386e1b3。

## 3. 可直接实现的有限问题

令父 ProgramCell 的状态为 s∈{0,1}⁴，事件为 e∈{0,…,8}。其 144 个输入组成完整有限域 D。合同给一个目标输入 d*=(s*,e*)、所需下一状态 t* 与六位输出 y*。守卫及固定 first-match 竞争不变，目标实际选中的规则列 r* 从父数值工件求得，不从旧差分拷贝。

允许变化仅为 r* 的四个 update 系数 u∈{−1,0,1}⁴ 和六个 output 系数 v∈{0,1}⁶。其余维度、初态、守卫、bias、其它列和 40 字节 F32 几何 head 均保持原字节。所有 d≠d* 的完整 Step——state、output、guards、active——须与父完全相等。目标 Step 的 state/output 须满足合同。

目标函数是所有允许坐标对父值的 entrywise L1 距离之和。预算取整列容量 max_changed_coordinates=10、max_l1=14；这些数来自坐标域，不是预设实际修改数。候选必须满足规范序列化、身份与现有 HIA packed profile n+o+2r≤63。当前公开合同采用 fresh_session_only。

### 3.1 可行集与最小性的理由

固定守卫下每个输入至多激活一列。对同一列、同一状态坐标，要求 1[s_j+u_j≥1]=t_j。四种输入/目标约束如下：

| s_j | t_j | 允许 u_j |
|---|---|---|
| 0 | 0 | {−1,0} |
| 0 | 1 | {1} |
| 1 | 0 | {−1} |
| 1 | 1 | {0,1} |

把该列所有目标和保护输入的允许集合求交。任一坐标交集为空即不可行；该列所有输出义务还必须对每个输出位一致。否则各坐标彼此独立，选离原值最近的可行值就得到全局最小 L1。这是已有 repair.propose 的有限可分约束，不是新增训练定理。

独立检查器不用这个求解器或旧四系数表，而是从 JSON 的规范 conjunction 直接解释守卫，再枚举 3⁴·2⁶=5,184 个整列存储赋值。它独立检验所有命中该列的保护/目标义务并计算最小值，接受任意达到真正最小值的候选。未匹配目标明确拒绝；若一个宽守卫同时命中目标和保护输入、而两者要求不同常量输出，可行集为空，不能偷偷改守卫或规则优先级来绕过。

merge_disjoint 可继续用于同一父模型的不同列提议。它证明列级组合不会覆盖他人的参数；多次编辑通过循环状态相互影响的任务行为仍需另测。

## 4. 固定基上的精确保留究竟覆盖什么

读出 y=Wφ(x) 中，固定特征映射 φ、保护键矩阵 A、编辑键 K、目标 V。令 R=V−WK。约束为 ΔW A=0 与 ΔW K=R。取正交投影 P=I−AA†，Z=PK，则在精确实数代数中：

\[
R=RZ^\dagger Z
\quad\Longleftrightarrow\quad
\text{这些约束可行},\qquad
\Delta W_{\min}=RZ^\dagger .
\]

这是标准伪逆约束最小范数结果，仓库已有实现。证明：ΔW A=0 等价于 ΔW=ΔW P；问题降为 ΔW Z=R，其一致性条件是 R 在 Z 的行空间内，最小 Frobenius 解由伪逆给出。若 A 的列张成整个特征空间，则 P=0，只允许 R=0。保护 span(A) 中的每个特征可得线性读出精确不变；未落在该子空间的未来特征没有自动保护。

若隐藏状态更新不依赖该读出且外部输入历史固定，隐藏轨迹可保持。闭环任务里，动作改变后续观测或状态访问，固定输入假设可能不成立；不能把固定前缀重放当成真实 on-policy 未来收益。

对整数 ProgramCell，143 条单步相等给出的归纳结论是：父、子从相同状态出发，并在尚未分叉的每一步使用相同外部事件，且没有命中编辑输入时，完整轨迹相等。命中编辑输入后状态可能分叉；下一次即使都落在保护域，也是在不同状态上调用，单步保护不能推出两条轨迹再次相等。

全任务保持需要额外的可达域/关系不变量或独立任务评测。尤其持续无效果时，父停止而子多尝试一次，两者完成数相同、成本不同。这是合法的恢复政策代价，不应隐去。

## 5. 实际存储合同

**整数。** 必须拒绝 bool 或 float 冒充 int；检查规范 JSON、数组长度、事件 one-hot、guard bias、坐标界及 canonical identity。复用真实 HIA 包时核对 model/program/source/library 身份，错误模型须在 FFI 前拒绝。比较整个 Step，不只最终状态。小整数算术的穷举精确性不推广到未验证宽度或别的 ABI。

**F32/F64。** 实数可行解不保证量化工件可行。对实际存储字节冷加载后重新计算目标和保护残差，按事先声明的误差预算判断；不能仅展示高精度解。仓库 protected editor 已在量化后检查两类残差，也拒绝把相对原键尺度仅有舍入噪声的投影反演成巨大更新。数值秩、有限面板容差和精确全域性质要分开。

当前 point head 采用共同 24 位 dyadic 格点构造 F32 互补系数，原几何字节保持不变。本轮不重新拟合它。对明确的整数 bounds 范围，这比一般任意 F32 点积更容易核对；但不代表感知、OCR 或目标语义已经学成。

**时间与量化。** Temporal R2 的导数属于未量化 implicit-Euler shadow。实际 Q61 状态/Q24 读出可出现非零导数但输出不变；新 τ 必须按完整原输入和真实间隔从首事件重放。Q61 不能被其 Q24 投影替代。原 R2 的 16 条历史、78 个候选中，平方误差改善/恶化/相同为 33/26/19，全部保留。[来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/research/cell_system_review_20261231/temporal_v2_credit_r2/README_ZH.md)

新 HIA Q61 R1 已有真正执行，批次 4,108 次 native 调用及原观察器另 10 次；其另一 MAE 目标下 32/23/23 的计数不能与 R2 平方损失混用。原 owner 费用收据与 adoption 仍为空，不能把 FFI wall time 当成生产 NDU 账单。[完整前缀与费用接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/research/cell_system_review_20261231/temporal_v2_hia_q61_r1/runner/native_kernel.py)；[实际汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/research/cell_system_review_20261231/temporal_v2_hia_q61_r1/RESULT_SUMMARY_R1.json)

**上下文混合。** 两 cell Bayes gate 是两个不可变模型、50 个 F32 系数及联合 belief 的复合结构。全序列 log regret 不等于每条历史的终端保持；终端逐历史界使用 posterior 权重。safe_binary_blend 提供实际输出的保持收缩，仍不证明提议朝真实目标改进。这些工作无需重做，也不能替代本轮有限状态合同。[Bayes 与终端边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/hcsn/phase_context_owner_20270101/BAYES_CONTEXT_GATE_THEORY_ZH.md)；[存储与评分舍入界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff7a0dc462821bdfc168728f29168cc189846fab/tools/hcsn/phase_context_owner_20270101/SAFE_BINARY_BLEND_THEORY_ZH.md)

## 6. 状态和 owner 采用

| 修改范围 | 数学状态处理 | 当前工程边界 |
|---|---|---|
| 仅固定隐藏基上的读出 | 同一隐藏状态可作为新读出的输入；旧 advice 不再有效 | 仍需新配置、模型身份与 owner 认可的切换；不能保留旧 config 声称未编辑 |
| Program 的更新/输出列 | 旧 bit state 的意义可以相同，但它不自动等于候选历史反事实状态 | 本轮仅新任务 fresh Session；不迁移在途 pending，不重启同一失败任务补预算 |
| τ、phase 生成元或发射参数 | 旧 posterior 通常不是新模型下的 posterior | 完整可信前缀重放，或明确合法的新任务初始化；不得直接重贴 model id |
| Pair exact shadow clone | 同模型下完整 joint、Program state、sequence/time 按位继承 | gen+1 和 role/task/runtime/witness 检查；不支持任意参数迁移或新设备权限 |

generation、scope、body、objective、clock epoch、source lineage 与新模型摘要必须一起检查。数据结构内部摘要自洽只能证明一致性，不能代替可信 retained identity 和独立 witness。Temporal R2 已修复 True==1/1.0==1 导致数值相等却 subject 不同的实际缺陷，本轮因此也对所有整数输入使用精确类型。

复制历史状态不产生新的物理历史和资源预算。真实 cutover 还需要当前 owner 的原子切换、在途效果清算、剩余资源继承及回退协议。Session 的新 UUID 隔离任务，并不授予设备 authority。

## 7. 已冻结的独立验证与尚未执行部分

第一阶段 protocol SHA：008d12934215a03513e4c5472e9e9d029c5dcf7c0dd0c2eb73b5414be37a3521。finite_oracle 225 行、evidence_oracle 99 行、合成 controls 93 行，共 417 行；只有标准库和自己的独立模块。新候选字节尚未被检查器读取时已冻结。

14 个合成控制首次退出 0：可行、非最小但同结果、零编辑、保护冲突、无匹配目标、初态/守卫/point/非授权列改变、identity/重复 JSON/bool/父绑定/预算拒绝。执行 wall 0.325733110 秒。它们是检查器控制，不是 14 项真实任务。原失败投影独立核对首次退出 0，核验一次派发记录、一次反馈和一次父停止；输入前后 SHA 相同。

新候选本身由另一代理冻结后交付；其正式最小性核验还没有在原 Python 路径执行。root 另报告冷加载 native 的两模型×144 全 Step、232 raw invalid 及两错模型前置拒绝；本稿不把他方摘要改写成我们的执行原件。

第二阶段已确定两阶段依赖组合：每阶段最多两次，总预算 2/3/4 跨阶段扣减；每阶段预定 0/1/2 次明确抑制，得到 27 个语义合同，再用两组新名字/坐标变化，共 54 个有限工作流每臂。父、冻结新候选、既有独立 DirectReference 在同一环境上比较。第二阶段只有上一阶段独立确认效果并完成后才能创建，预算不足或失败不能重启同一目标。

该组合 protocol、runner 和离线 grader 已写入临时目录，但源冻结和执行因执行环境离线尚未完成。它们应以未执行研究草稿交付，不能填写预计通过数、完成数或收益。原生单步核验不计作这个未执行组合面板。

工作环境失联前，第一阶段冻结源码、协议和身份清单已进入 functions 缓存；14 项完整 RESULT 尚待文件系统恢复读取，现有的是真实 exit0/14 passed 摘要。失败投影完整正向输出已缓存。原先 workspace ENOSPC 和随后 exec-server transport disconnected 均作为操作失败保留；没有伪造恢复丢失文件。

后续只在同一冻结候选上运行预定面板并保存负结果。计分可公开 Δ完成数−c·Δ尝试数；c 只是明确声明的单位费用参数，编辑、资格和后续运行费用还需加入。有限指标满足不等于全局 NDU 或生产 RSI 已闭合。
