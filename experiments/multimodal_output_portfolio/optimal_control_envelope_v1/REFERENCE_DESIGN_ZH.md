# Finite-control envelope：独立固定参考（UNRUN）

## 身份与执行边界

本包作者源尚未执行任何参考入口。两份 Python 源只经过 stdlib ast.parse 语法解析；没有 import 候选，没有模型、H、Rust、训练或普通 ref 写入。Root 是未来唯一正式参考执行者；本包不含实际数值结果。

对应理论为修订后 PROOF_ZH.md，10132 B / SHA256 8b4f4f552dd9b04a0e2658f6b99ea5a42d0685f40e130e81761595bb19189938。原稿同行包 cc2e21320b1f8b3ee975b7928c8e8d3217064908 与三段勘误包 f9a2800e1f9f66fef6e4c45be7225d53a28a337b 保留。参考不会修改原七件 HCSN same-forward 源，也不调用其入口。

源为 fraction_meter.py（151行）及 REFERENCE.py（403行），每件少于500行。只有 Python 标准库依赖。固定入口是从这两个精确文件所在目录运行 python REFERENCE.py；实际解释器、运行目录、外层 intent 仍待 Root 冻结，不能以这段说明代替执行授权。

## 固定有限模型

参数共同 C1 定义域为 theta∈(-1,1)；实际预定检查点只有 -1/2、0、1/2。因此两侧方向导数都在开邻域内，未把约束边界的不可行方向当作可行控制更新。

决策节点为0、1、2，每点合法动作恰为0、1；终端为3、4、5。八个策略是完整集合 {0,1}^3，不能按私有世界各选动作。公开 clock 是 (0,1,1,2,2,1)，所有费用固定0。每条行的两个child共享下一clock，节点1的行是零tick恒等流 E=1、E'=0。

| node/action | E(theta) | left child / P(theta) | right child / 1-P |
|---|---|---|---|
| 0/0 | 2+theta/4 | 1 / (1+theta)/2 | 2 |
| 0/1 | 3/2+theta/5 | 1 / (2-theta)/3 | 2 |
| 1/0 | 1 | 2 / (1+theta)/3 | 5 |
| 1/1 | 1 | 2 / (2-theta)/4 | 5 |
| 2/0 | 3/2+theta/6 | 3 / (1+theta)/2 | 4 |
| 2/1 | 5/4+theta/8 | 3 / (2-theta)/3 | 4 |

终端是 g3=-1+theta/5、g4=-3-theta/6、g5=-2+theta/4，均在[-4,0]内。所有正质量支持与合法菜单在共同开域固定。E、条件概率及g同时受同一theta影响，方向递推保留三项全导数，而非仅回传终端梯度。

节点2由根直接或经节点1共享。这里明确假设这些路径对应同一充分公共Markov状态，具有同样后续law、clock、C和资源；这是有限模型的前件，不是用state_id或encoder认证充分性。本例不是完整公共history前缀trie，不能拿此共享节点证明真实不同披露历史等价。零tick边仍由DAG顺序保留，不能直接移植成原public-trace的ordinal/instant准入。

正tick的有理 E 只是独立合成 clock factor，可写作 kappa=log(E)。未声称它们等于生产固定P0、Q32计时或物理费用律；零tick则严格E=1。条件均值始终先于 Phi_E。

## 精确与浮点检查分开

前三个case用 Fraction 精确枚举八个固定策略；每个策略独立反向求值并通过 Dual 有理数求导。随后另一条实现按显式 Phi_m/Phi_E 递推 Bellman方向导数，在三个节点分别比较最大策略值及活动策略方向包络。两个实现共享有理算术函数，但求导路径不同；这不是第三方数值求解器证明。

手算锚点包括 Phi_2(-2)=-8/3、Phi_m=8/9、Phi_E=-4/9。每条动作额外检查 clock 项与 -4q(1-q)·(E'/E)d 的恒等式，其中 q=-Phi/4。

独立精确并列case为 max(-2+theta,-2-theta)，在0方向导数为 |d|，两个活动梯度平均为0但该点是局部最小。这保留“任意Clarke元素为0不证明最大化驻优”的反例。

九个softcase使用三个theta与预先固定tau=(1/8,1/2,2)，在原同一DAG上做稳定归一化log-sum-exp：
S_v=tau·log(mean_a exp(Q_va(S_child)/tau))。
这部分仅 float64 固定绝对容差1e-10，明确不是区间或有理证明。记录每点原float hex、B_v和greedy动作；真实greedy策略值直接取先前八策略精确缓存，不新增策略求值。逐点检查：

- S_v∈[-4,0]，S_v≤V_v；
- V_v-S_v≤B_v，B_terminal=0，B_v=tau log2+max_a E_va sum_w P_vaw B_w；
- S_v≤J_greedy,v≤V_v，故V_v-J_greedy,v≤B_v。

归一化反例case使用同一个normalized_lse helper：两条0值动作的未归一化LSE=tau log2>0，归一化结果0；两条-2并列动作的soft梯度由实际归一化权重计算为0。没有把硬max的方向导数强塞成平滑导数。

三个精确单步case分别是：

1. 活动线性策略，eta=1/8，L=0，真实gain及下界都是1/8。
2. epsilon近活动策略：theta=1/8选择负斜率策略，epsilon=1/4、eta=1/16；真实gain=-1/16，忽略epsilon的+1/16结论错误，保留epsilon后的下界为-3/16。
3. 固定策略 -2+theta-theta^2，theta=0、eta=1/4、L=2；真实gain与二阶下界都为3/16。

## 固定清单与失败保留

预声明共17cases：3精确DAG、1并列/手算、9soft、1归一化、3单步。调用清单是24次固定策略求值、3次Bellman primal、6次Bellman方向、9次soft求值；没有oracle模型、随机数、参数搜索、数据加载、网络或重采样。

每个case先追加 incomplete 记录，随后逐项保存检查和已完成节点/策略。第一次异常停止后续case，保存 first_error、current_case、所有已完成/未完成前缀和算术工作记录；summary失败单列cleanup_error，不覆盖首因。入口一次性消费；不得在异常后自动再次调用或重置meter。即使失败，原完整输出应保留而不能仅留最终“失败”字样。

严格资源说明见 RESOURCE_ZH.md。实际case/check数、耗时、操作数、峰值位宽目前未观测；本包不会把静态预算写成测得值。
