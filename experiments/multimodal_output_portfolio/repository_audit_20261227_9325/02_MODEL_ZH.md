# 正式模型：初值、输出过程、NDU 与最优组合

## 1. 初值和共同状态

令输入为 \(x=(x^{text},x^{audio},x^{image},x^{video})\)，encoder 输出

\[
S_0=E_\phi(x,\mathrm{mask},\mathrm{timestamp},\mathrm{provenance}).
\]

实现上可进一步区分共同语义 c 与各模态的初始生成状态：c=E_phi(x)，z_0^m=I_m(c,ξ_m)，h_0=H(c)。ξ 可以省略，也可以来自预先声明的联合噪声律；确定性 ODE 若需要表达完整条件输出分布，就应保留这类初始随机性或另外的随机生成机制。encoder 给出足够的信息和初始条件，生成器仍负责把状态推进到可解码的实际输出。

控制状态宜包含

\[
X_t=(S_t,h_t,z_t^{1:M},B_t,\ell_t,\beta_t),
\]

分别表示共同语义状态、HCSN 记忆、各模态生成状态、剩余资源、执行历史摘要和必要的信念状态。缺失模态、可见坐标、时间同步、数据来源进入状态。压缩向量若没有保留决策所需信息，就应加入历史或信念状态；encoder 输出本身不自动满足 Markov 条件。

控制 \(a_t\) 包含生成强度、计算份额、路由、候选分布、查证和停止。可行域 \(\mathcal A(X_t)\) 同时规定预算、时限、可用接口和输出约束。

一般前向过程写为

\[
dX_t=b_\theta(t,X_t,a_t)\,dt+
\sigma_\theta(t,X_t,a_t)\,dW_t+
\int k_\theta(t,X_{t-},a_t,\xi)\,\widetilde N(dt,d\xi).
\]

可以选择确定性 ODE、扩散或事件驱动的混合系统。采用随机过程时，必须给出噪声、时间单位和条件信息的具体含义。已有离散神经程序并不因符号替换就成为经过证明的 SDE。

共同状态保留跨模态依赖，模态生成头负责实际输出。生成的文字可以通过离散 flow、masked refinement 或自回归头实现；图像、声音和视频可采用连续 latent flow 或其他适配动力学。控制层决定何时、在哪个生成过程上投入额外计算。

## 2. 递归效用与固定目标

在停止时刻 \(\tau\)，固定外部准则 \(J\) 评价实际可解码输出 \(D(X_\tau)\)。一个可分析的模型为

\[
\begin{aligned}
Y_t={}&G_J(D(X_\tau),O_\tau)
+\int_t^\tau[f_\psi(s,X_s,a_s,Y_s,Z_s,U_s)-c_J(s,X_s,a_s)]\,ds\\
&-\int_t^\tau Z_s\,dW_s
-\int_t^\tau\!\int U_s(\xi)\,\widetilde N(ds,d\xi)
-(M_\tau-M_t).
\end{aligned}
\]

\(O_\tau\) 是独立观察到的结果，\(c_J\) 是固定成本映射。若所选 filtration 有完整 martingale 表示，可令额外正交项 \(M=0\)；否则保留它或更换有证据支持的表示。效用 \(Y\)、连续噪声敏感度 \(Z\) 和跳跃敏感度 \(U\) 都不是模型参数梯度。

目标为 \(\sup_{\pi,\tau}Y_0^\pi\)。学习时更新获准的模型和控制参数，而 \(J\)、终端观察规则和硬约束固定。同一次收益比较中还应固定递归聚合器、风险温度和费用规则；偏好动力学若要学习，采用另一个经外部校准的版本。critic 预测固定外部目标；让它在优化时修改评分标准会使目标变成自我抬分。

该形式借鉴连续时间随机微分效用。存在、唯一性、比较原理需要与具体 driver 匹配的有界性、可积性、Lipschitz／单调性或二次增长条件，任意神经 driver 不自动具备这些性质。
来源：[Duffie–Epstein, Econometrica, 1992](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。

终端质量可以覆盖语义正确、跨模态一致、时序同步、完整性等要求。应保留单项分数、联合分数和实际费用，避免某个高分模态掩盖另一模态失败。风险敏感的递归结构可表达尾部失败厌恶，但其系数和量纲必须固定。

## 3. HJB、停止与 Merton 类比

在 Markov、足够光滑且选定表示成立时，带停止的控制方程为

\[
\max\left\{
G_{\rm stop}(t,x)-V(t,x),\
\partial_tV+\sup_{a\in\mathcal A(x)}
[\mathcal L^aV+f_\psi(t,x,a,V,\sigma_a^\top\nabla V,U_V)-c_J(t,x,a)]
\right\}=0.
\]

\(\mathcal L^a\) 包括对应扩散和跳跃生成元，\(U_V(\xi)=V(t,x+k)-V(t,x)\)。实际文本解码、工具调用和边界切换常常缺少全局光滑性，应使用对应的离散动态规划、有限条件律或明确的非光滑解概念。

Merton 模型可迁移四个要点：预算进入状态，机会成本进入控制，未来价值改变当前配置，风险与相关性影响选择。金融资产收益和多模态输出质量不同，不能直接将某个质量协方差代入金融公式就宣称获得全局最优。
来源：[Merton, Journal of Economic Theory, 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)。

### 一个可实现的局部闭式子问题

冻结价值梯度，令控制相关漂移为 \(Ba\)、即时边际收益为 \(g^\top a\)、资源或正则成本为 \(\tfrac12a^\top Ra\)，其中 \(R\succ0\)，可行集非空、闭、凸，并假定本局部模型的噪声不依赖控制。则

\[
\max_{a\in\mathcal A(x)}
(B^\top\nabla V+g)^\top a-\tfrac12a^\top Ra
\]

通过完成平方得到

\[
a^\star=\operatorname{Proj}^{R}_{\mathcal A(x)}
\left[R^{-1}(B^\top\nabla V+g)\right].
\]

这给出预算多面体、单纯形或 box 约束下的配置器。实际实现采用稳定线性求解，避免显式求逆。若噪声依赖控制，价值 Hessian 和 driver 风险项也进入二次形式；若最终二次项不再负定，上式不适用。

## 4. 条件协方差、信息和时间单位

对事件增量 \(m\) 与后继效用，按条件信息中心化：

\[
\Sigma_k=\mathbb E[m_c m_c^\top\mid\mathcal F_k],\quad
B_k=\mathbb E[u_c m_c^\top\mid\mathcal F_k],\quad
Z_k\Sigma_k=B_k.
\]

只有 \(\Sigma_k=dt_kI\) 时才能化为 \(Z_k=B_k/dt_k\)。一般协方差或协方差率不能省略；奇异矩阵需要新的受支持子空间定义和残差验证。这一点已写入仓库的 NDU 规范，直接影响多模态相关噪声的估计。

训练标签可以使用之后观察到的结果，推理特征不能包含未来或私有终端答案。文本标签对齐、可见值、原缺失掩码和 codec 身份应固定。多窗口来自同一视频或参与者时，应保留组依赖，不能按窗口独立抽样来夸大泛化证据。

推理时间 \(t\) 和学习时间 \(s\) 分开。一次运行使用固定参数快照；权重更新写入候选版本，评价后供下一代选择。训练、评价、迁移和推理分别记账，共享物理工作只计一次。
来源：[NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c185339f0bdc1cfcd72ea3b63c2d217d32781984/docs/learning/NDU_FBSDE_SPEC.md)。

## 5. 静态策略包含关系与调用控制器的时机

若同一初始信息、生成器、效用函数和费用规则下，静态策略集合 \(\mathcal P_s\) 真正包含于动态集合 \(\mathcal P_d\)，则由集合包含直接得到

\[
\sup_{\pi\in\mathcal P_d}Y_0^\pi\geq
\sup_{\pi\in\mathcal P_s}Y_0^\pi.
\]

这个结论要求动态系统能以同样的成本执行原静态策略。若它在选择之前强制运行额外 critic、生成所有模态 prefix 或支付额外入口费，则原免费静态方案并未被原样包含。当前 B2 固定质量表的 oracle 费用上限正体现这个问题。实现上应把“直接静态生成／停止”和“支付费用获取更精细控制”放在收费之前的合法分支中。

若在同一行动集合上有统一价值误差 \(|\widehat Q(a)-Q(a)|\leq\epsilon\)，按估计值贪心选择的损失至多 \(2\epsilon\)：两次应用误差界即可将估计最大值夹在真实值之间。相对固定基线切换时，估计优势超过 \(2\epsilon\) 与新增成本之和，才给出相应保守条件。这里要求实际具有该统一误差界；几个方向的 FD 或两个开发样本不能提供它。

在付费求值之后才决定“值不值得调用 critic”已经付出了费用。调用决策应使用当时已有的状态、缓存和不确定性，显式建模获取更多信息的行动。扩大策略集合的结论不自动覆盖改变 filtration 或偏好聚合器：递归效用可能对信息解析时间敏感，比较必须固定同一个评价问题。

## 6. 连续路径和硬输出的梯度

连续生成状态可用 unroll、隐式微分、VJP 或适当的 adjoint 传播梯度。真正的硬输出应优化其条件分布，或采用声明清楚的监督代理；argmax 后的字节不能被视为普通平滑张量。

有限联合输出支持上的终端为

\[
C(q)=-\frac1\eta\log\sum_jq_je^{-\eta G_j}.
\]

令 \(\rho_j=q_je^{-\eta G_j}/\sum_iq_ie^{-\eta G_i}\)，则在固定支持、q_j>0 和可微参数化下

\[
\nabla_\theta C=
\sum_j\rho_j\nabla_\theta G_j
-\frac1\eta\sum_j\rho_j\nabla_\theta\log q_j.
\]

固定硬输出包的分数对应第一项为零，第二项仍提供分布参数梯度。本轮有限支持实验使用精确枚举。扩大支持后，随机估计需要另行处理覆盖、方差和偏差；样本自归一化比值通常不是有限样本无偏估计。

### KL 近端控制

设 \(r_j=e^{-\eta G_j}\)。求解

\[
q^+=\arg\min_q\left\{\langle r,q\rangle+\tau^{-1}{\rm KL}(q\|q^0)\right\}
\]

得到 \(q_j^+\propto q_j^0e^{-\tau r_j}\)。由于 \(q^0\) 可行，

\[
\langle r,q^+\rangle+\tau^{-1}{\rm KL}(q^+\|q^0)
\leq\langle r,q^0\rangle,
\]

故同一固定支持、分数和费用下终端 CE 不下降。根值改善还需要每层递归聚合的比较性质。

投影回共享神经网络参数后，逐终端单调性可能丢失。本轮使用逐终端 total variation 和单边损失包络，逐层传播到根值，严格结果见实验章节。新增根级可加成本必须小于已证明的净增益余量；一般递归成本需要经过相应敏感度传播再比较。

训练目标可组合语义／重建监督、递归效用和物理一致性。encoder 不会因获得初值角色而自动理解原始模态。仅给出输入和最终输出通常无法唯一识别中间动力学或权重，需要数据、先验和更多过程约束。

## 7. CE 与 KL 同时进入目标时的全局有限菜单解

第 6 节优化的是线性风险矩加 KL 的近端子问题。若真正要优化

\[M(Q)=\max_{p\in\Delta}
\left[-\eta^{-1}\log\sum_i p_i e^{-\eta Q_i}-\tau\,\mathrm{KL}(p\|p_0)\right],\]

其中 \(p_0>0,\eta,\tau>0\) 固定，则目标对 p 一般非凹，不能直接使用 softmax(Q) 或一个局部驻点充当全局解。令 q=min Q、a_i=exp[−eta(Q_i−q)]、m=min a。恒等式 \( -\log s=\sup_{t>0}(1+\log t-ts)\) 与熵变分给出

\[M(Q)=\max_{t\in[1,1/m]}\left[q+\frac{1+\log t}{\eta}+\tau\log\sum_i p_{0i}\exp\!\left(-\frac{t a_i}{\eta\tau}\right)\right].\]

这里交换的是两个 supremum，不需要不存在的凹性或 minimax 假设。固定 t 的唯一内层分布为 \(p_i(t)\propto p_{0i}\exp[-t a_i/(\eta\tau)]\)；完整一维区间仍须全局覆盖。其二阶导数是 \( -1/(\eta t^2)+\mathrm{Var}_{p(t)}(a)/(\eta^2\tau)\)，可用于严格叶区间上界。明确返回的有理分布必须重新代回原目标，以“全域上界−该分布目标下界”界定实际近最优差。

对于固定 prior、温度和菜单，M 对 Q 单调、现金平移等变且 sup 范数 1-Lipschitz，因为每个固定 p 的 CE 有这三种性质，取 supremum 后仍保留。因此局部近似与后继误差可沿有共同域界的递归算子传播；实际部署由估计 Q 选出的策略仍承受第 5 节的 2epsilon 机会损失，不能把值估计的 epsilon 界直接当作策略损失。

并发研究已经在同一分支冻结此有限菜单 solver 的源码与独立证明，支持域为 1–5 动作、明确有理参数范围及全正 prior。本次补审先读取两份完整推导，随后又读取 df933cc 的真实运行及独立读回：固定五组案例实际动作为3/3/3/3/5，233项生产检查和14,768项独立检查通过，显式组合的全局差界均小于预定1/4096。它补齐有限菜单内层求解；不等于连续动作控制或本轮 MM4 硬输出已获全局最优。若行动分布会反过来改变条件值 Q、动力学或费用，必须求解这个耦合问题。

来源：[有限菜单全局推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2cc1c113f050255121165c3106043125f2dbf79/experiments/multimodal_output_portfolio/kl_portfolio_global_v1/source_release_v1/THEORY_ZH.md)、[独立数学复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2cc1c113f050255121165c3106043125f2dbf79/experiments/multimodal_output_portfolio/kl_portfolio_global_v1/source_release_v1/root_review/THEOREMS_ZH.md)。

后续实际来源：[固定KL矩阵运行与独立验收](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df933cc3775fac1296f27e331e2a53359f866bfe/experiments/multimodal_output_portfolio/kl_portfolio_global_v1/ACTUAL_STATUS_ZH.md)。该并发目录中的“Direct尚需完成”属于其写入时快照；本报告第3章已记录后来实际完成的独立Direct，不修改原来源的历史文字。


## 8. 多模态生成时钟：从资源份额到合法的前向动力学

生成器内部的 flow/diffusion 时间不等于真实计算时间。一个精确的建模选择是给每个模态独立的进度变量 s_m，以 r_m≥0 控制进度速率：ds_m=r_m dt。若原过程在自身时间内是 dz_m=b_m ds_m+sigma_m dB^m_(s_m)，在适当的可预测时间变化和独立 Brownian 假设下，外部时间的局部表示为

\[
dz_m=r_m b_m\,dt+\sqrt{r_m}\,\sigma_m\,dW_t^m.
\]

噪声缩放是 sqrt(r_m)，其二次变差每单位 t 为 r_m sigma_m sigma_m^T；写成 r_m sigma_m 会错误地把二次变差变成 r_m²。r_m=0 时冻结该模态的生成时钟。原确定性 flow 则只保留漂移项。实际 GPU 的批处理、同步和启动成本不由这个数学时间变化自动给出，仍需单独测量。

令预算满足 dB=−sum_m kappa_m r_m dt，并允许闲置、停止和明确的最大速率。将进度、语义状态、潜变量和预算都放入状态，单模态生成方向的 HJB 边际价值包含

\[
A_m=\partial_{s_m}V+b_m^\top\nabla_{z_m}V
+\tfrac12\operatorname{tr}(\sigma_m\sigma_m^\top D^2_{z_mz_m}V)
-\kappa_m\partial_BV-c_m.
\]

这里 kappa 是资源消耗，partial_B V 是资源的机会价值；c_m 是另外明确收费的即时效用损失。若两项只是同一笔收费的不同表达，应选一个一致的经济解释，避免重复收费。

对一个特殊的风险厌恶 entropic driver f=−delta V−eta||Z||²/2、独立模态噪声、固定 eta>0，风险项另外给 A_m 减去 eta||sigma_m^T grad_(z_m)V||²/2。若联合状态还有受 r_m 控制的共享漂移，应把相应方向导数也加入 A_m。这是一个明确的 NDU 特例，不是任意神经 driver 的通式。

在固定此局部价值函数、无额外非线性控制项、非空闭凸可行集及正定二次配置成本 R 的情况下，资源配置再次化为

\[
\max_{r\in\mathcal R(X)} A^\top r-\tfrac12 r^\top Rr,
\qquad r^*=\operatorname{Proj}_{\mathcal R(X)}^R(R^{-1}A).
\]

这把“给哪个输出继续算”具体连到进度价值、漂移改善、曲率、风险和预算影子价格。它更接近用户提出的动态 portfolio，而不是把四种成品输出做数值加权。若在外部共同时间显式定义联合 SDE，并规定 d⟨W^m,W^n⟩=rho_mn dt，则生成元与风险会出现 sqrt(r_m r_n) 的相关交叉项，一般不再是上述线性加二次形式。把原本相关的 B^m 分别用不同随机时钟 s_m 推进，并不自动产生这种同一相关 W 的模型：异步共享 Brownian 时钟可能改变跨时关联和 Markov 信息结构，必须另建联合噪声合同。部分观测下 V 还依赖可用信息或信念状态。

当前 HIA phase profile 的 h 固定为 0.1，两状态事件 stem 的 duration 也只是模型时间。把它们变成实际资源配置接口需要新合同、实际成本和新的 forward/VJP 验证。本节给出下一实现的数学模型，没有把已有固定步长测试转述成自适应生成时钟已经完成。

本轮另行实现了对角正定成本、一个预算与逐模态上限的 1—4 维精确速率配置器。它以有限断点求出资源影子价格，再以精确 KKT 条件验证全局局部子问题解；下游启动费另与闲置比较。36 个实例与独立枚举 2,184 个活跃面的解完全相等。输入 A 仍须由真实模型估计，本原型没有把构造边际价值当作已训练能力，也没有接入或改变 N7。来源：[连续预算配置实现与推导](../continuous_budget_portfolio_20261227_9325/README_ZH.md)。

## 9. 价值最优、可微训练与生成能力的四个条件

### 最优值的梯度与最优政策的梯度

第 7 节固定 p0、η、τ、菜单时，若最大化分布 p* 唯一，最优值对 Q 的梯度为风险倾斜权重 ρ(p*,Q)，无需再乘 dp*/dQ。若有多个最优分布，沿方向 d 的方向导数为各最优分布的 ρ·d 的最大值，一般没有唯一 VJP。只有近最优的值误差不能保证梯度接近；训练层还需要唯一性、孤立性、增长或稳定性条件。

后续有限菜单工作已在充分强凹条件下，用保存的exp/log有理区间与最优分布距离界包围 dp*/dQ、prior logits、η和τ的导数。实际五例中四例有保证、一例保持无保证；当前部分误差上界仍宽，故训练采用还需要预先给出的梯度误差预算。固定先验／温度的值梯度公式与允许这些参数变化的政策Jacobian，分别承担不同链式导数职责。来源：[最优政策灵敏度推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a84e475d2afc439baa6f614565034cb451b3a326/experiments/multimodal_output_portfolio/kl_portfolio_global_v1/policy_jacobian_enclosure_v1/theory/THEOREMS_ZH.md)。

第 8 节的严格凹 QP 有唯一速率 r*，固定其他系数和可行域时，其最优值关于 A 的梯度就是 r*。投影映射 r*(A) 在活跃面切换处仍可能不可微。若要把速率变化反向传给后续生成状态，应另行求 dr*/dA，固定活跃集时可微分 KKT 方程，切换处需相应非光滑处理。价值梯度与行动映射 Jacobian 有不同用途。

本轮随后实现了这一区分。对固定 D、资源权重、上限与预算，设 g=A−Dr*、临界锥 K=T_C(r*)∩g^⊥，方向导数为 max_{v∈K}(hᵀv−vᵀDv/2) 的唯一解。严格稳定预算面上的自由坐标 Jacobian 为 D_F^{-1}−D_F^{-1}κ_Fκ_FᵀD_F^{-1}/(κ_FᵀD_F^{-1}κ_F)；弱面使用精确方向导数而不指定假的线性反向。启动阈值的净值方向导数与可能跳变的行动另算。源码、证明及42例实际核验见[配置器导数](../continuous_budget_portfolio_20261227_9325/DIFFERENTIATION_ZH.md)。

进一步，若边际价值误差为δ，在同一C、D和启动费K下有 ||r*(A+δ)−r*(A)||_D≤||δ||_{D^{-1}}；精确优化估计A导致的真实连续价值损失至多 ||δ||²_{D^{-1}}/2。错误激活或漏激活的分支损失另由 E=min(Σu_i|δ_i|,B max_i|δ_i|/κ_i) 控制。任意可行近似速率和非负预算乘子还给出显式原始—对偶差。本轮已实现这些检查及声明误差下的保守计划，固定数据上的精确核验通过；实际critic误差仍须校准。来源：[扰动与近似执行界](../continuous_budget_portfolio_20261227_9325/PERTURBATION_AND_DUAL_ZH.md)。

### HJB 的策略类与共享神经参数族

动态规划的全局 supremum 通常要求准许策略可按状态、历史和停止时刻拼接，并满足相同信息与可积性条件。一个固定容量、共享有限参数的神经政策族一般不在这种拼接下封闭。因此，对同一执行问题，神经族最优 V_net≤V；Markov 形式、局部控制解或光滑 HJB 本身不能证明实际网络已达到全策略最优。训练完成度应以同一固定问题的可执行比较和误差条件判断。

### 单一奖励与条件生成分布

固定有限硬输出分数时，最大化 CE(q) 等于最小化线性风险矩 sum(q_j exp(−ηG_j))，会把质量集中到最高 G 的支持上。这有利于选择高分输出，但不自动学习完整条件数据分布或保持多样性。KL/prior 约束、likelihood 或 flow matching 的生成学习、固定语义与跨模态奖励分别承担分布覆盖、生成能力和效用优化的职责。NDU 可以组织整体目标，具体训练仍需为这些职责给出数据、损失或约束；权重规模和一次奖励提升不替代它们。

若希望保持全局NDU作为唯一首要目标，可以把生成学习写成明确约束，而不是让各cell各自优化不相干的分数。例如先固定任务分布与跨任务聚合器 \(\mathfrak C_J\)，再求

\[
\max_{\phi,\theta,\pi}\;\mathfrak C_J\!\left(Y_0^{\phi,\theta,\pi}(x)\right)
\quad\text{s.t.}\quad
\mathbb E_{\mathcal D}\mathcal L_{\rm gen}(\phi,\theta)\leq\varepsilon_g,
\quad a_t\in\mathcal A(X_t),
\quad D(X_\tau)\in\mathcal O_J.
\]

这里生成约束可选择已定义的likelihood、flow-matching或重建误差，\(\mathcal O_J\)规定任务必须交付的格式和模态。跨任务聚合器、阈值和约束同样属于固定合同。拉格朗日乘子／增广目标可作为具体训练算法，但在神经参数的非凸问题上不能未经条件验证就宣称强对偶或已全局求解。这是下一训练版本的数学接口；当前两次实际更新仍遵守各自原来冻结的目标。

### 固定 driver 参数仍需防止表征改变评分含义

存在一个简单的良定反例：S0=E_phi(x)=c∈[−1,1]、dS=0，decoder 永远输出相同 y0，终端 G(y0)=g；固定 driver f(S,Y,Z)=S。则 BSDE 的唯一解满足 Y0=g+cT。优化 encoder 可以仅把 c 推向1，提高内部 NDU，外部输出却完全不变。这里 driver 权重从未更新，所以只冻结评分网络参数不足以固定其语义。

解冻 encoder 或共享骨干前，应把 running utility、状态依赖偏好与风险系数绑定到可独立验证的观察和固定解释，或规定表征变换下的效用不变性。若把内部坐标 S 改为 T(S)，对应依赖该坐标的效用解释也必须一致变换，不能让重新编码本身产生奖励。一个较容易控制的起点是固定外部 terminal／成本、固定风险和折扣系数，以及与实际创新信息一致的 driver；训练出的 critic 负责估计该问题的价值。

当前实验单独计算真正硬输出外部 CE，并没有用内部 NDU 单独宣布采用；N7 也固定外部 CE 为共同主指标。未来完整 encoder／骨干更新必须保留这条独立评价，并补上表示与评分语义的约束。HIA 的内存和数值检查可以核验实现身份，不能自行证明内部奖励具有正确的外部含义。

## 10. 两原子 NDU 的全实轴收缩与时间步一致性

对固定正权重 w_-+w_+=1、实际增量差 d≠0、h>0、ρ>0、κ≥0、A≥0，令 m=w_-v_-+w_+v_+、z=(v_+−v_-)/d，定义 C_h(v)=y 为下式的唯一实根：

\[
(1+h\rho)y+h\kappa y^3=m-hA\tanh^2 z.
\]

左边严格递增且覆盖实轴，故根对任意实数 continuation 存在且唯一。利用 sup_z|2tanh(z)sech²(z)|=4/(3√3)，下列完全显式条件保证两个输入方向在全实轴上严格单调：

\[
16(hA)^2<27\min(w_-,w_+)^2d^2.
\]

两偏导之和为 1/(1+hρ+3hκy²)，于是同 law、同系数下得到 sup 范数收缩常数至多 1/(1+hρ)。理想两原子 Brownian 增量满足 d²=h/[p(1−p)]；在 p∈[1/16,15/16]、A≤1/4 时，全部 0<h<9/5 满足上述条件，h=1 的平方量差至少为4/5。实际 binary64 权重和增量必须先按原字值独立核验，当前 native continuation box 与 ABI 保持其原有定义。

若 v_±=V(t+h,x+bh+σx_±)，V 具有局部有界的 C^{2,4} 导数，标量 Brownian、局部固定系数下的残差为

\[
\frac{C_h(v)-V}{h}
=V_t+bV_x+\tfrac12\sigma^2V_{xx}
-\rho V-\kappa V^3-A\tanh^2(\sigma V_x)+O(\sqrt h).
\]

这给出与相应 BSDE／PDE 的局部一致性，并明确 running utility 和费用必须按 h 缩放；一次启动费则属于另外的停止或 impulse 决策。全局 PDE 收敛还需要比较原理、状态近似和稳定性等条件。完整证明及独立根审：[全实轴界与生成时钟一致性](../c0_time_consistency_20261227_9325/THEORY_ZH.md)、[ROOT_REVIEW.json](../c0_time_consistency_20261227_9325/ROOT_REVIEW.json)。

随后已从真实联合实验的完整封闭原档，独立配对64个scalar entries并恢复32个C0条件律；4种固定算子全部满足上述精确有理条件，最小平方差约25.8473481，最大收缩上界为精确分数9007199254740992/9810854892000571。根还从所有保存binary64字逐项重算条件和汇总。这是字值实数参考条件的实际核验，原native浮点程序与ABI不变。来源：[全部32律、原读回和根复核](../c0_actual_law_readback_20261227_9325/README_ZH.md)。

同时，单调收缩并不推出全局凹性。对称continuation (-a,a) 下，饱和项给出非恒定、下有界的曲线，排除其全轴凹性；当κ>0时，负对角线 v_-=v_+=c<0 上的二阶导数严格为正，因而包含该区间的旧box也不能整体凹。Merton型二次配置仍须自己的严格凹条件。完整推导见[非凹性补充](../c0_actual_law_readback_20261227_9325/NONCONCAVITY_ZH.md)。
## 11. 固定行动菜单不是资产持仓组合

实际N7目前把五种行动按概率选择，其中一项为Stop，另外四项分别细化一种模态。给定状态和冻结的条件行动净值分布，定义

\[
a_j=-\eta^{-1}\log E[e^{-\eta N_j}],\qquad
CE(\pi)=-\eta^{-1}\log\sum_j\pi_j e^{-\eta a_j}.
\]

对任意规范化 \(\pi\)，各 \(e^{-\eta a_j}\) 不小于 \(e^{-\eta\max a}\)，故 \(CE(\pi)\leq\max_j a_j\)。选择一个最大行动可取等；若给非最大行动正概率则严格小于。内部NDU在这个固定节点上也有相同形式，不过其行动值由递归C0给出。加入熵、KL或探索约束后，内点最优对应的是另一个明确的目标。

这解释为什么当前随机选择菜单不会凭自身产生经典持仓组合的分散化增益。原设想中共同交付多个模态、分配并发生成速率、利用条件相关性和互补质量，需要第1—8节的受控共同状态、资源约束和联合终端。不能把行动概率直接等同于资产持仓比例。

本轮保存表显示七行的NDU行动值都以Stop为最高，但实际归一化保留log权重的Stop仅约0.3200—0.32294。因此当前策略相对允许任意概率的固定菜单尚有优化差距。这个比较固定生成器、状态、费用和菜单；它没有证明共享神经参数族包含确定性边界策略，也不把改变共享参数后的新动力学当成同一个菜单。

### 生成时间偏好和外部质量为何可能排序不同

对本轮h=1的规范化字值实数参考，付费C0值y满足

\[
(1+\rho)y+\kappa y^3=E[g_m]-c_{terminal}-A\tanh^2z.
\]

付费行动值是 \(y-c_{current}-c_{root}\)，Stop是 \(g_{Stop}-c_{static15}\)；共同critic费用在差中消去。因此

\[
\Delta a^{NDU}=E[g_m]-g_{Stop}-\Delta c
-\rho y-\kappa y^3-A\tanh^2z,
\quad\Delta c=c_{terminal}+c_{current}+c_{root}-c_{static15}.
\]

条件external行动差为 \(CE(g_m)-g_{Stop}-\Delta c\)。P17_01文字细化的两种sign给相同gross，故z=0且CE与均值相等；它的external净增益约+0.03310345，而保存NDU行动差约−0.03996595。折扣／三次项足以解释这一排序差，不能直接称为执行错误。

后续训练需先选择希望实现的偏好：若用户确实需要生成时间折扣，就把时钟、折扣和实测费用与对照统一，并同时报告质量与资源；若共同验收目标是external CE，则需在新版本中明确它与训练NDU的关系。已冻结N7的系数和费用保持原定义。本轮内部目标可优化性与外部质量对齐是两个问题，应分别检验。完整原件和上述恒等式来源：[独立数值复核及菜单分析](../n7_joint_direct_numeric_readback_20261227_9325/README_ZH.md)。

