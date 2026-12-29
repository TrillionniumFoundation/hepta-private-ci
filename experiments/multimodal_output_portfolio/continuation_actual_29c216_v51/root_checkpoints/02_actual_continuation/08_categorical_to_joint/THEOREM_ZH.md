# 从类别抽样到真正联合输出配置：当前源码能支持的命题

## 0. 本稿的对象与结论

当前 max2 延续源码确实把 full400、四组 raw/output、实际 cache、已付费用和剩余资源传到下一次决策。它每一步仍只选择一个模态，再选择一个事件；这是一条带预算的随机控制轨迹，不是一次同时持有四个模态的连续资源配置。该 lazy 源本身没有计算 NDU、C0 或质量，也没有训练和外部 owner commit。这里把两者之间的数学与计算缺口逐一写出。[S1–S5]

主要结论是：固定行动回报时，归一化 entropic CE 的自由概率优化有纯策略最优解；真正的内部配置必须来自联合可控动态的曲率、收益互补、风险协方差或额外约束。局部凹二次 Hamiltonian 可以用有限 KKT 证书判定其配置最优，但这个证书不认证模型、critic、费用或全局动态最优。本包的唯一新 Python 模块只检查该有限代数证书，作者未执行它。

本文所有代码事实的逐字来源、大小、SHA256 与读取范围见 `SOURCE_SCOPE.json`；[S1] 等标号对应其中条目。现有 max2、三臂、FULL94、iterative-J、sampler 和各实际结果均不修改。本稿不预填 max2 或 iterative-J 的实际结果。

## 1. 类别彩票的精确边界

设当前可见状态和完整预算固定，有限合法行动集合为 \(\mathcal A\)，每个行动的全部延续、风险和按原位置扣费已汇成固定 \(Q_a\)。对 \(\eta>0\) 定义

\[
\mathcal E_\eta(\pi,Q)=-\eta^{-1}\log\sum_a\pi_a e^{-\eta Q_a},\qquad \pi\in\Delta(\mathcal A). \tag{1}
\]

**命题 1。** \(\max_\pi\mathcal E_\eta(\pi,Q)=\max_a Q_a\)。等号当且仅当 \(\pi\) 的支持包含在最大值行动集合中。

证明：令 \(M=\max Q_a\)，各 \(e^{-\eta Q_a}\ge e^{-\eta M}\)，故其概率加权平均也不小于后者。\(-\log/\eta\) 反向单调，给出上界；正权项中只要有 \(Q_a<M\) 即严格不等。最大行动上的任一分布达到上界。证毕。

这里的纯策略结论不要求 \(Q\) 线性、无风险或无 C0；它要求比较时 \(Q\) 固定，且 \(\pi\) 本身不改变这些行动回报或新增收费。共同的决策后固定费不改变结论。固定输出条件下，即使每个行动内部有真实事件风险，选择行动的随机化也不会自动产生分散化收益。

有限 logit/行内比例约束、共享神经参数、熵奖励、全局质量下限或跨状态预算约束可以排除纯分布或耦合各行，从而产生非纯最优解。这是明确约束下的最优，不是 (1) 自发产生的 Merton 效应。有限温度 softmax 通常严格正，可能只逼近自由纯策略最优；不能据此反推该 softmax 在其参数族中已全局最优。[S6]

实际 GC 的 J 行动层与 context 层调用 `normalized=False`，四 H 列调用 `normalized=True`。[S7–S8] 对任意有限保存 log 词 \(\ell_a\)，精确实数定义满足

\[
\mathcal E_{\rm raw}(\ell,Q)=\mathcal E_\eta(\pi(\ell),Q)-\eta^{-1}\log M(\ell),\quad
M=\sum_a e^{\ell_a},\quad\pi_a=e^{\ell_a}/M. \tag{2}
\]

因此 (1) 可直接用于归一化定义，或总质量固定的 raw 定义。若保存的机器 log 词造成 \(M\) 随参数变化，不能遗漏 mass 项，也不能把新归一采样律说成旧 raw J 的同一 IEEE 标量。概率抽样、精确实数函数、实际保存 F64 目标必须分别绑定。四 H 下限是可选规范目标，不是“全局 NDU”一词所蕴含的必需条件。

## 2. 当前 max2 究竟实现了什么

当前状态快照为 \(P_k=(S_k,R_k,O_k,C_k)\)，其中 \(S_k\) 是 full400，\(R_k,O_k\) 为四模态 raw/output，\(C_k\) 是该实际 physical state 的 composed cache。encoded 输入和各 owner 身份另行固定；深度、实际完成预算和前驱 ACK 也入快照。[S1–S3]

每步顺序为：当前 cache/预算构造 22 维 critic → 五行动 soft policy → 一个行动 → 若 paid，用当前 cache 的 actor/kernel 先给事件概率 → 一个事件 → 从当前 \(S_k\) 出发的 drive/16 ticks/cache → 一个 active 模态的 raw flow → 完整 successor。第二步不会退回初始 root.state。最多两次 paid，paid2 后为硬 horizon，没有第三次虚构 Stop。[S1–S3]

critic 特征是当前 cache 的 16 维 readout、4 个 missing descriptor、2 个实际资源余额；源码明确不证明这 22 维是 full-state 充分统计，也不提供 uniform value error。原 owner 的有界 sigmoid 预测不等于真实行动 Q；共享表示还可能把需要不同行动的状态合并。[S2,S6]

paid flow 的内部参数满足

\[
\alpha_m=1-e^{-g_m\tau},\quad R'_m=R_m+\alpha_m(\widehat R_m-R_m). \tag{3}
\]

数值模态对新 raw 做 tanh，文本没有新增 tanh；inactive raw/output 是原父对象的独立两类 carry。一次 whole candidate 的实际计算不会因为 \(g_m\) 小而按比例缩减。[S9–S10] 这个 \(g_m\) 是 flow/gain 控制，不是已校准的算力 rate。

当前每步只用一个 bit 的 mask。既有 `ActiveStep` 虽可处理多个 active bit，但其候选都从同一 composed cache 生成，physical state 原样 carry；它不是四个 physical_child 的联合漂移、共同噪声或资源调度实现。[S9]

费用必须保留三个账本。设 \(N\in\{0,1,2\}\) 是实际 paid 数，\(D\) 为实际 critic 数，合法路径的 \((N,D)\) 为 \((0,1),(1,2),(2,2)\)。源码的规范现金总额为

\[
G+D P+\mathbf1_{N>0}P+\sum_{j=1}^{N}(R_{m_j}+P)+E. \tag{4}
\]

\(G\) 是 common static 去掉最后 emit，\(P=1/2000\)，\(R_m\) 为原 current/refinement 费，\(E\) 为最后一次 emit。dynamic entry 仅首次 paid，whole flow 每次完整收费，公共准备/最终 emit 各一次。真正 Recorder 工作和 sampler/I/O 额外工作另记；h=1 参考钟与 actor clock 也不是墙时或预算计量。费用不是硬件实测价格，旧 emit/refine F64 乘法词仍按其精确 Fraction 保存。[S4–S5,S15]

所以当前源码闭合的是有限真实 continuation/预算路径。它没有把部署路径回报算为 NDU，也没有证明该 critic 的控制最优性。不能把“路径可执行”直接升级为“当前随机策略最大化全局递归效用”。

## 3. 真正联合控制的状态与 DPP 前提

令 \(X\) 包含预测未来所需的 physical/raw/output/cache、可见输入、必要的 posterior/history；\(b\) 是现金及计算资源剩余额度向量。已付不可退费用若影响后续定价，也必须由状态或一个显式 paid 标志决定。时间、强制 horizon 和 reset 状态单列。cache 若是确定函数，数学上可冗余，执行上仍须维护其来源一致性。

encoder \(E_W(o)\) 仅给初态 \(X_0\)。要在该状态上使用 Bellman 原理，需条件转移、终端效用、费用、未来合法控制集合都只依当前状态与控制；部分可观测时要包含充分 belief，或明确使用带误差的近似状态。较高维 embedding 本身不证明充分性。

对固定外部效用定义 \(\nu\)，允许 \(\rho,\kappa,A,\eta\) 是已校准的状态函数；若其输入是可训练内部表示而其外部含义未固定，改变 W 可能改变偏好测量。此时 J 增益不能自动解释为外部质量或偏好校准成功。本文的 DPP/策略改进命题固定整个评价规则；它们不靠联合训练 utility 参数提高自身分数。

合法控制 \(r\in K(t,x,b)\) 在抽噪声前选择。\(K\) 保留最终 codec/Stop 的资源预留，禁止花光预算后免费终止。离散 mask 与连续 active gain 是两层控制；mask 改变、固定启动费、跳变或 first passage 不能被当成同一光滑参数的普通导数。

**命题 2（有限预算策略改进，条件性）。** 若每个节点的 continuation 算子在共同不变值域上单调，策略类允许按当前充分状态独立选择合法行动，且固定转移、费用、外部效用及终端条件，则 \(T^{\pi'}V^{\pi}\ge V^{\pi}\) 在所有剩余层数/可达状态成立时，有 \(V^{\pi'}\ge V^{\pi}\)。

证明：最后层同终端条件。假设下一层新值不小于旧值，由 continuation 单调性，\(T^{\pi'}V^{\pi'}\ge T^{\pi'}V^\pi\ge V^\pi\)。对有限剩余层数归纳即可。比较时 Stop、cash 和资源可行性使用同一个完整算子。

当前 C0 确有条件正性门：标准化 Bernoulli 的 `ContinuationBox.check` 用精确 Fraction 检查 \(1-2A\,\mathrm{width}>0\)；更一般固定两原子增量可用 `min(weight)*span²−2A*width>0` 的全盒充分条件。native PB 也拒绝非正 child/bar。这些事实不能外推为任意新联合噪声/新参数域的单调性，也不能单凭正性门推值域不变。[S11–S13]

共享神经 \(\theta\) 通常不能逐状态独立实现 \(\pi'\)，训练后两个输入的端点也不能验证全域前提。更新 W 还改变初态和后续生成，不能原样套用固定转移的策略改进命题。当前最多两次 proposal 的真实 J 接受，仅保证其固定输入、固定规则、完整新图上的有限保存值序列不下降；它不认证 Bellman 最优或外部采用。[S14]

**信息限制的严格例子（非当前数据实测）。** 两状态具有完全相同的 actor 输入、owner、allowed 集合和 inverse temperature；只有两个可选行动，固定 Q 分别为 (1,0) 与 (0,1)。任何同信息策略都必须在两状态使用同一个 p。至少一个状态给其最优行动的概率不超过 1/2，所以该状态相对充分信息纯策略的 CE 遗憾至少为
\(1+\eta^{-1}\log[(1+e^{-\eta})/2]>0\)。p=1/2 达到这个 minimax 下界。这种非纯策略源自信息限制与跨状态折中，不是同时输出的协方差分散化。

一般多行动情形需要两状态的最优行动集合不相交；仅有某两行动排序翻转不够，因为可能存在共同的第三个最优行动。当前 22 维特征并未证明这种实际 alias 一定发生，但也没有排除它。改进局部 KKT 或 shared-W 的两点 J，不能独自消除这个状态充分性条件。

## 4. 符号一致的联合 NDU–HJB/BSDE

以下是待实现新模型的条件式，不是现有 h=1、16 ticks 图已证明的连续极限。采用有限活动、未补偿的跳测度；给定可预测控制 \(r_t\)，令

\[
dX_t=\beta(t,X_t,b_t,r_t)dt+\Sigma(t,X_t,b_t,r_t)dW_t+
\int[\mathcal R(t,X_{t-},b_{t-},r_t,z)-X_{t-}]N(dt,dz),
\quad db_t=-c_{\rm res}(t,X_t,b_t,r_t)dt-\int k_{\rm res}(t,X_{t-},b_{t-},r_t,z)N(dt,dz). \tag{5}
\]

条件跳强度为 \(\lambda_r(t,x,b,dz)dt\)，其中 reset 和资源扣减必须落在可行域。若无限活动，须另外规定截断/补偿与可积性，本稿不替它补一个未声明公式。对光滑 V，

\[
\mathcal L^rV=\beta\cdot\nabla_xV-c_{\rm res}\cdot\nabla_bV+
\tfrac12\operatorname{tr}(\Sigma\Sigma^\top D^2_{xx}V)
+\int[V(t,\mathcal R,b-k_{\rm res})-V(t,x,b)]\lambda_r(dz). \tag{6}
\]

在任意允许的停止时刻 \(\tau\le T\)，终端为 \(G(X_\tau,b_\tau)\)。递归效用采用

\[
dY_t=-f(t,X_t,b_t,Y_t,Z_t,U_t,r_t)dt+Z_t^\top dW_t+\int U_t(z)\,\widetilde N(dt,dz),\quad Y_\tau=G(X_\tau,b_\tau). \tag{7}
\]

其中 \(Z=\Sigma^\top\nabla_xV\)、\(U(z)=V(t,\mathcal R,b-k_{\rm res})-V(t,x,b)\)。由 Itô 公式比较 drift，延续区为 \(V_t+\sup_r\{\mathcal L^rV+f(t,x,b,V,Z,U,r)\}=0\)。允许主动 Stop 时，

\[
\max\{G-V,\;V_t+\sup_{r\in K(t,x,b)}[\mathcal L^rV+f(t,x,b,V,Z,U,r)]\}=0,\qquad V(T)=G. \tag{8}
\]

这是最大化问题：\(V\ge G\)；停止区继续的 Hamiltonian 不正，延续区等于零。若还有可选择的瞬时 intervention，另加 \(\mathcal MV-V\) 项；\(\mathcal M\) 必须声明 reset、预算扣减及效用费的位置，并排除免费无限循环。固定 first-passage reset 则是边界条件，不应无条件写成可选 intervention。

BSDE 适定、比较与可测控制选择仍是前提。对含 U 的非线性 f，不能仅凭对 y 的 Lipschitz 常数声称比较；例如可要求可用线性化跳系数有下界严格大于 \(-1\)、适当有界/可积，且 Brownian 线性化允许相应测度变换。有限预算不自动消除这些连续模型前提。本文不声称现有代码提供了这些存在性或正则性证书。

### 4.1 原隐式费位置的相容极限

设新的、明确有 h 缩放的一步规则为

\[
F_h(Y_h+h c_{\rm cash})=\mathbb E[V(t+h,X_{t+h},b_{t+h})]+h\ell_{\rm step}-hA\mathcal R_Z(Z),
\quad F_h(y)=(1+h\rho)y+h\kappa y^3. \tag{9}
\]

若局部一致展开成立，则其生成元为

\[
f=\ell_{\rm cont}-\rho y-\kappa y^3-A\mathcal R_Z(z),\qquad
\ell_{\rm cont}=\ell_{\rm step}-c_{\rm cash}. \tag{10}
\]

证明：左侧为 \(Y_h+h(c_{\rm cash}+\rho Y_h+\kappa Y_h^3)+O(h^2)\)，右侧展开为 \(V+h(V_t+\mathcal L^rV+\ell_{\rm step}-A\mathcal R_Z)+o(h)\)，移项即 (10)。因此不可先用 net \(\ell\) 再重复外扣现金。有限 h 的“inverse 外扣费”与“把费塞进 inverse”不等价。

资源扣减 \(-c_{\rm res}\nabla_bV\) 与现金效用 \(-c_{\rm cash}\) 可以同时出现：前者限制未来可行集，后者是用户目标中的实际损失；若用户只把预算作硬约束，则应设后者为零，不凭类比多扣一次。跳变费同理必须由新 profile 明确放在跳后值、running generator 或 intervention 中的一处效用位置。

原 native 的增量是 h=1 的参考钟词，回归实际 covariance 并未被强制设为 1。[S12] 若要得到 Brownian 的 \(Z\)，新的回归应对 \(\Delta W_h=\sqrt h\,\xi\) 建模，使 \(\operatorname{Cov}(V_{t+h},\Delta W_h)/h\to\Sigma^\top\nabla V\)。若仍对单位 \(\xi\) 回归，斜率通常是 \(O(\sqrt h)\)；直接保留 (9) 的 \(hA\mathcal R_Z\) 会得到不同极限。16 个 QVI tick、actor 的参考 clock、h=1 duration 不能代替这个缩放证明。

固定整块启动费也不是 \(O(h)\)。把同一非零费在每个趋零时间步收费可能使总费发散；它应进入有限步/半 Markov 模型或有明确调用强度的 impulse 项，除非实际重新定义了费率模型。当前冻结收费不作任何这样的替换。

若另外以局部归一 entropic CE 评价连续 Brownian 不确定性，其适当展开可产生 \(-\eta\|Z\|^2/2\)。这与当前 \(-A\tanh^2 Z\) 不是同一风险参数，不能未经定义把二者自动叠加或相互替换。

## 5. 内部配置何时成立：局部 Hamiltonian 的可核条件

在固定 \((t,x,b,V,\nabla V,D^2V)\) 处，假设一个已明确的固定 mask 上 Hamiltonian 恰是，或被明确声明为近似，

\[
H(r)=h_0+g^\top r-\tfrac12r^\top M r,\qquad l\le r\le u,\quad c^\top r\le B,\quad c_i>0. \tag{11}
\]

若 \(M\succeq0\)，目标凹，紧非空可行集上有最大值。若 M 在所有可行差方向上正定，则最大值唯一。若只知一个点的 Hessian，而真实 H 不是该二次式，不能把此证书称为整个 H 的最优；需另有全段余项界或真实端点验收。

**命题 3（充分 KKT 证书）。** 给出可行 \(r^*\) 和非负 \(\lambda,\mu_i,\nu_i\)，满足

\[
g-Mr^*-\lambda c+\mu-\nu=0,\quad
\lambda(B-c^\top r^*)=0,\quad \mu_i(r_i^*-l_i)=0,\quad \nu_i(u_i-r_i^*)=0. \tag{12}
\]

则 \(r^*\) 为 (11) 的全局最大值。证明：任意可行 r，梯度内积
\(\nabla H(r^*)^\top(r-r^*)=\lambda c^\top(r-r^*)-\mu^\top(r-r^*)+\nu^\top(r-r^*)\le0\)，由预算与上下界互补得到；再用精确二次展开
\(H(r)-H(r^*)=\nabla H(r^*)^\top(r-r^*)-\frac12(r-r^*)^\top M(r-r^*)\le0\)。证毕。这里不需要以 LICQ 才能接受一个已经给出的充分证书。

无 active 上下界、预算活动、\(M\) 可逆时，候选为

\[
r^*=M^{-1}(g-\lambda c),\quad
\lambda=\frac{c^\top M^{-1}g-B}{c^\top M^{-1}c}. \tag{13}
\]

还须逐项核 \(\lambda\ge0\)、\(l<r^*<u\)。预算不活动则取 \(\lambda=0\) 并核可行。某些分量在边界时，固定这些分量后对剩余面解同一方程，保留交叉项，不把 (13) 生搬到奇异矩阵或所有状态。

新 `allocation_certificate.py` 用 \(M=A^\top A+\operatorname{diag}(d),d\ge0\) 直接构造 PSD 二次式；最多 4 维、8 个 Gram 行，精确核 (12)。它不给 g、M 估计，不认证同点 adjoint 或硬 codec 导数，也不自造控制律。实际算法可把其作为局部 quadratic solver 的独立证书，不需要相信求解器的“optimal”标签。

### 5.1 协方差、凹收益与互补的来源

设 \(\beta\) 对 r 仿射，\(\Sigma(r)=\sum_i r_i\Sigma_i\)。对固定梯度 p 定义 \(C_{ij}=(\Sigma_i^\top p)^\top(\Sigma_j^\top p)\)，以及 \(T_{ij}=\operatorname{tr}(\Sigma_i\Sigma_j^\top D^2V)\)。若净 running 收益曲率为 \(-L\)，风险项为 \(-\gamma\|Z\|^2/2\)，则

\[
M=L+\gamma C-T. \tag{14}
\]

若 \(L\succeq0,\gamma\ge0,D^2V\preceq0\)，则 \(C\succeq0,T\preceq0\)，故 M PSD。要得到内部/唯一配置，还需 (12) 的活跃性和正分量条件，以及预算切空间上的严格曲率。资源消耗的非线性、可控跳强度、控制依赖偏好或非仿射 drift 会再改变 M；不得把这些项漏掉后仍声称 (14) 完整。

若独立噪声按 \(\sqrt{r_i}\Sigma_i dW_i\) 进入，则 Q 对 r 线性；对应的二阶生成元及局部 entropic 风险可能只是线性费率，不能沿用 \(r^\top C r\) 的分散化证明。完全相同的共同噪声在固定 \(\sum r_i\) 面上也可能恒定。共同风险存在本身不保证内部配置。

两个模态在 \(r_1+r_2=1\) 上，若收益为 \(a_1r_1+a_2r_2\)，风险为 \(\gamma r^\top C r/2\)，记 \(C_{11}=v_1,C_{22}=v_2,C_{12}=c_{12}\)。当 \(\gamma>0\) 且 \(D=v_1+v_2-2c_{12}>0\) 时，

\[
r_1^*=\frac{a_1-a_2+\gamma(v_2-c_{12})}{\gamma D},\qquad r_2^*=1-r_1^*. \tag{15}
\]

只有 \(\gamma>0\) 且该比值严格在 (0,1) 才是内部解；否则取相应端点。等均值、等方差且相关不完全相同可给 half；收益差足够大仍边界最优。纯类别随机变量 \(Y_A\) 的分布不是联合输出 \(\sum_i r_iY_i\)，不能把 (15) 用于 (1)。

**一个覆盖 idle 的严格例子。** 对全域 \(r\ge0,r_1+r_2\le1\)，令
\(H=a(r_1+r_2)-\frac\gamma2(r_1-r_2)^2\)，\(\gamma>0\)。若 a>0，未满预算时同时增加两分量保持差值不变且严格增加 H，故预算必活动；在活动面唯一最优为 half。若 a=0，所有可行的等分量点（含 idle）都最优；若 a<0，唯一最优是 idle。不能只在活动面证明唯一 half 后声称全域唯一。

收益互补也须看曲率。例如 \(H=a^\top r-\frac d2(r_1^2+r_2^2)+k r_1r_2\)，\(d>|k|\) 时严格凹，k>0 有利于共同投入，但是否内部仍由边际收益和边界 KKT 决定。k 太大使 Hessian 非凹时，单个驻点不能作最大值证书。

## 6. 从局部证书到全局控制，还缺哪些条件

若存在满足终端/停止/reset 边界的经典 V，且 (8) 的上界、BSDE 比较和可积性成立，则对任意可行控制/停止策略，Itô–BSDE 比较给出其价值不超过 V；能实现 Hamiltonian 最大值和适当停止边界的可测控制达到 V。这是验证定理的条件结论，既不证明这样的 V 已求得，也不证明某个有限参数 actor 可实现它。

若只拿到 (11) 的局部二次证书，最多先证明该近似 Hamiltonian 在当前状态的配置。要接到动态保证，至少须界定近似误差、critic/状态误差、控制可实现性和共同值域。固定少数输入的新硬输出端点验收可以证明那些完整端点的实际 J 增益；无需先有全域 Hessian 界，但它也不会因此变成全域保证。

对真正非线性 H，若在提案线段上有 \(\|\nabla^2H\|\le L\)，则 \(H(r+\Delta)-H(r)\ge\nabla H(r)^\top\Delta-L\|\Delta\|^2/2\)。硬 codec 改变时，条件伴随不是该全目标梯度，不能把这条光滑余项式直接套上；可使用完整输出律的概率导数、已证明的 codec-cell 稳定域，或完整新图的端点验收。当前实际方法用后者保留全部负取舍。

## 7. 下一步计算出口

最短的模型内推进是：固定同一 current parent、外部效用/费用、输入与 mask，使用原 ActiveStep 同时产生多个 raw flow；其 gain VJP 可复用，但它仅证明这个共同 cache 上的条件输出控制。若要声称真正联合物理配置，必须新增一个显式 joint physical transition，而不是把多个独立 child 的末态拼成“联合态”。

一种能复用两原子接口的新模型选择，是一个事先声明的共同事件因子驱动多模态：先定共同概率和所有控制，再构造两个完整 joint child，分别在一个共同 drive/physical/cache 上推进所有 active 模态，再用原两原子 C0 评价。其共同 law/驱动和每个整块成本是新假设，不能冒称旧四个独立模式的条件 law。若选择四个独立事件因子，则有最多 16 个联合事件，并需要新多维/多原子递归风险算子及 VJP；现两原子 ABI 不自动支持。

可部署 actor 应直接输出合法的连续 r 和离散 mask；生成中的事件噪声另行抽取。把同一个 r 当作类别概率后只生成一个模态，仍回到了 (1)。mask 内 gain 不给计算打折；全域 mask 选择用真实离散账和真实预算。下一版的具体最小接口、旧函数可复用边界和缺少的数学/执行件见 `IMPLEMENTATION_ZH.md`。

本稿没有选择新私有输入、目标、步长或实际运行，也没有把现有 FULL94 信号预判为非零。它提供可检验的控制结构和条件定理，供 root 冻结下一次有限模型实验时决定采用哪一种真实联合动态。
