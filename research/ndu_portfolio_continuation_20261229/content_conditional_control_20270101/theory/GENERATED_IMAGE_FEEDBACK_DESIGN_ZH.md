# 已生成 image 反馈：信息时钟、原目标保持与可执行状态合同

## 结论及范围

真实 21 行 bank 和原十计划目录已经给出一个强限制：在已认证支持、原价格、原八槽 clock、向下封闭资源预算下，image 加最大可行 video 前缀严格支配其他计划。因此，仅仅把已生成 image 的误差加入条件信息，不能在这个目录内制造不同后缀的正适应收益。这个负结论见同目录 CATALOG_DOMINANCE_AND_BUDGET_ZH.md 及真实数据审计；本文件不改变 R4/R5 冻结源、奖励、采样或已完成实验。

本文件给出下一次若要实现 generated-output feedback 必须满足的最小合同，以及一个与真实 bank 分离的有限代数正例。它是设计与推导，不是已经执行的控制器。正文在执行器失联后按已完成的研究重建为完整新序列化，不声称复原旧本地 Markdown 的字节。

原 bank 为 35193 字节，SHA256 146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0。原始逐 capture loss rows 不在本文件发布。

## 1. 什么是本次允许观察的信息

当前 shared-capture 输入的已知 past 为帧 0–3；image target 来自已知第 3 帧的 [2:30,2:30] 灰度 crop。灰度整数公式是 (77r+150g+29b+128)//256，目标为 784 个 uint8；真实 image 输出为 float32 [1,28,28]，3136 个逻辑字节。future video target 帧 4–7 不得在在线选择时读取。

合法 image 观察量可取已经提交的 image 输出与该已知 target 的 MSE。为与原评分一致，应保留原 float32 归一化规则，把输出和归一化 target 的数值提升到 float64，按同样的差平方与 math.fsum/784 计算。不能用另一个看似等价的 float64 归一化替代原规则而仍宣称相同 loss word。

不得调用旧 score_capture 只为了获取 image MSE：该完整评分函数还会访问 terminal.targets 及未来帧。新观察器应是只接受已提交 image、已绑定 past target 和固定归一化版本的窄接口。

给定冻结模型和完整已知输入 X，image MSE 是确定函数。这不是新产生的物理随机未来。条件实验建模的是受计算和观测许可约束的信息：控制器先看到初始 cell C，支付并完成生成、评分后才获准看到固定 bin Z。完整 raw 文件或 execution checkpoint 的 PRNG 状态不能因此自动成为控制器可使用的信息。若控制器实际已免费看到完整 X，须明确这是计算受限而非信息论未知；不能把重复计算确定函数称作新的独立噪声。

扩充初始态可以包含 encoder 输出 E、已知内容 reference、模型状态、参数身份、输入身份、pointer 和预算。后续 E_t+C 的变化仍可写成该扩充初始态的自主演化；这个表示不证明短 latent 足以重建全部内容。

## 2. 有限条件律必须保持哪一个奖励

在原 self-exclusion 与初始 cell 筛选之后，令有序 atoms 为 (I_j,V_j1,...,V_j4)，初始权重为 p_j。固定、预声明的 bin 函数 b 产生 Z=b(I_j)。于是

q_z = Σ_j p_j 1{b(I_j)=z},
p_j^z = p_j 1{b(I_j)=z}/q_z。

这个离散更新仅在 q_z>0 时定义。不能把实际连续 MSE 精确匹配到 21 个离散 atom；也不能看到查询结果以后临时移动阈值。空 bin 必须标为 unsupported，执行预声明的停止或 fallback 合同并计费，不能暗中重采样或扩大 cell。

若声称保持原 R4 奖励，应始终保留原初始 image 均值 Ibar。原 terminal reward 为

G_(i,v),j = -(i Ibar +1-i)/2 - (Σ_(r≤v) V_jr +4-v)/8，

随后按原 1e-10 网格 floor。I_j 仅用于 signal/bin，后验只改变 video atoms 的权重。若把 Ibar 换成条件均值、实际 MSE 或随机 I_j，就引入了新的奖励合同；其数值变化不能归因于同一目标上的更好控制。

在线策略只可使用声明的 bin 和资源状态。完整 score word 可以留在私有审计 receipt，但若策略利用该连续 score，原有限分箱核就不再是它实际采用的条件律。

21 个训练 capture 的四个 cell 支持数为 11、1、7、2；singleton cell 1 在同 capture self-exclusion 后为空。必须明确记录拒绝，不能报告所有 21 个 train 条件查询均有支持。这个小经验库也不提供真实 P(future|full past,generated image) 的校准保证。

## 3. 原八槽时钟与合法重新决策时刻

原 frontloaded 计划的 slots 0 和 1 已经完成 image 与首帧 video 的初始化和 readout。观察 image 必须在其提交后发生。因此保持该实际前缀时，后续可选的是兼容首帧已经完成的 v=1,2,3,4；不能退款首帧成本再改选 v=0。

若改成先完成 image 再启动 video，则同样八槽最多完成三个 video 帧，已经换了目录和 clock。若观察器另外占据一个实质性决策时段，原未缩放 H^{-1}Phi 目标必须加入该节点；不能免费把 observer、等待或 receipt 合并到旧槽。详见 PENDING_RECEIPT_INFORMATION_CLOCK_ZH.md 的未缩放目标与信息到达反例。

可以预声明 observer 是 slot 1 提交后同一决策边界的一个有费用操作，但须说明该边界的时间模型、owner operations、资源与 receipt 合同。存在随机 fee 或 duration 时，应保留与相应 branch 的配对关系；不能用其均值取代后在未缩放递推中声称精确。

## 4. 同一信息时钟下的精确有限递推

令 H(u)=(1+rho)u+lambda log cosh(u)，Phi_p(X)=E_p X-beta(sqrt(1+Var_p X)-1)，所有节点落在已验证的单调不变域内。固定一个观察后的可行后缀 a，终值为 G^a_j，且观察后直到 terminal 不再获得额外随机信息。原八槽后缀共有六个 inverse 层，定义

W_8^a(z,j)=G^a_j，
W_7^a(z)=H^{-1}(Phi_(p^z)(G^a)-c_7^a)，
W_k^a(z)=H^{-1}(W_(k+1)^a(z)-c_k^a)，k=6,...,2。

于是 W_2^*(z,budget)=max_(a in A(z,budget)) W_2^a(z)。若 prefix 的两段费用及观察费是确定且共同的，声明的两段前缀递推为

W_1=H^{-1}(Phi_q(W_2^*(Z))-c_1-c_obs)，
W_0=H^{-1}(W_1-c_0)，

再按协议加入共同 setup 外层。若观察费用依赖 Z，它应在相应随机变量中逐 branch 扣除；若持续时间产生不同节点数，就必须展开完整 observer 树。以上公式不是适用于任意 clock 的压缩公式。

条件递推成立所需的是同一有限核、同一 information filtration、可行状态转移、时间一致的递归定义及单调域；它不等于对每时点重算某个一次性静态风险分数。

## 5. 适应性增益何时存在

在共同有限动作集 A、相同 clock、相同已声明观察费用与核的前提下，令 w_za 为观察后固定动作 a 的值，F 为共同的单调前缀算子，则

J_adaptive = F((max_a w_za)_z) ≥ max_a F((w_za)_z)=J_fixed。

若各正概率分支上的前缀算子严格单调，A 有限，那么等号成立当且仅当至少有一个动作在每个正概率分支同时达到最大。严格正适应收益需要不同信号分支有不同最优动作，并且不存在统一最优动作。若 F 为 Lambda-Lipschitz，则

0 ≤ J_adaptive-J_fixed ≤ Lambda min_a max_z(max_b w_zb-w_za)。

本次真实原目录具有统一最优的最大可行 image+video 前缀；对任意支持子集的合法分箱仍保持逐 atom 支配。因此在固定资源状态与上述共同信息时钟下，适应性差距为零。观察本身改变信息树，可能改变递归 NDU，即使没有动作改变；这应分别报告为旧 R4 clock、新 clock 固定策略、新 clock 自适应策略之间的差异，不能一概算成策略收益。

随机预算 receipt 若真能改变可行集是另一问题，需要额外核与实测费用。不能把现有确定报价改成未经观察的随机成本来制造新分支。

## 6. 最小可恢复状态与原子顺序

旧 JointForward 的 callback 只负责已执行动作与 successor 的记录；发出的内容在 complete_batch 以后才成为可重放的已提交输出。最小新顺序为：

1. image readout 提交；
2. 新 observer operation 通过实际 controller admission；
3. 读取未 ack 的 committed outbox 和预留 target；
4. 将 observer receipt、posterior/bin、branch、费用及新 policy frontier 原子提交；
5. ack 已提交输出；
6. 执行被准入的后缀。

R4 image payload 恢复时只有生成状态和输入 digest，没有可直接评分的 raw target。新版本须预先持久保留 3136 字节的 float32 reference，或 784 字节 uint8 加准确归一化规则，或者显式新增付费 raw 读取。不能从“恢复不读 raw”推出评分 target 已经可用。

持久状态至少包含模型和输入身份、target/normalization 身份、image output operation 与 digest、observer phase、score word/bin、初始及条件 law 身份、q 和 p^z、已付费用、资源余额、四成员 frontier/epoch、owner operation 计数、retention 和 ack 状态。只保存一个重新算出的浮点 score 不足以重建其信息来源和付费顺序。

observer 可能复用 controller-only 操作原语，但仍需新 Session/schema。原 A4 有 24 个 owner operations；另加一个 observation operation 的 25 在 32 的声明上限内，只说明这个整数上限不立即阻止设计，不能代替真实 owner admission 和 retention 检查。

崩溃后先辨认 durable commit/receipt/outbox，再决定是否需要计算。未知是否提交时不得自动重算并把此前成本当零。恢复的执行 PRNG 状态不提供控制器提前访问未来随机数的权限。

## 7. 费用和实验合同

784 项平方误差计算至少包含逐项差与乘法、求和及一次除法；math.fsum 不能伪装成精确 783 个硬件加法。实际 host 时间、读取字节、保留/复制成本、owner operations、law 构造、求根与验证应分别记录或明确被哪个固定收费基数覆盖。重放没有新增 output bytes，不代表物理 I/O 免费。

一个合格后续实验应预声明 bin、train-only law、自排除、空 bin 策略、前缀时钟、可行动作、fee、最坏根数和终止条件。比较应至少含同 clock 固定策略与同 clock 自适应策略；旧 R4 只作为另一个目标/信息树的参考。未来 terminal 仅可在训练库构建或执行结束后独立评价时读取，不可回流到当前动作选择。

本文件没有启动该实验，也不建议为原已支配目录额外跑神经模型来寻求不存在的适应性正收益。

## 8. 独立合成正例：不是实际 bank 的收益

令两层 H(u)=2u（rho=1,lambda=0），beta=1/4，M=2。两个等概率 atoms 为 (I,V)=(0,0) 或 (1,1)，观察 Z=I。共同首层 fee 为 1/64。停止终值 G0=-I/2-1/2；继续终值 G1=-I/2-(3+V)/8，继续的末层 fee 为 1/16。非常数策略在每个 branch 额外收 1/64，而常数策略不收此费。所有策略使用同一观察 clock。

常数 stop 的末层值为 (-1/4,-1/2)；常数 continue 为 (-7/32,-17/32)；自适应“低 I 继续，高 I 停止”在额外费用后为 (-29/128,-65/128)。根值为 (Phi(child)-1/64)/2，因此

J_stop=(-36-8 sqrt(65))/512，
J_continue=(-36-2 sqrt(1049))/512，
J_adaptive=(-34-sqrt(4177))/512。

最佳固定策略为 stop；自适应净增益

(2+8 sqrt(65)-sqrt(4177))/512
=0.0036491161292232233... >0。

正性可由 (2+sqrt(4160))^2>4177 直接验证。另一个非常数映射的值为 -0.2082611611879416，四个映射均已枚举。伴随 GENERATED_IMAGE_FEEDBACK_SYNTHETIC_CHECK.json 保留全部定义与数值。此例只作有限代数资格，没有模型或逆根调用，没有物理异步控制器。V=1 明显不属于真实 bank 中所有 V<1/32 的支持；profile、奖励与费用也不同，绝不能据此声称本次真实 feedback 会有正收益。

