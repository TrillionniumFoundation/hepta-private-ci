# 从精确有限 flow 到连续／混合动态输出组合控制

版本：后续数学模型 v2.1，完整推导与复核稿。相对 v1 仅明确鞅的规范化、数值包围算子的 Lipschitz 前件，并修正式 (49) 的初始条件期望；v1 blob 8dc5ea54cd38d80741043646217c598277e3a77e 完整保留。本文没有启动 H、模型、拟合、编译或新的科学数据实验；文献核对仅访问一手论文／作者页面。本版另明确停止 driver 的可预测版本；执行结果仍以独立原始记录为准。本稿承接 FINITE_TO_DYNAMIC_NDU_ZH.md（blob 5cb5295fa0510ba592ae06a71a2a397d109b934e），不改已保存的正、负实际结果。

## 0. 本文证明什么

一个可成立的连续／混合模型，需要把**任务的全局递归效用、真实公开信息、受控联合状态、不可逆输出提交和物理预算**一起定义。仅把现有有限图的点数增加，或把 token logits 命名为投资比例，都不构成这个模型。

本文选定且只选定如下递归效用 profile：
\[
F_E(y)=\frac{4Ey}{4+(1-E)y},\qquad
y\in[-4,0],\quad E=e^{4ad},\quad 0\le a\le\bar a<\infty. \tag{1}
\]
其连续时间 driver 为
\[
f(t,s,u,y)=a(t,s,u)y(y+4). \tag{2}
\]
这不是对仓内所有 NDU 定义的替代，也不是所有随机递归偏好的统一表示。特别是，本稿的主定理不包含任意 \(z\)-driver、任意跳跃风险厌恶、未知外部偏好或无限维多模态生成的存在性结论。

下文给出：受控充分状态与一个有限维 joint-belief 示例；有界 y-only BSDE 的存在唯一性、比较和 tower；包含 paid/held、pending、停止与提交的 DPP、HJB/QVI 及 classical verification；逐输出条件风险界；严格改善与误差运输；最后给出学习与推理的具体接口和必要实验。连续 forward law、费用、观察核及正则性均是可检查的模型前件，不能由有限 FIT64 结果自动推定。

## 1. 任务、信息和状态必须先固定

### 1.1 全局任务，而非逐输出局部目标之和

固定任务 epoch，包括：

- 根输入及隐藏任务状态的联合 law \(\rho\)，合法公开信息及揭示时序；
- 输出集合、可接受的完成／缺失／失败语义，整体任务 assessment \(G\)；
- driver \(a\) 的机制、允许控制、时间和费用单位；
- 每输出错误定义 \(e_j\in[0,1]\)、预算 \(\varepsilon_j\)；
- 真实动作、encoder、latent 更新、critic 查询、decoder、提交与失败处理所花的工作及时间。

主 profile 要求进入递归终端的随机变量在 \([-4,0]\)。输出数增多时，不能直接把更多负项加进去再继续使用该区间的定理。应预先定义有界的整体 assessment／规范化，或者重新证明扩大值域后的存在性与界限；这会是明确的新 task epoch。

设 \(\mathcal F_t^o\) 是控制器实际公开信息的 usual filtration。标签或 hidden world 未在停止时公开时，本稿采用原有限实验相容的终止约定
\[
g(S_\tau)=E_\rho[G_{\rm hidden}\mid\mathcal F_\tau^o], \tag{3}
\]
停止时不额外经过一段未计费的未来信息流。若另一任务实际在之后揭示标签，则必须把那个等待与揭示段加入模型。二者的递归值一般不同。

费用若在原合同中进入终端 \(G\)，就累计到状态再由同一个 \(G\) 结算。物理预算扣费本身并不自动成为效用惩罚。反过来，把某项效用惩罚加入 \(G\)，也不能替代物理预算的真实扣费。

### 1.2 一个足够完整的混合状态

使用
\[
S_t=(Z_t,b_t,m_t,U_t,H_t,R_t,K_t,C_t,O_t^{\rm commit},
      Q_t^{\rm pending},A_t^{\rm age},\mathcal B_t). \tag{4}
\]

| 分量 | 含义和必要边界 |
|---|---|
| \(Z_t\) | 已实际计算、当前可用的联合 forward latent／特征；不是未执行的未来表示 |
| \(b_t\) | 对隐藏任务状态的**联合** belief；只有证明可闭合时才是有限维 |
| \(m_t\) | Ready、Busy、失败、结算、终止等运行模式及 paid masks |
| \(U,H,R\) | 已用、已持有预留、剩余额度；逐坐标 \(U+H+R=L\)，非负 |
| \(K_t\) | 原效用约定需要的累计费用；各费用是否已计入必须明确 |
| \(C_t\) | 条件风险预算分解变量，不能解释成可交易财富 |
| \(O^{\rm commit}\) | 已付费、已提交且不可逆的输出及其身份 |
| \(Q^{\rm pending},A^{\rm age}\) | 正在进行的服务、队列、服务年龄、承诺参数与 deadline |
| \(\mathcal B_t\) | 如有需要，真实合法的程序／共享策略约束；不是随意增加的免费信息 |

时间 \(t\) 是真实共同 clock。多个输出的 latent 和服务受同一个联合随机核驱动；可以相关、共享 Brownian、同时被一个 mark 更新。把每输出各自拟合的边缘过程拼起来，不足以确定整体任务的条件值或风险。

控制 \(u_t\) 可以含 effort shares \(\pi_t\)、合法 refine、start/cancel、查询与提交选择。它必须对 \(\mathcal F^o\) 可预测，且属于当前状态的合法集合 \(A(t,S_t)\)。\(\pi\) 表示计算／服务控制份额，不表示 token 的可交易收益。 若 effort 份额满足 simplex 约束，这是共享资源的分配约束；已提交的多个输出组成离散／组合 bundle，不要求它们的数量、质量或完成指标总和为 1。

### 1.3 Encoder 的正确入口

真实初始化段先读取 \(I_0\)，支付 encoder 的时间、工作及失败代价，随后得到
\[
Z_{\tau_E}=\operatorname{Enc}_{\theta_E}(I_0),\qquad
S_{\tau_E}=\operatorname{Init}(I_0,Z_{\tau_E},\text{真实账本}). \tag{5}
\]
\(\tau_E\) 不被默认成 0。完整根值必须包含该初始化段及其失败；不能直接把初始化完成后的 \(v(\tau_E,S_{\tau_E})\) 当成未经收费的根目标。

**充分状态条件 S。** 对任何两条到达同一 \(s=\Phi(h)\) 的合法公开历史 \(h,h'\)，若随后选择同一合法动作，则以下条件相同：合法菜单；下一公开状态、时长、费用、失败和提交结果的联合条件 law；隐藏 terminal assessment／错误的条件 law；driver 与边界算子。后续状态更新也可由当前 \(s\)、动作及实际新观察确定。所有 exact ledger／paid／commit 字段必须仍然存在。

在 S 及下文的可拼接、可测选择条件下，最优控制问题可以以 \(s\) 为状态。证明是：对有限决策图按剩余 rank 归纳，terminal 与每个动作的完整条件算子均由 \(s\) 决定，故 Bellman 值也由 \(s\) 决定；连续版本则应用已定义的 Markov transition 和 stopped recursive semigroup 的同一 DPP。该结论说的是最优值可在充分状态上表示，不声称任意历史依赖策略都等于某个确定性 Markov 策略。

只有一次 encoder 初值，通常不足以满足 S：后续观察必须更新状态／belief，pending、预算和 commit 也必须被追踪。若 S 不成立，需保留更多历史或 joint belief；把缺失信息放进训练标签并不修复 inference 时的状态。

**反例 1（边缘 belief 不充分）。** 隐藏二元对在 law A 下等概率为 \((0,0),(1,1)\)，在 law B 下等概率为 \((0,1),(1,0)\)。两个边缘 belief 都是 Bernoulli\(1/2\)，但整体任务 \(1\{X_1=X_2\}\) 的条件值分别为 1 和 0。揭示第一项后推断第二项的规则也相反。故“每模态一个边缘概率”不足以确定联合控制问题。

已公开文本的确定性后续计算不会凭空增加关于隐藏标签的 Bayesian 信息；它仍可能改变**可计算、可用、已付费的决策能力**。概率充分性和有界计算下的可执行性是两个需要同时满足的条件。


## 2. 从精确 flow 得到连续递归算子

### 2.1 局部生成元、区间与符号

令 \(x(d)=F_{e^{4ad}}(y)\)。直接求导得
\[
\frac{dx}{dd}=a\,x(x+4),\qquad x(0)=y. \tag{6}
\]
因此 \([-4,0]\) 不变，\(-4,0\) 为平衡点；\(a\ge0\) 时 \(x'(d)\le0\)。增加同样的等待不会在这个 profile 中自动增加效用。

同时 \(f_{yy}=2a\ge0\)，且令 \(D=4+(1-E)y\)，
\[
F_E''(y)=\frac{32E(E-1)}{D^3}\ge0. \tag{6a}
\]
当 \(a>0\) 且 \(d>0\) 时该 flow 对 continuation value 为严格凸。因而本 profile 不提供全局凹优化、唯一 portfolio 或分散化收益的自动结论；可测 max 与 verification 仍是独立条件。

又有
\[
\partial_y F_E(y)=\frac{16E}{[4+(1-E)y]^2},
\qquad E^{-1}\le\partial_yF_E(y)\le E, \tag{7}
\]
因为 \(4\le4+(1-E)y\le4E\)。故 flow 严格保序，但不一定是 sup 范数收缩。半群性质
\(F_{E_1}\circ F_{E_2}=F_{E_1E_2}\)
由同一 ODE 的唯一性或直接代入得到。

对光滑 \(\varphi\)、当前固定控制 \(u\)、短时长 \(h\)，令受控状态的局部生成元为 \(\mathcal L^u\)。在系数连续、局部矩界及通常 Itô 展开前件下，
\[
\begin{aligned}
T_h^u\varphi(t,s)
&=F_{\exp(4a(t,s,u)h)}
 \big(E_{t,s}^u[\varphi(t+h,S_h)]\big)\\
&=\varphi+h\{\varphi_t+\mathcal L^u\varphi+
 a(t,s,u)\varphi(\varphi+4)\}+o(h). \tag{8}
\end{aligned}
\]
证明：条件均值先展开为
\(\varphi+h(\varphi_t+\mathcal L^u\varphi)+o(h)\)，
再用 (6) 与 (7) 在不变盒上展开 flow。实际短段内 \(a(t,S_t,u)\) 变化时，在连续与有界前件下冻结系数的差为 \(o(h)\)。

式 (8) 只证明这个离散 profile 对候选生成元的局部一致性。它不证明已有固定图是连续扩散的离散化，也不证明某个神经 kernel 随 \(h\to0\) 收敛。还需要一族真实同 clock、同信息、同边界的联合 kernels，数值稳定性、停止／first-passage 一致性，以及适用的 limiting comparison theorem。

### 2.2 信息时序不能从半群性质中删掉

**反例 2（同终端 law、同总时长，不同揭示时序）。** 令 \(G=-4\) 或 0，各半，两个阶段均用 \(E>1\)。若直到最后才揭示，
\[
Y_{\rm late}=F_{E^2}(E G)=F_{E^2}(-2).
\]
若在两段之间已揭示 \(G\)，第二段的值是 \(F_E(G)=G\)，因此
\[
Y_{\rm early}=F_E(E[F_E(G)])=F_E(-2)>F_{E^2}(-2). \tag{9}
\]
严格性来自 (6) 在 \(-2\) 的下降。这里没有新增更好的 terminal 输出，只是公开信息时序不同。

所以，在一个原本“服务结束才见结果”的段中插入可观察 Brownian latent，不是纯粹细化时间网格。它改变了可用信息和递归目标。后续连续模型必须明确服务中到底观察什么；不观察的 hidden evolution 应通过预测 belief 或 completion kernel 处理，不能作为 actor 免费可见状态。

### 2.3 定理 A：固定策略的有界递归效用

固定合法策略及 bounded stopping time \(\tau\le T\)。假设 usual filtration，\(a_t\in[0,\bar a]\) 是公开可预测过程，terminal \(\xi\in[-4,0]\) 且 \(\mathcal F_\tau^o\)-可测。则存在唯一平方可积、càdlàg 的效用过程 \(Y\) 及唯一鞅增量；将 \(M_0=0\) 且 \(M\) 在 \(\tau\) 后停止作为规范时，\(M\) 也唯一：
\[
Y_t=\xi+\int_t^\tau a_sY_s(Y_s+4)\,ds-(M_\tau-M_t),\quad t\le\tau, \tag{10}
\]
其中 \(M\) 为平方可积鞅；并且 \(-4\le Y_t\le0\)。

若 filtration 具有声明的 Brownian／marked-jump 完整鞅表示，则可写
\(dM=Z\,d\bar W+\sum_rQ_r\,d\widetilde N^r\)。
若没有该表示，应保留一般／正交鞅项；不能把未知项置零来获得一个可运行网络。

**证明。** 先用 \(c(y)=\min(0,\max(-4,y))\) 定义全域 extension
\(\widetilde f_t(y)=a_tc(y)(c(y)+4)\)。
它有 Lipschitz 常数 \(L=4\bar a\)，且有界。这个 extension 仅用于数学存在性证明，不是事后改变科学目标的数值 clip。

在长度 \(h\) 的末段上，对任意 \(U\in S^2\) 定义
\[
M_t^U=E\!\left[\xi+\int_{t_0}^{t_1}\widetilde f_s(U_s)ds
                    \mid\mathcal F_t^o\right],
\quad
\Psi(U)_t=M_t^U-\int_{t_0}^t\widetilde f_s(U_s)ds.
\]
Doob 不等式、Cauchy–Schwarz 和 Lipschitz 性给
\[
E\sup|\Psi(U)-\Psi(V)|^2
 \le10L^2h^2\,E\sup|U-V|^2. \tag{11}
\]
取 \(h\le1/(4L)\) 即为压缩；\(L=0\) 时直接取条件期望。有限次向前段逆向拼接得到整个 \([0,T]\) 的唯一解。随机停止可将 driver 乘可预测的 \(1_{\{t\le\tau\}}\)（与 \(1_{\{t<\tau\}}\) 在 \(dt\) 下等价）、terminal 在 \(\tau\) 后保持常数，应用同一构造。鞅保留停止时 \(\tau\) 的真实跳跃；上述 \(dt\) 等价不用于删去该跳跃。

对两个 terminal 的解，令
\[
\ell_t=\frac{\widetilde f_t(Y_t)-\widetilde f_t(Y'_t)}
                  {Y_t-Y'_t}
\]
在相等处取任一合法导数值，则 \(|\ell_t|\le L\)。对差值乘积分因子，局部化并由平方可积性取条件期望，得到
\[
Y_t-Y'_t=
E\!\left[\exp\!\left(\int_t^\tau\ell_sds\right)(\xi-\xi')
              \mid\mathcal F_t^o\right]. \tag{12}
\]
于是 terminal 有序则解有序。常数 \(-4\) 和 0 都满足方程，比较即给不变盒；解在盒内，extension 与原 driver 完全相同。构造中的鞅减去其 \(\mathcal F_0^o\)-可测初值即可满足 \(M_0=0\)，不改变任何增量或 \(Y\)。未规范时只能称鞅增量唯一。□

### 2.4 Tower、停止和适用域

记 \(\mathcal E^\pi_{\sigma,\tau}[\xi]=Y_\sigma\)。对
\(\sigma\le\theta\le\tau\)，在同一策略、同一 law、同一 filtration 下，
\[
\mathcal E^\pi_{\sigma,\tau}[\xi]
=\mathcal E^\pi_{\sigma,\theta}
       [\,\mathcal E^\pi_{\theta,\tau}[\xi]\,]. \tag{13}
\]
证明是把 (10) 在 \(\theta\) 分段，前段 terminal 取 \(Y_\theta\)，再用唯一性。比较同样适用于 stopped operators。

该 tower 不等于“几个局部 CE 可以平均”，也不允许在每个节点换一个最坏根 law。若自然跳、付费边界另有非恒等效用映射，必须把那些算子显式拼进去并证明其保序性；不能声称一个 y-only dt driver 已自动包含它们。

这里 \(a_t\) 必须是控制器过滤下的可预测量。如果真实 driver 依赖尚未观测的 hidden preference，直接用 \(E[a_t\mid\mathcal F_t^o]\) 替代不一般保持非线性递归效用。应另证过滤后的效用状态／算子闭合，必要时扩充 belief；下文不把这种替代当成定理。

## 3. 一个可检查的联合 belief 扩散示例

假设 hidden joint state \(X_t\in\{1,\dots,N\}\) 为有限链，已知有界 generator \(q_{ij}(t,u)\)。控制 \(u\) 对观察 filtration 可预测。观察向量满足
\[
dO_t=h_{X_t}(t,u_t)dt+\Sigma_O(t,u_t)dW_t,\quad
R=\Sigma_O\Sigma_O^\top\succ0, \tag{14}
\]
其中 \(R\) 一致椭圆、公开可知且不依赖 hidden \(X_t\)，\(h_i\) 有界。此明确示例的 hidden-chain 驱动与 Gaussian noise 独立。模态可以相关：\(R\) 是完整协方差矩阵，\(h_i\) 是联合观察均值，绝不要求按输出独立。

令 \(b_i=P(X_t=i\mid\mathcal F_t^o)\)，\(\bar h=\sum_i b_ih_i\)。则
\[
db_i=\sum_j b_jq_{ji}(t,u_t)dt+
 b_i(h_i-\bar h)^\top R^{-1}(dO_t-\bar hdt). \tag{15}
\]
这是本例的受控 Wonham 型 filter。

**推导。** 在由有界 \(h\) 与一致椭圆性允许的观察 reference measure 下，未归一化权重满足
\[
d\zeta_i=\sum_jq_{ji}\zeta_jdt+\zeta_i h_i^\top R^{-1}dO_t.
\]
令 \(Z=\sum_i\zeta_i\)，则
\(dZ=Z\bar h^\top R^{-1}dO\)。
对 \(b_i=\zeta_i/Z\) 用 Itô 商法则，两个 quadratic-variation 项之和是
\[
b_i(\bar h^\top R^{-1}\bar h-h_i^\top R^{-1}\bar h)dt.
\]
与随机项合并即 (15)。在 physical measure 下，
\(d\bar W=R^{-1/2}(dO-\bar hdt)\)
是 innovation Brownian；\(\sum_i db_i=0\)，且作为条件概率的 \(b_i\ge0\)。已知 controlled kernel、合法可预测控制与解的唯一性保证 \((b,\text{公开运行状态})\) 的受控 Markov 性。□

这是一个有限维闭合的**例子**，不是任意 encoder 或 foundation model 的已识别动态。若 hidden volatility 依赖隐藏状态，连续观察的 quadratic variation 可能额外揭示信息，不能仍套 (15)。若 hidden state 本身是一般连续／历史过程，belief 通常是测度值状态。若 observation 或 transition 是未知网络近似，必须另给 identification、覆盖及误差界。

Wonham 的作者目录可核原过滤论文身份 [P4]；此处公式与范围由上述明确模型和推导给出，不以未读全文来替代证明。


## 4. 连续等待、离散服务、停止与不可逆账本

### 4.1 联合 forward generator

在固定 mode 内，写公开充分状态的连续部分为
\[
dS_t=b(t,S_t,u_t)dt+\Sigma(t,S_t,u_t)d\bar W_t
 +\sum_r\big(R_r(t,S_{t-},u_t)-S_{t-}\big)dN_t^r. \tag{16}
\]
这里式 (16) 的 \(dN\) 未补偿。所有微分只针对当前 mode 的连续坐标；整数计数、paid mask 与 commit 通过离散 reset 更新，不作未声明的平滑近似。有限标记通道有有界预测强度 \(\lambda_r\)，不存在重复计算的共同跳；一次同时改变多个输出的事件须用一个联合 mark 与一个联合 reset。一般同时跳情形应直接改用相应联合随机测度。

因此
\[
\mathcal L^u v=b^u\cdot Dv+
 \tfrac12\operatorname{Tr}(\Sigma^u\Sigma^{u\top}D^2v)
 +\sum_r\lambda_r^u[v(t,R_r(s,u))-v(t,s)]. \tag{17}
\]
\(\Sigma\Sigma^\top\) 是完整矩阵；共享 latent、belief、输出和预算分量的交叉项不能删掉。此主模型的自然跳只改变物理／信息状态，费用进入 \(K\) 和 terminal assessment，故自然跳的效用边界是 identity。

若另指定自然跳的非恒等 \(J_r\)，跳项应相应变为
\(\lambda_r[J_r(s,v(R_r))-v(s)]\)，其 BSDE 也须引入对应 jump-integrand driver 并重证比较。它不是 (10) 的无条件特例。本文的额外 \(J\) 仅用于下述显式受控／服务边界的有限次拼接。

### 4.2 原物理预算只消耗

一种合法连续收费是
\[
dU=c(S,u)dt,\quad dR=-c(S,u)dt,\quad dH=0,\quad c\ge0.
\]
开始服务时，先从 \(R\) 预留 \(h\) 到 \(H\)，并结算已发生的 start fee；服务完成或取消时，以真实成本 \(c_{\rm done}\le h\) 将 held 转成 used，未用部分返回 remaining：
\[
(U,H,R)\mapsto(U+c_{\rm done},\,H-h,\,R+h-c_{\rm done}). \tag{18}
\]
这是账本守恒，不是“取消会退还已花成本”。若实际成本尚未知，保留 held／未结算状态，不能伪造零成本。超额、超时或不可取消工作需要预先定义 failure/settlement 语义及足额 reserve。

付费 Emit 还将输出写入不可逆 \(O^{\rm commit}\)。后续 refinement 不能把已 Emit 的 session 恢复为 Ready，再免费替换原输出。所有复用都要有真实可用状态和原费用来源。

### 4.3 Pending 服务的两种等价表示及其界限

服务 start 把 Ready 变成 Pending，保存承诺动作、参数、预留、开始时刻。确定时长 \(d\) 可用 age 状态 \(\dot A=1\)，在 \(A=d\) 进入 completion 边界：
\[
v(t,s^-)=
 \int J_e\!\left(s,o,v(t,R_e(s,o))\right)K_e(do\mid s). \tag{19}
\]
\(K_e\) 必须同时给出观察、费用、成功／失败、paid 状态和联合输出变化；不能只给正确率。主 profile \(J_e(w)=w\)。若某任务确有额外 \(J_e\)，要求它预先固定、保序、Lipschitz 且把共同值盒映回该盒；其费用不得重复进入 \(K\)。

如果服务期间**没有新公开信息、没有可执行中断／控制、时长和 held \(a\) 已知且固定**，可消去 Pending mode，使用
\[
\mathcal S_e v(t,s)=
 F_{\exp(4a_ed_e)}
 \left(\int J_e(s,o,v(t+d_e,R_e(s,o)))K_e(do\mid s)\right). \tag{20}
\]
证明：在完成前条件信息不变，(10) 退化成 ODE；完成边界为 (19)，故用 (6) 倒推得到 (20)。这精确保留“条件均值→flow”的顺序。

随机完成时刻、服务中观察、取消权或 controller 介入使 (20) 不再适用。随机“尚未完成”本身可透露 survival 信息，需在 age/belief/强度中更新。不能把随机时长简单换成期望时长。

### 4.4 可行域与有限干预

令 \(\mathcal D\) 同时限制：非负 exact 预算；paid/commit 状态一致；合法 pending 与可取消性；deadline；可用信息和可接受 terminal。\(A(t,s)\) 只含保证这些条件的动作。连续控制需要在 \(\mathcal D\) 可生存，随机分支的硬预算须对全部结构正支核查；零频观察不等于不可能分支。

以下 DPP/QVI 假设：到 \(T\) 前受控干预最多 \(N_I<\infty\)，或有足够强的非 Zeno 条件保证等价的可积拼接。零时长零收费循环不能靠“多次算 Bellman”自动消除。自然 Poisson 跳另有有限强度及所需可积性。

对可立即执行的合法 start/reset 定义
\[
\mathcal Mv(t,s)
=\sup_{\xi\in I(t,s)}
J_\xi(s,v(t,R_\xi(s))). \tag{21}
\]
通常 start 只进入 pending，\(J_\xi=\mathrm{id}\)；真正服务时间仍在 (16)/(19) 中。没有合法 start 时删除此选项。合法停止时 payoff 为 \(g(t,s)\)；没有合法停止时不能把 \(g\) 偷加进菜单。到 deadline 强制采用原 forced completion/failure 边界，不能统一假定所有 pending 都成功。

## 5. DPP 与 HJB/QVI：先指定可拼接的控制类

### 5.1 定理 B：完整状态控制类的 DPP

假设：

B1. 状态条件 S，联合 forward／filter 在允许控制下具有唯一 law，停止和 reset 可测，系数及代价满足前述界。

B2. 对每个 \((t,s)\) 的控制类 \(\mathcal A(t,s)\) 非空，包含真实合法完整程序；对观察 stopping time 后的状态可测拼接封闭，且有可测的 \(\epsilon\)-最优 continuation。所有费用、失败和预算随拼接继承。

B3. 递归算子为 (10) 与有限显式边界算子的拼接，保序、有 tower；terminal、边界和状态可行性已固定。

仅有根平均风险约束的策略类未必满足 B2；使用本定理时须通过 §6 的合法条件资本分配或完整兼容接口恢复所需拼接性。则对合法 stopping time \(\theta\)，包括干预前后正确 mode 的表示，
\[
V(t,s)=
\sup_{\pi\in\mathcal A(t,s)}
 \mathcal E^\pi_{t,\theta}[V(\theta,S_\theta)]. \tag{22}
\]

**证明。** 任意完整策略在 \(\theta\) 后是一个合法 continuation，其条件值不超过 \(V(\theta,S_\theta)\)。由 tower 与保序，原策略根值不超过右侧，取 supremum 得“≤”。反向固定一个前段策略，按 B2 在每个可达状态选合法 \(\epsilon\)-最优 tail 并拼接。其 tail 误差经共同 stopped operator 的 Lipschitz 运输至多 \(K\epsilon\)，其中可取 \(K=e^{4\bar aT}\max(1,L_J)^{N_I+N_B}\) 的确定上界，\(N_B\) 是声明的有限显式边界数。令 \(\epsilon\downarrow0\)，再取前段 supremum 得“≥”。没有可测可行拼接或统一运输条件时，这一步不能省略。□

### 5.2 为什么原共享 actor 不能直接套定理 B

一个冻结神经 actor 或静态表 \(q\mapsto a\) 往往不满足 B2。两个互斥 sibling 可以第一次遇见同一公开 key；逐节点最优可能分别取不同 action，静态表无法同时实现。

**反例 3。** 两个等概率公开分支 \(h_0,h_1\) 被 actor encoder 压成相同 key。动作 \(a_0,a_1\) 的收益分别是 \((0,-1)\) 和 \((-1,0)\)。逐节点 Bellman relaxation 取 \(a_0\) 于第一支、\(a_1\) 于第二支，值 0；合法常量共享表只有两种，值均为 \(-1/2\)。只在每条已实现路径记录“见过的绑定”也不修复：两个 sibling 都会认为该 key 未绑定。

合法处理有三种，必须明确选择：

1. 先固定全局 actor／表，再评价其递归值；
2. 离线搜索完整表或在 sibling 合成时保留全部相关共享绑定的一致性；
3. 证明 key 自身已是受控充分状态，使同 key 的条件 kernel、菜单、预算、效用均相同。

若部署动作进一步依赖 path bindings 历史，控制类已经从原静态 \(q\mapsto a\) 扩大。有限维 affine／神经参数类也不一般对节点拼接封闭；HJB 最优值至多是其 relaxation 上界，除非另有可实现性证明。

### 5.3 从 DPP 得到 QVI 的正确符号

若 \(V=v\) 足够光滑，在允许等待的 interior，对每个固定短时控制 \(u\)，
\(v\ge T_h^uv\)。由 (8)，
\[
v_t+\mathcal L^uv+f(t,s,u,v)\le0.
\]
在不停止、不干预的最优 continuation 区，supremum 等于 0。因此最大化问题的 QVI 是
\[
\boxed{\;
\max\!\left\{
 g-v,\quad \mathcal Mv-v,\quad
 v_t+\sup_{u\in A(t,s)}
       [\,\mathcal L^uv+a(t,s,u)v(v+4)\,]
\right\}=0 .
\;} \tag{23}
\]
不可用项按真实菜单删除。模式切换使用 (19)，terminal 与 state-constraint 边界按任务定义。式 (23) 的符号直接来自 \(v=F(Ev_{\rm next})\)，不是从消费—投资问题抄一个贴现符号。

### 5.4 定理 C：classical verification

假设 B1–B3，候选 \(v\) 在各 mode 的 continuation 域为 \(C^{1,2}\)、取值 \([-4,0]\)，满足正确 terminal／强制边界、(23) 的所有不等式，并且 Itô 鞅项在实际停止与局部化后满足所需可积性。则 \(v(t,s)\) 上界所有合法策略的递归值。

若还存在可测、可执行且满足同一预算与共享约束的策略 \(\pi^\star\)，其等待控制达到 Hamiltonian 的 0，stop/start 只在对应等号边界执行，且 forward 唯一、无非法累积干预，则 \(v=V^{\pi^\star}=V\)。

**证明。** 固定任意合法策略，在两个显式边界之间令
\[
A_t=v_t+\mathcal L^{u_t}v+f(t,S_t,u_t,v)\le0,\quad
\Delta_t=v(t,S_t)-Y_t .
\]
用 Itô 与 (10)，线性化同一 driver：
\[
d\Delta_t=(A_t-\ell_t\Delta_t)dt+dM_t^\Delta,\qquad
|\ell_t|\le4\bar a. \tag{24}
\]
故在该段 \([t,\tau]\)，
\[
\Delta_t=
E\!\left[
 \Gamma_{t,\tau}\Delta_\tau
 -\int_t^\tau\Gamma_{t,r}A_rdr
 \mid\mathcal F_t^o
\right],\qquad
\Gamma_{t,r}=e^{\int_t^r\ell_\nu d\nu}>0. \tag{25}
\]
停止边界由 \(v\ge g\) 给非负差；干预边界由
\(v\ge J_\xi(v\circ R_\xi)\) 及 \(J_\xi\) 保序，把后段的非负差传回前段；强制服务边界用同一 \(K,J\) 与正确 conditional mean。对有限个显式边界逆向归纳，并由自然联合跳的完整 generator／鞅项处理其余跳，得 \(\Delta_t\ge0\)。

对 \(\pi^\star\)，上述 residual、障碍差和真正终端差均为 0，故每段等号，拼接后 \(v=Y^{\pi^\star}\)。任意策略已被上界，结论成立。□

不能把 \(\Delta_\tau\) 自动写成 0：\(\tau\) 若是 pending、取消、失败或观察边界，它是对应真实 continuation／边界的差。也不能因给出了 (23)，就宣称光滑解存在或数值解唯一。非光滑问题需要适用的 viscosity comparison、非局部边界与 state-constraint 理论；本定理没有补齐那些分析前件。


## 6. 逐输出风险：条件预算分解，而非可交易财富

### 6.1 定理 D：固定完整策略、固定根 law 的风险等价

令完整策略的最终错误为 \(e_j\in[0,1]\)，实际公开停止时刻为 \(\tau\le T\)，
\(\bar e_j=E_\rho[e_j\mid\mathcal F_\tau^o]\)。
在 usual filtration 下，
\[
E_\rho e_j\le\varepsilon_j \tag{26}
\]
等价于存在 càdlàg、class-D supermartingale \(C^j\)，满足
\[
C_\tau^j\ge\bar e_j,\qquad E_\rho C_0^j\le\varepsilon_j. \tag{27}
\]
正向可选非负 bounded martingale \(C_t^j=E_\rho[\bar e_j\mid\mathcal F_t^o]\)。反向由 optional sampling 与 tower 得
\(E e_j=E\bar e_j\le E C_\tau^j\le E C_0^j\)。
若初始信息平凡且要用满指定 \(c_j\ge E e_j\)，可加常数 slack
\(d_j=c_j-E e_j\)。若 \(C_0\) 随公开 \(I_0\) 变化，只约束其真实根平均，不能按隐藏标签分配。□
