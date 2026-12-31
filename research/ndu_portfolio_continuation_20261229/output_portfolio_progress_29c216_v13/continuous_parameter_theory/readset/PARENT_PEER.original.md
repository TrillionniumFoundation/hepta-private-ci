# 连续三参数盒统一界：独立数学同行审查

**结论：ADMIT_CONDITIONAL_PAPER_THEOREM，must_fix=[]。** 对固定 gamma1 参考模型、固定完整历史策略类及 Theta=[−1,1]^3，原稿的 ψ 振幅界、三项物理/law 导数界、三项精确 Lipschitz 常数和连续盒覆盖上界成立。没有运行任何数学函数、项目模块、H 或 Git；本结论不是连续参数求解实际。

唯一正文：continuous_parameter_cell_bound_v1/THEORY_ZH.md，5,700 B，SHA256 233c506445b03badd880f3fa6dd1bbfbb29b7ac99ee802ea08f6024efc009831。完整原文与本次核对的物理源码、gamma1 递推、方向源码、固定输入和 e9a5 manifest 已逐字保存在 readset；原稿未改。

## 1. 先核递推域，而非由有限样本外推

该模型初始 n=2、fuel=1、budget=8。Flow 降 n 并分别扣 1 pre unit 和 1 或 2 post units；Reset 严格降 fuel、扣 1 unit、n 不变、时间不变；Stop 扣 1 unit。所有动作在整个 θ 盒内合法且历史树结构不变。原 physical_model.py 的 old gamma=4/5 只保留为物理身份；dc_control.py 效用明确使用 gamma=1，P=1/2000，H=1/4，C_T=1/1000。

由 α∈[3/32,13/32]，每个 Flow 是 z 与 {0,1} 原子的凸组合，origin 也在[0,1]^4，故所有历史 raw 均在该盒内，terminal quality g=−1+sum(raw)/4∈[−1,0]。Reset 保留 raw，不得用 reset 后 z 的新导数替换 raw 的旧导数。

对任意完整固定策略，按 rank=2n+k 归纳：

\[
-1-bP-nHC_T\le V^\pi\le0.
\]

Stop 明显满足；Reset child 的 b 减1，随后减 P，恰回该下界。Flow 的第 i 个 child 的 b 减1+r_i、n 减1，净 child 再减 r_iP 后，统一下界为

\[
-1-(b-1)P-(n-1)HC_T.
\]

G+ 是对概率密度约束的现金等变、单调风险值，所以其结果在最小与最大净 child 之间；再减 P+HC_T 回到父域。上界由非负费用成立。该归纳同时覆盖所有动作和最优 max，并未把出域点送进截断算子。

允许 Flow 的节点 b≤8、n≤2，故净 child 振幅最多
\[
W=1+7/2000+1/4000=803/800.
\]
这是 whole-box/all-policy 界，不依赖 13 个已登记 θ 的任何计算结果。

## 2. ψ 振幅与半 L1 常数

写 a=min v、b=max v、D=b−a，m∈[a,b]，s=sqrt(1+Var/h)≥1。在每次局部计算中固定 m、s，函数
\[
f(x)=x-\frac{\beta}{2s}(x-m)^2
\]
满足 f′(x)=1−β(x−m)/s≥1−βD>0。这里用于证明 ψ_i=f(v_i) 的极值位置；不把“固定 m、s”误当作对整个 G 求导时忽略它们。

因此
\[
\operatorname{span}\psi
=D\left[1-\frac{\beta}{2s}(a+b-2m)\right].
\]
因为 |a+b−2m|≤D，
\[
\operatorname{span}\psi
\le D\left(1+\frac{\beta D}{2s}\right)
\le W(1+\beta W/2)=M.
\]
β=1/2 时 M=803·4003/(800·3200)=3,214,409/2,560,000，与原文完全一致。

对任意零和 law 切线 d，令 c 为 ψ 最小与最大值的中点。则 d·ψ=d·(ψ−c1)，从而
\[
|d\cdot\psi|\le \tfrac12\operatorname{span}(\psi)\|d\|_1
\le M\|d\|_1/2.
\]
不能丢掉零和条件；本模型四项 dp 的和严格为零。无需假设四模态独立，完整相关四原子律一直保留。

另由 q_i=p_i[1−β(v_i−m)/s]，q_i≥p_i(1−βW)>0，sum q_i=1；该条件不仅保证 G0=G+，也保证后面的导数传播是概率加权。所有 θ 的 p_i≥23/128，βW=803/1600<1，严格支持域成立。

## 3. 物理导数与 Reset 的两个状态

固定已经发生的离散历史后，θ2 只改变 law，不改变该历史的确定物理状态，所以 ∂₂z=∂₂raw=∂₂g=0。这不消除 θ2 对总体效用的 law 项。

初始 origin 的 |∂₁z_m|=1/32、∂₃z_m=0，初始 raw 与 θ 无关。每次 Flow：
\[
\partial_1z'_m=(1-\alpha_m)\partial_1z_m,\qquad
\partial_3z'_m=(1-\alpha_m)\partial_3z_m
                +(\partial_3\alpha_m)(e_m-z_m).
\]
使用 1−α_m≤29/32、|∂₃α_m|=1/32、|e_m−z_m|≤1 得到原递推界。两次 Flow 后，|∂₃z_m|≤(1+29/32)/32=61/1024；|∂₁z_m|始终≤1/32。

Reset 对 z 重新赋 origin，因此 ∂₁z 恢复为 ±1/32、∂₃z=0。但 raw 和 draw 保留最近生成的值，后续 Stop 的质量导数继续使用这些保留值。raw 要么是初始不依赖 θ 的输入，要么是至多两次 Flow 后某个 z，故无论 Reset 在何时发生，仍有
\[
|\partial_1g|\le1/32,\quad \partial_2g=0,\quad
|\partial_3g|\le61/1024.
\]

对一个仍允许 Flow 的节点，n≥1，而原 n=2 且任何 Reset 都不增加 n，因此它之前至多发生一次 Flow。此时其动态 z 的 |∂₃z_m|≤1/32；若期间 Reset，则进一步归零。这是 law 第三坐标界能用 1/32，而不是全程 61/1024 的关键。

t=1/4+(z_r+z_s)/4+θ2/32，四个 Delta_i 的绝对值均为1/4，其绝对值和恰1。因此 ||∂_jp||₁=|∂_jt|，分别不超过 1/64、1/32、1/64。θ1 的符号抵消可能给更小值，但证明没有依赖这种抵消。

## 4. 为什么只有两份 law 界，而非 104 或 564 份

固定策略的局部全导数是
\[
\partial_j V_i
=\sum_e q_{ie}\partial_j V_{child(e)}
 +\sum_e(\partial_jp_{ie})\psi_{ie}
\]
（Flow），Reset 只传递 child 导数，Stop 给 terminal quality 导数。所有直接费用、H、β、μ 均固定。随机 post fee 已在 v 中，会改变 ψ，但没有额外直接 θ 导数。

定义一条辅助倾斜路径：在固定策略的每个 Flow 按 q 选择 child，Reset 确定跳转，Stop 结束。q 是概率且 rank 严降，所以该路径合法、有限，绝无归一化损失。递归展开等于辅助路径上 terminal 导数与沿途局部 law 项的期望。这只是导数表达，不宣称 q 是原 nominal 采样律。

每条这样的路径仍最多两次 Flow，一次 Reset；Reset 不会重新获得 Flow 次数。故
\[
|\partial_jJ_\pi|\le Q_j+2\cdot(MD_j/2)=Q_j+MD_j,
\]
其中 Q=(1/32,0,61/1024)，D=(1/64,1/32,1/64)。固定两个请求的 μ 和为1，继续保持这个界。完整树上不同分支的 law 项按 q 到达概率求和，不能直接按 Flow 节点数累加。

三项精确常数为：

|坐标|公式|精确分数|
|---|---|---|
|θ1|1/32+M/64|8334409/163840000|
|θ2|M/32|3214409/81920000|
|θ3|61/1024+M/64|12974409/163840000|

这些分数已纸面逐项通分核对；没有调用数值或 Fraction 程序求值。

## 5. 连续盒、动作切换和全局上界

每个固定历史策略在严格正支持域具有连续导数。连接 θ 与 η 的线段位于凸盒 Theta 内，沿线积分给
\[
|J_\pi(\theta)-J_\pi(\eta)|
\le\sum_jL_j|\theta_j-\eta_j|.
\]
这里的策略保持同一完整历史动作表，不能在取导数过程中重新运行 argmax。盒边界可用域内单侧极限；无需调用受审函数去计算盒外参数。

有限图的动作集合对 θ 不变，全部完整可行策略构成同一个有限集合；Bellman 最优值等于这些 Jπ 的最大。取同一个策略在两点比较，再对策略取最大，统一 Lipschitz 界即传给 V*。该证明允许最优动作切换，不需 V* 在切换点可微。

任一闭子盒的中心 c、半宽 r 与合法中心上界 Uc 给全单元上界 Uc+ΣLj rj。有效父单元上界可和子界取 min。完整叶覆盖上的 max upper 和所有已经核准的可行 (θ,π) 的 max lower，构成整个 Theta 的全局 gap。13 个孤立点并非覆盖证据，但其基点可作为整个 Theta 的中心给一个保守统一上界；进一步收紧通常需要新中心计算。

## 6. 后继可执行范围

没有要求修改当前 5,700 B 证明。实现时有三个需要明确落实而非补数学假设的边界：

1. 初始完整覆盖尚未有有效上界或可行 lower 时，不能输出伪造有限 gap；可以保持 NOT_INITIALIZED/HOLD，或使用另外已经证明并明确保存的先验上下界。只有真正闭合的 bounds 才进入 cell registry。
2. 父单元在两个 child 的完整有效上界都保存之前保持有效；失败、耗帽、unknown 不能留下覆盖空洞。剪枝单元仍保留其覆盖上界，不能从 Uglobal 的来源中消失。
3. 使用数字 Lj 时应保持这三个精确分数，或用另有证明的向外包围；center upper、own feasible lower、目标/source/参数身份分别核验。边界、资源与全部输出仍需单独运行载体，本文没有给出实际时间或 artifact 大小保证。

不能把这些常数转交给新 encoder、HCSN、decoder、任意可训练 nominal law、可训练费用、可训练 β/h/μ 或其他 Flow/Reset 次数而不重新推导。它们也不证明盒外全局最优、大模型训练成功或硬件成本正确。

本 peer 的完整来源与 pins 见 READSET.json；原 joint 八核已在独立 e9a5 source peer 完整审阅。此次仅给此新解析命题的独立数学审查，所有 actual 与 root approval 均保持空。
