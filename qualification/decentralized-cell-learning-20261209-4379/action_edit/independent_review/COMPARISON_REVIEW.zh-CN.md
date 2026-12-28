# Q24 动作编辑：同约束比较与精确最优性独立审阅

## 结论与适用范围

本次审阅支持以下具体结论：两种求解器针对同一冻结的 65 变量、268 不等式仿射问题产生了通过整数参考门的候选；HiGHS 对应的充分连续 LP 有可直接复核的 exact primal/dual witness；实际整数动作契约的最优更新幅度目前位于 **[11,442,199, 11,442,277] 个 Q24 单位**。连续问题的精确最优性已证明，整数问题仍有 **78 格**的区间，尚不能称为整数全局最优。

这是一个已暴露的失败修正样本与 15 个已暴露保护样本、固定 3072 维编码、2 个动作、31 个特征加 bias 的 32 坐标 mask。它证明这一子问题的可行性与可审阅的优化性质。它不提供未见任务泛化、长期 co-adaptation、完整 foundation model 训练速度或任意 BP 可替代性的证据。原生 artifact 身份与冷回放属于 materializer 的另一个验收门。

原始来源是 `feedback_action_proposal_v1/`、`feedback_action_gradient_v1/`、`feedback_action_paired_solvers_v1/` 以及已执行源。完整字节快照、来源 SHA-256、逐行复算与有理数 witness 均保存在相邻 `INDEPENDENT_EXACT_REVIEW.json` 和 `frozen_inputs/`；本审阅没有修改 root 的代码、实验记录或报告。[R1–R5]

## 1. 比较问题现在是否一致

旧 Adam 实验在相同 parent、features、mask、target、guards 上优化 weighted cross entropy、guard-logit MSE 和 delta L2 的加权和，再作参数盒投影与最终整数检查。其解析梯度与代码声明的损失一致：CE 的 logit 导数为加权 `p-onehot`，guard MSE 导数为 `2 lambda drift/(15*2)`，L2 导数为 `0.002 delta/64`。没有发现由这些导数直接导致的实现错误。[R2]

但这个目标不等于 `min ||delta||_infinity`，MSE 惩罚也不是 guard 的硬约束。六组学习率/惩罚设置、18 个检查点均失败，仅能说明这些完整保留的 surrogate 配置未取得合格候选。它不构成“梯度算法不能解本问题”的证据，也不能将六次训练总耗时直接除以一次 LP 耗时称为算法加速。

新增 SLSQP 对照改为直接最小化 `c^T x`，输入与 HiGHS 逐元素相同的 `A x <= b` 和 bounds；`x=(delta,t)`，`c` 仅在 epigraph 的 t 坐标上为 1。SLSQP 从独立的全零 delta/t 开始，解析梯度是 c，约束 Jacobian 是 -A，未使用 HiGHS 解作热启动。[R3]

本独立审阅进一步从原整数 head/features 用 Fraction 重新推导全部约束，未导入 `q24_policy_lp.py` 的构造函数。重新推导的 **17,420 个 A 元素、268 个 b 元素、130 个 bounds 元素、65 个 c 元素**，与保存的 binary64 数组作为精确有理数解释时完全相等。这一冻结实例不存在“两个方法使用了相同浮点矩阵，但该矩阵已偏离本次数学推导”的缺口。[R4]

`ftol=1e-12` 与 HiGHS 的 primal tolerance `1e-9` 不是等价终止条件。SciPy 的 SLSQP 文档把 ftol 用于多种最优性、步长、目标变化与约束检查；HiGHS 的 primal tolerance 另有定义。共同门应是实际残差、共同量化规则和同一整数/原生契约，不能只比较 success 标志。30 秒时限与 200 iterations 的预算也不是相同的资源预算。[S1,S2]

## 2. 独立复算结果

每个保存的 raw solution 都按其精确 binary64 有理数值重新计算 `A x-b`、bounds、`c^T x`，再独立实现对 **增量**的 nearest-even 舍入。4 个 trial 的全部 64 个整数 delta 均与原记录一致。随后用独立整数累加实现检查每一步 i128 范围、最后向零除法、输出范围，并复算全部 16 行。15 个 guard 的原动作、logit 漂移上界及 value/uncertainty/abstain 数值全部保持，target 达到指定 margin。[R4]

| 量 | HiGHS（两个顺序结果相同） | SLSQP（两个顺序结果相同） |
|---|---:|---:|
| raw objective | 0.6820128666577927 | 0.6820137314628378 |
| 与精确充分 LP 最优值之差 | 约 -1.16e-17，浮点表示误差 | 约 8.648050451e-7 |
| 精确有理数 primal 最大违反量 | 约 9.51814e-17 | 约 1.77180e-14 |
| bounds 违反量 | 0 | 0 |
| 量化后的最大 delta | 11,442,277 | 11,442,292 |
| 最小 guard winner gap | 19 | 22 |
| 最大 guard logit 漂移 | 4,194,294 | 3,055,338 |
| target gap，要求至少 65,536 | 65,554 | 65,551 |
| 全 16 行整数参考门 | 通过 | 通过 |

所以这两个方法通过的是**同约束、同目标、同验收门**，其最优值没有被证明相同。SLSQP 的候选幅度多 15 个 Q24 格；它保留 guard logits 的具体分配也不同。SLSQP success 与很小的 ftol 不等于“目标误差必定小于 ftol”。

HiGHS 原浮点记录给出的 `max(Ax-b)=0` 也不应称为严格实数可行：逐项 Fraction 复算能看到约 9.52e-17 的违反量。下面的精确 witness 重新求解有理数活动方程，并对全部约束严格验证，因此最优性证明不依赖这个近似点本身精确可行。[R4]

## 3. 充分连续 LP 的精确最优性证明

记 Q=2^24。原 head 的完整整数累加器为 `A_parent`，归一化仿射 logit 为 `z_parent=A_parent/Q^2`；mask 特征为 `phi=(feature_q24/Q, ..., 1)`。实数参数增量为 delta，量化增量为 `round_even(Q delta)/Q`。

对任意坐标，增量量化误差不超过 `1/(2Q)`，所以每行 logit 误差不超过

`E = ||phi||_1/(2Q)`。

原实现的充分约束依次包含：winner 的 `(m+2)/Q+2E` 余量；action score 的 `8-E-1/Q` 范围；guard 仿射漂移的 `T/Q-E-2/Q` 预算；参数盒；以及每个 delta 的正负 epigraph 不等式。它是可原生验收的充分连续域，不是全部原生整数可行点的精确表示。[R1,R4]

在已保存的 HiGHS 浮点解中，62 个 delta 处于 `+t` 或 `-t`。浮点数只用来提出这个候选活动集合。剩余自由坐标是 delta 索引 31、42 与 t。用 Fraction 对以下三个非 epigraph 活动行解一个 3×3 线性方程组：

- 行 8：`router_fit-python_interval-00` 的 action 1 guard 漂移下界。
- 行 45：`router_fit-sql_counts-01` 保持 action 0 的 winner margin。
- 行 135：target `router_select-sql_counts-01` 选择 action 1 的 margin。

随后检查了全部 268 个不等式与 65 个参数边界，均精确可行。对应转置活动方程给出非负 dual multiplier y，并扩展到 epigraph 行；60 个乘子非零。使用整数和有理数逐项验证：

`y >= 0`, `c + A^T y = 0`, `c^T x_star = -b^T y`。

对任意可行 x，有 `c^T x = -y^T A x >= -y^T b`。而已构造的 `x_star` 达到这个下界，故其精确全局最优值是

`10245781138675 / 15022856077312 = 0.6820128666577927...`。

活动集合选择阈值不参与最终证明；若选择错误，严格 primal/dual 检查就会失败。全体向量与乘子均作为分子/分母保存，显示用小数不承担证明作用。未新增优化器调用。[R4,R5]

## 4. 实际整数动作契约的必要放松与上下界

### 4.1 精确整数 score 区间的逆像

设整数累加器 U 的原生输出为 `s=trunc0(U/Q)`。若要求整数 score 属于闭区间 `[L,H]`，其精确整数逆像是：

- 下端 `U_min=LQ`，当 L>0；否则 `U_min=(L-1)Q+1`。
- 上端 `U_max=HQ`，当 H<0；否则 `U_max=(H+1)Q-1`。

这些端点来自向零截断。特别地，score 0 的逆像是 `[-Q+1,Q-1]`，不能按 floor 除法当成 `[0,Q-1]`。取 `[L,H]=[-8Q,8Q]` 得到精确原生输出范围。对 guard，取其 parent score 的 `[s_parent-T,s_parent+T]` 并与合法输出范围相交，得到每个 action 累加器的必要且充分区间。

把这些整数累加器区间除以 Q^2、减去固定 parent offset，形成 delta 的线性不等式。随后忽略 delta 网格与累加器的整数性，只会扩大可行集合，因此可用于原生整数最小更新幅度的下界。

### 4.2 winner margin 的必要条件

对整数 U,V，若 `trunc0(U/Q)-trunc0(V/Q) >= m >= 1`，则

`U - V >= (m-1)Q + 1`。

证明分三种符号情况：

- U,V 非负时，U 至少为 `s_U Q`，V 至多为 `(s_V+1)Q-1`，差至少 `(s_U-s_V-1)Q+1`。
- U,V 非正时，U 至少为 `(s_U-1)Q+1`，V 至多为 `s_V Q`，得到相同下界。
- V<0<U 时，差至少为 `(s_U-s_V)Q`，这比所需下界更强。

零端点可并入相邻情况。score 差为正还蕴含 U>V，故没有遗漏反向符号的情形。这个条件是必要条件，通常不是充分条件：即使 U-V 达到该值，两者各自模 Q 的余数仍会影响最终 score 差。

因此在 winner 行，将充分余量替换为 `((m-1)Q+1)/Q^2`。在 guard 与 score 行，替换为上一节精确逆像给出的边界。A、参数盒与 epigraph 均保持不变，只有 b 放宽为 `b_necessary`。本实例对每行都以 Fraction 验证了 `b_necessary >= b_sufficient`，方向明确为扩大可行域。[R4,R5]

### 4.3 精确下界与整数化

上一节非负 y 仍满足相同的 `c+A^T y=0`，因此任何原生整数可行更新都满足

`||delta||_infinity >= -b_necessary^T y`

`= 30737131463099 / 45068568231936`

`= 0.6820081637587587...`。

同一活动集合在放宽 b 后的有理数 primal 也通过了全部约束，并达到该下界；因此这个必要连续放松的最优值本身也已精确确定。

实际 delta 是整数更新 d/Q，`K=max |d_j|` 是整数。必须向**上**取整得到

`K >= ceil(Q * 30737131463099 / 45068568231936) = 11,442,199`。

已逐行通过整数契约的 HiGHS 候选有 `K=11,442,277`，故目前严格区间为

`11,442,199 <= K_opt_integer <= 11,442,277`。

上界来自实际可行整数候选，下界来自包含所有整数可行点的必要放松。两者不能颠倒。充分 LP 的 0.6820128666... 是另一问题的最优值；原生整数候选可以略小于它，因为充分 LP 预先保留了增量量化余量。这不是矛盾，也不能把充分 LP 最优值直接当作原生整数问题的下界。

## 5. 成本比较的有效口径

| 阶段 | 应如何处理 |
|---|---|
| 原始轨迹、反馈来源、parent 训练 | 当前实验的已有输入；不能从此次在线编辑耗时反推它们免费 |
| encoder/features/mask 选择 | 两方法共同冻结；本对照 fresh encoder/teacher 调用均为 0 |
| 约束构造 | 同一问题的共同准备成本；原 v1/新构造等同性审计是额外审阅成本 |
| solver | 记录每次 wall 与 process CPU、配置、顺序、残差与目标；全部尝试保留 |
| 增量量化 | 相同 nearest-even；当前 timer 位于量化之后，量化包含在 total 而非 integer_gate 时间中 |
| Python 整数参考门 | 当前独立计时约 0.06 秒，属于真实候选验证成本 |
| 原生 materialization、digest、冷回放 | 单列身份和成本；solver success 或 Python pass 不能代替 |
| 文件写入、模块装载、审计 | 总 CLI 包含一些求解外工作；不得与 solver-only 时间混称 |

本次两个顺序中，HiGHS solver wall 为约 0.00750 / 0.00513 秒，SLSQP 为约 0.07570 / 0.07392 秒。它们只是在这次固定机器、进程与问题上的观察。只有每方法两次观察，不足以估计稳定加速率、方差或外部工作负载表现。原生验证、输入构造与通信均不能因 solver 很快而省略。[R3]

SLSQP 的 45 次主要迭代与 HiGHS 的 163 次内部迭代不是同一种工作单位，不能相除得训练效率。SLSQP 的 c/-A 回调也不是 45 次深层 encoder 反向传播。SciPy 明确区分 HiGHS 的 simplex、interior-point 与 crossover 迭代含义。[S1,S2]

## 6. 必要而不过度的比较标准

已满足：冻结 request 与所有已执行源；旧新构造逐元素一致；独立 Fraction 重建一致；共同参数域、目标、矩阵和 bounds；不借另一方法解热启动；顺序互换；完整保留四次尝试；共同整数门；显示实际目标差与数值残差；不将 Adam surrogate 失败泛化成 BP 失败。

当前最有用的剩余检查是：原生 materializer 验证候选身份/冷回放，以及有严格整数语义的求解器能否缩小或闭合 78 格区间。不需要为了这个小型仿射可行性结论增加宽泛深网 benchmark 或不断调整 SLSQP 超参数。若今后声称稳定端到端速度优势，再另行冻结多实例、统一资源预算、重复测量和完整入口计时；这不是当前四次记录已经支持的结论。

## 资料

- [R1] `feedback_action_proposal_v1/PROTOCOL.json` 与 `PROPOSAL_RESULT.json`；已执行 `q24_policy_lp_v1.py` SHA-256 `13eda54e341c5898126b723b3d86c35ddd1c39acf70893728e385af3f3350a42`。
- [R2] `feedback_action_gradient_v1/{PROTOCOL,RESULT}.json`；`gradient_feedback_baseline.py` SHA-256 `eb8d698e6e66c7980da2ecb81da2508eaa33036029a12d146d707b559de5d3bd`。
- [R3] `feedback_action_paired_solvers_v1/{PROTOCOL,RESULT,RUN_00,RUN_01,RUN_02,RUN_03}.json` 和 `PROBLEM.npz`；完整 byte hashes 见 [R4]。
- [R4] 本目录 `INDEPENDENT_EXACT_REVIEW.json`，SHA-256 `f49fbfae19ea0d2e7d47726bdbd5f466e1b7eabc7bb208841b34934463d394b8`。
- [R5] 本目录 `independent_exact_review.py`；源身份已写入 [R4]。
- [S1] SciPy 1.17.0 SLSQP 官方文档：<https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.minimize-slsqp.html>。
- [S2] SciPy 1.17.0 HiGHS 官方文档：<https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.linprog-highs.html>。
