# Encoder—动态 output portfolio 抽象：独立理论同行审阅

## 结论和固定范围

**ADMIT_CONDITIONAL_THEORY_ONLY。** 对有限完整状态、固定参考模型、共同动作标签/掩码、相同系数、有限 rank、合法低层值盒和逐完整条件状态的统一误差假设，聚合引理、精确提升定理、近似 B/P 界、可行 epsilon-net 界和有限样本 TV 联合界成立。未发现必须修改核心公式的确定反例。以下保留实施所需条件及反例，不把理论条件当作已完成的真实 encoder 资格。

全文固定审阅 `root_encoder_portfolio_abstraction_v1/THEORY_ZH.md`，10868 B / `b08cee4bd2a97ff921b89d51a210f3df6f1bd8457b23310db1687284e8320cce`。原字在 `provenance/THEORY_ZH.md`。另核新 G+ 理论 11989 B / `b6b13ec545682f8bae11697298e050bc67bdaf73807895215d077e0ee5b94bd7`，以及模型误差接口 19143 B / `5f7cfbf0a8ddb68451e51969c92e6f0367db188f50922edc03927b11c88e8936`，两件均保全原字。

本包仅静态阅读和纸面推导；0 项目函数、求解器、模型、codec、H、新科学调用或 Git ref 操作。新增 actual 全为 null。83c 的实际另包交付，不能替代本定理的假设。

## 1. 盒、反函数与逐 rank 固定点

κ=ρ−λ>0，直接有 F'_h(u)=1+hρ+hλ tanh u≥1+hκ；F_h 两端趋于正负无穷，故全局反函数存在，Lipschitz 常数≤γ=(1+hκ)⁻¹。由 log cosh M≤M，

\[
F_h(-M)\le-M-h\kappa M.
\]

若 v∈[−M_k,0]^X、r≥−R、M_k≥R/κ，则 G_p⁺(v)+hr≥−M_k−hR≥F_h(−M_k)，流备份属于原盒。Stop 也属于该盒。低层函数须满足 **w∈[−M_{k−1},0]^X**，再由 0≤c≤C 得 reset 下界−M_k、上界0。原稿的低层固定点归纳提供此条件；实现不能把“固定 w”解释为任意实函数。

固定合法低层时，Stop/reset 关于当前 v 为常数，流 γ 压缩，取最大/逐动作一致上确界仍 γ 压缩。Banach 定理逐层适用。整条 rank 向量不必 γ 压缩，reset 对低层系数是1；稿件没有作错误的整体压缩声称。有限动作有最大值；紧动作集和 p、r 连续时，由 G+ 的 TV 稳定性及反函数连续性也能取到最大值。所有 flow child、reset destination、预算更新必须落在声明状态域。

## 2. 聚合引理与精确策略提升

令 I_z={x:e(x)=z}，\bar p_z=Σ_{I_z}p_x。q≪p 保证零质量纤维自动 q(I_z)=0；正质量纤维上

\[
\sum_{I_z:p_x>0}q_x^2/p_x\ge(\sum_{I_z}q_x)^2/\bar p_z.
\]

求和减一给 D_p(q)≥D_\bar p(\bar q)。推前 \bar q 合法，线性值相同，惩罚随 D 非减，因此 G_p⁺(L\bar v)≥G_\bar p⁺(\bar v)。反向令 q_x=p_x\bar q_{e(x)}/\bar p_{e(x)}，零质量纤维取零，全部约束、D 和目标相等，得到等号。β=0 时两个可行集都只有基准概率；有限紧性保证最小值取得。证明无需球边界可微。

条件 (A) 下每个 flow、Stop、reset 与共同动作集均满足 T_X L=L T_Z。提升编码固定点是原固定点，唯一性与 rank 归纳推出值相等。同一逐状态、逐 rank 的**确定性最大值选择器**提升后也满足固定策略等式，故最优。动作自身可含随机生成，只须其完整 law 已作为该动作评分。

完整 joint law 不能由模态边缘替代：P(00)=P(11)=1/2、Q(01)=Q(10)=1/2 的两个二元模态边缘完全相同。value 在 {00,11} 上为0、在 {01,10} 上为−1，则任意 β 下 G_P⁺=0、G_Q⁺=−1。

## 3. 近似界与 reset 的独立作用

在相同提升候选 L\bar V_k* 处，聚合引理及新 G+ 的任意 β TV 界给 Ω_k=min{M_k,(M_k+βM_k²/2)τ_k}；反函数再给 Δ_F,k=γ(Ω_k+hδ_r)。h 只乘奖励率差，Stop 不乘 h 或 γ。

reset 先在相同候选低层 L\bar V_{k−1}* 处比较。其差≤|c−\bar c|+|\bar V_{k−1}*(e(D(x)))−\bar V_{k−1}*(\bar D(e(x)))|，正是式(3)。它只要求当前候选在两个目的地的差，无须外推到所有值函数，也不需未经证明的 embedding Lipschitz 常数。

逐选项比较其实给出更细关系：

\[
E_0\le\max\{\delta_S,\gamma E_0+\Delta_{F,0}\},\qquad
E_k\le\max\{\delta_S,\gamma E_k+\Delta_{F,k},E_{k-1}+\Delta_{R,k}\}.
\tag{P1}
\]

用 Δ_k=max{δ_S,Δ_F,k,Δ_R,k} 就是原 E_k≤Δ_k+max{γE_k,E_{k−1}}，分最大分支移项即可得 B 递推。提升的固定策略在编码模型中逐 rank 精确取最大值，原部署使用自己的 V^π_{k−1}，因此 P 同理，0≤V*−V^π≤B+P 正确。

可选更紧实现为 \widetilde B₀=max{δ_S,Δ_F,0/(1−γ)}，\widetilde B_k=max{δ_S,Δ_F,k/(1−γ),\widetilde B_{k−1}+Δ_R,k}；P 同形。若 E 超过三项，(P1)右侧每项都小于E，矛盾。原统一 Δ 版本保守但有效，无须因此修改冻结稿。

fee-only 反例：h=ρ=1、λ=β=0、M₀=R=2。u,v 编为同一z；flow分别自环，r=−1、Stop=−2，零层值均−1。另有 g 自环、r=0、Stop=0，故 V₀(g)=0；b 自环、r=−2、Stop=−1，故 V₀(b)=−1。rank1 令 D(u)=g、D(v)=b、fee均0。原根值变为0和−1。所有 flow 聚合 law、奖励、Stop、费用都一致，但 reset 目的地误差为1，不能省略。

## 4. 可行连续组合 epsilon-net

每个可行动作a都有仍可行的网格邻居b，||a−b||₁≤ε。声明的完整 law/reward Lipschitz 界给

\[
|T_a v-T_b v|\le\gamma[(M_k+\beta M_k^2/2)L_p+hL_r]\varepsilon.
\]

对a取上确界，Stop/reset完整保留，所以不增误差；网格是原集子集，差非负。式(6)成立，不需关于组合权重凹，也不需交换极限和最大值。

该条件不能自动套于 hard codec：a∈[0,1]，a<1/2 时转移δ_g，a≥1/2 时δ_b，跨边界TV为1而距离可任意小，没有有限统一 L_p。正面实现需证明实际随机输出 law 对控制量 Lipschitz，或另做硬分段的有限可达支持分析；不能以局部经验梯度/稠密网格替代假设(5)。

## 5. 有限样本 TV：公式正确，不能消去历史混叠

每个固定 cell 的每个非平凡类别子集A有独立 Bernoulli 指示样本；单侧 Hoeffding≤exp(−2mτ²)。TV=max_A[p(A)−\hat p(A)]，非平凡子集数2^d−2，N个cell联合取界就是式(7)。无需再乘2，因为补集已覆盖反方向；也无需不同cell互相独立。m预先固定、每cell iid 的条件不可删除。

sqrt阈值≤1时直接代入；阈值>1时TV≤1确定成立，所以式(8)的min截断正确。d=1精确为0。该事件控制完整固定law，随后依数据选择value或策略不需再按每个value做union bound。任意重新选择encoder、自适应停止采样、未采样状态和部署漂移不在此事件范围。

**必须明确统计 cell 对应的条件law。** 若仅按编码z采样，估计的是混合law r_z^a；式(8)控制TV(r_z^a,\hat r_z^a)，不直接控制第5节所需的每个完整x。正面接法是独立保留

\[
\tau_{abs}=\sup_{x,a}\operatorname{TV}(e_\#p_x^a,r_{e(x)}^a),\qquad
\tau_k\le\min\{1,\tau_{abs}+\tau_{stat}+\tau_{fit}\}.
\tag{P2}
\]

τ_fit 是经验law到部署law的统一TV。只有精确lumping或另证逐历史界，才能把τ_abs置零。原稿未声称已完成这项资格；建议实现将该字段独立保存，不能把“冻结encoder”误读为“充分encoder”。

纸面反例：e(u)=e(v)=z、e(g),e(b)分开；L在u/v分别到g/b，R分别到b/g。取上节h=ρ=1、λ=β=0、M₀=R=2，根r=0、Stop=−2，g,b仍有值0、−1。完整信息分别选L/R，根最优值都0。若样本在u/v等权混合，两动作的编码后继law都可精确等于(1/2,1/2)，统计误差为0，但每个完整根的TV是1/2。共享编码actor选L时，u值0，v值−1/2；增加混合cell样本数不会消除这条损失。

另一条实施路线：固定e，覆盖全部完整x,a cells，按各cell的预定m样本建立\hat p_x^a。在统一浓缩事件上，TV(e_#p_x^a,\hat p_x^a)≤τ_stat。实际拟合law \bar p即便利用同批数据，也可另算τ_fit=max_{x,a}TV(\hat p_x^a,\bar p_{e(x)}^a)，得到τ≤min{1,τ_stat+τ_fit}。这里数据复用成立是因为事件已同时控制完整law，而e和采样合同固定；不覆盖用同一数据任意重新选e。独立验证集只是获得这种合同的一种方式，平均验证loss不是uniform TV。

## 6. 随机动作、共享θ和可见状态

提升定理使用对已评分动作的确定性argmax选择。动作本身可以是随机生成机制，其随机性已纳入p_x^a；但不能把多个动作的value线性混合，当成原非线性NDU下的新随机策略值。

甚至在并列最佳动作间随机混合也可能降值。取h=β=1，value支持含−3/2、−1、0。A确定取−1；B各以1/2取−3/2和0。两者G+=G0=−1：B均值−3/4、方差9/16，旧q=(4/5,1/5)合法。等概率选择A/B形成新law时，均值−7/8、方差19/64，旧q仍全非负，所以

\[
G^+_{mix}=(1-\sqrt{83})/8<-1
\]

（83>81即证严格方向）。同一r和单调F_h⁻¹保留该差。因此随机actor要将实际混合law重新作为一个动作评分，或实际输出确定性动作；不要把“所有抽样动作原来并列最优”当值不变证明。这是部署ABI限制，未否定原稿的argmax选择器命题。

共享θ也未必能实现任意编码Bellman策略。正面桥接是保存同一θ对完整声明observation/mask的真实推理，用实际选择产生selected residual并计算自己的P；critic的完整residual和actor的selected residual分开。teacher标签、训练loss或逐状态使用不同θ都不能代替该记录。

e必须是actor可见历史的可计算函数。预算、输出承诺、共同噪声状态、rank若影响law/mask，须显式保留或证明纤维内一致。不能直接使用隐藏真实状态标签，也不能因离线条件化完整外生路径而把未来信息交给actor。

## 7. 可直接接模型的验收字段

| 部分 | 最小可核内容 |
| --- | --- |
| 状态/encoder | 固定e身份，完整状态到可见observation映射，预算/rank/mask及更新 |
| 聚合law | 有序joint child支持、完整cell count/概率、推前映射 |
| 误差 | exact TV或N/d/m/δ与iid来源；τ_abs、τ_fit单列 |
| Stop/reset | 同一Stop、费用、实际目的状态、候选低层差 |
| 连续控制 | 可行epsilon-net及真实统一L_p/L_r，或直接有限gap |
| Critic/actor | 完整和selected residual，同θ真实推理，部署自己的lower |
| 采用 | 同初态、同参考目标的新下界严格超过旧上界，否则HOLD |

本报告可作为上述有限合同的条件理论准入。没有新增encoder训练、自然输入law识别、连续时间收敛或HIA运行结果；均须另有真实来源与实际记录。原被审稿及已有profile未修改。
