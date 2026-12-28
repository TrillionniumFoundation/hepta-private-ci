# 同时多模态生成配置：动力学、内点条件与策略误差

## 0. 这份补充解决什么

本片把一次控制定义成实际改变联合生成状态的资源向量 \(r=(r_1,\ldots,r_M)\)，而不是从已有动作值表中抽取一个结果的概率。它不修改 portable V1R2、H2、N7、原价格或任何已保存结果，也没有运行数值案例。文中的两个二模态例子是代数构造，不是实际模型实验。

本轮全文核对的当前来源是 action_portfolio_solver 的理论、H2 的 contract/engine/raw/critic/objective/reverse，以及原 modal_error_contract。精确路径、长度和 SHA 在 metadata/SOURCE_READ_SCOPE.json。当前 checkout 没有旧 continuous-clock、Gaussian/BSDE、saturated-rate 文稿的完整正文；本片不声称重新全文审过它们。以下需要的曲率、比较和误差公式在此重新完整证明，历史结果仍按各自原适用范围保留。

新的可实施结论有三项：

1. 独立 clock、仿射收益/费用和饱和径向风险本身不能推出严格内点配置；必须核实收益递减、真实互补或不同的共享噪声结构。
2. 若局部 Hamiltonian 有可核严格凹性，critic 的导数误差和 actor 的求解误差可转成实际实施策略的有限时域递归效用损失。不是把 critic 均方误差称成该界。
3. H2 的 parent-state/raw-carry/adjoint 是有用起点，但不提供连续资源对应的联合 drift/covariance，也没有证明其 22 维观测是任务充分状态。连续版本必须新增真实转移接口；旧 action CE 不能只换名字。

## 1. 固定一个有定义的新问题

固定输入分布 \(\mu\)、用户偏好上下文 \(c_0\)、有限时域 \(T\)、终端效用和费用规则。生成参数 \(\theta\) 在一次推理期间固定；比较候选时须明示哪些参数变化。控制状态写成
\[
 S_t=(X_t,R_t,M_t,\Pi_t),\qquad B_t\in\mathbb R_+^k .
\]
\(X\) 是完整物理状态，\(R\) 是各模态当前 pre-codec raw/必要 decoder cache，\(M\) 是已启动模态及其他离散记忆，\(\Pi\) 在任务需要时是有关隐藏目标/环境的条件分布。\(B\) 是真实剩余资源，不能用旧参考 depth/CAP 代替。

这里的“状态”是一项需要验证的 Markov 充分性前提：给定 \((t,S,B)\) 和未来控制，后继生成 law、可行集合、费用和终端随机效用的条件 law 不再依赖被丢弃的历史。保留 400 个物理坐标和 raw 可以闭合一个操作图；这不自动证明对未知真实目标的统计充分性。内部多做一次计算也不自动等于得到一条新外部观察。

encoder 在这里只负责把初始可见资料送入一个充分或经量化误差声明的初态，不提供最优控制证明。若理想初态与实际初态有已验证耦合距离 \(e_S\)，且同问题的价值函数对该距离为 \(L_S\)-Lipschitz，才可另加 \(L_Se_S\) 的初值误差。只有 reconstruction loss 或 embedding 维数不提供这个数。若全部后续计算和策略只依赖初始可见资料 \(O_0\) 及独立随机数，则给定 \(O_0\)，内部计算历史与隐藏目标条件独立；它能改善生成计算，却不会凭空新增关于隐藏目标的观测信息。这里 \(O_0\) 必须包括实际仍可读取的 public packet，而不只是 embedding。

在固定的 \(d\) 维状态、\(m\) 维 Brownian filtration 上，声明
\[
 dS_t=b_\theta(t,S_t,B_t,r_t)\,dt+
       \Gamma_\theta(t,S_t,B_t,r_t)\,dW_t,\qquad
 dB_t=-c_\theta(t,S_t,B_t,r_t)\,dt.                    \tag{1}
\]
令 \(C_\theta=\Gamma_\theta\Gamma_\theta^\top\)。控制 \(r_t\in K(t,S_t,B_t)\)，其中 \(K\) 非空紧，包含 idle \(0\)。控制必须渐进可测、满足路径预算，并在预算边界满足可行性；例如任何耗尽预算的分量都要求相应消耗为零。不能只在平均意义下满足预算。

以下充分前提供实现拒绝或接受：

- \(b,\Gamma,c\) 对状态统一 Lipschitz、线性增长，必要时在已证明可达紧域上截断；可行控制类保证 (1) 有唯一强解及预算不越界。
- 固定终端 \(G(S_T,B_T)\) 有界，\(|G|\le M_0\)。若真实目标不是当前 filtration 的可测终端变量，须改用正确 belief/过滤及必要的正交 martingale，而不能把未观察标签强塞进一个纯 Brownian BSDE。
- \(\ell\) 有界 \(|\ell|\le L\)，\(\beta,\kappa,A\) 非负、有界，固定为同一个外生偏好规则。允许它们是声明的状态函数，但这时改变生成状态也会改变实际偏好系数；“旧 head 权重未训练”不等于系数未变。
- 推理时没有读取目标、未来噪声或评价结果。输入边际 \(\mu\) 不因优化而重新加权。

定义标量递归效用
\[
 Y_t=G(S_T,B_T)+\int_t^T
 [\,\ell_s-\beta_sY_s-\kappa_sY_s^3
       -A_s\phi(\|Z_s\|^2)\,]\,ds-\int_t^T Z_s^\top dW_s,
 \quad \phi(q)=\tanh^2\sqrt q.                       \tag{2}
\]
本片选择 (2) 作为新连续 profile。它不是旧两原子 C0 的有限步等价式，也不是一般跳过程风险算子。运行费可作为已经声明的 \(\ell\) 的负项；另有后置 entry/emit 费时须保留原扣费位置。

隐藏目标若仍随机，先对它取一个简单均值再送入 (2) 一般改变递归风险问题；“belief”至少应足够确定后继效用的条件 law，而不是只给出一个未经证明的平均质量。

## 2. 饱和风险的两个全域导数界

对 \(x=\sqrt q>0\)，写 \(t=\tanh x,\ w=1-t^2\)。直接微分得到
\[
 \phi'(q)=\frac{tw}{x},\qquad
 -\phi''(q)=\frac{w}{2x^3}\,[\,t-x+3xt^2\,].          \tag{3}
\]
令 \(f(x)=t-x+3xt^2\)。因
\[
 f(0)=0,\qquad f'(x)=2t^2+6xtw,
\]
有 \(f\ge0\)。又 \(0\le t\le x,\ 0<w\le1\)，故
\[
 f'(x)\le8x^2,\quad f(x)\le\tfrac83x^3.
\]
代回 (3)，并在零点连续延拓，得到
\[
 0\le\phi'\le1,\qquad 0\le-\phi''\le\tfrac43,\qquad
 \phi'(0)=1,\quad\phi''(0)=-\tfrac43.                \tag{4}
\]
所以 \(\phi\) 是递增、凹函数；\(g(q)=-A\phi(q)\) 是凸函数。这个符号决定了独立 clock 配置的曲率，不能把饱和风险当作天然的全局凹惩罚。

另令 \(R(z)=\tanh^2\|z\|\)。其径向导数
\(2t(1-t^2)\) 在 \(t\in[0,1]\) 的最大值为 \(4/(3\sqrt3)\)；零点梯度连续为零。因此
\[
 \|\nabla R(z)\|\le 4/(3\sqrt3),\quad
 |A R(z)-A R(z')|\le4A\|z-z'\|/(3\sqrt3).            \tag{5}
\]
(3)–(5) 不依赖数值计算或旧平方根代码。

## 3. 固定控制的 BSDE：存在、比较和时间一致性

**命题 1。** 在第 1 节的前提及 Brownian martingale representation 下，每个可行固定控制有唯一平方可积的 (2) 解，且
\[
 |Y_t|\le M_0+L(T-t).                                \tag{6}
\]

证明：先把 \(y\) 投影到 \([-M_0-LT,M_0+LT]\)。截断 driver 对 \(y\) 全局 Lipschitz，对 \(z\) 的常数由 (5) 给出。标准平方可积 Picard 构造可直接用 martingale representation 与 Itô 等距闭合：在充分大的指数加权 \(L^2\) 范数中，旧 \(Y,Z\) 驱动的线性 BSDE 映射为压缩，得到唯一解。

确定性 \(U_t=M_0+L(T-t), Z=0\) 是上解，因为 \(f(t,U_t,0)\le L=-dU_t/dt\)；\(D_t=-M_0-L(T-t), Z=0\) 是下解，因为 \(f(t,D_t,0)\ge-L=-dD_t/dt\)。标量 Lipschitz BSDE 的比较可由两解差的线性化、正指数积分因子和有界 \(z\)-斜率的 Girsanov 变换证明。因此 \(D\le Y\le U\)，截断不活跃，原问题存在且唯一。风险项在这两个比较过程的 \(Z=0\) 处为零，所以 (6) 不需要额外加 \(AT\)。

固定控制在区间 \([t,s]\) 的效用算子以 \(Y_s\) 为终值；由唯一性，把 \([t,s]\) 和 \([s,T]\) 的解拼接得到原解。这是递归时间一致性。优化版还要求控制类对条件拼接封闭，以及可测的 \(\varepsilon\)-最优选择；只有这些条件时，才能把条件 essential supremum 与拼接结合成动态规划。紧控制集本身不证明所有这些条件。

这个结论不允许在每层重新选择风险偏好、目标或费用坐标，也不允许用 policy-dependent C0 的一个固定表 KL 界跨越变化的 law。

## 4. 联合生成的 HJB 与验证

设价值候选 \(V(t,s,b)\) 有足够的 \(C^{1,2,1}\) 正则性和有界所需导数。记 \(p=V_s,\ X=V_{ss},\ p_B=V_B\)，定义
\[
 {\cal H}(r;V)=b_\theta(r)\cdot p+
 \tfrac12 C_\theta(r):X-c_\theta(r)\cdot p_B+
 \ell_\theta(r)-\beta V-\kappa V^3
 -A\phi\big(p^\top C_\theta(r)p\big).                 \tag{7}
\]
固定期限 HJB 是
\[
 V_t+\sup_{r\in K(t,s,b)}{\cal H}(r;V)=0,\qquad V(T)=G. \tag{8}
\]

**命题 2（条件 classical verification）。** 若 (8) 的候选在整个可达域满足条件，且存在可测最大化选择 \(r^*(t,s,b)\)，其闭环 (1) 实际有可行解，则 \(V\) 是最优递归效用，\(r^*\) 达到它。

证明：对任意可行 \(r\)，Itô 公式给出 \(Z^V=\Gamma(r)^\top V_s\) 和
\(dV=-[f(r,V,Z^V)+\delta_t]dt+Z^VdW\)，其中
\(\delta_t=\sup_a{\cal H}(a;V)-{\cal H}(r;V)\ge0\)。
与该控制的 BSDE 解比较得 \(V\ge Y^r\)。最大化反馈令 \(\delta=0\)，同终值的唯一性给等号。仅有可测 argmax 不保证闭环 SDE 存在；这是独立前提，不能略去。

允许即时 Stop 时障碍方程写为
\[
 \max\{\,G_{\rm stop}-V,\ V_t+\sup_r{\cal H}(r;V)\,\}=0. \tag{9}
\]
证明需障碍支配、可行停止时刻、平滑/粘性比较或适当局部化条件。硬 codec 终端一般没有上述 classical 导数；不能把一个 smooth lower terminal 的 HJB 证明直接称成原 hard-quality HJB 的证明。

真实一次启动费 \(K\) 需要启动标记 \(M\) 或一个 impulse operator，例如
\({\cal M}V=V(t,J(s),b-k_{\rm resource})-K_{\rm cash}\)。
它不是每个 \(dt\) 都扣 \(K\)，也不能与非现金可加的 cubic driver 随意交换。没有启动/停止状态的 rate QP 只解决局部连续配置子问题。

## 5. 独立 clocks 为什么不自动产生内点

真正独立的模态 clock \(d\tau_m=r_mdt\) 在原模态扩散 \(\sigma_m\) 下给
\[
 b(r)=b_0+\sum_m r_mb_m,\quad
 C(r)=C_0+\sum_m r_m C_m,\quad C_m=\sigma_m\sigma_m^\top. \tag{10}
\]
独立噪声的幅度是 \(\sqrt{r_m}\sigma_m\)，不是 \(r_m\sigma_m\)。在固定状态、价值导数和预算影子价格处，若收益与费用也仿射，忽略不影响最优控制的常数，(7) 化为
\[
 H(r)=\alpha^\top r-A\phi(v^\top r),\quad
 v_m=p^\top C_mp\ge0.                                \tag{11}
\]
这里先取 \(C_0=0\)；非零 \(C_0\) 只使 \(\phi\) 的自变量多一个固定非负常数。

**命题 3。** 在非空紧多面体 \(K\) 上，(11) 有一个顶点最优解；若在某非平凡线段内部取得最大值，则沿该线段的凸函数必须平坦。不能据此保证一个唯一严格内点最优组合。

证明：由 (4)，\(-A\phi\) 凸，(11) 为凸函数。任意点表示为顶点凸组合，其值不超过顶点值的凸组合，因而至少一个顶点不差。凸函数的内点最大值若严格优于线段端点会矛盾。

“顶点”不总是单模态：上限、最低覆盖或多个资源约束可能使顶点同时有数个正分量。但这是约束几何，不是风险项自动证明分散化。增加 action lottery 的熵或 softmax 正概率也不改变 (11) 的物理意义；它改了策略问题或正则项。

## 6. 三种可检验的内点机制

### 6.1 真实收益递减或凸资源代价

若真实局部模型含
\[
 H(r)=\alpha^\top r-\tfrac12r^\top Dr-A\phi(v^\top r),
 \qquad D=D^\top,
\]
则
\[
 \nabla^2H=-D-A\phi''(v^\top r)vv^\top
 \preceq-\big[D-\tfrac{4A}{3}vv^\top\big].            \tag{12}
\]
因此 \(D-\frac{4A}{3}vv^\top\succeq m I,\ m>0\) 是全局强凹充分条件。对 \(D\succ0\)，正定性等价于
\(\frac{4A}{3}v^\top D^{-1}v<1\)；证明把矩阵左右乘 \(D^{-1/2}\)，只需检查一个 rank-one 特征值。对角 \(D\) 时可复用原预算 QP，不需要另造求解器。

对 \(0\le r\le u,\ k^\top r\le B\)，内部且预算活动的 KKT 为
\[
 \alpha-Dr-A\phi'(v^\top r)v=\lambda k,\quad
 \lambda\ge0,\quad k^\top r=B.                       \tag{13}
\]
强凹性使可行 KKT 解成为唯一全局最优。只在一个 face 的切空间正定，仅证明该 face 内的严格凹性；还需要预算活动/其他 face 比较，不能冒称全局。

一个完全解析的二模态构造是
\(\alpha=(2,2),D=I,v=(1,1),A=1/10,k=(1,1),B=1,u=(1,1)\)。
各坐标边际至少 \(2-1-1/10>0\)，所以预算活动。此时风险只依赖总量 1，唯一最优为 \((1/2,1/2)\)，相对单模态顶点的 Hamiltonian 增益为 \(1/4\)。矩阵 (12) 的最小特征值为 \(11/15\)。这是一个有定义的曲率例子；没有把 \(D=I\) 伪装成已测硬件 tariff，也没有运行新实例。

### 6.2 真正的模态互补

设预算 \(r_1+r_2\le1\)，局部项含 \(\xi r_1r_2,\xi>0\)，且两模态风险能量相同 \(v_0\)。若
\(\alpha_i>A v_0\)，所有相关边际为正，预算活动。在该 face 上
\[
 H(r_1)=\text{constant}+(\alpha_1-\alpha_2+\xi)r_1-\xi r_1^2.
\]
因此
\[
 r_1^*=\tfrac12+\frac{\alpha_1-\alpha_2}{2\xi},\quad
 r_2^*=1-r_1^*
\]
为严格内点，当且仅当 \(|\alpha_1-\alpha_2|<\xi\)。

\(\xi\) 必须来自实际联合 drift、质量/信息互补或吞吐模型。在已有四个结果上把概率相乘不是这样的证据。即使 instantaneous Hamiltonian 仿射，有限时域共享状态也可能使后续切换有价值；这不证明每个时刻有唯一内点 rate。

### 6.3 不同的真实共享噪声结构

若物理控制实际是线性幅度
\(\Gamma(r)=\sum_m r_m\Gamma_m\)，则
\(p^\top C(r)p=r^\top Qr\)，其中
\(Q_{mn}=(\Gamma_m^\top p)\cdot(\Gamma_n^\top p)\succeq0\)。
这是不同于 (10) 的模型；Itô 二阶项也含交叉项。

例如固定标量价值 gradient \(p=1\)、Hessian \(X=0\)，一个共同噪声、两幅度 \(+1,-1\)，令完整可行集为 \(K=\{r_1,r_2\ge0:r_1+r_2\le1\}\)，并令所有非风险的控制相关项明确为 \(a(r_1+r_2)\)。局部 Hamiltonian 为
\[
 H(r)=a(r_1+r_2)-A\phi((r_1-r_2)^2),\qquad A>0.
\]
风险在整个 K 的零集是对角线段 \(r_1=r_2\in[0,1/2]\)，不是只有 \((1/2,1/2)\)。若预先约束 \(r_1+r_2=1\)，half才是唯一零风险点。若使用包含idle的完整K，则须另加 \(a>0\)：有 \(H(r)\le a(r_1+r_2)\le a\)，half达到a；等号同时要求满预算且差为0，所以它才是全K唯一最优。等价地，在预算松弛时同增两个rate保持噪声difference并严格增加正收益，故预算必活动。若a=0，整条对角线都最优；若a<0，唯一最优是idle。上述是固定局部jet下的明确模型，不是原独立clock问题。

换成独立 clocks 后，同样两个符号的风险能量是 \(r_1+r_2\)，不再是平方difference；共享噪声对冲机制消失。其是否使用满预算仍要核真实收益/费用，不能从上一个幅度模型继承。

一般风险 Hessian 是
\[
 -2A\phi'(s)Q-4A\phi''(s)(Qr)(Qr)^\top,\quad s=r^\top Qr. \tag{14}
\]
第二项是半正定，故饱和风险仍不保证全域凹性。若 \(s\le s_{\max}\)、\(\phi'(s)\ge a_*>0\)，由
\((Qr)(Qr)^\top\preceq s Q\)，可用
\(2A a_*Q-\frac{16A}{3}s_{\max}Q\) 加上其他负曲率来检查一个充分门。相关 clocks 的平方根交叉结构又是另一模型，不能直接套线性幅度公式。

## 7. 一般联合模型的局部曲率输入

对真实 \(r\mapsto b,C,c,\ell\)，令 \(s(r)=p^\top C(r)p\)。固定 \(V\) 的局部控制 Hessian 恰为
\[
 \nabla_r^2H
 =\sum_j p_j\nabla_r^2b_j+
   \tfrac12\sum_{ij}X_{ij}\nabla_r^2C_{ij}
   -\sum_l(p_B)_l\nabla_r^2c_l+\nabla_r^2\ell
   -A\{\phi''(s)\nabla s\nabla s^\top+\phi'(s)\nabla^2s\}. \tag{15}
\]
当偏好系数本身依赖 \(r\) 时还要加它们的导数，(15) 不能直接使用。本片的固定偏好条件排除了该遗漏。

这是下一实现必须实际提供的 jets，而不是假设 critic 给出了 Hessian。误差矩阵需要在可达控制/状态域上给出上界；若缺 \(\nabla_r C\) 或价值二阶导数，就明确不能报告强凹/内点结论。

在固定活动 face 上，设等式约束为 \(Er=e\)，严格互补和约束独立，且 \(-H_{rr}\) 在切空间正定。最优率对一个外部参数 \(\xi\) 的局部导数由
\[
 \begin{pmatrix}H_{rr}&-E^\top\\E&0\end{pmatrix}
 \binom{r_\xi}{\lambda_\xi}
 =\binom{-H_{r\xi}}{e_\xi-E_\xi r}                    \tag{16}
\]
给出；若 \(E\) 依赖 \(\xi\)，第一行右侧还加 \(E_\xi^\top\lambda\)。
活动集切换、约束退化或零 clock 的路径平方根处，普通导数可以不存在，须报告单侧/广义导数或固定 face 范围，不能裁剪后称全域 VJP。

## 8. Critic 和 actor 误差怎样进入真实策略效用

先固定同一真实动力学、偏好、费用、终端和可行集合。假定第 4 节 classical 最优 \(V\) 存在。实施反馈 \(\widehat r\) 的真 Hamiltonian deficit 为
\[
 \delta(t,s,b)=\sup_rH(r;V)-H(\widehat r;V)\ge0.
\]

**命题 4。** 若沿所有相关可达状态 \(0\le\delta\le\bar\delta_t\)，且
\(\beta\ge\beta_0\ge0\)，则
\[
 0\le V(t,s,b)-Y_t^{\widehat r}
 \le\int_t^T e^{-\beta_0(u-t)}\bar\delta_u\,du.        \tag{17}
\]
证明：在实施策略路径上，第 4 节的 \(V\) 是 driver 多一个 \(\delta\) 的 BSDE。两解差线性化的 \(y\) 系数
\[
 a_y=-\beta-\kappa(V^2+VY+Y^2)\le-\beta_0
\]
以及 \(z\) 系数有界，由 (5) 可作合法 Girsanov 变换。于是差等于新概率下
\(\int e^{\int a_y}\delta\,du\) 的条件期望，给出 (17)。这比较同一固定模型的最优控制与实施控制，不证明共享 NN 的训练全局最优。

若已证明同一域上
\(\sup_r|\widehat H(r)-H(r;V)|\le\varepsilon_H\)，且 actor 在自己的同一表上有真实优化误差 \(\delta_{\rm solve}\)，则
\[
 \delta\le2\varepsilon_H+\delta_{\rm solve}.          \tag{18}
\]
两次加减 \(\widehat H\) 即可证明，之后代入 (17)。

若真实 \(H\) 是 \(m\)-强凹，而已实施点满足近似一阶变分门
\[
 \sup_{r\in K}\nabla\widehat H(\widehat r)\cdot(r-\widehat r)
 \le\zeta,\qquad
 \|\nabla H(\widehat r)-\nabla\widehat H(\widehat r)\|\le e_g,
\]
则更直接有
\[
 \delta\le\zeta+\frac{e_g^2}{2m}.                     \tag{19}
\]
证明：强凹性给
\(H(r^*)-H(\widehat r)\le\nabla H(\widehat r)\cdot(r^*-\widehat r)-m\|r^*-\widehat r\|^2/2\)。
插入近似梯度，用变分门，再对距离上界化
\(e_g d-md^2/2\)。此门适用于同一凸可行集的边界点，不需要虚构内部驻点。若 actor 只经过固定 16 次梯度更新而没有这个门，就不能填入 \(\zeta=0\)。

### 可核的 critic 导数预算

假定真/近似值均满足 \(|V|,|\widehat V|\le M\)、\(\|p\|,\|\widehat p\|\le M_p\)，且
\[
 |V-\widehat V|\le e_0,\quad\|p-\widehat p\|\le e_1,\quad
 \|X-\widehat X\|_F\le e_2,\quad\|p_B-\widehat p_B\|\le e_B.
\]
对固定真实 dynamics，有一项显式充分界
\[
 \varepsilon_H\le
 (\bar\beta+3\bar\kappa M^2)e_0+
 (\bar b+2\bar A\,\bar C_{\rm op}M_p)e_1+
 \tfrac12\bar C_F e_2+\bar c\,e_B.                   \tag{20}
\]
因为 \(\phi\) 为 1-Lipschitz，
\(|p^\top Cp-\widehat p^\top C\widehat p|
 \le2M_p\|C\|_{\rm op}e_1\)。
风险的一阶项也可改用 (5) 得到的
\(4\bar A\|\Gamma\|_{\rm op}e_1/(3\sqrt3)\)，取两个有效上界中较小者。

动力学近似另加：在近似 jets 上，
\(M_p\|\Delta b\|+\frac12\|\widehat X\|_F\|\Delta C\|_F+
 \|\widehat p_B\|\|\Delta c\|+|\Delta\ell|+
 \bar A M_p^2\|\Delta C\|_{\rm op}\)；
偏好近似另加 \(M|\Delta\beta|+M^3|\Delta\kappa|+|\Delta A|\)。
积分/求积、求根、源字段误差也须分别提供，不能藏进一个未经证明的 critic loss。

这些是共同域的上界前提，不是从两条开发样本、FD 两方向、训练 MSE 或 smooth lower 增益推出来的。没有这些输入就只报告实测指标/条件公式，不输出真实 regret 数字。

### 不预先拥有精确最优解的残差版本

更可直接用于实现的输入是一个光滑、有界的近似值函数 \(\widehat V\)，而不是假称已知真最优 \(V\)。令同一个近似 Hamiltonian 表 \(\widetilde H(r;\widehat V)\) 满足整个可达域
\[
 |\widetilde H-H(r;\widehat V)|\le\varepsilon_H,\quad
 |\widehat V_t+\sup_r\widetilde H(r;\widehat V)|\le r_t,
 \quad |\widehat V(T)-G|\le e_T.
\]
实施策略在这张表上有 gap \(\delta_t\)，并有实际可行闭环。则不必预设一个 classical 真最优解，仍有
\[
 0\le V^*-Y^{\widehat r}_t
 \le 2e_Te^{-\beta_0(T-t)}+
 \int_t^T e^{-\beta_0(s-t)}
       [\,2r_s+2\varepsilon_H(s)+\delta_s\,]ds.       \tag{23}
\]
这里 \(V^*\) 是同一可行控制类的 essential supremum，不是共享 NN 参数空间的最优训练结果。

证明：对任意真实可行 \(r\)，沿其路径定义
\(k_r=-(\widehat V_t+H(r;\widehat V))\)。近似 supremum 与同表误差给
\(k_r\ge-r_t-\varepsilon_H\)。于是 \(\widehat V-Y^r\) 的差分 BSDE 有终值至少 \(-e_T\)、附加 driver 至少 \(-r_t-\varepsilon_H\)，给出统一的
\(V^*\le\widehat V+e_Te^{-\beta_0(T-t)}+\int e^{-\beta_0(s-t)}(r_s+\varepsilon_H)ds\)。
对实施策略，同表 gap 给 \(k_{\widehat r}\le r_t+\varepsilon_H+\delta_t\)，从而对 \(\widehat V-Y^{\widehat r}\) 得到相应上界。相加即 (23)。两段可以使用不同但均合法的 Girsanov measure；因为用的是确定性统一包络，不要求两measure相同。该证明直接复用同一张近似表，所以不会在分别估计PDE残差和greedy误差时重复多加两次 \(\varepsilon_H\)。

固定终值、真实 dynamics 和费用都未变。硬终端不满足 smooth 假设时，该版本仍需要对近似终值与真实终值的 \(e_T\) 及适当 Itô 正则性作真实证明。Stop 版本另外需要障碍支配误差、实际停止时刻的 \(\widehat V-G_{\rm stop}\) gap，以及停止前的同类 residual；不能把 (23) 不加条件地套给一个任意阈值 Stop。

若固定输入 \(\mu\) 最后用同一规范化 context CE 聚合，统一的逐输入误差经其单调性与 sup 范数1-Lipschitz只传递一次。非统一误差需保留同law的CE包络；raw log-mass 偏移、改变输入边际或改变目标均不在这个免费传播结论内。

## 9. 非退化 Continue 与 Stop 的一个具体门

设可立即停止的效用 \(G_0(t,s,b)\) 在某个完整可达域内有上述 classical 导数。固定一个可行生成反馈 \(r\) 和小期限 \(h\)，终点仍以同一个 \(G_0\) 结束，定义真实 residual
\[
 {\cal R}_r=G_{0,t}+L^rG_0+
 f(r,G_0,\Gamma(r)^\top G_{0,s}).                    \tag{21}
\]
若 \( {\cal R}_r\ge g>0\) 沿整个受控段成立，且值域给
\(K_y=\bar\beta+3\bar\kappa M^2\)，同样的差分 BSDE 给
\[
 Y_t^r-G_0(t,s,b)
 \ge g\,\frac{1-e^{-K_yh}}{K_y},                     \tag{22}
\]
\(K_y=0\) 时取 \(gh\)。若 entry/critic 是根外后置现金费 \(K_{\rm cash}\)，严格 Continue 的充分门是右侧大于这笔真实额外费。所有 rate/路径费用已在 (21) 的原位置出现，不再重复扣除。

反之，若 \(G_0\) 支配终端且对所有可行 \(r\) 有 residual 不正，在有效比较/停止条件下 \(G_0\) 为上解，即时 Stop 最优。旧固定不利 payoff 的强制等待模型不会因此变成生成改进。

(22) 展示需要验证的实质：生成动力学必须改变可达质量/信息，使一个扣费后的 residual 有正余量。若只对 lower terminal 得到正 residual，结论也仅针对 lower terminal；hard utility 仍需完整新输出和同价实际验收。硬 codec 没有 classical 导数时，须用严格有限步质量界、适当弱形式或独立平滑终端定义，不能套用 (21)。

## 10. 离散化、归一化和费用不能偷换

连续 NDU 与一个 h-scaled 一步式的一致性要求
\[
 F_h(y)=y+h(\beta y+\kappa y^3),\quad
 Z_h\to\Gamma^\top\nabla V,\quad
 A_h=hA .
\]
这里明确区分离散step的gross运行项与连续driver的net运行项：
\[
 \ell_{\rm cont}=\ell_{\rm step}-c_{\rm cash}.
\]
本稿(2)、(7)、HJB、(20)误差预算和(21)Continue residual中的 \(\ell\) 全部采用同一个net约定 \(\ell_{\rm cont}\)。例如有限步仍后置扣费
\[
 F_h^{-1}(E[V_{t+h}]+h\ell_{\rm step}-hA R(Z_h))-h c_{\rm cash}.
\]
在足够一致性条件下，它的leading generator为 \(L^rV+\ell_{\rm step}-c_{\rm cash}-\beta V-\kappa V^3-AR\)，即采用上述net \(\ell_{\rm cont}\) 的(7)。不能把net \(\ell_{\rm cont}\) 先放进同一step再重复外扣相同现金费。离散后置费与把它放进 \(F_h^{-1}\) 的有限步函数仍不相等；外层inverse对score误差只乘一次 \(1/\inf F_h'\)，后置费误差系数始终为1。一次entry/emit费及资源预算消耗另按原位置列出，不能与此运行现金项重复收费。

旧 H2 固定 16 ticks、\(\alpha=1/2\)、固定 C0 系数及两原子 event law 不属于已经证明的 \(h\to0\) 序列。改变 h 的同时改变事件 law/coefficients 是新 profile，必须版本化。normalized retained-log CE 的实数定义与 F64 两次 CE 相减也不自动有完整 IEEE 包络。

完整 Gaussian expectation 能产生上述弱 generator；固定有限 MC/cubature 与积分误差分开。直接使用“正 expectation 减风险矩”不保证任意函数的点态单调性。若复用正漂移 inf–sup 一致算子，顺序必须是先固定同一个资源 \(r\)，再做它对应的风险内部 inf–sup，最后外部 max；不能任意交换 extrema。其旧完整源码不在本轮可读集，本片不授予新的部署准入。

## 11. 对训练与下一实现的约束

- 生成器 \(\theta\) 改变 \(b,\Gamma\)、raw/head 和质量；actor 改变 \(r\)。共享参数时两条路径的 cotangent 必须相加。只在精确优化、约束/active-face 等 envelope 条件成立时才可消去 optimizer 导数，不能对一个未收敛 actor 直接套 envelope。HJB 的最优是固定 \(\theta\) 下对可行控制类的最优；局部 rate 强凹性也不使共享神经参数训练变成凸问题。
- 先固定用户偏好、硬目标、费用、输入 law 与 budget，对新/旧 owner 各自完整 forward、硬序列化、评分；lower 改善是训练信号，不是 hard 改善证明。候选接受要求同目标根区间或实际完整硬对照，不按 test 选择新价格或模型。
- 当前 11 块更新只覆盖 residual generator、drive 和 115 词 actor；旧 encoder/初始化/主 decoder 固定，输入反传产生 cotangent 不等于真的训练了 foundation encoder。扩展需要真实 encoder tape、所有依赖参数梯度与新资源合同。
- 可复用原严格风险/对角预算 QP来做局部已定义的问题，但需先提供真实的 \(\alpha,v,D\) 或一般 jets。不能用 oracle 目标质量在推理时填这些量。
- 新算法第一步应实现并校验一个 parent-state/raw/budget 的联合转移及其完整 VJP，而不是在已有四个输出之后乘 rate，再声称省掉了生成计算。

本片给出条件定理和下一接口，不产生新科学结果、泛化结论或自动采用决定。

