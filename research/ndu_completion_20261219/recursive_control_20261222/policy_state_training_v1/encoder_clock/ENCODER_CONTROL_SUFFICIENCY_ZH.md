# 编码器何时构成控制充分状态

**状态：已完成 Root 全文数学复核，待 Git 推送。** 本文给出有限公开历史上的精确状态充分性条件，以及近似聚合对递归 NDU 值和各输出风险的误差界。结论绑定外部 law、信息揭示、动作程序、费用、时钟、目标版本和策略类；没有进行新的模型、拟合、H、求解器或数据调用，也没有据此宣称任何 encoder 已具有总体状态充分性。

## 1. 先固定 profile，避免混用两个 NDU 备份

本文先研究一般单调 Lipschitz 备份，再分别实例化 Riccati 与 entropic CE。Root 提供的当前 main 短提交标识为 `66837aac`，其中 `native_joint` 使用固定正 η 的 entropic CE。此前已研究的 common-clock 有限实验采用 Riccati late-reveal 服务备份；两者是不同目标和信息时序，不能互换常数或结果。这里没有独立取得 main 的完整提交与模块 pin，因此当前 API 字段属于 Root 转述的来源事实，尚非本稿独立源码验收。

| Profile | 单个服务的备份 | 本稿使用的界与前件 |
| --- | --- | --- |
| 一般单调备份 | T(h,a)[v] | 明确给定 sup 范数 Lipschitz 常数 L，以及 law 变化模数 ω |
| Riccati late-reveal | F_E(Σ p·v)，E=exp(4∫a(P)dt) | v 与结果在 [-4,0]；E≥1；L=E；先条件均值，再 F_E |
| 固定 η 的 entropic CE | −log E exp[−η(r+v)] / η | sup 范数 L=1；TV 界需要整个 r+v 的有限跨度 R |

当前 E64 的既有事实是 16 contexts × 4 modalities、共 64 次真实 encoder forward，bank 为 16×4×768；adapter、控制状态充分性和自然 decoder 仍未闭合。该 bank 的存在证明已有表示产物，不证明本文的条件核等式。E64 顺序为 `text,image,audio,video`，MP1 为 `text,audio,image,video`；接线必须按模态名称映射。以上均来自 Root 当前基线说明。

## 2. 有限公开历史、计算状态与完整程序

固定一个外部 law μ、有限的合法服务/决策图和终端 assessment。历史 h 包含截至当前实际已公开的观察、已选择动作、服务成功或失败、时钟、资源账和已完成输出。公开 filtration 记为 Fᵒ；隐藏全文、未返回 packet、未来标签及审计身份不能仅因离线 executor 持有而进入 actor。动作 a 是带服务字、起止点、费用、失败前缀和输出语义的程序，不只是一个字符串或离散槽号。外部 law 固定不意味着所有动作拥有同一个转移核：动作仍改变揭示、耗时和终止。

将候选控制状态写为 `S=φ(h)`。φ 必须 Fᵒ 可测，且其实际获得方式合法：已支付的计算、缓存可复用条件、读取权限与更新开销都应入账。信息论上的“可由历史算出”并不等于可以免费读出或免费计算。一个实用状态至少要核对 latent、budget、refine_counts、phase、model-target-version；必要时还包括完整 deadline/clock、paid/completed/output masks、资源预留、公开 preference 估计及 age、未完成服务参数。内生 preference P 与 encoder latent X/H 的角色不同：若 P 隐藏，状态可需要它在公开历史下的条件分布，不能把隐藏 true P 直接暴露给 actor。状态 ID 可以复用，session 的授权与生命周期另行绑定；审计 ID 不能被偷偷用作预测特征。

每个服务 a 的下一步联合 mark 记为 z，包含下一公开状态、已揭示内容、消耗与持续时间、失败/完成标记、输出更新，以及备份实际需要的随机量。风险 e_j∈[0,1] 是第 j 个输出的真实评估事件或有界损失；每个要求输出分别保留；旧双输出 profile 对应 j=L,R，全模态可以为文字、声音、图像、视频分别定义 j。停止、弃答、部分完成和失败都是合法终端，不能只对完整双输出建立终端边界。终端值 G 的成本放置由原合同决定：若费用已累计进 G，不应在备份再扣一次。以下所有等式均条件于同一个公开历史，不在不同隐藏模板族内擅自重归一化。

```math
V^\pi(h)=\mathcal T_{h,\pi(h)}[V^\pi],\qquad
R_j^\pi(h)=\sum_{h'}p_{h,\pi(h)}(h')R_j^\pi(h'),
\quad V^\pi(h_T)=G(h_T),\quad R_j^\pi(h_T)=e_j(h_T).
```

若 assessment 在一个尚有隐藏标签的终端 cell 上聚合，右侧的 G 和 e_j 应是该节点合同规定的条件量，或显式增加最后的 assessment 随机边；尤其 cell 平均风险不是逐 world 支配标签的资本。根 F₀ᵒ 非平凡时，初始值仍是条件值；如另用线性 E[V₀] 作总体目标，必须明确注册。后文的标量 J 始终指同一个已声明根算子，公共 prefix 也在该算子之内。

## 3. 精确控制充分性：需要保全哪些东西

定义 h≈h′ 当且仅当 φ(h)=φ(h′)。以下是可直接验收的充分条件，不声称是某一个固定效用任务的最弱必要条件。条件应在所声明 policy class 可达的所有公开历史上成立，并对这些历史的每个合法动作成立；结构上存在但 law 质量为零的分支保留语义与合法性，概率数值记为 NA 或明确的条件域外，不用 0/0 伪造条件律。

**S1：动作与可行性相同。** 同一状态必须有相同合法程序菜单、停止方式、费用单位、clock/deadline、资源与 paid/completed 语义。允许用一个已证明等价的动作重命名，但不能把多付 query 的 compiled LR 与独立零 query 的 cheap LR 视为同一动作。小 TV 误差不能补救一个超 deadline 或未授权动作。

**S2：终端边界相同。** 同状态终端的值边界与各风险边界相同；更一般地，它们的条件 assessment 联合 law 相同，并由同一已声明算子处理。对非线性目标只匹配 reward 平均数通常不够。

**S3：受控联合核相同。** 对每个合法 a，把下一步全部相关 mark 推到商状态后的联合条件 law 只依赖 S 和 a。须保留 reward、duration、公开 disclosure、driver 参数与后续状态的相关性；只核下一 latent 的边际分布不够。若服务期间有新相关信息，必须细分信息节点或使用真正的 stopped conditional operator，不能仍套“整段无新信息”的标量服务公式。

**S4：备份与版本相同。** 同状态使用同一个目标、normalization、η 或 Riccati driver、信息时序和 numerical contract。若 held coefficient 是公开状态的函数，可存参数或无歧义推导；若仍隐藏，则用正确公开条件算子，不能先按 hidden coefficient 递归再任意平均。

**S5：状态更新可实现。** 存在合法的 `S_next=U(S,a,returned_public_mark)`，或显式收费、带失败规则的更新程序。自然语言文本、packet 和模型版本的 canonicalization 不能把本来不同的可用信息误并。session identity 与权限可另作外围 fence，但必须共同决定合法菜单。

**S6：策略类可配对。** 对实际比较的每个全局参数 θ，原历史策略与商状态策略选择同一个合法程序；若允许随机化，其随机源、揭示时刻与费用也相同。全局共享参数、同输入 key 的共享 binding、资本约束均保持，不能在不同 cell 独立选择不同 θ。

```math
(\phi,\text{all relevant marks})_\#P_\mu(\,\cdot\mid h,a)
=(\phi,\text{all relevant marks})_\#P_\mu(\,\cdot\mid h',a)
\quad\text{whenever }\phi(h)=\phi(h'),
\qquad
\mathcal T_{h,a}[\bar v\circ\phi]=\bar{\mathcal T}_{\phi(h),a}[\bar v].
```

第一条是 S3 的联合核版本；第二条是更直接的算子版本。S2–S4 在固定 profile 下给出第二条。若只希望对一个已固定策略作压缩，可以把测试函数类缩到其实际 continuation；所得结论也只能是该策略的值/风险等价，不能改称所有控制的充分性。

## 4. 定理 A：精确商状态保留同策略类的值与风险

**定理 A。** 在有限无环公开图上，满足 S1–S6。对每个被配对的全局 θ，原图与商图在所有正质量可达节点的条件值及各风险相等；从相同根算子得到 J(θ)=J̄(θ)、R_j(θ)=R̄_j(θ)。因此在同一 Θ 内、同一全局风险预算和同一 feasibility 约束下，两问题的可行 θ 集合相同，其 supremum 相同。此结论不要求逐节点 Bellman maximization，也不要求最优 θ 存在。

**证明。** 从终端倒序归纳。终端由 S2 相等。固定 θ 后，S1/S6 给出同一个动作。子节点值和风险由归纳假设相等；S3/S4 使它们通过同一个条件核和备份，得到父值相等。风险只用原物理概率求和，同样相等。有限 DAG 中每条带 count 的边必须按原 multiplicity 计入，多父 incoming 不丢弃。递推到整个公共 prefix 与初始根即得 J、R 的等式。对同一 Θ 取预算可行集与 supremum 完成证明。证毕。

若另行假定策略类是所有合法 state-feedback selector，且任一合法后继策略都可以按公开状态拼接，才可写逐状态 max 的 Bellman 方程。共享神经 actor、共享 canonical key、全局参数约束或全局风险预算通常不自动满足这个拼接前件。对更大的矩形策略类算出的 scalar teacher 可是一个上界，但不能因此把它标作共享 actor 的可达最优值或 risk-constrained optimum。

## 5. 必要性边界与三个精确反例

**反例 A：同 latent，续接最优动作相反。** 两个公开历史 h₀、h₁ 的 encoder 和所有显式控制坐标相同，但隐藏 outcome 的公开条件律不同。动作 A/B 在 h₀ 分别给终值 0/−1，在 h₁ 分别给 −1/0；对应错误风险为 0/1 与 1/0。完整公开历史可在两处选对，同状态确定 actor 必须在至少一处选错。相同的正持续服务与严格递增 F_E 不会消除这个冲突。因此“embedding 相同”或“同 input+mask 桶目前没有标签冲突”不能替代 continuation 核检验。

**反例 B：同平均 reward，不同 entropic 值。** 常数 X=−2 与 X∈{−4,0} 各半有相同均值，但固定 η>0 下后者的 CE 严格低于 −2。只匹配均值不足以使 entropic control 状态充分。Riccati 的某一个 late-reveal 步骤只取 child value 均值，也不意味着它对所有不同后继控制函数都只需一项统计量。

```math
\mathrm{CE}_\eta(-2)=-2,\qquad
\mathrm{CE}_\eta(X)=-\frac1\eta\log\frac{e^{4\eta}+1}{2}<-2.
```

若要求对所有有界 continuation 和 mark payoff 都保留备份，则联合核差异通常可被某个集合的 indicator 检出：Riccati F_E 严格递增，entropic 的指数变换也严格单调，故不同集合概率会给不同备份。这个识别论证支持联合核条件；它不排除某个固定任务因 payoff 退化而存在更粗、仅任务特定的表示。

**反例 C：物理 Markov 性仍可能丢掉风险可行策略。** 一次公共 prefix 揭示公平硬币 U，之后物理状态完全相同；动作 a∈{0,1} 的终值为 −1+a，风险为 a，预算是全 law 平均风险≤1/2。历史策略 a=U 可行，值严格好于总选 0；确定的压缩状态策略只能总选 0 或总选 1，后者不可行。若根用固定 η 的 CE，则历史策略的值是 −log[(e^η+1)/2]/η，仍严格高于 −1。每个动作的后续物理核与终端映射都不依赖 U，缺的是被压缩掉的公开随机化/策略记忆。允许合适的随机 state policy 可恢复这个例子，但必须明确改变并配对策略类，不能默认共享确定 actor 已经有它。

同理，global risk budget 不等于每个 cell 都须低于 cheap 的 conditional risk。固定策略可以用整数 error masses 反推各 cell 资本；若做风险 DP，需保留每个要求输出的风险资本及合法子资本分配，并继续核全局共享 binding。没有这些前件，精确状态充分性不赋予逐节点风险预算拼接权。

## 6. 特权 critic 可以学习，公开目标的条件化顺序不能改变

[Ebi 等，Informed Asymmetric Actor-Critic，ICML 2026 / PMLR 306](https://proceedings.mlr.press/v306/ebi26a.html) 的官方页面介绍了训练 critic 使用 state-dependent privileged signals 的框架及其 policy-gradient 结果。本稿只核读该官方页面和摘要，没有重证论文定理；其特定 RL 条件不能直接移植到这里的非线性递归目标。离线 teacher 可以使用隐藏标签估计同一公开 continuation 的条件量，部署 actor 仍只读公开 history 与已合法获得的状态。

```math
X\in\{-4,0\},\quad P(X=-4\mid h)=P(X=0\mid h)=\tfrac12,\quad
F_2(-2)=-\tfrac83,\qquad E[F_2(X)\mid h]=-2.
```

在 child 只于段末揭示的 Riccati 合同，正确量是 F₂(E[X|h])。先给 critic 隐藏 X、在 hidden 条件下完成 flow 再普通平均，会把目标变成 −2，偏差为 2/3；这不是原目标的无偏估计。entropic 也应先估计公开条件的指数矩 E[exp(−ηX)|Fᵒ]，不能直接平均 hidden conditional CE。固定同一 η、正确嵌套 sigma-field 和相同 reward placement 下，entropic 有它自己的 CE tower identity；那是非线性 CE 的嵌套，绝不是算术平均 hidden CE。

```math
\mathcal F\subseteq\mathcal G:\quad
\mathrm{CE}_\eta(\mathrm{CE}_\eta(X\mid\mathcal G)\mid\mathcal F)
=\mathrm{CE}_\eta(X\mid\mathcal F),
\qquad
E[\mathrm{CE}_\eta(X\mid\mathcal G)\mid\mathcal F]\ne
\mathrm{CE}_\eta(X\mid\mathcal F)\ \text{in general}.
```

训练时还须区分表示误差、条件核估计误差、teacher 的数值区间误差、优化误差和实际 Q24/Q32/clip/tie 读出误差。privileged critic 不能通过审计 case ID、split、秘密族编号或尚未返回的 full packet 把标签带入 actor 的 key；用 hidden 标签构造监督目标与把 hidden 变量加入 actor 输入是两种不同操作。

## 7. 近似商状态的定义与 TV 约定

现在保留 S1、S5、S6 的精确程序可行性与策略配对，仅允许联合条件核、终端数值或备份参数有已界定误差。真模型推到商状态的核 p 与近似核 p̂ 都在同一个有限 mark 字母表上归一化；标签、reward、duration 与下一状态的相关性已包含其中。TV 定义为半个 L1，而不是完整 L1。对取值跨度为 R 的函数，期望差至多 R·TV。若两个同表示历史分别到代表核的 TV≤ε，则二者之间只能一般地推出≤2ε；验收报告须写明是 pairwise 界还是到代表的界。

```math
\operatorname{TV}(p,\hat p)=\tfrac12\sum_z|p_z-\hat p_z|=\varepsilon,
\qquad
\big|E_p f-E_{\hat p}f\big|\le(\sup f-\inf f)\varepsilon.
```

**证明。** 减去 f 的中点后用 L1 界，或用正负测度各有总质量 TV，立即得到该式。这里没有额外系数 2。未知或未受约束的 reward 范围、未规定的失败效用、遗漏的结构分支，都会使声称的数值 TV-to-value 界没有前件。

给每个服务一个单调备份 T，满足 sup 范数 Lipschitz 界 L。另给出同一 continuation 下、law 替换造成的模数 ω(ε)，以及非 law 的算子差异 ξ，例如 driver 参数或已证明的数值 enclosure 缺陷。令 d(h) 是真值与近似值的误差上界。对固定配对策略，先替换 continuation，再替换 law/算子，三角不等式给出以下一般递推。它是值评估误差，不是某次迭代的收敛率。

```math
|T_p(v)-T_p(w)|\le L\|v-w\|_\infty,\qquad
|T_p(w)-\widehat T_{\hat p}(w)|\le\omega(\varepsilon)+\xi,
\qquad
d(h)\le L_{h,a}\max_{h'\in\mathrm{succ}(h,a)}d(h')+
\omega_{h,a}(\varepsilon_{h,a})+\xi_{h,a}.
```

终端置 d(h_T)≤ε_G。固定策略只使用其动作；若要同一界覆盖所有 θ，可对全部合法动作取最大上界。这一“误差上界取最大”不构造可拼接的 actor，也不赋予共享 θ 的 Bellman 最优性。每条路径至多 N 个服务、L≤L̄≥1、单步缺陷≤β 时，有 d_root≤L̄ᴺε_G+βΣₖ₌₀ᴺ⁻¹L̄ᵏ；L̄=1 时为 ε_G+Nβ。可以保留逐 cell 递推以避免全局最坏常数过松。

## 8. Riccati profile：期望误差乘实际服务 flow 常数

只在此前明确的 late-reveal profile 中，服务期间没有新相关信息，先对 child 值取公开条件均值，再作用 Riccati flow。E 必须由同一 held-P/时长合同确定，或由正确的已条件化服务算子替代。值域保持 [-4,0]，E≥1。

```math
F_E(y)=\frac{4Ey}{4+(1-E)y},\qquad
F'_E(y)=\frac{16E}{[4+(1-E)y]^2}\in[1/E,E],
\qquad
d(h)\le E_{h,a}\left(\sum_{h'}p_{h,a}(h')d(h')+4\varepsilon_{h,a}\right)+\xi_{h,a}.
```

**证明。** 在真核下，child 替换的均值误差≤Σp·d；近似 child 值仍在 [-4,0]，故核替换的均值误差≤4TV；再由导数上界 E 与算子差异 ξ 得式。这个加权递推比一般 sup 界更精确，但它依赖“均值之后才做 F_E”的特定结构，不能直接用于 entropic CE。

```math
A=\log E:\quad
\frac{\partial F_{e^A}(y)}{\partial A}
=\frac{F_{e^A}(y)\,[F_{e^A}(y)+4]}4,\qquad
\left|\frac{\partial F_{e^A}(y)}{\partial A}\right|\le1,
\quad
\sup_{y\in[-4,0]}|F_E(y)-F_{\hat E}(y)|\le|\log E-\log\hat E|.
```

因此只有 driver 积分不同而其他条件相同时，可用 ξ=|4∫a(P)dt−4∫â(P̂)dt|，不把误差凭空当成免费或取平均的 preference。此前 EP11 profile 的两单位 prefix 固定 a=1/64，随后最多九单位且 a≤3/128，单路径 Lipschitz 乘积≤exp(2/16+27/32)=exp(31/32)。该常数只属于这个有限 common-clock profile；它不是当前 main entropic API 的常数。正向累积时每个 incoming 都相加，不能对共享 child 只计一次。

## 9. Entropic profile：L=1，但 law 的跨度仍然重要

对固定 η>0，令 X=r+v。CE 对每个坐标单调，且现金平移等变。因此如果两个 X 的逐坐标差≤d，则其 CE 差≤d：sup 范数常数恰可取 1。核误差的独立控制需要真、近似 argument 共同落在同一 [m,M]，跨度 R=M−m；这里是 r+v 的跨度，不能未经证明套用旧实验的 4。

```math
\mathrm{CE}_{\eta,p}(X)=-\frac1\eta\log\sum_zp_z e^{-\eta X_z},
\qquad
|\mathrm{CE}_{\eta,p}(X)-\mathrm{CE}_{\eta,p}(Y)|\le\|X-Y\|_\infty,
\qquad
b_{\eta,R}(\varepsilon)=\frac1\eta\log\big[1+(e^{\eta R}-1)\varepsilon\big].
```

**law 界的证明。** 指数变量位于 [exp(−ηM),exp(−ηm)]。其两个期望之差≤[exp(−ηm)−exp(−ηM)]ε，任一期望至少 exp(−ηM)，故较大/较小期望之比≤1+(exp(ηR)−1)ε；取对数并除 η 得 CE 差≤b。当 η→0 时 b→Rε；当 ε=1 时 b=R。没有有限共同 R 就不能用这一数值界。

```math
d(h)\le \max_{h'}d(h')+\epsilon_r(h,a)
+b_{\eta,R(h,a)}(\varepsilon_{h,a})+\xi_{h,a},
\qquad
\frac{\partial\mathrm{CE}_{\eta,p}(X)}{\partial X_z}
=\frac{p_z e^{-\eta X_z}}{\sum_up_u e^{-\eta X_u}}.
```

ε_r 是同 mark 下 reward 的 sup 误差；η、profile 或数值算子差异另计入 ξ，不能混进一个未定义的 TV。导数权重是 tilted probability，不是原 p。若需要逐 child 更紧的传播，可沿真/近似 argument 之间的线段积分该权重；在共同跨度 R 内，权重≤exp(ηR)p 给出另一保守界，但一般不能直接写 Σp·d。由 L=1 得到的是 sup 误差不膨胀，并不表示所有罕见坏事件对 CE 都按其原概率线性加权。

## 10. 各输出风险按原物理概率传播

定义 ρ_j(h) 为同一配对策略在两模型的第 j 个终端风险概率之差上界。风险的 child 条件值在 [0,1]，因此同 mark 映射、同终端定义下，continuation 替换给 Σp·ρ，核替换给 TV。它不经过 Riccati flow，也不经过 entropic 倾斜权重。非终端的风险递推只做条件期望；若另有 running risk，应先明确其事件、吸收状态或累积损失定义，不能把同一失败在多个阶段重复相加。

```math
\rho_j(h)\le\sum_{h'}p_{h,a}(h')\rho_j(h')+\varepsilon_{h,a},
\qquad \rho_j(h_T)\le\epsilon_{e_j},
\qquad
\rho_j(\mathrm{root})\le\min\{1,\epsilon_{e_j}+N\bar\varepsilon\}.
```

**证明。** 在真核下替换 child 风险，用其点态误差；再在近似 child 风险上替换核，取值跨度至多 1，故由 TV 引理得 ε。最后沿路径或倒序归纳；差值绝对值本身不超过 1。对每个要求输出分别计算 ρ_j；旧双输出实例对应 ρ_L、ρ_R，不假设独立。各边际风险的等式并不证明联合错误事件分布相同；若目标使用联合 assessment，S2/S3 还须保全它。若只需“任一输出错误”的保守上界，可显式使用 union bound，不把它称为精确 joint risk。

## 11. 定理 B：带风险预算的最优值只能作带余量比较

假设同一全局 Θ 有双向、合法的模型间对应，并且对整个 Θ 都有 |J−Ĵ|≤Δ、每个 |R_j−R̂_j|≤ρ_j。这些是整个 Episode 根的界，已经包括 prefix；只核一个 incumbent 或训练样本上的局部损失不够。记 V*(b) 与 V̂*(b) 为相同 Θ 内分别受真/近似风险预算 b 约束的 supremum；空可行集的 supremum 约定为 −∞，以下不对空集合差值作未定义运算。

```math
\widehat V^*(b-\rho)-\Delta
\ \le\ V^*(b)\ \le\ 
\widehat V^*(b+\rho)+\Delta.
```

**证明。** 近似风险≤b−ρ 的 θ 满足真风险≤b，且其真值至少近似值−Δ，给左界。真风险≤b 的 θ 满足近似风险≤b+ρ，且真值至多近似值+Δ，给右界。都只对同一 Θ 取 supremum，没有逐节点换策略。若某分量 b−ρ<0，收紧问题可能为空；不能自动裁成 0 并继续宣称原充分性。

若部署 θ̂ 是收紧预算问题的 ε_opt 近似解，则其真风险可行。存在相关可行集且差值有定义时，其真最优值差至多“近似前沿从 b−ρ 到 b+ρ 的变化”加 2Δ+ε_opt。若一个真最优 θ* 已具有逐分量 2ρ 的预算余量，则可直接得到 2Δ+ε_opt；没有余量或前沿连续性，不能删掉预算变化项。

```math
V^*(b)-J(\hat\theta)
\le \widehat V^*(b+\rho)-\widehat V^*(b-\rho)+2\Delta+\epsilon_{\rm opt}.
```

**风险边界跳跃反例一：明确限制为确定策略。** 取 Θ={总选 safe，总选 risky}。在期望备份特例中，safe 动作错误 0、成本 1，值为 −1；risky 动作成本 0、终端值为 −e。近似 risky 错误率 b=1/2，真错误率 b+ε。两模型 TV 仅 ε，但在硬预算 b 下，近似最优值 −1/2，真问题只能选 safe，最优值 −1。这里确定策略的限制是必要的：若允许随机混合，可用 risky 概率 b/(b+ε) 趋近 1，原例不再给出固定大小的跳跃。

**反例二：允许任意随机化仍发生跳跃。** 只设一个公开决策 cell，随机源不能预见尚未揭示的错误。safe 的错误为 0、成本为 1；risky 成本为 0，近似 law 下错误率为 0，真 law 下为 ε>0；终端 G=−error−cost。固定硬预算 b=0。若选择 risky 的概率为 α，真风险 αε≤0 强制 α=0，因此真最优值为 −1；近似模型可总选 risky，最优值为 0。两模型 TV=ε 可以任意小，而值差恒为 1。两个可行最优输出都是常数，所以这个结论对期望目标与任意固定正 η 的 entropic 根目标均成立。它排除了同一硬预算下最优值差无条件随 TV 消失的主张。

若要比较的历史策略类比 Θ 更大，还须单列策略/表示类缺口 Γ_class(b)=V_history*(b)−V_Θ*(b)，前提是确有集合包含关系。TV、精确下降的训练 objective 或同一 frozen policy 的成功验收都不控制 Γ_class。若有有限多个共同 root laws μ_k，先对每个 law 和同一 θ 建立等式或误差，再对共同可行集取 robust 目标；不能在各节点换成不同 μ_k，也不能先逐 law 最大化再取最小来冒充 common-θ 的稳健值。

## 12. 从局部 Q 误差到实际 greedy policy regret

本节另设一个在同一公开图、完整程序菜单、同成本和同 root 下定义的矩形 scalar oracle O，用作对照上界。它不是默认的共享神经 actor 最优值。对冻结 actor 的每个可达 choice cell，设所有合法动作的实际 score 与该 oracle 的 Q 值误差≤δ_h；score 单位必须先反归一化到原 utility，包含 teacher 区间、表示、拟合、量化和 clip 的影响。令 α_h 为实际 selector 相对这同一张合法 score 表的最大值差。

```math
r_h=O_h-Q^O(h,a_\pi)\ge0,\qquad
\alpha_h=\max_{a\in A(h)}\widehat Q(h,a)-\widehat Q(h,a_\pi),
\qquad r_h\le 2\delta_h+\alpha_h.
```

**证明。** 取 oracle 最优动作 a*，插入和减去两项实际 score：Q*(a*)−Q*(aπ)≤δ+[Q̂(a*)−Q̂(aπ)]+δ≤2δ+α。只有选中动作的误差不够，必须覆盖该可达 cell 的全部合法动作。原 max/tie selector 若确实选择 score 最大项，可取 α=0；tie 并不消除 teacher/表示误差，也不能通过换 tie 规则掩盖目标冲突。

把动作耗时、query、P 更新及收费展开为服务节点之后，choice 边可写 D_h=r_h+D_selected。Riccati 服务的 D 由两个条件均值之间的正 secant 运输；entropic 服务用沿 oracle/candidate arguments 线段积分的 tilted 权重运输。终端只有在同 assessment/费用映射相同时 D=0。

```math
\text{Riccati:}\quad D_h=k_h\sum_cp_cD_c,\quad k_h\in[1/E_h,E_h];
\qquad
\text{entropic:}\quad D_h=\sum_c\bar w_{h,c}D_c,\quad
\bar w_{h,c}\ge0,\ \sum_c\bar w_{h,c}=1.
```

因此可用 r_upper=2δ+α 作局部上界，沿真实 profile 的上界传播到根。Riccati 可用 E·ΣpU；entropic 只有 L∞ 信息时用 max U，或使用已证明的 tilted 权重包围。不能对 entropic 无条件改用 ΣpU。共享 DAG 的所有 incoming 权重都累加。两条公共 prefix 没有 local policy regret，却仍有它们的非线性/条件权重；从 suffix 普通均值为正不能直接推出完整 Episode gain 为正。即使 D 很小，战胜 cheap 还需要独立的 oracle-minus-cheap 优势：gain=(oracle−cheap)−D，不能把“接近 paid oracle”当作“优于免费基线”。

## 13. 训练参数、编码器更新与覆盖范围

定理 A/B 首先针对一个冻结表示与目标版本。若 encoder 也随 θ 改变，quotient、条件核、合法 update 以及共享 key 都可能变化；必须对整个优化域重新建立相应等式/一致误差，或明确只讨论每个冻结版本。不能把固定表示定理用来忽略 ∂φ/∂θ、数据分布变化或隐藏状态带来的条件化项。

若精确配对给出 J(θ)=J̄(θ) 在一个参数邻域恒成立，且两者可微，导数相等只是该函数恒等式的结果；这不自动给任意 privileged critic 的无偏 gradient estimator。实际 quantized greedy actor 的动作可随 θ 跳变，监督平方损失的平滑梯度不等于它的真实 policy gradient。全局共享 θ 的训练必须累积同一个参数向量对全部相关 cell 的贡献，不允许每个 cell 各自替换 θ 或各自挑最优 head。

冻结 policy 的后验保证只需其正质量可达 choice cells，但每处仍需覆盖所有合法动作。要给全部训练迭代或全部 Θ 统一保证，则需覆盖它们可达集的并集。encoder loss 小、训练 objective 下降、单表 88 个动作一致、或者有限同输入桶没有冲突，都不是 population control-sufficiency 保证。

## 14. 可从有限原件实施的验收，不等于总体充分性

有限 law 上的精确验收应首先固定根 world 集合及质量、公开 transcript 的条件分区、完整程序图、模型/目标/normalization 版本、actor 的实际可读输入与 shared-key 规则。随后逐同状态 pair、逐合法动作比较终端 assessment、联合后继 mark 核和备份。count 必须在整个公开 cell 的支持上归一，不能借审计 family ID 或未来结果把 cell 切细。只看实际选中路径可给 frozen-policy 保证，不能给控制充分性保证。

| 验收对象 | 必须核的内容 | 仍不成立的扩大结论 |
| --- | --- | --- |
| 公开 state/key | 实际输入、mask、版本与合法更新；audit ID 分离 | 维度大或 feature collision 少就充分 |
| 条件转移 | 同公开 cell、每个合法 action 的联合 mark 质量 | 只核 next-latent 边际或一个 chosen action |
| 完整账本 | clock、deadline、费用、paid/completed、失败与部分输出 | encoder/critic/P/router 计算自动免费 |
| 值算子 | profile、reward placement、非线性顺序、范围和数值区间 | Riccati 常数直接套 entropic，或两 prefix 可略去 |
| 风险 | 每输出的原概率、同 law 终端 mass、必要的联合事件 | 使用 CE/Riccati 权重计算物理风险 |
| 策略实现 | 一个全局 θ、同 key 的一致动作、完整合法程序映射 | 每 cell 可单独挑权重，或 scalar oracle 已可部署 |
| 覆盖 | 固定 μ 的所有声明分支；统计外推另立假设 | 有限实际通过等于自然分布或 population 保证 |

同一完整 actor input+legal mask 桶内，若某动作的真 continuation Q 在历史间范围为 D，则任何该输入上的单值 Q 预测器，其有限 uniform 误差至少 D/2。这是可直接反驳数值状态表示的证据，但 D=0 只说明这批已核目标没有该冲突，不证明未来核相同，也不证明原共享权重类能实现所有槽的排序。当前同-slot 的既有实现结果若被引用，只支持原 frozen finite law 上 operational transitions、path、cost、risk 与 NDU 的继承；不支持 raw score trace 逐字相同、critic value calibration、live Cell 或总体质量结论。

E64 接入至少还缺以下具名证据：按模态名称而非位置连接的 adapter；原始可见输入到 latent 的公开 transcript 合同；含预算、refine_counts、phase 与 model-target-version 的状态更新；每个服务的 duration/费用/失败与输出 mask；自然 decoder 的真实 assessment；同表示历史的续接核或其明确误差界。现有 bank 的 64 forwards 不会自动补齐这些证据。本稿不提出额外 forward/fit 次数，也没有读取新的 CAL/TEST 或把已经曝光的分割当独立样本。

如果之后要估计 population TV 或充分性误差，需要另行冻结抽样 law、独立性/混合假设、coverage、置信水平、同时比较的状态/动作数量和 missing-support 处理。训练集经验频率与条件核的总体 TV 之间没有无条件保证。对高维或连续状态，有限相等桶审计甚至可能几乎没有重复；应如实报告不可识别的 cell，而不是用“无冲突”替代置信界。

## 15. 最小验收记录接口与当前结论

建议后续只读验收产物明确区分 `frozen_policy_equivalence`、`finite_control_sufficiency` 与 `population_statement`。输入至少列出 profile/参数、公开 key/版本、μ、root/prefix、程序图与 terminal assessment、policy class/θ binding、完整 masks/费用/时钟、每 cell 每 action 的 kernel 表及其来源 pin。输出逐条件 S1–S6 的 exact/approximate/unknown 状态，逐 action 的 TV 与算子缺陷，终端误差，值误差递推、各输出风险递推，以及风险预算余量。若只取得单策略证据，报告类型停在第一项。

当前可以成立的是条件定理与有限反例：精确条件成立且策略类双向配对时值与风险均保留；近似条件成立时使用对应 profile 的值界和独立概率风险界；硬预算最优值需要收紧/放宽预算的 sandwich。尚未成立的是任一实际 encoder 的控制充分性、main 的完整可部署 adapter、自然 decoder 的总体效用、或共享 actor 的全局最优性。不存在这些实测证据时，相应 actual 和 ε/Δ/ρ 字段应保持 unknown/null，不能填成 0。

## 来源与审阅状态

理论式、证明和反例为本次独立推导。既有工程事实均明确标作 Root 提供的来源状态；没有把短 main ID 扩写成未取得的完整 pin。entropic 一步 law 界、Riccati/风险递推、risk-budget sandwich 和 deterministic public-coin 反例已由 ep11_peer 作纯符号窄核，确认的前件已纳入正文；这不等于其已全文独审本稿或证明任何实际误差量。

外部主源仅为 [Ebi、Ernst、Böhm、Lambrechts：Informed Asymmetric Actor-Critic](https://proceedings.mlr.press/v306/ebi26a.html)，ICML 2026，PMLR 306:27521–27549。核读范围为官方 landing page/abstract；本文没有把其未复核定理当作本 NDU 的无偏梯度证明。本文本身只做理论与接口验收要求，不含新科学运行结果。

## Root 全文复核与适用范围

Root 完整审阅了本稿的 276 行原稿，并独立核对精确商状态归纳、Riccati 对 log E 的导数界、entropic 的对数 TV 模数、原概率风险递推、预算收紧/放宽夹界与局部 regret 传播。风险边界例已显式区分确定策略和允许任意随机化的情形，并补入 b=0 的随机策略反例；风险指标现统一对应任意有限的所需输出集合。原作者已从缓存确认这些修订的代数。

当前已核的 main 快照为 66837aac10f5fd6a76637a49de41470673195461，joint_entropic.rs blob 为 95c1739f70cd8a1baeb2be15a8c8cd9574be668c。Root 已读该一步算子的完整源码及其接线、范围和 blocker 文档；它采用固定正 eta 的 entropic profile。本稿的充分性条件与实际 epsilon、Delta、rho 仍须在生成数据和合法执行轨迹上验证，不能因为定理成立就把这些误差填为零。

本次只修订条件推导和验收接口，未执行新的模型、H 或 solver。源稿已持久保存，GitHub API 限流解除前仍待推送。
