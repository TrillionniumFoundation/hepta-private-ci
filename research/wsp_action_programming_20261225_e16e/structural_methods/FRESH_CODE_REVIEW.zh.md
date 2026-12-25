# Fresh512 当前代码审阅

审阅日期：2026-12-25 UTC。完整当前身份见 `FRESH_REVIEW_RECEIPT.json`。本审阅未获取 entropy、生成世界、调用 Actor/teacher、执行 bootstrap 或重跑 sweep，也未修改主线程源码。

## 结论

没有发现阻断已声明 pooled fresh 评估的数学、选样、参数冻结或统计错误。主线程在审阅后报告已启动正式运行；此后应保持源与同一 tape 不变。本记录不是运行完成或最终结果通过的证明。

唯一已知非阻断缺口是失败回执的输出额度：`run.py:35` 对所有产物使用同一总额度断言，`run.py:113` 在异常后仍用它写 RESULT。若普通输出耗尽额度，最终错误回执也可能保存失败；成功运行的指标计算不受此问题影响。该问题已在 entropy 前报告，未由本审阅修改。现在不建议修改运行源码；任何失败都应保留原 tape 与已有部分产物，不重抽。

## 关键检查

| 代码位置 | 结论 |
|---|---|
| `run.py:67`、`inputs.py:30` | INTENT 与前序 direct/Adam 执行的源码、协议及 fit archive 逐层绑定。`evaluate.load_candidates` 验证原 INTENT、冻结清单及精确参数重构。 |
| `inputs.py:40` | 12份具体1272字节的 F64 参数及精确范数在 entropy 前保存，随后保存 FAMILY_BEFORE_ENTROPY。 |
| `inputs.py:47` | 历史6480项、base model、接口、原 source identity、资格 helper 均校验原身份。 |
| `inputs.py:57` | 两个生成器支持的费用保守界及2^-40浮点裕量在 entropy 前保存，要求总费用严格小于2。 |
| `inputs.py:75` | qualification fixture pin 已补齐；完整旧177/76,984物理态资格检查先于 entropy。 |
| `worlds.py:14` | 唯一 tape 经过文件与目录 fsync 后，才生成 proposals。接受后的 peers 不加入历史排除集，按唯一序号保留重复样本。 |
| `worlds.py:48`、`:76`、`:118` | 全部 public worlds→全部 graphs→全部固定 actions→independent PMFs，顺序正确。 |
| `worlds.py:101`、`:107` | teacher 与编辑动作均只使用 learned 信息；两种 law 复用同一动作，不从 independent 结果重选。 |
| `worlds.py:140` | 两种 law 的 child/fee 结构交叉相等，支持复用同一 augmented key 映射。 |

图生成阶段需要原 Actor 对象及 OwnTableLaw；合同限制的是图完成之前不评价 edited policy，不是禁止构造 Actor 对象。fresh 状态仍在 `worlds.py:89` 调用真实原 Actor，并逐字比较 continuation q；旧177资格检查没有替代这些 fresh 检查。

## 统计结论

当前协议已明确 formal_population_target 为 pooled 等权 IID/OOD mixture，分域只作描述。`statistics.py:99` 仅对512例整体调用一次 inference，因此12编辑×2 laws×2 baselines×2指标=96个单侧事件。

mean 差为 edited−baseline，calls 改善为 baseline−edited。payoff 区间[-3,1]与calls区间[1,7]给出一般 paired difference 宽度8与12。`statistics.py:59` 用精确正项部分和证明 e^8>1920，故 log(96/0.05)<8；第38行整数平方根加一个 dyadic 单位保证向上包络。所得保守半径约为 mean 0.707107、calls 1.060660。

4000次 bootstrap 在两个256例域内分别生成 multinomial 重采样权重；同一 replicate 的权重作用于全部96列，保持世界配对。输出是近似、逐项描述性95%区间，不具有 Hoeffding 的 simultaneous 含义。经验 CVaR 为精确样本 PMF 指标，没有总体 J/CVaR 改善保证。

固定 eta teacher 只对声明的固定 eta 支持目标精确，不能额外称为真实 pooled NDU 的全局最优 teacher。

## 资源与记录边界

540 CPU秒在旧177资格检查前设置，包含所有后续阶段，不能当作 fresh 阶段独享的预算。原 `risk_graph.augment` 第47行限制每世界32,768个 augmented states，第54行限制本次累计524,288个；后者相当于512世界平均1024个。物理状态数不能直接替代 augmented 计数；fresh Counter 不包含旧资格检查的状态。

没有试跑或证明资源预算一定够用。若触限，应标记 incomplete，保留原 tape、proposals、graphs、actions，不能补抽、剔除困难世界或改参数。初次缺少 qualification_fixture 与96项报告域歧义均已在 entropy 前关闭。源码迁到共同父目录且字节不变，不改变当前相对导入结构。
