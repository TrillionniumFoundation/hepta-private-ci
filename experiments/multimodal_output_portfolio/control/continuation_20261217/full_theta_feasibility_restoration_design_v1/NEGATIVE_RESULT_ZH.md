# Full θ 负结果与 Phase I 起点：训练证据说明

## 1. 结论与本包边界

下一步应先恢复三种分配律的共同质量可行性，再比较同一恢复起点上的 mean 与递归 NDU 受约束方向。现有一次 full θ 试验正常完成了预定菜单，但没有得到可接纳候选。不能把原 677d checkpoint 当成三种分配律下的可行起点，也不能把一次 NDU 上升当作质量恢复。

更强的结构性事实是：原 8 个文字质量阈值均为 1，而该质量的上界也是 1。因此原 32 行约束不可能在任何参数点全部严格为正；“先找所有行都有正裕量的 Slater 点”并不是本问题可满足的前提。应保留这些上限等式，不能降低文字 κ，也不能给全部质量行统一增加正安全裕量。

本包只有保存记录的静态阅读、纸面推导和后继实现设计。没有新训练、模型调用、求解器、数值实验、Python/AST/import、H 作业或 Git ref 更新。原 producer、实际输出、κ、三 profile 和全部评估菜单均未改变。后继候选尚不存在。

## 2. 原件、身份与阅读范围

实际作业为 1a294e306c8-d253-841；完整原件保留在 full_theta_recursive_actual_v1/actual_one。TRAIN_EVIDENCE.json 逐字段复制本报告需要的训练原行，并列出以下完整字节 SHA256：

| 原件 | 字节数 | 本报告用途 |
|---|---:|---|
| TRAIN_DECISION_FROZEN.json | 63925 | 完整原训练决策、两臂比较、是否使用 eval |
| ORIGINAL_TRAIN_FLOORS.json | 1104 | 原 8×4 κ、context 顺序、mapping 身份 |
| assessments/baseline-train.json | 1233746 | 原基线的三 law 全部 32 行、三 profile、公开成员关系、Hamilton counts |
| assessments/mean-train.json | 1230222 | mean 臂对应原行 |
| assessments/ndu-train.json | 1231227 | NDU 臂对应原行 |
| full_theta_rational_receiver_v1/actual_one/RESULT.json | 499268 | ROOT 独立接收的 train 子集和正常状态 |

ROOT 的第二阶段独立接收正常完成，保存 independent_checks=632850；本作者没有重跑该接收器。所复制 3×3×32 训练质量行与独立接收器 train 子集按保存字段完全相同。此处的静态文本同一性不是新的有理重算。

原 full θ 三个新增 producer 源码已全文静态阅读：shared_ndu_step.py、actual_ndu_assessment.py、run_full_theta_pair.py。另核读原 model 的 initial/policy/head/advance/soft_quality、codec 的 UTF-8 选择/emit/quality、text-memory tree 的真实输出与反馈路径。所有精确源码身份列在 TRAIN_EVIDENCE.json。没有导入或执行这些源文件。

本报告只依据 train 记录和静态源码选方法。一次直接读取合并 ROOT RESULT 的工具回包被截断，不能作完整接收依据，也不用于方法选择；随后明确按 split=="train" 提取。合并文件包含 eval，因而本包不作“从未触及合并文件”的虚假声明。没有从 eval 的质量、目标、差值或通过情况选择方向、权重、阈值、步长或超参数；本包不复制它们。

训练顺序固定为 P06_02、P09_01、P14_03、P08_25、P15_11、P16_02、P12_05、P22_105。原 modality 顺序是 text、image、audio、video，分别为索引 0、1、2、3。

## 3. 实际失败的是什么

ROOT 独立接收给出的原 κ 通过数如下。它们不是 nonregression 通过数，二者不能混用。

| 完整 checkpoint | continuous_q | fine64_q | legacy_hamilton16 |
|---|---:|---:|---:|
| baseline | 16/32 | 16/32 | 32/32 |
| mean 单步 | 18/32 | 18/32 | 23/32 |
| NDU 单步 | 17/32 | 17/32 | 27/32 |

三份训练 checkpoint 都没有 domain_failures 或 incomplete_paths；三个 law 都可用。因此本次不是通过丢掉不完整路径、负值 clip、缩小 action 菜单或省略某个 law 得到的数值结果。

基线 continuous 与 fine64 失败坐标完全相同：

(0,1),(0,2),(1,1),(1,2),(1,3),(2,1),(2,2),(2,3),
(3,3),(4,1),(4,2),(5,2),(6,1),(6,2),(7,1),(7,2)。

例如 baseline continuous 的 context 0 / image 原 margin 是

-3714195632182123700368354314424381 /
17286608797230010216206151939387922841600，

严格为负。它是原保存行，不是本包新算的近似。恢复不能用“这些差很小”作为改成通过的理由。

两次新提案不仅没有修复全部 smooth-law κ，还失去了原 baseline 在 legacy16 下的部分可行性。NDU 臂 legacy16 的 5 个失败坐标为 (0,1),(2,3),(3,1),(3,3),(6,1)。例如 (0,1) margin=-13/2130739200。mean 臂 legacy16 有 9 个失败坐标，原行完整保留在证据文件。

## 4. 目标上升与可行性分离，强 mean 对照保留

两臂相对同一 live baseline：

- continuous_q 与 fine64_q 的三种 profile 都报告严格的 unquantized improvement。
- legacy16 的主 implicit NDU，两臂的完整差值区间均严格为负。
- mean 臂 legacy16 的 recursive_mean_variance 是另一个结果：其严格改善标志为真，不能把所有 profile 合并成一个失败或成功标签。
- 两臂三种 law 的 all32_nonregression 均为 false。
- 两臂 eligible 均为 false，selected=null，selection_used_eval=false。

原训练 continuous 主 NDU 的 NDU-minus-mean 差值区间是

[ -62770951139563621797 / 4835703278458516698824704,
  -125541902279127243573 / 9671406556917033397649408 ]。

上端仍负，故本次 mean 臂在主 NDU 上更强。后继不能只展示 NDU 臂的正 gain，或把较强的 mean 结果改成较弱对照。ROOT 从原 train 证书报告的 gain 约为 NDU 0.0006005927、mean 0.0006135734；近似只帮助阅读，所有门仍以原精确证书为准。

现有 producer 的训练资格由 run_full_theta_pair.training_decision 明确定义：

1. 完整、原 NDU 域有效。
2. 三种 law 均通过原全部 32 κ。
3. continuous_q / implicit_cubic_q8over9 超过原 2^-32 的 unquantized 比较裕量。

原训练资格没有再要求 all32_nonregression；该字段是同时报告的。原 heldout 代码另有每 law 的 32 行 nonregression 检查。后继若按 ROOT 本任务增加 train nonregression，应作为新合同中的明确额外约束，不能声称旧资格本来就包含它，也不能回改旧 selected=null 的原因。

旧 entropic CE 和 historical uniform-content B 是独立诊断，不能替换主递归 NDU。尤其 text 基线质量已为 1，不能要求 text 的 uniform 质量严格超过 1 来伪造可达目标。原未通过的诊断照旧保留。

## 5. 从真实 producer 可以确定的因果链

旧 full θ 一步有 827123 个共享 F32 参数、16 个 block，115 个 policy 参数也显式解冻。每个 train context 只构建一份共享计算图，再对 mean 与 NDU 作等预算 VJP。参数梯度按固定顺序从 F32 转 F64 累加、除以 8；更新是固定 1/8 归一尺度、box4 投影、再转 F32。

该更新没有质量 Jacobian、没有 Phase I、没有投影到 96 个实际质量半空间、没有可行性修复、没有训练选步。因此源码没有提供任何“目标上升保证所有质量行不下降”的机制。正常执行且核心 VJP 正确，仍完全可能得到当前负结果。这一点不需要借助未做的消融实验。

其训练图明示为 frozen-public-observation surrogate：

- 原 preencoded embedding 冻结，未训练或调用外部基础 encoder。
- 所有可训练 adapter/flow/四 heads/policy 属于同一个 θ。
- 第二阶段 flow 输入使用原 baseline 已保存的实际反馈常量。
- terminal 使用 soft_quality；实际 codec 量化、UTF-8 argmax、反馈变化和 public-key 分组切换没有导数。
- training 图使用 continuous floor-mixture；实际验收另行重建 fine64 与 Hamilton16。

因此“soft NDU 的梯度有效”与“实际序列化 NDU 的梯度精确”是不同命题。后者本次从未成立。当前负结果不能单独识别是哪个代理误差占主导；这需要明确的新诊断，不能从失败反推一个未经测量的原因。

## 6. 已观察到的 Hamilton 跳变；未观察到的分组成员变化

静态读取 node_law_audit 与 root_public_classes 的原字段得到：

- mean 和 NDU 的 Hamilton16_counts 都不与 baseline 相同。
- 例如 context 0 根节点，baseline 为 [3,2,2,3,6]，mean 为 [3,2,3,2,6]。
- context 3 根节点，baseline 为 [3,2,3,2,6]，NDU 为 [3,2,2,3,6]。
- 三份 checkpoint 的 public partition 成员列表逐字相同：每个 context 独立成根类，其除根 STOP 以外的 72 个物理叶分成 7 组，组大小为 18,9,9,9,9,9,9。

最后一项只比较 contexts 与物理叶成员关系；它不声称原 public-key 字节或反馈数值相同。fresh tree 仍按候选真实字节构造 actor 与分组。

所以这次不能把目标偏差归因于“公开分组成员发生了变化”。Hamilton 的整数跳变确实发生了，但仅凭 counts 改变，也不能宣称所有质量下降都由它造成；head 内容同时可变。

原质量行是 Q=sum_leaf μ_leaf z_leaf,m，根本不使用递归 public partition。固定同一物理 catalog 时，其精确差分恒等式为

Q_new-Q_old
= sum(μ_new-μ_old) z_old
+ sum μ_new (z_new-z_old)。

第一项隔离分配变化，第二项隔离内容变化；这是后继可保存的解释量，本包没有运行它。单独重分组不改变 Q。对非线性递归 NDU，分组确实可能重要，但需要分别处理质量/概率/反馈与分组四种机制，不能把它们混成一个 residual。

## 7. 对下一实现的直接约束

主路径是“共同的、质量优先的 Phase I 恢复 + 从同一恢复点开始的等预算受约束 mean/NDU 两臂”。数学及实现接口在 THEORY_ZH.md 与 IMPLEMENTATION_PLAN_ZH.md 给出。

Phase I 允许起点违反 κ；它不允许修改 κ、把实测缺口抹成零、把实际文字质量替换成不可能达到 1 的 soft cross-entropy 分数，或将 raw F32 变化的参数射线假定为旧 q 二次射线。

common restoration 可能停滞，也可能在既定预算内找不到任何满足三 law + nonregression 的点。后继应如实返回 RESTORATION_INCOMPLETE 或 NO_ACCEPTED_DIRECTION，保留原 baseline，但不能把回退 baseline 标成三 law 可行。直到某一完整 F32 checkpoint 重新通过全部实际门，当前 blocker 都没有闭合。

旧 fixed-catalog policy 证出的 lower/upper 不适用于改变 generator 后的新 catalog；本包没有转移那些界，没有宣称全局最优、heldout 泛化或部署接纳。

