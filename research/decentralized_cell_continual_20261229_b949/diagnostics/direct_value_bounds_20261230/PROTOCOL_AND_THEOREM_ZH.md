# 直接价值界：前瞻理论与验收冻结

## 对象
固定 d9288f9126b23abc85752b122e901fc3321a6ba0 有限支持算子、原 IEEE 参数、真实 child 身份、完整 critic digest、矩盒和费用。最多127节点、64动作、4层。不重跑36个已通过直接矩案例。本轮只解决T02已经选最优动作、根regret仍0.4191338926233410的critic锚定损失。保留旧结果。

## 条件与证明
实际终端payoff属于M4有效公共域[−4,0]与给定区间的交集；所有比较使用同一固定实际action转移律，概率对应列举child，其完整critic一、二阶矩落在绑定盒与有限支持可行域的交集；实际费用属于[0,1/32]与给定费用盒的交集。以下结论依赖这些条件，不证明未知真实概率、校准或来源授权。

记critic为v_i，真实最优值为V*_i，完整策略值为Vπ_i。原非负e+、e−满足V*≤v+e+、Vπ≥v−e−。
Φ(Z)=EZ−β(√(1+VarZ)−1)，Z∈[−4,0]。有限概率向量上的坐标偏导为p_j[1−β(z_j−EZ)/√(1+VarZ)]。4β<1保证偏导非负，总和为1；故Φ坐标单调且sup范数1-Lipschitz。零概率坐标无贡献。
h(x)=(1+ρ)x+λlogcosh(x)，h'≥1+ρ−λ>0，逆函数Lipschitz常数C=1/(1+ρ−λ)。

比较实际值与max(V*,v)、min(Vπ,v)，两者仍在值域内。对原critic动作backup合法区间[q−_ia,q+_ia]：
U_i=max_a(q+_ia+C max_child e+)，
L_i=q−_iπ(i)−C max_selected_child e−。
由上述单调性与Lipschitz性，V*≤U，Vπ≥L。因此
upper=min(0,v+e+,U)，
lower=max(−4,v−e−,L)，
regret≤min(4,e++e−,upper−lower)。
这些是两个合法界的交集，不损失包含性且不比旧界差。
终端直接用payoff区间。终端无动作，两个值使用同一个实际payoff，故V*=Vπ，regret=0，即使payoff区间非退化。

## 实现约束
保留e+/e−的逐位计算和传播，不传播有号误差，不改贪心策略。复用已算upper residual和未截断lower residual恢复U、L；不增加inverse、risk、sqrt或带权child误差计算。终端复用原payoff包络。每节点新增value_intersections计数一次，上限127；原分类与上限不变，上限和5877→6004，总限额仍8192。计数检查原持久deadline；最终完整输出门禁保留；lower>upper拒绝。新schema为hepta.complete-critic-finite-support-direct-value-bounds.v1。记录原锚定界与未交集直接界，权限DENY_ALL。

## 冻结控制
保留T01–T05实际树与概率，去掉不再比较的连续支持策略预期。新增T06单terminal、critic−4、payoff−1；T07单terminal、critic0、payoff区间[−3,−2]。
anchored与direct各7次公开bind、7次公开residual，独立源/runtime/进程。direct再6次拒绝：未知矩、旧完整critic、未选动作不相容、真实inverse后受控晚到、同一deadline持久过期、128次真实新增计数超过127。拒绝没有root/policy/gap，晚到保留已执行算术。

两组entered/returned分别封存后再用独立110位Decimal/Fraction参考，不导入候选；矩极值用独立有理凸多边形裁剪，不复用A/B公式。逐节点复核实际有限律、策略、backup、e+/e−、直接界和regret；新界不宽于旧界，包含实际值。两模式旧policy/backup/E/工作计数逐项相等，新节点计数等于节点数，昂贵算术计数相等。

容差1e−70，向外舍入余量1e−45，严格改善阈值1e−30。T01/T02/T05/T06/T07根regret≤1e−45；T03保留较差策略与正的真实遗憾，新界与真实遗憾相差≤1e−45。T04只要求多层有效，不预设零。所有根界不变差，至少5项严格改善。
每进程：120秒墙钟、1GiB地址空间、120/121秒软硬CPU、16MiB文件、128描述符、单线程。保留所有失败。模型前向、训练、原生/HIA运行均为0。

## 冻结时状态
本地环境先切为offline，apply_patch实际失败。本输入在工具编排内从保留原输入构造并直接提交GitHub，未运行候选。完整实现与执行器另行冻结、回读后才能执行。Git提交不计为实验运行。

## 执行前独立审查补充

原固定参数的精确C为1152921504606846976/1170215327175949681；4β<1且4(ρ−λ)≥1/32。由logcosh4≤4，h(−4)≤−4−4(ρ−λ)≤−4−1/32，而h(0)=0。Φ单调性使Φ(Z)∈[−4,0]，故合法fee后仍在原h逆函数域内，后向值保持M4。这是原算子已有有效域；若raw terminal box为[−5,−3]，实际条件仍是与[−4,0]的交集，不能容许实际payoff−5。T07的零遗憾来自共同terminal payoff，价值区间仍为[−3,−2]，不能推断点值。

direct_propagated_bounds记录先裁到[−4,0]、尚未与critic锚定界交集的U/L。真正输出再与旧界交集，参考按此精确语义复核。本补充在完整源冻结和任何新候选执行之前提交，INPUTS不变。
