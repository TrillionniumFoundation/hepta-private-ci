## 7. 数值收敛：可以用什么定理，尚缺什么条件

### 7.1 风险的序单调性必须单独证明

对有界随机变量 Y 和扰动 η，直接微分方差得到

\[
DF_h(Y)[\eta]
=\mathbb E\left[\left(1-
\frac{\beta(Y-\mathbb EY)}{\sqrt{1+\operatorname{Var}(Y)/h}}\right)\eta\right].
\tag{22}
\]

括号的期望恰为 1。若整个所用凸值域为 [−B,0] 且 βB≤1，则括号逐点非负。这给出沿任意两个该域 continuation 的序单调性和 sup-norm 非扩张性；βB<1 还能容许一个足够小的值域扩张。有限 atom 版本就是原 \(w_i=p_i[1-\beta(Y_i-m)/S]\)。

局部扩散展开没有要求 βB≤1，但一个希望引用单调 scheme 收敛定理的实现，必须证明自己的全比较域满足此门或其他充分门。仅保存点的 w_i>0 不够。若 βB>1，可在两 atom 中令高值 atom 概率 p 足够小、取低值 −B 和高值 0；高值的括号趋近 1−βB<0，确有不单调的允许输入。不能因最终 PDE 看起来合理而忽略此离散缺口。

结合(13)，在同一比较域

\[
\|Q_h^uV-Q_h^uW\|_\infty\le\kappa_h\|V-W\|_\infty,
\quad \kappa_h=[1+h(\rho-\lambda)]^{-1}.
\tag{23}
\]

固定 G 的 max 保持序与此 Lipschitz 界。如果 G、G_T∈[−B,0]，c≥0，则 F_h(V)≤EV≤0、H_h^{-1}(0)=0；由 STOP 下界，(17)的最优网格值留在 [−B,0]。这不证明所有未取 max 的坏策略值均在该域，也不授权机器叶对越域值静默 clip。

### 7.2 条件性收敛陈述

对一个实际 h→0 的近似族，若全部具备下列条件，才可应用单调、稳定、一致 scheme 的黏性收敛框架：

- 各步有同目标的解且一致有界；所有实际插值/概率/风险/根算法构成序单调 scheme，或已有被所用定理允许的定量扰动版本。对测试函数和趋零常数扰动也需要充分比较域；只对保存值域证明一次非负，不能自动满足该完整假设。
- 包括 state、time、动作和边界处理的局部一致性；(11)或相应可证明的矩合同成立，所有动作误差一致。若离散 action menu 逼近连续 U，需证明其 Hamiltonian 的一致逼近。
- STOP、终端以及物理边界均按同一真实目标一致逼近；在相关域上，极限障碍问题对有界上半连续 subsolution 与下半连续 supersolution 有比较原理，并有相容的连续解。
- 数值求根、超越函数、概率归一化、law 估计、encoder 近似等误差按生成元尺度趋零；不能只说每一步“很小”。

在这些实际已验证的条件下，半松弛极限分别成为 sub/supersolution，比较原理令它们相同，从而得到局部一致收敛到唯一连续黏性解。这是对 Barles–Souganidis 原定理的条件应用；本稿没有替当前程序证明全部前件，也不给未证的全局误差率。[R1]

例如一个函数原点 residual 的真实绝对误差上界 ε_root,h，只给根误差≤κ_h ε_root,h。为不污染(4)，须有 ε_root,h=o(h)（或纳入另一个严格等价的误差分析）。固定 4e−14 的浮点停止阈值，随 h→0 后不是自动的 o(h) 证书；报告出来的浮点 residual 也不是其真实包围。

当前冻结的 `NodeInputs.validate` 还明确限制 delta≥1e−8、atom 数≤1024，并使用非零质量容差及固定根阈值。它是一组有限范围的 binary64 接口，不能在保持该固定准入合同的同时声称已实现一个任意 h→0 的家族。本稿不改这些门；未来若要覆盖更小尺度，需新的数值版本与资格。

同理，若两个同目标模型的逐动作 backup defect 至多 δ_h，STOP/终端误差至多 ε_G，且共同满足(23)，网格误差可按

\[
e_n\le\max\{\epsilon_G,\kappa_he_{n+1}+\delta_h\},\quad
e_0\le\epsilon_G+\delta_h\sum_{j=0}^{N-1}\kappa_h^j
\le\epsilon_G+\frac{\delta_h}{1-\kappa_h}
\tag{24}
\]

控制。因为 \(1-\kappa_h=h(\rho-\lambda)/(1+h(\rho-\lambda))\)，固定 δ 不会在该估计中神奇消失。δ_h=o(h)、ε_G→0 是一个足够的消失条件。这里 δ 必须是同合法动作/真实成本/clock/conditional law/STOP 的 backup 误差；encoder 重建 MSE 不是这项 δ 的替代物。

若反过来只用一组固定有限步算子，(23)的收缩是该冻结离散目标的性质。它不证明任何 PDE 已被实际求解。当前 20D P160 包围证书也针对其原固定目标，并没有包含上述连续极限的离散误差。

### 7.3 没有有限步半群

即使 β=λ=c=0 且状态不动，

\[
Q_h(v)=\frac{v}{1+\rho h},\quad
Q_k(Q_h(v))=\frac{v}{(1+\rho h)(1+\rho k)}
\ne\frac{v}{1+\rho(h+k)}=Q_{h+k}(v)
\tag{25}
\]

（ρ,h,k>0 且 v≠0）。这是隐式 Euler 型一步；不是精确连续流。只有另行建立适当极限及唯一解后，才可讨论连续解算子的动态一致性。随机完成 Δ、重置或新的公共披露还会改变 conditional law，不能通过把 Δ 换成均值或把两步合一步补成半群。

## 8. 费用、clock、预算的单位和位置

### 8.1 原公式是固定归一化模型

v 和 logcosh 的自变量、h、Var(Y)/h 与其中常数 1，均使用冻结 profile 的无量纲单位。若原始物理单位为效用 U0、时间 T0，应先统一定义 \(v=\mathrm{utility}/U_0\)、\(h=\mathrm{elapsed}/T_0\)，并相应归一化成本和噪声强度。不能把带量纲的 variance/time 与无量纲 1 直接相加。ρ、λ、β、c 的数值均随完整归一化选择固定，不作为 actor 的免费旋钮。

式(2)的 c 是单位时间新增效用成本，NodeInputs 的加项是 k_add=−hc。实际记录若给的是已经积分的总费用 C_h，则接 k_add=−C_h，并须有 C_h=hc+o(h) 才有本局部结论。每次 action 的固定一次性费用、随机 Done 费、按生成 token 结算的费用，不能未经证明当作一个有界 c 的 h 倍。

原两期 q 记录是本阶段投入量，费用为 price·q。固定该 q 后仅把 h 改小，会令名义 c=(price·q)/h 发散；这不满足本文的一致有界率前件。要构造真实连续投入问题，必须先定义实际速率、生成动态及新预算记账，而不是重标旧四件控制。

### 8.2 状态扩充的生成元

若剩余资源 R 满足 \(dR_s=-r^u_sds\)，实际生成状态 X 也参与动态，完整 state 应包含 (Z,X,R) 及绝对/剩余时钟。生成元增加 \(-r^u\partial_R\) 和 X 的完整漂移/扩散与交叉项。资源率 r 与效用成本 c 是不同字段；可以由已冻结 price 关系联系，不能因名称相似就互换。合法控制必须保证资源/状态边界可行，并保存实际支出与时间回执。

若累计成本 C_s 满足 dC=c ds，想把 driver 的 −c 改记到终值，非线性反应项也必须随坐标变化。设原值为 V(t,x)，定义 W(t,x,C)=V(t,x)−C；扩充生成元 \(\widetilde L=L+c\partial_C\)。直接代入得到

\[
W_t+\widetilde LW-A(W+C)-\beta(\sqrt{1+\Gamma W}-1)=0,
\quad W(T,x,C)=G_T(x)-C.
\tag{26}
\]

把它误写成 A(W)，再宣称只把费用搬到 terminal，已经更换了原 NDU。这里 C 无 diffusion；若费用本身带随机跳跃或噪声，必须使用实际联合扩充 law，不能套用这个简式。

### 8.3 物理时间变换的范围

本稿主定理取 Δ=h。若另有执行前公共、真实且有统一正上下界的 clock 速率 a_c(t,z,u)，Δ=a_c h+o(h)，而 b、σ 仍按物理 ds 定义、费用 c 按该 clock 单位计，则同一推导给

\[
\phi_t+L^u\phi-a_c\{A(\phi)+c\}
-\beta a_c\left(\sqrt{1+\Gamma^u\phi/a_c}-1\right).
\tag{27}
\]

若成本是每物理秒 c_phys，就应保留 −c_phys，不乘 a_c。式(27)只是明确条件下的新时间参数化，不授权改变旧 profile，不覆盖完成后才揭露的随机 Δ。真实时钟改变可能改变真实目标；仅修改日志中的 Δ 标签则是目标伪装。

## 9. 可落地的 encoder/decoder 状态合同

### 9.1 最小真实连接

设物理/服务过程的公开历史为 \(\mathcal H_t\)，encoder 产生 \(Z_t=e_\theta(\mathcal H_t,t,R_t,X^{gen}_t)\)，controller 给实际 action u，decoder/service 执行该 action。一个有限维 Markov latent 的充分性须逐 action 检查：同一个公开编码的任意两个可达历史，具有相同的合法动作、STOP 估值、完整下一公共状态/生成结果/资源费用/时钟/terminal-assessor 输入的联合条件推前 law。终值语义本身也要相同；只有下一 embedding 或成功标签相同不够。

若隐藏因素影响未来，编码应包含对此公共过滤充分的 belief，或其他已证明的充分统计量。噪声 W 须是相应公共过滤中的合法驱动/innovation。没有该过滤模型，不能把 private state 加入 actor 输入后再声称只是“补充 Markov 状态”。belief 通常不保证有限维，更不自动满足本文的光滑扩散条件。

实际工程可以保留以下边界，而不用改旧数值叶：

| 边界 | 必须携带和核对的内容 | 单独不能证明的事 |
|---|---|---|
| encoder → state | 实际输入/预处理、参数版本、同次 tape；预算、clock、生成状态或合法 belief | embedding 相近不证明受控充分性 |
| action → decoder/service | 公共 action ID、物理执行/资源/时长、合法性与费用位置 | 名称相同不证明转移 law 相同 |
| rollout → assessor | 同一外部/固定 assessor、完整输出、真实 terminal/反馈来源 | 自报 z、α 或预测质量不是实际评分 |
| state/law → NDU | 有序联合 law、完整 covariance、child forward ID、费用/profile/time、同次参数快照 | hash 只绑定内容，不认证统计 law |
| NDU → shared θ | 所有 child 和共享路径贡献相加、原 Tensor/tape 归属与版本、真实系数的参数路径 | 一组输入 cotangent 不等于全模型/真实 law 梯度 |

NodeOwner/TorchSession 已有的内容和版本门可以承接后两行的一部分；本文没有运行这些接口，也没有声称前两行的物理充分性已经关闭。

若未来用正概率有限链接当前 moment 节点，数学映射应明确为：probabilities=p、continuations=同次后继 V，additive_reward=−hc、delta=h，以及原 rho/lam/beta/bound。这里 `NodeInputs` 持有不可变原始数值 tuples；Tensor/child 对象由上层 `TorchSession.node` 接收并核其私有登记，θ 的版本/forward 身份沿原路径保存，不能把两个层的 ABI 混为一谈。输出仅是该冻结离散 backup；既不能由一个 fixture 名字证明物理 law，也不能由已通过的标量叶产生尚未读取的 σ。

一个**尚未实现的新扩散离散化候选**可使用正权联合 sigma points：r≥1 时，对 j=1..r 取
\[
\xi_{j,\pm}=h b\pm\sqrt{rh}\,\sigma_{\cdot j},
\qquad p_{j,\pm}=1/(2r).
\tag{27a}
\]
其均值为 hb，第二矩为 \(h\sigma\sigma^\top+h^2bb^\top\)，有界 b、σ 时四阶矩为 O(h²)，因此满足(11)。r=0 另取确定增量 hb。这里共同列 σ_{·j} 同时推动所有模态，保留 cross-modal covariance。直接接当前单节点还需 2r≤1024；不能为过 atom 上限删噪声维或协方差。它是逼近**已经声明且经校准的 diffusion** 的一种输入生成方案，绝不是把旧八事件概率换掉后仍继承旧资格。points 的真实可行边界、概率/根误差与必要 native/host 运算仍须单独审查；任意裁剪 point 会改变矩合同。

### 9.2 真正状态变换必须带着生成元一起变

若物理状态 X 已是公共 Markov diffusion，\(dX=b_X^u ds+\sigma_X^u dW\)，对足够光滑的确定映射 z=e_θ(t,x)，Itô 公式给

\[
b_Z^u=e_t+D e\,b_X^u+\tfrac12a_X^u:D^2e,
\quad \sigma_Z^u=D e\,\sigma_X^u,
\quad a_Z^u=D e\,a_X^u(D e)^\top.
\tag{28}
\]

还必须能把这些系数以及 reward/STOP/合法 action 写成同一 z 的函数；非单射映射通常做不到。能写成才得到所需 quotient，不能仅因 e 可微就得到 Markov 性。时间/预算/生成状态参与 e 时，(28)相应包含它们的真实 drift 和全部交叉项。

对一个只换坐标、不改变任何物理目标的可逆表示，如果 \(J=V_\theta(t,e_\theta(x))\) 恒定，则可微处有

\[
\partial_\theta V_\theta(t,e_\theta(x))
+D_zV_\theta(t,e_\theta(x))\,\partial_\theta e_\theta(x)=0.
\tag{29}
\]

只保留后一项作为“encoder 改善”，却冻结已经随坐标改变的 dynamics、terminal 和 value 模型，会制造并不存在的真实梯度。若 decoder 或控制策略实际改变物理输出，(29)的“只换坐标”前件不再成立，需沿真实 rollout/law 求完整导数。

## 10. z/α 自报提升的严格反例

### 10.1 z 自报初始质量

冻结实际 decoder、服务 action、public law、时钟、费用和独立 assessor；令实际 terminal Y≡−1。某个可学习报告头输出 \(\widehat z_\theta\in(0,1)\)，并把预测 terminal 定成

\[
\widehat Y_\theta=-(1-\widehat z_\theta)^2.
\]

若 \(\widehat z'_\theta>0\)，则 \(\widehat Y'_\theta=2(1-\widehat z_\theta)\widehat z'_\theta>0\)。在无费用单原子节点，proxy \(\widehat J=H_h^{-1}(\widehat Y)\) 的导数是 \(\widehat Y'/H_h'(\widehat J)>0\)。但真实 \(J=H_h^{-1}(-1)\) 完全不依赖 θ，真实导数为零。即使 proxy 的 HIA/Torch 导数逐字正确，这仍只是在提高报告值。

### 10.2 α 自报生成曲线

保持真实投入 0<s<L、真实输出和 assessor 不动，却允许 α 报告头把质量写成原合成曲线

\[
C_\alpha(s)=\frac{1-e^{-\alpha s}}{1-e^{-\alpha L}},\qquad \alpha>0.
\tag{30}
\]

其完整分母导数不能删。直接算得

\[
\partial_\alpha\log C_\alpha(s)
=\frac{s}{e^{\alpha s}-1}-\frac{L}{e^{\alpha L}-1}>0.
\tag{31}
\]

证明：固定 α>0 时 \(x/(e^{\alpha x}-1)\) 对 x>0 严格递减，因为其导数分子的符号是 \(e^w(1-w)-1<0\)，w=αx>0；该函数从 w=0 的零开始导数为 −w e^w<0。所以(31)对任何 0<s<L 成立，包括旧 profile 的 0<αL<log2 内部。

把 proxy 设为 \(\widehat Y=-(1-C_\alpha(s))^2\)，即可在不改变任何真实内容的情况下提高 proxy J，而真实 J 仍固定。保留正确的 denominator 路径是内部数学要求；它并不认证 α 是真实生成器能力参数。真实 z 初值和 α 曲线必须受固定独立评分、实际 rollout/重构/校准约束；不能让优化器仅改它自己用于计分的标尺。

### 10.3 “Y 固定 ⇒ true J 梯度零”的必要限定

严格正确的陈述是：θ 只影响报告/坐标，真实完整 conditional law 与公共过滤、真实 action 实现、费用、clock、偏好 profile 和 terminal 语义全部固定时，true J 作为该固定问题的值不变，因此可微处梯度为零。

只说 Y 固定不够。反例：Y≡−1、β=λ=c=0，却让真实物理时长 h=h(θ) 改变，则

\[
J(\theta)=-\frac1{1+\rho h(\theta)},\qquad
J'(\theta)=\frac{\rho h'(\theta)}{(1+\rho h(\theta))^2}.
\tag{32}
\]

终值虽固定，真实时钟路径仍会贡献梯度。保持 unconditional Y 分布相同、但改变中间公共披露，也不自动保持递归 NDU。上述零梯度反例特意固定整个真实目标，而不是只固定一组已保存输出。

## 11. 下一版本可验证的最小范围

本稿可用于设计后续实现，但不授权其运行。最小 source 合同另存 `NEXT_INTERFACE_CONTRACT.json`：

1. 先冻结真实公共 state/合法 action/STOP/terminal/成本/clock 语义，以及每个实际转移 law 的来源。对 diffusion 或有限 Markov 增量分别给全矩阵矩合同；保持原 finite event 模型作为独立目标。
2. 逐步保留同次 joint samples/weights、完整状态和参数版本、真实资源与 elapsed、各叶 RHS/root/residual，不能在失败后删去原前缀。相同内容 ID 不能冒充真实 law 或 assessor 的认证。
3. 每个 h 版本给具体误差证书/范围：moment、risk 单调域、root/超越函数误差、边界和 action 近似。若以后声称收敛，报告这些误差除以 h 的实际界，而非只列有限 case 通过。
4. encoder/decoder 的训练比较保持同一外部目标、公共过滤及资源合同。对共同 θ 的变化同时保留终值、完整概率/扩散、时钟、费用、action selection 的合法路径；选择边界不光滑时另给方向/次导数条件，不能拼接成一个未经证明的普通梯度。

## 12. 来源、引用及审阅范围

内部只读来源及完整字节 pins 列在 `PROVENANCE.json`，原件副本列在 `authority/`。旧 Bellman 正文 SHA256 `7ac97a10db655e9eb0ee7225abbf913fdc903753afcc7b3b14ca9dfdd4b726f2`，与它所属 bundle 的 whole SHA 不混淆。本稿继承其 H/F、费用位置、STOP/公共状态与非半群范围，没有修改该文。

原 full20 controller 的 `model.py` / `profile.py` / `waterfill.py` 分别固定完整八事件、原 dt/discount/curvature/risk 和归一化曲线(30)。它们支持接口映射；其二期事件 law 不被本稿转换成已资格的 diffusion。`FORMULAS_MENU_ZH.md` 支持相同真实 child、费用位置和 z/α 参数语义的接线范围。本文的局部极限、反例和条件推导均在正文给出，没有通过数值试验补证明。

[R1] G. Barles and P. E. Souganidis, *Convergence of approximation schemes for fully nonlinear second order equations*, Asymptotic Analysis 4 (1991), 271–283, §2, Theorem 2.1. 已只读核对原文 theorem 的 monotonicity、stability、consistency 和 comparison 前件。原文 PDF：<https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf>；作者出版目录：<https://math.uchicago.edu/~souganidis/publications.html>。引用仅用于 §7.2 的通用条件框架，不把这篇论文当作本具体 NDU/boundary 已通过的证明。

[R2] M. G. Crandall, H. Ishii and P.-L. Lions, *User’s guide to viscosity solutions of second order partial differential equations*, Bulletin of the AMS 27 (1992), 1–67, <https://arxiv.org/abs/math/9207212>。引用其黏性解/比较框架；本文没有从摘要继承本具体问题的比较定理。

`SYMBOLIC_PEER_NOTE_ZH.md` 保留 repository_audit_v3 的窄符号回复：其确认风险 h 因子和成本 ch+o(h) 条件下(4)/(6)的符号，并提醒 uniform-action 与步内控制范围；回复没有读取本全文、没有执行任何入口，不能记为整篇独立审阅通过。
