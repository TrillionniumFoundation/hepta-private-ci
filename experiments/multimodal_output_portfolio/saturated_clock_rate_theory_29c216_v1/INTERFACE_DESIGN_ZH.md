# 饱和 clock-rate 的最小接线与资格边界

## 1. 当前交付是什么

这是 `independent-clock-radial-saturation.v1` 的证明与 source-only 条件证书接口。现有 QP、原标量 C0、MM4、B2、N7、目标和费用均保持原字。本片没有执行新求解、超越函数、候选 import、梯度、模型、codec、目标读取或远端调用。

新代码 `source/certificate_port.py` 只做精确 Fraction 输入验证、原 QP KKT/对偶见证检查、已有风险区间的组合和全局 gap 汇总。它没有 optimizer loop，没有调用 `allocator.solve`，没有 exp/tanh/sqrt，没有模型接口，也没有执行入口。原 `source/vendor/allocator.py` 是已审源码的逐字副本，身份见 SOURCE_PINS。未来 runner 可使用原 solve；本片未运行它。

## 2. 问题与上游严格风险接口

`ClockProblem` 固定 1–4 个模态，以 Fraction tuple 保存 a、d、k、u、v 和 B/A/K。d、k 严格正，u、v、B/A/K 非负；所有原问题输入沿用256 bit门。D限对角，原约束与预算不变。源不能根据计算结果改风险尺度、费率、预算或活跃模态集合。

能量域从全部可行域先算

`Sbar = min(dot(v,u), B*max(v_i/k_i for u_i>0))`。

全部上限为0时 Sbar=0。不能从某个候选能量建立覆盖域。当前组合器要求固定网格包含0和Sbar，严格递增；正域最多4097点，零域恰一节点。这个源码输入上限不是实际运行授权或完成时间保证；未来实验仍须单独固定具体网格和调用预算。

`RiskEnclosure(energy, value=[g.lo,g.hi], derivative=[gprime.lo,gprime.hi], primitive_source_sha256, retained_return_sha256)` 的两个区间须由独立已准入严格 primitive 给出。全部 endpoint 是有理数，拒绝隐式 float 转换。字符串SHA只标识来源，**不会单独证明真实覆盖**。同一证书使用同一 primitive source；每个具体 return 的hash独立保留。

组合器把外部区间与主稿已证明的解析范围相交：

`g in [-A*min(s,1), -A*max(0,s-2*s*s/3)]`；

`gprime in [-A, min(0,-A+(4*A/3)*s)]`。

交集为空必须失败。非空不等于覆盖真实值，因此输出始终为 `conditional_on_supplied_risk_enclosures=true`、`risk_enclosure_truth_verified_here=false`。

未来严格 primitive 可以在 q=0 直接返回 g=0、g'=-A、g''=4A/3；q>0 先严格包围 sqrt(q)，再通过已有严格指数区间形成 tanh、sech²及导数。除法下界必须严格正。若复用现有 exp_point 的固定指数域[-64,64]，则需显式保证 `2*sqrt(Sbar)<=64`，或另发布有证明的新域；不能悄悄扩大原门。求g''用于稳定面时还须保留0..4A/3相交，不能以近零浮点差商代替。以上 primitive **尚未在本片实现/运行**。

## 3. 两批风险返回和原 QP 的完整顺序

未来单次固定调用顺序如下。中途失败保留已有请求/返回，不能自动细化网格或换风险范围。

1. 固定问题、范围、完整网格和 primitive source，保存输入及身份。
2. 获取并先保留每个网格 q 的真实严格风险区间。
3. `qp_requests(problem, risk_grid)` 生成原 `allocator.Problem`；其 marginal 为 `a + gprime.hi*v`，内层 activation_fee 必须为0，其他 d/k/u/B原值不变。派生marginal仍须通过原256 bit门，不裁位或偷偷舍入。
4. 对每个问题调用一次原 `allocator.solve`，保存完整返回；从 `continuous_rates`、`resource_shadow_price` 构造 `QPWitness`。不得仅保留 chosen_rates 或优化器成功bool。
5. `candidate_energy_requests` 检验每个原KKT见证并返回实际候选能量 v·r。对这些能量再获取并先保存真实g区间；不能把网格切线值当成真实g。
6. `certify` 验原KKT/对偶等值，组合节点Taylor上界、完整cell上界和真实候选下界，保留所有中间Fraction、区间和来源；最后才断言预算/阈值。
7. 对结果使用 `exact_projection`；Fraction显式投影为分子/分母字符串，tuple与list分别带type。不能直接json.dumps Fraction，也不能混淆原tuple类型与JSON数组。

接口不创建第二套 QP 搜索。`_checked_qp` 对每个保存见证同时核原check_kkt和精确对偶值；原QP函数没有被修改。未来也可另建只需dual上界的近似内层，但那是新入口，本片入口仍严格要求原KKT/零内层gap。

## 4. 返回的正确语义

`conditional_optimum_interval=[L,U]` 覆盖当前局部真实饱和Hamiltonian的全局最大值，前提是所有外部风险区间真实。L来自零候选或实际可行r的真实g下界。U是两个完整上界的最小值：

`max_j(c_j.hi + W_j_upper) + (4*A/3)*delta^2/2`；

`max_cells(c_left.hi + W_right_upper)`。

当Sbar=0，第二个上界取唯一节点上界。任意 `U<L` 是失败，不交换端点或放宽门。

`global_gap=U-L` 包括 supplied interval widths；输出 `grid_remainder` 只是其中一个来源，不冒充全部误差。每个grid/candidate risk、QPWitness、KKT、dual coordinates、primal/dual值、cell上界、候选能量及真实目标区间全部返回。实际运行时这些原返回须先持久保全，再进入 assertions。

`strict_curvature_chi>0` 是统一严格凹性的充分门。代码给出候选到真实唯一解的D距离平方界 `2*gap/chi`；chi<=0时返回None，不声称没有最优解。组合器不返回经典rate梯度，也不返回真实hard输出或神经网络最优性。

K仅为当前可避免、同现金位置的一次启动费。`U<=K`给certified_idle，`L>K`给certified_positive_candidate，其余unresolved。后一项只证明保存候选优于idle；不是已知精确最优速率。根本没有能证明风险区间的上游原件时，只能保留条件结果，不能标实际控制已准入。

## 5. 稳定面反传：可复用部分与必须新增部分

在精确最优 q*=v·r* 和稳定活跃面下，调用原QP的marginal VJP取得P作用，再组合

`Ja*cot = P*cot + lambda/(1-lambda*v·P*v) * (P*v) * (v·P*cot)`。

lambda=g''(q*)，分母须严格正。这是饱和风险的额外反馈；仅复用P不是全Jacobian。原矩阵接口可用两次VJP作用得到这个表达，但不是把有理上界QP的P冒充真实irrational marginal处的P。

本片没有实现这个Jacobian入口。真实计算还须严格包围真实q*和g''，验证整包围内face相同、边界/预算互补裕量稳定，并保留正分母。若只拿有限网格候选及一般global gap，不能自动获得普通Jacobian。

弱面方向导数必须使用有效曲率 `D-lambda*v*v^T` 的critical-cone问题；原对角 `rates_directional` 不可无更改复用。启动开关处分支导数、原clock sqrt(r)路径导数、NN反传与hard codec跳变分别对待。

## 6. 下一次最小资格应覆盖的关系（设计，未运行）

不预设新实验已授权，也不重复旧QP纯资格。只需有意义地验证新组合关系：零A/零能量精确退化；真风险值与切线值区分；全域网格端点/间隙；跨K的三种判定；不满足chi仍保留全局gap；主稿第7节的有理反例不能被q=0局部解误判；无primitive原件时只能条件结论；weak face不使用普通Jacobian。稳定面rank-one反馈另有独立解析/方向导数资格时再实现。

数学证明不依赖一份试验通过。下一运行的具体节点数、strict primitive数、QP数、位数/时间/内存/归档门须由根在完整源审后固定；当前没有数值START、actual ZIP、或候选成功记录。
