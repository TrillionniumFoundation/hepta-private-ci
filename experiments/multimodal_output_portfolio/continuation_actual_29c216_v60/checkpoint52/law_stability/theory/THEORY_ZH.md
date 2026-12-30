# 概率约束 NDU 的名义分布稳定性、稳定 law 梯度与策略误差

## 1. 结果与使用范围

本文继续当前概率约束平方根惩罚 NDU 算子，补上“估计条件 law → 递归值 → 输出控制策略”的定量桥。在共同价值区间 \([L,U]\)、宽度 \(D=U-L\) 上，得到

\[
\boxed{|G_{h,\beta,p}(v)-G_{h,\beta,\widehat p}(v)|
\le C_{\beta,D}\,\mathrm{TV}(p,\widehat p),
\qquad C_{\beta,D}=D+\frac{\beta D^2}{2}.}\tag{1}
\]

这里 \(h>0,\beta\ge0\)，概率允许为零，\(C_{\beta,D}\) 不依赖最小原子概率，也不依赖 \(h\)。该常数在包含二原子分布的类上是最优的统一常数。证明同时给出一个有界、可在 \(\beta\downarrow0\) 时稳定计算的 law cotangent；其与原 \(-q_i^2/(2\alpha p_i^2)\) 规范只相差公共常数。

本文是独立纸面推导。本文不改变已冻结生产端、reader 的原输入、Q96 规则、law-gradient gauge、历史结果或 actual。自然条件分布、训练后参数世代与部署状态是否满足这里的统计假设，须由具体数据和模型接口建立。文末给出可直接连接当前离散控制与有限 fuel QVI 的误差界。

输出 portfolio 的控制仍记为 \(u\)：它选择模态、生成/细化/停止动作和资源配置。下文的 \(q\) 是给定 \(u\) 后的稳健结果概率，\(\alpha,c\) 是求值用的标量对偶变量；三者不是同一个决策。

## 2. 固定算子与基本性质

在有限结果空间 \(\{1,\ldots,d\}\) 上，\(p\) 是概率向量。约定 \(q\ll p\) 表示 \(p_i=0\Rightarrow q_i=0\)，并定义

\[
\chi^2(q\Vert p)=\sum_{i:p_i>0}\frac{(q_i-p_i)^2}{p_i}.
\]

本文仅使用父稿中的算子

\[
G_{h,\beta,p}(v)=
\min_{\substack{q\ge0,\ \sum_iq_i=1,\ q\ll p\\
                   \chi^2(q\Vert p)\le h\beta^2}}
\left\{\sum_iq_iv_i+h\beta
-\sqrt h\sqrt{h\beta^2-\chi^2(q\Vert p)}\right\}.\tag{2}
\]

当 \(\beta=0\)，唯一可行概率为 \(q=p\)，故 \(G_{h,0,p}(v)=p\cdot v\)。这里没有将未约束 moment 算子、entropic 算子、产品 Q32 递推或其他时间缩放改名为 (2)。

可行集非空且紧，目标连续，因此最小值存在。惩罚位于 \([0,h\beta]\)，而 \(q=p\) 的惩罚为零。于是，若全部 \(v_i\in[L,U]\)，

\[
L\le G_{h,\beta,p}(v)\le p\cdot v\le U.\tag{3}
\]

由逐个可行 \(q\) 比较，\(G\) 单调、cash-equivariant 且关于 \(v\) 的无穷范数 1-Lipschitz。这些性质对含零概率的 \(p\) 同样成立。

### 2.1 最优概率在散度球的严格内部

设 \(\beta>0\)。若某最优 \(q^*\) 满足 \(\chi^2(q^*\Vert p)=h\beta^2\)，考虑
\(q^\varepsilon=(1-\varepsilon)q^*+\varepsilon p\)。其散度为
\((1-\varepsilon)^2h\beta^2\)，价值线性项变化为 \(O(\varepsilon)\)，而平方根项的改善为
\(-h\beta\sqrt{2\varepsilon-\varepsilon^2}\)。充分小的正 \(\varepsilon\) 因而严格降低目标，矛盾。所以

\[
K^*:=\chi^2(q^*\Vert p)<h\beta^2.\tag{4}
\]

在 \(p\) 的正支持上，\(\chi^2\) 严格凸，且 \(K\mapsto-\sqrt h\sqrt{h\beta^2-K}\) 严格递增、凸。故目标严格凸，最优概率在该支持上唯一。零概率坐标固定为零，不引入额外自由度。

令

\[
\alpha^*=\sqrt{\beta^2-K^*/h}\in(0,\beta].\tag{5}
\]

对正支持上的变量 \(w_i=q_i/p_i\) 使用归一化约束 \(E_pw=1\)。单纯形 KKT 条件给出唯一标量 \(c^*\)，使

\[
w_i^*=[1+\alpha^*(c^*-v_i)]_+,
\qquad E_pw^*=1.\tag{6}
\]

若 \(c^*<\min_{p_i>0}v_i\)，所有 \(w_i^*<1\)，违背归一化；若 \(c^*>\max_{p_i>0}v_i\)，所有 \(w_i^*>1\)，同样矛盾。因此 \(c^*\in[L,U]\)。至少一个 \(q_i^*>0\)，故给定 \(q^*,\alpha^*\) 后该坐标的 (6) 唯一确定 \(c^*\)。

这里 \(p_i=0\) 的坐标不参与 primal KKT。式 (6) 的正部表达式仍可在这些坐标求值，用于下一节对新增概率质量的单侧 law 导数。

## 3. 一个共同、紧的标量对偶表示

定义

\[
\psi_{\alpha,c}(x)
=c+\frac{1-[1+\alpha(c-x)]_+^2}{2\alpha},\qquad\alpha>0.\tag{7}
\]

**定理 1。** 对 \(\beta>0\)，令

\[
\alpha_-=\frac{\beta}{\sqrt{1+D^2/(4h)}}.
\]

则对所有概率 \(p\)，包括含零坐标者，

\[
\boxed{G_{h,\beta,p}(v)=
\max_{\substack{\alpha_-\le\alpha\le\beta\\ L\le c\le U}}
\left\{h\beta-\frac{h\beta^2}{2\alpha}-\frac{h\alpha}{2}
                  +E_p\psi_{\alpha,c}(v)\right\}.}\tag{8}
\]

这个最大化问题的最优 \((\alpha,c)\) 唯一；其值为上节的 \((\alpha^*,c^*)\)。

**证明。** 对任意可行 \(w\) 及任意 \(\alpha>0\)，平方完成或算术几何平均不等式给出

\[
-\sqrt h\sqrt{h\beta^2-E_p(w-1)^2}
\ge\frac{E_p(w-1)^2-h\beta^2}{2\alpha}-\frac{h\alpha}{2}.
\]

又对每个 \(x\)，

\[
\min_{r\ge0}\left\{r(x-c)+\frac{(r-1)^2}{2\alpha}\right\}
=\frac{1-[1+\alpha(c-x)]_+^2}{2\alpha}.
\]

因为 \(E_pw=1\)，把两式相加得到 (8) 右端任意候选均不超过 primal 最小值。取 (5)、(6) 的 \((\alpha^*,c^*)\)，两处不等式同时取等，故没有使用未经证明的 min/max 交换。

还须证明统一下界 \(\alpha_-\)。令 \(X,X'\) 独立、同分布于 \(p\) 上的值 \(v\)。映射 \(x\mapsto[1+\alpha^*(c^*-x)]_+\) 的 Lipschitz 常数为 \(\alpha^*\)。因此

\[
K^*=\operatorname{Var}_p(w^*)
=\tfrac12E(w^*(X)-w^*(X'))^2
\le(\alpha^*)^2\operatorname{Var}_p(v)
\le(\alpha^*)^2D^2/4.
\]

最后一个界由 \((v-L)(U-v)\ge0\) 取期望，再用
\((E v-L)(U-E v)\le D^2/4\) 得到。结合 \(K^*=h(\beta^2-(\alpha^*)^2)\)，得到 \(\alpha^*\ge\alpha_-\)。共同定义域紧，目标连续，最大值确实取得。

若另一对偶最优点也取到同一 primal 值，上面的平方根不等式必须取等，从而 \(\alpha=\alpha^*\)；正支持上的逐点二次最小化也必须取等。至少一个正的 \(w_i^*\) 随即给出 \(c=c^*\)。证毕。

## 4. 最优统一 TV 界及其他分布距离

式 (7) 关于 \(x\) 连续可微，且

\[
\partial_x\psi_{\alpha,c}(x)=[1+\alpha(c-x)]_+.
\]

在 (8) 的共同定义域上，

\[
0\le\partial_x\psi\le1+\beta D,
\qquad
\operatorname{osc}_{[L,U]}\psi
=\int_L^U[1+\alpha(c-x)]_+dx
\le D+\tfrac12\beta D^2.\tag{9}
\]

最后一步取 \(c\le U,\alpha\le\beta\)：积分被
\(\int_L^U(1+\alpha(U-x))dx\) 控制。按
\(\mathrm{TV}(p,\widehat p)=\tfrac12\sum_i|p_i-\widehat p_i|\)，任意函数 \(f\) 满足
\(|(p-\widehat p)f|\le\operatorname{osc}(f)\mathrm{TV}(p,\widehat p)\)。对 (8) 的每个共同候选应用该不等式，再比较两个最大值，即得 (1)。\(\beta=0\) 时由均值直接得到同一公式。

### 4.1 常数确实不能统一减小

取二值 \((U,L)\)、\(p^0=(1,0)\)、\(p^\varepsilon=(1-\varepsilon,\varepsilon)\)。其 TV 距离为 \(\varepsilon\)。记
\(m_\varepsilon=U-D\varepsilon\)、
\(\sigma_\varepsilon^2=D^2\varepsilon(1-\varepsilon)\)。充分小的正 \(\varepsilon\) 下，未截断最优密度

\[
w_i=1-\alpha_\varepsilon(v_i-m_\varepsilon),\qquad
\alpha_\varepsilon=\frac{\beta}{\sqrt{1+\sigma_\varepsilon^2/h}}
\]

全部非负：高值坐标为 \(1-\alpha_\varepsilon D\varepsilon>0\)，低值坐标大于等于 1。因此这里未截断解确实属于概率单纯形，可在 (2) 中取值，得到

\[
G_{h,\beta,p^\varepsilon}(v)
=m_\varepsilon+h\beta-\beta\sqrt h\sqrt{h+\sigma_\varepsilon^2}.
\]

于是对固定 \(h>0\)，

\[
\lim_{\varepsilon\downarrow0}
\frac{U-G_{h,\beta,p^\varepsilon}(v)}{\varepsilon}
=D+\frac{\beta D^2}{2}.\tag{10}
\]

这也覆盖 \(\beta=0\)。\(D=0\) 时所有值相同，最优常数为零。该结论针对值的 law 稳定性，不宣称每一个参数化坐标的无约束梯度都在边界上具有双侧意义。

### 4.2 值分布的 Wasserstein 界

算子只依赖 \(v\) 的分布。具体地，把任意共同细化结果上的密度 \(w\) 条件化到值所在分组后，\(E(wv)\) 不变、\(E(w-1)^2\) 不增加，惩罚随散度单调增加。因此细化空间的最小值恰等于分组后的最小值。

对两个支持于 \([L,U]\) 的有限值分布 \(P,Q\)，(8)、(9) 及任意耦合给出

\[
|G_{h,\beta}(P)-G_{h,\beta}(Q)|
\le(1+\beta D)W_1(P,Q).\tag{11}
\]

另一个适合某些小 \(h\) 耦合的界可直接从共同细化得到。在共同空间上令 \(\Delta=X-Y\)，同一个可行 \(w\) 满足
\(Ew=1\)、\(E(w-1)^2\le h\beta^2\)。故

\[
|E(w\Delta)|
\le|E\Delta|+\beta\sqrt h\sqrt{\operatorname{Var}(\Delta)}.
\]

先比较两个最小值，再取二阶最优耦合，记 \(m_P,m_Q\) 为均值，得

\[
|G(P)-G(Q)|
\le|m_P-m_Q|+\beta\sqrt h\sqrt{W_2(P,Q)^2-(m_P-m_Q)^2}
\le\sqrt{1+h\beta^2}\,W_2(P,Q).\tag{12}
\]

根号内部非负由 Jensen 不等式保证。有限支持上耦合多面体紧，最优耦合取得。式 (1)、(11)、(12) 可分别使用满足其数据合同的距离；不把未观测的自然条件 law 距离填成零。

## 5. 有界 law cotangent 与训练链式法则

对 \(\beta>0\) 定义 \(\psi_i^*=\psi_{\alpha^*,c^*}(v_i)\)。当 \(p\) 在单纯形内部时，(8) 的共同紧定义域、连续目标及唯一最优点给出

\[
D_pG[\dot p]=\sum_i\psi_i^*\dot p_i,
\qquad\sum_i\dot p_i=0.\tag{13}
\]

在 \(p_i=0\) 的边界，(13) 对保持概率可行的单侧方向成立。可直接证明：用原最优点给差商下界，用扰动后最优点给上界；共同紧性给收敛子列，连续性和唯一性迫使任何极限均为原最优点，两个界趋于同一线性式。此论证不需要对活跃支持求导。

从 (7) 可见

\[
\psi_i^*= -\frac{(w_i^*)^2}{2\alpha^*}
          +\left(c^*+\frac1{2\alpha^*}\right).
\]

括号中是全坐标相同的常数；因 \(\sum_i\dot p_i=0\)，它不改变原 law-gradient gauge 的切向导数。需要实际实现时使用以下等价分支：

\[
\psi_{\alpha,c}(x)=
\begin{cases}
x-\frac\alpha2(c-x)^2,&1+\alpha(c-x)>0,\\
c+\frac1{2\alpha},&1+\alpha(c-x)\le0.
\end{cases}\tag{14}
\]

两个分支在边界一致。第二分支只有 \(\alpha D\ge1\) 时才可能出现，其 \(1/\alpha\le D\)；第一分支避开了两个 \(1/(2\alpha)\) 大项相减。统一有

\[
L-\frac{\beta D^2}{2}\le\psi_i^*\le U,
\qquad\operatorname{osc}(\psi^*)\le C_{\beta,D}.\tag{15}
\]

当 \(\beta D<1\)，全部坐标都在第一分支，所以
\(\sup_i|\psi_i^*-v_i|\le\beta D^2/2\)。因此 \(\beta\downarrow0\) 时该代表一致趋于 \(v\)，可直接规定 \(\beta=0\) 的 law cotangent 为 \(v\)。这与“关于 \(\beta\) 的导数在零点只讨论右导数”是两件事，未修改原 reader 的 \(\beta=0\) 状态。

若 \(p=\operatorname{softmax}(z)\)，则

\[
\frac{\partial G}{\partial z_i}
=p_i(\psi_i^*-E_p\psi^*),
\qquad\left|\frac{\partial G}{\partial z_i}\right|
\le p_i C_{\beta,D}.\tag{16}
\]

固定 \(p\) 时，唯一最优概率也给出 \(\partial G/\partial v_i=q_i^*\)，包括零概率坐标上的零导数。故当 \(p_\theta,v_\theta\) 可微且 \(h,\beta\) 固定，

\[
\nabla_\theta G=
\sum_iq_i^*\nabla_\theta v_i
+\sum_ip_i(\psi_i^*-E_p\psi^*)\nabla_\theta z_i.\tag{17}
\]

这是概率 law 与条件价值同时依赖参数时的完整两项链式法则；不能只反传第一项而把第二项当零。若 \(h\) 或 \(\beta\) 也训练，需要另加它们的正确导数。若模型输出 law 仅由样本间接给定，(17) 不会自行产生准确的 logits、score 或无偏梯度估计器。

式 (14) 为 HIA 候选内核提供明确的乘加、比较与有界分支合同。本文没有执行 HIA、F64、Q96、CUDA 或模型代码，不把代数等价写成浮点误差界或速度收益。既有冻结原件保持原 gauge；后继实现须保存新旧规范的精确映射与独立算术核验。

## 6. 递归输出控制的值误差与部署策略损失

固定共同可观察状态空间与共同合法动作 \(A(s)\)，每个动作 \(u\) 的 nominal law 为 \(p_{s,u}\)。共同 \(h>0\)、\(0\le\beta_{s,u}\le B\)、贴现率 \(\rho\ge0\)，令 \(\gamma_h=(1+\rho h)^{-1}\)。考虑

\[
(T_hV)(s)=\max_{u\in A(s)}
\gamma_h\{h\ell(s,u)+G_{h,\beta_{s,u},p_{s,u}}(V)\}.\tag{18}
\]

已知且完全相同的 Stop 分支可额外并入 max。假设真实与估计两系统在全部递推时刻都保持共同区间 \([L,U]\)，终端值相同，且

\[
\sup_{s,u}\mathrm{TV}(p_{s,u},\widehat p_{s,u})\le\varepsilon_p,
\quad \sup_{s,u}|\ell(s,u)-\widehat\ell(s,u)|\le\varepsilon_\ell.
\]

由 (1)、1-Lipschitz 性及 max 比较，

\[
\|T_hV-\widehat T_h\widehat V\|_\infty
\le\gamma_h\|V-\widehat V\|_\infty+\kappa_h,
\quad
\kappa_h=\gamma_h(h\varepsilon_\ell+C_{B,D}\varepsilon_p).\tag{19}
\]

因此从共同终端出发，\(N\) 步最优值满足

\[
\|V_N^*-\widehat V_N^*\|_\infty
\le E_N:=\kappa_h\sum_{j=0}^{N-1}\gamma_h^j.\tag{20}
\]

对任意固定合法时变 Markov 策略，若至少一侧系统的全部 own-policy 递推数组处在 \([L,U]\)，同一误差界也适用：把 law 差放在这一侧的盒内数组上比较，另一项使用同一个 law 下全空间的 1-Lipschitz 性。没有这一单侧盒域条件时，不能把两个最优 max 数组的盒宽直接当成任意次优策略的盒宽；可改用该策略实际覆盖的范围。

部署策略结论可以用更强的参考值证明，**不要求其真实 own-policy 值在盒内**。令 \(\widehat V_n^*\) 为估计系统的全状态、各剩余时域最优数组；选择每个状态、每个剩余时域的合法动作 \(\widehat\pi_{n+1}\)，使

\[
0\le\widehat V_{n+1}^*(s)
 -(\widehat T_h^{\widehat\pi_{n+1}}\widehat V_n^*)(s)
\le\eta\quad\text{对所有 }s,n.\tag{21a}
\]

这里 \(T_h^\pi\) 表示冻结所选动作的单步算子；若该状态选择共同的提前 Stop，其算子返回同一个已知 Stop 收益，不使用下一层数组。\(\eta=0\) 时要求逐状态、逐剩余时域的 Bellman 动作取得，不能仅要求一个给定初态的总值最优。

令真实 own-policy 数组为 \(W_0=g\)、
\(W_{n+1}=T_h^{\widehat\pi_{n+1}}W_n\)。比较时分成三个明确项：

\[
\begin{aligned}
\widehat V_{n+1}^*-W_{n+1}
={}&[\widehat V_{n+1}^*-
       \widehat T_h^{\widehat\pi_{n+1}}\widehat V_n^*]\\
 &+[\widehat T_h^{\widehat\pi_{n+1}}\widehat V_n^*
       -T_h^{\widehat\pi_{n+1}}\widehat V_n^*]\\
 &+[T_h^{\widehat\pi_{n+1}}\widehat V_n^*
       -T_h^{\widehat\pi_{n+1}}W_n].
\end{aligned}\tag{21b}
\]

第一项由 (21a) 控制；第二项的 law 误差只在
\(\widehat V_n^*\in[L,U]\) 处计算，所以至多 \(\kappa_h\)；第三项使用相同真实 law 的全域 1-Lipschitz 性。故

\[
\|\widehat V_{n+1}^*-W_{n+1}\|_\infty
\le\eta+\kappa_h+
\gamma_h\|\widehat V_n^*-W_n\|_\infty.
\]

与 (20) 合并，即得

\[
\boxed{0\le V_N^*-V_N^{\widehat\pi}
\le2E_N+\eta\sum_{j=0}^{N-1}\gamma_h^j.}\tag{21}
\]

特别地，精确逐状态 Bellman 反馈的损失至多 \(2E_N\)。真实次优数组允许离开 \([L,U]\)：其与参考数组之间只走相同 law 的 Lipschitz 比较，不用它计算盒内 law 常数。全部计算仍保留 own-policy children，没有用 optimal child 值替代真实部署回报。

若误差 \(\varepsilon_g\) 仅出现在递推的初始终端边界，而所有提前 Stop 读数仍完全相同，(20) 另加 \(\gamma_h^N\varepsilon_g\)。若 Stop 读数也有误差，则须在各层 max 中另计相应边界误差，不能把它统一贴现到第 \(N\) 步。共同区间、合法动作、Stop 定义、owner 状态、成本单位或风险 profile 不同，不能由 (19) 自动消除；这些属于独立接口假设。

### 6.1 有限 fuel 的共同精确 reset 不放大时间步数误差

对父稿的同层 flow、当前新层 lower-fuel reset 格式，假设 reset 映射、点费和终端 reset 闭包在两个系统完全相同。误差满足

\[
E_{n+1,k}\le\max\{E_{n+1,k-1},\gamma_hE_{n,k}+\kappa_h\}.
\]

从 \(k=0\) 向上归纳，若所有 \(E_{n,k}\le e_n\)，则所有
\(E_{n+1,k}\le e_{n+1}=\gamma_he_n+\kappa_h\)。因此 (20) 仍适用于任意固定有限 fuel 上限，无须把每个零时长 reset 再计一次物理时步。此处不包含误差 reset 映射、重复收费、fuel 不减少或无限次瞬时干预。

### 6.2 保留的三状态反例与修订原因

取 \(\beta=\rho=0,h=1\)，状态为 root、bad、good，终端与 Stop 收益均为零，flow 的运行收益仅在 bad 为 \(-1\)，其他状态为零。真实 root 下一步到 bad，估计 root 下一步到 good；bad/good 的转移在两模型中相同，可各自吸收。

两个系统的最优策略都可立即 Stop，故全部最优数组位于 \(K=[0,0]\)，\(D=C_{\beta,D}=\kappa_h=E_N=0\)。但固定“所有状态都 flow 两步”的 own 值，在真实 root 为 \(-1\)，在估计 root 为零。它在估计 root 这个初态达到最优，仍在真实 root 有损失 1。

这说明原稿中未明确单侧 own 盒域的任意策略比较不能成立，也说明“只在某个初态最优”不足以替代全状态 (21a)。修订后的规则会在 bad 的最后一步选择 Stop；全 flow 策略在该状态的 Bellman gap 为 1，不能被错报成 \(\eta=0\)。原 v1 正文、独立审阅与反例原件保持原字；本例不改变 (1) 的 sharp law 稳定性。

## 7. 有限样本 law 估计：明确什么条件足够

固定 \(M\) 个状态动作上下文，每个上下文有至多 \(d\) 个已注册结果类别。对每个上下文，取得 \(n\ge1\) 个来自其同一固定 law 的独立同分布样本；上下文之间不必相互独立。状态定义、模型参数世代、动作和结果类别在采样前固定。令 \(\widehat p\) 为完整频数 law，允许类别频数为零。对 \(0<\delta<1\)，以至少 \(1-\delta\) 的概率，所有上下文同时满足

\[
\mathrm{TV}(p,\widehat p)\le
\varepsilon_n:=\min\left\{1,
\sqrt{\frac{d\log2+\log(M/\delta)}{2n}}\right\}.\tag{22}
\]

**证明。** 对任意类别子集 \(A\)，其样本指示变量为 Bernoulli。若 \(X\in[0,1]\)，对中心化对数矩母函数 \(f(t)=\log E e^{t(X-E X)}\)，有
\(f(0)=f'(0)=0\)，且 \(f''(t)\) 等于指数倾斜分布的方差，不超过 \(1/4\)。积分两次得到 \(f(t)\le t^2/8\)。独立样本的指数 Markov 界并优化 \(t\) 给
\(\Pr[\widehat p(A)-p(A)\ge\varepsilon]\le e^{-2n\varepsilon^2}\)。有限概率空间上
\(\mathrm{TV}(p,\widehat p)=\max_A(\widehat p(A)-p(A))\)；对至多 \(2^d\) 个子集和 \(M\) 个上下文取并集界即得 (22)。若公式根号超过 1，TV 的确定界 1 直接成立。证毕。

在这个同时事件上，对全部 \(V\in[L,U]^d\) 的已注册单步算子同时有 (19)，从而得到 (20)。无需再对每一条策略取并集。任意固定策略的两个 own-policy 值比较，仍须满足第 6 节的单侧 own 盒域条件，或另给它自己的共同范围；不能由两个最优数组的盒域代替。对满足全状态、全剩余时域 (21a) 的选择器，参考值证明直接给 (21)，其真实 own 值可以出盒。这种统一性允许在同一估计 law 上规划与选择有界最优参考数组。

但如果训练改变了生成器参数、encoder 状态划分、可用动作、类别数或条件 law，旧样本通常不再是新 law 的 iid 样本。不能据此声称对任意未注册神经网络参数族已有统一泛化。可执行流程应逐次冻结模型/source/profile 世代，再对同一 law 收集样本；跨世代复用必须另有正确的校正与误差论证。自然分布漂移、相关视频帧、选择性丢掉失败输出、未注册的结果类别、已看过的 holdout 均不被 iid 假设自动覆盖。

已知有限 census 的全体原子可定义一个精确经验目标，此时“对该 census 的抽样估计误差为零”不等于“自然条件 law 误差为零”。当前 B07 获取 JPEG 原件、已有有限模型更新、或独立数据集混合，都需要分别满足各自数据合同，才可把数值代入 (22)。

## 8. 物理时间与零强度边界

考虑同一有限跳跃模型的两组名义率 \(\lambda_j,\widehat\lambda_j\)，其一步概率为

\[
p_h=(1-h\Lambda,h\lambda_1,\ldots),\qquad
\widehat p_h=(1-h\widehat\Lambda,h\widehat\lambda_1,\ldots).
\]

取足够小的 \(h\) 使二者为概率。精确地，

\[
\mathrm{TV}(p_h,\widehat p_h)=h\Delta_\lambda,
\quad
\Delta_\lambda=\tfrac12\left(|\Lambda-\widehat\Lambda|
+\sum_j|\lambda_j-\widehat\lambda_j|\right).
\]

由 (1)，相同延续值与 \(\beta\) 下，两个离散生成元的差至多
\(C_{\beta,D}\Delta_\lambda\)。接上父稿已经证明的概率约束离散族一致极限，连续 Hamiltonian 满足

\[
|F_\beta(\lambda,r)-F_\beta(\widehat\lambda,r)|
\le C_{\beta,D}\Delta_\lambda,\tag{23}
\]

其中 \(D\) 是包含当前值与全部跳后值的共同区间宽度。无需 \(\lambda_j\) 的正下界；可有某一侧强度为零。这里比较相同已注册跳后状态/价值，未把不同物理状态空间直接视为同一个有限模型。

若所有上下文的率误差 \(\Delta_\lambda\le\varepsilon_\lambda\)，则
\(\kappa_h=\gamma_h h(\varepsilon_\ell+C_{B,D}\varepsilon_\lambda)\)。在共同有界有限 fuel QVI 条件下，用父稿的全网格一致收敛把 (20) 取极限，得到剩余物理时域 \(T\) 的值误差

\[
\|V(T)-\widehat V(T)\|_\infty
\le(\varepsilon_\ell+C_{B,D}\varepsilon_\lambda)
\begin{cases}
(1-e^{-\rho T})/\rho,&\rho>0,\\
T,&\rho=0.
\end{cases}\tag{24}
\]

式 (24) 是值比较。连续时间策略取得及其真实过程解释由单独的 CTMC verification 条件处理，不能仅由网格数组收敛推出。

若改为逐步估计 \(p_h\)，一般 (22) 给出的 TV 误差并不天然为 \(O(h)\)。把固定 \(n\) 的类别频数直接放入 \(N=T/h\) 步的递推，误差上界可能随细化增大。因此连续时间实验应明确物理曝光时间与率估计误差，或显式证明 \(\varepsilon_{p,h}/h\) 的控制；不能把“步长变小”写成“统计误差消失”。

## 9. 对 Hepta 训练、推理与 HIA 的具体后继

1. 固定真正的状态、动作、联合结果与单位。encoder 输出需与 budget、phase、persistent outputs、epoch/pending 等一起构成已声明的控制状态；共享特征本身不会证明 Markov 充分性。状态压缩误差若另有 TV 界，可通过三角不等式与本稿 law 估计误差相加。
2. 在相同模型/source/profile 世代上估计完整联合条件 law，把失败和停止结果保留为合法类别。不能用各模态独立边缘乘积替代未经验证的联合 law。
3. 对既有支持求解器增加独立的 centered cotangent 适配，核 (13)–(17) 的 gauge 等价、支持切换、\(\beta=0\)、小正 \(\beta\) 与稀有概率情况。原生产结果与 reader 原规范保持不动。
4. 训练端同时处理 value 与 law 两条导数路径；推理端以真实 own-policy 值和 (21) 的损失界评价 actor。对共享 actor 的可实现性、策略选择器误差和自然 law 偏差分别给证据。
5. HIA 可承担已明确的数值核与 owner 前置检查。完整 owner 原子事务、效果 ACK、四轴预算、epoch 与来源绑定继续由正式接口保证；新梯度内核需要独立的数值与运行资格。

共同 NDU 上升仍可能由一种模态改善抵消另一种模态退化。若目标要求每种模态都达到最低质量，应将这些要求写入合法动作/终端约束或明确多目标合同；上述 law 稳定性不会把现有不利语音结果变成通过。

## 10. 来源与证明责任

本稿的直接数学父件为当前概率约束有限支持理论、root 的统一 hybrid 极限及有限 fuel QVI 主文；完整原字与 SHA 保存在本包 provenance。该谱系只支持算子 (2) 及其固定缩放。

分布鲁棒优化与方差正则化的相关背景可见 Duchi–Namkoong, *Variance-based Regularization with Convex Objectives*, JMLR 20(68):1–55, 2019，官方条目：
https://www.jmlr.org/papers/v20/17-750.html 。本文只以该条目的书目信息及摘要作为背景定位，(8)–(24) 的具体平方根惩罚、常数、零概率边界与训练写法均在此独立证明，不归为该文已证明的结论。

本 v1r1 保留原 v1 并修复独审指出的 own-policy 盒域与初态最优范围问题；当前待增量独立复核。未运行数学求解、模型、HIA、H 或 Git，实验与数值采用状态保持 null。
