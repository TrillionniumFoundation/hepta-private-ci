### 4.2 全局期望质量约束的有限树等价增广

初始任务下的期望质量门不能未经证明就变成逐状态动作门。当前固定目录继续保留原32个线性质量约束；一般有限生成树可以用条件质量承诺表达同一个可行性要求。

**定理前提。** 取有限时域 T≥1、有限观察树，先固定初始 context，使初始观察信息固定。所有期望均在这个初始信息下计算。令 \(\mathcal F_t\) 为真实可观察滤过，包含已经观察到的自身动作与随机选择；\(Q\in[0,1]^M\) 对 \(\mathcal F_T\) 可测，\(\kappa\in[0,1]^M\)。原物理策略类保持不变；辅助承诺只能使用这套观察历史，增广策略投影回真实动作后仍须属于原类。

对每一个原物理策略 \(\pi\)，下列两项等价：

\[
\mathbb E^\pi Q\ge\kappa,
\qquad
\exists K:\ K_0=\kappa,\quad K_t\in[0,1]^M,\quad
K_t\text{ 为 }\mathcal F_t\text{-可测},\quad
\mathbb E^\pi[K_{t+1}\mid\mathcal F_t]\ge K_t,\quad K_T\le Q.
\]

各不等式逐分量、几乎处处解释。充分性直接由塔式法则给出
\(\mathbb E^\pi Q\ge\mathbb E^\pi K_T\ge\cdots\ge K_0=\kappa\)。
必要性取 \(K_0=\kappa\)，\(K_t=\mathbb E^\pi[Q\mid\mathcal F_t]\)（t≥1）。有界条件期望留在单位盒内；第一步承诺不等式来自原质量门，后续是鞅等式，终端可测性给 \(K_T=Q\)。这个构造没有改变动作、输出 law 或 NDU 的条件信息，所以在同一物理策略类内，原问题与增广问题的 NDU 可行值集合相同。

**等式承诺也足够。** 事实上可无损要求
\(\mathbb E^\pi[K_{t+1}\mid\mathcal F_t]=K_t\)。给定原可行策略，记 \(m_l=\mathbb E^\pi Q_l\)，取
\[
c_l=\begin{cases}\kappa_l/m_l,&m_l>0,\\0,&m_l=0,\end{cases}
\qquad K_{t,l}=c_l\mathbb E^\pi[Q_l\mid\mathcal F_t],\quad 0\le t\le T.
\]
当 \(m_l=0\) 时，可行性与非负性强制 \(\kappa_l=0\)。因此 \(0\le c_l\le1\)，K 是有界真鞅，\(K_0=\kappa\)，\(K_T=c\odot Q\le Q\)。反向仍由塔式法则成立。这一结果依赖质量非负且有界；它没有把 NDU 或质量门改成另一个目标。可实现性上，它给出了分支承诺和等于当前承诺的选择，而不是必须预知未来质量的控制输入。

**初始信息与终端可测性。** 若 \(\mathcal F_0\) 非平凡，固定 \(K_0=\kappa(\mathcal F_0)\) 对应条件门 \(\mathbb E[Q\mid\mathcal F_0]\ge\kappa(\mathcal F_0)\)。上述等式构造可使用 \(\mathcal F_0\)-可测的比值 \(c_l=\kappa_l/\mathbb E[Q_l\mid\mathcal F_0]\)，分母为零时同样取零。真正的总体门 \(\mathbb E Q\ge\kappa\) 则允许随机初始承诺并要求 \(\mathbb E K_0\ge\kappa\)：必要性取所有时点的 \(K_t=\mathbb E[Q\mid\mathcal F_t]\)，充分性沿塔式法则。当前8个 context 各自定义的32条质量门属于逐 context 约束，不能用总体门替换。

例如，起点已观察到各半概率的 C∈{0,1}，终端 Q=C。总体均值满足 κ=1/2，但 C=0 分支不能支持固定承诺1/2。若所有观察信息平凡、终端还有一个未观察的 Bernoulli 质量 Q，则强制可观察常量 \(K_T\le Q\) 会迫使 \(K_T\le0\)，同样不等价于均值门。隐藏质量有两种准确处理：按真实时点与成本观察评分 mark；或仅对期望质量约束采用终端界 \(\bar Q_T=\mathbb E[Q\mid\mathcal F_T]\)。后者保留期望约束，但要求正确的条件质量模型。不能因此把带风险的终端 NDU payoff 也直接替换成条件均值。

**有限树的 Bellman 方程。** h 表示完整可观察历史，或已经证明充分的 Markov 状态；真实动作 a 后的可观察分支为 j，概率为 \(p_j^a\)。定义
\[
\mathcal K_h=\{k\in[0,1]^M:\exists\pi,\ \mathbb E_h^\pi Q\ge k\}.
\]
终端在 \(k\le Q(h)\) 时取 \(V_T(h,k)=G(h)\)，其余标记不可行。实现使用独立 feasibility 标志，不能把负无穷放入 mean–variance 平方。

对于正概率的下一分支，令
\[
\mathcal A_h(k)=\{(a,(k_j)_j):\ k_j\in\mathcal K_{hj},\
\sum_jp_j^ak_j\ge k,\quad a\text{ 满足原资源、信息和控制约束}\}.
\]
在本节非负有界质量前提下，也可使用等式 \(\sum_jp_j^ak_j=k\)。定义
\[
\mathcal T_h^a(u)=h_\Delta^{-1}\!\left(r(h,a)\Delta+
\sum_jp_j^au_j-\alpha\left[\sum_jp_j^au_j^2-
\left(\sum_jp_j^au_j\right)^2\right]\right).
\]
若原控制类可按实际观察分支拼接，并满足第3节的共同支持域、单调性和不变性条件，则
\[
V_t(h,k)=\sup_{(a,k')\in\mathcal A_h(k)}
\mathcal T_h^a\!\left((V_{t+1}(hj,k_j))_j\right).
\]
证明分两向：任意合法策略的子分支值不超过对应 continuation 最优值，局部单调性给上界；反向选择各分支的最优或 ε 最优策略并拼接，承诺约束保持，有限分支与局部非扩张性控制 ε 误差。无单调性时，子分支值提高可能通过父层方差惩罚降低父值，所以这一标量 Bellman 递推需要实质的支持域条件。

在完整有限树上，若节点动作有限且原类允许其概率单纯形上的随机化，整套条件策略属于有限个紧单纯形的乘积。固定真实转移核、有限 payoff、连续递归聚合下，质量向量和 NDU 值连续。于是 \(\mathcal K_h\) 是紧的下闭集合，非空可行策略集上最优值取到；V 随 k 分量增大而非增，并对 k 上半连续。有限策略在质量阈值处切换可以造成跳变，不能据此直接声称连续。连续动作模型还需相应紧性、转移连续性和可测选择条件。零概率分支不进入均值、方差或承诺和；处理概率趋零边界时可回到完整条件策略空间，避免 \(0\times\infty\) 或未定义的条件化。

随机停止可以吸收成有限终端，但停止后的 utility、质量和成本必须保持原义，不额外重复折扣。若动作随机化的标签尚未被控制器观察，也不能把标签当成可单独分配承诺的已知分支。

**共享网络的范围。** 原控制头若是 \(q_\theta(s,B)\)，K 可以做可行性记账，但物理动作仍须服从同一个 \(q_\theta(s,B)\)。改为 \(q_\theta(s,B,K)\) 一般扩大或改变函数类，即使 episode 内 θ 不变也不能宣称两类等价。新含 K 的控制头是一个可研究的新模型，需要独立参数域、训练协议和同结构对照；原共享90类的上下界不能自动转移给它。固定共享 θ 的不同子状态最优策略也未必可以拼接，θ仍应保留为常量状态或外层参数决策。
