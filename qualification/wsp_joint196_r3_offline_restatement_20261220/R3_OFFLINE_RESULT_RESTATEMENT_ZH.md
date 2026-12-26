# Joint196 R3 离线结果重述（2026-12-20，新稿）

## 记录性质与当前保存状态

这是工作区离线后新写的结果重述，依据本会话在离线前已经读取并核验的 R3 RESULT、监督终态和聚合输出。它不是原报告、源码或 manifest 的逐字恢复，也不是新的实验或重新验证。本次恢复没有调用求解器、模型、Actor、DAG 或训练。

原 R3 完整私有证据 ZIP 曾在工作区生成，但 Library 上传失败，不能声称已经保存到 Library。原工作区当前不可用，h 对原聚合文件路径返回 Path not found，当前 functions.store 没有原 public 完整字节。此次仅保全三个新文件：本报告、AGGREGATE_RESULT_RESTATED.json、ANALYTIC_RAY_PROOF_REWRITTEN_ZH.md。它们不能替代未恢复的实验原件。

## 1. 已观察到的结果

R3 曾完整通过 36,348 条原始精确约束、13,452 次原 Actor 实际执行，以及双 law 的 66 次候选 DAG 求值、26,904 个状态更新。所有实际动作在 reference-safe 集合中，比较、trust、radius slack 均严格大于零。

候选相对原 parent 的头部改动范数下降 0.0677358117%。计入此前已有的 W1 列删除后，全网络改动范数下降 0.00298843648%。相对 reference 的动作变化为 0，26,904 个状态-law 价值全部精确相等。因此这是更小的安全参数修改，reference 之上的新增 NDU 收益为 0。

| 指标 | Reference | R3 候选 |
|---|---:|---:|
| 196 头相对 parent 的范数 | 0.10591779845933509 | 0.10584605417884294 |
| 固定 W1 删除范数 | 0.49292910014266234 | 0.49292910014266234 |
| 全网络相对 parent 的范数 | 0.5041802036949955 | 0.5041651365898732 |
| 目标：头范数平方的一半 | 0.005609290015236163 | 0.005601693592615277 |

头范数绝对下降 0.00007174428049215587。目标下降 0.000007596422620886159，即 0.1354257419%。候选相对 reference 的头部增量范数为 0.0001225118356986844；196 个 binary64 参数字均改变。

候选 Q147 相对 parent 的范数为 0.10459945215212797，Belief49 为 0.016196968688777718。保存重载后的独立 exact check 最小比较 slack 约为 2.0347010246851478e-10，最小 trust slack 为 0.9999812005046426，radius slack 为 15.98879661281477，负约束数为 0。

## 2. 数据、参数族与中心

科学输入来自 a0555bae764a95c016500f6b67011e4c4ca72cb5 中的 Joint196 v2 固定研究设计，不是当前 Pocket4 实时 checkpoint 的新测评。33 个世界为 old_00、train_00..15、validation_00..15，共 13,452 个状态和 8,202 个 hidden49/mask 分组。每个世界使用已经冻结的 independent 和 learned 两套 raw law，共 66 个 law 图。名称为 validation 的旧世界同样参加了设计，不构成独立 OOS。

所有参数改动范数的中心是原 parent fit_53_A。reference 是既有 factorial_safeset_v1/closest_highest 版本：优化目标以 parent 为中心；安全价值、tanh trust 和解析射线起点以 reference 为中心。

该 reference 已将 W1 的 charge 输入列 index=3 的 48 个元素置零，其他 W1 列及 b1 相对 parent 不变。R3 保留这项既有表示删除，不将它计为新编辑。可编辑参数是 binary64 的 4×49 头：Continuation Q 三行共 147 个参数，Belief logit 一行共 49 个参数，每行含 48 个读出权重及偏置。

R3 不能被写成解决或反驳 093ed0d 中固定 BP4 H/B、F32 Q147、R4、2288 标签问题的不可行结论。它们的参数族、数据、约束和执行精度不同。

## 3. 失败后的解析修复

R1 的确定性重编译触及原 60 秒上限，solver=0、Actor=0。R2 在明确增加重编译预算后恢复全部约束，核对参考精确可行性与历史摘要一致；其唯一一次 SLSQP 子进程运行约 20.371593 秒后收到 SIGKILL。监督记录 timed_out=false，没有触及 180 秒求解器上限。根因没有足够资源证据确认，不能写成 OOM 或数学不可行。

R2 只留下一个完整中间迭代，其最小数值约束约为 -5.239879641936309e-6；它没有被选为 R2 候选。R3 是另建的失败后保守算法，只用该文件中的 x 作为方向 d，没有继续 SLSQP、重新训练或重编译。

沿 reference + alpha*d，每条原始约束成为 a+b*alpha-c*alpha²，其中 a>0、c>=0。采用有理平方根向上包络计算保留半余量的步长上界，再与 [0,1] 和相对 parent 范数下降上界合并，固定取合并上界的一半。理想射线全部 slack 至少保留 reference 的四分之三。

实际步长为 0.0023463601173733498，限制来自原约束 17809。这是保守步长，不是最大步长或最优解。完整推导在本目录新稿 ANALYTIC_RAY_PROOF_REWRITTEN_ZH.md 中，不能冒称原冻结证明文件字节。

浮点乘加后先保存、重载 196 个 binary64 参数并逐字检查，再用未改动的原 exact_check 独立检查原约束。严格正余量及头范数严格变小通过后，才冻结完整候选并调用原 Actor。没有缩步重试、候选筛选或自动求解重启。离线前还执行了合成数学边界测试，没有读取真实世界或执行 Actor。

R3 没有优化器或网络反向传播调用，但方向来自 R2 使用解析 Jacobian 的 SLSQP，整个研究链条不能称为全流程无梯度。

## 4. 原 Actor 与价值对照

| 基线 | 动作变化 / 13,452 | 状态-law 改善 | 相等 | 下降 | root-law 改善 / 下降 |
|---|---:|---:|---:|---:|---:|
| Reference | 0 | 0 | 26,904 | 0 | 0 / 0 |
| 原 Parent | 156 | 608 | 26,296 | 0 | 18 / 0 |
| 旧 V1 | 54 | 188 | 26,684 | 32 | 4 / 0 |

对 parent 的 608 项改善和 18 个根改善属于 reference 既有收益被保留，不是 R3 新产生的收益。对 V1 的 32 项状态-law 下降必须保留，不能声称逐状态支配 V1。保存的 V1 值还经过 26,904 行精确 Bellman 代入核验，没有再次调用 V1 Actor。

## 5. 成本和执行状态

| 事件 | 完整监督 wall | SLSQP 调用 | Actor 调用 | 结果 |
|---|---:|---:|---:|---|
| R1 | 73.852578 秒 | 0 | 0 | 重编译预算超时 |
| R2 | 175.955485 秒 | 1 | 0 | 重编译成功；SLSQP SIGKILL |
| R3 | 67.534983 秒 | 0 | 13,452 | 一次解析候选通过 |
| 累计 | 317.343046 秒 | 1 | 13,452 | 所有失败成本保留 |

R3 主科学进程 wall 为 63.875654096999824 秒，CPU 为 62.212619128 秒，峰值 RSS 为 199,556 KiB。解析构造 wall 为 22.856871276000675 秒，独立 exact check 为 27.426820896999743 秒。R3 重编译、SLSQP、网络反向传播、新世界、新种子和新测试世界调用均为 0。

监督 wall 不包含项目的全部下载、整理和文档工作。被终止进程没有完整 CPU 计数，不能给出精确累计 CPU，也没有与传统训练做等总成本比较。离线前已收集相关进程退出结果，并观察到源码、输入、编译物及 profile 的执行前后身份一致；此次恢复没有重新核验原件。

## 6. 原件身份记录与未恢复状态

以下路径与 SHA256 是离线前工具已经返回的历史身份记录。本次没有重新读取原件，这些记录不能证明文件现在可访问或已经上传。所有路径均位于原工作区 /workspace/scratch/4e1fca64878e/ndu_edit_theory/ 下。

| 原件相对路径 | 离线前字节数 | 离线前记录的 SHA256 | 当前状态 |
|---|---:|---|---|
| joint196_r3_deliverables_20261220/Hepta_Joint196_Analytic_Ray_20261220_R3_Private_Evidence.zip | 23396976 | 36b37500c7bd5ac54b82895366613cc4b5afe485d5cd16dc7abad9941d5cd51f | Library 上传失败；当前未恢复 |
| joint196_r3_deliverables_20261220/Hepta_Joint196_Analytic_Ray_20261220_R3_Public_Deliverables.zip | 41275 | 4a4dbcb48009be072ef552ff391a28eabc4f4fde6763a6e13511e431b8afd51c | 当前未恢复原字节 |
| joint196_reference_value_v3_ray_20261220_r3/candidate/CANDIDATE_FROZEN_PRIVATE.json.gz | 162023 | 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff | 私有原件，当前未恢复 |
| joint196_reference_value_v2_20261220_r2/solver/LAST_ITERATE.npz | 3490 | fc3a2eaf35327d70aec6ddae274494fa14871bc3d0badb95fdb3c36c7e0f62e1 | 私有方向原件，当前未恢复 |
| joint196_reference_value_v3_ray_20261220_r3/precheck_recompiled/PROBLEM_NUMERIC.npz | 8941019 | 8a32a4ebda6377bfbbc19049bd2e8a302f0a72387ca48f65df407c6f311f4053 | 私有编译矩阵，当前未恢复 |
| joint196_reference_value_v3_ray_20261220_r3/precheck_recompiled/EXACT_COEFFICIENTS.json.gz | 2101594 | 9107a3620c87fd2d4fbb02a6ead13e94655de289e22af2d40a48d734dde0fe37 | 私有精确系数，当前未恢复 |
| joint196_reference_value_v3_ray_20261220_r3/PROTOCOL_FROZEN.json | 未在可用输出中记录 | eeb3707179c7544964bafc99c30050a4e95c93b7ee0baa99c4e39e12a9483576 | 原协议字节当前未恢复 |
| joint196_reference_value_v3_ray_20261220_r3/SOURCE_MANIFEST.json | 未在可用输出中记录 | fa0393b7c56f13c684bf180962e0e76b18cd8799a14cc8ed58c5795bee651620 | 原程序清单字节当前未恢复 |
| joint196_reference_value_v3_ray_20261220_r3/CONSTRUCTION_INPUTS_MANIFEST.json | 未在可用输出中记录 | bde562e101010aed1459782a22ba31625879ce7dea7f67c398fe74240dcb125c | 原构造输入清单字节当前未恢复 |

本轮新增程序位于原 R3 目录 source/analytic_feasible_ray.py、source/run_reference_ray.py、source/supervise_reference_ray.py；执行依赖还包括同目录的原 compiler、tanh、event_common 及复用的 run_reference_v2。未恢复每个源文件原字节及单文件哈希，本次不补造原源码或 manifest。

## 7. 保全范围与未闭合目标

本次只发布新的公开文字、推导和聚合记录，不包含原始矩阵、权重、标签、状态、方向数组或逐状态私有输出。仓库 hepta-private-ci 实际 visibility 已查为 public，名称不构成私密保证。

已知实验关闭了“存在一个略小范数、通过原 Actor 与完整 reference 值验收的候选”这一步。最小范数最优性、新增 NDU 收益、Pocket4 当前 checkpoint 对应、独立 OOS、等总成本训练对照、F32 和 HIA 原生执行/回滚仍未由该事件闭合。

工作区恢复后仍须找回原始 R3 证据、冻结程序及逐状态输出，重新校验后完成真正持久化。当前结果重述保全已确认结论，不能代替可重现实验原件。
