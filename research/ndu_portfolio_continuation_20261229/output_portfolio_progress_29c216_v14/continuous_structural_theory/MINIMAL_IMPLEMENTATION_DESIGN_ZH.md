# 最小可执行推进次序

本文件是源码设计，未实现新的数值执行，不改 cell v1/v2 冻结源码。优先解决真实连续全域 upper 的保守性，不增加同样的有限点网格来替代证明。

## A. 第一增量：使用新全盒常数的保存算术收紧

前提是 cell v2 的完整 producer、独立 reader 和 root actual admission 均已闭合。失败的 v1 reader 前缀不作合格父输入。

输入最小集：完整固定 CELL_INPUT、已准入的 root admission、完整 SUMMARY/JOURNAL/MATH_INDEX、所有九个（或提前完成的较少个）cell bound、所有 event、它们的原始 pin；中心完整表的资格由被明确绑定的父 reader admission 继承，不伪称本 consumer 重算了图／G+。新定理和精确源码身份也必须固定。

核心新函数可为：

`tighten_saved_cover(parent_originals, theorem_identity) -> complete_replacement_bounds, cover, gap`

它只做精确有理算术：逐原树 parent-before-child，以新全盒 Ltilde 和原中心 optimal.upper 算 `min(0,new_parent_upper,old_cell_upper,Ucenter+sum(radius*Ltilde))`。旧 cell upper 自身也是已验有效项，可保留；每个 min 候选都记录。原可执行 own lower、完整策略 pin 和 shared theta 不改变。按原最后 cover 求全局 upper，原最好 own lower 不变，输出新 gap。所有 parent、child 和未活动原 cell 原件仍保留，不能只改最终SUMMARY一个数字。

独立 reader 应从原 cell 几何、原中心 upper、原已准入 lower 和三个明确有理常数重新计算全部替换 bound、完整cover和gap。不得导入 producer 收紧函数。它无需新 sqrt、G+、build_graph 或模型调用；这仍是一次新的保存算术验证，不称新 forward。

输出至少包含：新旧常数、每格所有 upper 项、新旧 gap、保持不变的 theta/own policy pins、全 parent 来源和结论 `CERTIFIED_EPS` 或 `BUDGET_HOLD`。如果空交或 upper<feasible lower，必须拒绝，不能截断为0。新常数依赖 optimal-continuation 定理，不写入任意 own kernel。

## B. 第二增量：真正全 cell interval-DP upper

若 A 后 gap 仍大，保持同一个完整Theta和既有cell覆盖；每个 cell 独立生成全域物理多项式证据和 upper-DP，不先增加新中心。

建议分成两个小模块：

1. `physical_polynomial_ranges(cell, fixed_history_topology)`：对每个 coordinate 保存 theta1^i theta3^j 的六个有理系数（i≤1,j≤2）、origin/Reset/raw桥、角点及可行 stationary 点。质量先按系数求和。Flow law r 的完整multi-affine系数与八角极值原件保留。
2. `interval_optimal_upper(cell, primitive_ranges, retained_point_kernel)`：Stop取全cell质量上端减P；Reset按其同刻child upper减P；Flow取真实四原子净 child upper，在 r_l/r_u 各调用一次完整G+ point核，取两upper最大后减P+hC_T；再与独立的状态上界0及有效parent upper相交。最后对所有合法动作取max。

这个 upper-only 递推不需要猜全cell lower：单调性连接真实child到保存upper，law凸性把一维r最大化降到两个端点。不能把两个端点的最小值用作 lower。全局 lower 仍来自父已完整重评的中心 own 策略。若以后需要 q-box 或动作支配，再独立增加真正 lower 包围，不复用不存在的 lower。

每个 cell 最多104 Flow×2 law端点=208个原point核调用；九格最多1872根对。完整保存全部564节点、814动作的 upper关系及两端点根见证。该数量是结构上界，不承诺 CPU/字长/磁盘必能在既有预算完成；实际执行 profile 必须另审。没有新的 theta 点或模型训练。

独立 reader 从源固定 origin/exposure/transition 的局部公式重建多项式，另一路检查完整极值候选（含二次 stationary 点、线性退化、边界相等），再以原独立 `verify_gplus` 检查两条完整point见证和精确四原子概率；它不重新求根。逐 rank 独立重放所有 upper，核同一费用、clock、fuel、gamma1和fixed mu。最后输出 `min(phase-A upper,interval-DP upper,parent upper)`，每项保留出处。

## C. 后续局部 q-box/LP 与单侧符号

已有更紧 optimal child 包围后，可按完整本地理论构造 q-box，并与(11)密度范围及 simplex相交。必须核 sum lower≤1≤sum upper。对导数区间的上下端分别解四原子支撑问题；保存可行q和阈值lambda的primal/dual相等证书，无浮点LP oracle。

law直接项优先用本稿(21)的精确四原子mixed contrast，保留有符号区间，而非只用绝对振幅常数。一层theta2总导数非正可进入根child区间；若所有可能最优root动作的总上端也非正，才准许用下theta2面覆盖其全域最优。不满足就保留整个轴，不宣称单调。

theta3的直接份额项由(22)给符号门，但必须叠加真实物理总方向。theta1的第一请求偶对称不延伸成整个两请求目标偶对称。严格动作支配需全cell证书；中心strict margin本身不够。

## 固定否定检查建议

以下均是将来新增source的固定错误输入，尚未运行：把旧raw当成Reset后z；遗漏11额外P；把n1的budget条件降到不足完成Stop；给任意own表套499/2000；把root Reset当免费机会；用upper-vector的跨度资格替代真实optimal跨度或反之；用law两端的min作lower；漏掉二次多项式内部stationary点；把optimal值在theta角点的最大值当全cell最大；只改SUMMARY不重算parent/leaf；将q当law余切；把仅一层theta2符号当两层全局符号；漏掉theta3状态总导数；丢失一个原覆盖叶；接受空交；用未完整准入的v1前缀取代v2 actual。

第一优先级是 A：它直接利用新证明改进已有连续全域证据，保留相同已算中心，不靠多跑点数。B 才增加严格全cell区间运算；C 是更精细的局部导数/面缩减，不能反过来成为推迟第一条已可证明增量的理由。
