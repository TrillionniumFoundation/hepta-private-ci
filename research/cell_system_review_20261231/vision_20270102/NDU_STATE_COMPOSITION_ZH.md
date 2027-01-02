# NDU 目标下的 Cell 状态压缩与时间组合

日期：2027-01-02。状态：固定源码核验与有限模型研究推导；不修改既有核，不报告新的训练或运行资格，不构成生产采用或 RSI 改善证据。

## 1. 结论与来源边界

**Cell 可以压缩状态，但必须保留所注册 NDU 算子需要的条件分布与控制语义。** 只保留平均收益，或在当前 critic 上对齐两个矩，不能普遍保留以后递归评价的价值。本补充把有限线性 MDP 的分析推进到仓库实际实现的一种非线性 moment-NDU profile；不宣称它覆盖所有 NDU、FBSDE 或真实神经网络状态。

固定仓库为 TrillionniumFoundation/hepta-private-ci，commit 为 142afe5d3e953cdae01d5d0717ed2838a6ac5a1e。完整 UTF-8 源已保留；每份文件的 Git blob SHA-1 均经重算并与连接器返回值一致。文件长度、SHA-256、URL 和 blob 见 [NDU_STATE_SOURCE_MANIFEST.json](NDU_STATE_SOURCE_MANIFEST.json)。源码是本次公式的直接依据；源论文摘要、文档状态和函数名称都不代替实现正确性证明。

| 层次 | 固定来源及 Git blob | 实际含义 |
|---|---|---|
| 一般分析目标 | [NDU_FBSDE_SPEC.md][spec]；be04f02fbc5e509ef0076bce890f1584e7bd6d5d | 有偏好、资源、噪声敏感度和终端条件的 FBSDE 规范；文档完成不等于实现完成 |
| 确定性基线 | [recursive.rs][recursive]；f1f6a1011060ce3bdf66bc71989fe11b3bfbc259 | 有限时域、标量、零噪声 Q32 递推 |
| 本文非线性核 | [moment_ndu.rs][moment]；c51ff48aa0def707e826a12936906587c948046b | 有界值域、计数分布和隐式矩风险备份；点估计没有完整浮点误差界 |
| 单独的准入版本 | [moment_ndu_range_v2.rs][range]；da634423c5ab0fb0b561e68a601175fb361e1d2e | 保留 V1，另行识别 V2 profile |
| 有限状态使用者 | [stationary_ndu.rs][stationary]；79597f413d84cbeb328a6dd00862ffc5ac525a5b | 冻结有限模型上的备份与迭代，返回拒绝授权的研究结果 |
| 数值包络 | [moment_ndu_enclosure.rs][enclosure]；45011aa280621ab7a6e64a197b502bd4b74398d1 | 对输入浮点字所代表的实数问题给包络；统计、模型、编码及离散化误差另算 |

规范的一般形式为

\[
dP_t=b_\theta(t,P_t,O_t,COST_t,R_t,A_t)\,dt+
 \sigma_\theta(\cdots)\,dM_t^P,
\]
\[
dU_t=-f_\phi(t,P_t,O_t,COST_t,R_t,A_t,U_t,Z_t)\,dt
       +Z_t\,dM_t^U,\qquad U_T=G(P_T,Y_T,J).
\]

规范也写出
\(U_k=\mathcal R_J(S_k,u_k,\operatorname{Law}(U_{k+1}\mid\mathcal F_k))\)，
其中联合状态包含任务、记忆、偏好、预算和有效参数。这个记号不证明任意压缩信息都足够，也不自动提供通用折扣或收缩常数。规范明确要求适定性、条件矩、表示、稳定性及来源证据。[spec]

确定性基线则实际计算
\[
U_k=\operatorname{project}\{\operatorname{instant}_k+
                  \operatorname{discount}_k U_{k+1}\},
\]
使用指定 Q32 舍入，并允许 discount 等于 1。本文不把该字段当作一般 NDU 的定义。[recursive]

## 2. 实际 moment-NDU 公式与准入域

记代码 bound 为 \(M>0\)，reward_bound 为 \(R\ge0\)，delta 为 \(\delta>0\)。**实际延续值域是 \([-M,0]\)：\(M\) 是区间宽度，不是对称域 \([-M,M]\) 的半宽。** 参数 \(\rho,\lambda,\beta\) 非负，且 \(\rho>\lambda\)。动作 reward 是给定的速率 \(r\in[-R,0]\)，只乘一次 \(\delta\)。输入 count 给出精确有理概率；它不自动认证真实环境 law。[moment] [stationary]

对 \(Y\in[-M,0]\)，定义

\[
\mu=\mathbb E Y,\quad v=\operatorname{Var}(Y),\qquad
q(Y)=\mu-\beta\delta(\sqrt{1+v/\delta}-1),
\]
\[
H(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u,\qquad
\mathcal B_p(r,\operatorname{Law}(Y))
 =H^{-1}(q(Y)+\delta r).
\tag{1}
\]

\(p\) 表示全部冻结 profile 参数。代码采用等价风险项
\(\beta v/(\sqrt{1+v/\delta}+1)\)，在 \([-M,0]\) 二分求根并报告观测残差；其 numerical_error_bound 显式为 None。观测残差不是完整浮点误差或真实条件分布误差。[moment]

本文的实数定理使用

\[
\beta M\le1,\quad \rho>\lambda,\quad
R\le C:=\rho M-\lambda\log\cosh M.
\tag{2}
\]

不修改 V1/V2 准入，也不声称一次浮点比较通过就证明全部实数条件。V1 使用更保守的严格余量
\[
(\rho-\lambda)M-R-\frac{\beta M^2}{8\delta}>0.
\]
V2 利用
\[
C=(\rho-\lambda)M+\lambda(M-\log\cosh M),\qquad
M-\log\cosh M\ge
\begin{cases}M-M^2/2,&0<M<1,\\1/2,&M\ge1,\end{cases}
\]
给容量建立保守下界，对 \(\beta M\le1\) 使用输入浮点字所代表精确二进制有理数的乘积比较，并对容量、收缩界使用定向保守运算。其严格准入比式 (2) 的数学集合更窄。[moment] [range]

## 3. 标准推导：单调性、值域与收缩

以下是对式 (1) 的微分和不等式推导，不是新的通用 NDU 定理。

固定概率向量 \(w_i\ge0,\sum_iw_i=1\)，令原子值 \(y_i\in[-M,0]\)。有
\[
\frac{\partial q}{\partial y_i}
 =w_i\left(1-\frac{\beta(y_i-\mu)}
                         {\sqrt{1+v/\delta}}\right)\ge0,
\qquad
\sum_i\frac{\partial q}{\partial y_i}=1.
\tag{3}
\]
非负性使用 \(y_i-\mu\le M\)、分母至少为 1 和 \(\beta M\le1\)。沿两组值在 \([-M,0]^n\) 内的连接线段积分，得到
\[
|q(Y)-q(\widetilde Y)|
 \le\max_i|y_i-\widetilde y_i|.
\tag{4}
\]
此证明不把平移后的值推出准入域。零概率原子不影响结论；若改为 \([-M,M]\)，粗充分条件应改为 \(2\beta M\le1\)。

又
\[
H'(u)=1+\delta\rho+\delta\lambda\tanh u
 \ge1+\delta(\rho-\lambda)>1.
\]
在实际域上的精确最小斜率是
\(1+\delta\rho-\delta\lambda\tanh M\)，而非 \(1+\delta\rho\)。对应源码的保守常数为
\[
\kappa=\frac1{1+\delta(\rho-\lambda)}<1.
\tag{5}
\]
这里 \(\lambda\ge0\)；若另一个 profile 允许任意符号，须重推。

由单调性，\(-M=q(-M)\le q(Y)\le q(0)=0\)，且
\(H(-M)=-M-\delta C,H(0)=0\)。式 (2) 使右端落在根的有效括区间中，故根唯一且留在 \([-M,0]\)。对同一 law 权重、reward 和 profile，
\[
|\mathcal B_p(r,\operatorname{Law}(Y))-
 \mathcal B_p(r,\operatorname{Law}(\widetilde Y))|
 \le\kappa\max_i|y_i-\widetilde y_i|.
\tag{6}
\]
收缩来自这个隐式方程及其准入域，不能挪用为一般 NDU 的折扣结论。

## 4. 精确状态压缩的算子交换

令 \(S,Z\) 分别为有限原状态、压缩状态集合，\(\varphi:S\to Z\) 为满射。有限时域可将时间加入状态。每个非终端状态有非空有限合法动作集 \(A(s)\)。先讨论确定性 Markov 选择；外部随机化应作为带完整混合 law 的已注册控制，不能只平均动作分数。

固定转移 \(P(\cdot\mid s,a)\)、reward 速率 \(r(s,a)\) 和共同 profile \(p\)，定义
\[
(TV)(s)=\max_{a\in A(s)}
 \mathcal B_p\bigl(r(s,a),
       \operatorname{Law}_{P(\cdot\mid s,a)}(V(S'))\bigr).
\tag{7}
\]

有限时域第 N 层固定为 \(g\in[-M,0]\)，不再套式 (7)。若允许提前终止，数学模型另设已冻结终端标签和直接返回 g 的边界分支；该分支的 Lipschitz 常数为 0，不能把终端值继续当作活跃状态反复备份。下面的精确压缩和近似模型比较对这些边界采用相同 g；式 (12) 另允许最终层的误差 \(e_N\)。源码 stationary 模型本身是每状态都有动作的平稳形式；额外终端边界是本文明确的有限模型约定，不声称该 Rust 接口已经新增这个分支。[stationary]

对所有 \(\varphi(s)=z\)，要求：

1. 合法动作一一对应，包括允许的停止、拒绝或 no-op；不能在合并后增加权限。
2. \(r(s,a)=\bar r(z,a)\)，profile、单位、目标、事件时长及计费约定一致。
3. 对所有动作和下一类，保留整个条件分布：
   \[
   \sum_{s':\varphi(s')=z'}P(s'\mid s,a)
       =\bar P(z'\mid z,a).
   \tag{8}
   \]
4. 终端效用因子化为 \(g=\bar g\circ\varphi\)。终止、剩余时间/预算和未来动作可行性所需信息已纳入状态。
5. 这些条件对真实所称的 Markov 状态成立。若历史、偏好、有效参数、优化器或未决事件仍影响条件律，就不能凭接口声明删除它们。

令 \(L\bar V=\bar V\circ\varphi\)。则
\[
TL=L\bar T,\qquad
T^{\bar\pi\circ\varphi}L=L\bar T^{\bar\pi}.
\tag{9}
\]

**证明。** 式 (8) 使 \(L\bar V(S')\) 与 \(\bar V(Z')\) 的分布完全相同，故均值、方差及式 (1) 备份相同。动作和 reward 对应，逐动作等式经最大化仍成立；固定策略时直接去掉最大化。有限时域从终端反向归纳，值与最优策略提升保持成立。无限时域还需第 3 节的共同不变域和收缩，才可由唯一不动点得到 \(V^*=L\bar V^*\)。证毕。

这是方便核验的充分条件，不宣称是单个任务、单个最优值的最弱必要条件。对一个固定 continuation，只匹配它的两个矩就足以保持一次式 (1) 备份；对学习后的一类 continuation，必须统一保留该类函数所需的量。对所有有界下一类函数保持期望，则已经要求下一类分布一致。

有限时域的交换论证也适用于一般已定义的、由条件分布决定的递归聚合器：相同输入及参数产生相同输出，不需要收缩。但误差界、无限时域存在唯一性、策略性质不能因此沿用 moment-NDU 的结果。

## 5. 近似压缩与误差传播

保持合法动作集、profile 和值域不变。对**每个原状态和每个合法动作**，令聚合后转移与抽象转移满足
\[
\operatorname{TV}(P_\varphi(\cdot\mid s,a),
                 \bar P(\cdot\mid\varphi(s),a))\le\tau,
\quad
|r(s,a)-\bar r(\varphi(s),a)|\le\epsilon_r.
\]
终止已纳入状态，不能从 TV 比较中删除终端概率。这里 reward 误差指实际备份使用的速率输入误差；若该输入是费用/奖励均值，须另外证明用这个均值符合已注册目标。它不能替代未声明的随机费用或其相关风险。

定义 \(\operatorname{TV}(p,q)=\tfrac12\sum_i|p_i-q_i|\)。任意 \(\bar V:Z\to[-M,0]\) 满足
\[
|\mu_p-\mu_q|\le M\tau,\qquad
|\operatorname{Var}_p(\bar V)-\operatorname{Var}_q(\bar V)|
 \le M^2\tau.
\tag{10}
\]
第二式由
\(\operatorname{Var}_p(\bar V)=\min_{c\in[-M,0]}\mathbb E_p(\bar V-c)^2\)
证明：固定 c 后，被积函数介于 0 和 \(M^2\)，其期望差至多 \(M^2\tau\)；分别代入两个分布的最小化点即可取得双向界。这里没有丢失 TV 的 2 因子。

风险项对方差的导数至多 \(\beta/2\)，故逐动作备份及最大化算子均满足
\[
\|TL\bar V-L\bar T\bar V\|_\infty\le\epsilon,\qquad
\epsilon=\kappa\left[
 \delta\epsilon_r+
 \left(M+\frac{\beta M^2}{2}\right)\tau\right].
\tag{11}
\]
这是保守界，不声称最优常数。reward 按速率计，必须保留 \(\delta\)。从有限样本估计的误差不能未经统计论证直接充当确定的 \(\tau\)。

### 5.1 有限时域、平稳值及提升策略

若终端误差至多 \(e_N\)，共同 profile 固定，则
\[
e_t\le\kappa e_{t+1}+\epsilon,\qquad
e_t\le\kappa^{N-t}e_N+
       \epsilon\sum_{j=0}^{N-t-1}\kappa^j.
\tag{12}
\]
步骤 profile 不同时，只能对每步已证明的 \(\kappa_t,\epsilon_t\) 展开乘积与和。没有收缩时，有限时域仍可使用另行证明的逐步 Lipschitz 常数，但误差可能增长。

在共同收缩的平稳模型中，
\[
\|V^*-L\bar V^*\|_\infty\le\frac{\epsilon}{1-\kappa}.
\tag{13}
\]
证明是
\(\|V^*-L\bar V^*\|\le\kappa\|V^*-L\bar V^*\|+\epsilon\) 后移项。
对任一固定提升策略也有同样误差界。

取抽象最优策略 \(\bar\pi^*\) 和提升策略
\(\pi=\bar\pi^*\circ\varphi\)。最优算子与固定策略算子的误差界都成立，且两个模型均使用单调收缩备份，于是
\[
0\le V^*(s)-V^\pi(s)\le
 \frac{2\epsilon}{1-\kappa}.
\tag{14}
\]
这比较的是已声明数学模型内的策略价值，不直接界定外部任务质量、样本外泛化或 RSI 收益。

### 5.2 数值残差单列

设 \(\bar w\in[-M,0]^Z\) 有**已认证的实数问题残差**
\(\|\bar T\bar w-\bar w\|\le\eta_V\)，所选策略有
\(\|\bar T^{\bar\pi}\bar w-\bar w\|\le\eta_\pi\)。
对同一提升向量应用两次不动点界，得到
\[
\|V^*-L\bar w\|\le\frac{\epsilon+\eta_V}{1-\kappa},
\quad
0\le V^*-V^{\bar\pi\circ\varphi}
 \le\frac{2\epsilon+\eta_V+\eta_\pi}{1-\kappa}.
\tag{15}
\]
精确贪心时两类抽象残差相同；浮点动作比较还需界定选择误差。本推导不要求、也不假设浮点迭代继承实数算子的收缩。实际点估计仅给观测残差；另有输入实数问题的数值包络路径，但它有额外值域和硬件算术要求。[moment] [enclosure]

## 6. 三个精确反例

以下均为解析构造，没有运行新模型训练或生产调用。取现有 profile 的实数参数
\[
\delta=\rho=\beta=M=1,\qquad \lambda=R=0.
\]
它满足 V1 严格余量 \(1-1/8>0\) 和式 (2)，且 \(H(u)=2u\)。

### 6.1 相同均值也能导致相反的最优动作

动作 A 的下一效用恒为 \(-1/2\)；动作 B 以各 \(1/2\) 概率取 \(-1,0\)。两者均值同为 \(-1/2\)，但
\[
U_A=-1/4,\qquad U_B=(1-\sqrt5)/4<-1/4.
\]
A 的优势为 \((\sqrt5-2)/4\)。

构造两个被压缩到同一类的原状态：第一个状态的 A 安全、B 随机；第二个状态交换两条 law。若摘要只保存每个动作的平均 continuation，两状态摘要完全相同，最优动作却相反。这直接反驳“平均预测一样，所以 NDU 决策充分”。

### 6.2 当前 critic 的两个矩不是永久可复用状态

四个下一状态的当前 critic 为
\(\bar v=(0,-1/3,-2/3,-1)\)，两个条件分布为
\[
p=(1/4,0,3/4,0),\qquad q=(0,3/4,0,1/4).
\]
两者当前均值均为 \(-1/2\)，二阶矩均为 \(1/3\)，方差均为 \(1/12\)，所以当前一次备份相同。

若 critic 更新为 \(\bar v'=(-1,0,0,0)\)，p 下均值为 \(-1/4\)、方差为 \(3/16\)，q 下均值和方差均为 0，备份立即不同。旧 critic 的两个矩可用作该 revision 的缓存，不能当作允许任意后继 critic 的永久充分状态。

### 6.3 终点完整 law 也不能抹掉信息时序

考虑相同两个时间步、相同零 reward，终端 Y 仍以各 \(1/2\) 概率为 \(-1,0\)。

早揭示结构在第一个中间边界已知道 Y，中间延续值为 \(Y/2\)，初始备份为
\[
U_{\mathrm{early}}=(3-\sqrt{17})/8.
\]
晚揭示结构到中间边界仍不知道 Y，中间值恒为
\((1-\sqrt5)/4\)，故
\[
U_{\mathrm{late}}=(1-\sqrt5)/8.
\]
差为 \((2+\sqrt5-\sqrt{17})/8>0\)。终点分布、总时长和总费用相同，递归价值仍不同。器官仅返回终点 histogram 和总费用，不能替代所有内部递归步骤；充分宏观摘要必须保留条件信息结构，或保留等价的 continuation 算子。

另一个时间离散化检查：取 \(\beta=\lambda=0,\rho=1,r=0,Y=-1\)。两个 \(\delta=1\) 的隐式步给 \(-1/4\)，一个 \(\delta=2\) 的隐式步给 \(-1/3\)。该离散核不自动满足跨步合并的半群性质；改事件网格需要自己的组合/离散化误差证明，不能只保留总时长。

## 7. 一般 FBSDE 的额外状态义务

规范的 backward regression 使用
\[
\Sigma=\mathbb E[(m-\mu_m)(m-\mu_m)^\top\mid\mathcal F],
\quad
B=\mathbb E[(U'-\mathbb E[U'\mid\mathcal F])
                  (m-\mu_m)^\top\mid\mathcal F],
\quad Z\Sigma=B.
\]
它要求条件协方差约定、支持、条件数和表示假设；不支持时须正交鞅项或另一个合格模型，不能把未解释噪声藏入 Z。[spec]

因此，式 (8) 对 moment-NDU 足够，却不直接认证一般含 Z 生成器。一个有限回归说明是：令 \(U'\) 和 m 各自均匀取 \(-1,1\)，两个模型分别有 \(m=U'\) 与 \(m=-U'\)。边缘 law、均值、方差及 \(\Sigma=1\) 相同，但 \(B=1,-1\)，所以 \(Z=1,-1\)。若已声明的生成器对 Z 的方向敏感，例如示例 \(f(Z)=Z\)，Euler 公式就得到不同值。这是一般规范的接口反例，不是现行 moment-NDU 的反例。

服务一般 FBSDE 的压缩还需保留或证明：

- 受控偏好/任务状态的条件转移与实际可用信息，不让未来标签进入当前状态。
- continuation 与增量的联合 law、条件协方差、交叉矩、支持子空间和未解释残差；边缘不够。
- 固定目标、profile、单位、时长和停止语义，以及必要的有效参数、优化器和记忆状态。
- 所选解概念的适定性和稳定性；一般生成器没有自动的 \(\kappa<1\)。
- 器官间的合法动作、预算、未决后果及终止接口；时间递归与层级包装不是同一运算。

即使状态和效用被裁剪到有界区间，也不能据此推出 Lipschitz 性或无限时域收缩。本文常数属于式 (1) 的受限域。

## 8. 对 Cell 接口和下一步开发的约束

现有 Perception、Memory、Prediction、Control、Action、Verification、Learning 七类功能分工，无须因本定理增加“NDU Cell 物种”；要加强的是共享的状态与概率接口。规范已说明 Cell 是既有 system/domain/agent/episode 主体中的优化单位，不是新设的 NDU 主体。[spec]

| 责任 | 应提供或保留什么 | 本文没有闭合的证据 |
|---|---|---|
| Perception / Memory | 带时间和版本的观测、posterior/联合结构、必要历史和未决事件 | 当前编码对真实高维历史是否充分 |
| Prediction | 按动作条件化的下一状态 law，必要时联合增量、费用、时长和终止 | 计数模型相对未来真实 law 的误差与漂移 |
| Control | 固定 profile、合法动作、预算及选择准则；信息不足时可拒绝 | 学得策略的独立任务改善 |
| Action | 原 owner 认证的执行、费用、时间与终态 | 模型或源码摘要不能替代真实执行回执 |
| Verification | 模型误差预算、数值包络、来源和版本一致性、反例检查 | 有限探针一致不等于所有 continuation 一致 |
| Learning | 候选压缩、critic 和参数分版本；变更后复核函数类与迁移 | 当前缓存相同不等于后继任务或 critic 充分 |

下一步可先选一个已冻结 moment-NDU 有限模型，声明状态、动作、profile、计费和压缩映射；精确版本检查式 (8)，带界版本使用式 (10)–(15)。某类若混入不同权限、合法动作、奖励单位、终止、时长或 profile，须拆类或返回信息不足，不能用拟合平均值掩盖。

对学习编码，冻结数据与 continuation 探针类后，在独立未来数据上比较“压缩状态+动作”与“额外历史/原状态+动作”的条件预测；这只能支持所测函数类的近似充分性。多 continuation、干预动作和最坏状态类的检查，优于只对齐一个已训练 critic 的平均值。估计误差本身还需要独立统计程序和自适应数据复用控制。

压缩节省应连同分布重建、误差估计、求根、训练、迁移与失败候选费用一起计入。本文没有实测这种节省，也没有证明可以统一替代高维 shared base。选择较小状态核的标准是：保留决策所需 law，并在独立全费用比较中净受益。

## 9. 完成范围与未闭合条件

完成的是固定源码中的目标辨认、对实际非线性 profile 的有限压缩/误差定理，以及均值、当前两个矩和终点 law 各自不足的解析反例。这些均为标准数学方法在明确核上的实例化，不声称新的一般 NDU 理论。

仍需真实核和运行证据提供：高维状态的 Markov/信息充分性、真实条件 law 的可信误差界、一般 FBSDE 的具体适定性和表示条件、更新后的迁移一致性，以及独立未来任务的全费用收益。R1/R2 门不能把结构假设变成事实，也不能把条件零假设越界解释成所有未来持续改善。本补充不修改任何门、不自动采用候选，不证明全局 RSI 或超越现有 agent 范式。

[spec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/142afe5d3e953cdae01d5d0717ed2838a6ac5a1e/docs/learning/NDU_FBSDE_SPEC.md
[recursive]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/142afe5d3e953cdae01d5d0717ed2838a6ac5a1e/codex-rs/hepta-ndu/src/recursive.rs
[moment]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/142afe5d3e953cdae01d5d0717ed2838a6ac5a1e/codex-rs/hepta-bellman-operator/src/moment_ndu.rs
[range]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/142afe5d3e953cdae01d5d0717ed2838a6ac5a1e/codex-rs/hepta-bellman-operator/src/moment_ndu_range_v2.rs
[stationary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/142afe5d3e953cdae01d5d0717ed2838a6ac5a1e/codex-rs/hepta-bellman-operator/src/stationary_ndu.rs
[enclosure]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/142afe5d3e953cdae01d5d0717ed2838a6ac5a1e/codex-rs/hepta-bellman-operator/src/moment_ndu_enclosure.rs




