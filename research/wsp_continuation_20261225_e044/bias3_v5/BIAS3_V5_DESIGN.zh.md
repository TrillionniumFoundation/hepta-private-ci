# v5 预注册设计：原全局 J 与分量不回退合同的比较

## 唯一科学问题

在完全相同的五个、零拟合、原三偏置权重程序中，分别使用原固定标量目标 J 与 v4 的分量不回退约束来选择策略。新试验检验两个选择合同的端到端差异。它不新增 γ，不变更风险和调用价格，也不以此前测试选择 γ。

原目标保持

\[
J=E[R]-\tfrac14\operatorname{CVaR}_{.95}(-R)-\tfrac1{100}E[N].
\]

这里 CVaR 从整个有限 world 混合后的精确 PMF 计算，N 包括终止调用，R 已包含环境费用。所有目标都按原价核算。

## 程序、支持与执行器

γ 固定为 1/1024、1/256、1/64、1/16、1/4。每个程序仅对原 E6 的 b2[:3] 加 −γ，全部其他 4321 个网络词、belief、terminal、表示、表及元数据保持。使用真实 F64 加法写入原 checkpoint，从 Fraction(saved)−Fraction(before) 计算实际球范数。原 R 不变；零编辑保持整 gzip 字节。评估从实际写回的原 Actor 执行，缓存仅限受保护表示，每 world/唯一模型另有三次非缓存比较。

13 个执行依赖与已通过 v4 功能资格的版本逐字相同，复用该资格收据；不重复旧训练 world 或模型运行。新增 `contracts.py` 的合成 Fraction 功能资格只验证合同差异、拒绝门、同分先序和 E6 回退，未读取任何旧测试记录。

## 两个预先固定的选择合同

新 16 个 selection world 仅按 learned law 评分。每个候选都在所有枚举 physical state 检查同 mask/terminal 输出保护、三个 continuation score 不增加、candidate 继续时 action 必须等于 baseline 的前缀条件。资格失败仍保留其实际动作、PMF 和失败原因。

| 合同 | 候选资格 | 排序与回退 |
|---|---|---|
| strict_selected | 前缀和 score 门；mean≥E6、pooled CVaR≤E6、calls≤E6 | 最大原 J；必须严格优于 E6；同分 γ 顺序先到者；否则 E6 |
| j_selected | 前缀和 score 门 | 最大原 J；必须严格优于 E6；同分 γ 顺序先到者；否则 E6 |

strict 与 v4 的选择规则相同。因为 J 对 mean、risk、calls 的方向固定，strict 可行候选集合包含于 J 合同的可行集合；所以 selection 上 J-selected 的 J 至少等于 strict-selected。此关系不保证新测试的同向结果，测试正是需要解决的风险。

## 封存、新测试与回滚

selection seed 在冻结协议时新生成；16 个 world 仅在预注册 Git 发布后生成。两个选择及全部程序一起 seal。完整原 checkpoint 和 independent law 仅在 seal 后的 materialize 阶段载入，并验证原三偏置词、其他字段、完整 canonical 模型以及原 Actor 逐词桥接。

新 test seed 在 seal 和完整物化收据验证后生成；测试 64 个新 world。固定 9 臂为 E6、zero_bias3、五 raw γ、strict_selected、j_selected。两种 law 下都报告全部 mean、CVaR、calls、费用、completion 和 J；动作只来自 learned world 的原 Actor。原测试集完全不参与本轮选择。

| 研究 staging | 两种 law 都需通过的测试门 |
|---|---|
| strict_selected | prefix、score、mean≥E6、CVaR≤E6、calls≤E6 |
| j_selected | prefix、score、原 J≥E6 |

两个 staging 文件各自拥有原字节 snapshot 和当前候选摘要。任一所属门失败，只回滚该 staging 的完整 gzip；相同模型被两个合同选中时仍分别记录合同决定。所有不可变候选、所有测试结果和所有失败门保留，不重新选择 γ。任何保留都只是研究副本，不生产采用。

## 比较与统计

主比较为 independent law 下 j_selected−strict_selected 的 J。j_selected−E6 和 strict_selected−E6 为次比较；五 raw γ−E6 均为探索比较。learned law 的同组对比及四个组成量一并报告。

4000 次完整 world 配对 bootstrap，固定 seed 20261225059，所有臂和 law 使用同组 multinomial 权重，每次重混合 PMF 并重算 CVaR。报告点对点 percentile 95% 区间和配对均值/调用 Hoeffding 区间；不声称同时显著性或 v1–v5 连续研究的全家族错误率保证。精确有限混合值与总体泛化区间明确区分。

## 成本与可复核实现

四阶段为 programs→select/seal→full materialize→evaluate/statistics。入口每阶段实际绑定单 CPU、45/46 CPU 秒、60 秒 wall、1 GiB AS、单文件 4 MiB；官方 Colab/Kaggle 优先，不可用时需根代理记录同一封存源的本地 fallback。任何超限是未完成，保留失败，不缩减世界数、菜单或门以补成成功。

与 v4 相比，唯一新增的第九逻辑臂必是已有六个物理 checkpoint 之一，所以完整 Actor 运算上限不增加；精确 PMF 及统计会多算一个逻辑别名。以已有执行成本估计 programs 约 2、selection 约 8、materialize 约 3、evaluate 约 30–35 CPU 秒；随机世界复杂度会改变实际成本，阶段上限是硬约束。

源码目录 `neuron_audit/bias3_v5/`；新增合同位于 `contracts.py`，其余行为增量集中在 `run.py` 和 receipt 包装。`prepare_bias3_v5.py` 只生成协议/输入包，不执行 science。预注册发布及远端回读之前，不运行任何一个科学阶段。

本研究只能比较声明菜单内的选择方式。它不证明全权重空间全局最优，不是同目标 Adam 对照，也不把 J 的有限 world 提升等同真实市场收益。放宽分量门后可能用均值损失换取 CVaR 或调用减少，所有组成量会原样展示。
