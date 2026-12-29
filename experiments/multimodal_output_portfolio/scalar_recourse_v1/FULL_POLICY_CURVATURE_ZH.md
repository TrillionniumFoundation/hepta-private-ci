# 原20D完整策略的显式强凹常数与残差链

状态：独立数学推导；未运行solver、reference、模型、H或编译；不改已封80-case程序。

## 1. 固定对象与结论

可以给出按Profile直接计算、严格为正的全20维强凹下界。它使用原terminal-concavity门与完整风险的严格单调余量；不要求最优策略是内点，也不先限制到对称两维子族。

固定源为main 31d260c8bfb49391f11be8cf73d928e331c7e391：

- experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py，11199B / SHA256 640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261。
- experiments/multimodal_output_portfolio/residual_controller_20261229/policy_residual.py，8008B / SHA256 7d9d13a68ce5cc53572066d752fd32c399b3987ad4450f4219ee3e44629ba140。

以下是这些函数所定义的实数目标，不把F64调用的observed gap当作已认证实数上界。

写预算为bgt，时间间隔为t，discount为ρ，utility_curvature为η，risk_weight为γ，deadline_probability为δ。定义

$$
\alpha=\frac{51\,bgt}{160},\quad d=service\_cost\cdot bgt,\quad
a=1+t\rho,\quad b=t\eta,\quad \ell=a-b>0.
$$

原域满足0<α≤51/80<log2、d≥0、0<δ<1、t>0、ρ>η≥0、γ≥0。策略q=(x,y₁,…,y₄)∈R²⁰的可行集为

$$
\mathcal P=\{x,y_j\ge0:\ \mathbf1^\top x+\mathbf1^\top y_j\le1,\ j=1,\ldots,4\}.
$$

距离使用这20个归一化份额的Euclidean范数；固定预算下实际配置bgt·q的距离再乘bgt。

## 2. 原完整目标与H逆的曲率

令Aα=1−exp(−α)，g(s)=(1−exp(−αs))/Aα，

$$
G_j(w)=-\sum_{i=1}^4(g(w_i)-{\bf1}_{i=j})^2,\quad
H(v)=av+b\log\cosh v,\quad \psi=H^{-1}.
$$

四个deadline successor为D_j=G_j(x)，四个continuation successor为L_j=ψ(G_j(x+y_j)−d1ᵀy_j)。置z=(D₁,…,D₄,L₁,…,L₄)，概率分别是δ/4与(1−δ)/4。完整七维创新恰给||Z||²=Var_p(z)/t，故原目标是

$$
F(z)=p^\top z-t\gamma\left(\sqrt{1+\frac{\operatorname{Var}_p(z)}t}-1\right),
\qquad V(q)=\psi\big(F(z(q))-d\mathbf1^\top x\big).
$$

这保留原early fee与late fee的位置和次数，不改成另一个全费用terminal profile。

q∈P使x_i及x_i+y_ji均在[0,1]，因此G_j≤0、L_j≤0、F(z)≤pᵀz≤0，根右端也≤0。所有H的解都非正，且

$$
\ell\le H'(v)=a+b\tanh v\le a,\quad
\psi'(r)\ge1/a,\quad
\psi''(r)=-\frac{b\,\operatorname{sech}^2(\psi(r))}
{(a+b\tanh\psi(r))^3}\le0\quad(r\le0).
$$

H⁻¹的曲率提供额外负项，不能当作任意符号项。全局还可用ψ'≤1/ℓ、|ψ''|≤b/ℓ³。

## 3. Terminal曲率与风险权重余量

对target τ∈{0,1}，

$$
-\frac{d^2}{ds^2}[-(g(s)-\tau)^2]
=2\left(\frac{\alpha}{A_\alpha}\right)^2 e^{-\alpha s}
  (2e^{-\alpha s}-1+\tau A_\alpha).
$$

s∈[0,1]给e^(−αs)≥e^(−α)>1/2；τ=0给共同最小值，且z(2z−1)在该区间递增。所以

$$
-\nabla^2G_j(w)\succeq k_T I_4,\qquad
k_T=2\left(\frac{\alpha}{1-e^{-\alpha}}\right)^2
e^{-\alpha}(2e^{-\alpha}-1)>0. \tag{1}
$$

令Q=diag(p)−ppᵀ，s(z)=sqrt(1+zᵀQz/t)。F为线性函数减去凸范数，故∇²F≼0；每个偏导为

$$
F_i(z)=p_i\left(1-\gamma\frac{z_i-p^\top z}{s(z)}\right).
$$

加权方差给(z_i−pᵀz)²≤[(1−p_i)/p_i]Var_p(z)，因此整个successor空间上

$$
F_i(z)\ge p_i m_i,\qquad m_i=1-\gamma\sqrt{t(1-p_i)/p_i}.
$$

两种明确余量为

$$
m_D=1-\gamma\sqrt{t(4/\delta-1)},\qquad
m_L=1-\gamma\sqrt{t(4/(1-\delta)-1)}. \tag{2}
$$

原complete-risk gate正是min(m_D,m_L)>0（实现另有浮点保护量），等价于
1−γsqrt(t)sqrt(3+4max((1−δ)/δ,δ/(1−δ)))>0。这里不把observed浮点margin冒作区间证书。

## 4. 保留early/late耦合后的显式μ

对任意全20维方向h=(u,v₁,…,v₄)，由ψ'≥1/a、ψ''≤0及(1)，

$$
-D^2D_j[h,h]\ge k_T\|u\|^2,\qquad
-D^2L_j[h,h]\ge(k_T/a)\|u+v_j\|^2.
$$

链式法则中的Dzᵀ∇²F Dz和外层ψ''(DR)²均非正。舍弃它们只让下界更保守；正权重(2)给

$$
-D^2V(q)[h,h]\ge\frac{k_T}{a}
\left[A\|u\|^2+B\sum_{j=1}^4\|u+v_j\|^2\right], \tag{3}
$$

其中A=δm_D>0，B=(1−δ)m_L/(4a)>0。不能把u+v_j改成v_j后分别取曲率，否则漏掉相互抵消方向。每个coordinate的真实耦合矩阵为

$$
M=\begin{pmatrix}A+4B&B\mathbf1^\top\\B\mathbf1&B I_4\end{pmatrix}.
$$

它有三个特征值B；剩余两根的trace为A+5B，determinant为AB，最小根为

$$
\lambda_-=\frac{2AB}{A+5B+\sqrt{(A+5B)^2-4AB}}>0.
$$

于是全P上的显式常数是

$$
\boxed{\mu=\frac{k_T}{a}\,
\frac{2AB}{A+5B+\sqrt{(A+5B)^2-4AB}}}>0. \tag{4}
$$

也可用更简单的保守下界μ₀=(k_T/a)AB/(A+5B)。有−∇²V≽μI₂₀，故V是μ-strongly-concave，连续最优策略唯一。此结论先在完整P证明，再允许利用唯一性和对称性；没有把对称策略最优当作前提。

原Profile全部开放参数域没有与Profile无关的统一正μ：取d=γ=0，固定其它系数，令δ↓0。在一个严格可行点沿u≠0、v_j=−u移动，全部late final不变，只有权重为δ的deadline项变化，根曲率趋于0；该序列仍满足严格单调门。不能只以“每个Profile严格凹”替代统一余量。

当前冻结菜单有明确紧范围。对固定t=1/2、ρ=2/5、η=3/20、γ=3/10、δ∈[1/4,3/4]、bgt≤2，可保守取

$$
\bar a=5/4,\quad\bar\gamma=1/3,\quad z_*=e^{-51/80},\quad
m_*=1-\sqrt{5/6},\quad \underline k=2z_*(2z_*-1).
$$

α/(1−e^(−α))≥1给k_T≥k_under；A≥m_*/4、B≥m_*/20，故一个统一显式选择为

$$
\boxed{\mu_{\rm menu}=\frac{\underline k\,m_*}{50}
=\frac{(1-\sqrt{5/6})e^{-51/80}(2e^{-51/80}-1)}{25}>0.} \tag{5}
$$

它故意使用有余量的a、γ上界，不给小数近似，也不是最紧常数。极小α的generic helper cases不属于这个Profile菜单，不参与全策略声明。

## 5. Γ到真实策略距离和值误差

令q*为唯一最优点，定义完整可行集的Frank–Wolfe gap

$$
\Gamma(q)=\max_{v\in\mathcal P}\nabla V(q)^\top(v-q).
$$

不能用对称方向残差替代完整Γ。约束最优性给∇V(q*)ᵀ(q−q*)≤0；强凹的梯度反单调性给

$$
\Gamma(q)\ge\nabla V(q)^\top(q^*-q)\ge\mu\|q-q^*\|^2.
$$

因此

$$
\boxed{\|q-q^*\|\le\sqrt{\Gamma(q)/\mu}},\qquad
0\le V(q^*)-V(q)\le\Gamma(q)-\frac\mu2\|q-q^*\|^2\le\Gamma(q). \tag{6}
$$

若只有值差上界ε，则距离≤sqrt(2ε/μ)。式(6)较强的无2系数来自完整Γ和最优点KKT，边界最优同样成立。

对保存的近似梯度ĝ，必须给出所有误差的上界。P的Euclidean diameter是2sqrt2，ℓ₁ diameter是8：非负可行点有||q||₂²≤4、||q||₁≤4，两个disjoint late-product顶点达到该距离。若||ĝ−∇V||₂≤e₂或逐coordinate误差≤e∞，而support-minus-dot这一整个gap求值的数值误差≤e_gap，则

$$
\Gamma(q)\le\widehat\Gamma+2\sqrt2\,e_2+e_{\rm gap},
\quad\text{或}\quad
\Gamma(q)\le\widehat\Gamma+8e_\infty+e_{\rm gap}. \tag{7}
$$

只有将一个已证明非负的上界G代入(6)，才有实际距离证书。误差必须覆盖根、聚合、指数、矩阵/梯度以及support和dot的舍入。原observed_root_budgeted_gap=gap+8·root_gradient_budget仅标明exact-aggregation root contribution，其numerical_scope明确是observed F64, not interval certified；本稿不自动将它提升为G。

近似q也须严格可行；原feasible的数值tolerance不能代替实数可行证明。不得悄悄clip或重标已封输出。若另有|v_hat−V(q)|≤e_V，则−e_V≤V(q*)−v_hat≤G+e_V。

## 6. Approximate envelope的值、partial-θ梯度和单步界

令θ在保持上述门的参数邻域内，P保持同一归一化策略集合，V(θ,q)是原完整目标，相关C²导数有统一界。费用、law、clock、H或terminal若依赖θ，均须进入∂θV，不能只保terminal项。

设μ为该邻域统一正下界，Lθq为||∂θ∇qV||op的统一上界，Lθθ为||∂²θθV||op的统一上界。Danskin和唯一性给

$$
\mathcal E(\theta)=\max_{q\in P}V(\theta,q),\qquad
\nabla_\theta\mathcal E=\partial_\theta V(\theta,q^*).
$$

任意可行approximate q若有gap≤G，则

$$
0\le\mathcal E-V(\theta,q)\le G,\qquad
\|\partial_\theta V(\theta,q)-\nabla_\theta\mathcal E\|
\le L_{\theta q}\sqrt{G/\mu}. \tag{8}
$$

若partial-θ自身数值误差≤eθ，右端再加eθ。这里对q作stop-gradient；并非通过近似argmax程序再求总导数。后者还有∇qV·dq/dθ，小Γ不控制dq/dθ；小幅但任意高频的非最优控制即可有很大的总导数误差。

在同一个局部凸参数域、统一μ和mixed bounds下，变分不等式给q*(θ)的Lipschitz常数≤Lθq/μ，envelope gradient的Lipschitz常数可取L_E=Lθθ+Lθq²/μ。对非负步长τ≥0、方向h、近似梯度g_tilde、ε_g=Lθq sqrt(G/μ)+eθ，

$$
\mathcal E(\theta+\tau h)-\mathcal E(\theta)
\ge\tau(\tilde g^\top h-\epsilon_g\|h\|)
-\tfrac12L_E\tau^2\|h\|^2. \tag{9}
$$

括号严格为正且整步留在声明域内时，可以据此选正步长。没有宣称当前F64报告已经提供Lθq/Lθθ/eθ或全精度G。

## 7. 完全解析可计算的mixed bound示例：只变d

固定α,p,t,a,b,γ，仅变d∈[0,d_bar]，原Profile可取d_bar=2。定义

$$
c_2=b/\ell^3,\quad G_1=\alpha/(1-e^{-\alpha}),\quad
K=\sqrt{(4G_1)^2+(4G_1+2\bar d)^2},
$$
$$
K_Z=2\sqrt{(4G_1)^2+(K/\ell)^2},\qquad
M_Z=2(c_2K+2/\ell).
$$

因为||∇G_j||≤4G₁，每个late输入的全20维梯度≤K，
|∂dL_j|≤1/ℓ，||∂d∇qL_j||≤c₂K+2/ℓ。
八个successor的Jacobian≤K_Z，其d导数Jacobian≤M_Z。
∇F的正坐标和为1；又
∇²F=−γ[Q/s−(Qz)(Qz)ᵀ/(t s³)]，
故||∇²F||≤γ||Q||≤γ/4（p_i≤1/4）。

写R=F(z)−d1ᵀx，有

$$
|R_d|\le1+1/\ell,\quad \|R_q\|\le K_Z+2\bar d,\quad
\|R_{qd}\|\le M_Z+\gamma K_Z/(2\ell)+2.
$$

所以一个显式有效上界是

$$
\boxed{L_{dq}=c_2(1+1/\ell)(K_Z+2\bar d)
+\ell^{-1}(M_Z+\gamma K_Z/(2\ell)+2).} \tag{10}
$$

另有|R_dd|≤γ/ℓ²+c₂，因此

$$
L_{dd}=c_2(1+1/\ell)^2+\ell^{-1}(\gamma/\ell^2+c_2) \tag{11}
$$

统一控制|V_dd|。将(10)(11)放入(8)(9)，得到price-only的完整显式近似envelope链。若预算固定而θ=service_cost，则Lθq=bgt·L_dq、Lθθ=bgt²·L_dd；改变budget会同时改变α和d，不能只取这一项。

## 8. 实现范围与验证状态

本结果只覆盖原非entropic complete-risk、4 early+16 late、固定完整信息结构、原可行集合及原费用位置。它不自动覆盖神经actor的受限非凸像、不完整创新、移动支持/可行集合、其它动态控制模型、自然任务收益或稀疏物理执行。参数边界只作允许方向/单侧陈述；普通全梯度需要保持门的开邻域。

已与initial_actual_peer作纯符号交叉核对：terminal曲率、两层H逆的1/a因子、5×5耦合块/最小根、KKT推出Γ≥μ距离²，均未见遗漏。该同行未读取本完整稿，也未资格化附录mixed bound；不得把窄核扩大成全文独审。

本稿只有解析推导和原源码身份接合，没有计算任何新最优解、指数小数、数值μ或80-case结果。既有冻结程序、菜单、容差、输出及执行权限均不变。
