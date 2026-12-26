# 只读 Bellman 损失归因：LS159 失败的两个层次

日期：2026-12-25。全部结果基于已冻结的 LS159 v1 源、真实 E6 checkpoint 身份、既有训练 worlds 与已封存候选。没有新抽 world、重新训练、修改参数或读取测试记录。本诊断只定位访问状态/动作上的损失，不宣称生产权重的因果定位。

## 已执行结果

1. `verify_bellman_gap.py` 先验证四节点精确 DAG fixture，再核验已持久化的第一个真实 E6 训练 world（711 个物理状态、780 个增广状态）。helper 的 teacher actions/root、完整 PMF、调用数与原 `risk_graph`/`risk_summary` 逐个有理数相等，两个分解残差均为零。CPU 0.609403272 秒。第一个 world 中所有候选与 teacher 都在根提交，gap=0，所以它只能验证实现，不能解释总体退化。
2. `replay_training_attribution.py` 随后按原顺序只读重放全部 32 个 `TRAIN_PUBLICS`，避免挑选案例。它重新执行原 encoder 的只读 forward，未生成训练候选。全部状态的局部 gap 非负；逐 world 望远镜恒等式与最终混合 PMF 的完整 J 分解均精确成立。CPU 11.828371349 秒。

结果工件：`BELLMAN_GAP_VERIFICATION.json`、`TRAINING_BELLMAN_ATTRIBUTION.json`。后者 SHA256 为 `7ede847e35cfcdd0875e60ef900523ab9b8963008ebff346c2b7e8ecf6988550`。源码与输入摘要均在结果中绑定。运行时工作盘短暂已满，第二个脚本和结果先写入独立临时文件系统，完成后逐字复制回本目录；正式 LS159 源、seal 和参数文件未改变。

## 精确恒等式

在固定 law、固定 eta 和指定终端动作集合内，令 teacher 最优值为 $V^*$，动作值为 $Q^*$，候选到达概率为 $d_\pi$。定义

$$g(s,a)=V^*(s)-Q^*(s,a)\ge0.$$

有限 DAG 的流守恒给出

$$V^*(s_0)-V^\pi(s_0)=\sum_s d_\pi(s)g(s,\pi(s)).$$

root value 等于支持指标 $F_\eta$ 加共同常数 $\eta/4$。因此完整目标满足

$$J(\pi^*)-J(\pi)=\sum_s d_\pi(s)g(s,\pi(s))
 +\mathrm{eta\_gap}(\pi^*)-\mathrm{eta\_gap}(\pi).$$

fixture 特意令候选 gap 为 $47/300$、teacher 的 eta_gap 为 $2/5$、候选 eta_gap 为零，从而验证完整 J 差是 $167/300$，不是 $47/300$。先混合所有 world 的完整 PMF 再计算 CVaR 与 eta_gap，不能平均各 world 的 CVaR。

第一个 world 的检查同时使用 fixed-terminal 与 all-terminal 两种 teacher。32-world 汇总使用允许所有终端动作的 teacher，因而也能合法比较原 E6；其 teacher actions/root 与原 unrestricted teacher 完全一致。全部 32 个 world 的 unrestricted 与 restricted root 值差均为零，本次根值损失不能归因于终端动作限制。

为排除“root 值相同但不同最优策略调用数不同”的歧义，另用 `check_teacher_equivalence.py` 只读比较了全部 32 个训练 world 的实际 restricted/unrestricted teacher，**所有 action bytes、root 值、调用数与 payoff PMF 都相等**。这一步没有 encoder forward，CPU 6.027148787 秒，结果 `TEACHER_EQUIVALENCE.json`。因此下表中的 teacher 调用预算结论也适用于实际构造 v1 训练目标的 teacher。

## 32 个既有训练世界上的实际结果

以下是 learned-law 的训练集描述值，**不是独立测试性能或总体置信区间**。所有方法使用同一批 world；J 使用原始每次调用费 0.01。

| 策略 | 平均收益 | pooled CVaR95(loss) | inclusive calls | J | 距 teacher 的支持值 gap |
|---|---:|---:|---:|---:|---:|
| 原 E6 | 0.185810 | 1.106732 | 1.915260 | -0.110026 | 0.134258 |
| zero159 | 0.211462 | 1.069443 | 2.307690 | -0.078976 | 0.101999 |
| direct159 | 0.260324 | 1.176993 | 4.640506 | -0.080329 | 0.118979 |
| Adam159 | 0.236752 | 1.165376 | 4.205423 | -0.096646 | 0.128925 |
| direct147（前49维/动作） | 0.247727 | 1.165214 | 4.254161 | -0.086119 | 0.116622 |
| teacher | 0.332544 | 1.076784 | 3.695516 | 0.026393 | 0 |

### 第一层：teacher 的目标与验收预算不一致

teacher 相对原 E6 提升均值、降低 pooled tail risk，并提高 J，但平均调用从 1.915260 增至 3.695516，增加 **1.780257** 次；它在 13/32 个 world 上超过 E6 调用数。即使能完美实现这个 teacher，也不能保证通过“调用不超过原 E6”的硬门。原 0.01 软惩罚没有表达这个硬约束。

这不是 terminal restriction 的根值损失，也不是谱求解误差。下一轮需要让 teacher 和选择门使用一致的资源合同：例如在训练阶段固定一个明确的调用影子价菜单，或求解有调用预算约束的有限图目标。影子价菜单只是有限候选族，不是已经求得对偶最优值，也不保证另外的均值/风险约束。新的菜单与选择规则须在新数据前封存。

### 第二层：共享读出仍有明显的访问决策损失

teacher 相对 E6 可改善的固定-eta 支持值为 **0.1342575841**。direct159 仍损失 **0.1189789187**，只兑现该支持值空间的 **11.380113%**；其调用 4.640506 又比 teacher 高 **0.944990** 次。达到二次代理的近最优值并未解决这个策略损失。

direct159 的访问 gap 中，选择 READ 的贡献为 **0.0543752513**，选择 WAIT 的贡献为 **0.0333568378**，合计占 **73.737508%**。这是按候选实际访问概率加权的精确数值，而非对所有结构状态平均。

但不能把这 73.7% 全称为“多调用错误”：有些状态是在 READ 和 WAIT 之间选错；同时也存在过早终止。例如训练 world 14 的 tick=1 状态，direct 以概率 1 到达后选择 SUBMIT_0，teacher 选择 WAIT，局部支持损失 0.4706742697，对 32-world 混合贡献 0.0147085709。训练 world 30 的 tick=3 状态则是 READ 对 WAIT 的误排，混合贡献 0.0069597483。动作级证据已经可查，造成它的唯一参数坐标尚未建立。

zero159 的 teacher gap 0.1019987863 小于 direct159，训练 J 也略好于 direct159。它同样超出 E6 调用预算，不能因此自动采用；但它是必要的结构性对照，说明新增残差头不应只与旧 E6 比较，而应保留解析终端/belief 基线的行为。

## 能据此改变的下一轮设计

- **先修 teacher 的资源合同。** 每步与终端均使用 $c'=0.01+\lambda$ 的固定调用价时，目标 $Q_{cont}-Q_{stop}$ 仍为 $E[V_\lambda(child)]-U_0$；当前调用价抵消，未来调用价通过 child value 保留。因此现有终端 decoder 和 53 维特征可以不变，Gram 也可共享；RHS 与常数必须按 lambda 分别编译。最终验收仍使用原始成本 0.01。
- **把读取目标的误差与策略误差分开。** 预算一致 teacher 仍可能无法由共享球内的线性头实现。应保留 zero159 和相同目标/参数支持的 Adam；在下一轮预先规定动作排序或基线保持检查，而不是看到测试结果后改 loss 或半径。
- **保留原测试封存。** 本诊断没有载入 64 个测试 PMF，不能据它调整后再把同一测试当作首次泛化评估。新候选若继续研究，应使用新 train/selection/test 随机性，并完整报告选择后回退。

这些结论解释了为什么“二次代理求解器已正确”与“端到端质量 blocker 尚未关闭”可以同时成立。数学证书覆盖数值求解；本诊断覆盖访问状态/动作的损失归因；生产权重缺陷、真实行情与跨 law 泛化仍需各自的证据。

## 运行

```bash
python bellman/verify_bellman_gap.py \
  --ls159-root /path/to/ls159 \
  --run-root /path/to/ls159_run_v1

python bellman/replay_training_attribution.py \
  --ls159-root /path/to/ls159 \
  --run-root /path/to/ls159_run_v1
```

结果文件使用排他创建；已存在结果时不会覆盖原证据。可在另一个独立目录复制源码再验证，无需改正式实验源。
