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

若后续 QVI 固定了逐状态初始资本 \(c(I_0)\)，则它只优化该初始分配下的控制；完整根问题还须在
\(E_\rho c(I_0)\le\varepsilon\)
内优化合法可测分配。效用根聚合器是含 encoder／揭示时序的真实递归算子，一般不是 \(E_\rho v(0,S_0,c(I_0))\)。

采用 càdlàg regular version 是实质前件。仅有确定时刻的 adapted bounded supermartingale 不足以对任意随机停止直接用 optional sampling；在随机图上添加非右连续尖峰可破坏该推论。

### 6.2 风险资本的动态必须和状态用同一个联合 law

有完整 martingale representation 时，正向构造可写
\[
dC_t=\alpha_t\,d\bar W_t+\sum_r\beta_{r,t}\,d\widetilde N_t^r. \tag{28}
\]
在 (16) 的**未补偿**约定下，
\[
b_C=-\sum_r\lambda_r\beta_r,\qquad
R_{r,C}=C+\beta_r. \tag{29}
\]
于是 augmented diffusion 为
\[
\begin{pmatrix}\Sigma\\ \alpha\end{pmatrix},\qquad
\tfrac12\operatorname{Tr}\!\left[
\begin{pmatrix}
\Sigma\Sigma^\top&\Sigma\alpha^\top\\
\alpha\Sigma^\top&\alpha\alpha^\top
\end{pmatrix}
D^2_{s,c}v\right]. \tag{30}
\]
跳时 state 与 capital 同时更新，child capital 使用同一 \(K_e\) 分配：
\(\int C_{\rm child}K_e\le C_{\rm parent}\)。
不同输出的 risk allocation 可以相关，不得使用各自不同的条件 law。

一般 Doob–Meyer 分解另有 \(-dA\) 的可预测增过程；若它含奇异变差，必须增设 singular control 边界，不能放进普通 drift 偷渡。对固定根可行 policy 的存在性，定理 D 的 martingale 构造已足够；这不意味着已实现的有界 \(\alpha,\beta\)、有限目录或离散 risk critic 包含该构造。bounded \(C\) 也不推出 integrands 点态有界或控制集紧。

真实实现若计算、查询或更新风险分配有成本，同样必须付费。这个变量不是能赚钱补预算的资产，也不是数学上允许后就免费可得的运行时信息。

### 6.3 共同根 \(\mu\) 不得变成逐节点最坏 law

上述各定理先固定一个 law。若要求对预定根 law 集 \(\mathcal U\) 都满足约束，策略仍是同一个公开信息程序。这里 root 重加权还假定条件于 root world 的执行／观察 kernel 共同固定；改变 kernel 需要重新指定完整 controlled law。以覆盖所有 \(\mu\) 的 reference law \(\rho\) 表示，若
\(W_\mu=d\mu/d\rho\) 已知、有界且定义在完整根世界上，则应对
\[
\bar\xi_j^\mu=
E_\rho[W_\mu e_j\mid\mathcal F_\tau^o] \tag{31}
\]
分配资本。\(W_\mu\) 若隐藏，不能把 (31) 换成
\(E[W_\mu\mid\mathcal F_\tau^o]E[e_j\mid\mathcal F_\tau^o]\)。
对每个 \(\mu,j\)，\(E_\rho C_0^{\mu,j}\le\varepsilon_{\mu,j}\) 才给原约束。无限 law 集或不能有限闭合的权重 posterior 可能产生无限维状态，本稿不据此声称有限维 HJB 已构造。

递归效用在不同 \(\mu\) 下通常还改变 posterior 和 conditional transition；不能把它自动写成 reference 下一个线性加权 terminal moment。可以逐个 \(\mu\) 评价同一完整策略，或研究明确的 robust state；不能无条件在每个节点重新选 \(\mu\)。后者允许 nature 随历史切换条件 law，需要 rectangularity 等额外结构，会改变原问题。

同一目标下严格的逐-law 改善检验是
\[
\inf_{\mu\in\mathcal U}
 \{J_\mu(\pi_{\rm new})-J_\mu(\pi_{\rm old})\}>0, \tag{32}
\]
其中两项使用同一个 \(\mu\)、clock、task 与完整费用。
“两个独立最小值的差”不等于 (32)：若旧值为 \((0,-2)\)、新值为 \((-1,-1)\)，worst-case scalar 上升 1，但第一个 law 下下降 1。只有任务明确只比较 worst-case scalar 时，前者才是那个不同的比较标准。

## 7. “Merton 式”可以借什么，不能直接借什么

### 7.1 共通的是控制结构

本文和连续消费—投资模型都可具有：受控联合状态、未来不确定性、递归／跨期目标、动态约束、Bellman 原理及 feedback。Merton 原论文的财富约束、协方差、消费和投资 FOC 是在可交易资产模型中推导的 [P1]。本模型的 token、query、GPU 时间、held 工作和已提交输出没有由此获得资产收益率或自融资复制意义。

在固定 \(v\) 下，本文的 Hamiltonian 为
\[
H(t,s,\pi;v)=b^\pi\!\cdot Dv+
 \tfrac12\operatorname{Tr}(A^\pi D^2v)+
 a^\pi v(v+4)+
 \sum_r\lambda_r^\pi[v(R_r^\pi)-v(s)]. \tag{33}
\]
如果 \(\pi\) 是连续控制份额且这些对象可微，interior 的分量导数为
\[
\begin{aligned}
\partial_{\pi_i}H={}&
 (\partial_i b)\cdot Dv+
 \tfrac12\operatorname{Tr}((\partial_iA)D^2v)
 +(\partial_i a)v(v+4)\\
&+\sum_r\{(\partial_i\lambda_r)[v(R_r)-v(s)]
       +\lambda_r Dv(R_r)\cdot\partial_iR_r\}. \tag{34}
\end{aligned}
\]
费用累计／risk-capital 分量已包含在完整 state 和 covariance 中；不能在导数里漏掉它们。离散 start、token、取消／提交和 pending 边界不受这个 interior 公式替代。

在 simplex 上，若 \(H\) 对 \(\pi\) 凹、连续可微且满足常规约束前件，则 KKT 条件为：正权坐标的导数等于共同 multiplier；零权坐标的导数不超过它。这在该点是全局充分条件。若只有可微性，则只是必要驻点条件。

例如 \(b\) 仿射、\(\Sigma\) 对 \(\pi\) 仿射、\(D^2v\preceq0\)、\(a\) 仿射，且跳项整体凹，可给此处 Hamiltonian 凹性的一个充分 profile。但 \(f_{yy}=2a\ge0\)，整体 value、神经参数训练、discrete service mixture 并不会因此自动凹。最大化 \(\pi^2\) 于 \([-1,1]\) 的驻点 0 是最小值，就是“只解 FOC 就最优”的反例。

### 7.2 金融闭式解需要另一个专门模型

另考虑真正金融财富
\[
dX_t=[rX_t+\varpi_t(\mu-r)-c_t]dt+
 \varpi_t\sigma\,dW_t. \tag{35}
\]
若 driver 不直接依赖 \(\varpi\) 或 noise-sensitivity \(z\)，没有额外 hedging state，且是无约束 interior solution，则
\[
0=(\mu-r)v_x+\varpi\sigma^2v_{xx},
\qquad
\varpi^\star=-\frac{(\mu-r)v_x}{\sigma^2v_{xx}}. \tag{36}
\]
只有在合适的 CRRA 分离形式、正财富、\(v_{xx}<0\)、相应效用／市场／可积性和约束条件下，
\(v_{xx}=-\gamma v_x/X\)，才得到
\[
\frac{\varpi^\star}{X}=\frac{\mu-r}{\gamma\sigma^2}. \tag{37}
\]
一般状态 hedge、相关资产、杠杆限制或 \(z\)-driver 都增加项或改变最优解。本文有界 \(a\,v(v+4)\) 也一般破坏 CRRA 的齐次分离；(37) 不是本稿 output portfolio 的解。

更不能把 \(\pi_i\) 直接设置为 token softmax 后声称遵循 Merton。实际份额须通过已识别的 \(b,\Sigma,K\)、效用、风险和 paid ledger 影响未来任务值。缺少这些事实时，Merton 只提供随机控制的结构类比。


## 8. 误差、严格改善与有限 max-lower 的可迁移结论

### 8.1 定理 E：固定策略的 residual 运输界

固定一个合法完整策略 \(\pi\)，同一真实 law／clock／任务和完整运行状态。令 \(\widehat v\) 在实际可达域光滑且在共同值盒内。它相对于**实际** generator 的 residual 是
\[
r^\pi=\widehat v_t+\mathcal L^\pi\widehat v+
       f^\pi(\widehat v). \tag{38}
\]
若每段 \(|r^\pi|\le\epsilon_{\rm run}\)，真实 terminal 与 \(\widehat v\) 的差不超过 \(\epsilon_T\)，第 \(k\) 个显式边界缺陷不超过 \(\epsilon_k\)，则
\[
|Y_t^\pi-\widehat v(t,S_t)|
\le
e^{4\bar a T}L_*^{N_B+N_I}
 \left(\epsilon_T+
       E_t\!\int_t^\tau\epsilon_{\rm run}(r)dr+
       E_t\!\sum_k\epsilon_k\right), \quad
L_*=\max(1,\sup_kL_{J_k}). \tag{39}
\]
确定统一误差界可以直接取出条件期望。更精确的表达保留实际同一正运输 \(\Gamma\) 与各边界 secant，不能把不同项的独立 worst transports 相加后冒作同一路径界。

**证明。** 在无显式边界段，将 (25) 改写为
\[
Y_t^\pi-\widehat v_t
=E_t\!\left[
 \Gamma_{t,\tau}(Y_\tau^\pi-\widehat v_\tau)
 +\int_t^\tau\Gamma_{t,r}r^\pi_rdr
\right]. \tag{40}
\]
边界上用 \(J\) 的差商，把 continuation 误差乘以 \(0\le\ell_J\le L_J\)，另加边界缺陷。递归展开只含同一 law 的正权运输；\(\Gamma\le e^{4\bar aT}\)、每条路径最多声明的有限边界数，取绝对值和统一上界即 (39)。□

这里不要求把费用当成可现金平移量。事实上
\[
F_2(-2)-\{F_2(-1)-1\}=-\frac1{15}. \tag{41}
\]
因此“多一单位 terminal 费用”和“flow 后直接减一单位”不是同一目标。共同的 input-dependent encoder 费用也不能在两个非线性根值间任意抵消。

### 8.2 Learned generator 的一个可核误差界

在相同状态／菜单／边界上，对同一 \(\widehat v\)，设
\(\|D\widehat v\|\le K_1\)、\(\|D^2\widehat v\|_F\le K_2\)；
真实与模型的 drift、covariance、\(a\)、reset 和 intensity 差分别有整域界
\(\epsilon_b,\epsilon_A,\epsilon_a,\epsilon_{R,r},\epsilon_{\lambda,r}\)。
则主 y-only profile 满足
\[
|H[\widehat v]-\widehat H[\widehat v]|
\le K_1\epsilon_b+\tfrac12K_2\epsilon_A+4\epsilon_a+
 \sum_r\{\widehat\lambda_rK_1\epsilon_{R,r}
                     +4\epsilon_{\lambda,r}\}. \tag{42}
\]
证明只需逐项加减；\(|v(v+4)|\le4\)、值盒跨度至多 4，reset 用 \(K_1\) 的 Lipschitz 界。一般 jump kernel 的差可以另用值域跨度乘其 TV 界。风险增广状态须使用**完整 augmented covariance** 的 \(\epsilon_A\)。

reset 的梯度界还须覆盖所比较 reset 之间的连线，或直接给这些点对的 Lipschitz 界；跨离散 mode／paid 状态的变化不能只靠连续梯度估计。这个公式不包括 legal menu、first-passage 集、failure 分类、信息揭示或 terminal 绑定的改变。那些变化必须另有合法 state lift／边界缺陷界；只拟合终点 MSE 不能把它们设成零。获取整域导数、law、边界和 viability margin 是真实工作，轨迹上的最大 ULP 不是这种证明。

### 8.3 严格改善门是完整策略的同-law 比较

对两条在同一真实状态可执行的完整策略，若分别有
\(|J_\mu(\pi)-\widehat J_\mu(\pi)|\le E_\mu^\pi\)，则
\[
J_\mu(\pi_{\rm new})-J_\mu(\pi_{\rm old})
\ge
\widehat J_\mu(\pi_{\rm new})-\widehat J_\mu(\pi_{\rm old})
  -E_\mu^{\rm new}-E_\mu^{\rm old}. \tag{43}
\]
右侧严格正、所有原 risk 门满足且物理可行，才证明该 scope 内的 strict improvement。多个固定根 law 用同一 \(\mu\) 的差再取 inf。风险预测误差要独立界定：小效用 residual 不推出风险安全，正 utility gain 也不推出逐输出不退化。

“完整策略”包含为作出选择新增的 encoder、critic、selector、查询、等待、失败及 fallback。若查询消耗了原 suffix 所需的时间或余额，原 suffix 未必仍可行。不能事后假设免费恢复状态。可先预留一个真实可执行 tail，再允许 optional work；或显式评价包括失败在内的整条新程序。

### 8.4 有限 max-lower 的准确结论

在有限无环图、完整同 law 的动作算子、同菜单／终止语义下，假设每个 backup 都有已证明的保序上下包围。以 terminal 区间开始逆向定义
\[
L_s=\max_{a\in A_s}\underline T_{s,a}(L_{\rm child}),
\qquad
U_s=\max_{a\in A_s}\overline T_{s,a}(U_{\rm child}). \tag{44}
\]
精确地选择达到 \(L_s\) 的 action，并在所有 child 使用同一递归规则。若这张策略表通过全部共享 key、paid、预算和可执行性约束，则
\[
L_s\le V_s^{\pi_L}\le V_s^\star\le U_s,
\qquad
0\le V_s^\star-V_s^{\pi_L}\le U_s-L_s. \tag{45}
\]

**证明。** terminal 成立。归纳假设给每个 child 的策略真值不小于其 lower，最优真值不大于 upper；保序和算子包围给每个父动作相应的不等式。取精确 max 并选 lower 达到者即得。共享约束未通过时，选出的逐节点策略未必属于原控制类，(45) 的部署下界便不能照用。□

若对相同 child 值的单步算子包围宽度统一不超过 \(\delta_s\)，并且 \(L_s^{\rm op}\) 是每个动作的至少一个**数值包围算子本身**（上算子或下算子）在共同 child 盒上的 sup 范数 Lipschitz 上界，则可逐节点递推
\[
E_s\le\delta_s+L_s^{\rm op}\max_{\text{实际 child}}E_{\rm child}. \tag{46}
\]
例如使用上算子的 Lipschitz 界时，对同一动作，
\[
\overline T(U)-\underline T(L)
=[\overline T(U)-\overline T(L)]
 +[\overline T(L)-\underline T(L)]
\le L_s^{\rm op}\|U-L\|_\infty+\delta_s.
\]
使用下算子时在 \(U\) 处加减，结论相同；再对动作取 max。若只有真实 \(T\) 的 Lipschitz 界，须分别加减 \(T(U),T(L)\)，仅从上述包围宽度可安全推出 \(2\delta_s+L_T\|U-L\|_\infty\)，不能直接用 (46) 的单个 \(\delta_s\)。

相邻层写法需要显式相邻层 profile；一般 DAG 应保留实际 child，不能用会跳 rank 的 \(E_{t+1}\) 代替所有后继。近似 actor 的完整同菜单 gap 可作为额外非负项加入；已直接评价所选策略时不得重复记账。

式 (45) 是对 finite operator 的结论。把它用于连续问题，还需 (42) 的联合 law/生成元误差、停止边界误差、合法 action approximation 和 h-family。Q24／Q96 的算术误差与统计／representation 误差是不同项。一个 convex critic 目标的 FW gap 也不自动等于 (45) 的 policy regret。

### 8.5 可达权重的角色

(40) 展开得到的有效权重包含：策略诱导的到达概率、实际条件 kernel、flow 差商及边界差商。它们一般随策略变化。固定旧策略的占用分布可以用于拟合旧值，但若新策略访问旧分布未覆盖的状态，就不能据旧分布上的低 MSE 得到新策略改进。

冻结权重仍可有效的情况包括：在整个预定候选类上有统一 coverage／density-ratio 界和统一 residual；或者固定新策略后独立核其真实占用与完整误差；或者直接保持整个共同盒的 operator bounds。只把损失换成“加权 MSE”而没有这些前件，不构成全局 NDU 改善定理。

## 9. 训练：固定推理控制与 foundation-model 更新是两件事

### 9.1 需要冻结的外部目标

如果 encoder、forward transition、decoder 和任务 law 都固定，只学习 \(u\) 或 \(\pi\)，得到的是**推理资源、服务顺序和输出选择控制**。它可以有实质任务收益，但没有因此改变基础生成模型。

若要研究 foundation-model 训练，必须明确参数进入什么真实过程，例如
\[
Z_{\tau_E}=\operatorname{Enc}_{\theta_E}(I_0),\quad
dZ=b_{\theta_F}(S,u)dt+\Sigma_{\theta_F}(S,u)dW,\quad
K_{\theta_F},\quad O=\operatorname{Dec}_{\theta_D}(Z), \tag{47}
\]
并对同一个固定外部递归任务 \(J\) 更新这些参数。若观察 law 也随参数变化，过滤器、条件概率、risk 和可执行费用随之重新评价。不能只提高 utility 网络自己输出的标尺而称质量提升：\(f_\eta=\eta,\ G=0\) 给 \(Y_0=\eta T\)，输出完全不变。

encoder／latent／readout／commit 的真实成本必须进入原物理与效用约定。若任务只给 \(G=-\mathrm{cost}\)，允许零输出且没有缺失惩罚或完成约束，那么“什么也不做”就是最优；这不是 optimizer 的缺陷。应在训练前定义必要输出、缺失错误／终止惩罚或风险与完成约束，不得看到结果后改目标制造改善。

### 9.2 可微路径条件下的递归梯度

首先只考虑具有共同合法观察 filtration、固定参考概率与固定 exogenous-noise coupling 的 pathwise profile。设 forward、控制映射、decoder 及费用可微，状态导数平方可积，允许 dominated differentiation；停止／边界固定或具有已经证明的可微时刻与边界贡献。则在连续段
\[
\dot Y_t=\dot G+\int_t^\tau
 \{a_s(2Y_s+4)\dot Y_s+\dot a_sY_s(Y_s+4)\}ds
 -(\dot M_\tau-\dot M_t), \tag{48}
\]
其中 \(\dot a=a_s'\dot S+a_u'\dot u+a_\theta'\) 是包括 state/actor/参数的全导数。若 \(a\) 是固定外部任务参数，则 \(a_\theta'=0\)；允许控制它时也只在预先固定、已校准且计费的 family 内，不能自由学习评价标尺来抬高目标。forward tangent 同时微分 encoder 初值、\(b,\Sigma\)、reset、decoder 和所有费用。

用同一 integrating factor，固定边界的简化式为
\[
\dot Y_0=
E\!\left[
 \Gamma_{0,\tau}\dot G+
 \int_0^\tau\Gamma_{0,s}\dot a_sY_s(Y_s+4)ds
 \,\middle|\,\mathcal F_0^o
\right],\quad
\Gamma_{0,s}=e^{\int_0^s a_r(2Y_r+4)dr}. \tag{49}
\]
当初始公开信息非平凡时，\(\dot Y_0\) 是 \(\mathcal F_0^o\)-可测随机变量，式 (49) 必须保留这个条件；只有 \(\mathcal F_0^o\) 平凡时才能直接去掉。若另外选定线性根目标 \(E[Y_0]\)，在合法交换导数与期望的前件下才取无条件期望；若完整起点在 encoder／\(I_0\) 揭示之前，仍须沿其真实计费前缀递归运输，不能用无条件均值替代。

例如 \(a=0,\tau=1\)、公开 \(I_0\sim\operatorname{Bernoulli}(1/2)\)、\(G_\theta=-2+\theta I_0\)、\(|\theta|\le1\) 满足本段共同 filtration、光滑性与值盒前件；实际 \(\dot Y_0=I_0\)，而 v1 式 (49) 的无条件右侧为 \(1/2\)。此反例定位了 v1 的条件遗漏。

显式 \(J\) 边界还须 \(J_y\dot Y_{\rm post}+J_s\dot S+J_\theta\)，并把 \(J_y\) 乘入后续运输。可变服务时长或 first-passage 边界另有时间／边界通量项；不能因为 autodiff 没看到它们就当成 0。

这是在额外光滑、可积和同一合法 coupling 下由线性化 (10) 得到的公式，不是任意 token argmax/F32 分支的梯度。若参数改变观察 filtration／条件 law，必须先给合法的共同表示，并计入 filtering／likelihood 导数；仅共用随机 seed 不足以允许微分条件期望。连续 path law 在 diffusion 系数改变时可能互相奇异，不能无条件使用 drift-only Girsanov ratio；合法 pathwise coupling 与 likelihood-gradient 是两种不同的前件。

### 9.3 离散服务／随机策略的 score-function 条件

一个固定离散段为
\[
v_s=F_E(m_s),\qquad m_s=\sum_i p_i(\theta)v_i(\theta).
\]
在固定支持、可微概率及合法交换微分条件下，
\[
\dot v_s=
F'_E(m_s)\!
 \left(\sum_i p_i\dot v_i+\sum_i\dot p_i v_i\right)
 +\partial_EF_E(m_s)\dot E. \tag{50}
\]
当 \(p_i>0\)，第二项可写为
\(E[v_i\,\partial_\theta\log p_i]\)。
随机 action 分布同理，但每段还需沿父图乘正确 flow/边界运输；一般不能用一个未加这些运输的 terminal \(G\) REINFORCE 梯度冒作原递归目标的梯度。

未知／未记录动作的概率与结果不能被补造。仅 logged partial data 需要支持、propensity、联合 next-state/费用/失败观察与适用的 off-policy 界；固定完整策略的全轨迹评价是另一种数据合同。参数改变支持或停止语义时，(50) 不直接适用。

### 9.4 Actor–critic、BSDE critic 与 teacher distillation

critic 可拟合同一 \(J\) 下的 \(v\)，具有 PRP 的模型还可拟合 \(Z,Q\)；其中 \(Z\) 是 noise sensitivity，不是网络权重梯度。小 empirical residual 只有在 coverage、uniform error 与数值前件下，才进入 (39)/(43)。

teacher distillation 可把合法完整控制表映到实际参数类。其充分目标是：对目标策略自身可达的公开 key，实际量化、RNE、clip 和 tie-break 后动作完全一致；或者对偏离给出真实 NDU/risk 误差界。降低 surrogate MSE／hinge 并不等于动作已匹配。全图匹配是更强可选条件，不能把未覆盖 sibling 的标签当作已具备的 counterfactual 数据。

训练 risk critic／对偶乘子可作为搜索方法，但零一风险的 surrogate 不是上界。只有适用的凸性、可行性和强对偶前件，才可从 Lagrange multiplier 推出 constrained optimum；一般神经 actor 不能凭“加了风险惩罚”获得这个结论。

训练／开发／最终评价在候选冻结前约定。已经用于失败诊断、阈值选择、损失设计的内部64或 CAL 是开发证据，不能改名为独立验证。文本、图像、音频、视频的真实生成 law、decoder、费用及 joint task 需要新的预定数据和完整执行测量；有限 synthetic 支持不自动提供这种覆盖。


## 10. Inference MPC 与原生执行的最小数学接口

### 10.1 在真实状态上滚动，而非重置实验

一次合法 MPC 决策至少需要以下对象：

| 接口 | 必须消费／返回的内容 | 对应证明条件 |
|---|---|---|
| \(\operatorname{ObserveState}\) | 已实际可用 latent、joint belief、共同 clock、used/held/remaining、paid/commit、pending 和可见信息身份 | 条件 S；不可读未来标签 |
| \(\operatorname{LegalActions}\) | 当前可达的 wait/refine/start/cancel/paid Emit/stop，含资源 reserve 与 deadline | \(\mathcal D,A,I\)，硬约束不由预测分数决定 |
| \(\operatorname{JointSegment}\) | 共同 next-state／duration／failure／费用／输出的条件 law 或已给误差范围 | (16)–(20)，服务中信息时序 |
| \(\operatorname{ContinuationValue}\) | 同一外部任务的完整 continuation 值区间及误差来源 | (39)/(43)，不能拿 terminal scalar 直接充当所有局部 backup |
| \(\operatorname{RiskAllocation}\) | 同 law 的 child conditional budgets 与逐输出风险上界 | (27)–(31)，不能各节点换 \(\mu\) |
| \(\operatorname{ExecuteAndCommit}\) | 真动作、实际工作、不可逆输出／失败前缀与新的真实状态 | 原状态转移、paid/held 账本，不免费 restore |

这些是模型／实现的字段合同，不是声称已有某套 opcode 或 API 完整实现了它们。

MPC 的有限 horizon 末端必须接一个已知可执行 tail，或用经过证明的 terminal value/risk upper/lower。把 horizon 末端随意设为 0，会使模型偏好推迟成本或不完成输出。critic/selector 自身查询也应先作为一个会耗时、收费、可能失败的真实动作；若无法证明它带来的完整策略改进，可以保持原已承诺的合法 continuation。

**命题（有限次安全替换）。** 在 B1–B3 的可拼接类内，若每次替换都在当前真实状态，以同 law、同任务和真实新增费用评价完整新 tail，给出非负的条件递归改善及合法条件风险预算；并且只进行预定有限次替换，则最终策略不降低原根值且保持风险和物理可行性。若在一个具有正运输质量的可达分支上有统一严格正改善，其他分支不降，则根值严格增加。

证明：从最后一次替换往前归纳，比较与 tower 将非负 tail 差传到父段；物理合法性与条件风险预算逐分支继承。严格分支的差经严格正 flow 差商和正概率传回；若某非恒等 \(J\) 在该区间斜率为 0，则该段可能抹去严格性，须另要求相关边界运输为正。共享静态 actor 不满足拼接条件时，不能使用本命题，须评价整张替换后的共同表。□

### 10.2 程序起点也属于控制问题

cheap fixed program、paid queried program 和 adaptive program 可以共同组成初始可行菜单，但必须在同一个真实任务起点比较。预先固定的完整程序选择无需虚构线上信息；若在线根据 \(I_0\) 选择，就要支付实际读取、特征、selector 和查询成本，并只用真实公开的 \(I_0\)。

只在原 paid graph 内改善 critic，最多达到那个图／控制类的最优上界，不能越过遗漏了 cheap 程序或不同 initial action 的模型边界。若 paid family 的 sound upper 已低于某个合法 cheap program 的 lower，固定其余接口时只改 critic 就无法闭合该差距。反之，一个正的 relaxation 余量只提供可能空间；需要可实现、风险合法且费用核同的 lower 超过 cheap 的 upper，才给真实 strict lift。

### 10.3 HIA 的位置

已存在的 HIA／native typed 边界可承担实际已支持的整数／字节身份、Q52 mass／策略权重验收、预算与 paid 状态转移、允许的 kernel 执行等工作。具体必须以真实 registry、整数宽度、ABI、trap 与实际已跑对象为准。不能凭本文模型假设新的 opcode，不能混同概率 \(q\)、策略混合权重 \(w\)、偏好状态 \(P\) 和连续 effort \(\pi\)。

HIA 可使可执行控制边界、类型和资源账更明确；它不会证明 hidden joint law、encoder 充分性、偏好标定、神经训练全局收敛或所有模态的 decoder 能力。本稿也没有从形式化边界推出性能收益。

## 11. 怎样用新实验支持或证伪这些条件

有限 FIT64 的实际完整图、shared-key 检查、paid/clock 语义与真实 typed readout，能支持相应固定经验任务和执行路径的结论。要把理论用于真正动态生成，需要分别解决以下可证伪问题，而不是把一次有限正结果改名为一般模型。

1. **充分状态／联合 belief。** 预先定义可观察历史和 latent/belief 表示；在同 encoder state 的不同历史上比较完整 action-conditional next-observation、费用、失败和 terminal law。先用已知 joint hidden-chain 模型核 (15) 与 shared covariance；再在真实任务上报告 alias 缺陷与覆盖。有限相同均值或分类正确率不足以识别完整 kernel。

2. **信息时序与 h-family。** 为一组预定时间步长建立同一真实 clock、同一 observation schedule、同一服务／停止与预算语义的联合 kernels。明确每段是否有中途信息，分别记录 first-passage、失败和边界误差。不能用更早看到服务结果的细网格去证明原晚揭示问题的收敛。

3. **完整策略而非单 head。** 候选在训练后冻结，再评价其实际 actor、查询、paid Emit、失败与 fallback 全链。对照必须同 global task、原输出义务、同 \(\mu\) 及相同可比较费用；风险看每输出的真实 error law。若多个完整候选使用同一独立 cal 选择，需同时有效的置信界；旧 CAL／已暴露 UJI 不可重新充当独立证据。

4. **受限 actor 的可实现性。** 对目标 table 自身可达 key 核实际 quantization/clip/tie 后动作是否一致，或给 deviation 的加权误差界。不同 shared keys 的冲突、零频硬预算分支及不可恢复 commit 必须保留。不能把 full-state oracle lower 直接记为共享参数 actor lower。

5. **学习 forward／decoder 的贡献。** 若声称是 foundation training，必须让明确的参数进入 (47)，在冻结外部任务上比较更新前后的完整程序，同时重核模型 law、成本、风险、数值 epoch 和可用信息。还需新的真实 text/image/audio/video 数据、joint assessment 与相应 decoder；本稿不提供未存在的跨模态能力。

6. **失败与外部费用。** 随机 completion、timeout、取消和未知结果的影响须有实际 law 或有界不确定集合。一次全成功执行不识别完整故障率，logical counts 不自动变成物理价格。增加 query 的终端费用定理不覆盖实际延迟改变；延迟须重新进入 clock／pending state。

一个最小可判别的下一对比，是在**同一预定、可辨识的两输出动态任务**上固定 encoder/decoder/transition，比较一个收费固定程序与一个收费共享 actor 的完整动态程序；同时评价充分 belief actor 与受限 encoder actor 的值差／风险差，分别检验控制收益和 representation 缺陷。候选、观察时序、费用、独立评价数据和所有不确定性界先冻结。只有这一层通过，才另开参数进入 (47) 的训练比较；两类收益不能合并归因。

每项可以先用一个已知真 law 的小模型检验推导，再用预先固定的真实任务检验可识别性和执行边界。模型选择、超参数与 error-bound 校准只用训练／开发材料；最终比较和跨域评价须留出此前未用于设计的独立信息。没有这些数据时，本文给的是清晰的可实现数学问题和有条件保证，不是已完成的 foundation-model 训练实验。


## 12. 文献依据、原源接口与已完成核验的范围

### 12.1 一手文献及本次实际阅读范围

**[P1] Robert C. Merton (1971), “Optimum Consumption and Portfolio Rules in a Continuous-Time Model”, Journal of Economic Theory 3, 373–413.**
原 PDF：[Merton_71.pdf](https://www.sfu.ca/~kkasa/Merton_71.pdf)；
DOI：[10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。
本次核读财富约束、§4 动态规划、协方差／hedging 与 FOC 前件。该文支持“消费—投资控制依赖自融资财富和金融假设”的来源说明；本文的 ledger、pending、任务风险和 bounded quadratic driver 由本稿另行定义与证明。

**[P2] Darrell Duffie and Larry G. Epstein (1992), “Stochastic Differential Utility”, Econometrica 60(2), 353–394.**
作者原 PDF：[duffieepstein1992.pdf](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。
本次核读 normalized recursive utility、Proposition 9 的 smooth Bellman 条件和完整 verification proof：它明确需要可测 maximizer、受控 state 的适当解与 martingale 条件。本文没有把其证明直接扩称为所有 hybrid/budget 模型的存在性。

**[P3] Shige Peng (1992), “A Generalized Dynamic Programming Principle and Hamilton–Jacobi–Bellman Equation”, Stochastics and Stochastic Reports 38(2), 119–134.**
原出版社：[10.1080/17442509208833749](https://www.tandfonline.com/doi/abs/10.1080/17442509208833749)。
本次取得的是出版社条目与摘要，支持该文研究 BSDE cost、generalized DPP 和 viscosity HJB 的主题；全文访问未成功，故不声称已逐条核其证明或所有前件。本文定理 A–E 的限定证明已写在正文，未以这个摘要补缺。

**[P4] W. M. Wonham, “Some Applications of Stochastic Differential Equations to Optimal Nonlinear Filtering”, SIAM Journal on Control 2(3), 347–369.**
作者官方目录：[Publications，J07](https://www.control.utoronto.ca/people/profs/wonham/Publications.html)；
原出版社 DOI：[10.1137/0302028](https://epubs.siam.org/doi/10.1137/0302028)。
本次核了作者目录／出版社身份，没有取得并逐页阅读该原论文。§3 是在明确有限 hidden-chain 与 Gaussian joint-observation 前件下的自有推导；不把书目身份冒作当前 encoder 的 filtering 证明。

以上文献仅说明理论来源和适用边界；本稿不复制论文全文或长引文。

### 12.2 与当前有限实现的精确来源关系

下列是此前已完整读取、此次从缓存重新核 UTF-8 bytes／SHA 的 source 身份。本稿没有重新执行它们：

| 来源文件 | 已核原件 bytes / SHA256 | 本文使用范围 |
|---|---|---|
| common_clock_reference.py | 18,142 / 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed | 原条件均值→flow、paid/held、服务与 terminal 约定 |
| common_clock_graph.py | 15,474 / 6f46367f0fbd8bf16b400dd514e427b93f53e1b9d88ecf3794c07f88518ed8df | I0、完整公开历史、联合支持与共享 actor 的范围 |
| task_rebuild_values.py | 18,509 / d8d11459ee33d7e4db4487be67513173081b5326c494114d5e2c5e88135ac4af | 有限 scalar/max-lower 与同表实际 recursive 复核接口 |
| task_rebuild_structure.py | 13,762 / 5f686007a4abb2f7b87be4e361301e3743b8a1fed1fddf7d8cb410c053a11aa7 | 有限 choice 的合法 tail／结构检查范围 |
| task_rebuild_run.py | 9,452 / 227430848b0cd3b2111a9e63bfcd20d37832ecfb94d29f90833c5df84e88d1f2 | 单次入口、实际调用与失败保存的界限 |
| task_rebuild_inputs.py | 15,357 / 9571efb12b4a9b9923b0bfb9427d395093c3c9d8bd40ed157a19a11545b21d6f | 原输入与允许信息绑定 |

它们可由此前完整 CPU600 bundle 583d99e72c08bab8ea47365b88aedaf023670b34 及已保存 source map 接合。后续云生命周期版本改变不自动改变这些科学结论；本稿没有独立声称任何尚未回收的云执行成功。

有限到动态稿的三个精确有理核验已由 Root 明确授权后唯一执行并保存：自然 bundle eeaf83d79838c798bc1066311a935635f406b846；3 cases／34 checks 通过，实际 arithmetic 406/512、gcd steps 183/4096、最大整数位数 21/128。它们检验条件概率→flow 次序、费用非平移及 shared-key sibling 反例，不使用模型／FIT/CAL/UJI 数据，不是连续扩散或新训练的实际验证。当前后续稿未重跑这些核验。

### 12.3 最终适用范围

本文已经给出在列明条件下成立的数学对象、DPP／verification、风险分解和误差／改善规则。以下结论仍需要额外事实，本文没有代为证明：

- 实际 encoder 是否满足受控充分性，或是否有可实施的有限 joint belief；
- 真实 forward／观察／服务／失败／费用 law 与连续 h-family；
- 广义 QVI 的光滑解存在或适用 viscosity comparison；
- 受限共享 actor、有限风险目录与真实数值 kernel 是否实现该最优控制；
- 统计覆盖与独立误差界、实际物理价格及新的跨模态任务泛化。

这几个缺口分别对应信息、动态、分析、实现和数据条件。它们使后续实验有明确的判别目标，同时保留当前有限任务的真实成果与限制。
