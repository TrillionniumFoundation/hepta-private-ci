# 固定手算预期 V1（未执行）

所有问题都是 TEST_ONLY；五个重复十六进制 digest 仅是 schema 字面值，不声称真实来源。α=1/262144=2^-18。Q16(α)=Q16(−α)=0，Q16(2α)=0 是正好 1/2 时 ties-to-even。全部 group_key 为零。

表中能量为 ||Δ||²/2，绝不是 norm²。所有未注明父分数均为零，margin 为 1。编辑坐标始终按 editable_rows 升序；reduced 行顺序为 edited rivals 升序再 outside maximum，outside target 则按 edited rows 升序。

| 固定实例 | 独立预期 | 关键区分 |
|---|---|---|
| 同 key 的 h=α/y=0、h=−α/y=1；V2,J{0} | Δ=262144，能量34359738368；λ=(68719476736,0) | 同 key 不等于目标必须相同 |
| 同 h=α 的目标0与1；V2,J{0} | infeasible；Farkas λ=(1/2,1/2) | Cᵀλ=0,bᵀλ=1 |
| V3,J{0}，z=(0,0,1)，y=1 | outside_conflict，anchor0/competitor2 | 两个 outside 行差不能改 |
| V3,J{0}，z=(0,1,0)，y=1 | Δ=0，能量0，λ=0 | outside target 可以已可行，空 active 必须可用 |
| V4,J{0,2}，z=(0,1,0,2)，h=α，y=0 | Δ=(786432,0)，能量309237645312；λ=(0,206158430208) | 完整 outside max 在行3；只看一个竞争词会错 |
| V2,J{0,1}，h=α，y=0 | Δ=(131072,−131072)，能量17179869184；λ=34359738368 | O为空，不得捏造 outside 行 |
| h=0,z=(1,0),V2,J{0},y=0 | Δ=0，能量0，λ=0 | 零法向且 b=0 冗余 |
| h=0,z=(0,0),V2,J{0},y=0 | infeasible，Farkas λ=1 | 零法向、正 b |
| h=(α,2α,α) 三锚点、margin=(1,2,1)，V2,J{0},y全0 | Δ=262144，能量34359738368；λ=(68719476736,0,0) | Gram秩1、重复active，不强求全Gram可逆 |
| d2,h=(α,2α),V2,J{0},y=0 | Δ=(262144/5,524288/5)，能量34359738368/5；λ=68719476736/5 | 有理最优不必dyadic或F32可表示 |
| V4,J{0,1,2},h=α,y=0 | Δ=(262144,0,0)，能量34359738368；λ=(0,0,68719476736) | 三个编辑行及多个零乘子 |

第一例的两条折叠法向均为 +α，所以第一单行 active 见证满足另一行。第二例法向为 +α、−α，所以 λ=(1/2,1/2) 正好给归一化矛盾。第九例三条约束互为正倍数；其所有右端也按同倍数变化。

非二进例由 δ·(α,2α)≥1 的正交投影得到 δ=(α,2α)/(5α²)。因此 Δ、能量和乘子都由纸面式得到，不调用参考核或另一数值优化器。

## 固定 32 个公开入口

11 个表中实例分别做 solve、verify_literal 两次，共22次，预期均正常返回；其中3个 solve 为数学 infeasible，而非异常。verify 输入是冻结的手写见证，不是前一 solve 生成的见证。solve 自身结果也与手写完整见证相等，包括本版确定的字典序支持。

另6次 solve 输入拒绝：

1. group_key 人为改为1：GROUP_KEY_MISMATCH。
2. target=true：TARGET（bool不得当int）。
3. hidden 使用2/2：RATIONAL_CANONICAL。
4. 顶层额外字段：PROBLEM_FIELDS。
5. dimension=5：DIMENSION。
6. margin=0：MARGIN_POSITIVE。

另4次 verify 见证拒绝：

1. 合法Δ/λ但 half_norm=0：HALF_NORM_NOT_VALID。
2. 第一乘子为−1：KKT_NOT_VALID。
3. 问题 SHA 为全零：CERTIFICATE_PROBLEM_PIN。
4. delta 为缺失行的空列表：DELTA_SHAPE。

合计32次：22返回、10预期InputRejected。没有运行这些入口；没有故障注入、source monkeypatch、旧suite或模型。该有限集合不是对所有非法JSON、bit-cap失败或全部维数的穷举测试。资源/序列化失败仍按真实终态保存，不把预期数量当成实际事实。
