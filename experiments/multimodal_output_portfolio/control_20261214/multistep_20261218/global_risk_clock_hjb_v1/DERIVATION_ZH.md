# 全路径指数NDU的风险时钟HJB与条件验证

本页连接本仓已实现的全路径指数CE递推与连续生成控制。范围是entropic NDU子类；一般Duffie–Epstein递归aggregator须另行建立相应生成元与比较条件。[已有连续推导](../CONTINUOUS_CONTROL_DERIVATION.md)固定当前外部风险图rho；这里eta是随累计折扣推进的状态。两种目标不同，不能混用方程。

## 1. 状态与目标

状态z=(s,B,eta)中，s保留生成latent、solver cursor、缓存、已交付结果和必要的后验。encoder给出s0的一部分，真实编码费用还改变预算与风险时钟。本文假设s为充分信息状态；不足时应使用完整历史或经证明充分的belief。

连续段的合法可预测控制a产生
\[
dS=b^a dt+\sigma^a dW,\quad dB=-c_B^a dt,\quad
dA=-\delta^a A dt,\quad dY=A r^a dt,\quad \eta_t=\eta_0 A_t .
\]
c_B>=0是物理工作率，delta>=0是折扣率，r是效用回报率；NFE、MAC、秒及效用费用不得未经校准直接相加。初始A=1、Y=0。最终真实交付目标为
\[
\sup_\pi \mathrm{CE}_{\eta_0}(Y_\tau+A_\tau q),\qquad
\mathrm{CE}_\eta(X)=-\eta^{-1}\log E e^{-\eta X},\quad \mathrm{CE}_0(X)=EX .
\]
给定当前历史且A>0时，Y为共同已发生项；后续策略最大化当前eta的相对续值。预算仍须扣除已经发生的工作。

任意完整有限动作保持联合law(r,D,C,s',B')，其精确算子为
\[
Q^a[V](s,B,\eta)=\mathrm{CE}_\eta\{r+D V(s',B',\eta D)\},
\qquad V=\max_{a\in\mathcal A_{\rm adm}}Q^a[V].
\tag{1}
\]
随机费用、折扣、质量与后继信息不得拆边际。D=0时可跳过数学child查询，真实交付仍必须执行。eta=0单独使用期望分支。

## 2. 全局风险时钟的生成元

在内部可行域，假设受控过程非爆炸，系数局部有界，控制集合有限或紧。测试函数phi对t、B、eta为C1、对s为C2，并具有使指数测试函数生成元展开对状态紧集和动作一致的额外正则性；只有这种一致性才允许极限移过动作sup。

在(1)中取小步Delta，D=exp(-delta Delta)，B'=B-c_B Delta，child风险为eta D。令A^a=sigma^a(sigma^a)^T，则
\[
\frac{\mathcal T_\Delta^a\phi-\phi}{\Delta}\to
\partial_t\phi+\mathcal H^a\phi ,
\]
\[
\mathcal H^a\phi=
r^a+b^a\cdot\nabla_s\phi-c_B^a\phi_B+
\tfrac12\operatorname{tr}(A^a\phi_{ss})
-\delta^a\phi-\delta^a\eta\phi_\eta
-\tfrac\eta2\|(\sigma^a)^T\nabla_s\phi\|^2 .
\tag{2}
\]

证明：child的预算、风险漂移分别贡献-c_B phi_B、-delta eta phi_eta；外层D贡献-delta phi。对exp(-eta phi)的空间二阶链式法则，再取负对数/eta，给出扩散生成元及负的风险二次项。当前条件指数中的eta仍是当前前状态常数，改变的是child函数的eta D参数。费用r Delta由确定平移性加入。eta=0直接对期望使用生成元。证毕。

新增项-delta eta phi_eta来自deta=-delta eta dt，不是对外部rho(s)作空间微分。持续把child风险重置为eta0会改变原全路径目标。有限原子程序和连续极限必须使用同一风险时钟。

## 3. 带实际费用的有限强度reset

设未补偿点过程的有限强度为nu^a(de)dt。还要求对所用测试函数与状态域，jump指数补偿积分绝对可积，并具备短时展开和停时极限所需的局部一致可积控制；有限强度本身不足以保证这点。事件mark联合给出
\[
S^+=R^a(s,e),\quad B^+=B-C_J^a,\quad
Y^+=Y+A^-r_J^a,\quad A^+=A^-D_J^a,\quad
\eta^+=\eta^-D_J^a ,
\]
其中C_J>=0且B^+>=0、0<=D_J<=1。定义
\[
\Xi_e[\phi]=r_J^a+D_J^a\phi(t,R^a(s,e),B-C_J^a,\eta D_J^a)-\phi(t,s,B,\eta).
\]
则(2)还须加
\[
\int_E J_\eta(\Xi_e[\phi])\,\nu^a(de),\qquad
J_\eta(x)=(1-e^{-\eta x})/\eta,\quad J_0(x)=x .
\tag{3}
\]
证明：H=exp[-eta0(Y+A phi)]在一次jump后乘exp[-eta Xi]。未补偿jump生成元贡献H积分(exp[-eta Xi]-1)nu，除以-eta H即得(3)。r_J=C_J=0、D_J=1时退化为已有无额外费用reset式。

阈值first passage不是有限强度Poisson事件。触边reset须用完整联合kernel给出传输/renewal边界；若reset为唯一合法动作，边界值等于它的(1)，若允许交付则比较合法FINISH值。无限次边界reset还需非积聚条件，不能用任意有限强度替代。

## 4. 真实FINISH障碍及验证定理

FINISH本身可耗时、耗费且随机。其完整联合law为(r_F,D_F,C_F,q_F)，仅在逐路径预算、deadline与交付条件满足时合法。正确停止值是
\[
F(t,s,B,\eta)=\mathrm{CE}_\eta(r_F+D_Fq_F).
\tag{4}
\]
当前latent的代理质量一般不等于F。令L^a V=partial_t V+H^a V+(3)。在FINISH合法域，
\[
\max\{F-V,\ \sup_a L^aV\}=0.
\tag{5}
\]
其他状态使用继续方程和实际状态约束。决策终时T只采用已登记的合法交付/失败合同，不能为不可交付状态虚构免费终点。

**条件验证定理。** 假设存在满足(5)及边界/终时合同的有界光滑V；所有被比较策略逐路径合法、受控过程非爆炸，相关指数过程一致可积或有足以支持停时极限的有界性。假设另存在合法可测反馈在继续区达到sup，并在V=F处合法停止。则V等于原全路径CE的最优相对续值，这个反馈与停止规则达到它。

对eta0>0，取
\[
H_t=\exp[-\eta_0(Y_t+A_t V(t,S_t,B_t,\eta_t))].
\]
由Itô公式和(3)，可预见漂移为-eta_t H_(t-) L^(a_t)V dt。(5)给每个合法动作L^aV<=0，因此H为次鞅。停止时V>=F，故
\[
E[e^{-\eta_0R_{\rm delivered}}\mid\mathcal F_\tau]
=e^{-\eta_0Y_\tau}e^{-\eta_\tau F_\tau}
\ge e^{-\eta_0Y_\tau}e^{-\eta_\tau V_\tau}=H_\tau .
\]
可选停止给E exp(-eta0 R_delivered)>=H0=exp(-eta0 V0)，即任意策略CE<=V0。达到sup且仅在V=F停止时均为等号，所以达到V0。

eta0=0时对Y+A V应用Itô公式；漂移为A L^a V<=0，得到超鞅与同样的最优期望结论。若某jump令D_J=0，后续A=0不再改变已累计目标，但被比较策略仍须履行真实交付。证毕。

这是候选解的验证定理。一般弱解存在唯一、真实encoder充分性、条件law估计和训练收敛需要另外的论证；这一定理没有假定它们已经完成。

## 5. 漏掉风险漂移会产生的精确残差

取可解析模型dX=mu dt+sigma dW，终时T，常折扣率kappa，无连续回报；终端净质量X_T-K。K是登记的终端效用费用，物理交付另预留C_F，合法域要求B>=c_B(T-t)+C_F。该Gaussian例终值非有界，但有限时段指数矩存在，目标可直接计算。

令tau=T-t、D=exp(-kappa tau)，正态矩给
\[
V(t,x,\eta)=D(x-K+\mu\tau)-\tfrac\eta2D^2\sigma^2\tau .
\tag{6}
\]
代入
\[
V_t+\mu V_x+\tfrac12\sigma^2V_{xx}-\kappa V
-\kappa\eta V_\eta-\tfrac\eta2\sigma^2V_x^2=0
\]
完全抵消。若删去风险时钟项，残差是
\[
-\tfrac{\kappa\eta}{2}D^2\sigma^2\tau .
\tag{7}
\]
kappa、eta、sigma、tau都正时严格非零。因此仅有确定性、零风险或零折扣的例子不能识别这个错误。这里是解析一致性例，没有声称真实decoder满足Gaussian质量law。

## 6. 对输出组合和训练的含义

独立内部计算时钟d tau_m=u_m dt的扩散系数是sqrt(u_m) sigma_m，生成元协方差是sum u_m sigma_m sigma_m^T；金融持仓w的方差才是w^T Sigma w。共同噪声、并行解码、多输出联合交付须按真实语义建模。simplex上的线性Hamiltonian可取端点最大值，名称“portfolio”不保证内点解。[已有推导第5节](../CONTINUOUS_CONTROL_DERIVATION.md)和[真实候选诊断](../discount_frontier_v1/RESULTS_ANALYSIS_ZH.md)给出相关证据。

动作可以控制模态、neuron/cell、细化、同步、solver和停止。终端联合效用应来自实际交付任务和跨模态互补，而不能由优化器重设任务偏好以提高自身分数。当前候选逐原子被支配时，更大的head或等价预算势不会创造动态增益。

固定当前eta，对可微有限联合原子p_i(theta)、r_i(theta)、D_i(theta)、s_i'(theta)、B_i'(theta)，令x_i=r_i+D_i W_theta(s_i',B_i',eta D_i)。完整路径导数包含
\[
\partial_\theta x_i=\partial_\theta r_i+
(\partial_\theta D_i)W_i+
D_i\{(\partial_\theta W_i)_{\rm fixed\ args}
+\nabla_sW_i\,\partial_\theta s_i'
+W_{B,i}\partial_\theta B_i'
+W_{\eta,i}\eta\,\partial_\theta D_i\}.
\tag{8}
\]
当前eta若也依theta，在child参数方向还须加入D_i partial_theta eta，并对外层风险参数求导。固定eta>0时
\[
\partial_\theta Q=\sum_i\widehat p_i\,\partial_\theta x_i
-\frac1\eta\sum_i\frac{e^{-\eta x_i}}{\sum_jp_j e^{-\eta x_j}}\partial_\theta p_i ,
\quad \widehat p_i\propto p_i e^{-\eta x_i}.
\]
law、encoder和风险时钟依赖不能随意删去。固定特征critic可用线性求解，这不等于已求解生成器全部权重。HIA能实现原生算子、合法动作与实际预算状态，语言本身不补充缺失的统计信息。

本页尚无新的连续过程数值运行。已有离散CE、预算势、真实HIA和候选实验保留各自冻结协议与全部结果。
