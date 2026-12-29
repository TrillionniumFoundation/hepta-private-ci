# moment-NDU 的精确稳健控制表示与输出组合最优性

## 1. 对象和前提

接续固定主仓 `061c067e410add429f9757a20eb596a606d8d28f` 的 moment-NDU 连续尺度证明。前篇按九份 Rust 原件证明了实数一步算子的单调盒、收缩、局部一致性和固定控制 BSDE 的存在唯一性。本篇继续研究同一个连续 driver，不改变普通生成实验的 paid-cubic J。

取有限 T、具有鞅表示性质的 Brownian 过滤。固定可容许生成控制 a，令 rᵃ_t∈[−R,0]、ηᵃ∈[−M,0]，ρ>λ≥0、β≥0，并定义

\[
f^a(t,y,z)=r^a_t-\rho y-\lambda\log\cosh y
-\beta(\sqrt{1+|z|^2}-1),\qquad\kappa=\rho-\lambda>0.
\]

容量条件ρM−λlogcosh M≥R保证唯一BSDE解满足−M≤Yᵃ≤0。风险项依赖整个噪声敏感度z，不是四个模态的四个平均分数。

递归效用和HJB已有经典基础：Duffie–Epstein（1992）建立随机微分效用；Duffie–Lions（1992）研究其PDE解；Peng（1992）讨论BSDE成本的动态规划。以下具体共轭式、控制和误差界按本项目driver直接证明。

## 2. 风险项共轭及闭式内层控制

令gβ(z)=β(√(1+|z|²)−1)。β>0时定义

\[
C_\beta(\nu)=
\begin{cases}\beta-\sqrt{\beta^2-|\nu|^2},&|\nu|\le\beta,\\
+\infty,&|\nu|>\beta.\end{cases}
\]

**命题1。** Cβ是gβ的凸共轭，且

\[
-g_\beta(z)=\min_{|\nu|\le\beta}\{\nu\cdot z+C_\beta(\nu)\},
\quad\nu^*(z)=-\frac{\beta z}{\sqrt{1+|z|^2}}.\tag{1}
\]

证明：固定|ν|=s，共轭的最优z与ν同向，归为sup_{u≥0}{su−β(√(1+u²)−1)}。s<β时一阶条件给u=s/√(β²−s²)，代回得到Cβ；s=β时极限为β，s>β时发散。Fenchel等式和偶对称性得(1)。直接代入也可核对：|ν*|²=β²|z|²/(1+|z|²)，故ν*·z+Cβ(ν*)=β−β√(1+|z|²)。有限z的最优ν*严格位于球内。β=0时域只有ν=0，规定C₀(0)=0。

内层风险优化有解析解。β是有界Brownian漂移扰动的半径，0≤Cβ≤β；无需额外训练无约束adversary来计算这一项。

## 3. 递归项的折现控制

令

\[
I(s)=\tfrac12[(1+s)\log(1+s)+(1-s)\log(1-s)],\quad |s|\le1,\tag{2}
\]

并约定0log0=0。I≥0，I(0)=0，I(±1)=log2。对|s|<1，最大化sy−logcosh y的一阶条件是s=tanh y，代回得到(2)；端点取极限。这证明I是logcosh的凸共轭。

λ>0时令Dλ(d)=λI(d/λ)，|d|≤λ；λ=0时域只有d=0且D₀(0)=0。于是

\[
-\lambda\log\cosh y=\min_{|d|\le\lambda}\{-dy+D_\lambda(d)\},
\quad d^*(y)=\lambda\tanh y.\tag{3}
\]

组合(1)、(3)得到精确全域恒等式

\[
f^a(t,y,z)=\min_{|d|\le\lambda,\ |\nu|\le\beta}
\{r^a_t-(\rho+d)y+\nu\cdot z+D_\lambda(d)+C_\beta(\nu)\}.\tag{4}
\]

两内层最小值同时由闭式选择取得。折现率ρ+d始终在[κ,ρ+λ]；当前Y≤0时最优d*≤0。这是固定效用的表示。若让ρ、λ、β与被评估策略一起无约束最大化，评价标准也会改变，不能再使用同一个最优性结论。

## 4. 固定控制下的路径级稳健表示

让d、ν遍历上述域内的可预测过程。有界ν满足Novikov条件，定义

\[
\frac{dQ^\nu}{dP}=\exp\left(\int_0^T\nu_s\,dW_s-
\tfrac12\int_0^T|\nu_s|^2ds\right),\qquad
W^\nu=W-\int_0^\cdot\nu_sds.
\]

W^ν在Q^ν下为Brownian。记Dᵈ_{t,s}=exp(−∫_t^s(ρ+d_u)du)，则

\[
Y^a_t=\operatorname*{ess\,inf}_{d,\nu}E_t^{Q^\nu}
\left[D^d_{t,T}\eta^a+
\int_t^T D^d_{t,s}\{r^a_s+D_\lambda(d_s)+C_\beta(\nu_s)\}ds\right].\tag{5}
\]

证明：任意d、ν对应(4)中的线性driver，它逐点不小于f。标量BSDE比较给出Yᵃ不超过相应线性BSDE解。变换到Q^ν消去ν·Z项，再乘折现因子即得条件期望表示。终端、奖励、惩罚和系数均有界，线性解有界；局部化后，折现解加有界积分项是一致可积鞅，故取期望合法。

取d*=λtanhYᵃ、ν*=−βZᵃ/√(1+|Zᵃ|²)，它们可预测、有界并逐点达到等号。同一个解遂满足该线性BSDE，证明(5)等号和最小值取得。零参数情形按单点域解释。

这是固定外层生成策略的精确表示。外层值仍按sup_a inf_{d,ν}排序；本证明没有交换sup与inf。

## 5. 输出组合HJB与光滑策略验证

现额外假设编码器状态X是充分状态，且已声明的可容许控制类下SDE适定：

\[
dX_s=b^{a_s}(s,X_s)ds+\Sigma^{a_s}(s,X_s)dW_s,\quad X_t=x,
\quad\eta^a=g(X_T).
\]

控制类应包含模态、资源、历史和输出约束。编码器若不保留这些决策所需信息，必须扩充历史摘要或belief。由(4)，HJB写成

\[
V_t+\sup_a\inf_{d,\nu}\left\{
(b^a+\Sigma^a\nu)\cdot\nabla V+
\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}\nabla^2V)+r^a
-(\rho+d)V+D_\lambda(d)+C_\beta(\nu)\right\}=0.\tag{6}
\]

固定V和其梯度，内层仍直接取d*=λtanhV及ν*=−βΣᵃᵀ∇V/√(1+|Σᵃᵀ∇V|²)。推理计算主要落在外层可行动作和价值函数。

**定理2。** 假设存在有界C^{1,2}函数V满足原HJB和终端V(T,x)=g(x)，沿每个可容许控制的Itô与BSDE积分均成立。若可测反馈a*取得Hamiltonian上确界且闭环SDE可容许，则V(t,x)=Y^{a*}_{t,x}=sup_aY^a_{t,x}。

证明：对任意a，令Ȳ=V(s,X_sᵃ)、Z̄=Σᵃᵀ∇V。HJB使Kᵃ=−V_t−LᵃV−fᵃ(s,V,Z̄)≥0。Itô公式说明Ȳ是driver fᵃ+Kᵃ、终端g的BSDE解。比较给V≥Yᵃ。对a*，K=0，唯一性给等号。

此定理验证整个已声明生成策略类中的最优性，不是共享神经权重优化器的无条件全局收敛定理。充分状态、真实规律、光滑候选和可容许选择仍是明确前提。

## 6. 近似critic与actor的显式全策略误差界

取有界光滑v，假设沿所有可容许轨迹上述线性化合法，并有统一终端、HJB残差界：

\[
|v(T,x)-g(x)|\le\delta,\qquad
\left|v_t+\sup_a\{L^av+f^a(t,v,\Sigma^{a\top}\nabla v)\}\right|\le\epsilon.
\]

所选可容许策略â的Hamiltonian差距统一不超过ε_a。令τ=T−t、Kκ(τ)=(1−e^{−κτ})/κ，则

\[
0\le\sup_aY^a_{t,x}-Y^{\hat a}_{t,x}
\le2\delta e^{-\kappa\tau}+(2\epsilon+\epsilon_a)K_\kappa(\tau).\tag{7}
\]

证明：固定a，记R_a=v_t+Lᵃv+fᵃ(t,v,Σᵃᵀ∇v)，比较v(s,X_sᵃ)与Yᵃ。差的driver为A_sΔY+B_s·ΔZ−R_a，其中A∈[−(ρ+λ),−κ]、|B|≤β。变换测度后

\[
v(t,x)-Y^a_t=E_t^{Q^B}\left[
e^{\int_t^T A_sds}(v(T,X_T)-g(X_T))
-\int_t^T e^{\int_t^sA_udu}R_a(s,X_s)ds\right].
\]

任意a都有R_a≤ε，故Yᵃ≤v+δe^{−κτ}+εKκ。对â还有R_â≥−ε−ε_a，故Y^â≥v−δe^{−κτ}−(ε+ε_a)Kκ。两式相减即得(7)。

全局积分可如下闭合：先以二次变差和∫|R_a|局部化。折现后的ΔY有界；由R_a≤ε，停时等式给E∫Γ(ε−R_a)一致有限上界。Fatou先给负部可积，正部由ε控制，再以支配／单调收敛得到上述条件期望公式。因此不必把“任意a的残差只有单侧界”误写成预先已知绝对有界。可测最大选择与闭环SDE适定仍分别是假设。

统一界覆盖全部可达状态和可容许动作，不能用样本平均残差替代。(7)没有吞并世界模型偏差、encoder遗漏或目标代理偏差。训练critic应控制终端与Bellman误差；推理actor应控制同一个Hamiltonian的优化差距，效用及评估协议保持固定。

## 7. 何时Merton式组合选择可全局求解

固定(t,x,v,p=∇v,X=∇²v)。令资源份额w属于紧凸集合A；设
b(w)=b₀+Σ_jw_jb_j、Σ(w)=Σ₀+Σ_jw_jΣ_j，r(w)凹，X负半定。除去w无关项，Hamiltonian为

\[
H(w)=b(w)\cdot p+\tfrac12\operatorname{tr}(\Sigma(w)\Sigma(w)^\top X)
+r(w)-\beta(\sqrt{1+|\Sigma(w)^\top p|^2}-1).\tag{8}
\]

**命题3。** 若上述系数连续，H在A上凹，并取得全局最大值。

证明：漂移项仿射；扩散项沿方向的二阶导为tr(ΔΣΔΣᵀX)≤0；r凹；gβ凸且其输入仿射，故负风险项凹。紧致性与连续性保证最大值取得。

若r可微，z=Σ(w)ᵀp，则

\[
\partial_jH=b_j\cdot p+\operatorname{tr}(\Sigma_j^\top X\Sigma(w))
+\partial_jr-\frac{\beta(\Sigma_j^\top p)\cdot z}{\sqrt{1+|z|^2}}.\tag{9}
\]

任意可行w的线性化差距G(w)=max_{u∈A}∇H(w)·(u−w)满足0≤max_AH−H(w)≤G(w)。因此精确的统一G界可给(7)中的ε_a。单纯形上的线性最大化是顶点比较；附加线性资源约束时是小规模线性规划。已经定义为固定T流控制的有限模态／codec族，可分别求解可行子问题后比较。真正提前Stop使用停止收益；有状态跳变和一次费用的commit使用干预算子，必须另建obstacle/QVI验证，不能仅把名称加入普通Hamiltonian动作后复用固定T误差界。

这些条件给出Merton式思想的可实施子问题。一般神经critic不自动凹；若扩散按√w缩放，或资源/动作非凸，上述凹性必须重新判断。质量分数也不能直接充当可交易财富：这里的组合是对生成过程的模态、资源和输出耦合控制。

## 8. Hepta/HIA对应和可检验后继

主仓普通Agentd研究桥当前接的是entropic action table。接入moment路线时，要明确：状态与控制身份、资源账本、固定ρ/λ/β、完整条件协方差或噪声接口、critic的value/gradient及必要的Hessian作用、可行动作域和误差界。

解析内层可减少一个学习组件，(1)、(3)、(9)及固定维度预算投影也是未来数值kernel的明确规格。此次实际h_hia_describe/read返回的direct-linux-x86_64.v1后端契约只列整数／布尔标量、缓冲区和相应操作，未列浮点、sqrt、tanh或logcosh；因此当前可直接接入HIA的是边界检查、整数工作计数、有限动作选择及owner/ACK提交接口，浮点NDU内核仍须另作后端与数值资格验证。HIA不会自动识别真实transition、保留充分状态或证明共享参数训练全局最优。新kernel应在同原始词、同费用、同数值域下与参考实现比较，再接真实执行。

本篇为推导，没有新运行控制器或生成实验。后续代数检查可核共轭、符号和优化差距；它们不替代全域误差界或普通B的真实结果。

## 参考原文

1. Duffie, D.; Epstein, L. G. (1992). Stochastic Differential Utility. Econometrica 60(2), 353–394. https://people.bu.edu/lepstein/files-research/SDU1992.pdf
2. Duffie, D.; Lions, P.-L. (1992). PDE Solutions of Stochastic Differential Utility. Journal of Mathematical Economics 21, 577–606. https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffielions1992.pdf
3. Peng, S. (1992). A Generalized Dynamic Programming Principle and Hamilton–Jacobi–Bellman Equation. Stochastics and Stochastic Reports 38(2), 119–134. https://doi.org/10.1080/17442509208833749
4. Merton, R. C. (1971). Optimum Consumption and Portfolio Rules in a Continuous-Time Model. Journal of Economic Theory 3(4), 373–413. https://doi.org/10.1016/0022-0531(71)90038-X
