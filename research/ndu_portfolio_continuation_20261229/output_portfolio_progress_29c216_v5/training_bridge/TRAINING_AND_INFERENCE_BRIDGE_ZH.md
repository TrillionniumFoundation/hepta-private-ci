# 从连续份额求解到 Hepta 的训练与推理

## 1. 模型对象与已完成的实现

研究目标是将输入编码成生成过程的初态，然后在整个生成过程中选择计算份额、停止和重置，使起点的递归 NDU 最大。固定四通道严格凹分配器已经完成两次独立实际：五组输入均达到原目标 gap≤10^-12；有相关风险、非零风险偏移的案例给出非均分解。这一实现适合成为满足下述结构的 Hamiltonian 内层。

本附文继续给出从内层到外层的具体数学接口。第2节是建模选择；第3—6节是列明条件下的推导；第7节是需要实现和评估的训练安排。它们不把五例固定输入提升成全模态大模型的实验结果。对应源和 actual 身份为70c41a4b…与18c530f2…，完整结果在同批scalar原件中。

Merton 的连续时间组合控制提供动态资源暴露的思路；Duffie–Epstein 的递归效用提供时间一致的价值递推基础。可微凸优化层和神经 BSDE 求解分别提供“优化算子接入网络”及“学习高维价值函数”的既有路线。这里进一步采用 Hepta 的生成状态、资源状态和已实现的风险算子，具体接口由下文定义。[1–4]

## 2. encoder 初态、真实生成状态与全局效用

令输入为 \(x=(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video})\)，存在性掩码为m。定义
\[
c=E_\theta(x,m),\qquad
X_0=I_\theta(c,\xi),\qquad B_0=b_{\rm request}.
\]

X同时保存各输出分支的生成状态、跨模态共享上下文、已提交输出、时间和必要历史。若该表示不足以预测后续条件律，应扩展记忆或使用belief状态；把一段历史压成向量本身不证明Markov性质。风险分配器里的代码字段z0表示风险载荷偏移，和这里encoder产生的X0是不同对象。

推理控制 \(a_t\in K(t,X_t,B_t)\) 实际改变生成过程：
\[
dX_t=b_\theta(t,X_t,a_t,c)dt+
\sigma_\theta(t,X_t,a_t,c)dW_t,\qquad
dB_t=-k(t,X_t,a_t)dt.
\]

后续价值函数使用增广状态 \(S=(X,B)\)，增广漂移和扩散为
\(\widetilde b=(b,-k)\)、\(\widetilde\sigma=(\sigma,0)\)。
因此预算的影子价值通过 \(-k\,\partial_Bv\) 进入控制目标；它和ℓ中的直接计算费用是两项不同作用。

每个份额必须对应可观测执行，如某个branch的向量场推进、允许的采样步或计算量。输出为 \(y_m=D_{\theta,m}(X_\tau,c)\)，其中τ由有界停止规则决定。不同模态的原始字节、token或像素不能直接按a做算术混合；a配置生成过程，decoder输出各自合法格式。

一个可先实现的递归效用为
\[
Y_t=g(X_T,c)+\int_t^T
\{\ell(s,X_s,a_s)-\rho Y_s
-\beta(\sqrt{1+\|Z_s\|^2}-1)\}\,ds
-\int_t^T Z_s\,dW_s.
\tag{1}
\]

此处ρ、β≥0，T有限。g评估整个输出组合的任务完成、跨模态一致性及硬约束；ℓ包含明确的计算成本。固定ρ、β时，driver对y、z全局Lipschitz。神经化driver可以进一步扩展，但应保持所需单调性、增长和Lipschitz界。训练效用参数时还须有独立偏好/任务标签和固定量纲；让同一优化器自由扩大自己的奖励尺度会使问题失去识别性。

已有离散实验的负终值与γ<1可能产生等待偏好。新任务应在注册目标中明确物理时间、计算步数、终值零点和费用。策略决定停止时刻或折扣步数时，仅把g加常数通常不能保证原策略排序；需要核对相应的过程效用补偿。本节固定T、固定ρ的driver(1)则有明确例外：g加C使每个策略的起点效用共同增加 \(C e^{-\rho(T-t)}\)，所以排序保持。有限fuel版本可直接采用γ=1并用显式费用和截止时间表达延迟。

在连续、无Stop/Reset边界的光滑区间，(1)的HJB为
\[
v_t+\sup_{a\in K}\{\ell+\widetilde b^T\nabla_S v+
\tfrac12\operatorname{tr}(\widetilde\sigma\widetilde\sigma^TD_S^2v)
-\rho v-\beta(\sqrt{1+\|\widetilde\sigma^T\nabla_S v\|^2}-1)\}=0,
\quad v(T)=g.
\tag{2}
\]

有Stop/Reset时应接停止/干预算子和资源变化，形成相应QVI。已存在的有限fuel图可作为完整离散实现；不能把(2)单独当成已覆盖重置和自由边界。跳跃输出还须保留联合跳跃律；Brownian近似须另满足已研究的极限条件。

## 3. 内层严格凹目标怎样从Hamiltonian得到

本节起用b、σ简记上节的增广漂移、扩散。在固定(t,S,c)及固定critic jet \(p=\nabla_S v,H=D_S^2v=H^T\) 处，设
\[
b=b_0+\sum_i a_i b_i,\quad
\sigma=\sigma_0+\sum_i a_i\sigma_i,\quad
\ell=\ell_0+\ell_1^Ta-\tfrac12a^TCa.
\]

展开(2)中依赖a的部分，得到
\[
F(a)=r^Ta-\tfrac12a^TRa
-\beta(\sqrt{1+\|\zeta_0+La\|^2}-1),
\tag{3}
\]
\[
r_i=(\ell_1)_i+b_i^Tp+
\operatorname{tr}(\sigma_i\sigma_0^TH),\quad
D_{ij}=\operatorname{tr}(\sigma_i\sigma_j^TH),\quad
R=C-D,\quad
\zeta_0=\sigma_0^Tp,\quad L_{\cdot i}=\sigma_i^Tp.
\tag{4}
\]

这要求预算消耗k也具有相应仿射形式 \(k=k_0+\sum_i a_i k_i\)；增广b_i的预算分量为−k_i，所以r_i明确包含 \(-k_i\,\partial_Bv\)。如果k对a非仿射，应保留其完整Hamiltonian项，或另给局部替代误差εS，不能只在ℓ中计费后删掉预算漂移。

证明：扩散项的常数部分与a无关；两个交叉项因H对称而合并为(4)中的线性项；二次项为aᵀDa/2。风险项的载荷按σ的仿射式展开即得。

这一接线明确了r、R、L的含义：它们来自同一个生成模型和critic，而不是任意四个模态分数。若H≼0且C≽ηI>0，则对任意u，
\[
u^TDu=\operatorname{tr}\{(\sum_i u_i\sigma_i)
(\sum_i u_i\sigma_i)^TH\}\le0,
\]
所以R≽ηI。一般critic不保证H≼0，必须实际检查R的下界。为了取得正定性而加入二次计算成本，会改变原目标；应先注册这一成本。若(3)只是局部替代模型，必须保留它与真实Hamiltonian的误差εS。

对任意可行紧凸K，R≽ηI、β≥0使F为η强凹，最大值取得且完整份额唯一。现有程序进一步要求R正对角、K为裸单纯形。附加预算、上限、缺失模态掩码和sum a≤1等条件属于一般多面体扩展；不能交给旧十五支持实现后忽略约束。

## 4. 固定活动面上的隐式导数

本节K固定、参数只进入(r,R,L,ζ0,β)。先写裸单纯形；一般固定独立活跃约束把下面的1换成相应约束矩阵。假设原目标最优解a*的支持S严格正，所有不在S的坐标都有严格互补间隔。这样在足够小的参数邻域内活动面不变。令
\[
z=\zeta_0+La^*,\quad s=\sqrt{1+\|z\|^2},
\quad K_z=I/s-zz^T/s^3,
\]
\[
\mathcal H=R+\beta L^TK_zL\succeq\eta I.
\tag{5}
\]

Kz正定：对任意u，\(u^TK_zu=(s^2\|u\|^2-(z^Tu)^2)/s^3\ge\|u\|^2/s^3\)。式(5)因此是−D²F。最优条件为 \(g_S=\lambda 1,\ g=\nabla_aF\)。对任意参数方向δ，定义保持a不变的梯度变化
\[
c=\delta r-(\delta R)a^*-(\delta\beta)L^Tz/s
-\beta(\delta L)^Tz/s
-\beta L^TK_z\{\delta\zeta_0+(\delta L)a^*\}.
\tag{6}
\]

微分KKT得到
\[
\begin{bmatrix}\mathcal H_{SS}&1\\1^T&0\end{bmatrix}
\begin{bmatrix}\delta a_S\\\delta\lambda\end{bmatrix}
=\begin{bmatrix}c_S\\0\end{bmatrix},\qquad
\delta a_{S^c}=0.
\tag{7}
\]

该矩阵非奇异：齐次解d满足1ᵀd=0，与第一式内积给dᵀH_SSd=0，故d=0，随后δλ=0。隐函数定理因此给出该邻域的唯一可微解。四通道仅需最多五阶线性系统，反向不必展开64次二分和全部支持枚举。

给定外层标量损失ℒ(a*,θ)，求伴随
\[
\begin{bmatrix}\mathcal H_{SS}&1\\1^T&0\end{bmatrix}
\begin{bmatrix}w\\\nu\end{bmatrix}
=\begin{bmatrix}\nabla_{a_S}\mathcal L\\0\end{bmatrix}.
\]

由对称性，外层方向导数为
\[
\delta\mathcal L=\partial_\theta\mathcal L[\delta\theta]+w^Tc_S.
\tag{8}
\]

这是优化层的隐式VJP；encoder、生成动力学和critic自身的参数导数仍须由其JVP/VJP或已验证的直接参数编辑提供。它不证明所有训练可以取消梯度传播。

### 面切换与近似解

有零乘子的边界不能直接套用固定面Jacobian。一般可用方向导数的临界锥QP；在固定K、光滑参数和强凹条件下，临界锥由可行切锥与g*正交部分组成。裸单纯形中，正乘子的零坐标方向固定为0，零乘子的零坐标方向要求非负；所有方向和为0。方向问题为最小化 dᵀH d/2−cᵀd。实现若未覆盖这一分支，应返回明确的不可用导数状态，不能选择任一面后冒称经典导数。

实际a_hat有gap≤E时，\(\|a_{\rm hat}-a^*\|\le\sqrt{2E/\eta}\)。要批准固定面导数，应把这一位置误差传播到正权重和互补间隔，并同时核平方界与线性求解残差。仅观察某些float权重大于零不够。本附文给公式和准入条件，尚未声称完成此导数实现的实际。

若已经在精确最优活动面上求得近似导数d_hat、λ_hat，满足切向约束，令活动坐标的原式残差
\[
e=c_S-\mathcal H_{SS}d_{\rm hat}-\lambda_{\rm hat}1.
\]

真实d与d_hat之差v和为0；由(7)，\(v^T\mathcal H v=v^Te\)。所以
\[
\|d-d_{\rm hat}\|_2\le\|e\|_2/\eta
\le\|e\|_1/\eta.
\tag{9}
\]

最后一个界可用有理区间而无额外平方根。若H和c只在近似a_hat处计算，还须把a误差造成的H、c误差加入e的包络；不能把(9)直接当成真最优点导数的误差。

## 5. 内层gap如何进入推理性能界

本节仅讨论有限T、无干预边界的(2)，假设受控SDE/BSDE适定、控制集合紧、可测选择存在，β有统一有限上界，候选critic \(\hat v\in C^{1,2}\)及相应Itô积分满足可积性。设终端误差≤εT，且在所有可达状态具有统一Hamiltonian残差
\[
|\,\hat v_t+\sup_a\mathcal H^a(\hat v)\,|\le\epsilon_R(t).
\]

所部署的反馈满足
\[
\sup_a\mathcal H^a(\hat v)-\mathcal H^{\hat a}(\hat v)
\le\epsilon_A(t).
\]

用BSDE比较或对差分driver的线性化，有
\[
|V^*-\hat v|\le D_T\epsilon_T+
\int_t^T D_s\epsilon_R(s)\,ds,
\]
\[
|V^{\hat a}-\hat v|\le D_T\epsilon_T+
\int_t^T D_s\{\epsilon_R(s)+\epsilon_A(s)\}\,ds,
\qquad D_s=e^{-\rho(s-t)}.
\]

相加得到
\[
0\le V^*-V^{\hat a}\le
2D_T\epsilon_T+\int_t^T
D_s\{2\epsilon_R(s)+\epsilon_A(s)\}\,ds.
\tag{10}
\]

证明要点：将\(\hat v(t,S_t)\)代入Itô式，其BSDE driver与(1)差一个已知残差。风险项对Z的梯度范数≤β，差分可表示为有界可预测系数乘ΔZ；有限T的指数鞅条件成立，用对应测度表示和ρ折扣即可界住终值及残差。对任意控制，max残差提供单侧比较；用可测的精确或ε趋零最大化选择补齐另一侧。再对部署反馈使用其残差区间。该证明依赖全域/全可达状态界，有限样本平均残差不能替换它。

若内层只解替代Hamiltonian，统一误差为εS，则真实action gap最多为“求解gap+2εS”；将其作为εA代入(10)。若还有模型律误差，也须另加其传播界。当前五例最优性gap只闭合固定点的内层算术，尚未建立全状态的εR、εT、εS或真实数据的law覆盖。

对有限fuel图，单调且平移等变的条件算子具有sup范数非扩张性。若每一步局部误差由εk界住，终值误差εT，则沿至多N步的递推误差≤εT+Σ εk；折扣时可再按对应权重收紧。Stop/Reset的边界及费用误差必须进入局部误差，不能从连续无边界公式中省略。

## 6. 只优化最优值时的包络梯度

在固定紧凸K和唯一a*条件下，\(W(\theta)=\max_{a\in K}F(a,\theta)\) 的参数梯度为 \(\partial_\theta F(a^*,\theta)\)。这里成立的是固定可行集的包络结论；当预算K依赖θ时还要加入约束乘子项。

若\(\partial_\theta F\)对a为Lθ-Lipschitz，原目标gap≤E给
\[
\|\partial_\theta F(\hat a,\theta)-\nabla_\theta W\|
\le L_\theta\sqrt{2E/\eta}.
\tag{11}
\]

因此只训练这个局部最优值时，可以省去da*/dθ；若训练重建、任务损失或后续状态，外层对a有独立依赖，就必须使用(8)或其它正确的总导数。把包络结论误用于整个生成网络会遗漏状态、条件律和decoder路径。

## 7. 建议直接实现的训练与部署次序

1. 固定任务、终值和费用，冻结自然样本划分与输出格式；由encoder产生初态，所有控制动作进入真实状态转换，保留联合条件律。
2. 学习/校准动力学与价值函数；优先比较同一物理时间与同一费用下的停止、均分、固定模态路由和动态路由。每个阶段报告原任务质量和成本，不只报告NDU。
3. 由同一个critic jet和动力学生成(4)，检查内层结构与可行K。严格凹时用标量乘子和完整KKT；其它情形进入已注册的可信优化分支。
4. 用(7)—(9)连接分配器导数；对encoder/forward law保留总导数。将有理参考、f64和将来的HIA实现对照同一输入及同一语义。
5. 外层更新后，从新参数真正重建生成过程与law。用共同输入分布、共同目标和独立评估包络接受更新；不能仅凭旧参数的梯度符号声明改善。
6. 固定评价分布μ时，若新旧候选的值包络分别为[Lnew,Unew]、[Lold,Uold]，额外真实模型误差分别由Enew、Eold界住，充分接受条件是Lnew−Enew>Uold+Eold。未建立真实模型误差时，只能报告固定参考模型内的改善。

正在实现的12候选坐标消费者落实第5步中的“登记候选选择和参数state变更”；它读取已存在的完整前向原件，选择本身不是新前向。下一段执行必须由该state驱动新forward，并保存新的law与预算轨迹。现Q4固定γ=4/5的参考结果仍保留，γ=1或其它语义修正版必须新建输入身份。

## 8. HIA的具体用途

HIA适合实现状态和预算更新、联合law算子、固定维数KKT、风险平方界和隐式VJP等反复调用的基础核。对四通道分配器，最重的数学内层是小矩阵、支持/活跃基枚举和标量搜索，适合明确ABI、内存所有权和资源边界。

首批接口应分别输出份额/可行性、原目标gap、数值状态、完整参数版本和必要反向信息；停止或重置不得绕过费用与fuel。native性能应和同语义Rust/C++或reference对照，并保存误差。已有HIA整数Core和部分SSE2原语不自动提供向外除法、平方根、完整JVP/VJP或GPU资格。语言选择不能替代效用识别、law校准或critic误差证明。

## 参考文献及其使用范围

[1] Robert C. Merton. Optimum Consumption and Portfolio Rules in a Continuous-Time Model. Journal of Economic Theory 3(4), 373–413, 1971. https://doi.org/10.1016/0022-0531(71)90038-X 。作为动态组合控制背景；不是此输出系统的实验依据。

[2] Darrell Duffie and Larry G. Epstein. Stochastic Differential Utility. Econometrica 60(2), 353–394, 1992. https://people.bu.edu/lepstein/files-research/SDU1992.pdf 。递归效用及广义Bellman背景；本文使用的具体sqrt driver和工程接口单独列出。

[3] Akshay Agrawal et al. Differentiable Convex Optimization Layers. NeurIPS 2019. https://proceedings.neurips.cc/paper/2019/hash/9ce3c52fc54362e22053399d3181c638-Abstract.html 。说明优化层可连接端到端导数；(5)—(11)按本目标单独推导。

[4] Jiequn Han, Arnulf Jentzen and Weinan E. Solving High-Dimensional Partial Differential Equations Using Deep Learning. PNAS 115(34), 8505–8510, 2018. https://pmc.ncbi.nlm.nih.gov/articles/PMC6112690/ 。作为神经BSDE数值路线背景；不据其样例声称本项目已有高维生成性能。
