# Encoder 表示误差到 NDU 输出组合后悔的有限时域界

## 1. 问题与适用对象

本稿给出一条明确的实现准则：encoder 可以压缩文字、声音、图片、视频及其公共历史，但下游 NDU 控制的可靠性取决于它保留了哪些与合法动作、联合条件 law、终端评价和 flow 系数有关的信息。小的像素/embedding 重建误差本身不能代替这些条件。

研究对象是既有递归控制稿中的有限公共信息树/Riccati profile。控制器只能使用当前公共历史 H_t；隐藏来源、未来完成时间、未来 assessment 和尚未披露的 private outcome 不能先进入 encoder。目标、费用位置和评价者在一次比较中固定。当前生产代码仍是有界原型，不因本定理获得真实全模态模型资格。

引用的仓库依据：

- 跨来源公共过滤与固定 θ 定稿：blob d86cb650c2a4278876e42ad2a931db7fc25748f3，16539 B，SHA256 31e10acff9689f33043749a1718e2e94b7d0ecd2da2fbba5142efee30cc741e6；已提交于证据分支 84e87cff5b982732d1ff45ea250d8185085dc1ea。
- 连续值 pullback 源稿：blob 492e1c29068e214c251939afa4f0b7a6d05ea1d5，617683 B，SHA256 3e7600cfdbafb1e56379e0c47ab0f63a90d71d32fc18f02dc0bd390b2faa4240；Root 源审109项静态核查，不是109项执行测试。
- Q24 anchored extension 稿：blob 2c5c8c2568fa55c0ee80616c9425f053bfa39df9，13152 B，SHA256 d4dbaa140928e81ac04bf6681d4fee3c384da8e57a2b67f39454973c866ce77b。其量化误差是这里终端/转移误差预算的一种可能来源，不能代替整个模型误差。
- 本稿不运行此前585或201参考，不把它们计入本稿验证数量。

## 2. 精确公共问题与近似状态

有限时域为 t=0,…,T。合法动作菜单 A_t(h) 必须由公共历史确定。一个动作可表示多 output 的启动、继续、暂停、完成后续程序或资源分配；它不要求四种 modality 构成独立资产。

真实一步 law 为 P_t(dh'|h,a)，应保留完成/存活、public mark、费用、偏好状态、后续公共观察和终端净值所需信息的联合关系。给定 u_t(h,a)=log E_t(h,a)≥0，定义

\[
 F_{e^u}(m)=\frac{4e^u m}{4-(e^u-1)m},\qquad -4\le m\le0.
\]

本节的一步是原合同中的无额外披露服务原子：其 logE 由当前公共历史和动作可测地确定，原子内部没有未表示的可见观察或可选控制。任何完成、存活、公开 mark 或偏好更新，均在其实际披露边界进入后继公共节点；若服务完成时间随机，须按实际观察时钟构造 Done/StillPending 递推。只有精确表示该过滤的有限节点才适用本定理；连续生存观测或一般连续 Brownian 学习过程不能仅凭终点分布等同于本递归。未来随机时长不进入当前 E，也不以平均时长替代。

这一前件有可直接核对的必要性：终点 Y∈{-4,0} 等质量、E=2 时，末端才披露的值为 F₂(-2)=-8/3；开始即披露、随后各分支经历同一 flow 的事前值为 [F₂(-4)+F₂(0)]/2=-2。两过程可有同一终点 law 和总时长，但值相差2/3。只保留终点 kernel 会遗漏影响 NDU 的信息时序。

在固定合法策略 π 下，

\[
 V_t^\pi(h)=
 F_{E_t(h,\pi_t(h))}
 \left(\int V_{t+1}^\pi(h')P_t(dh'|h,\pi_t(h))\right).
\]

终端边界为 g_T(h)∈[-4,0]。若原 terminal assessment 在最后公共叶内仍有不可见随机性且已无后续控制，可令这个边界为按原合同完成的条件净值均值；额外 post flow 必须仍作为节点存在，不能因均值写法而被省略。

设 S_t=η_t(H_t) 是公开、确定的编码状态。拟合模型使用 \widehat P_t(ds'|s,a)、\widehat u_t(s,a)≥0、\widehat g_T(s)∈[-4,0]。首先要求菜单精确接合：

\[
 \widehat A_t(\eta_t(h))=A_t(h). \tag{A}
\]

这不是可以被小的统计误差替代的条件。预算、绝对时钟、pending identity、已支付费用、generation、missing mask、所用评价/偏好 profile 与权限状态若影响菜单或边界，应以准确公共字段保留。真实 hidden-state belief 可以是模型的一部分，但不能把隐藏状态标签当作已经观测的状态。

随机停时可通过实际公共完成分支或精确吸收态表示。若用固定 T 补齐已完成路径，补齐阶段的恒等 transport 必须取 E=1、无额外费用/信息；不能让已结束程序继续累积原 waiting flow。假设全部合法路径均可延续到这个终端表示，菜单非空且所有相关条件均值存在。 右删失、未完成样本或未知公共后继若不能精确终结，必须保留显式未知分支及其概率质量；不能用吸收补齐删除尚未解决的风险。

## 3. 三类近似误差

下列误差都是对所声明比较域内全部相关公共 h、合法 a 的上界；单个训练批次的平均损失不自动提供这些上界。

终端误差：

\[
 |g_T(h)-\widehat g_T(\eta_T(h))|\le\varepsilon_g.
 \tag{B}
\]

flow 系数误差：

\[
 |u_t(h,a)-\widehat u_t(\eta_t(h),a)|\le\varepsilon_{u,t}.
 \tag{C}
\]

条件期望误差可直接针对一个明确函数类 \mathcal V_{t+1} 表述：

\[
 \sup_{v\in\mathcal V_{t+1}}
 \left|\int v(\eta_{t+1}(h'))P_t(dh'|h,a)
       -\int v(s')\widehat P_t(ds'|\eta_t(h),a)\right|
 \le\varepsilon_{c,t}.
 \tag{D}
\]

该函数类必须包含本次定理实际使用的近似 continuation value。固定一个 π 时，包含其 \widehat V_{t+1}^\pi 即可；比较整个策略类或最优解时，须包含所有需要的相应 value，而不是只包含某个训练时 critic。全部函数应保持在[-4,0]。

一个较强、易说明的充分条件是 pushforward 公共转移 law 的 total variation 界。采用 TV(P,Q)=sup_B|P(B)−Q(B)| 的约定，若

\[
 {\rm TV}(\eta_{t+1\#}P_t(\cdot|h,a),
          \widehat P_t(\cdot|\eta_t(h),a))
 \le\varepsilon_{P,t},
\]

则对所有 v∈[-4,0]，(D)成立且可取 ε_(c,t)=4ε_(P,t)。证明使用 v 的跨度4（或 layer-cake 表示）；不能把这里的 TV 与 L1 距离混为同一归一化。

若可证明实际 value 类跨度更小，可按该跨度改进系数。只在观察维度很高时改用(D)，不会使 critic 覆盖条件自动成立。

## 4. Riccati flow 对时钟的全局敏感度

该 profile 同时满足

\[
 0<\partial_mF_E(m)=\frac{16E}{[4-(E-1)m]^2}\le E.
 \tag{7}
\]

此外，对任意 E>0、m∈[-4,0]，

\[
 |\partial_uF_{e^u}(m)|\le1. \tag{8}
\]

证明：令 x=−m∈[0,4]，D=4+(E−1)x。直接微分得

\[
 -\partial_uF_E(-x)=\frac{4Ex(4-x)}{D^2}\ge0,
\]
且
\[
 D^2-4Ex(4-x)=[4-(E+1)x]^2\ge0.
\]

所以其绝对值≤1；当 x=4/(E+1) 时可取等号，系数1不是随意的松常数。由均值定理，

\[
 |F_{e^u}(m)-F_{e^{\widehat u}}(m)|
 \le |u-\widehat u|. \tag{9}
\]

此处控制的是 logE。实际 duration/P 到 logE 的映射仍须使用原 driver 的准确公式；不能把 duration 误差直接当作 logE 误差。

## 5. 固定公开策略的值误差定理

令近似策略 \widehatπ_t(s) 对(A)合法，将其提升到实际公共历史 π_t(h)=\widehatπ_t(η_t(h))。取真实系数 E_t(h,a)≤\overline E_t<∞，并定义

\[
 d_t=\sup_h|V_t^\pi(h)-\widehat V_t^{\widehatπ}(\eta_t(h))|.
\]

若(B)–(D)成立，且(D)包含本策略的全部实际近似 continuation values，则

\[
 d_T\le\varepsilon_g,\qquad
 d_t\le\varepsilon_{u,t}
       +\overline E_t(d_{t+1}+\varepsilon_{c,t}). \tag{10}
\]

证明：在同一真实 P_t 下先加减 \widehat V_(t+1)∘η_(t+1)，两均值之差≤d_(t+1)；再用(D)切到 \widehat P_t，另加ε_(c,t)。在同一 E_t 下应用(7)，最后在固定近似均值上应用(9)。这三步分别处理表示值误差、联合条件 law 误差和系数误差，没有交换隐藏条件均值与 nonlinear flow。

递推展开得到

\[
 d_0\le
 \left(\prod_{k=0}^{T-1}\overline E_k\right)\varepsilon_g+
 \sum_{t=0}^{T-1}
 \left(\prod_{k=0}^{t-1}\overline E_k\right)
 \left(\varepsilon_{u,t}+\overline E_t\varepsilon_{c,t}\right).
 \tag{11}
\]

空乘积取1。因所有根值都在[-4,0]，右侧还可与4取最小，但这不使较大的模型误差变成可用的精度保证。

如果另有对所有相关合法路径的准确乘积预算 Pmax，而逐时取最大 \overline E 的乘积过松，可保留各节点的真实正系数进行逐树递推。展开后，每个终端误差权重对应一路 E 乘积；每层 clock/condition error 的总权重也不超过 Pmax。由条件概率权重总和为1，得到较简洁的充分界

\[
 d_0\le P_{\max}
 \left(\varepsilon_g+
       \sum_{t=0}^{T-1}(\varepsilon_{u,t}+\varepsilon_{c,t})\right).
 \tag{12}
\]

这里 Pmax 是对全部相关可行路径有效的预算，不能只取一次实际采样中遇到的最大值，也不能把各独立边的局部帽误认为已证明的全路径帽。E≥1保证任何前缀乘积不超过其可延续完整路径的乘积。

## 6. 最优输出组合与共同 θ 的后悔界

### 6.1 共享参数策略类

设 Θ 是同一个固定可行参数类，真实策略和模型策略均由同一个 θ 及上述公开编码构造。对每个 θ，式(10)的误差上界都由同一个 d0 控制；全部硬约束已经接合，包括真实与模型中同一资源/风险可行集合；若只能证明一个保守子集，则最优性比较限于这个明确子集。本值误差定理本身不建立风险可行性。目标偏好、评价者与费用口径保持原合同，θ 不通过改变它们制造优化收益。若 θ 同时改变生成核、driver或encoder，应相应记 P_t^θ、E_t^θ、η_t^θ，并要求(B)–(D)及路径预算对全部所比较 θ 同时成立；固定环境策略结论不能直接外推到共同更新的生成模型。

若求得的 \widehatθ 满足准确的模型优化误差

\[
 \sup_{\theta\in\Theta}\widehat V^\theta_0
       -\widehat V^{\widehat\theta}_0\le\varepsilon_{\rm opt},
\]

则

\[
 \sup_{\theta\in\Theta} V^\theta_0
       -V^{\widehat\theta}_0
 \le 2d_0+\varepsilon_{\rm opt}. \tag{13}
\]

证明：对任意 θ，分别用 V^θ≤\widehat V^θ+d0、模型优化不等式、\widehat V^\widehatθ≤V^\widehatθ+d0，随后取上确界。无需假设最优参数一定达到，也无需逐状态参数可自由拼接。

因此不能用一个不受共享 θ 约束的 Bellman 表格最优值来假装已获得 ε_opt。参数场、WSP 或梯度优化若只找到局部候选，都必须诚实保留其优化 gap；实际后验准入可证明某次改进，但不等于证明全局最优。

### 6.2 完整公共菜单的动态规划

如果可行策略类确实是同一公共菜单上的全部适应策略，允许合法的逐历史拼接，且(A)–(D)对所有合法 h,a 和相关最优 continuation uniformly 成立，则真实与近似 Bellman 最优值也满足(10)。证明使用

\[
 |\sup_a f(a)-\sup_a g(a)|\le\sup_a|f(a)-g(a)|
\]

及第5节相同归纳。将近似最优策略提升后，真实最优性损失至多2d0（另有实际求解误差时加其准确界）。

这条动态规划结论与共享神经网络类的结论有不同前件；两者不能互相冒用。encoder 多模态输入这一事实本身既不保证 Markov sufficiency，也不保证策略类可逐状态拼接。

## 7. 数值、量化和统计项如何接入

若实际 approximate Bellman operator 每节点只产生一个外向数值区间，并有已证明的 backup 后本地值误差 ε_(num,t)，它与 ε_(u,t) 同位置加入(10)，再乘此前层系数传播。若误差发生在 flow 的条件均值输入，则与 ε_(c,t) 同位置计入，并额外乘当前 E 的上界。不能把一次 scalar HIA 的正确性直接继承给新增复合 evaluator。

Q24 anchored 稿中的叶净值误差可进入ε_g，或通过明确的中间算子链进入某个ε_c；如果同一影响已经包含在 q/p 的 law 误差中，不应再把它标记为新的独立误差来源。采用保守重复上界虽然仍是上界，但会失去声称的分项精度并重复计入同一偏差。

上述ε均为确定性条件界；实际用数据估计它们时，需要原任务的来源与覆盖条件，以及同时有效的概率事件。只对过去训练 critic 的好拟合不保证新 actor/新 critic 上的(D)；可以冻结本次比较的 critic/参数/样本数，再使用独立 heldout 数据，或对预先规定的函数类给统一界。自适应连续多轮更新仍需完整保留失败概率分配、当前数据隔离、全部失败/未完成样本和成本。

先前201项参考仅验证固定有限law下的 tangent/sequential 代数与声明依赖拒绝；它没有估出真实图像/声音/视频环境的ε_P、ε_c、ε_g或ε_opt。

## 8. 对 encoder 与训练目标的具体含义

可以把状态拆成准确公共字段与学习表示：S=(B,C,P,pending,clock,mask,profile,generation,Z_encoder)。这样做的目的，是使菜单和费用/时钟前件可以独立核实；不是声称这些字段已经在全部生产路径接线完毕。文字、声音、图片、视频的联合信息由 Z_encoder 承载，必要时还应带可公开更新的 posterior belief。

训练 encoder/世界模型时，优先降低与合法 continuation value 有关的条件期望误差(D)、终端净值误差(B)和 driver 系数误差(C)。通用重建损失可以作为辅助目标，但不能替代这些与 NDU 相关的量。联合完成时间、public mark、成本与 outcome 的关系必须保留，不能分别拟合边际后宣称(D)已经成立。

如果两个公共历史被 η 合并，而一个历史允许某动作、另一个不允许，(A)失败；如果它们有相同动作标签但其 outcome/成本联合 law 不同，(D)可能大。对这些缺口，应增加准确状态或改变表示，而不是把真实差异当噪声平均掉。

一个冻结公共策略在有限原型中求得了正确 NDU，只说明它在该原型和评价合同上正确；要把结论迁移到真实全模态生成，需要实际估计并验证以上模型/表示/求解误差。HIA 可以承载已明确语义的 encoder 数值核、同账户控制与验证路径，不能自动提供缺失的状态充分性或统计覆盖。

## 9. 本轮交付状态

第一稿已由独立协作审阅者全文复核，式(7)–(13)的条件证明与常数获其接受；审阅原文 blob 8deced5604c98e9b975d967452dfad325bd457c3，11380 B，SHA256 c5ea0155ea4b510779f94dca6533384b0d9403272ddb09ec2b5dbaef42efe8fc。本修订采用其要求的无额外披露服务原子前件，并明确未知分支、风险可行类和数值误差位置；核心式(7)–(13)未改。审阅报告对应第一稿，本修订的文字更动由 Root 复核，不冒称另有一轮全文同行审阅。没有新的科学入口、Rust/HIA执行或模型实验。它提供 encoder→forward 初值方案从“表示可用”到“全局NDU决策误差可控”的明确数学接口。下一具体实现应报告每个接口的来源、域、实际误差界和未闭合项，再以真实完整轨迹验证；不得把条件列表全部写成已满足。

## 10. 与已有表示理论的关系

Subramanian、Sinha、Seraj、Mahajan 在 JMLR 23(12):1–83 (2022) 的《Approximate Information State for Approximate Planning and Reinforcement Learning in Partially Observed Systems》中研究部分观测环境的近似信息状态、近似动态规划和策略性能损失。官方全文入口：https://www.jmlr.org/papers/v23/20-1165.html 。该文提供相关研究背景；本稿的 Riccati logE 常数、信息时序前件和共同 θ 比较界由以上公式逐项推导，不归称为该文已经证明的结果。
