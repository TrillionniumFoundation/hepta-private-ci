# 作者自审：证明、源码身份与未执行边界

这是作者纸面/原文字节自审，不是独立同行审阅，不是未来36例运行，也不是7727第二消费者。冻结过程只可解析JSON、AST和核文件字节/ZIP，不导入项目。

## 已逐项复核的数学关系

| 项目 | 关键关系 | 必须保留的条件 |
|---|---|---|
| q与现金 | Σq=1；(1−βD)p≤q≤(1+βD)p | 固定同p/h/β，共同值盒；盒外不自动单调 |
| 凹性 | Hessian方向界≤−β zᵀC_pz/S³ | β≥0；允许现金方向、零概率和β=0退化 |
| 一步一致性 | 原始差商恰为γ_h[H+e_m−β(sqrt差)] | γ_h=(1+ρh)⁻¹、ρ≥0、真实归一化方差非负 |
| Taylor | 均值交叉项消失；Var(√hZ+e)的交叉误差≤2M1SK_h h^(3/2) | 同条件有限law、Eξ=0、Cov I、导数覆盖完整一步域 |
| 稀有jump | 冻时刻Var=hΣλd²−h²(Σλd)²；推进时间后的误差(14a)/(14b)均O(h²) | 事件概率hλ；时钟前进不可省，不能用于每步固定概率/幅度 |
| allocation | Q PSD，B非正；Hessian风险括号⪰Q/A³ | D/R/critic固定；成本凸；实际可行域明确 |
| 二次替代 | 0≤H−H_quad≤E_quad；regret≤g+E_quad | 利用已证明单侧误差；额外双侧误差不能漏计 |
| reset/QVI | 即时reset不折扣；终点禁止干预可不连续 | 完整state、fuel不恢复、可测策略及边界另核 |
| jump comparison | 正权重需要1+κ>0；κ=−βu/S | 足够积分条件仍需；Lipschitz alone不够 |
| 梯度范围 | 子值q链式和law切向g项分别存在 | 条件hard/policy固定VJP不能称完整hardcodec梯度 |

## 真实旧源码核对

原9e SOURCE_MANIFEST逐项连接jw_contract、jw_projection_bridge和qvi_batch全字节；未运行它们。前两份全文读取；qvi_batch仅新审前95行常量/State ABI，完整副本其余部分没有被本稿冒认新独立审阅。

旧fixed-quarter输出份额、风险h/discount、HORIZON2、TICKS16和真实qvi DT/AGE/TAU分开列示。此处没有断言三钟相等，未把16×浮点DT称为精确墙钟计时，也未把physical分布状态内部扩散称为已采样Brownian输出。

## 未来36例的状态

合同七组×四网格=28记录，补充平方根五点、一个负q、一个终端reset、一个解析jump比较控制共8记录。此计数是输入合同的metadata，不是实际运行计数。所有预期关系均为待未来checker检查的目标；没有写入passed=true或actual identity。

新的runtime profile没有注册，也没有借用旧owned runtime。work/close/CPU/AS仅为有限未来预算提案。完成后需根审producer和真正独立reader，再按实际可用Colab/Kaggle合同派发；不存在自动重试或长期循环。

## 文献与独立性

三篇一手来源的读取范围已明示；没有重新分发受限论文全文，没有把摘要替代整篇证明。正文的局部证明与显式反例自含。作者自审不能替代根或另一个agent的数学peer；其审阅与本包actual字段分别保持未填。

## 冻结前的明确修正

根在完整阅读未冻结草稿时指出第4节Y_h命名与第2节时钟推进不一致。旧草稿26,689 B / 8eb3761ea3711d792f60bd36d7e38dbbf9acb104ba6fd4d1e141e20c7188bd05原字保存在相邻continuous_output_control_limit_v1_draft_history目录。本最终正文将精确纯jump关系限定为Ŷ_h=φ(t,Ŝ_h)，并对真实Y_h=φ(t+h,Ŝ_h)补充(14a)/(14b)的显式O(h²)余项；φ=t、Λ=0反例也保留。该修正未运行任何候选或改变原科学源码。
