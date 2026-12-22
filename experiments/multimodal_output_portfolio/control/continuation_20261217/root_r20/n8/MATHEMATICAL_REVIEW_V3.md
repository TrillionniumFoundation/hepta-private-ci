# N8：动态 output portfolio 的真实比较边界、STOP 支配及实际 I100 实现

## 结论先行

N7 已接收的 warm 原件已给出：从同一个 θF 出发，207 个共享 video bias 的联合离散事件可以在原 96 个质量门、原 θ0 半径、完整早期 payload、状态和 law 不变的条件下，产生真实正 NDU 增益。它没有证明 NDU 优化优于均值优化。逐终端坐标改善同时利于这两个单调目标；本轮 207 个有限候选全部被选中，K、联合步长和原半径没有筛掉任何一个候选，继续重排这些行或扫 λ 不会改变这个 endpoint。

进一步的原件审计发现了比“再找一个方向”更重要的问题：在当前初始输出、原 fee 和“一次动作只替换一个模态”的语义下，全部 8 个 context 的 root STOP 净支付，甚至严格高于相应的**理想完美 refinement 上界**。原隐式 NDU 又对确定支付施加额外层数衰减。这使当前 benchmark 的主要问题接近“满足质量下限所强制要求的最少继续工作”，还不是一个有丰富正收益投资机会的 Merton 式输出组合问题。

本报告保持旧 fee、κ、N7 原件和旧失败。数学与反事实分析在新原生执行之前完成；这份 ROOT 修订明确更正实际 I100 wrapper，并将源码、原件算术与原生进度分别引用。N7 warm/cold 全部原始内容已由 ROOT 按完整身份接收与保存。N8 的最终四源码、完整载体与独立 peer 位于 ../v3；原生执行状态以对应原作业 RESULT/MANIFEST 和仓库根状态报告为准，本文中的算术检查不冒充新模型运行。

## 1. 当前代码究竟控制什么

| 对象 | 实际代码含义 | 不能替代的概念 |
| --- | --- | --- |
| 状态 | 当前 16 维 h、剩余两次 refinement、4 个 mask；text decoder 另保留初始 encoder memory c | 没有定义可交易财富过程 |
| shared θ actor | policy_w 为 5×22，policy_b 为 5，共 115 个 F32 参数；p=softmax(1.5 tanh(Wx+b)) | 不能为每个 context 或 public node 独立指定一个任意 policy |
| action | text/image/audio/video 的一次 refinement，或 STOP | 不是把不同模态输出线性混成一个投资组合 |
| continuous_q | q_a=(1+11p_a)/16，所有五个动作合法时成立 | 不是原始 softmax p |
| fine64 | 对 N=2^60 的 latent weights 做精确 Hamilton rounding，再用 (N+11w_a)/2^64 | 目前是独立重建的细粒度 law；不能静默宣称原 native inference 已采用它 |
| legacy_hamilton16 | 对 11p 做 floor/remainder，再每合法动作加 1；节点总数 16 | 这是当前主要 NDU/mean 比较使用的实际离散 law |
| terminal utility | J(q)=Σ_m q_m/8+min_m q_m/2，减 fee 后 ties-even Q32 | 不能把未扣费质量或 soft loss 当成同一个目标 |
| fee | depth 0/1/2 分别为 10/64、15/64、19/64 | 这些常数不是已经校准的 GPU 秒、CPU 秒或电能 |
| 原 quality κ | 原 incumbent 的 32 个 conditional-law quality floors，按三个 law 检查成 96 行 | 不是逐路径质量保证，也不是未见任务的语义 SLA |

源码依据：model 281650ab9c84f747bf87d44b771c5837e12ae51b；tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f；codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97；assessment 496220f29ebef58f818ae9a0331ce38c8f664295；old family gate 35384a095f39808457a898214500b093fe51d431；seed admission 9ceb8b179ecad17e381749344f3f3d5d76789538；历史 floor 来源/重验 worker 97481871a5e3907985dc8bc9cbfa88364450a4d8。

原 full-tree worker 会生成每 context 全部 76 个 payload、9 次 actor 和 73 个叶；调整 law 并不会减少这次离线全树生成成本。只有实际执行一条由 policy 选择的路径，才有相应的在线资源分配。附带的 target-free path kernel 是为补上这个明确的实现差异，而不是声称已有速度提升。

## 2. 固定 law 的正增益为什么不能证明 NDU 相对优势

固定归一化概率 p 和完整终端坐标 x∈[0,1]，原 local map 是

h(v)=μ−Var_p(x)/4，h(v)=9v/8+v³/64。

其终端偏导为

∂v/∂x_i = p_i[1−(x_i−μ)/2] / h′(v) > 0（p_i>0）。

因此固定状态、公共分区、概率 law 和 fee 时，逐坐标非降且正概率坐标严格提高，会同时提高 mean 和 NDU。N7 的成功正是这种真实可行方向；它排除了“原门下完全无非零改善方向”的猜测，但不能辨别哪个目标更适合训练，不能替代同预算强 mean 对照，也不能证明全参数或全输入分布最优。

要出现偏好区别，需要改变终端收益的分布形状或 action law，并使某些机会与其他机会竞争。对固定 x 的可行概率方向 d，Σd_i=0，有

μ′=Σd_i x_i，
v′=[(1+μ/2)Σd_i x_i − Σd_i x_i²/4]/h′(v)。

局部均值保持时，v′=−Σd_i x_i²/(4h′(v))，因此压低二阶矩可以改变 NDU 而不改变该局部均值。这只是局部概率偏导。完整 nested 目标还要计入 child value 的变化、root reach、条件归一化以及共享 θ 对多个节点的同时作用。Hamilton16 在 cell 内对概率扰动的主要目标变化为零；跨 cell 必须算完整离散差，不能把 continuous-q 导数说成其真实梯度。

如果把质量从一个较低 action value 转到更高的 STOP value，单位概率转移的 RHS 导数是

(x_STOP−x_j)[1+μ/2−(x_STOP+x_j)/4] > 0。

括号在 [0,1] 上至少为 1/2，所以这种省费改善会同时利于 mean 和 NDU。它也不能单独证明 NDU 的特有优势。

## 3. 已完成的实际原件重构与 STOP 上界

完整读取 8 份 θF TREE，结合 N7 实测的 128 个 terminal video 整数 SSE 变化，做了 912 项纯 BigInt/有理数检查：

- 原 8 树重建的全部 96 质量行精确等于当前 N5 zero reference。
- N7 的全部 584 个 Q32 叶坐标、全部 96 质量行均精确重建。
- 不调用模型重算的基线 mean、fee、80-bit NDU 上下界逐字等于实际 N7 RESULT。
- 这是一条基于已收 JSON 的精确算术证据，不是本 agent 独立接收全部大媒体二进制的证明。

重构证据为 381f69a073337e93c51fb8645aa75e283a8a0e45；N7 RESULT 为 af4e4449f19f503baf47426dabfe7cf7e4fff804。

完整实际 ASSESSMENT 也已正常全文取回：49520a8ef1aafd33d9cbbb77dcc064d007b6d1b7，1,238,576 B，SHA256 209c766d6319191f4168101390d9ff6cef47a77945c69edcec7102c140379a18。针对该原件的 29,439 项纯有理数断言全部通过，直接覆盖 72 个实际 actor words、三-law 的 1,752 个叶概率、96 个原质量行、584 个不同 Q32 终端坐标，以及三-law × 三-profile 的全部 local mean/variance/RHS、80-bit 区间与全局值。共有 5,256 次终端坐标引用和 648 个 local certificate 引用；这些是同一原件的算术复核次数，不是新增模型执行。原 legacy entropic 的 584 个输入 atoms 也逐项绑定，但没有冒称重算其超越函数 enclosure。正常报告 47466c00f4a22dc09471174aa1f63f58fcfee556；可复核 JS 源 779841e4e8fe6ca1d50798f096aa2fa56ece4c8e。后文的 STOP/反事实 law 结论因此有完整 actual assessment 的直接核对，不只依赖短 RESULT。

对每个 context，令初始四模态质量为 q^0。一次合法 refinement 只替换一个模态，因此即使该模态被提高到完美质量 1，最大净支付也至多

U_1^max = max_m {J(q^0 with coordinate m replaced by 1) − 15/64}。

两次 refinement 无论实现什么，J≤1，所以 U_2^max≤1−19/64=45/64。Q32 是单调 rounding；将上述精确上界也按原规则 round 后与实际初始 STOP Q32 比较，8/8 均严格较低。单次理想 refinement 的最小 STOP 优势约 0.06314；这远大于一个 Q32 台阶。此结论没有依赖当前 refinement head 还不够好：它是当前初始质量、原动作只改一个模态、原费用及 J 上界共同推出的。

NDU 的上界更直接。任一 continuation 叶在原 net-payoff 域内满足 φ≤49/64。内层 RHS≤Eφ≤49/64，而 h(v)≥9v/8，所以任一 continuation 的 inner value≤49/72。全部实际 root STOP φ 都大于 49/72，最小差约 0.080006。进入外层时这些 STOP 值再次由同一个单调 local map 聚合，所以朝 STOP 移概率同样受两目标偏好。

精确逐 context 上界对象：9fd24664ea5602df51b3622c104a710c418b3f44。

这不等于“all-STOP 已被证明可执行且可接受”。当前 actor 对所有合法动作保持正概率，Hamilton 每动作至少 1；此外初始 STOP 在 context 1/2 的 video、context 3/5 的 image 上低于原 κ。质量约束可能迫使继续生成，共享 θ 也不能随意独立调每个节点。正确结论是：无约束支付的继续动作被支配，而受约束组合只能在强制质量、概率下限和 shared θ 的可实现性中权衡；不能把这种结果包装成一个已验证的丰富风险收益市场。

## 4. h 的含义：当前代码是层数衰减，连续时间解释尚未建立

对于确定支付 c>0，Var=0，但原 R(c)=h⁻¹(c)<c，因为 h(c)>c。这里要区分两个概念：一般 utility certainty equivalent 不一定满足现金平移不变性，但不带时间折现的 certainty equivalent 应满足 R(c)=c；当前映射连后者也不满足。它可以被定义为“折现后的递归价值”，却不能只被解释为对随机支付的风险厌恶。

当前代码没有 Δt、真实时间单位、动作持续时长或网格细化参数。一次映射按代数相当于

y = E[X] − (1/8)y − (1/64)y³ − (1/4)Var(X)。

**实现上的确定事实是事件/聚合层数偏好。** 若研究契约事先规定每次递归就是一个有意义、固定长度的时间单位，并把系数解释成该单位下的价值衰减，这可以是合法的离散偏好。现有源码与本轮证据没有提供这种单位校准。若把它直接当成物理时间上的 Merton/HJB/BSDE 离散化，并让同一实际路径因 bookkeeping 多一层而多衰减一次，则是未经证明的离散化；不能称其已经具有时间网格一致性。

一个无需新模型的反例是确定支付：同一支付只作一次 local map 得 R(c)，无额外生成、无额外时间的冗余分组若再作一次就得 R(R(c))<R(c)。这说明原 map 对这种无时间的图表示细分不保持数值。原 N7 固定图契约内的结果仍然有效；反例否定的是把固定图结论外推成图细分或物理时间不变的价值。

若要明确采用离散 BSDE 解释，应首先规定物理/资源时钟和符号约定。对

Y_t = E_t[Y_{t+Δt}+f(Y_t,Z_t)Δt]，

取 f(y,z)=−κy−βy³−η||z||²，且扩散近似满足 Var_t(Y_{t+Δt})=||Z_t||²Δt+o(Δt)，则对应的隐式一步应为

(1+κΔt)y+βΔt y³ = E_t[X]−η Var_t(X)。

原系数只说明 κΔt_0=1/8、βΔt_0=1/64 和 η=1/4；在 Δt_0 未定义前，不能把 κ 或 β 称为每秒折现率。这里 η 乘 conditional variance，通常不能再额外乘一次 Δt，否则在该扩散标度下风险项会缩成 O(Δt²)。如果保持每步固定有限创新或 STOP/继续跳变而让 Δt→0，也没有 Var=O(Δt) 的前提；需要离散事件模型或明确的跳过程驱动，而不能借用扩散极限。

对确定支付，以从终端向前累积的回溯时长 s 为变量，上式是 ODE dy/ds=−κy−βy³ 的隐式 Euler。κ,β≥0 和有界区间给出唯一性、单调性；细分固定总时间 T 时，系数必须随 Δt 缩放。隐式 Euler 的单步误差是 O(Δt²)，固定 T 的一致性误差是 O(Δt)，而不是把单位步 map 原样重复任意次。当前 neural advance 不是已验证的 identity+drift·Δt+noise·sqrt(Δt)；innovation、fee 和 horizon 也没有这种共同缩放。这只是在声明的正则性和方差标度下给出局部一致形式，不是原神经过程的随机收敛定理。因此连续时间 BSDE/HJB 的适用前提仍是研究依赖，不是已闭合结果。

还有一个不可省略的单位问题。若价值改成 ỹ=ay+b，a>0，BSDE driver 应同时变换为

f̃(ỹ,z̃)=a f((ỹ−b)/a,z̃/a)
=−κ(ỹ−b)−(β/a²)(ỹ−b)³−(η/a)||z̃||²。

把质量重新归一化后仍原样保留 cubic/variance 系数，通常改变了偏好本身。mean 的正仿射归一化不改变排序，原非线性 NDU 却没有这个免疫性。不能通过事后改质量量纲、fee 或 h 系数，直到某个实验变得有利。

## 5. 下一 benchmark 先冻结任务与资源单位

建议把以下两条明确分开，不用一个未命名的“修正版 NDU”混过去。

**旧语义回归轨道。** 保留原 net payoff、原 h、全部 96 κ、Hamilton16 主目标、原 θ0 半径、所有旧失败与 N7 原件。新的 policy-only 试验只能检验真实动态 law 和 shared θ 实现，不能靠换 fee 宣称优于旧 mean。

**新建模轨道。** 在训练或选择任何新 arm 前，冻结：

1. 任务收益 U 的含义和单位。若继续用相同数据/codec 的 J，可以把 J∈[0,1] 作为任务收益，将真实资源放到约束 E[C]≤B，而不是与没有兑换依据的 10/64 等常数直接相减。这是一个明确的新目标版本，不是旧 net-payoff 实验的重算。若改用语义任务正确率、proper loss 或外部成功效用，需在选择前给出其校准来源和范围，原 MSE-quality κ 仍单独保留为回归门。
2. 资源向量 C。至少记录路径 head/actor/advance 调用、线性层 MAC、原始 F32 输出字数、累计 codec 字节以及同一平台的真实计时。解析 MAC/字节是精确的工作量，不是硬件耗时。平台计时需要冻结设备、线程、同步/预热策略；不能把全树离线评估耗时当成 selected-path inference 耗时。
3. 共同预算 B。可先取 independently admitted incumbent 的物理工作预算作为固定比较基准，或使用真正任务的 latency/energy SLA；mean、NDU、resource 均用同一预算。不要看到某两个控制的差异后，挑一个刚好排除强 mean 控制的预算点。完整资源前沿可以作描述性研究，但不等于事后挑出来的上线预算。
4. 时间偏好的规范。若只研究风险偏好，可用 constant-preserving 的条件 certainty equivalent，并把任何时间折现显式写进相同的 terminal utility。已有独立 entropic evaluator 是可对照的现成候选，但更换目标须独立命名和预注册；仅修正 constant-preserving 也不会自动消除旧 fee 的 STOP 支配。若研究 cubic BSDE driver，就使用明确 Δt 和上节一致性条件，并额外报告“同 drift、η=0”的风险中性递归来分解风险效应与时间/非线性 drift 效应。后者不能被偷偷改名为 arithmetic mean。
5. 可行动作与完成性。当前初始阶段已输出全部四模态，才允许 STOP。若新任务从不完整输出开始，必须定义保证完成的 viable action set 和剩余资源；旧 continuous/fine64 evaluator 只支持五动作全合法，不能直接把不支持的行丢掉。通用合法菜单 floor-mixture 的数学构造见下节，但它本身不等于新 benchmark 已通过旧协议。

κ 的继承规则：

- 同一 8 context、相同 target 和 codec quality：32 个原 κ 原样用于每个新完整候选 law；三个 law 的 96 行仍逐项检查，不能只检查优化器用到的某几行。
- 不同 horizon/动作图但仍同一 quality：可把同一 κ 当 final-quality 的回归要求，但要重建完整新 law、失败质量和 completion，单独版本化门；旧 73 叶及旧固定 law 的 pass 不会自动迁移。
- 不同数据或不同任务效用：不能把原 κ 的数值冒充新的语义 SLA。保留旧 8 context 套件，另在新任务上事先定义有依据的门。
- 仍是 train8 的目标条件监督训练时，不能把它升级为未知输入上的 online utility 可得性。部署 policy 必须只看输入及已产生的反馈；其 utility/value 估计器若需要学习，必须在独立数据上验证。

在这个规范层完成之前，不建议启动以“获得 NDU 优势”为目标的扩大 controller sweep。STOP 上界和当前完整有限前沿的负结果必须继续公开保留。

## 6. 完整有限 law 研究：有偏好反转，但最优控制仍相同

不是挑两条有利曲线。对 root 和所有 child，各枚举“不变”或一次 a→b 的计数转移，共 21×21=441 张完整 Hamilton16 count table。支付全部来自已精确重建的 N7，不生成新头、不改 checkpoint。225 张表通过原 legacy32 质量门及 incumbent expected-fee 上界。这仍不是全部 96 pass：continuous/fine64 和 shared θ 都要实际实现后再查。

完整目录唯一 NDU 最优和 mean 最优相同：

- root：video→STOP；
- child：image→STOP；
- fee=901/4096，低于 anchor 的 235/1024。

五个精确等费层的两个最优也全部相同。目录对象为 5471e099ea8b6fd381d3ed31fa9971b608ba8337；纯 JS 复算源为 e2d6830e9c7244a6137cc0dc5cb86b40fd45a993。

确有一个可以辨别偏好的、同费同 depth-distribution 的反事实对：

| 控制 | root 转移 | child 转移 |
| --- | --- | --- |
| A，mean 更喜欢 | video→STOP | text→STOP |
| B，NDU 更喜欢 | text→STOP | image→STOP |

两者 depth 分布都是 (7/16, 63/256, 81/256)，expected refinement=225/256，fee 都是 901/4096。B−A 的 mean 为 −649/17592186044416，约 −3.68914e−11；NDU 差下界为 13294360069734561/4835703278458516698824704，约 2.74921e−9，超过一个 Q32 台阶。已有 recursive_mean_variance profile 也更喜欢 B，差约 3.29437e−9。因此这对反转不是仅仅换了平均 fee 或终止深度造成的；仍不等于 B 是全目录最优。共同最优必须保留，不能为了制造 NDU 优势而删掉它。分解证据：adbd31319e081dda5a33d42d01fddebbe25dc788。

同 fee 也不等于同物理工作。根据真实层形状与已有 payload 长度，A/B 的期望 head 次数虽相同，线性 MAC 分别为 7522271/8 和 7553791/8，累计输出字节也不同。这些是 exact expected-path work，不是已测硬件时间。工作量证据：d59a9d17d19c4a4b3e923e4b4cece5d316d0a32e。

为避免再事后挑一个预算，还对满足 incumbent 字节上界、原 fee 上界及 legacy32 的全部 127 个候选，算完了所有 127 个精确 MAC budget 断点。压缩成 6 个 winner 区间；每个区间 mean 和 NDU winner 仍相同。完整负结果：b88ec5321778d205a66d6101b7b3e7ca31abd1db。此参数前沿是描述性反事实研究，不是一个已选定的生产预算，也没有证明这些表都能由同一个 actor 实现。

## 7. 反事实 law 的可实现性：证明边界与一个有限构造

任意节点 table 可行不等于 shared θ 可行。当前 72 个 actor 调用只有 59 个不同的实际 actor feature tuple，public-history 类却有 64 个；有 5 组额外的表示别名。相同 h、remaining、mask 必须输出相同概率。将每个 public node 当独立参数会违反现有网络。原件分类为 6b9cf7636979a8d8ea9aaf14f038cd555107f4e6。

更一般地，原 actor 加 bias 后每行有 23 个输入坐标。在本 cohort 中四个 mask 恒为 1，两个时间特征和为 1，故 feature matrix 的秩至多为 18。每个 action 的 preactivation 向量位于这个低维列空间；不能任意拟合 72×4 个独立概率。另因 logits∈(−1.5,1.5)，任意两 action 的概率比小于 e³。这些是架构可实现性的必要条件，不是优化器失败后的推测。

有一个有用的构造性子空间。保持 h 系数不变，对每个 action 分别要求 root/child preactivation 增量 δr、δc，直接设置

ΔW[:,16]=δr，ΔW[:,17]=2δc−δr，

就能在理想实数线性层中同时实现这两个 stage 增量。把四个恒定 mask 系数和 bias 也纳入，可获得更小范数的七系数解。其两行 feature Gram 为 [[6,11/2],[11/2,11/2]]，每个 action 的最小增量范数平方为

2δr²−4δrδc+(24/11)δc²。

这证明某些 stage-dependent 控制确可写成原 shared θ，而不需要按 context 建 lookup table；但不能证明指定的 441 张 table 都落在原 θ0 球中。F32 参数落盘和真实 linear/tanh/softmax 的舍入也必须单独验收，不能用实数构造直接代签机器 law。

给定一张目标 count table k，Hamilton 的精确 cell 可以分成有限多组线性概率约束。令 f 是 floor，A 是获得余数名额的 action 集合，则

k_a=f_a+1+1{a∈A}，
f_a≤11p_a<f_a+1，
11p_a−f_a ≥ 11p_b−f_b（a∈A,b∉A，平手按原 index）。

附带核心在每个合法 A 中构造一个严格内部点；沿从实际表示概率 p0 到内部点的线段，直接用有理数求全部半空间的进入参数，再取固定 1/16 的内部余量。它枚举有限 cell，不作模型 λ 扫描。各 cell 的概率距离只用于 proposal；随后一个 bounded SLSQP 在完整原 115 个 shared policy 参数上同时满足全部 72 节点约束和原 θ0 的剩余球。

这个求解器仍可能失败。成功的数学含义仅是 F64 chart 找到一个数值候选。真正的实现证据必须依次满足：

1. 全部参数落盘为真实 F32；827008 个 generator 参数逐字保留 θ7，原 θ0 的全 827123 参数范数精确≤1/8，box4 保留。
2. 同一个 checkpoint 对全部 72 个真实原状态调用原 model.policy；从 F32 概率重新计算 Hamilton16 和 fine64。所有 target cells 必须真正实现，同 observable feature 的输出必须相同。
3. 对所有候选按原 evaluator 重新算全部 96 κ、完整 domain/completion 和三个 law 的费用，不能只用被优化的 32 行。
4. 对最后选出的各个不同控制，重新生成完整 8 树；全部 608 个完整 media payload、head commitments、状态、public graph、584 个终端 Q32 与 θ7 相同；仅 actor words 和由其重建的 counts/law 可以改变。
5. 失败候选完整保留。SLSQP failure 不是数学 infeasibility certificate；未实现的强 mean target 不能偷偷换成一个弱 baseline，再称作击败全局 mean 优化。

这里的 θ7 是 N7 的新 frozen checkpoint，不把它偷称为原 θF。所有新 arm 从同一 θ7 出发，原 θ0 半径和 κ 不变。旧 N7 checkpoint 与所有输出完全保留。

## 8. 已实现的两个源码内核

### 8.1 dynamic_policy_event_core.py

正常 blob 76bcbba8c8005233c99e9fa951f1c01b3b3845fd，28,275 B。

包含精确 Hamilton16、fine64 整数 law、有限 cell target、shared feature admission、原 policy 字节布局、原 θ0 剩余 policy 球、一次 64-iteration SLSQP proposal、真实 F32 参数写入、72 个 actual actor words 验证、完整 generator/媒体守恒检查及显式动态门。

冻结四个 target：共同 mean/NDU 目录最优 J、偏好反转 A/B、resource 同费参照 R；另保留当前实际 θ7 zero。没有为了偏好反转而移除 J。SLSQP 环境必须由 ROOT 绑定已存在的 private NumPy/SciPy interpreter，不下载依赖。此源码没有 H 入口，也没有调用新 solver 或模型。

新动态门不会宣称旧固定-policy/固定-count 门通过。它明确允许 CELL_EXIT，要求 public graph 和全部 terminal coordinates 不变、全部原 κ 重新验证、原半径精确通过，以及所有三个 law 的费用都不超过当前 anchor。这是新协议下的合法控制类，不是把旧失败改写成 pass。

### 8.2 target_free_path_runtime.py

正常 blob 70f7355cfae9023861ed98cceabc0c5c2d5d1633，10,574 B。

它只接收 model、embedding、mask、四个外部独立随机字和固定 APIs，不接收 target、context ID、evaluator 或未来 payload。使用原 text encoder memory、原 advance/codec、原两次 refinement 顺序，实际只执行被 actor 选中的路径。默认物理 law 仍是 legacy_hamilton16；fine64 必须显式指定不同的 law tag，不能静默切换。

深度 d 的实际操作应是：4+d 次 head/emit/decode/feedback，1+1{d>0} 次 actor，1{d>0} 次 advance。核心保留原 build_tree_text_memory 的内层 no_grad，并要求实际 N7 外层 I100：inference_mode=True、model.training=True、generator requires_grad=True、policy requires_grad=False。原 source-only v2 对外层 inference_mode 的禁止已撤回，v2 未原生执行。它对独立 full-tree 原件比较全部 4+d 次实际 emission 的完整 bytes、head commitments、public/head argument states，还额外核验最后存活的四个输出及全部 actor words；即使第二次 refinement 覆盖了同一模态，早先的实际发射也不会漏查。它返回 raw bytes/Fraction，需要外层 runtime 正常存档及失败日志；不是一个自行发布或执行的载体。

已做的验证是纯 JS/精确算术镜像：288 个 guarded cell、4608 条 cell inequalities、2232 个合法菜单 fine64 case、11520 个 prefix 边界、40960 条离散 routing 枚举全部通过。其中 16×2×16×2=1024 个 elementary routes 恰好恢复原 73 叶计数：STOP 为 64k4，一次后 STOP 为 2kaℓ4，两次为 kaℓb。完成本段纯 JS 检查时没有执行 Python compile、SLSQP、native path 或训练。检查对象 7bdaa59ce2676e21624166dce92c637f09d227ea；镜像源 5b465396d1209e645ec18c7625c85fab5cf382c1。后续已完成的独立源审与真实 bootstrap 的 26 次 syntax-only compile 见 v3 原作业；这不将本段纯 JS 计数改称 Python 测试。

同一物理 controller 已实现不等于 NDU 已击败 mean。所有实际可行 endpoint 必须放入同一个 common pool；mean 用精确同一 net payoff，NDU 用原完整区间，resource 用实际同一费用。若 mean 有多个并列最大点，NDU 优势必须超过整个 mean-maximizer set 的 NDU 上界，不能选择最不利的 mean tie 来制造优势。原件尚未产生时不创建任何“实际成功”收据。


独立 peer 指出的“只检查最后四输出”范围缺口在 path v2 得到修正；最终 v3 保留所有发射检查，并根据真实 N7 外层 wrapper 撤回 v2 的 inference_mode 禁止。原 v1/v2 均未执行。对全部 584 个 canonical paths 的 emission 索引，5,185 条纯 JS 断言覆盖 3,424 次发射和 128 条同模态覆盖路径，均通过（462d0572016560c121da8f3466888f0eb0867caf；复算源 f3eb5dbb0c1471fa9ee44014e09498696d7458fd）。这仍是索引代数/源差分检查，不能替代将来的真实 F32/完整字节等价门。
## 9. 一个可证明合法的 fine64 物理 law，但不能静默替换旧 law

附带核心同时实现一个有限整数分配器，供将来独立版本的物理 controller 使用。它不是把 continuous surrogate 当成实际抽样。设合法动作数为 k，p 在这些动作上严格为正且总和为 1，N=2^60。对 Np 作原来的 Hamilton rounding，得到整数 w，总和为 N。定义

q_a=(1+(16−k)p_a)/16，
a_a=N+(16−k)w_a（合法动作），非法动作 a_a=0。

全部 a_a 之和为 16N=2^64，每个合法动作至少 N。用一个真正均匀的 uint64，在 [0,2^64) 上按这些精确整数前缀长度选 action，就恰好实现 a_a/2^64，不需要 F64 cumulative sum，也没有 modulo bias。四个外部随机字的独立性是调用者的责任；一个给定回放字序列不证明分布正确。

误差界可以直接证明。令 r_i 为 Np 的小数部分，m=Σr_i 是整数。给最大的 m 个 r_i 加 1 时，latent TV 的正误差和为

m−Σ_top-m r_i ≤ m−m²/k ≤ floor(k²/4)/k。

所以

TV(q,fine64) ≤ (16−k)floor(k²/4)/(16kN)。

k=5 时恢复原精确界 33/(40N)，k=1 时误差为零。该构造支持通用合法菜单，但原三-law assessment 的 continuous/fine 分支只接受五动作全合法；不能因为新分配器支持 k<5，就假称旧 evaluator 的 unsupported 分支已通过。

对当前固定两层公共图，还可以把 law 误差推到真正 NDU 的误差。必须先确认条件归一化：同 root-public class 的 root actor 一致；同 continuation-public key 含有相同 first action；这些分组的 root action 概率因子从其条件概率中精确相消。剩余 context/innovation multiplicities 固定，别名节点的 child actor 一致。因此每个实际 local conditional law 的 TV 确实≤ε，而不只是全树未归一化叶质量的 TV≤ε。

在这些条件及终端 [0,1] 域下，旧 local map 的 terminal L∞ 常数为 8/9，law-TV 常数可取 14/9。外层 STOP 坐标不变，因此两层精确 NDU 差满足

|V_continuous−V_fine64| ≤ (14/9)(1+8/9)ε = (238/81)ε。

代入 ε=33/(40N)，得到 1309/(540N)，约 2.10e−18。这里界的是理想精确隐式值；报告的 80-bit enclosures 自己仍须完整计算，不能忽略各端点的数值证书。此界也不能用于 policy/partition 随 θ 改变却没有重新核验的图，不能把一个边缘 TV 直接拿来替代所有条件 TV。

这解决的是“细 law 能否精确成为物理执行”的接口问题。它不证明 fine64 比原 Hamilton16 的 NDU 或任务质量更好。N8 默认执行仍是原 Hamilton16；如果启用 fine64，输出协议和比较臂都必须明示新 physical law，并重验原 κ、完整收益、资源和独立回放。

## 10. 最小有限下一轮：先补真实控制，再冻结新 benchmark

以下顺序能推进实现，又不要求先制造一个有利结果。

| 阶段 | 冻结输入与动作 | 真实通过条件 | 不会由该阶段证明的事 |
| --- | --- | --- | --- |
| N7 完整接收 | 当前 θ7、原 cold 原件、warm 全部大二进制 | ROOT 接收/比对同一原身份原件 | 不把本报告的 JSON 算术当成大媒体接收 |
| N8a 原路径实现 | 上述两源码、原 model/tree/codec、同 θ7；外部固定回放字 | compile-only 后，selected path 的实际 actor/head/raw bytes 对完整树一致；操作账本与实际设备观测 | 不先称速度收益或 raw encoder 完整训练 |
| N8b 旧目标动态可实现性 | 四个固定目标 J/A/B/R 加当前 zero；全部从 θ7 出发 | 每目标一次≤64-iteration shared SLSQP；真实 F32 policy words；96 κ、三-law fee、原 θ0 球及完整 generator 守恒 | solver 失败不等于该控制不可实现；成功也不等于 NDU 优势 |
| N8c 独立 cold | warm 已明确选择的不同 endpoint，不重选目标或步长 | 逐字重建 checkpoint、完整树、assessment、law、路径原件 | 无新优化、无自动 adoption |
| N8d 新任务/资源规范 | 先冻结 U、物理 C/B、时间偏好版本、可行动作和原 κ 回归 | 同一可实现 family、数据及训练/推理预算下比较全部 mean maximizers 与 NDU | 不可事后去掉强 mean target 或改 fee |
| 后续部署研究 | 新输入分布、真实 raw encoders、只依赖输入/已生成反馈的 policy | held-out generalization、codec/utility 校准、真实资源测量及完成性 | train8 的优点不会自动外推 |

N8b 的 SLSQP 只拟合四个事先固定的 count-event 目标，而不按效用调权或扫描 λ。每个目标最多 2048 次解析 chart evaluation；没有 restart、软阈值 fallback 或事后 margin 放宽。对同一 candidate 的 mean、NDU、resource 必须同时评估；若选择器产生相同 endpoint，去重 full-tree 原生复算，但保留所有原 target 的成功/失败记录。训练阶段所有 solver、72-node actor probes 和完整全树验证成本均计入；selected-path inference 的成本另行报告。

最终 native wrapper 已完成并通过完整独立源码审阅。ROOT 已用完整冻结 PROCESS.request 启动原作业 1a29bd361a0-d253-791f；四个目标在原 warm 900 CPU / 1200 wall 预算内运行，publication 为 930/1260、H 为 1270 秒，失败前缀与所有目标标签保留。SLSQP iteration cap 不替代整个 H cgroup 的资源记账；Runtime 显式读取量还须加上 bootstrap 的保守 16,786,219 字节。最终成本若 H 不暴露则保留 null。冷重放须在得到真实 warm 结果后独立构造和执行；不能提前声明成功。

### 一个具体、可预注册的新目标版本

为了先分离“风险偏好”与旧未校准时长衰减，最小新 benchmark 可以明确命名为 task-quality / physical-work constrained recursion：

- 同一 task 的收益仍用真实 codec 的 J，φ_task=Q32(J)/2^32；原 φ_net=Q32(J−fee)/2^32 继续原样记录，两个标签不可混用。
- 第一阶段成本用源形状可精确计数的实际 selected-path linear MAC 以及累计 media bytes；共同上限取预先承认的同 θ7 incumbent 的期望值。若目标是 latency/energy，须先有同平台实测并固定换算，不能直接把 MAC 称为秒。
- mean arm 最大化 E[φ_task]。风险 arm 先用已有 constant-preserving profile R(X)=E[X]−Var(X)/4 的同一公共图递归；另把原 implicit-cubic profile 作明确命名的时间/非线性衰减对照。这样不凭空改一个 coefficient 追求有利结果，也不会把该新目标叫成旧 N7 NDU。
- 原 96 κ、原 θ0 半径、完整 completion/domain、当前旧 fee 上界继续作为回归要求。新资源条件额外施加到每个候选，而不是以“平均更便宜”豁免某些 modality 的质量。
- 控制 proposal family 在运行前冻结；推荐以完整 441 个 counterfactual event family 作有限候选设计的描述性参照，并将所有实际实现失败的强 mean 和 resource 目标保留。当前四目标 source-only 内核检验的是旧任务可实现性；若新 objective 的强目标不在这四个中，必须先独立版本化新候选菜单，不能用旧四个弱对照宣称完整新问题最优。

上述版本是一个研究设计，不是已经执行或已经得到偏好分离的结果。按当前旧净收益、旧时长偏好及全部已审有限前沿，结论仍是未见最优 NDU/mean 分离。新的任务规范可能仍给同一最优选择；该负结果同样要保留。

### 资源状态与 Bellman 的额外前提

真实多步 portfolio 管理还需要明确资源如何随动作演化。用 C_t(s,a) 表示实际动作成本、b 为可用预算，可以在完整状态 (h,c,remaining,b,completion) 上定义合法动作。若约束是每条路径都不超预算，则 b'=b−C_t 给出直接的动态可行域；若只是 E[C]≤B，预算在不同分支间的分配本身必须被控制或以明确的约束/对偶处理，不能把全局期望约束自动当作各节点独立可行。

即便自由 table 的有限 Bellman 递归可求最优，原 shared θ 仍把不同节点耦合在一起，且 actor 目前不接收一般 b。没有证明其可实现性或相应预算状态扩展前，Bellman oracle 只能给放松上界，不能代替网络自身的全局 optimality。更不能从这个两阶段有限原件，跳到任意文本/音频/图像/视频的连续时间 Merton/HJB 全局解。

## 11. 交付边界与下一次结果的判读

本次完成的是：实际 N7 JSON 的精确重构、理想 refinement 的 STOP 支配上界、441 表与完整预算前沿的负结果、NDU 概率偏导/单位及时间缩放分析、两个不接目标的动态执行/可实现性源码内核，以及有限 exact-JS functional checks。

数学报告编写阶段尚无 shared-policy F32 candidate 或新 native 结果。后续 v3 已通过实际 bootstrap 的 26 次 syntax-only compile 并启动 N8 warm；候选结果、完整路径等价、cold、真实硬件成本仍按原作业证据逐项验收。未见输入泛化、raw encoder 端到端训练、动态预算输入和全参数全局最优继续开放。所有 N7 成功与旧 N3/N5 失败保持各自原定义。

结果报告应该优先回答四个可证问题：实际 shared θ 是否实现目标 law；是否仍过全部原 κ 和新明确资源门；完整 common pool 的两个最优选择是否真的不同；这种不同是否超出原量化/区间误差并有独立 cold 证据。单独的候选偏好反转、一个新的 fee 常数、一个 solver success，或者一个更复杂的推导，都不能替代这四项实际结果。


## ROOT v3 修订与执行身份

数学计算、原概率定义、原质量下限和旧失败均保留。最终 path 源为 ffe32fa413693cd58a51a855a6b2ca196ca908fe，runner 为 1c147b8f767c7535b8a5eb64a1b8d9e67cc4e359；完整 PROCESS 为 d3de3e34a1dec7fe3c2dabd8e4f91ced0063d4a4。最终独立 peer 522818981f34a390b4aeda3ab6f07ce7018f4ed4 明确撤回旧 v2 的外层禁止，并核对完整 bundle/argv/原参数和预算。ROOT 的 81 项实际载体检查与启动记录分别见 ../v3/ROOT_PRELAUNCH.json 和 ../v3/PROVIDER_LAUNCH.json。历史 v2 原文保留在 ../math_v2_history，以免将后来修正伪装成原来就正确。
