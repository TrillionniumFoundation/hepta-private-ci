# 实际字段、来源与公平对照范围

## 1. 参数空间不能只用“48D”命名

原 task_model 的 old24 是 4 个状态差与其 20 个三次单项式；q24 是 12 个固定假设各自的联合质量 q(h,+)、q(h,−)。contract 已保存 regime posterior 信息；q24 不是“缺失 posterior”的临时占位。HCSN/EWMA 使用不同 old24，但共享原保存 q。

| 对象 | 存储/有效维数 | 当前主比较是否改变 |
|---|---|---|
| 完整字段 W | 2×48=96 个 little-endian F32 字，384B | 仅后验 48 物理字可变 |
| 两行居中 W0=−W1 | 48 个有效系数 v=W1−W0 | 始终保留 |
| current old24 两行 | 48 个物理字，24 个有效系数 | 逐字固定 |
| 后验方向 cone | v_even≥0、v_odd≤0，24 个有效系数 | D24 |
| 成对等幅 | v_even=a_h、v_odd=−a_h、a_h≥0 | D12，D24 的等式子域 |
| 任意 row-centered 全字段 | 48 个有效系数 | 必须释放 old24；另一个问题 |
| 任意两行 96 参数 | 含共同模，理想分数只看差；F64 两次点积不保证共同模逐位消去 | 排除，不作虚假的 96 自由度对照 |

D12 的每对四字为 [-a/2,+a/2;+a/2,−a/2]。D24 令 z_even,z_odd≥0，四字为 [-z_even/2,+z_odd/2;+z_even/2,−z_odd/2]。令 a=(z_even+z_odd)/2、c=(z_even−z_odd)/2，则后验理想贡献为 a(q+−q−)+c(q++q−)，且 |c|≤a。D12 是 c=0；放开 c 可能破坏原镜像奇对称性，因此必须按镜像对报告，不能预设额外自由度有益。

原 C.score 精确代码是 h 转 F64、field 转 F64、h @ field.T，然后 values[1]−values[0]。本包最终接受字段仍执行这个消费者；不能替换成一次合并 v 的点积并声称原字等同。理想数学使用 v 只为构造凸目标和约束。

## 2. 三个不同的锚

起点与固定 old48 取原 nonnegative_residual current：
HCSN 3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff；
EWMA 8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e。

预算锚始终是原 zero-q parent：
HCSN e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5；
EWMA 34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c。

保护动作由 ORIGINAL_CONSTRAINTS 中的原 sign/μ/row_id/role 决定。current 已资格符合这些符号；不能把它们统称 parent 动作。原 current 的生成 joint_positive.py 曾允许 old24 变化，保存独审明确每个表示改变了 10 个 old24 物理字。因此“本轮固定 old48”和“与原 parent 相同”完全不同。

预算是 Σ_j S_j|v_j−v_parent,j|≤4，其中 S 是归档 TRAIN RMS；它是 RMS 坐标加权 L1，不是 L2 球，更不是 scorer3 的 0.005/0.0025 相对范数门。两行居中时它等于 Σ_kj S_j|W_kj−W_parent,kj|。本包绝不重基线到 current。

## 3. 数据与保护准确率

原 TRAIN 为 384 行：三种任务各 64 个 seed、每 seed 两镜像，即 192 个独立 seed 单位。保存的 354 保护行包括 8 selected_static_truth、90 correct_static_old_sign、256 dynamic_old_sign；另 30 行仍是 TRAIN。原列名/row_id/sign/μ 必须从固定原件复核，不重挑保护行。

若相同标签与原消费者下某集合所有动作均被硬保护为同一符号，则该集合正确数必然不变；这只是集合内离散指标的逻辑上限，不否定 margin 或平方损失改善。保护的错误符号也保留，不能称修复。8 个原静态 truth 修复、动态旧符号与 parent 的不同关系都须逐 role 报告。剩余 30 行不能改称 holdout。

64 条两族、32 独立镜像对的已暴露流仅作锁定候选后的诊断；五设计 q 已保存，不能再用该结果选择损失或新的表示。新候选策略不得读取该包。若之后评估，评价由独立阶段在全部候选封存后读标签；所有阴性指标、每个 family 与 mirror-pair 分量都保存。

## 4. 已有训练和结果到底比较过什么

1. task_edit_20261230_r2/editing.py 是旧 24 特征的四个带权 ridge/QR 直接拟合，static 行用 ±y/2，其余用原 prior 连续得分保留目标。它不是 BP。原 RESULTS_ZH 报告两个表示各四拟合、校准全拒绝并回 prior；不能把此结果当新 48 特征或当前保护域的 BP 失败。
2. task_margin_edit/posterior_reachability.py 是允许旧 24 和后验 24 全部有效系数变化的 mixed-sign LP。它解决父锚 L1 与 margin 约束，不是梯度训练；mixed-sign 字段不是 BP。
3. joint_positive.py 是 old24 可变、q12 非负的 60 变量 LP；这是 current 的真实来源。实际独审通过 354/354 与预算，保留原失败和明确续接。它并未执行新的质量训练。
4. primary12_algebra.py 是固定 current old48 后的 12D 成本最小化：L1 或 HALF_PHYSICAL_POSTERIOR_WEIGHTED_L2_SQUARED。第二者的物理平方为 2*objective_value；它们不是本包新监督平方损失。
5. Pocket scorer3 r5 真做过 fixed-B、A(1×768) 的 direct ridge 与 64-step Adam：32 PRICE TRAIN、40 ACT retention、不同 direct surrogate 与 BP Brier、单次固定顺序，不是计算匹配。其实际保存审查通过，但对象/数据/消费者/预算均不同，不能移作 48D matched BP 证据。

检索范围是固定 6b103 相关 HCSN 原模块、固定 current 来源、现成 r5 源/实际审查，以及一次指定主干相关词搜索；这里没有宣称全仓不存在任何 BP 实现。

## 5. 最小可识别比较与仍不能推导的结论

主四格在每个表示内只交叉 METHOD={DIRECT_QP,BP_PGD} 与 SPACE={D12,D24}。同一 space 内方法差异可以解释为此次有限优化过程及数值实现的差异；同一方法跨 space 的差异是解除 pair-equality 的联合结构/自由度效应，不能进一步拆成“纯维数”因果效应。全部 354 和父预算相同，因而不估计取消保护的效果。

若研究目的改为完整 48 自由度、放松保护、学习表示、ACT 或真实收益，必须另冻目标/信息/预算与独立数据。当前 consumer 的事实不能使这些桥接自动成立。现有 64 流和 TRAIN 上的成绩都不让本包成为前瞻盲测或金融收益实验。
