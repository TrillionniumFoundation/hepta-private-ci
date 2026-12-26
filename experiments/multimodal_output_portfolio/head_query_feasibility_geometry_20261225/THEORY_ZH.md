# 固定 full400 query head 的可行性：动作空间上界、表示约束与同预算更新

状态：纯数学推导与下一协议设计；没有导入科学模块、读取新模型数组、重跑训练、求解本文的新优化问题或读取517确认集。本文不改变任何已冻结实验。研究对象固定为 [3391ae7a6b68a5fb95dc193a25498b4149265d59](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3391ae7a6b68a5fb95dc193a25498b4149265d59/experiments/multimodal_output_portfolio/query_head_branch_training_20261225)，science manifest c6e6e1b91379bf9f6921a5fa72f174bfe275810243911415d358613973a3cedb。

这不是重新发明此前有限联合目标律的 terminal 优化：枚举 token、像素强凸和固定点是同一数学结构。这里的新工作是按实际3391评分完整代入常数，把它接到已冻结37/19费用、真实非熵 H、受盒约束的共享378参数头、可见等价类，以及可检验的优化诊断。最重要的区分是：**有限训练未过门、整个共享头类不可行、甚至自由输出也不可行，是三个不同命题。**

## 1. 实际评分与不变合同

固定一个合法可见历史 h（静态 parent16，或一次真实查询后 child16）。令 β_h=(β_hy) 为三个联合目标假设的完整后验，标签为 l_y，缺失图像 J_y∈[0,1]^32；label 可重复，不能假设三个类别必不相同。目标支持只在离线 scorer 使用，生成函数不接收它或已实现的隐藏 Y。

head 输出十类 token 概率 π∈Δ_10 和32个连续像素 u。32个可见像素在输出和目标中都复制同一输入，故其误差严格为零。当前奖励不是 log likelihood，也不是平均正确类概率之后再套风险：

\[
G_y(k,u)=\tfrac12{\bf1}_{k=l_y}+\tfrac12
             \left(1-\frac{\|u-J_y\|^2}{64}\right).
\tag{1}
\]

一般先保留可见部分的target-dependent常数
\[
c_y=\sum_{j\in\mathrm{VISIBLE}}(x_j-t_{yj})^2.
\]
本source中 image=observed.copy()；targets 是 observed[:,None,:] 的复制，随后只覆盖 MISSING；生成也只覆盖 image[:,MISSING]。因此对每个y，可见target与输出逐坐标都是同一observed，c_y=0；不是假设所有任务可见误差都为零。如果另一个合同允许可见目标不同，下式的c_y就必须保留。其对u恒定、可以吸收进正权重，但不能删去其对风险/目标后验的影响。

取 η=4，γ=1−exp(−η/2)，a=η/128。完整 target×token 指数矩为

\[
m_\beta(\pi,u)
=e^{-\eta/2}\sum_y\beta_y e^{a(\|u-J_y\|^2+c_y)}
               (1-\gamma\pi_{l_y}).
\tag{2}
\]

Terminal CE 是 T=−η⁻¹log m。因为仅32/64像素可能有误且都在[0,1]，G∈[1/4,1]，因此 T∈[1/4,1]。这比一般[0,1]奖励界更窄，但仍只适用于本连续 completion 评分，不是PNG量化结论。

原 source 实现为 observation_terminal.py 的 conditional、component、log_moment；hq_objective.py 才引入事件 law、费用和 H。下文令 P=.0005：

\[
C_Q=-\eta^{-1}\log\sum_{i,e}\nu_i p_{ie}
            m_{\beta_{ie}}(\pi_{ie},u_{ie})-37P,
\quad
C_S=-\eta^{-1}\log\sum_i\nu_i
            m_{\beta_i}(\pi_i,u_i)-19P.
\tag{3}
\]

ν_i=1/2 是这两个已暴露 development context 的固定权重。费用在矩中等价于乘 exp(η37P) 或 exp(η19P)，不能减平均路径费用冒充一般随机费用。这里同一分支费用恒定，(3)的外移合法。

旧硬参考 B19 是原件中保存的准确F64值，永不由新头或近似显示值替换。新 derived bare 的值仍须按其实际结果判断，不能因其名称而认定通过旧硬门。另训练的 static378 是独立强对照，不是可移动的可行性基线。

## 2. 自由 terminal 动作空间的确切结构

### 命题1：固定图像时，存在确定性 token 最优解

对固定u，(2)对π线性。令
\[
s_j(u)=\sum_{y:l_y=j}\beta_y e^{a\|u-J_y\|^2}.
\]
最大CE等价于最小矩，故可以取 π=e_j，其中 j 最大化 s_j。若有并列，最优混合也可以存在；并不意味着每个最优解都是顶点。任何不在目标标签集合中的类别都有 s_j=0，被某个正质量标签严格支配。因此只需枚举至多三个不同标签。

该结论不是“直接取最大β”。例如三标签先验(1/2,1/3,1/6)，J_1=J_3=0、J_2=1（32个坐标均如此），固定u=0时，s_1=1/2，s_2=e/3>1/2。完整联合风险会选择第二标签。把图像与token目标拆成独立边缘律会改变这个问题。

### 命题2：固定token动作的像素问题严格凸，唯一解在支持凸包

固定j，设
\[
w_{jy}=\beta_y e^{a c_y-(\eta/2){\bf1}_{l_y=j}}>0,\quad
F_j(u)=\eta^{-1}\log\sum_y w_{jy}e^{a\|u-J_y\|^2},
\quad T_j(u)=\tfrac12-F_j(u).
\]
定义归一化 λ_jy(u)∝w_jy exp(a||u−J_y||²)，以及
\[
\mathcal T_j(u)=\sum_y\lambda_{jy}(u)J_y.
\]
直接微分得
\[
\nabla F_j=\frac{u-\mathcal T_j(u)}{64},\qquad
\nabla^2F_j=\frac{I}{64}+\frac{\eta}{4096}
                 \operatorname{Cov}_{\lambda_j}(J).
\tag{4}
\]

所以 F_j 在R^32上 μ=1/64 强凸、coercive，有唯一无约束极小点；驻点满足 u*=T_j(u*)，自动位于conv{J_y}⊂[0,1]^32，故它也是合法像素盒的唯一最优解。协方差界可完整证明如下。任意单位v令Z=vᵀJ，支持端点m_v≤Z≤M_v。坐标盒给 ||J_y−J_z||²≤32，Cauchy不等式给 M_v−m_v≤√32。由 E[(Z−m_v)(M_v−Z)]≥0，
\[
\operatorname{Var}(Z)\le(EZ-m_v)(M_v-EZ)
\le(M_v-m_v)^2/4\le8.
\]
Cov半正定，且其最大Rayleigh商就是谱范数，因此 ||Cov||₂≤8；未假设目标像素相互独立。于η=4有

\[
\frac{I}{64}\preceq\nabla^2F_j\preceq\frac{3I}{128},
\quad
D\mathcal T_j=-\frac{\eta}{64}\operatorname{Cov}_{\lambda_j}(J),
\quad
\|D\mathcal T_j\|_2\le\tfrac12.
\tag{5}
\]

权重λ为概率，所以T_j把完整闭盒[0,1]^32映入conv{J_y}。该闭盒在Euclidean距离下完备；由(5)和沿线段积分，T_j在盒上为1/2-Lipschitz。Banach不动点定理给盒内存在且唯一不动点、任意盒内初值迭代收敛。它满足(4)驻点条件，由强凸性就是唯一最优解。这是全盒结论，不是只在最优点附近成立。它不读取实现的Y，只用已声明的有限联合目标律。强凸的一阶界又给

\[
0\le F_j(u)-F_j(u^*)\le
\frac{\|\nabla F_j(u)\|^2}{2\mu}
=\frac{\|u-\mathcal T_j(u)\|^2}{128}.
\tag{6}
\]

枚举至多三个j并比较最小F_j，得到该独立历史的完整自由动作最优值。两种模式（先选token再优化图像、对联合token/image彩票最优化）在这个自由期望目标下都可由一个确定性联合动作取得。当前共享softmax头并不因此获得确定性输出能力。

式(4)–(6)是实数命题。普通F64残差不是自动严格上界；需要排除某一类时，exp、log、残差范数和全部聚合必须有向包络。此前严格实数包络技术可复用，但本篇没有执行任何新包络。


## 3. 三层上界：避免把离线oracle当成合法部署器

### 3.1 独立可见历史的宽松类

允许每个(i,e)独立选择任意(π,u)，忽略共享头约束，记其最小terminal矩 m*_{ie}。则
\[
M_{Q,\mathrm{free}}^*=e^{\eta37P}\sum_{i,e}\nu_i p_{ie}m^*_{ie},
\qquad C_{Q,\mathrm{free}}^*=-\eta^{-1}\log M_{Q,\mathrm{free}}^*.
\tag{7}
\]
这是任何现有query378的CE上界。如果严格下包络 M_free^L 已大于旧门 exp(−ηB19) 的严格上包络，那么当前冻结law下，连这个更大的输出类也无法过门；增加epoch或只调整头的预条件器无济于事。反之，上界高于B19只表示“没有被此界排除”，不能证明共享头存在可行解。

oracle使用离线ScoreSupport；本API禁止生成器读取它。因此该oracle是诊断上界，不自动成为可以免费部署、输入合法、37单位完成的候选。只有将离线解拟合为已冻结头、重新核验真实合法输入和成本后，才可以评估实际候选。

### 3.2 同一可见feature必须共享输出

当前decoder只读8维feature，不直接读后验或event id。若两个历史feature完全相同，任何现有头都必须给出相同logits；对它们分别调用oracle会扩大可见信息类。

对相同feature组，外部矩权重为 a_h=ν_i p_ie。因为本source的缺失支持 J_y、标签共同且费用都是37，合并后验
\[
\bar\beta_y=\frac{\sum_{h\in\mathcal C}a_h\beta_{hy}}
                 {\sum_{h\in\mathcal C}a_h}
\tag{8}
\]
精确保留该组对外部矩的贡献。每个等价类应用命题1–2，得“任意feature可测输出”类的外部最优值。它比逐历史oracle更紧，仍未施加不同feature之间的共享线性关系。

合并只因外部指数矩对完整概率律线性而成立。不能把平均后验塞进非熵H并声称原递归NDU等价。若扩展到不同context的不同J，必须合并完整联合支持，而不只平均token先验。

### 3.3 有限logit盒及共享线性头的额外限制

真实head为
\[
L=X\Theta,\quad X_h=(f_h^\top,1),\quad
\Theta=\begin{pmatrix}W\\ b^\top\end{pmatrix}\in\mathbb R^{9\times42},
\quad |W_{jk}|\le1,\ |b_k|\le2.
\tag{9}
\]
X有query四行、static两行；不能凭尺寸假定秩或条件数良好。每行raw上界 B_h=||f_h||_1+2≤10。因此softmax概率严格正，确定性token顶点不属于这个有界参数类；sigmoid像素也不能到达0或1。

更紧、仍宽松的界，是允许每行42 logits在[-B_h,B_h]独立选择。固定u，令r_k=exp L_k∈[e^{-B_h},e^{B_h}]，矩对r为
\[
\frac{\sum_k a_k(u)r_k}{\sum_k r_k},\quad a_k(u)=m_\beta(e_k,u).
\tag{10}
\]
固定其他坐标时该比值对一个r_k的导数符号恒定，故存在盒顶点最优解。逐坐标移至不劣端点得证，平坦方向任取端点。因此联合最优可枚举至多2^10个r盒顶点；每个顶点π固定，像素仍是严格凸log-sum-exp二次问题，只把权重换为β_y(1−γπ_l_y)。

像素同时限制在[σ(−B_h),σ(B_h)]。投影固定点 P_box∘T 仍以1/2收缩，不动点等价于盒KKT条件。无约束残差界(6)不能直接套到盒边界；可用凸的一阶对偶间隙
\[
F(u)-F^*\le \max_{v\in\mathrm{box}}\nabla F(u)^\top(u-v)
\tag{11}
\]
并有向包络。2^10枚举只是可选更紧层，所有候选及支持扫描都须收费、限额；尚无运行结果。

逐行盒仍忽略跨行XΘ=L。要检验有限目标logit表能否由原头表示，每列求
\[
X\theta_k=L_{\cdot k},\quad
-1\le\theta_{1:8,k}\le1,\quad -2\le\theta_{9,k}\le2.
\tag{12}
\]
这是线性可行性问题。硬token oracle没有有限L，不能拿±∞ logits做插值。可先固定严格正的近顶点概率律，再解其像素子问题和(12)；这产生新的有限候选，必须保留逼近损失。

还有精确必要条件：任意两个历史a,b，
\[
|L_{ak}-L_{bk}|\le\|f_a-f_b\|_1.
\tag{13}
\]
bias在差中消去，|W|≤1立即得证。像素差≤||f_a−f_b||_1/4；token概率比在[e^{−2Δ},e^{2Δ}]，Δ=||f_a−f_b||_1。这揭示“后验变化而物理feature极近、有限权重头无法表达区别”的独立瓶颈。本文未读新feature数组，没有断言实际X秩、奇异值或此瓶颈已经发生。


## 4. 信息价值、费用和非熵时间偏好分别判断

### 4.1 信息是否足以覆盖18单位额外成本

若真实查询law满足 p_eβ_ey=β_yK(e|y)，且查询前后可选终端动作集相同，则
\[
\sum_e p_e\min_a m_{\beta_e}(a)
\le\min_a\sum_ep_e m_{\beta_e}(a)
=\min_a m_\beta(a).
\tag{14}
\]
每个event可选择查询前同一动作即得不等式；不要求posterior被现实数据学到。在有限token、紧像素类下等号当且仅当存在共同动作最小化全部正概率event的矩：取右侧一个最优动作，差为非负event损失的加权和，等号迫使每项为零。

免费信息不增矩不等于付费query胜利。自由类query相对自由类static过净CE门恰需
\[
\sum_{i,e}\nu_i p_{ie}m^*_{\beta_{ie}}
\le e^{-\eta18P}\sum_i\nu_i m^*_{\beta_i}.
\tag{15}
\]
相对冻结B19，右侧改为 e^{−η37P}e^{−ηB19}；不能换成新训练static值。相对matched static另行完整报告。(14)严格也可能不足以抵消18P=.009，这是law/费用层问题，不能靠改变步长消除。

### 4.2 H单调性及偏好与外部风险的差

记 v_e=T_e−18P，w=H(v_-,v_+;p)，当前(ρ,κ,A)固定于parent feature。原核满足
\[
(1+\rho)w+\kappa w^3=(1-p)v_-+pv_+ -A\tanh^2 z,
\quad z=\sqrt{p(1-p)}(v_+-v_-).
\tag{16}
\]
source的ContinuationBox=[−.35,1]，A≤.25，于此2A·1.35<1，两个可能child的实数偏导严格正：令Δ=v_+−v_-，tanhc(z)=tanh(z)/z（0点取1）、D=1+ρ+3κw²，则source等价式为
\[
H_{v_-}=(1-p)(1+p\,a_\Delta)/D,\quad
H_{v_+}=p(1-(1-p)a_\Delta)/D,\quad
a_\Delta=2A\Delta\,\mathrm{tanhc}(z)\operatorname{sech}^2z.
\]
因为|tanhc|≤1、sech²≤1，|a_Δ|≤2A·1.35<1，两个括号为正。偏导和为1/D，不可归一化成event概率。

逐历史同时达到最大T的自由输出，在固定物理/概率/偏好下，也同时最大化query NDU。可将terminal区间上下角经过H和root CE，得到NDU上下界。若独立输出NDU上界仍低于静态B19，训练现头不能获得该NDU优势。feature等价类或共享头内有terminal折衷，不再保证逐坐标共同最优。

一个精确分解可以区分输出风险和时间偏好。令
\[
D_H=\rho w+\kappa w^3+A\tanh^2z,\quad
C_{Q|i}=\mathrm{CE}_\eta(T_{ie})-37P,\quad U_{Q|i}=w-19P.
\]
由(16)直接得
\[
U_{Q|i}-C_{Q|i}
=\left(\sum_ep_eT_{ie}-\mathrm{CE}_\eta(T_{ie})\right)-D_H.
\tag{17}
\]
第一项为terminal CE风险溢价，第二项为当前H相对加权均值的差。二者大小不固定，不能一般声称NDU总小于CE。未来18P仍在H内，当前19P在外，未把非平移不变函数改写成“全部37P在外”。

root也不能平均(17)。若δ_i为右侧、a_i^C∝ν_i exp(−ηC_Q|i)，则
\[
U_Q-C_Q=-\eta^{-1}\log\sum_i a_i^C e^{-\eta\delta_i}.
\tag{18}
\]
这些仅作诊断；不通过换时钟、减少ρ/κ/A或降低费用制造本轮收益。原h=1偏好合同保持。

## 5. 为什么16次单调改善不足以定位失败原因

source的旧方向是 G/max(1,||G||)，三步长均真实计算。若梯度范数小于1，这不是单位方向；最大logit位移也可能很小。但“16次都接受”既不证明步长太小，也不证明已经接近最优。应分四个可审层次：

1. **law/费用上界**：严格自由输出上界已低于B19，整个现头类即被排除。停止同类训练，重新研究信息来源或合法动作/资源结构；不把费用临时删去。
2. **表示限制**：自由输出可过门，而有限logit盒、同feature约束或共享XΘ盒可行性进一步排除目标。Gram更新不会扩大该函数类；不能把容量问题称为优化器问题。
3. **局部优化几何**：当前参数的盒投影残差明显非零，或已声明的方向有正真实方向导数，说明存在局部改善机会；这仍不保证能跨过B19。Gram谱和输出Jacobian分别诊断feature条件数与softmax/sigmoid饱和，不能相互替代。
4. **NDU附加要求**：CE可行后，H与root聚合可能仍阻止NDU优势。式(17)–(18)以及自由terminal NDU上界把这层从图像/token质量问题中分离。

共享头的CE不是由(4)自动推出的全局凸问题。softmax和sigmoid复合、有限box与跨行共享均会改变几何；token与像素联合优化也不能只因“分别凸/线性”就断言联合凸。

本篇使用的是源码合同和代数，没有计算任何现存训练checkpoint的新谱、投影残差或oracle结果。此前32更新已落盘但最后selection日志调用失败的事实，应由只读恢复明确报告；不能把终态保全错误变成重新训练理由，也不能把这些数学界写成已运行的诊断。


## 6. 同一头类内的Gram预条件方向

设logits L=XΘ，目标O取当前阶段的完整外部CE或完整NDU。B=∂O/∂L为已资格42维输出cotangent，真实参数梯度仍为
\[
G=X^\top B.
\tag{19}
\]
这不把terminal风险换成MSE。B包含完整target/token联合律、全局context/event tilted weight；NDU时含原H的未归一化child credit。frozen head-only没有head→physics路径，缓存是精确重用。

令R为固定可见历史质量对角阵：query用ν_i p_ie，static用ν_i。拟议几何矩阵
\[
H=X^\top RX+\lambda I_9,\qquad \lambda>0
\tag{20}
\]
只决定更新度量，不进入评分或偏好。无约束方向D=H⁻¹G，G非零时有
\[
\langle G,D\rangle=\operatorname{tr}(G^\top H^{-1}G)>0.
\]
若Y=R^{1/2}X、K=YYᵀ，则
\[
Y D=K(K+\lambda I)^{-1}R^{-1/2}B.
\tag{21}
\]
它校正feature行空间的几何衰减，不校正所有softmax/sigmoid饱和、不增加可表示性；X的null方向仍不能改变输出。

**先H⁻¹G再逐坐标截断，并不能无条件保证正方向导数。** 非对角H可能使该截断破坏上升方向。完整替代是求严格凹盒QP：
\[
D=\arg\max_E\{\langle G,E\rangle-\tfrac12\operatorname{tr}(E^\top HE)\},
\quad\Theta+E\in\mathcal B,\quad\|XE\|_\infty\le r.
\tag{22}
\]
零方向可行，H≻0使最优唯一；42列可分开，各为9变量。最优一阶条件用比较点0，给
\[
\langle G,D\rangle\ge\operatorname{tr}(D^\top HD)
\ge\lambda\|D\|_F^2.
\tag{23}
\]
D≠0时是严格上升方向。精确D=0对应原盒一阶驻点（r>0时信赖域没有删去任何足够小盒内方向），不是全局最优或不可行证明。

t∈[0,1]时Θ+tD仍在原盒。目标在紧盒光滑，故D≠0时足够小正t满足真实Armijo增加；没有保证原三个固定步长包含足够小一项。数值QP的KKT残差、溢出/下溢和上限必须单列，不能把失败当D=0。二阶段NDU方向仍可能被绝对CE边界挡住；未另加严格可行方向算法时，不宣称一般约束KKT已经闭合。

最小后续提案：λ=1/64、r=1/2，两臂同值；仍用原t=(1/2,1/4,1/8)，全部评价，原增益1e−12和硬CE门不变。这是新源冻结前的拟定常数，不是执行指令或已有结果，不按新结果选λ。


## 7. 最小后续设计：先定位，再仅改变更新几何

### 7.1 零新模型的诊断阶段（也必须新冻结、计费）

只读取已封存的同一两个development context的feature、完整β/J和head，核来源、对象绑定、收费与隐藏目标边界；不读517、不产生新context、不反选数据。严格数学对象须明示“保留F64字视为精确实数、各law按指定规则归一化”，不能混同原NumPy逐字累计舍入。

先进行至多三个不同label×四query历史及两个static历史的凸像素诊断，记录每次支持扫描、exp/log、迭代和所有候选。用严格区间判定(7)，不是普通F64近似。feature等价类、Gram谱和(13)可作另列数值诊断；普通谱不冒称有向秩判决。自由类严格排除后应停止同类训练；未排除只标未定或存在一个明确有限输出候选，不自动变成已知可行头。

1024角点的logit盒层、(12)的线性可行性，仅在新固定资源计划明确纳入时执行，不能负结果后临时加搜索不计成本。这些离线诊断不是新的免费推理动作。

### 7.2 保留固定baseline的两臂恢复

新训练仅把方向度量改为(22)。密封847字anchor、initial head、law、W/b盒、费用和两个已暴露context保持。旧Euclidean两臂原件作为匹配的已运行参照，**不重跑旧训练**。新query/static各378参数、16迭代、每迭代三个真实试探；不靠增加epoch补差距。

仍按不变B19选阶段：不可行时只提高完整外部CE；已可行时提高原NDU且每个接受候选CE≥B19。所有拒绝试探保留、收费。旧static训练得更好的事实保留；新query除了硬门，还必须与新、旧matched static完整比较。

每臂49次head评价；两臂加一次derived bare为99次decoder评价、148次head/terminal调用。重用冻结physics缓存时，仍有64个批量q.step、两个context的128 tick-examples；实际抽象forward总工作728单位，与原两臂计算合同相同。新增代价不隐去：两份Gram构造/分解、32次全head QP（1344个9维列问题）、全部内部迭代、残差检查、失败、存储与CPU另列。每个QP须有事先固定工作上限和失败出口；超限不换方向或多跑。

“同预算”仅指每臂同参数、16次更新预算和三次真实候选评价，不声称QP零成本或墙钟相同。诊断求解成本另记，不能藏在训练之外。正式源码仍需固定QP算法与每列上限；在其资格通过前不应执行本提案。

### 7.3 菜单和信息边界

保留原五项菜单顺序和硬门，追加两个新最终Gram头，七项完整报告。原B19是参考，不自动成为可重建候选；只有实际可用、身份完整的derived bare/已存头能成为候选。一次按CE筛选、再按原NDU/index选择，不改菜单、价格、盒、支持或温度。

生成仅读原合法输入和对应真实feature，离线oracle、labels、目标图像不作推理特征。若需显式posterior输入、更强非线性头或新预算，属于另一个表示profile，必须给static相应容量/信息对照并重新计费，不把收益归于Gram。

这两个context已影响设计，后续仍是探索性开发。胜过B19不等于独立泛化；真实posterior校准和自然媒体验证需独立协议。

## 8. 已闭合与仍未闭合

本文给出真实评分常数、free terminal全局结构、像素强凸/收缩、严格界方向、有限logit/共享头限制、信息/费用/NDU分解、Gram盒QP局部上升性质及完整对照收费方案。

尚无新oracle数值、实际Gram条件数、整个378类可行性、decoder新收益、QP数值资格、独立泛化或全模态大模型结论。旧有限训练失败既不证明无解，也不被本文改写为成功。下一步应先获取能区分这些原因的证据，再决定是否值得同类更新。

## 9. 固定源码依据

正文commit链接下，SOURCE_PROVENANCE.json列实际读取SHA：

- hq_physics.py：合法feature、线性head与冻结缓存。
- hq_objective.py：完整外部矩、费用位置、原H。
- hq_reverse.py：两目标完整信用与head VJP。
- hq_contracts.py：378字/盒/derived baseline绑定。
- hq_training.py：16×3、阶段门、菜单；末尾日志scope故障不能触发训练重放。
- qualified_optional/qualified_observation/observation_terminal.py：完整联合评分。
- qualified_optional/qualified_observation/upstream/weighted_implicit_feedback.py：原12ac94核、费用、箱域单调性和真实偏导。

证明由这些已读定义直接推出。本篇没有新模型数组或新科学求值，也没有拿不可获取的旧847权重身份替代实际derived anchor。

