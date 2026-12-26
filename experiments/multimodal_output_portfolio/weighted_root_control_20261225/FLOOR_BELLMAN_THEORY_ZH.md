# cap40 完整 root 的 floor 策略闭包 oracle 与误差界

适用 profile：`hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40`。以下结论固定全部生成物理参数、真实转移、target law、signal law、偏好 driver、时域和收费合同，只优化完整可见状态上的动作概率。这里没有优化这些 law 来提高 NDU。

## 1. 三动作 floor 混合的精确解

对一个非终端状态，令 \(Q=(Q_0,Q_A,Q_B)\)，\(\eta>0\)，\(0\le\varepsilon\le1/3\)，可行闭包为

\[
\mathcal P_\varepsilon=\{\pi\in\mathbb R^3:\pi_i\ge\varepsilon,\ \sum_i\pi_i=1\}.
\]

其动作聚合为 \(C_\pi(Q)=-\eta^{-1}\log\sum_i\pi_i e^{-\eta Q_i}\)。写 \(\pi_i=\varepsilon+(1-3\varepsilon)r_i\)，\(r\) 为 simplex 分布。由于对数单调，最大化 C 等于最小化对 r 线性的指数 moment，故

\[
\mathcal T_\varepsilon(Q)=\max_{\pi\in\mathcal P_\varepsilon}C_\pi(Q)
=-\frac1\eta\log\left[
\varepsilon\sum_i e^{-\eta Q_i}+(1-3\varepsilon)\min_i e^{-\eta Q_i}\right].
\]

若最佳 Q 动作唯一，可取其概率 \(1-2\varepsilon\)，另外两动作各 \(\varepsilon\)。若多个动作并列最佳，剩余 \(1-3\varepsilon\) 概率可以分配在这些最佳动作上；固定动作顺序可提供一致的 tie-break。终端只有 Emit，不对不存在的动作强加 floor。

本 profile \(\varepsilon=1/16\)，所以唯一最佳动作概率14/16，其余各1/16。原有限 logits 的形式 \(\pi=\varepsilon+(13/16)\operatorname{softmax}(\ell)\) 对全部动作严格高于 floor；当并非所有动作都并列最优时，它通常只能趋近上式边界，不能用有限 logits 恰好到达。全部动作等值或 \(\varepsilon=1/3\) 为例外。

## 2. 完整两层 Bellman 归纳

物理预算扣初始1单位后为39，扣一次 refinement18后为21，扣第二次后为3；Emit占3。每个非终端状态先对动作 a 的两个**实际可见结果类**求原 weighted 隐式值，再扣当前18单位费用：

\[
Q_a(s)=I_{p_a(s),b(s)}\big(V(s_{a,-}),V(s_{a,+})\big)-18\,PRICE,
\quad Q_0(s)=T(s)-3\,PRICE.
\]

节点值取 \(V(s)=\mathcal T_\varepsilon(Q(s))\)。最后按既定请求分布做 context CE，且在其内扣初始1单位费。

原 weighted 核在声明盒 \([-.35,1]\)、\(2AR<1\) 下逐子值单调，动作 CE 与 context CE 也单调。强制 Emit 层先确定最优子值；父节点对每个动作使用这些子最优值，应用三动作闭式解；再回到最初节点，得到固定模型的有限 floor 策略闭包最优值。两层内的全路径状态均已包含在树中，不存在额外隐藏的未来控制自由度。

该论证要求策略由**完整可见状态/结果等价类**定义。对于同一可见状态，未来条件核、target law、偏好状态、预算与目标必须相同，或增加可见 belief 使它们相同。隐藏创新 sign 不可作为额外策略输入；等价结果类必须给出一致的未来值和策略。不能独立给两个不可区分的私有路径选择不同动作。

共享神经 actor 参数或只看15维输入的 actor 是上述类的受限子类；它可能不能实现全状态 oracle，因而此处不是神经参数的全局最优性。构造完整 oracle 时必须自底向上重新计算 weighted backup；直接贪心已有 actor 的 Q 只是对既定 continuation 的一步改进，不是完整 Bellman oracle。

## 3. Q 误差与原有限 logits 策略的 value regret

固定 \(\pi\) 的 entropic CE 对 Q 单调且现金平移不变，故 \(|C_\pi(Q)-C_\pi(\widehat Q)|\le\|Q-\widehat Q\|_\infty\)。取可行策略上的最大值后，\(\mathcal T_\varepsilon\) 同样为1-Lipschitz。

在每一层 t 的所有合法完整可见状态上，假设

\[
\|\widehat Q_t-Q_t^*\|_\infty\le e_t.
\]

对实际 floor 策略 \(\pi_t\)，定义它在估计 Q 上的优化差

\[
\omega_t=\sup_s\left[
\mathcal T_\varepsilon(\widehat Q_t(s))-C_{\pi_t(s)}(\widehat Q_t(s))\right]\ge0.
\]

若精确实现闭包贪心，则 \(\omega_t=0\)。原共享有限 logits actor 通常有非零 \(\omega_t\)，不能省略。\(\omega_t\) 是策略优化差，与 driver 三次项系数 \(\kappa\) 不同。

两次应用1-Lipschitz性得到一步策略差

\[
\mathcal T_\varepsilon(Q_t^*)-C_{\pi_t}(Q_t^*)\le2e_t+\omega_t.
\]

令 \(D_t=\sup_s(V_t^*(s)-V_t^\pi(s))\)。原 weighted 的两子导数之和为 \(1/(1+\rho+3\kappa y^2)\)，故对固定当前状态/动作有收缩常数 \(\lambda_t\le(1+\rho_{\min,t})^{-1}\)。STOP项相同，动作 CE 不扩大上确界差，于是

\[
D_t\le2e_t+\omega_t+\lambda_tD_{t+1}.
\]

叶层强制 Emit，真实 terminal 相同，所以 \(D_2=0\)。context CE为1-Lipschitz，初始费相同，因此完整根效用差满足

\[
0\le J^*-J^\pi\le
2e_0+\omega_0+\lambda_0(2e_1+\omega_1).
\]

本核 \(\rho\ge.05\)，可用 \(\lambda_0\le20/21\)。若两层 \(e_t\le e\) 且精确闭包贪心，根 regret 至多 \((82/21)e\)。H层对应 \(\sum_{t=0}^{H-1}(\prod_{j<t}\lambda_j)(2e_t+\omega_t)\)，前提是所有相关子值均留在已证明单调的盒内。

这里的 \(e_t\) 是递归 NDU 的**逐状态、逐动作统一 Q 误差**。已有有限策略总体指数矩置信界或 critic 平均残差界，不能未经新证明就填入这个量。此处也不假定一个 sampled terminal return 就给出了递归 Q 的无偏样本。

## 4. floor 本身的成本下界

在合法并正常完成的执行 law 中，每个非终端状态的继续概率至少 \(2\varepsilon\)。若 N 是执行的 refinement 次数，则

\[
P(N\ge1)\ge2\varepsilon,\qquad
P(N\ge2)\ge(2\varepsilon)^2,
\]

后一个不等式只用条件继续概率的下界，不要求两层独立。路径工作恰为 \(4+18N\)，所以本 profile 的 \(\varepsilon=1/16\) 给出

\[
E[work]\ge4+18(1/8+1/64)=6.53125.
\]

确定性立即 Emit 的4单位路径不属于非终端三动作 floor 类；无 controller 的静态 bypass 还有自己的合同。因此 floor oracle 不能称为包含这些候选的全局最优。这个下界也说明即使 actor 很好，探索 floor 仍有最低工作成本。

## 5. 离线 oracle、外部任务约束与部署账本

闭式动作选择仍需要各动作的完整 Q。如果在线为一个新请求生成所有未来分支、评估所有head、kernel和driver，必须支付完整 lookahead 计算。单路径18/3收费只适用于实际runtime先抽actor动作、只评所选动作的p核和物理路径。全树forward和reverse成本另列，不能作为部署免费oracle。

此 oracle 的确切最优性针对固定模型、floor、时域和硬预算。新 `ndu_task_constraint` 的外部实际净 CE 非劣约束是在完整策略层面额外施加的；本节的节点贪心不自动求解那个全局约束问题。可把这里的值作为其一个放松后的上界，再对完整候选应用外部约束选择器。没有把约束条件偷换成 driver 参数调节。

当target/signal law代表外部规律时，其参数不能通过最大化NDU自行更新。当前profile的signal是声明且runtime实际按之采样的合成生成创新，允许其输入对真实生成状态反传；冻结law权重与对输入保留导数是两个不同要求。target law仍基于原可见输入，内部创新不被描述为获得了关于隐藏目标的新外部信息。

目标belief不更新也不排除生成进展反馈的价值：内部噪声若改变实际生成状态，控制器可以按已观察的进展继续或停止。例如初次生成以概率p∈(0,1)成功，失败时支付c∈(0,1)可修好，仅在失败时修复的回报逐路径支配“总STOP”和“总修复”，均值为 \(1-(1-p)c>\max\{p,1-c\}\)，entropic CE亦严格改善。这与“不改变生成能力的独立额外信号”属于不同例子，不应混称。

## 6. 本推导与执行资格

这里给出的是闭式优化与有限深度误差证明，没有新增大实验，也没有把source级审查当作实际执行。完整root的有限差分、失败收费、按真实π·p采样的lazy replay和冻结law身份，由该profile的执行资格独立报告。所有上界都要求相同信息结构、相同物理与收费合同。
