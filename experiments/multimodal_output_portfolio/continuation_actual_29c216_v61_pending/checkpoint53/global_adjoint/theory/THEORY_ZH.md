# 概率 NDU 的有限时域、有限 fuel 全局参数伴随

状态：独立纸面推导，待 root 与独立同行审阅。本文没有运行任何数学求值器、项目、模型、native、H 或 Git；没有新的训练或推理 actual。父稿和同行结论的完整原字见 `PARENT_READSET.json`。

本文把已审单步概率 NDU 的两个 cotangent——子值方向的最优概率 `q`，以及名义 law 方向的有界量 `psi`——接成有限完整图上的精确反向式。结论允许同一参数同时影响许多节点、encoder 状态、控制 actor、事件概率、运行收益和终端值，但要求这些依赖确实进入同一可微计算合同。它不把 hard codec 的条件 surrogate 当作 hard 目标的导数，不把 Bellman 的逐状态最优 selector 当作一个共享神经 actor 已经可实现的策略。

## 1. 完整问题、时间和参数合同

### 1.1 有限有向无环图

令 `V` 为有限节点集，依赖箭头由当前节点指向其后继。节点带整数标签 `(n_v,k_v)`，分别表示剩余物理 flow 步数与剩余 reset fuel，满足 `0 <= n_v <= N`、`0 <= k_v <= K`。在本节的固定控制策略下，每个节点恰取以下一类：

1. **Stop**：没有后继，值为 `g_v(theta)`。
2. **Reset**：唯一后继 `r(v)`，`n` 不变、`k` 至少减 1，值为 `Y_{r(v)} - c_v(theta)`。`c_v >= 0` 是在当前时点支付的点费用。
3. **Flow**：有固定有限、非空原子索引 `i=1,...,d_v`，每个原子有固定后继 `s(v,i)`，其 `n` 至少减 1，`k` 不增加。不同原子可以指向同一后继。名义概率为 `p_v(theta)`，其分量非负且总和为 1。

所有潜在后继都在完整图内，包括当前名义概率或当前稳健概率为 0 的原子。不能仅因当前 `q_i=0` 就删除一个会在参数变化时开启的 law 坐标。每条依赖路径至多经过 `N` 个 flow 和 `K` 个 reset，之后终止；记 `L=N+K`。只允许节点编号改变、拓扑固定的重排。事件原子/动作合法集/后继身份的离散改变须另分支处理。

固定正数 `h_v`、固定偏好 `beta_v >= 0` 和固定 `gamma_v in (0,1]`。常用合同是 `gamma_v=(1+rho h_v)^(-1)`，`rho>=0`，但以下伴随证明只用这些量不随参数变化且 `gamma_v<=1`。定义

\[
Y_v(\theta)=
\begin{cases}
g_v(\theta),&v\text{ 为 Stop},\\
Y_{r(v)}(\theta)-c_v(\theta),&v\text{ 为 Reset},\\
\gamma_v\!\left(h_v\ell_v(\theta)+
G_{h_v,\beta_v,p_v(\theta)}
\bigl((Y_{s(v,i)}(\theta))_i\bigr)\right),&v\text{ 为 Flow}.
\end{cases}                                                    \tag{1}
\]

`ell` 是有符号运行效用率；若合同使用非负运行费 `f`，则在 `ell` 中加入 `-f`。式 (1) 明确把 `h ell` 和单步 continuation 一起乘 `gamma`。把费用改为 `h ell + gamma G` 是另一目标，梯度中的费用系数也会改变。Reset 点费不乘额外 `gamma`，也不消耗一个 `h`。终端 `n=0` 可继续按有限 fuel 做合法 reset 后 Stop，或合同预先禁止终端 reset；两者不能混同。

取固定初始概率 `nu_v >= 0`、`sum_v nu_v=1`，其非零项是已声明的初始节点。全局目标为

\[
J(\theta)=\sum_v\nu_vY_v(\theta).                              \tag{2}
\]

不同初始节点可以合并进入同一后继。本文不要求树，只有完整 DAG 和上述路径长度界。

### 1.2 可微性和真实参数路径

首先固定一个参数点及其邻域，假设 `g_v,c_v,ell_v,p_v` 是同一有限维参数 `theta` 的 C1 函数，且其值与梯度来自当前完整合同。`h,beta,gamma` 在本稿主定理中固定。只要 actor `a_v=pi_theta(x_v(theta))` 在同一合法域内可微，它可以并入这些函数；其 encoder、状态、历史和 actor 链式导数都必须包含，不能把变化的 `x_v` 当成常数。

这些函数允许共享任意参数和上游计算。这里写 `D_theta p_v` 是它对外部参数的完整导数，不是把共同 encoder 输出停梯度后的局部偏导。实现时也可以把所有 primitive 的 cotangent 一次送入合并后的物理/encoder 计算图，累加共有节点的 seeds 后反传；两种数学表示相同。若 primitive 还读入未来 `Y` 或一个隐式训练解，必须把那些依赖显式加入图，或另证隐式导数。本稿的简单局部矩阵不适用于遗漏了这类反馈的接口。

需要一个共同有限值盒 `[a,b]`，覆盖所讨论参数邻域中**当前策略自己的全部后继值**。这不是“两个最优值数组均在盒内”就能替代的条件。一个不依赖最优性的充分条件是：整个图上 `|g|<=G0`、`|ell|<=L0`、`0<=c<=C0`、`h_v<=hbar`。由于下述 `G` 把输入值保持在其最小值与最大值之间，可逆拓扑归纳得到

\[
|Y_v|\le G_0+K C_0+N\bar h L_0.                              \tag{3}
\]

这个盒也适用于一个会付负效用、从不及时 Stop 的固定策略。若使用更紧的逐节点盒，须说明其完整 own-policy 范围。共同盒条件的必要区别来自父同行已经关闭的 LS-B01；本稿不重新引入该范围错误。[P1 §6、§6.2；P2]

## 2. 单步 `(q,psi)` 与联合一阶微分

### 2.1 概率约束与闭式 cotangent

对固定 `h>0,beta>=0`、概率 `p` 和有限实值向量 `v`，定义

\[
\begin{split}
K_p(q)&=\sum_{p_i>0}\frac{(q_i-p_i)^2}{p_i},\\
G_{h,\beta,p}(v)
&=\min_{\substack{q\ge0,\ \sum_iq_i=1,\ q\ll p\\K_p(q)\le h\beta^2}}
\left\{\sum_iq_iv_i+h\beta-\sqrt h\sqrt{h\beta^2-K_p(q)}\right\}.
\end{split}                                                   \tag{4}
\]

`q << p` 意味着 `p_i=0` 时 `q_i=0`，绝不计算 `0/0`。每个候选在 `v` 上的斜率为概率，且取 `q=p` 时罚项为 0；所以 `G` 保序、现金平移、对 sup 范数非扩张，并位于 `min(v)` 与 `max(v)` 之间。`beta=0` 时唯一可行点为 `q=p`，`G=p dot v`。

`beta>0` 时最优 `q*` 唯一且严格在 Pearson 球内。置

\[
\alpha=\sqrt{\beta^2-K_p(q^*)/h}>0,
\qquad w_i=[1+\alpha(c-v_i)]_+,
\qquad q_i^*=p_iw_i,                                         \tag{5}
\]

其中 `c` 由 `sum_i p_i w_i=1` 唯一确定。令 `D=b-a`，父定理给出

\[
\frac{\beta}{\sqrt{1+D^2/(4h)}}\le\alpha\le\beta,
\qquad a\le c\le b.                                         \tag{6}
\]

使用稳定 gauge

\[
\psi_i=\psi_{\alpha,c}(v_i)
=c+\frac{1-[1+\alpha(c-v_i)]_+^2}{2\alpha}
=\begin{cases}
v_i-\frac\alpha2(c-v_i)^2,&1+\alpha(c-v_i)>0,\\
c+\frac1{2\alpha},&1+\alpha(c-v_i)\le0.
\end{cases}                                                   \tag{7}
\]

它在正部阈值处值和一阶导数都匹配，`partial_x psi=[1+alpha(c-x)]_+`。在名义零质量坐标也用式 (7) 计算法则开启方向的 cotangent，不能在那里用 `q/p`。在 `beta=0` 时定义 `psi=v`。

父稿已证明，不依赖最小正概率，

\[
a-\frac\beta2D^2\le\psi_i\le b,
\qquad \operatorname{osc}\psi\le C_{\beta,D}:=D+\frac\beta2D^2.
                                                                    \tag{8}
\]

`psi` 可以为负，通常既不和为 1，也不等于 `q`。把它加上同一个常数不改变 simplex 切向微分，但保存 ABI 应固定一个 gauge；本稿固定式 (7)。[P1 §2–5]

### 2.2 联合微分及概率边界

**引理 1（单步联合微分）。** 在上述固定 `h,beta` 条件下，对可行的一阶变化 `dv,dp`、`sum_i dp_i=0`，

\[
dG=\sum_iq_i^*\,dv_i+\sum_i\psi_i\,dp_i.                     \tag{9}
\]

在 simplex 边界，式 (9) 首先是沿可行曲线的单侧导数。若 `theta` 位于开参数域，`p(theta)` 是取值于 simplex 的 C1 映射，零坐标处 `D_theta p_i=0`，式 (9) 给通常的参数梯度。它不声称存在向 simplex 外任意方向的唯一梯度。

**证明。** `beta=0` 直接微分 `p dot v`。`beta>0` 时，父稿的共同紧对偶域给

\[
G=\max_{\alpha_-\le t\le\beta,\ a\le z\le b}
\left[h\beta-\frac{h\beta^2}{2t}-\frac{ht}{2}
+\sum_i p_i\psi_{t,z}(v_i)\right],                            \tag{10}
\]

其中可在整个局部值盒选同一个正 `alpha_-`。最优 `(t,z)=(alpha,c)` 唯一且随 `(p,v)` 连续：任何收敛参数列的最优点子列由紧性可提取极限，该极限最优，唯一性消除子列差异。目标对 `(p,v)` 有连续一阶导数，包括正部阈值，因为式 (7) 是 C1。比较新旧最优点两侧的目标，使用共同紧集上的一阶展开，夹出包络导数。对 `v_i` 的导数是 `p_i w_i=q_i*`，对 `p_i` 的导数是 `psi_i`，即 (9)。此证明允许 `p_i=0` 的可行开启方向，不用支持固定或 `p_i` 正下界。开参数域的非负 C1 函数在零值处导数为 0，给最后一项说明。证毕。

本引理只消去最优内层变量的**一阶**导数。它没有证明 `q,alpha,c` 在支持切换处二阶可微，也没有授权在 Hessian 中忽略它们的变化。若只保存了近似 `q,psi`，所得是近似 seed，误差需第 7 节的独立预算。

对于全正 softmax law `p_i=exp(z_i)/sum_j exp(z_j)`，由原 Jacobian 得

\[
dG=\sum_iq_i^*dv_i+
\sum_i p_i\left(\psi_i-\sum_jp_j\psi_j\right)dz_i.            \tag{11}
\]

式 (11) 的中心化 law seed 与子值 seed `q*` 不可互换。对固定经验概率，第二项准确为 0，而不是遗漏了一条必需导数。

## 3. 完整图的局部微分与精确反向伴随

对每个 flow，在其**当前自己的后继值**处计算 `q_v,psi_v`。把所有 `Y_v` 排成列向量，依赖方向按拓扑排列。定义非负矩阵

\[
A_{vw}=\begin{cases}
0,&v\text{ 为 Stop},\\
\mathbf1\{w=r(v)\},&v\text{ 为 Reset},\\
\gamma_v\sum_{i:s(v,i)=w}q_{vi},&v\text{ 为 Flow}.
\end{cases}                                                   \tag{12}
\]

重复目的节点的原子质量相加，不能任选一条覆盖另一条。每行和分别为 `0,1,gamma_v`，所以 `A` 次随机且 `A^(L+1)=0`。对一个参数方向 `u`，定义局部项

\[
b_v[u]=\begin{cases}
Dg_v[u],&v\text{ 为 Stop},\\
-Dc_v[u],&v\text{ 为 Reset},\\
\gamma_v\left(h_vD\ell_v[u]+\sum_i\psi_{vi}Dp_{vi}[u]\right),
 &v\text{ 为 Flow}.
\end{cases}                                                   \tag{13}
\]

由引理 1 及普通链式法则，完整图满足

\[
dY=b[u]+A\,dY,
\qquad dY=\sum_{j=0}^{L}A^j b[u].                             \tag{14}
\]

**定理 1（共享参数的精确全局伴随）。** 第 1 节条件下，定义

\[
\lambda=\nu+A^T\lambda,
\qquad
\lambda=\sum_{j=0}^{L}(A^T)^j\nu.                            \tag{15}
\]

则 `lambda` 唯一、非负，且

\[
\boxed{
\begin{split}
\nabla_\theta J={}&
\sum_{v\in\mathrm{Stop}}\lambda_v\nabla_\theta g_v
-\sum_{v\in\mathrm{Reset}}\lambda_v\nabla_\theta c_v\\
&+\sum_{v\in\mathrm{Flow}}\lambda_v\gamma_v
\left(h_v\nabla_\theta\ell_v+
\sum_i\psi_{vi}\nabla_\theta p_{vi}\right).
\end{split}}                                                  \tag{16}
\]

**证明。** 式 (14) 的有限和是 `(I-A)` 的精确逆，不需要范数严格小于 1。将左边乘 `nu^T`，移动有限矩阵和，得到 `DJ[u]=lambda^T b[u]`，对所有方向成立即为 (16)。唯一性同样由幂零性得出。共享参数没有额外限制：某个 encoder 参数出现在许多 `g,c,ell,p` 中时，式 (16) 就把所有相应贡献相加。证毕。

实现中的反向过程是：初始 `lambda += nu`；按与求值相反的依赖顺序，将 flow 的 `lambda_v gamma_v q_vi` 加到每个 child；reset 将 `lambda_v` 加到其唯一 child；同时给局部 `ell,p,c,g` 送式 (16) 的 seeds。先汇聚同一 child/encoder/owner 的全部贡献再执行其真实 VJP，或按线性可加的原 ABI 分别执行并求和，都要有完整关系证明与真实调用费用。

`lambda,q,psi` 在参数变化时也会变化。但求一阶梯度时不在式 (16) 上再额外添加 `Dlambda` 或 `Dq`：它们已经是计算 `DJ` 时使用的当前 Jacobian/包络系数。把本式当成另一个待直接微分的前向标量会重复计数。二阶导数则是另一问题。

若初始权重也随参数变化，精确扩展为

\[
DJ[u]=\sum_vY_vD\nu_v[u]+\lambda^Tb[u].                       \tag{17}
\]

`sum Y Dnu` 是初始任务重加权贡献，不等于生成质量或固定任务值提高。本稿后续主界保持 `nu` 固定。

## 4. `q` 倾斜的贴现占用解释

在当前固定参数和控制下构造一个辅助有限链：初始节点按 `nu` 选择；flow 以 `q_vi` 选择事件原子并进入其 child；reset 确定性转移；Stop 终止。每经过 flow，把累计系数乘 `gamma_v`；reset 不增加贴现。令 `D_before(v)` 为到达节点前所有 flow 贴现的乘积。

**定理 2（伴随是稳健倾斜占用）。**

\[
\lambda_v=\mathbb E_q\left[D_{\rm before}(v)
\mathbf1\{\text{访问节点 }v\}\right].                        \tag{18}
\]

对 DAG 中合并的历史，式 (18) 是各条到达路径之和，不是仅保留第一个父节点。

**证明。** 任意从初始节点到 `v` 的路径贡献为其初始概率、各 flow 的 `q`、各 flow 的 `gamma` 的乘积；reset 贡献因子 1。按路径长度求和恰等于式 (15) 的矩阵幂展开。DAG 无重复访问，且所有路径有限，求和与期望均为有限运算。证毕。

该辅助链是对当前风险最优概率的敏感性解释，不是声称真实世界已按 `q` 采样，也不是外层模态份额或 nominal `p` 的普通访问率。一般必须分别保存 `p` 和 `q`。

路径上最多 `N` 个 flow、`K` 个 reset、一个 Stop，且贴现不大于 1，故

\[
\sum_v\lambda_v\le N+K+1,\quad
\sum_{\rm flow}\lambda_v\le N,\quad
\sum_{\rm reset}\lambda_v\le K,\quad
\sum_{\rm stop}\lambda_v\le1.                                \tag{19}
\]

若所有 flow 使用同一 `gamma`，记 `S_N=sum_{j=0}^{N-1}gamma^j`，`S_0=0`，则更精确地

\[
\sum_{\rm flow}\lambda_v\gamma\le\gamma S_N,
\qquad \sum_{\rm flow}\lambda_v\gamma h\le h\gamma S_N.       \tag{20}
\]

证明只需沿每条路径枚举第 `j+1` 个 flow：其前系数是 `gamma^j`，不受中间 reset 数量影响，再取期望。无贴现时 `S_N=N`。Stop 可能提前发生，因此它的系数不能统一写成 `gamma^N`。

## 5. 有限 `N/K` 的梯度和值传播界

以下给可以实际登记的充分条件，不把“有限图”本身当成计算过全部原生误差。

### 5.1 全局一阶大小界

给参数空间任意范数及其对偶范数，假设所有当前策略 primitive 的完整导数满足

\[
\|Dg_v\|\le B_g,\quad \|Dc_v\|\le B_c,\quad
\|D\ell_v\|\le B_\ell,\quad
\sup_{\|u\|\le1}\tfrac12\sum_i|Dp_{vi}[u]|\le B_p.           \tag{21}
\]

令 `beta_v<=B`，所有实际 own-child 值在同一宽度 `D` 的盒内。因 `sum_i Dp_i[u]=0`，减去 `psi` 最大最小的中点，得

\[
\left|\sum_i\psi_i Dp_i[u]\right|
\le\operatorname{osc}(\psi)\,\tfrac12\|Dp[u]\|_1
\le C_{B,D}B_p\|u\|.                                       \tag{22}
\]

在公共 `h,gamma` 下，将 (22) 代入 (16)，再用 (19)–(20)，得到

\[
\boxed{\|\nabla J\|_*
\le B_g+K B_c+\gamma S_N\left(hB_\ell+C_{B,D}B_p\right).}     \tag{23}
\]

不同节点 `h_v,gamma_v` 时，保留式 (16) 各项的实际占用加权上界即可；不能把任意不同贴现简单替换成某个平均值。`B_p=0` 时只剩合法的 value/fee 路径。式 (23) 不证明一步梯度优化必定改善目标；还须步长、可行域、真实函数评价或相应光滑常数。

### 5.2 两模型或两个参数点的值误差

比较相同图、相同固定控制、相同 h/beta/gamma、相同初始 `nu` 的两套 primitive。设 Stop/点费/运行率绝对误差分别至多 `epsilon_g,epsilon_c,epsilon_ell`，对应 law 的 TV 差至多 `epsilon_p`。对每个 law 比较，至少一套被比较的完整 own-child 向量在所声明宽度 `D` 的盒内，且使用对应共同 `B`；另一向量可先由同 law 的全空间非扩张处理。

逆拓扑归纳使用

\[
E_{n,k}\le\max\left\{
\epsilon_g,\ E_{n,k-1}+\epsilon_c,
\gamma\left(E_{n-1,k}+h\epsilon_\ell+C_{B,D}\epsilon_p\right)
\right\},                                                    \tag{24}
\]

其中只保留实际合法的分支，得到

\[
\boxed{|J-\widehat J|\le
\epsilon_g+K\epsilon_c+
\gamma S_N\left(h\epsilon_\ell+C_{B,D}\epsilon_p\right).}     \tag{25}
\]

**证明。** Stop 直接给 `epsilon_g`。Reset 给 child 误差加 `epsilon_c`。Flow 先在一个固定 law 下换 child，再在一个固定 child 下换 law；父稿 TV 界和同 law 非扩张给 (24)。将右边候选界代入：reset 减少 k 正好释放一个 `epsilon_c`；flow 减少 n，且 `gamma<=1` 不增加 Stop/reset 的现有上界，`S_n=1+gamma S_{n-1}`；最终 root 概率混合不增 sup 误差。证毕。

对完整 Bellman max，上述值比较也成立，只要每个合法动作都满足同一误差合同：有限/紧控制集上的 `max/sup` 对统一误差非扩张。但这不会自动给某个部署策略的 own-policy 误差；部署需它自己的值盒和完整节点的 Bellman-gap 条件。[P1、P2]

Reset 完全相同则 `epsilon_c=0`，没有额外 `K` 误差项。Stop 在多个可停止层出现，它的差不能无条件乘 `gamma^N`。如果整个任务禁止提前 Stop、所有路径恰经过 N 个 flow，才可另用更精确的终端贴现。

## 6. 从固定策略到动态控制的适用边界

### 6.1 可微的共享 actor

对于在固定合法动作域内输出真实连续份额的 actor `a_v=pi_theta(x_v(theta))`，将其代入当前节点的真实 `p,ell,g,c` 以及物理后继参数链，式 (16) 就包含 actor 和 encoder 的共同梯度。应保留 simplex 约束和全部 state/time/budget/Stop/reset 合法性；不能让求导临时进入非法动作再解释为同一策略。

真实后继状态若由 `x_child=F_i(x_parent,a_v,theta)` 生成，必须计算 `D_theta Y_child` 中该状态变化的链式项。固定事件索引不意味着固定实际状态。实现可用完整 retained forward graph 反传，不能用“相同 seed”“actor 标签”或头部名义维度代替这条链。

本节没有外层离散 max，actor 参数属于待优化对象，因此**不能**援引最优控制包络定理来丢掉 `D_theta a_v`。共享 actor 的可实现策略类可能严格小于逐节点独立选择动作的 Bellman 策略类。

### 6.2 精确 Bellman 值的唯一最优分支

现在另定义 `Y_v*(theta)=max_a Q_va(theta)`，其中 `Q` 使用相同的 own-child 最优递推，合法动作集合不依赖 theta，且 Stop/reset/flow 均按第 1 节原时序定义。

若每个需要的节点是有限动作集，并且在基点有唯一最优动作、所有下游函数满足前述可微条件，则连续性给局部严格 gap，最优分支保持不变。沿这个分支用式 (16) 得到 `grad J*`。这是环境/模型参数对已求得最优值的导数，不是任何尚未求得该分支的共享 actor 自动获得的梯度。

若动作集紧且固定，`Q_va` 对 `(theta,a)` 连续、对 theta 的导数连续且局部一致有界，并在各节点有唯一最优 `a*`，同样的最优点两侧夹逼给 Danskin 导数。可把 `a*` 固定在当前值求偏导，无需假设最优动作映射本身可微，也无需其位于动作集合内部。依赖 theta 的动作可行域、未资格的 argmax 近似和非紧动作域都不被这一结论覆盖。

### 6.3 离散并列只能给方向选择

有限动作集在基点出现并列时，设 `A_v*` 为全部最优动作。沿给定可行方向 u，完整方向导数由逆拓扑递推

\[
D_uY_v^*=\max_{a\in A_v^*}
\left\{b_{va}[u]+\sum_w A_{va,w}D_uY_w^*\right\}.            \tag{26}
\]

Stop 的右式为 `Dg`，reset 为 `Dchild-Dc`。证明是有限 max 的一阶展开与下游递推；非活动动作有严格值 gap，不会在充分小的正扰动中成为最大值。活动动作内的 child 系数非负，保存原风险递推。

方向 u 可以改变选中的活动动作。`max(0,theta)` 在 theta=0 的方向导数为 `max(0,u)`，没有一个线性梯度同时表示全部方向。任意固定 tie-break 的梯度只是该分支的梯度；除非活动分支的完整导数一致，不能称其为原 max 目标的普通梯度。紧连续动作集在并列情形需另用方向包络条件，不能只凭唯一情形的证明外推。

### 6.4 随机化 actor 的两个不同目标

若合同定义 `Qbar=sum_a pi(a)Q_a`，导数含 `sum_a Q_a Dpi(a)` 和 `sum_a pi(a)DQ_a`。若合同把动作与事件合并成一个名义 law `p(a,i)=pi(a)p(i|a)` 后应用一个 `G`，则必须对该 joint law 用式 (9)。非线性风险下这两个目标一般不同。把一者的梯度放到另一者，或把直通估计器叫作离散 hard 选择的精确导数，都不由本定理支持。

## 7. 保存近似 `q/psi` 后，什么误差才能传到全局梯度

本节是条件式数值合同。它不证明任何现有 native VJP、保存 root enclosure 或有限差分已经满足这些条件。

在同一有限图、同一已固定控制分支上，设近似矩阵 `Atilde` 保持同一依赖稀疏结构、非负和每行和至多 1；原 A 也满足这些条件。由原图，二者的 `(L+1)` 次幂都为 0。令

\[
\delta_A=\|A-\widetilde A\|_\infty
=\max_v\sum_w|A_{vw}-\widetilde A_{vw}|.                      \tag{27}
\]

这里矩阵范数是行绝对和范数；不是只比较每个元素而不乘行数。若仅 flow 的 q 有误差、gamma 精确，则该行差至多 `gamma_v ||q_v-qtilde_v||_1`，把多个原子合并为同一 child 不增加此界。

令 `b_v[u]=<b_v_vector,u>`，近似局部向量为 `btilde_v_vector`，并有

\[
\max_v\|b_v^{\rm vector}\|_*\le B_b,\qquad
\max_v\|b_v^{\rm vector}-\widetilde b_v^{\rm vector}\|_*
\le\epsilon_b.                                               \tag{28}
\]

**定理 3（有限图伴随的有条件数值界）。** 用同一初始 nu，精确解两个有限伴随和后，

\[
\|\lambda-\widetilde\lambda\|_1
\le\frac{L(L+1)}2\delta_A,                                  \tag{29}
\]

\[
\boxed{\left\|\nabla J-
\sum_v\widetilde\lambda_v\widetilde b_v^{\rm vector}\right\|_*
\le\frac{L(L+1)}2\delta_A B_b+(L+1)\epsilon_b.}              \tag{30}
\]

**证明。** 对任意 j>=1，非交换矩阵恒等式

\[
A^j-\widetilde A^j
=\sum_{t=0}^{j-1}A^{j-1-t}(A-\widetilde A)\widetilde A^t
\]

以及两矩阵所有幂的行范数至多 1，给 `||A^j-Atilde^j||_infty<=j delta_A`。将 j=1,...,L 求和，左乘概率行向量 nu，给 (29)。再将梯度差分成 `(lambda-lambdatilde)^T b` 与 `lambdatilde^T(b-btilde)`，使用 `||lambdatilde||_1<=L+1`，给 (30)。证毕。

若误差只在 psi，且 primitive `Dp` 精确，同一节点的局部误差满足

\[
\|b_v-\widetilde b_v\|_*
\le\gamma_v B_p\operatorname{osc}(\psi_v-\widetilde\psi_v).   \tag{31}
\]

这允许相差常数的 gauge 给出相同 law 梯度。完整误差还必须计入 child/状态误差对 q、psi 的影响，以及 primitive 概率/收益/费用/终端 VJP 的数值误差；式 (31) 不能代替它们。若实现计算伴随累加本身也有误差，其最终向量误差须另外加入 (30)。

近似 q 若只给逐坐标区间，尚未给非负、和为 1 的实际点或直接区间矩阵论证，就不能套用次随机矩阵的这一证明。某个正 beta 的 Q96 根下端点恰为 0 时，含除根的 seed 不应默填 0；须保存未资格状态、细化区间或用另一个已经证明的非奇异表示。有限差分吻合、窄 value 区间或单步 root 验证，都不会单独证明 `epsilon_b`。

当控制来自近似 argmax，(30) 只比较已明确相同的分支。接近外层 max 并列时，value gap 很小并不强迫梯度接近；例如两个分支 `theta` 与 `-theta` 在 0 处值相同而导数相反。应保留第 6.3 节方向选择，或另有严格 margin 与完整误差证据。

## 8. 物理 `h` 缩放与纯 jump 的独立率导数

### 8.1 有限 h 中确切的 rate 路径

在一个 flow 的固定物理步长 h，取单个 stay 原子与若干 jump 原子：

\[
p_0=1-h\Lambda,\qquad p_j=h\lambda_j,\qquad
\Lambda=\sum_j\lambda_j,\qquad h\Lambda<1.                   \tag{32}
\]

这些是完整联合事件目的状态的强度，不以同一个随机 seed 名称代替实际 joint law。h 固定而 lambda 随参数变动时，式 (9) 的 law 项**精确**变成

\[
\sum_i\psi_iDp_i[u]
=h\sum_j(\psi_j-\psi_0)D\lambda_j[u].                        \tag{33}
\]

若 `sup_{||u||<=1}sum_j|Dlambda_j[u]|<=B_lambda`，则

\[
\tfrac12\|Dp[u]\|_1
=\tfrac h2\left(\left|\sum_jD\lambda_j[u]\right|
+\sum_j|D\lambda_j[u]|\right)
\le hB_\lambda\|u\|.                                       \tag{34}
\]

所以式 (23) 的 law 部分上界成为 `gamma S_N h C_{B,D} B_lambda`。当 `Nh<=T`，有 `h gamma S_N<=T`，该上界不因 h 变小而自动发散。这里必须有跨步长族一致的真实 rate Jacobian、值盒和其余 primitive 界。没有 h 因子的任意 per-step softmax Jacobian只得到 `S_N B_p` 级上界；这说明原界可能失去物理尺度控制，不是证明真实梯度一定发散。

`v_0` 是当前 finite-h 递推的 stay child 值，例如前一时间层的同状态值；不能把它误替换为同一层当前未知 `Y_v` 而制造未声明隐式环。式 (33) 没有把 finite-h 的最优 `q_j/h` 预先认成连续时间最优强度。

### 8.2 连续时间 jump 生成元自身的一阶式

下面直接证明生成元的局部公式，独立于任何 finite-h 梯度收敛。

固定 beta>=0、非负名义强度 lambda 和有限 jump 差值 r，令

\[
F_{\beta,\lambda}(r)
=\inf_{\substack{\mu\ge0,\ \mu\ll\lambda\\
N(\mu,\lambda)\le\beta^2}}
\left\{\sum_j\mu_jr_j+\beta-
\sqrt{\beta^2-N(\mu,\lambda)}\right\},
\quad
N=\sum_{\lambda_j>0}\frac{(\mu_j-\lambda_j)^2}{\lambda_j}.
                                                                    \tag{35}
\]

在 beta>0 时，父统一生成元定理给唯一最优强度和唯一 alpha>0：

\[
\mu_j^*=\lambda_j[1-\alpha r_j]_+,
\quad \alpha^2+\sum_j\lambda_j\min\{\alpha r_j,1\}^2=\beta^2,
\quad
\frac\beta{\sqrt{1+\sum_j\lambda_jr_j^2}}\le\alpha\le\beta.
                                                                    \tag{36}
\]

定义稳定率 cotangent

\[
\chi_\alpha(r)=\frac{1-[1-\alpha r]_+^2}{2\alpha}
=\begin{cases}
r-\frac\alpha2r^2,&1-\alpha r>0,\\
\frac1{2\alpha},&1-\alpha r\le0.
\end{cases}                                                       \tag{37}
\]

**命题 4（生成元的直接率导数）。** 固定 beta>0，在任一有界 lambda/r 邻域，沿可行方向有

\[
dF=\sum_j\mu_j^*\,dr_j+\sum_j\chi_\alpha(r_j)\,d\lambda_j.   \tag{38}
\]

零名义强度处是可行单侧 law 导数。beta=0 时 `F=sum lambda_j r_j`，取 `mu*=lambda,chi=r` 即得到该通常双线性微分。

**证明。** 对 alpha>0，根式的支持函数表示给一个全局下界；逐坐标完成严格凸二次项的最小化得

\[
\min_{\mu_j\ge0}\left\{\mu_jr_j+
\frac{(\mu_j-\lambda_j)^2}{2\alpha\lambda_j}\right\}
=\lambda_j\chi_\alpha(r_j)\quad(\lambda_j>0).
\]

零 lambda 坐标按 `mu=0` 删除，右边仍为 0。用 (36) 的最优点，二次下界与根式同时取等，故

\[
F=\max_{\alpha>0}
\left\{\beta-\frac{\beta^2}{2\alpha}-\frac\alpha2
+\sum_j\lambda_j\chi_\alpha(r_j)\right\}.                   \tag{39}
\]

在有界参数邻域，(36) 给共同正下界，故可限制为共同紧 alpha 区间。父定理的严格递增标量方程给唯一 alpha，其在包括零 lambda 的边界连续。函数 chi 对 r 为 C1，导数为 `[1-alpha r]_+`。与引理 1 相同的紧包络夹逼给 (38)，无需对最优强度求导。beta=0 另算。证毕。[P3 §2、§4]

若 `|r_j|<=R`，正部分支直接给 `|chi|<=R+beta R^2/2`；截断分支有 `r_j>=1/alpha`，因而 `0<1/(2alpha)<=r_j/2<=R/2`。于是两分支统一满足同一有界式。`mu_j*=0` 时，`dr_j` 项为 0，而 `chi d lambda_j` 项仍可能非零；不要把零最优 jump 强度误判成 law 完全不敏感。

### 8.3 本稿没有交换极限与求导

父 P3/P4 已给有限步值的一致性及有限 fuel 网格值收敛。那些命题没有提供本稿 finite-DAG 梯度到连续时间策略梯度的统一极限。即使 `f_h(theta)=h sin(theta/h)` 一致趋于 0，`f'_h(0)=1`，而极限函数的导数为 0；单凭值收敛不能交换求导。这个纸面反例没有被程序执行。

要证明连续时间全局敏感性，至少还要控制随 h 变化的完整 Jacobian/内层 cotangent、状态近似、最优动作/接触区切换，以及可积占用和费用误差。第 (38) 式是直接生成元导数，不是这些全局条件的替代。本文也没有宣称 h 或 beta 可自由训练；若它们变化，(1) 会额外出现 `Dgamma`、`ell Dh`、`partial_h G Dh`、`partial_beta G Dbeta`，并且物理 law/图时钟可能同时变化。beta=0 的变化应另给合法右导数，不能代入正 beta 的含根分母表达。beta 降低导致自报效用上升不等于固定偏好下任务改进。

## 9. 数据预测 law、受控 law 与合法的固定经验 p 训练

这里有三种不同合同，梯度公式不能消除它们的语义差异。

**固定经验分布。** 给定冻结样本/完整 census 及固定经验权重 p，theta 改变其 encoder 输出或值 `v_i(theta)`，则目标确为 `G_p(v(theta))`，其精确梯度是 `sum q_i Dv_i`。law 项为 0 完全合法。虽然样本权重固定，取值随机变量的分布仍可因 `v(theta)` 改变。本文不因某个现有 trainer 没有训练 p 就判它错误；只要求其 value VJP 与所声明目标一致。

**真实受控生成 law。** 若 theta/actor 实际改变事件抽样机制、joint kernel 或环境控制转移，且保存了其真实概率及参数路径，(16) 的 law 项是目标的真实组成。共同事件要有完整联合原子和对应概率，不能把两个独立边际或相同 seed 名称当作已证明的 joint law。

**预测固定外部数据的 law。** 如果 p_theta 只是预测器，而 theta 不改变被评估的真实环境概率，单独最大化 `G_{p_theta}(v_theta)` 可以通过改写自报概率获益。一个完全有限的反例是 beta=0、真实结果值 `(0,1)`、真实概率 `(1/2,1/2)`，但预测器输出 `(1-s(theta),s(theta))`，其中 s 严格增加。预测效用 s 上升，真实期望仍为 1/2；没有生成质量改进。稳健内层 `q` 不是一个数据校准证明。

因此预测 law 应另有数据目标、proper loss、约束或独立校准证据，并保留其样本生成机制和评估域。选用了 proper loss 本身也不等于有限样本已经达到条件校准；adaptive 训练的误差事件要有同时覆盖，模型/source generation 改变后不能无条件沿用旧 iid 概率保证。[P1 §7、§9]

若物理表示、hard codec、target matching 或动作合法性含离散阈值，先说明是在固定分支邻域求真实导数，还是仅对可微 surrogate 求导。冻结 hard quality 再求 `q/psi` 的条件梯度一般不是原 hard codec 端点质量的参数导数。原 paid-J/Stop/费用和完整端点接受门应独立保留。

## 10. 纸面一致性检查与可实现 seed 合同

本节是代数检查与未来接口，不是运行结果。

1. **beta=0**：`q=p,psi=v`，(16) 退化为普通概率递推的 value 与 law 两项；全正 softmax 给中心化的 `p_i(v_i-E_p v)`。
2. **相同 child 重复**：两个原子指向同一节点 w 且其值相同，`G(Y_w,Y_w)=Y_w`；汇聚系数为 `gamma sum q=gamma`，law 项为 0，不能把两个原子各当完整概率重复计费。
3. **reset 在 flow 之后**：若 root flow 的两个 child 都是 reset，后面终端值为 `g_i`、点费为 `c_i`，则
   `DJ=gamma[h Dell+sum_i q_i(Dg_i-Dc_i)+sum_i psi_i Dp_i]`。
   `-gamma q_i Dc_i` 的 gamma 来自先前 flow，reset 自身不再乘一次 gamma。
4. **reset 在 root**：若 root 先付 c 再进入某 flow，根费用 seed 为 `-1`；没有先前贴现。两种时序不能互换。
5. **所有后继同时加同一可微常数**：`G` 的 value 导数对该常数为 1，来自 `sum q=1`；当所有后继值完全相同时，psi 也相同，任何合法 `sum dp=0` 的 law 项为 0。
6. **概率边界**：`p_i=0` 强制 `q_i=0`。可行单侧开启坐标仍用式 (7) 的 psi；不能通过令 `q_i/p_i=0` 求出该 seed。
7. **外层并列**：采用 (26) 的方向递推，保留全部活动动作；一个任意固定 tie-break 不能冒称全局梯度。
8. **N=0/K=0**：有限和与 S0 按定义取空；Stop 或合法有限 reset 链仍适用，无 `1/(1-gamma)` 在 gamma=1 的除零。

未来实现应逐节点保存以下完整关系：

| 对象 | 必需内容 | 在伴随中的用途 |
|---|---|---|
| 图/状态 | node id、n/k、kind、合法动作及选中动作、每个原子 child、实际 parent/state/owner 身份 | 证明完整 DAG、时间/fuel、重复 child 汇聚与同一物理状态 |
| Flow primitive | 固定 h/beta/gamma、完整 p、own child 值、运行率及真实参数源 | 绑定式 (1)，不把最优 child 偷换进固定策略 |
| 单步最优解 | q、alpha/c、稳定 gauge 的 psi，或其完整已资格区间 | 区分 value 与 law seeds，保留 p0/beta0/阈值状态 |
| 初始任务 | 固定 nu 原字；若另训 nu 则独立保存其路径 | root seeds 和重加权贡献，不改任务归因 |
| 反向记录 | 汇聚后的 lambda、child seeds、ell/p/logit/c/g seeds | 独立核 (12)–(16)，不第三重跑原求解器 |
| 共享参数图 | 每个 primitive 到实际 encoder/W/actor/state 的完整 VJP/JVP、owner/one-use/费用 | 证明这些是完整导数，不仅头部标签 |
| 误差与选择 | q/psi/VJP/累加误差，严格 action margin 或并列方向合同 | 决定可声明精确/有界/未资格；不由 value 窄区间代替 |

节点合并必须有相同物理状态与未来合同的证据。仅显示值相同不够，因为不同历史可有不同参数导数；无此证据应保留不同历史节点再共享同一参数 owner。seed 下传给已有接口之前还须满足其实际 dtype、word、shape、费用、target-release 和失败不可重放合同。本稿没有新 native 资格、调用次数、资源 normal 或安装执行。

## 11. 已证明范围与明确未证明范围

已在声明条件内证明：联合 `(q,psi)` 微分的有限图链式法则；共享参数精确反向；q 倾斜贴现占用；有限 N/K 的梯度大小、值误差与有条件近似梯度界；固定/可微 actor、唯一 Bellman 分支及离散并列方向的区别；固定 h 的真实 rate 路径与生成元直接率导数。

本稿没有证明：一个给定共享神经 actor 达到全局 Bellman 策略类；非凸训练全局最优；hard codec 全域可微；真实四模态状态抽象充分；预测 law 已校准；任何 native VJP/primitive 误差已资格；任意 h 网格的梯度极限或连续时间反馈训练取得；部署、实际性能或目标提升。

本稿的有限 N/K 是数学路径深度，不是任何现有 H 请求、q-step、返回文件或模型调用的预算。后继实际必须另给完整 source、输入/参数 generation、上下文/owner、normal、source-before/after、实际正负例和独立保存 reader。本文的 actual 与外部执行准入均保持 null。

## 12. 完整已读来源

本文只有以下已完整读取的父文本与身份文件，没有把未读文献摘要当作本题证明：

- **P1**：`ndu_root/probability_ndu_law_stability_v1r1/THEORY_ZH.md`，24,115 B，SHA256 `e16563927e597f0f02d76fd9d3647365ce18a50fc419fe437cad98440278e3b7`。本稿继承单步共同紧对偶、稳定 psi、TV 界及修正后的 own-policy 范围；完整 MF 和 handoff 同存。
- **P2**：`ndu_theory/probability_ndu_law_stability_v1r1_peer/CLOSURE_ZH.md`，7,180 B，SHA256 `de0e29395ff7c95bf8a1eef47b25ebc93dea2fe84c5c115777753e40429913ff`；并存完整 FINAL_BINDING、peer 勘误和 handoff。其条件式纸面准入不等于本新稿已获同行批准。
- **P3**：P1 provenance 中 `UNIFORM_HYBRID_THEORY.original.md`，9,687 B，SHA256 `1b5c251fcf124b61d08bc3443c1c7ad513c34c05971b9e7f3ae7e8ecd46c7d71`。本稿使用其正部强度解和唯一标量根的纸面定理，不运行该根。
- **P4**：P1 provenance 中 `FINITE_FUEL_QVI.original.md`，13,639 B，SHA256 `91139ea62134e40a4db6ce288d78b55143e646a7fb16500187763e1efe0d51b2`。本稿保持其 flow/同层 reset/Stop 时序，并明确值收敛不替代梯度极限。

全部 9 件原文身份与原路径在 `PARENT_READSET.json`。包内没有候选数学程序，也没有实际数值样例计算；文件元数据/JSON/ZIP 完整性核验与数学推导分开记录。
