# 六模块权重编辑审计：已观察的缺陷与可证明的修复范围

## 1. 三种模型不能混为一谈

Pocket4 的当前 Laya 工件包含约 3.219 亿个基础标量与 2,379 个适配器标量，实际作用在 ACT 与两个 scorer 层。当前训练调度没有运行中的训练，当前候选的创建日期是 2026-11-04。新 E6 实验使用另一个 4,332 参数研究 Actor；前三轮主要实验冻结其 encoder 和 Belief，只改三个 continuation 输出的147个存储坐标；后续Belief17实验另编辑第四行，实际修复7个终止方向。仓库的 HCSN QVI 研究实现又是第三种模型：8 个单元、166 个参数、5 维输入与10类读出。

因此，E6 的有限环境收益不能当成 Laya 实盘收益，HCSN 的守恒检查也不能代替这两个模型的完整行为检验。参见本研究 CHECKPOINT_AUDIT.public.json、Direct/Adam 对照报告与固定仓库来源。

## 2. 当前源代码的语义约束

审计固定于 hepta-private-ci 的 26eb2d635916be55600fdd1c47cc4d07d24e2805；后续研究提交不改变这里所引用的源版本。

- [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/weight_edit.rs) 已区分 EndpointSign、FirstHitSide、EverHit、ContinuationQ 与 NduValue。解码器分别约束互补 Bernoulli、包含未命中概率的三分类、独立或联合 ever-hit 事件，以及仿射价值输出。它通过重正交化行 QR 编译固定特征上的仿射编辑；数值秩与残差合格不表示端到端收益合格。
- [head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/head_learning_contract.rs) 绑定 encoder、特征、归一化、目标单位、objective、prior、generation 与 action IDs；合并 Q24 充分统计量并拒绝重复样本。这与分别求 patch 后平均有本质区别。
- [recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/recursive.rs) 的当前实现是有限时域标量零噪声递归效用，U[k]=project(instant[k]+discount[k]U[k+1])。它没有实现完整学习型随机 FBSDE；返回的 authority 为 DENY_ALL。
- [hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/hcsn_qvi.rs) 的 reset 释放落入新的边界坐标系，显式保留 active、age 与 escape 的质量。其 Call/Risk 观测局限于本单元，跨层消息是旧时刻边界。解析相场与数值传输、网络读出及完整任务结果是不同层次的性质。

## 3. 当前 E6 已经包含什么状态

本轮固定的原始 `NumpyPolicy.represent` 返回 43 维 public、33 维概率质量和9维预测 bank，组成85维 head 输入。43维 public 的原始 `legacy_task.public_features` 第4个分量明确为 `state['charges']`，同时含 tick、budget、elapsed、pending 与观测信息。**不能把当前模型描述为只有一个 scalar Belief，也不能声称它完全没有累计费用输入。**

真实留出评估器 `policy_flow.py` 使用原始 successor 构造完整状态，以完整状态序列化身份缓存 Actor 行为；它保留原始 binary64 charges。另一个精确有理累计 fee 用于 PMF 的尾部风险计算，按冻结协议不额外输入 Actor。这个精度与账本层次的区别，不是“把模型 charges 清零”。

含有相关输入并不能证明已学会正确使用它们。若要证明信息混叠导致无解，需要构造同一实际表示对应不相容目标的证据。本轮真正得到的排除结果来自固定锚定仿射约束的精确对偶，而不是从网络尺寸猜测状态不足。

## 4. 逐模块结论

| 模块 | 本轮可确认的事实 | 可操作的直接编辑形式 | 尚需的质量证据 |
|---|---|---|---|
| 状态表示 | E6保留质量分布、预测bank、公共状态与F64费用。Laya仅做当前工件与层几何检查。没有证据支持六模块全部存在权重故障。 | 已确认的配对激活修复；有限特征的受约束投影；必要时显式增加状态或执行条件。 | 因果配对、表示冲突检查、真实前向及新分布结果。不能用未来目标构造“干净”输入。 |
| First-Passage / Reset | 当前仓库明确区分 endpoint、first-hit 与 ever-hit；HCSN reset 在新边界坐标系沉积。 | 对已知解析转移、边界参数与reset时序做受约束编译；保持非负性、质量与事件顺序。 | 原始轨迹/边界/时钟证据。解析算子正确不能推出策略选择或重置使用方式正确。 |
| Call / Put 双通道 | 事件语义决定通道关系。first-exit 两侧加 survival 的总和为1；两个 ever-hit 事件可以在同一路径同时发生。 | 在同一状态与共享参数约束下联合求解；保留声明的对称性及概率可行域。 | 通道身份与目标语义必须一致；本轮未新训练或改写这两个通道。 |
| Belief | E6的Belief是第四输出，经sigmoid解码为terminal预测；前三轮冻结此行；后续49维动作保护规划已用17个实际F64词修复7个TRAIN终止方向。 | 已确认的归一化或校准修正、受约束logit变换、合法概率映射。 | 校准提升与策略收益必须分别测量。概率和为1不能证明后验正确。 |
| Continuation Q | 本轮直接改真实存储权重，完整Actor/TRAIN收益通过；新状态发生其他时刻动作变化。147维完整目标线性不可行，但安全子集存在。 | 精确可行性检查、LP/闭式/零空间候选、实际存储行为检查、HIA作用域选择。 | 新支持的作用域与价值改善。TRAIN上的两个动作正确不能外推到所有状态。 |
| NDU价值控制 | E6实测J增加可以伴随mean下降。原生HIA核分别检查mean、tail risk、calls与J，并已拒绝不合格输入。 | 先定义可行域，再在其内优化全局价值；候选失败按原工件身份自动回滚。 | 真实终局数据、可信环境律、覆盖新候选的独立统计或模型证明。当前研究J不是完整递归全局NDU。 |

## 5. 减少无效训练的具体判据

固定表示下令 A 为需要修复的特征行，K 为需要保持的行。编辑 D 满足 A Dᵀ=R、K Dᵀ=0。若 N 是 K 的零空间基，可写 Dᵀ=N Z；然后检查 R 是否属于 A N 的像空间。K列满秩时N为空，精确保留这些线性输出只允许零修改。这是一条针对给定表示、保护范围和目标的可行性结论。

决策约束通常是线性不等式而非输出相等。本轮针对147维独立Q行得到 λ≥0、Aᵀλ=0、bᵀλ>0，排除了 Aδ≥b 的原完整目标；原始特征和分数以binary64字重建后用精确有理数独立复核。这不排除其他安全子集，也不排除修改encoder或执行图。

有限soft protection只能惩罚改变，不能保证旧决策不变。WSP4VLA官方求解器的新实验已经构造出旧正确4/4→0/4、受扰正确0/4→4/4的冲突例。因此可行性、保护范围、旧能力保留与完整闭环收益，应在提出下一批梯度更新前先检查。

## 6. 可组合的有限时域价值充分条件

在可信的同一个有限时域环境律中固定原策略π与初始分布。令X为最终净收益、N为调用次数、L=-X，J=E[X]−CVaR95(L)/4−E[N]/100。取原策略全局CVaR的最优阈值η₀。

在包含风险账本与剩余时域的充分状态z上，分别定义原策略的V_M、V_H、V_C，对应E[X]、E[(L−η₀)₊]与剩余调用次数。Q是先执行一个动作、随后沿原策略的对应value。若新策略每个实际使用的动作a都满足

    Q_M^π(z,a) − V_M^π(z) >= 0,
    Q_H^π(z,a;η₀) − V_H^π(z;η₀) <= 0,
    Q_C^π(z,a) − V_C^π(z) <= 0,

且终止条件与状态转换一致，则有限时域性能差分或向后归纳给出Δmean≥0、Δhinge≤0、Δcalls≤0。利用候选CVaR在η₀处的上界，有

    ΔCVaR <= 20 Δhinge,
    ΔJ >= Δmean − 5 Δhinge − 0.01 Δcalls >= 0.

有正概率访问的严格正加权优势才能推出严格改善。固定任意η而未验证它是原策略的全局最优阈值，不能直接使用这个CVaR差界；另一选择是对全部可能的阈值给出一致hinge支配界。近似Q必须使用方向正确的保守界，点估计不够。

这为“解析结构+NDU”的无梯度子系统提供了明确接口：Agent提出局部候选，解析模块提供有界优势，执行层只允许满足条件的动作或作用域。环境律、状态充分性与value界有效性仍是该结论的前提；把历史留出真值用作新候选的训练目标之后，该批数据不能继续充当独立检验。

## 7. 原生系统与Agent的职责

Agent可以读取有限工件元数据、算子图、真实激活与路径记录，形成可执行假设，选择编辑族并请求求解。参数原始数值没有唯一的自然语言含义；隐藏单元排列等对称性可以改变坐标而保持函数。因此“理解电路”应由干预前后输出与行为的复核支持。

HIA负责确定的数值与执行约束：语义一致的参数映射、候选检查、作用域门、独立质量分量门和明确的拒绝返回。主机层仍承担工件容器读取、原始模型运行、实验采样及原子文件事务。本轮已经实际验证HIA质量决策与失败后父checkpoint恢复；不能把这些完成的组件扩大为通用自主发现所有神经电路的系统。

## 8. 后续实际闭合

[第五批报告](FIFTH_BATCH_FINDINGS.zh.md)补充了Belief17、Q46精确最优值实现、Laya历史源码同预算校准重放，以及HIA内存参数核心与持久恢复集成。Laya缺失真实隐藏输入、新候选独立分布收益、完整递归NDU与六模块全部修复仍需分别建立证据。
