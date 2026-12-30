# 真实接口、来源与不能省略的边界

## 1. 固定节点算术 ABI

输入是 canonical reduced rational pair：[带符号十进制分子字符串，正分母字符串]。拒绝 bool、非约分、额外字段、重复案例名、p≤0、非归一 law、h≤0、负 beta、反向值盒或盒外 v。当前通用参考入口只允许 n≤16、h≤4、beta≤4、K 位于 [-16,16]，并对有理数及重要中间量实行 8192-bit 帽。固定实验只能消费 FIXED_INPUTS.json 的确切原字，不能用通用接口扩大实验域。

参考核和保存核分别读同一原始 p、v、h、beta、K、可选 qhat。记录原 G、其 q/g 的区间、整球判据、整个盒判据、当前点合法性和概率约束 G+ 的独立可行上下界。whole_box_q_margins_squared 是式(13)右边减左边的精确有理数，不是浮点 tolerance。

beta=0 显式退化到唯一 q=p。beta>0 的 KKT 候选必须严格在散度球内，且 tau 的保存下端点严格正。边界球候选可用于理论 gap，却不能进入含 1/tau 的残差 API；零概率 q 坐标不等同于球面。S 与 tau 的正根用 Q96 两端点包住，保存核只读其平方证明，不调用 isqrt。

q_star_divergence 与 q_star_radius_slack 都是独立有效区间。它们的端点不应逐端相加并要求恰等于半径；共同精确值满足 d+h t²=beta²h，区间相关性要用符号关系或正确区间包含处理。

## 2. 当前 DS 的值与费用

READSET 中 ds_value.py、jw_law_risk.py 和 root-exposure 输入定义是当前保存正文；jw_budget.py 的费用实现也完整保全。十六原子 flow：h=1/4、beta=1/2、gamma=4/5、flow fee=实际 refine 原词提升值+4P；entry/controller 在折扣外，reset 不折扣，prefix 根部只扣一次。

初始层是固定两请求 μ=(1/2,1/2) 的 G_{h0=1/2,beta0=1/4}，不是无风险均值。当前 p 由实际 marginal law 生成，不能把 16 项当作不受约束的 logits；调用者必须提供原 law Jacobian、完整 atom 次序及 T/A/I/V 与 T/I/A/V 的置换。

内层读回必须绑定同一个 owner、W、row、state、head、policy、费用、目标、原始 source 和输入。数学 q/g 记录不是这些身份的替代物。正常的源/进程准入仍由未来外层和 root 完成。

## 3. 可调用训练增量

固定有限图、固定 hard 质量表及固定合法策略时，一个 flow 向 child 传播 gamma*q，向 nominal law 传播 gamma*g；共享子节点/同一 W 的入边累加，reset 的真实 origin 与 carry 两链各自保留。p 的切向总和必须为零；raw weight 或 softmax 的归一化 Jacobian只接一次。

真实 exposure 的 held drive 为 sum alpha_m*d_m，其反向是 alpha_bar_m=<held_bar,d_m>、drive_bar_m=alpha_m*held_bar。当前 flow law 在这一份额使用前计算；同节点 alpha 通过后继物理状态和下一 law 产生路径，不能虚构当行 dp/dalpha。末 flow 后仅 frozen-hard Stop 时条件 exposure 种子为零。当前源码用不同 keep_live 与 actual 资格区分保存 JVP 和 fresh VJP，本文没有复用已释放 tape。

encoder 的确定状态映射、同输入的条件随机 law、跨请求固定 μ 是三件事。这里没有训练 μ，也没有把 shared projection W 叫作 foundation 全塔梯度。hard codec/argmax/分支切换、真实采样与拓扑变化仍需独立可微条件或真实端点评分。

## 4. 内外层接受合同

内层概率问题是 min：可行 qhat 目标为 upper，目标减 KKT gap 为 lower。完整动作矩形控制问题是 max：所有动作有效 upper 的 max 才是控制 upper；可实现策略的 lower 必须以自己 children 重算。共享 actor 未必能表达逐状态矩形最优表，没有 actor 可实现性原件时 deployment lower 留空。

原 G 与 G+ 相等是先决条件，不满足时只允许单列新概率约束问题，不能静默采用更高的 G+ 作为旧目标改善。候选最终通过同输入、同 μ、同费用、同风险参数的真实 own lower>baseline own upper；若旧 ordinary J 双门仍在任务合同中，它必须另行真实通过。梯度、单个 q 的精度、某个可行 alpha 或这14合成行均不能替代该门。
