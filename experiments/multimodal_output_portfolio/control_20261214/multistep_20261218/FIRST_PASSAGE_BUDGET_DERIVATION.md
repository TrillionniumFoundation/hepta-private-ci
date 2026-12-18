# 首达触发、预算保留与一次原子联合 CE

本文补充 [CONTINUOUS_CONTROL_DERIVATION.md](CONTINUOUS_CONTROL_DERIVATION.md) 留下的 first-passage 边界。以一个固定阈值、原子动作内常系数的 Brownian cell 为基本模型；给出事件、耗时、reset 和真实剩余预算的联合核，再按已声明的原子效用合约评价，末尾说明条件独立多 cell 的连接。它不是一般首达新定理、已实现的连续控制器或新实验，也不把已有前沿工作重新计为本轮贡献。

## 1. 已有来源和本说明的增量

以下源码／文档已经只读核查，均早于本说明；没有重跑其报告中的测试。

| 固定来源 | 已有内容 | 本说明的连接范围 |
|---|---|---|
| main `1c9bba2f4add855f5f47bde99d340bad3b7ab731`，`tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py` | `FullHX.first_hit` 的首达 CDF／折扣首达值与实际算术 AD | 不重新发明 F/G；区分折扣 Laplace 变换与正费用引起的正指数矩 |
| 同一 main，`tools/hcsn/unified_cell_r12_20261031/theory/PROPOSITIONS.md` | killed CTMC 的首事件生存量、reset/recovery、occupancy 区分 | 连续首达与未命中分支必须共同入账 |
| 同一 main，`tools/hcsn/continuous_task_r19_20261101/DERIVATION.md` | 固定网格 STOP/WAIT/延迟 RESET 的切线与适用范围 | 不把固定 horizon／delay 的切线当成可变首达时钟的导数 |
| first-passage frontier `67b04d5833f5660a22c5658a90793f7f76249aa0`，`qualification/hcsn_halfline_transport/{README.md,transport.py,reset_gradient.py}` | 固定半轴的首达、killed transport、一次释放后存活、第二事件、完整后继与可训练 reset 距离的梯度 | 这些核、分支分解与 reset 链式项均已有；本说明只把它们接到物理预算和原子 joint-CE |
| 同一 frontier，`qualification/hcsn_regenerative/FIXED_RENEWAL.md`；`experiments/continuous_spiking_network/reference/{hitting.py,renewal.py}` | 零不应期的解析 renewal 构造、首达密度／敏感度、固定阈值族与不达成情形 | 本文不替代这些 renewal 结果，也不宣称完成多次 reset 的最优控制 |
| integrated-reset frontier `6a5a02835206697d154fc4a1977b4627aad372d9`，`qualification/hcsn_reset_aligned/{README.md,first_hit.py}`、`qualification/hcsn_common_current/MANIFEST.json` | 移动节点 reset、固定支撑／时间下的生成元与 DDE 导数、首事件读出、集成来源绑定 | 支撑迁移、时间／预算边界变化仍需独立链式项 |

首达密度和反射法是标准结果；例如 [Whitt 的 Brownian motion 讲义](https://www.columbia.edu/~ww2040/3106F12/lect1129.pdf) 给出反射原理。下面独立写出密度、归一化和指数积分的推导，避免把外部引用当作当前预算合约的证明。已有 NDU 的 law 导数及 risk adjoint 来源见 [DERIVATION.md](DERIVATION.md)；本说明不声称首次发现这些导数。

**限定增量：** 在以下单 cell 模型中，先保留 emit 和可能的 reset 物理费用，得到有限停止上限；将 hit／timeout 的耗时与剩余预算保留在同一核内；推导原子 CE、常数 payoff 的截断指数积分，以及 cap／阈值可训练时所需的移动边界项。未对整个仓库证明不存在等价公式，也未将研究分支等同于主线生产能力。

## 2. 一次动作的模型与可行域

当前绝对时间为 \(t\)，硬截止为 \(H\ge t\)，剩余物理预算为 \(B\)。原子动作开始时固定

\[
X_u=x+\mu u+\sigma W_u,\quad x<b,\quad a=b-x>0,\quad \sigma>0,
\qquad \tau=\inf\{u\ge0:X_u=b\}.
\]

\(\mu\in\mathbb R\)、\(\sigma\)、阈值 \(b\) 在这个动作内部不变；初始状态是已知点。令工作率 \(c_B>0\)、reset 物理费 \(k_B\ge0\)、保留的 emit 物理费 \(e_B\ge0\)，均为有限常数。采用保守的路径可行域

\[
B\ge e_B+k_B,\qquad
T=\min\left\{H-t,\frac{B-e_B-k_B}{c_B}\right\}<\infty.
\tag{1}
\]

若 \(\tau\le T\)，动作在 \(u=\tau\) 结束并立即 reset 到固定 \(r<b\)，剩余预算为 \(B-c_Bu-k_B\)。若 \(\tau>T\)，在 \(T\) timeout，状态为 \(X_T<b\)，剩余预算为 \(B-c_BT\)，**不扣未发生的 reset 费**。两个分支都至少保留 \(e_B\)；timeout 分支还至少剩 \(e_B+k_B\)。这是由 \(c_Bu\le c_BT\le B-e_B-k_B\) 逐路径保证的，不是平均费用约束。

这不是最大的可行域：若允许晚到但付不起 reset 时进入显式失败状态，可以设计另一合约及其事件核。不能只把 (1) 中的 \(k_B\) 去掉而仍无条件 reset。\(c_B=0\) 需另行定义 \(T=H-t\) 并保留费用；本公式没有除零延拓。\(T=0\) 时定义确定 timeout：耗时零、状态 \(x\)、预算 \(B\)，接终止／失败合约，不允许用零时长继续动作制造无限循环。

预算足够支付 emit 不代表当前包满足交付定义；continuation 必须独立检查交付、未来动作及失败语义。多模态输入若在原子内部改变 drift、noise、阈值，或其他相关状态继续随机演化，则下面的一维常系数核不再是完整 law。可在下一决策时刻重新定参；要在原子内部更新，须使用更大的联合状态或相应的非齐次首达模型。

## 3. 首达密度、killed 密度与归一联合核

记 \(\varphi_v(z)=(2\pi v)^{-1/2}\exp[-z^2/(2v)]\)，\(\Phi\) 为标准正态 CDF。对 \(u>0,y<b\)，

\[
f_\mu(u)=\frac{a}{\sigma\sqrt{2\pi u^3}}
 \exp\left[-\frac{(a-\mu u)^2}{2\sigma^2u}\right],
\qquad
p^b_\mu(u,x,y)=e^{\mu(y-x)/\sigma^2-\mu^2u/(2\sigma^2)}
 \left[\varphi_{\sigma^2u}(y-x)-\varphi_{\sigma^2u}(y+x-2b)\right].
\tag{2}
\]

\(p^b_\mu(u,x,y)dy=\mathbb P_x(X_u\in dy,\tau>u)\) 是**未归一**的 killed law，不能误用普通终点 Gaussian 或先除以 survival 后漏乘 survival。首达 CDF 和生存量分别为

\[
F_\mu(u)=\Phi\left(\frac{\mu u-a}{\sigma\sqrt u}\right)
 +e^{2\mu a/\sigma^2}\Phi\left(\frac{-\mu u-a}{\sigma\sqrt u}\right),
\qquad S_\mu(u)=1-F_\mu(u).
\tag{3}
\]

**证明。** 零 drift 下，反射原理给出 (2) 方括号中的吸收核。对路径施加常 drift 的有限时间指数倾斜，其端点权重为 \(\exp[\mu(y-x)/\sigma^2-\mu^2u/(2\sigma^2)]\)，得到 (2)。由于 \((y+x-2b)^2-(y-x)^2=4(b-x)(b-y)>0\)，该核非负，并在 \(y=b\) 为零。对 \(y<b\) 积分，完成平方后得到
\(S_\mu(u)=\Phi((a-\mu u)/(\sigma\sqrt u))-e^{2\mu a/\sigma^2}\Phi((-a-\mu u)/(\sigma\sqrt u))\)，即 (3)。边界向外通量为 \(-\sigma^2\partial_y p^b_\mu(u,x,b^-)/2=f_\mu(u)\)；因此 \(F'_\mu=f_\mu\)、\(F_\mu(0)=0\)，且 \(\int_0^T f_\mu du+\int_{-\infty}^b p^b_\mu(T,x,y)dy=1\)。证毕。

取事件标记 \(J\in\{\mathrm H,\mathrm N\}\)、动作耗时 \(U\)、后状态 \(Y\)、后预算 \(B'\)。对 \(T>0\)，联合概率核为

\[
\begin{aligned}
K(\mathrm H,du,dy,dB')&=\mathbf1_{(0,T]}(u)f_\mu(u)du\,
 \delta_r(dy)\,\delta_{B-c_Bu-k_B}(dB'),\\
K(\mathrm N,du,dy,dB')&=\delta_T(du)\,
 \mathbf1_{y<b}p^b_\mu(T,x,y)dy\,\delta_{B-c_BT}(dB').
\end{aligned}
\tag{4}
\]

式 (2)–(3) 证明 (4) 总质量为 1，并由 (1) 得到预算可行性。\(\tau=T\) 在此非退化域中概率为零，故端点分配无歧义。timeout 在耗时坐标有原子、在存活状态坐标仍有分布。hit 分支的后状态虽然固定为 \(r\)，后时间和后预算仍随首达时刻变化。

## 4. 原子 joint-CE 与首达边界的含义

当前风险 \(\rho\ge0\)、折扣率 \(\delta\ge0\) 固定。令 \(C_U(u)\) 为**当前原子合约**规定的累计效用费用，\(C_U(0)=0\)；\(k_U\ge0\) 是以当前效用单位记账的 hit/reset 费用。两者与物理费用 \(c_Bu,k_B\) 不混用。可以选 \(C_U(u)=c_Uu\)，或另行注册带内部折扣的费用；这里不暗中将两种合约视为相同。\(V_H,V_N\) 是明确的后续价值／终止价值，定义

\[
\begin{aligned}
q_H(u)&=-C_U(u)-k_U+e^{-\delta u}
 V_H(t+u,r,B-c_Bu-k_B),\\
q_N(y)&=-C_U(T)+e^{-\delta T}
 V_N(t+T,y,B-c_BT).
\end{aligned}
\tag{5}
\]

若 \(\rho>0\)，则一次原子动作的精确评价是

\[
\begin{aligned}
M={}&\int_0^T e^{-\rho q_H(u)}f_\mu(u)\,du
 +\int_{-\infty}^{b}e^{-\rho q_N(y)}p^b_\mu(T,x,y)\,dy,\\
Q_{\rm atom}={}&-\frac1\rho\log M.
\end{aligned}
\tag{6}
\]

**条件与证明。** 若两个分支 payoff 都有界，则 (4) 的概率性使 \(0<M<\infty\)，直接对联合核积分就是 (6)；\(\rho=0\) 时按同核取 \(q\) 的期望，并由支配收敛得到零风险极限。可放宽为适当的指数可积性与换极限条件，但有限 \(T\) 本身不足以控制任意价值函数：例如 \(V_N(y)=-y^4\)、\(\rho>0\) 会使 Gaussian 型存活尾上的指数矩发散。不能因动作有限时长就自动宣称一般 CE 有限。

式 (6) 中 \(V_H(t+u,r,B-c_Bu-k_B)\) 必须留在时间积分里；\(r\) 固定不意味着 continuation 固定。随机 \(e^{-\delta U}\) 也不能拉出 CE 或替换为 \(e^{-\delta\mathbb EU}\)。动作层若先抽取 \(\alpha\sim\pi\)，当前统一 \(\rho\) 下的严格联合值是 \(-\rho^{-1}\log\sum_\alpha\pi_\alpha M_\alpha\)，不是 \(\sum_\alpha\pi_\alpha Q_\alpha\)。核近似还必须分别保留稀有事件与预算支持；总质量约等于 1 不能证明稀有分支保真，已有 halfline transport 前沿对此已有明确示例。

**与内部动态递归的关系。** (6) 把整个等待到 \(\tau\wedge T\) 的动作注册为一次结算区间。若内部还允许改变控制、随状态重定 \(\rho\)、在多个中间时刻递归折扣风险，则不能仅凭这个端点核把它压成一次固定风险 CE。一个需保留的特殊情形是：\(\rho\) 恒定、无折扣、累计成本可加、同一 filtration 下使用条件 entropic CE 时，指数变换和塔式法则确实给出嵌套与一次评价的一致性；不能笼统声称两者永不相同。一般的动态 NDU 参数、内部控制／重结算要另外证明这种一致性。

**有限阈值的 reset trace。** 保持 \(T>0\)、\(B\) 与其余参数固定，假定 (5) 的 payoff 一致有界、\(C_U\) 在 0 连续、\(V_H\) 在 \((t,r,B-k_B)\) 连续。当 \(x\uparrow b\) 时，(3) 给出对任意 \(\epsilon>0\)，\(\mathbb P(\tau>\epsilon)\to0\)。由有界性、依概率收敛及 (5)–(6)，

\[
\lim_{x\uparrow b}Q_{\rm atom}(t,x,B)
 =-k_U+V_H(t,r,B-k_B).
\tag{7}
\]

这就是这个**强制首达 reset 原子动作**的非局部价值边界；它不是任意最优值的 smooth fit，也不覆盖 \(T=0,x=b\) 的联合角点。首达 law／边界取代的是对应的 hitting 机制，不是有限 Poisson 强度积分中的一个任意常数 hazard。多次 reset 需要每次从新的时间、预算和状态重新建立允许的核，并排除爆炸／无限零时长决策；(7) 没有替代这些证明。

## 5. 常数完成／timeout payoff 的可核查闭式特例

取 \(\delta=0\)、\(C_U(u)=c_Uu\)、\(c_U\ge0\)，并令 \(V_H\equiv v\)、\(V_N\equiv w\) 为有限常数。写 \(\lambda=\rho c_U\)，则

\[
M=e^{-\rho(v-k_U)}I_\lambda(T)
 +e^{-\rho w+\lambda T}S_\mu(T),\qquad
I_\lambda(T)=\int_0^T e^{\lambda u}f_\mu(u)\,du.
\tag{8}
\]

特别地 \(k_U=0\) 时即为完成值 \(v\) 与失败／timeout 值 \(w\) 的两分支式。失败是显式 payoff，不把缺失的未命中质量丢弃。

**截断指数积分。** 由 (2) 展开平方，

\[
I_\lambda(T)=\frac{a e^{a\mu/\sigma^2}}{\sigma\sqrt{2\pi}}
 \int_0^T u^{-3/2}
 \exp\left[-\frac{a^2}{2\sigma^2u}
 -\left(\frac{\mu^2}{2\sigma^2}-\lambda\right)u\right]du.
\tag{9}
\]

若 \(\lambda\le\mu^2/(2\sigma^2)\)，令 \(\kappa=\sqrt{\mu^2-2\sigma^2\lambda}\ge0\)。逐点有

\[
e^{\lambda u}f_\mu(u)
 =e^{a(\mu-\kappa)/\sigma^2}f_\kappa(u),\qquad
I_\lambda(T)=e^{a(\mu-\kappa)/\sigma^2}F_\kappa(T).
\tag{10}
\]

**证明。** 两侧密度的比值为 \(\exp[a(\mu-\kappa)/\sigma^2-(\mu^2-\kappa^2)u/(2\sigma^2)]\)；乘 \(e^{\lambda u}\) 后时间项抵消，再积分，得 (10)。\(F_\kappa\) 使用 (3)，只是 drift 换为 \(\kappa\)。临界 \(\kappa=0\) 也合法，此时 \(F_0(T)=2\Phi(-a/(\sigma\sqrt T))\)。证毕。

当 \(\lambda>\mu^2/(2\sigma^2)\) 时，有限 \(T\) 上 (9) 仍有限：在 \(0\) 附近由 \(\exp[-a^2/(2\sigma^2u)]\) 控制，在其余紧区间上连续。不能给实平方根偷偷截零，或用 (10) 的实根公式返回错误值；可使用 (9) 的实积分表示。数学有限也不保证普通浮点 \(\exp\) 不溢出，实际实现须单独设计 log-domain 计算及误差／拒绝域。

三个解析一致性核查无需新实验：\(I_0(T)=F_\mu(T)\) 对所有 drift 符号成立；\(T\downarrow0\) 时 (8) 趋于 \(e^{-\rho w}\)，故值趋于 \(w\)；\(\rho\downarrow0\) 时

\[
Q_0=(v-k_U)F_\mu(T)+wS_\mu(T)
 -c_U\left[\int_0^T u f_\mu(u)du+TS_\mu(T)\right],
\quad
\mathbb E(\tau\wedge T)=\int_0^T S_\mu(u)du.
\tag{11}
\]

最后一个等式由尾积分公式或分部积分直接得到；timeout 没有扣虚构的 reset 效用费或物理费。

## 6. 为什么不能无条件使用无限首达时长的 MGF

本节仍针对 (8) 的无折扣、线性费用合约。由 (2)，当 \(u\to\infty\) 时

\[
e^{\lambda u}f_\mu(u)
 \sim \frac{a e^{a\mu/\sigma^2}}{\sigma\sqrt{2\pi}}
 u^{-3/2}\exp\left[\left(\lambda-\frac{\mu^2}{2\sigma^2}\right)u\right].
\tag{12}
\]

所以只对有限命中分支的积分 \(I_\lambda(\infty)\) 而言，有限的充要条件是 \(\lambda\le\mu^2/(2\sigma^2)\)，包括等号；临界尾为 \(u^{-3/2}\)，仍可积。此时由 (10) 和 \(F_\kappa(\infty)=1\)，
\(I_\lambda(\infty)=\exp[a(\mu-\sqrt{\mu^2-2\sigma^2\lambda})/\sigma^2]\)。但其对 \(\lambda\) 的临界左导数发散，因为增加的因子 \(u\) 使尾变成 \(u^{-1/2}\)。不能因函数值有限便宣称临界参数梯度有界。

- \(\mu>0\) 时命中概率为 1；若 \(\rho c_U>\mu^2/(2\sigma^2)\)，无期限 payoff \(v-k_U-c_U\tau\) 的指数矩为无穷，\(\rho>0\) 的 CE 为 \(-\infty\)。
- \(\mu=0\) 时也几乎必然命中，但任意 \(\rho c_U>0\) 都使指数矩发散。\(c_U>0\) 时风险中性的预期等待费同样无穷，因为 \(\mathbb E\tau=\infty\)。
- \(\mu<0\) 时 \(\mathbb P(\tau<\infty)=e^{2\mu a/\sigma^2}<1\)。\(I_\lambda\) 只是 defective hit law 的变换，不包含永不命中的质量；若费用在未命中路径上无限累积，则正概率的该事件已使效用为 \(-\infty\)。需要 timeout／失败合约，不能把该质量静默删去或条件化后声称是原问题。

这些结论由 (12) 的尾积分与 (3) 的极限证明。有限预算、\(c_B>0\) 的本模型本来就禁止无限运行；此处是说明把金融代码中合法的折扣首达 Laplace 值直接用于正费用指数矩，会改变适用域。有限 \(T\) 的 (8) 不受该无限时域阈值限制。

## 7. encoder、阈值和 cap 可训练时的完整微分

对参数 \(\theta\) 求导前，先选定共同的实际坐标表示。假设在一个参数邻域内 \(a\ge a_{\min}>0\)、\(\sigma\ge\sigma_{\min}>0\)、\(0<T_{\min}\le T\le T_{\max}<\infty\)，各参数及 (5) 足够光滑；要求下面被微分的积分有统一可积支配。分支 payoff 与其导数有界是一个便利的充分设置；更弱增长条件需单独证明。不能在 \(a=0,T=0\) 或可行域切换处直接套用光滑公式。

固定 \(\rho>0\)，定义
\(A(u,\theta)=e^{-\rho q_H(u;\theta)}f_{\mu_\theta}(u)\)，
\(C(y,\theta)=e^{-\rho q_N(y;\theta)}p^{b_\theta}_{\mu_\theta}(T_\theta,x_\theta,y)\)。密度还隐含 \(a_\theta,\sigma_\theta\)。Leibniz 公式给出

\[
\begin{aligned}
\nabla_\theta M={}&\int_0^{T_\theta}\nabla_\theta A(u,\theta)du
 +A(T_\theta,\theta)\nabla_\theta T_\theta\\
&+\int_{-\infty}^{b_\theta}\nabla_\theta C(y,\theta)dy
 +C(b_\theta^-,\theta)\nabla_\theta b_\theta,\\
\nabla_\theta Q_{\rm atom}={}&-\frac{\nabla_\theta M}{\rho M}.
\end{aligned}
\tag{13}
\]

这里积分内的微分保持 \(u\) 或 \(y\) 坐标固定，却包含 \(C\) 内 \(T_\theta\) 的全部依赖：killed density 的时间、累计费用、continuation 的时间和预算都要微分。对有界、连续的 timeout payoff，\(p^b(T,x,b^-)=0\) 使最后一个显式空间端项为零；但 \(b_\theta\) 改变 \(a_\theta\)、反射核和 hit 密度的项仍存在。奇异边界 payoff／不同支撑模型不能预设这个端项为零。

可行 cap 在固定 active branch 内满足

\[
\nabla T=\nabla H-\nabla t\quad\text{（deadline branch）},\qquad
\nabla T=\frac{\nabla B-\nabla e_B-\nabla k_B}{c_B}
 -\frac{B-e_B-k_B}{c_B^2}\nabla c_B
 \quad\text{（budget branch）}.
\tag{14}
\]

两 branch 相等时，\(\min\) 一般不可微，只能讨论相应方向导数／广义导数或另行注册的平滑模型。若费用或风险还由 encoder 状态生成，其链式项也属于总导数。特别地，\(q_H\) 的导数包括 \(r_\theta\)、\(t_\theta+u\)、\(B_\theta-c_{B,\theta}u-k_{B,\theta}\) 及价值函数自身参数；原 law 梯度公式没有授权把这些项设零。

当 \(\rho=\rho_\theta\) 也可变时，在 (13) 中对 law／payoff 求导的固定风险部分之外，另加

\[
\frac{\mathbb E_{\widetilde K}[q]-Q_{\rm atom}}{\rho}\nabla_\theta\rho,
\qquad d\widetilde K=\frac{e^{-\rho q}}{M}\,dK.
\tag{15}
\]

这是已知 CE 链式法则在 (4) 的带事件核上的应用。不得同时在 (13) 的指数导数内微分 \(\rho\)，又额外加 (15)。固定 \(\rho=0\) 时直接微分期望；若也求风险方向，在上述有界 payoff 情形，或零风险邻域具有适当指数支配并有二阶矩时，使用 \(-\tfrac12\operatorname{Var}_K(q)\nabla\rho\) 的延拓。仅有二阶矩不保证正风险邻域的 CE 存在。改变采样表示时同样要避免把同一随机依赖同时计为 score 和路径导数。显式积分／adjoint 是反向求导的组织方式，不证明 encoder 或生成器训练免除链式法则。

## 8. 与既有 Bellman 误差账本相接：固定核的非扩张性

这节是既有单调 CE／控制误差链在 (4) 上的应用，不是新的一般收缩定理。固定前状态、物理核 \(K\)、费用、\(\rho\) 和 \(D=e^{-\delta U}\in[0,1]\)。timeout 取固定终止值 \(G\)，hit 后 continuation 为 \(V\)，记
\(\mathcal T[V]=\operatorname{CE}_\rho(-C+D V(\text{next}))\)，其中 timeout 分支按固定 \(G\) 解释。

若 \(V\le W\)，则逐路径 payoff 有序，CE 的单调性给出 \(\mathcal T[V]\le\mathcal T[W]\)。若 \(\|V-W\|_\infty\le\epsilon\)，两 payoff 的差不超过 \(\epsilon\)；结合现金可加性 \(\operatorname{CE}_\rho(X+c)=\operatorname{CE}_\rho(X)+c\)，得

\[
|\mathcal T[V]-\mathcal T[W]|\le\|V-W\|_\infty.
\tag{16}
\]

有界域内可微时，任意 value 扰动 \(h\) 的导数为

\[
D_V\mathcal T[V]h
 =\mathbb E_{\widetilde K_V}
 [\mathbf1_{J=\mathrm H}e^{-\delta U}h(\text{next})],
\quad
L_V\le\mathbb E_{\widetilde K_V}
 [\mathbf1_{J=\mathrm H}e^{-\delta U}]\le1.
\tag{17}
\]

证明只需在 (6) 的 hit 积分内微分并除以 \(M\)；\(\rho=0\) 时使用原物理核。timeout 若也继续并依赖 \(V\)，则去掉 (17) 的 hit 指示，(16) 仍成立。风险倾斜的 value Jacobian 不等于实际工作／占用量，后者仍由物理 \(K\) 计算。

不能只因 \(\delta>0\) 就宣称整个状态域上统一严格收缩：Brownian 首达时长可任意接近零，因此 \(\sup e^{-\delta U}=1\)。例如另有统一最小持时可给严格折扣界；或在固定终止的 timeout 合约下，若统一 \(K(J=\mathrm N)\ge s_0>0\)、\(\rho\le\bar\rho\)，且候选价值函数及其线段之间所有分支 payoff 的振幅不超过 \(R\)，则
\(\widetilde K_V(J=\mathrm N)\ge s_0e^{-\bar\rho R}\)，由 (17) 得到 \(L\le1-s_0e^{-\bar\rho R}<1\)。这些是额外条件，不能从正折扣本身推得。

(16) 可以接已有的有限层残差／逼近误差累计：若明确限制最多 \(N\) 次原子决策、同核同支持下每层算子误差至多 \(\epsilon_n\)，归纳给出初值误差不超过终端误差加 \(\sum_{n=1}^N\epsilon_n\)。对相同固定可行动作集取最大值仍保留 (16)。有限物理时间本身不自动给出统一决策次数上界，不能凭 \(H<\infty\) 直接套有限 \(N\) 结论。该界也不约束模型 law 的误差：若 \(\theta\) 改变 \(K,T\)、预算可行域或 reset，仍需 (13)–(15) 及支持／边界分析，不能用 value 的 1-Lipschitz 常数替代完整模型梯度或跨域误差界。

## 9. 一个直接对应多输出的条件独立连接

可以在同一个原子动作内同时运行有限个 cell \(m=1,\ldots,M\)，到**第一个**命中或 timeout 就重新决策。这里只讨论：给定完整当前状态后，Brownian 噪声条件独立；各 \(\mu_m\in\mathbb R,\sigma_m>0\)，所有系数和阈值在原子内冻结；初距均严格为正。各 cell 的 \(f_m,p_m,S_m\) 使用 (2)–(3)，其中 \(p_m(u,x_m,y_m)\) 的域为 \(y_m<b_m\)。

所有活跃 cell 都运行到首事件时刻，所以物理费用率是 \(c_B^{\rm all}=\sum_m c_{B,m}>0\)。若事件 \(j\) 只 reset 第 \(j\) 个 cell 并收取 \(k_{B,j}\)，则一个保守 cap 是

\[
T=\min\left\{H-t,\frac{B-e_B-\max_j k_{B,j}}{c_B^{\rm all}}\right\},
\quad B\ge e_B+\max_j k_{B,j}.
\tag{18}
\]

对 \(0<u\le T\)，首个命中为 \(j\)、其余状态为 \(y_{-j}\) 的联合密度为

\[
f_j(u)\prod_{m\ne j}p_m(u,x_m,y_m)\,du\,dy_{-j}.
\tag{19}
\]

该分支 reset 后为 \((y_1,\ldots,r_j,\ldots,y_M)\)，剩余预算是
\(B-c_B^{\rm all}u-k_{B,j}\)。无命中分支的耗时固定为 \(T\)、后状态联合密度为
\(\prod_m p_m(T,x_m,y_m)dy\)，剩余预算为 \(B-c_B^{\rm all}T\)，没有 reset 费用。独立且连续的首达 law 使同时命中的概率为零；有共享噪声的模型不能使用这一结论或乘积式。

**归一化证明。** 条件独立性给出 \(\mathbb P(\min_m\tau_m>u)=\prod_mS_m(u)\)。对 \(u\) 求导，
\(-\partial_u\prod_mS_m(u)=\sum_j f_j(u)\prod_{m\ne j}S_m(u)\)。积分并加上 \(\prod_mS_m(T)\) 等于 1；(19) 对其他状态积分正是各项，故构成完整核。(18) 同时保证每一种 winner 分支和 timeout 分支保留 emit 费用。证毕。

将 (19) 的后续 \(V\) 和真实累计效用费用代入 (6) 的相同 joint-CE 规则即可。全局 \(V\)／交付效用可以耦合文字、声音、图像和视频；原子动力学条件独立并不要求目标可分。若 \(C_U(u)=u\sum_m c_{U,m}\)，所有已运行 cell 的效用费用也要计入，不能仅扣 winner 的费用。

这只是一种冻结动作的 event-driven kernel。共享噪声、交互 drift、耦合 reset、不同 action 时钟或中途输入更新，都需要真实联合 killed law 或新的状态模型；各模态边际 hit rate 不足以恢复 (19)。它没有给出模态分配的 Merton 闭式最优比例，也不证明真实生成器满足这些独立性或 diffusion 假设。

## 10. 可接入的接口与仍未闭合的范围

对一个确定的候选原子动作，最小接口应返回 (4) 或 (19) 中的事件、耗时、后状态、真实物理费用和 (5) 的效用费用，而非只返回 hit 概率或平均时长。决策层可以比较合法 emit、这个首达动作及其他已定义动作；各候选的可行掩码先按完整支持检查。只有 controller 改变政策时，可以复用固定模型下的核；训练 drift／noise／encoder／threshold 时还须实现并验证 (13)–(15)。数学相等不保证数值尾部精度、积分误差或浮点有效域。

本说明证明的是上述关系在已列条件和原子合约下成立。没有执行新数值实验或训练，没有把公式接入已冻结 H4 actor，没有证明真实四模态 encoder 状态充分、生成质量服从此 diffusion、学习到的噪声已经校准、全局 NDU 存在唯一、无限次 reset 不爆炸、一般最优策略或神经网络全局收敛。Merton 模板与 Duffie–Epstein 递归效用的适用限制仍遵循 [连续推导](CONTINUOUS_CONTROL_DERIVATION.md)；有限首达核并不能单独关闭全模态训练与推理的剩余 blockers。

固定版本索引：

- [main 的 HCSN 来源目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1c9bba2f4add855f5f47bde99d340bad3b7ab731/tools/hcsn)。本说明读取的 r11 kernel、r12 propositions、r19 derivation 与研究基线 `b6a6de490cbba6cf5597b6111b3aa0c30bb42b82` 的 Git blob 分别相同：`509a4811d9f6ac9b96ef8933e82bd8ad6045f040`、`3a439618f0afad31aa7fc00ef68dbed2185405ed`、`5d2b65e424b3687a2d0b47533347979828f1b8c4`。
- [已有半轴首达、存活、renewal transport 与 reset 梯度](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67b04d5833f5660a22c5658a90793f7f76249aa0/qualification/hcsn_halfline_transport)；[已有解析零不应期 renewal 构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67b04d5833f5660a22c5658a90793f7f76249aa0/qualification/hcsn_regenerative/FIXED_RENEWAL.md)。
- [已有 integrated reset 的来源清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6a5a02835206697d154fc4a1977b4627aad372d9/qualification/hcsn_common_current/MANIFEST.json)；[moving-grid reset 模型与导数范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6a5a02835206697d154fc4a1977b4627aad372d9/qualification/hcsn_reset_aligned/README.md)。
- [既有固定核控制误差链与预算支持限制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1623d7d57460810f42101669b00e70ed435f0f16/experiments/multimodal_output_portfolio/control/continuation_20261217/CONTROL_ERROR_CHAIN_ZH.md)。本说明只应用其固定核／支持要求；不将并发研究前沿的已有误差账本作为本轮新贡献。
