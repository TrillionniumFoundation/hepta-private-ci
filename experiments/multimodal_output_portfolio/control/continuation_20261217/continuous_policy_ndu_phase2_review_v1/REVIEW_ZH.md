# Phase II 独立数学与源码审阅

## 结论与必要的范围修正

只读审阅了 continuous_policy_ndu_phase2_v1 的 THEORY_ZH.md 全文与 optimize_two_stage_ndu.py 全部 670 行。源码35,910 B，SHA256 `4351c7679d29ad24cb0dee2fba729d13a5384792c2eedd0d2073e17f0da0f64d`；理论8,695 B，SHA256 `30831cb5e1c60686f7aa1c223eb6940d22d614ca6e9dba93ea6d5b49d648fb13`。另读原精确 R、catalogue reader 相关定义和 v1→exact-real v2 完整文本差分，没有执行、AST、import 或 compile 这些程序。

**未发现递归梯度、整段二次回退、P15 修复、80-bit 递归包围或所写弱对偶上界中的数学/实现错误。** 当前没有运行有限差分、候选、优化器或求解器，因此不宣称数值检查已通过或优化已经改善目标。

有三处必须写清，防止后续扩大结论：

1. **全局 upper 的类是固定原生成核上的 box4 精确实数连续头类**，接口为 `q=(1+11 softmax(1.5 tanh(Wf+b)))/16`，且满足原 κ。它不自动覆盖 Hamilton16 量化执行类。旧 Hamilton law 可作独立性能参考；不能仅凭同一个 checkpoint/115 参数，就用此 upper 减其价值并称该类的 optimality gap。已有 span 排除针对的正是旧目标表的共享实数表示。P16 仅为另行核过条件的实际两阶段 continuous/fine64 law 提供类包含证明。
2. **TV 实施条件须逐 context 成立**：对每个原输入 c、同一个固定叶质量 support，要求 `TV(actual_c,candidate_c)≤γ`。八输入混合分布 TV≤γ 不足以守住逐请求质量门，因为误差可集中于一个 context。逐 context 的质量变化不超过该行范围 s_cm 乘 TV，故原缓冲 `δ64+s_cm γ` 才能推出实际质量仍≥原 κ。
3. “同预算”准确指相同初值、maxiter、ftol 和射线菜单。实现的工作 **CPU25秒/wall40秒由两次搜索共享**，不是每次各有一个独立的25秒CPU时段。优化效率的比较应保留这个区别。

v1 已冻结，本审阅不修改它。这些范围意见已发给 ROOT 和 Phase II 作者，供 exact-real v2 与独立 upper 采用。

## 1. 递归梯度的两条链都完整

局部权重归一为 π_i=w_i/S，S=Σw_i。令

\[
H=m-\alpha v=m-\alpha\sum_i\pi_i x_i^2+\alpha m^2,
\quad ay+by^3=H,\quad D=a+3by^2.
\]

对概率求导，A_i=x_i−αx_i²+2αmx_i。归一化链给

\[
\partial_{w_i}y=(A_i-\sum_j\pi_jA_j)/(SD),\qquad
\partial_{x_i}y=\pi_i[1-2\alpha(x_i-m)]/D.
\]

这正是 local_value 的 weight_gradient 和 child_gradient。weight_gradient 是对未归一权重的导数，不能被固定组质量下的 logit derivative 替代。

叶 i∈G 同时改变公开组质量 W_G=Σ_{i∈G}μ_i 以及组内条件值 y_G，因此

\[
\partial_{\mu_i}J_c=
\partial_{W_G}R_{root}
+(\partial_{y_G}R_{root})(\partial_{\mu_i}y_G).
\]

recursive_float 使用 outer.weight_gradient[g+1] 加 outer.child_gradient[g+1]×inner[g].weight_gradient[j]；根 STOP 单取根 weight derivative。组到达概率和组内条件 law 两项都存在，未把 actor feature 重新拆成额外 filtration。

evaluate_z 的叶 law 为 μ_0=r_4、μ_i=h_i r_a c_b，其中子 STOP 的 h=1/2，子继续终叶 h=1/4。每阶段 softmax 链为

\[
\partial_{z_j}q_a=(11/16)p_a(\mathbf1_{a=j}-p_j).
\]

根、子四维 block 分别乘 h_i c_b 和 h_i r_a；根 STOP 的子 block 为零。质量 Jacobian 使用同一个叶概率导数乘 (Q−κ)/s。三个活跃模态与 scales[m+1] 的索引相符。全局目标梯度平均八 context；质量门逐 context 保留，没有被平均弱化。

两 profile×两方向×两步长的差分检查是尚待运行的坐标链实现检查，不替代上述推导，也不证明全局最优。

## 2. P15 修复与完整前缀二次可行性

由 p_i=(16q_i−1)/11，

\[
p_i\le15p_j\iff240q_j-16q_i-14\ge0.
\]

repair 使用的正是这个线性 slack。uniform q_i=1/5 时每个 slack=154/5>0。若提案某 slack=b<0、uniform slack=a，则射线必须满足 t≤a/(a−b)。代码取全部此类界与1的最小值，再在确需修复时乘 (2^40−1)/2^40 形成内部余量。最终 stage 精确核归一、底票及 P15。binary64 softmax 先转 Fraction 并精确归一、再构造 q 的次序也正确。

根、子双线性质量沿共同直线 q(t) 成为 g(t)=At²+Bt+C。ray_coefficients 以 g(0)、g(1/2)、g(1) 使用

\[
A=2[g(1)+g(0)-2g(1/2)],\quad B=g(1)-g(0)-A.
\]

该恒等式正确。ray_minimum 检查0、λ，并在 A>0且0<−B/(2A)<λ时加入内部凸顶点 C−B²/(4A)。A≤0 时最小值位于端点；A=0没有除零；顶点恰为端点也已检查。

源码对全部32原质量式及24追加缓冲式检查整个前缀，且 q 的第五分量与前四分量沿同一线段变化。P15 的凸性保证阶段 law 沿线仍可表示。没有只检查两个质量端点的漏洞。

严格余量只用于非恒定活跃行；八条恒零 text 行不应被要求严格正。原独立 audit 已核完整32/24多项式系数，不只是 seed 点相等。有限13点菜单未必包含非零进展，保留 index3 是正确行为。

## 3. 80-bit R 的包围有效

原 reader 核 φ=reward_q32_raw/2^32∈[0,1]。这种分母为2^32的数可被binary64精确表示，Fraction.from_float恢复原Q32值；源码还核乘2^32后分母为一。质量直接来自原有理数据。

α≤1/2、x_i∈[0,1]给

\[
\partial_{x_i}H=\pi_i[1-2\alpha(x_i-m)]\ge0.
\]

隐式左侧导数 a+3by²>0，所以 R 对子值逐坐标单调。用全体子区间下端、全体上端分别计算后取逆像外端点，是有效外包；没有把相关的 mean 和 variance 当成独立区间乱组合。

mean/MV 的 a=1、b=0由原 inverse_interval 给精确 Fraction。implicit a=9/8、b=1/64，以原 BITS=80二分；单次逆像宽度2^-80，逆函数斜率≤8/9。组内先按reach归一、根再乘回reach，所有权重精确且 groups 完整划分73叶。根层继承宽度加新逆像宽度满足原2^-77门。

exact_assess 每个context先算七个 continuation、再算根，最后精确平均八根。候选下界必须大于参考上界才报告严格改进；区间相交时不根据binary64选择结果补发严格结论。

v1六policy×三profile×八context×八aggregate=1152次。exact-real v2删除两项实际Torch reference后，四policy对应12cohort、768次；assessed[2:]及assessed[:2]的切片一致。核心计算未改。原R.START仅绑定一次driver START，原100秒守卫保持。

## 4. 全局 LP upper 和可报告的 gap

固定profiles、φ∈[0,1]、α≤1/2保证局部RHS非负。a≥1、b≥0且风险惩罚非负，故0≤R≤m/a。原公开图里根STOP经过一次aggregator，其余叶经过公开continuation和根两次，所以

\[
J_c\le\mu_{c0}\phi_{c0}/a+\sum_{i>0}\mu_{ci}\phi_{ci}/a^2.
\]

这里用的是aggregator层数，不是再扣一次物理叶depth费用。以原mapping的μ_ci=chance_ci·u_variable(ci)代入，目标系数为每个变量汇总对应叶chance·φ/a或chance·φ/a²后乘1/8。

原flow、minmass、alias、ratio及已证明必要的共享根行，加原κ，可作为包含精确实数连续头类的外松弛。**upper LP不能加入Phase II的δ64、γ或P15充分子类限制**，否则可能失去对原完整连续类的包含关系；这些限制可用于候选搜索。Phase II作者已确认独立upper只用原κ。

对Eu=e、Fu≥f、u≥0，任意有理自由y和非负有理z，定义d=Eᵀy−Fᵀz−c。逐项弱对偶给

\[
c^Tu=e^Ty-z^TFu-d^Tu
\le e^Ty-f^Tz+\sum_k\epsilon_k\sum_{j\in k}u_j,
\quad\epsilon_k=\max_{j\in k}(-d_j)_+.
\]

每context的占用总量为2−u_root,STOP≤2，因此B=eᵀy−fᵀz+2Σε_k的符号和系数都正确。c已含1/8，修复项不能再除8。无需相信浮点dual可行或求解器success；必须用原矩阵精确核转换后的y、z非负性和全部residual。

若B确为此全类upper，候选属于此类并过原κ，其NDU下界为L，才有0≤J*−J(candidate)≤B−L。它提供可核global gap，不将局部SLSQP变成全局最优。Hamilton16 law仍是独立参考，不能无包含证明就改称该类gap。

## 5. ROOT 的 P16 实现引理：精确证明

令S_n(x)=Σ_{k=0}^n x^k/k!。S_5(14/5)=720653/46875，第六项为470596/703125，故

\[
S_6(14/5)=11280391/703125
=16+30391/703125>16.
\]

正Taylor余项给exp(14/5)>16，即log16<14/5。又exp4>S_4(4)=103/3，因而

\[
\tanh2>\frac{103/3-1}{103/3+1}=50/53,
\quad3\tanh2>150/53=14/5+8/265>14/5.
\]

因此log16<3tanh2，严格不等式没有缺口。

对每个阶段的正概率向量p，若max p≤16 min p，取

\[
\ell_i=\log p_i-\tfrac12(\max_j\log p_j+\min_j\log p_j).
\]

则|ell_i|≤log16/2<1.5tanh2，且softmax(ell)=p。令阶段预激活R_i=atanh(ell_i^R/1.5)、C_i=atanh(ell_i^C/1.5)，均严格属于(-2,2)。原特征(h16,r,1−r,mask4)在root为r=1、child为r=1/2。令

\[
W16_i=R_i-C_i,\quad W17_i=-(R_i-C_i),\quad b_i=C_i,
\]

其余权重为零，则同一共享affine在两阶段分别恰为R、C；全部115个实数参数属于box4。

用于实际保存law时须逐项核：

- continuous：F32概率原词有限、严格正，同一阶段全部节点五词相同；按原接口精确归一为p，max p≤16min p。归一不改变ratio。
- fine64：整数w同stage相同、各项正、Σw=N=2^60、max w≤16min w。令p=w/N，则q64=(N+11w)/2^64=(1+11p)/16，可用同一引理。
- **ratio针对latent p或fine权重w；带底票的q的max/min≤16不能替代它。**
- 这些law还须过原κ，才能属于质量约束upper集合。actual incumbent若节点并非同stage同law，不能自动套两阶段引理。

该证明不声称原F32参数本身就是精确log/atanh逆映射，不声称新实数参数已舍入或执行，也不保证泛化。fine64的执行law仍以每步新的均匀独立、按原信息规则隐藏的来源字为条件；本表示证明不验证真实随机源或其成本。

## 6. exact-real v2 差分结论

v2去掉尚不存在的Torch三结果/F32候选前置，只保留固定index3实数、原Hamilton leaf law及两候选，明确不关闭F32/deployment blocker。完整diff中四policy切片、12cohort/768R计数、全部四law质量验收一致；梯度、回退和精确递归代码与v1相同。未发现该差分引入科学代码错误。

后续应按声明预算执行并独立核实际输出，不再把静态审阅代替数值结果；失败以真实错误定位，不能预填成功、抬高资源门或改写旧终态。
