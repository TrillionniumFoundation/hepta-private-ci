# 冻结经验 entropic 区间与训练接受接口：窄静态复核

结论：本次已读范围内未见区间方向、Q32 容差或有限 oracle 命名的静态阻断。仅源码与手工数学复核；没有执行候选、AST、import、exp/log、训练、oracle 或实际结果收件。

## 固定原件与实读范围

- reference e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40，8862 B，SHA256 bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a：242 行全文。
- worker f6e0d6c34c785af1c5bcb9ad8aa2d7ff1f9f60cb：实读 run 的240–401行，含 batch、四臂 proposal/commit、held-out比较、代表输出和最终计数声明。
- tree 15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16：实读常量、strict_batch156–169、improvement172–177、oracle180–258。
- codec 7f2c83f45169bc53bdc63029402d00bc070f9ceb：实读 quality/joint_quality/fee/q32165–193，另核固定模态和payload常量。没有将这些选段称四个科学模块重新全文验收。

## 严格区间与实际接受

1. reference 将合法 F64 原词解为有理数，拒绝非有限词、重复 JSON key、非整数 count/reward 与越域输入。正 count 和中心原子保证归一化 partition 至少1/total；eta、原 payoff、中心化 span 和理性数位数均有显式门。
2. exp 的缩放后自变量≤1/2，40阶交错部分和用41阶尾上界向下扩；后续最多六次区间平方。log 的96项 atanh 展开使用193次尾上界；负的二进制缩放指数乘log2时，端点顺序反转正确。
3. CE 由 log 单调性取 center−log(upper_partition)/eta 为下端、反向为上端，并与真实 payoff 的min/max相交；输出宽≤2^-100。不借一个浮点点估计替代区间；optional point 是否在区间内不是生产接受条件。
4. 真实 strict_batch 输入为8 contexts、584 atoms、8192总count、eta原词为1、continuation为0；其输入原字SHA与reference报告/count绑定。core明确 interval_for_declared_exact_inputs=true，但 input_provenance_verified=false、population_error_bound=null、production_adopted=false。
5. codec 的精确reward四舍五入Q32有单原子误差≤2^-33。CE的单调性与常数平移等变使每条law的CE误差≤2^-33，两个law之差最多2^-32。实际improvement要求 new.lower−old.upper > 2^-32，故所报告 unquantized_ce_gain_lower 的严格正方向成立。
6. worker 的三个 gated 臂仅在该严格比较成立时采用proposal；joint_ungated臂明确允许无条件commit。训练集门不保证held-out提升，held-out比较只记录新的有限数据结果，不选择proposal。

## oracle 与未证明边界

固定generator下的t16算子将每个五动作正整数count的一个基础单位保留，再把余下11单位给最小partition项；对区间两端分别应用同一单调函数给有效包络。
完整public-history分组所定义的自由dyadic策略是放松类。lower relaxed partition / upper candidate partition 的负log给有限经验quantized CE regret上界，再加2^-32处理原reward量化。
这不证明共享NN策略可实现该放松最优，也不消去decoder外层优化、压缩观测信息差或自然总体误差。源码实际 shared_neural_policy_optimality_claimed=false、outer_generator_global_optimality_claimed=false、population_error_bound=null。
当前真实训练结果、16个decision、代表text或完整checkpoint没有由本次重新收件或重算；本peer不能作为这些实际结果的PASS。Git原字身份仅限定本次源码范围，不能认证外部bank来源。
