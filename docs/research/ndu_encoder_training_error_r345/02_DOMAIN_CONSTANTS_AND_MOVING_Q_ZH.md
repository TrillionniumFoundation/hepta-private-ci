## 9. 同一 shared domain 上 M、Lss、G 的显式粗界

本节独立检查 Root 提出的粗界，消除 (1) 中三个常数在这个**固定两日期模型**上的空缺。它不推广到可学习 law/clock/fee 或任意 Profile。取 L=3/2，0≤zᵢ≤1/2，0≤αᵢL≤5/8，q∈Q。源码要求 α>0；α=0 仅用下面积分形式的光滑极限，不是向原程序添加新合法输入。

四个固定 PUBLIC_INPUT 的价格、目标和偏好不变。其共同界为：targets∈[0,1]、0≤priceᵢ≤5/16、0<Δ≤1/2、0≤λ<ρ≤3/4、0≤β≤1/4；八个正整数 event weights 按总和 20 精确归一。peer 已对原输入作保存数据的独立有理核对，本件只读取其原件，不重跑该入口。

### 9.1 用 truncated exponential 写曲线及全部 α 导数

对每个模态，定义密度 pα(t)=e^(−αt)/Zα、Zα=∫₀ᴸe^(−αt)dt，及
C(r,α)=∫₀ʳpα(t)dt。这与原 curve 的 (1−e^(−αr))/(1−e^(−αL)) 在 α>0 相同，并在 α=0 光滑延拓。令 T∼pα、mα=EαT，Iᵣ=1{T≤r}。固定 r 求 α 导数有

\[
 C_\alpha=-\operatorname{Cov}(I_r,T),\quad
 C_{r\alpha}=p_\alpha(r)(m_\alpha-r),\quad
 C_{\alpha\alpha}=\operatorname{Cov}(I_r,(T-m_\alpha)^2),
 \qquad C_{rr}=-\alpha p_\alpha(r).                           \tag{24}
\]

第二个 α 导数包含 mα′=−Var(T)，故不是漏掉归一化分母的导数。对区间长度 R 内的变量，Var≤R²/4；Cauchy–Schwarz 因而给 |Cov(A,B)|≤range(A)range(B)/4。用 T∈[0,L]、(T−mα)²∈[0,L²] 即可界住两项 covariance。

从指数级数可知 e^(5/8)≤569/304<15/8：二阶后的 n!≥2·3^(n−2)，尾和被几何级数控制。又 Zα≥Le^(−αL)，故整个盒上

\[
 C_r\le{15\over8L}={5\over4},\quad
 |C_\alpha|\le{L\over4}={3\over8},\quad
 |C_{r\alpha}|\le{15\over8},\quad
 |C_{\alpha\alpha}|\le{L^2\over4}={9\over16},\quad
 |C_{rr}|\le{25\over48}.                                     \tag{25}
\]

所有导数都在完整 (r,α) 联合域求取，未把分母当作常数。

### 9.2 Terminal utility 的联合 Hessian

对单模态 U=−(C−Ttarget)²，|C−Ttarget|≤1。直接使用乘积法则与 (25) 给

\[
 |U_r|\le5/2,\quad |U_\alpha|\le3/4,\quad
 |U_{rr}|\le25/6,\quad |U_{r\alpha}|\le75/16,\quad
 |U_{\alpha\alpha}|\le45/32.                                 \tag{26}
\]

例如 |U_rα|≤2(C_r|C_α|+|C−Ttarget||C_rα|)，两项都保留。

把完整独立变量记为 w=(z₄,α₄,x₄,y₀₄,…,y₃₄)∈R²⁸。deadline 状态 r=z+x 是 m=2 个坐标之和；一个 late 的 r=z+x+yⱼ 是 m=3 个坐标之和。在每模态的 m 个 state 坐标中作正交分解，仅 normalized sum 方向与 α 耦合，其余 m−1 个方向 Hessian 为零。非零 2×2 块的绝对值由

\[
 \begin{pmatrix}m\,25/6&\sqrt m\,75/16\\
 \sqrt m\,75/16&45/32\end{pmatrix}                            \tag{27}
\]

控制。四个模态是正交直和，故取块算子范数最大值，不额外乘四。取 √2≤3/2、√3≤2 后用最大行和即得 deadline Hessian<32、late terminal Hessian<40（这两个是保守界）。梯度平方则是四个模态的和：

\[
 \|DU_D\|^2\le209/4,\qquad \|DU_L\|^2\le309/4.               \tag{28}
\]

价格向量范数≤5/8，late RHS=U_L−cᵀyⱼ 的梯度因此小于 19/2；线性费用不增 Hessian。这里使用 √309/2<71/8，故再加 5/8 小于 19/2。

### 9.3 两层 H 逆函数与完整风险 covariance

沿用原 H(v)=(1+Δρ)v+Δλlogcosh v、h=H⁻¹。H′≥1+Δ(ρ−λ)≥1，H″≤Δλ≤3/8，于是 0<h′≤1、|h″|≤3/8。一个 late 值 Bⱼ=h(U_L−cᵀyⱼ) 满足

\[
 \|DB_j\|\le19/2,\qquad
 \|D^2B_j\|\le40+(3/8)(19/2)^2=2363/32<74.                  \tag{29}
\]

deadline 的相应界更小，因而八个 Y_e 都可用 gradient≤19/2、Hessian≤74。独立 μ 稿已证明在本域 Y_e∈[−159/64,0]，从而原风险
F(Y)=pᵀY−Δβ(√(1+Var_p(Y)/Δ)−1) 的每个边际 F_e≥(97/256)p_e>0，且 ΣF_e=1。

令 P=diag(p)−ppᵀ、S=√(1+YᵀPY/Δ)。完整风险 Hessian 为

\[
 F_{YY}=-{\beta\over S}P+
 {\beta\over\Delta S^3}(PY)(PY)^T,\qquad
 0\preceq-F_{YY}\preceq\beta P\preceq\beta\operatorname{diag}(p). \tag{30}
\]

左端非负性由半内积 Cauchy 得到，非丢弃正 rank-one 项的假设。对任意 w 方向 a，
(DY a)ᵀ(−F_YY)(DY a)≤βΣp_e(DY_e·a)²。因此不把 ||DY||F² 的八项未加权和拿来膨胀，也没有删掉跨模态或共同早期状态的 covariance。组合链式法则给

\[
 \|D^2(F\circ Y)\|
 \le74+\beta\sum_ep_e\|DY_e\|^2
 \le74+361/16,\qquad \|D(F\circ Y)\|\le19/2.                 \tag{31}
\]

outer RHS 再减一次 cᵀx，梯度≤81/8，Hessian 不变。最后再经过 h，得到完整固定控制目标 f(w) 的统一界

\[
 \boxed{\|D_wf\|\le81/8,\qquad
 \|D_w^2f\|\le74+361/16+19683/512
 =69123/512<136.}                                            \tag{32}
\]

所以可合法取

\[
 \boxed{M=136,\quad L_{ss}=136,\quad G=81/8}                  \tag{33}
\]

用于这个 shared domain。子块算子范数不超过完整 Hessian 算子范数，故同时覆盖所有 z/α 对所有 q 的混合导数。||∇_sV||=||f_s(s,q*)||≤G 也成立。

### 9.4 与统一 μ 的接合及边界

已全文读取独立同行的统一曲率稿与实际源接合，使用其 −f_qq≥2μI、μ=97/1225125。其证明保留两层 h′、完整八事件的正边际和 early/late 耦合，可不求特征根而用 a=97/44550、b=194/1225125 以及 ||v||²≤9||v_x||²+2Σ||v_x+v_yj||² 得 μ=min(a/9,b/2)。本件按这一规范接合，并未重跑其 69 项保存输入有理核查。Root 对该同行包的独立接受状态另行记录。

于是一个显式而很粗的统一值是

\[
 L_V\le136+{136^2\,1225125\over194}.                         \tag{34}
\]

这不验证原 LR=1/4。实际 α/状态/概率舍入、ε_g、ε_E、ε_J、ε_apply 尚须另有对应数值依据；较大的 L_V 也可能使 (17) 对既有更新不给正下界，不能据此宣称该更新必然下降。

在 r=0 或 L 的边界，积分表达式有光滑邻域延拓，沿固定盒与 Q 中的线段上述界仍有效。若物理规则在边界 clamp、reset、改价格、改 law、改 length，或把 z 从预算再扣除，则原 C² 目标/固定 Q 已改变，本节不能继续沿用。若 α=0，数学极限存在不表示原正 α 程序已通过该输入。若可学习参数包含 clock、β、λ、ρ 或预测概率，必须新增相应偏导和域界，(32) 没有覆盖这些新坐标。

## 10. 共享 θ 下的多 context 梯度

原训练目标是两个预声明 train context 的等权平均；两个 eval context 分开保存。一般设固定 ω_c≥0、Σω_c=1，

\[
 F(\theta)=\sum_c\omega_c V_c(E_\theta(\xi_c))-C_{\rm enc}(\theta).
\]

各 context 保留其自己的完整条件 event law、固定 Q 与最优控制；共同 θ 只使梯度在参数上相加，不把八事件的 law 跨 context 混成一套。令每个 context 的 (15) 上界为 εθ,c（暂不计共同直接成本），则

\[
 \|\widehat g_\theta-\nabla F\|
 \le\sum_c\omega_c\varepsilon_{\theta,c}+\varepsilon_C,
\quad
 L_\theta\le\sum_c\omega_c(K_c^2L_{V,c}+H_{E,c}G_c)+L_C.       \tag{35}
\]

因此式 (17) 直接适用于真实共享参数的一步。保持同一训练权重与公开输入是前提；不能在看到 eval 排名后换 context 权重、调 LR 或重选 checkpoint。四个固定输入的 ||ξ||²=3/2 使 (20) 的结构相同，但不同输入下的 h、J 与 cotangent 仍各不相同，不能把它们当成相同 tape。

## 11. Q 随 s 改变时：乘子项、方向导数与不能继承的常数

考虑 Q(s)={q∈Q₀:A(s)q≤b(s)}，Q₀ 固定紧凸，A、b 为 C¹，f 对 q 仍一致强凹。为使用下述 dual 论证，另要求局部一致 Slater：存在 q̄∈Q₀ 和 τ>0，使邻域内 b(s)−A(s)q̄≥τ1；强对偶与最优乘子存在。若有等式或仅相对 Slater，应另给对应条件，不能直接照搬此版本。令

\[
 \mathcal L(s,q,\lambda)=f(s,q)+\lambda^T[b(s)-A(s)q],
 \qquad\lambda\ge0.                                        \tag{36}
\]

此号数用于**最大化**，与最小化敏感性公式的号数相反。固定 Q₀ 中的非负约束若显式列出，不随 s 变化的那部分没有额外 s 导数。若普通梯度存在且选取相应最优乘子 λ*，其表达式为

\[
 \boxed{\nabla_s V
 =f_s(s,q^*)+
       [D_sb(s)-D_sA(s)q^*]^T\lambda^*.}                      \tag{37}
\]

这里只把 s 的增量 h 送入 Db[h]−DA[h]q*，没有对 q* 擅自求导。

### 11.1 为什么必须处理非唯一乘子

给出充分条件下的完整方向公式。定义 D(s,λ)=max_{q∈Q₀}L(s,q,λ)。强凹性使每个 (s,λ) 的内部 maximizer 唯一，故第 2 节的直接证明给 D 对 s 的 C¹ 导数。局部一致 Slater 使所有最优 λ 局部一致有界：D(s,λ)≥f(s,q̄)+τ||λ||₁，而最优值在该邻域有界。因此 dual 的 min 可以限制到一个固定紧盒。

对 V(s)=minλD(s,λ) 应用与 (3) 同样的 min 版本展开，得到

\[
 V'(s;h)=\min_{\lambda\in\Lambda^*(s)}
 \{f_s(s,q^*)\cdot h+
       \lambda^T(Db[h]-DA[h]q^*)\}.                          \tag{38}
\]

在 optimal λ 下，强对偶与互补关系保证 L 的唯一 maximizer 就是 q*。所有最优乘子诱导的 covector 相同（特别地 λ 唯一）时，(38) 给普通梯度；若它们不同，不能任选一个乘子称为唯一梯度。条件不足时，(38) 本身也不自动成立，须重新证明方向稳定性。

例：Q₀=[−1,1]，另有 q≤s、q≤−s，f=q−q²−2。小 |s| 下 primal 唯一最优点 q*=−|s|，V=−2−|s|−s² 在零点不可微，尽管 f_qq=−2。s=0 时 λ₁+λ₂=1，两个约束的 RHS 导数分别为 +1、−1；(38) 的 min 恰给 −|h|。唯一 primal 并不足以消除移动边界的 multiplier tie。

另一个漏项反例：f(q)=−q²，Q(s)=[s,1]，0<s<1。f_s=f_sq=0，但 q*=s，V′=−2s。将约束写成 −q≤−s 后，λ*=2s，式 (37) 给 −λ*，正确。若沿用固定 Q 的 M=0，会错误地宣布 q* 不随 s 变化。

### 11.2 近似梯度还须包含 multiplier 误差

在 (37) 合法且选择了对应 λ* 的情形，记 B(s,q)h=Db[h]−DA[h]q。若 ||λ̂−λ*||≤ε_λ，q̂ 的距离界为 d，则

\[
 \|\widehat g_s+B(s,q̂)^T\widehat\lambda-\nabla_sV\|
 \le\varepsilon_g+Md+
       \|B(s,q̂)\|\varepsilon_\lambda+
       \|\lambda^*\|\|D_sA\|d.                              \tag{39}
\]

本式把 B 与 f_s 视为精确给定；实际浮点 B/乘法误差要再加。即使本式成立，(11)–(12) 也不能直接继承到移动 Q：还需约束正则性、可行集变化和 multiplier 稳定性的定量界。初始化耗资导致 b=b(s) 时，这正是必须保留的经济/资源路径，不是可忽略的模型 bookkeeping。

## 12. 可接保存结果的独立端点比较

若同一参数点有精确可行 q̂、真实 f(s,q̂)∈[L,U] 和真实支撑 gap Γ≤Γ⁺，凹性给

\[
 V(s)\in[L,U+\Gamma^+].                                     \tag{40}
\]

因此在两个预声明参数点、同目标同 law/fee/clock/Q 下，
L_new>U_old+Γ_old⁺+δ 可直接证明 V_new−V_old>δ。多 context 按原 ω 取加权和；原本就是外部直接成本的 C 必须同时计入其上下界。这个方法不要求神经参数凸性，也不要求用很大的统一 Lθ 得到正下界。

它不能把预测曲线增益替代真实生成质量。若实际 decoded artifact、外部 evaluator、真实事件律、费用和时钟都固定，仅更改一个报告 z/α 的头，则真实 Y 与 true J 不变，真实梯度为零；内部合成 f 却可能增长。要把本稿用于真实 encoder/decoder 训练，需要独立绑定同次生成过程、外部评估或已论证的逐 action 状态/奖励关系，且计算/初始化费用在其正确位置。现有 synthetic PUBLIC_INPUT 与模型内 bounds 不完成这个语义准入。

本稿没有对原四步轨迹追加新端点求值，也没有以 (40) 选择新 checkpoint。保存的 negative rankings 仍原样有效。

## 13. 分析常数与当前实际证据的界限

| 项 | 本稿已完成 | 仍需要的实际接合 |
|---|---|---|
| Q、source、z/α 路径 | 原网络/模型/输入逐件读取；Q 固定、80 参数、8 输出 | 未来输入或约束变化须新身份与新推导 |
| μ | 同行全文证明 μ=97/1225125，约定 −fqq≥2μI | Root 对 peer 的接受独立记录；机器 Γ 必须真实外包围 |
| M、Lss、G | 同一 exact shared domain 上 136、136、81/8 | 不把仅 F64 Profile 检查当作全误差证明 |
| K、H_E | (20) 精确行公式及 (22)–(23) 参数段上界 | 实际参数段的 head norm 与外向算术，没有本次新计算 |
| d | (8)/(10) 与原 dual 完整 slack 接合 | 所用 q 必须可行且实际 gradient interval/μ 同目标 |
| ε_z、ε_α | 明确需要两组；原 saved-z 不扩大为完整 ε_g | 对每个使用点同时绑定 true z/α 区间和保存偏导 |
| ε_E、ε_J、ε_apply | 在 (14)–(15) 中明确保留 | 旧有限 FD 通过不能自动给所有参数段的严格上界 |
| 直接费用与移动 Q | (37)–(39) 保留 multiplier/直接路径 | 真实资源记账和约束正则性；不能自行置零 |
| 正上升 | (17)/(18)/(40) 为充分条件 | 未对旧 LR 或新更新输出实际正下界 |

常数可很松；充分条件未通过不等于真实值一定下降。这里没有把“解析上界存在”写成“所有已存训练步满足界”，也没有宣称 strong inner concavity 能训练到全局神经最优。

## 14. 来源、审阅与保留

主要原源来自 shared encoder 源包 18d37de13bcca35c45d7986def90b80283c7268d（995591 B，SHA256 faa60e42cbd98350a981b537699b5b91e22529340a739c2a44d474d49e089739），以及已实跑的相同源内容。PUBLIC_INPUT 5492 B / aaf798b24d6b03b1e3b16c2a2df55dad2a8d1b173211f8ef825636b7729b19dc；其全部四个公开 context 保留，不重新分训练/评估。

统一 μ 同行包 12e84a7fbd231d81d34c402a9fa2c9de47f69528（157860 B / 75584bb11a25edc7f8caac247bde3a2c2077481d10ce7b4751c6e1e93c07c393），正文 cfeebfd4ebd40c00536c207552d2ba9a3b8ca778（11157 B / 3df91f1769b95a1fdb013bd14833f0b07a2023e53c823858faa2187f7b1fcb9a）。本包保留整份 peer 原包和按需原源，不重跑其检查程序。

原梯度后处理包 3e12a334fe8a47dabbfed742f07be93367cb4676（1093752 B / 02a5031c073c3ac0013f096c2653a15b5d69dde12918a2543b976d548296d0e9）。本件只引用已保存分析，保留两 seed 的 wrong 最终高于 joint；没有再次运行它。

原 dual 与 enclosure 的 proof、constants/model 原文作为只读 authority 附件，具体 byte/SHA 在 SOURCE_INDEX.json；它们的内部历史状态文字保留，不改成新结果。本次只进行文本写入、JSON/成员身份核对和 immutable blob 保存，0 新有理数实验、0 科学入口、0 模型/H、0普通 refs。

外部基础参考仅使用作者官方版：S. Boyd 与 L. Vandenberghe，Convex Optimization (2004)，§5.5–5.6，https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf 。其强对偶、KKT 与敏感性讨论支持第 11 节的标准前提；本文最大化号数、min-over-multipliers 方向式及其余具体常数均在上文直接证明，不以书名替代本模型的前提核查。没有依赖未给出的“所有 neural objectives 凸”的命题。
