# R371：共享 latent 读出头的完整递归 NDU 导数界

状态：V3.1 条件解析推导，V2/V3 全文独立复核原件为 blob 93ccaee3e229641d139ee0bc77df2511796dd883。V3.1 按审阅注明反例 β=0 及无限域 Bellman 迭代误差条件。独立复核发现 V2 将继续动作的逆映射系数套到直接 STOP 收益，V3 显式修正其边界；完整复核原件单独保留。第 11 节接入实际 implicit-h profile；前面的 identity-h 常数不可直接挪用。本文把已有 retained-policy 比较用于具体递归 NDU；新增对象是包含 continuation、奖励/费用和初态分布导数的可计算整段界。没有执行新模型、训练或云端候选。

## 1. 固定对象与适用域

令有限状态集为 S，有限动作集 A(s) 包含输出组合、继续及 STOP。策略类取确定性 Markov 策略；若允许有限菜单的随机控制，须把该随机动作及其共同 law 一起固定，不能在先混合动作与先算 NDU 之间换合同。固定一个 incumbent 策略 π；它在整条参数更新线段及两个实际端点都必须可行。动作集、结果索引、结果到后继状态的映射保持不变。预算、时钟、已生成输出及完整可延续状态必须包含在 s 中；不能把缺失的历史依赖藏在这个假设里。

对继续状态，q_y(θ)>0 是归一化共同输出 law，奖励 r_y(θ) 包含声明的费用，后继状态为 s_y。定义
\[
U_y=r_y(\theta)+\gamma V^\pi_\theta(s_y),\quad
\mu=\mathbb E_q U,\quad v=\mathbb E_q(U-\mu)^2,\quad
\psi=\sqrt{1+v/\delta},
\]
\[
\mathcal R_\theta(U)=\mu-\delta\beta(\psi-1),\qquad
V^\pi_\theta(s)=\mathcal R_\theta(U).
\]
δ>0、β≥0 和 γ∈[0,1) 固定。STOP 返回声明的终端收益，不调用继续算子。固定初始分布 ρ 的目标为 Jπ(θ)=Σ_sρ_sVπθ(s)。

下列条件对整个参数线段、全部策略可达状态和一个共同不变的闭凸乘积值盒成立：

- q、r 对参数 C²；正的 q 支持不变，归一化等式及其导数确实成立。
- 每个继续状态全部 U_y 的跨度不超过 W，且 βW≤1。
- 对任意单位参数方向 d，|q'_y/q_y|≤S、|q''_y/q_y|≤C；|r'_y|≤R1、|r''_y|≤R2。素数表示 θ+td 的真实方向导数。
- 固定策略算子把共同闭值盒映回自身。函数在值盒邻域光滑；参数线段上使用相同模型、奖励与可行性合同。直接 STOP 收益 T_s(θ) 另有全段一、二阶界 G_stop、L_stop；它不依赖 continuation V。若 STOP 本身执行真实反演或其他计算，先按该真实终端链取得这两个界。

概率最小值不进入下列常数；支持不变及严格正性仍是定义条件。连续状态、参数相关后继映射、β/δ、硬裁剪及移动 first-passage 边界需要额外导数合同，不能直接套用有限状态公式。

## 2. continuation 权重、单调性与 Bellman 接合

对固定 q，
\[
\frac{\partial\mathcal R}{\partial U_y}
=q_y\left[1-\frac{\beta(U_y-\mu)}{\psi}\right]=:w_y.
\]
ψ≥1、|U_y−μ|≤W 和 βW≤1 给 w_y≥0；又 Σ_yw_y=1。因此共同值盒内，风险映射单调且在 sup 范数下非扩张。将 U=r+γV 代入，固定策略算子为 γ-收缩。闭盒不变性与 Banach 定理给唯一 Vπ；有限动作的最优算子逐状态取最大值后仍为 γ-收缩。

共同可行性及单调性下，最优 Bellman 固定点等于策略值上确界。最优算子逐点支配每个固定策略算子，单调迭代与收缩给 V*≥Vπ。在最优固定点选取达到最大值的动作，其策略算子也固定 V*，唯一性给相等。因此有限状态/动作下可取得该最优值。

这用于建立 Bellman 值、策略值和误差之间的联系。单独的“策略上确界支配任一可行策略”不需要风险单调性，不能混淆两种逻辑。

## 3. 十 logit、90 参数 head 的无概率下界常数

冻结原生 QVI 的 76 个 body 参数及每个状态/动作的同次八维特征 f。真实存储顺序是 feature-major W[76,156)、bias[156,166)，body step 不读 head。精确实数读出
\[
\ell_o=b_o+\sum_{j=0}^7 f_jW_{j,o}
\]
满足 AAᵀ=c_sI₁₀，c_s=1+Σ_jf_j²。令 c*=max_s c_s；动作相关特征时最大值也覆盖策略使用的动作。必须从完整声明状态域的实际 features 计算 c*，不能只用一个采样点或把 f64 容差当成 c*≤9。

现有 K=2、M=2 shared-latent law 的 binary pair 为
\[
p_i=\frac{1+\ell_i^2}{2+\ell_0^2+\ell_1^2}.
\]
φ(ℓ)=log(1+ℓ²) 满足 |φ′|≤1、|φ″|≤2。一个 latent component 使用 gate 和两个 decoder 共六个 raw 槽。对单位 head 方向，component score 平方≤6c*，component log 二阶导数绝对值≤5c*/2。混合公式
\[
q''/q=\mathbb E_{\tau}[\,(\log q_h)''+((\log q_h)')^2\,]
\]
给出
\[
S^2=6c_*,\qquad C=17c_*/2.
\]
这里保留 posterior score covariance，不除以 q_min。head 宽度、latent 数、输出 arity 或参数共享方式改变后，须重新提供 S、C；10-slot 常数不自动覆盖任意多模态 decoder。

## 4. 完整矩导数：未来价值不冻结

记 a_y=U_y−μ、s_y=q'_y/q_y、c_y=q''_y/q_y、g_y=U'_y、h_y=U''_y。归一化给 E s=E c=0。直接对两个矩求导：
\[
\mu'=\mathbb E g+\mathbb E[a s],\quad
v'=\mathbb E[a^2s]+2\mathbb E[a g],
\]
\[
\mu''=\mathbb E h+2\mathbb E[g s]+\mathbb E[U c],
\]
\[
v''=\mathbb E[a^2c]+4\mathbb E[a g s]
       +2\mathbb E[a h]+2\mathbb E[g^2]-2(\mu')^2.
\]
g=r′+γV′(s_y)，h=r″+γV″(s_y)。于是
\[
(V^\pi)'=\mathbb E\!\left[\left(1-\frac{\beta a}{\psi}\right)g\right]
+\mathbb E[a s]-\frac{\beta}{2\psi}\mathbb E[a^2s],
\]
\[
(V^\pi)''=\mathbb E\!\left[\left(1-\frac{\beta a}{\psi}\right)h\right]
+\mathbb E[Uc]+2\mathbb E[g s]
-\frac{\beta}{2\psi}
 \left(\mathbb E[a^2c]+4\mathbb E[a g s]+2\mathbb E[g^2]-2(\mu')^2\right)
+\frac{\beta}{4\delta\psi^3}(v')^2.
\]
这包含真实 continuation、law 和交叉项。冻结 critic 数值后只对 q 求导不满足此合同。

## 5. 全段一阶与二阶常数

跨度界给 v≤W²/4、E|a|≤W/2。归一化及固定区间中点给 |E[a s]|≤WS/2、|E[Uc]|≤WC/2；还有 |E[a²s]|≤SW²/4。定义
\[
A_1=SW\left(\frac12+\frac{\beta W}{8}\right),\quad
G=\max\!\left\{G_{\rm stop},\frac{R_1+A_1}{1-\gamma}\right\},\quad D=R_1+\gamma G.
\]
令 M=sup_s|V′(s)|。继续动作的非负且和为 1 的权重与直接 STOP 界共同给 M≤max{G_stop,R1+γM+A1}，因此 |V′|≤G、|g|≤D；不能只对继续状态取上界。

令 A=E[a s]。由 μ′=Eg+A，
\[
|\mathbb E[g^2]-(\mu')^2|
=|\operatorname{Var}(g)-2(\mathbb Eg)A-A^2|
\le D^2+2D(WS/2)+(WS/2)^2.
\]
再用 |E[a g s]|≤WDS/2 和 |v′|≤SW²/4+WD，令
\[
K(D)=\frac{WC}{2}+2DS+\frac{\beta CW^2}{8}
+2\beta WDS+\beta D^2+\frac{\beta W^2S^2}{4}
+\frac{\beta}{4\delta}\left(\frac{SW^2}{4}+WD\right)^2.
\]
继续动作完整二阶式的 h 项至多贡献 R2+γsup|V″|，其余由 K(D) 控制；STOP 贡献独立的 L_stop，故
\[
\boxed{\ \|\nabla^2_\theta V^\pi_\theta(s)\|_{\rm op}
\le L:=\max\!\left\{L_{\rm stop},\frac{R_2+K(D)}{1-\gamma}\right\}\ } .
\]
固定 ρ 的 Jπ 同样有界 L。C² 与任意单位方向的二阶界通过 Hessian 对称性给 operator 结论。

这里不循环假设导数有界：有限状态 C² 隐函数定理先由 I−D_VTπ 可逆建立局部导数，行范数≤γ 给可逆性，再用上述不等式取得全段统一常数。

γ=0、R1=R2=G_stop=L_stop=0 时 D=0，准确退化为 v1.1 固定 payoff 界。再取 W=δ=1、β=1/8、S²=6c*、C=17c*/2，得到 L=1173c*/256。递归问题不能沿用这个 D=0 特例。

## 6. 有限生成预算：不要求人为折现

有限 H 步按 t 从 H−1 向 0 递推。每层提供 S_t、C_t、W_t、β_t、δ_t、R1_t、R2_t 和 γ_t∈[0,1]，且完整可达值盒满足 β_tW_t≤1。给定终端导数界 G_H、L_H，
\[
D_t=R_{1,t}+\gamma_tG_{t+1},\quad
G_t=\max\{G_{{\rm stop},t},D_t+S_tW_t(1/2+\beta_tW_t/8)\},
\]
\[
L_t=\max\{L_{{\rm stop},t},R_{2,t}+\gamma_tL_{t+1}+K_t(D_t)\}.
\]
每个提前终止时点都有自己的 G_stop,t、L_stop,t；终点 H 直接使用真实终端 G_H、L_H。K_t 是上一节逐层版本。γ_t=1 也合法，因为依赖链在 H 结束。若由真实预算推出 H，须有已核实的每步成本下界或其他终止界；实验运行时间不能证明生成策略必在 H 步内终止。

## 7. 保留策略与最优 portfolio/STOP 切换

本节调用 [POLICY_RETENTION_S23_ZH.md](../ndu_closure_r360/POLICY_RETENTION_S23_ZH.md)，提交 629c9e8e646cb64a30018da18e9c78c61d99db94，原文 blob 3be1a5bfbecdf85657e08dd7c3ea4ec31fd1b559。抽象比较已存在；本文提供具体递归曲率和误差接点。

θ+=θ+Δ，Δ为真实写回参数差。incumbent Jπ 全线段曲率为 L，逐坐标梯度误差 |ĝ_j−∂_jJπ|≤e_j，则
\[
J_\pi(\theta^+)-J_\pi(\theta)\ge
\widehat g^\top\Delta-\sum_j e_j|\Delta_j|-\frac L2\|\Delta\|_2^2=:B_\pi.
\]
若 J*(θ)−Jπ(θ)≤ε_π，π 在 θ+ 仍可行，则
\[
\boxed{J^*(\theta^+)-J^*(\theta)\ge B_\pi-\varepsilon_\pi}.
\]
最优 STOP/portfolio 更新后可以改变；无需 max 后的最优值 C² 或最优动作整段不变。需要 C² 的是保留策略真实值。局部正增量也不等于 θ 的全局最优。

若将 J* 识别为 Bellman 最优值，第 1–2 节条件须覆盖全部被优化的状态动作；只有 incumbent 范围的核验不足以证明这层相等。对共同值盒中的 Vhat，令 r*=||T*Vhat−Vhat||∞、rπ=||TπVhat−Vhat||∞，则 ||V*−Vπ||∞≤(r*+rπ)/(1−γ)。π 真正 greedy 时两残差相同，得到 2r*/(1−γ)。估计残差、动作搜索和统计误差须各自包围，训练 loss 不能直接充当 Bellman 残差。

有限 H 不使用 1/(1−γ) 或 1/(1−τ)。分别从真实终端误差出发递推 e*,t≤r*,t+τ_t e*,t+1、eπ,t≤rπ,t+τ_t eπ,t+1，旧点策略缺口由 e*,0+eπ,0 控制。两类残差均含 STOP 行；动作搜索只覆盖有限网格时，接到连续 portfolio 域还需另加已验证的覆盖误差。

## 8. f64 端点与精确仿射 law

现有 binary-pair 因子的每个 raw 槽满足 ||∂q/∂ℓ_j||₁≤1/2、|∂log q_y/∂ℓ_j|≤1。固定 U 跨度≤W 时，
\[
|\partial_{\ell_j}\mathcal R(q,U)|\le\kappa(W,\beta):=W/4+\beta W^2/8.
\]
第一项由导数总质量为零及 total variation 得到；第二项由 |∂v/∂ℓ_j|≤v≤W²/4 得到。W=1、β=1/8 时 κ=17/64。

将保存的 f64 feature/head words 精确提升为二进制有理数，计算精确仿射 logits ℓ^E，并保存同次原生 logits ℓ^M。不得用另一模型或执行实例的 features 替代。完整声明状态域上令 ε_k=max_s||ℓ^M_k(s)−ℓ^E_k(s)||₁，k=0,1。两种固定策略算子均满足相同不变值盒、单调和收缩条件，且 raw-logit 连线上的界统一有效，则
\[
\|V^\pi_{M,k}-V^\pi_{E,k}\|_\infty\le
\mathcal E_k:=\max\{E_{{\rm stop},k},\kappa\varepsilon_k/(1-\gamma)\}.
\]
其中 E_stop,k 是该端点真实 STOP 与精确终端值的统一绝对差；逐位相同、精确提升且没有额外终端计算时可为零。有限 H 步用 E_t=max{E_stop,t,κ_tε_t+γ_tE_{t+1}}，从真实终端 E_H 开始。实际 machine-logit law 的最优值改善下界为
\[
B_\pi-\varepsilon_{\pi,M}
-\mathcal E_0-\mathcal E_1.
\]
梯度、L 属于精确仿射递归值；基点策略缺口属于 machine-logit law。浮点概率归一化、NDU 开方、奖励、预算如另有误差，必须额外界定；raw-logit 桥不涵盖全部浮点计算。六输入端点不能代替完整递归状态域的 uniform ε。

## 9. 初态 encoder credit 的有限分布版本

若 encoder 输出参数相关有限初态分布 ρ(θ)，需加入导数。设 ρ 正、归一，|ρ′/ρ|≤S0、|ρ″/ρ|≤C0，初态 V 的统一跨度≤WV，固定区间中点为 m0，则
\[
J'=\mathbb E_\rho V'+\mathbb E_\rho[(V-m_0)s_0],
\quad J''=\mathbb E_\rho V''+2\mathbb E_\rho[V's_0]
+\mathbb E_\rho[(V-m_0)c_0].
\]
因此 |J′|≤G+WV S0/2、|J″|≤L+2GS0+WV C0/2。G、L 必须覆盖初态支持及全部真实可达状态，包括初态立即 STOP；不能只取继续轨迹的界。确定性连续 encoder Z0=Eθ(x) 还需原空间导数、完整 Jacobian/Hessian 和混合项；有限分布版本不能替代连续 encoder 接入。ρ 的机器误差也须另界。

## 10. 实现边界与来源

现成 native head 只有固定 body 的仿射接点。后继须冻结同一模型、完整状态域、共同 law、portfolio/STOP 可行集合、奖励费用、不变值盒、S/C/R1/R2 及实际写回位。旧六基点属于三套模型，不能合成同一个 90 参数 θ。自然媒体编码、共同质量、连续状态、全 body/encoder 更新、provider 和 HIA 仍需相应原件。

Merton, R. C. (1971). Optimum Consumption and Portfolio Rules in a Continuous-Time Model. Journal of Economic Theory 3, 373–413. https://doi.org/10.1016/0022-0531(71)90038-X 。本任务借用动态状态、组合选择和约束关系；生成过程不自动取得金融自融资和闭式组合公式。

Duffie, D. and Epstein, L. G. (1992). Stochastic Differential Utility. Econometrica 60, 353–394. https://doi.org/10.2307/2951600 。该文提供连续递归效用与 Bellman/HJB 背景；本文离散联合 law 的常数直接推导，不冒称原文定理。

Ruszczyński, A. (2010). Risk-averse dynamic programming for Markov decision processes. Mathematical Programming 125, 235–261. https://doi.org/10.1007/s10107-010-0393-3 。本文不默认 NDU 满足该文全部风险测度前件；单调、收缩和导数界在此单独给出。

## 11. 实际隐式 NDU profile 的外层逆映射

前 1–9 节的递归算子是 identity-h 的风险值，正对应 v1.1 有限 law。最新主干 [joint-training V2](../../../research/ndu_portfolio_continuation_20261229/joint_training_portfolio_update_v2/THEORY_AND_VERSIONED_UPDATE_V2_ZH.md) 还具有固定 profile 的外层反演：
\[
h(u)=(1+\rho_{\rm pref}\delta)u+\lambda\delta\log\cosh u,\quad
V^\pi=F(\mathcal R(q,r+\gamma V^\pi)),\quad F=h^{-1}.
\]
确定费用通过风险映射的平移性质，可在同一时点合并到 r_y，但不能跨 generation 槽移动，独立 setup 仍是一层真实反演。原实现没有额外显式 discount 时设 γ=1，不因反演再加一份折现。ρ_pref、λ、δ、β 在比较中固定；ρ_pref 是偏好参数，与第 1、9 节的初态分布 ρ 不同。调整偏好不属于模型质量改进。

在整个声明根区间上须有 h′≥a_min>0、|h″|≤b_max。于是 F′>0，
\[
F'\le\alpha:=a_{\min}^{-1},\qquad
|F''|\le\eta:=b_{\max}a_{\min}^{-3}.
\]
λ≥0 的上述 profile 可保守取 a_min=1+ρ_prefδ−λδ>0、b_max=λδ，也可用已证明的共同根区间收紧。根存在且范围合法仍需实际合同，不由这些局部导数界单独保证。

每步 continuation 导数现在是 F′w_y，行和为 F′，不再是 1。固定策略和最优算子的收缩常数是 τ=αγ。仅当 τ<1 时，无限时域的上述收缩论证适用。定义 A1 与 K(D) 仍如第 5 节，则
\[
G=\max\!\left\{G_{\rm stop},\frac{\alpha(R_1+A_1)}{1-\tau}\right\},\quad D=R_1+\gamma G,
\]
\[
\boxed{L=\max\!\left\{L_{\rm stop},
\frac{\alpha(R_2+K(D))+\eta(D+A_1)^2}{1-\tau}\right\}}.
\]
证明是完整链式法则：
V′=F′R′，V″=F′R″+F″(R′)²；
|R′|≤D+A1、|R″|≤R2+γL+K(D)。对继续动作作链式界，再与直接 STOP 界取最大值；M≤max{a,b+τM} 且 τ<1 蕴含 M≤max{a,b/(1−τ)}。遗漏 F″ 或 STOP 分支都会低估真实隐式 NDU 的曲率。

有限 H 步不要求 τ_t<1：
\[
D_t=R_{1,t}+\gamma_tG_{t+1},\quad
G_t=\max\{G_{{\rm stop},t},\alpha_t(D_t+A_{1,t})\},
\]
\[
L_t=\max\{L_{{\rm stop},t},
\alpha_t(R_{2,t}+\gamma_tL_{t+1}+K_t(D_t))
+\eta_t(D_t+A_{1,t})^2\}.
\]
真实 γ_t=1 以及原 8 个 generation 槽加 1 个 setup 层均可按实际层序代入；不额外插入时间或风险层。根误差、返回存储与失败工作量也须保留原发生位置。

机器 raw-logit 的继续分支每步误差为 ακε。若实际 inverse solver 的已验证绝对误差为 ζ，完整无限域误差是 E≤max{E_stop,(ακε+ζ)/(1−τ)}；没有 solver 误差时取 ζ=0。有限域是 E_t=max{E_stop,t,α_tκ_tε_t+α_tγ_tE_{t+1}+ζ_t}，从真实终端 E_H 递推。直接 STOP 不经过继续分支 F，因此其误差也不乘 α；若 STOP 有自身反演，E_stop,t 先包含真实终端链的误差。不能以普通浮点根残差替代 ζ_t；需单调导数下界、有效根区间及实际算术误差。无限域机器值还须是相应近似算子的固定点，或另给完整 Bellman 残差并除以 1−τ；逐节点 inverse 的 ζ 不包含未收敛的 Bellman 迭代误差。

第 7 节的 retained-policy 比较保持，但必须使用这里修正后的 L、端点误差和 τ。由实际 Bellman 残差估计策略缺口时，分母同样改为 1−τ。α=1、η=0 时退化为前面 identity-h 情形。

这项扩展是把新导数界接到已存在的隐式 NDU 结构，未新增执行。源码还须绑定真实 profile 版本、正根导数下界、全段根域与计算成本；原有限联合 law 的执行不自动成为这条隐式递归路线的资格。

## 12. V2 独立复核反例与修正范围

V2 原文 blob e5ae1357950e5bbeba262dc9a4b20abc8a1de4fc（14872 B，SHA256 499e049d7cca9e7e82eb3676e1fc24b736f03bb310a4e4b60a628c25dbd702a3）保留。取 h(u)=2u，因此 α=1/2、η=0；β=0、γ=0、固定策略立即 STOP、T_θ=θ。真实 |V′|=1，V2 继续分支公式却给 G=1/2。取 T_θ=θ²，则真实 V″=2，V2 在 R2=2 时给 L=1。该反例不需要执行模型，直接证明旧边界不足。

V3 在 identity-h、implicit-h、有限预算和机器误差四处显式保留 STOP 分支。修改不改变已保存的有限联合 law 目标、科学菜单或执行结果；也没有把未运行的原生 head 实现记为已通过。所有被优化动作仍须满足共同不变域、根域、单调性和可行性条件，才可把 Bellman 值识别为策略上确界。
