# 原生 κ 状态机制：源码、证明边界与执行前需封定的细节

**本文件仅是源代码阅读和数学推导；未执行新数值工作。**
它不修改原 HCSN 资格、原两维 R 实验、K20、两个 40 格读出实验或云 UNKNOWN。
基线源码为 `edcc499b0408c690723ea22764d45ad739c1b6dd`；
`SOURCE_AUDIT.json` 按实际 Git bytes 绑定下列文件。

## 1. 目前真正的状态转移及未覆盖部分

`feedback_plane/matrix_step.py` 的 HCSN drive 为

\[
 u=30\tanh((Ux+b+R\,o(p))/30),\qquad o(p)=p\,\mathrm{features}.
\]

H active state 有 26 个 bin，后接物理 refractory 队列；两原 mesh 的队列长度
分别为 2、4。每 population 的各轨状态是概率质量，不是 28 维任意向量。
`structural_migration/stream.py` 的 actual/matched 两轨分别真实运行；matched
只清零载荷通道，最终相减后的 effective state 可以带符号，不能对它套概率单纯形界。
ordinary linear 只有一轨，其 28 个 response state 与 H 的概率 bin 语义不同。

H 单步先取当前 release，以 half Euler predictor 计算中点 drive，再以正系数
cubic propagation 推进 active mass，将新事件放入 refractory 尾部并平移旧队列。
`positive_taylor.admission` 从整个 u∈[−30,30] 的 rate bound 确定子步数；
实际出现负 stay 时拒绝，不 clipping/renormalize。

当前状态 owner 还持有：两维 R self/cross eligibility、slow value/total/duration、
previous marker/age、原 memory 与 prediction 头、feature/geometry/physics/clock
常量及完整 input-history/coordinates。`EventContinuationBackend` 是 one-shot、
失败 sticky 的研究后端，并检查输入前缀、physical clock 和完整 state。
它仍不提供 native CURRENT/ModelUpdate 权限。

**原件层级纠正：** structural/event 的八 context 不含 tanh，但更早
`cold_dynamics/PROTOCOL.md` 明确十二 context；`prepare.new_context` 与
`cold_dynamics/engine.py` 已支持 backend=`tanh` 的完整快/慢/eligibility 状态。
已由 `COLD_RECOVERY_RESULTS.zh-CN.md` 的唯一只读任务核完整原 tar SHA 和四个
tanh member 的元数据，并核全部 78 个源 pins；不能因八 context 入口未带它
而重复 prefix forward。本次未解码 NPZ，实际载入时仍需全数组、输入前缀与
参数资格核验；若原件不匹配，停止并另报缺口。

历史 `feedback_learning/FINDINGS.zh-CN.md` 已记录 24 次真实 R 更新；
`feedback_confirmation/FINDINGS.zh-CN.md` 保留其新实例实用失败与 H 更高成本。
因此下一阶段须改变**尚未学习的内在 rate/time-constant**，不能将同一 R 学习换名。
最近 common-step 的全部更新则只改 B/A/C；完整原生状态和 kernel 没有改变。

## 2. 新参数和不变的物理坐标

冻结 θ∈[−log(1.25),log(1.25)]，κ=exp θ。

\[
 q^{\uparrow}_{\theta}(u)=\kappa q^{\uparrow}_0(u),\qquad
 q^{\downarrow}_{\theta}(u)=\kappa q^{\downarrow}_0(u).
\]

H 的 drift/diffusion 速率同时改变；其稳态 rate ratio 未因公共比例而改变，但
输入驱动的瞬态和 feedback 会改变。refractory 仍为 50 ms、输入 frame 仍为 25 ms，
所以这不是把物理时间或所有系统时间常数统一重命名。

ordinary linear/tanh 用同一 κ：

\[
 a_{1/2}(\theta)=1-e^{-h\kappa/(2\tau)},\qquad
 a_1(\theta)=1-e^{-h\kappa/\tau},\qquad
 \tau=\operatorname{geomspace}(0.05,2,28).
\]

R、输入/偏置、tanh gain/threshold、H geometry 和 reset 分布不变。
各后端都只有一个 log-rate 参数、相同候选数和监督数据；这不是相同 Jacobian
大小、相同相对任务难度或相同运行时间的声明。

为避免 ceil 子步变化混入 θ 导数，整个域固定

\[
 m_h\ge\lceil h\,1.25\,M\rceil,
 \quad m_{h/2}\ge\lceil h\,1.25\,M/2\rceil,
\]

其中 M 是实际原 geometry/drive-domain rate bound，并保留原 FP64 margin/check。
新 θ=0 可能比旧核多子步；必须同时保存 old-kernel θ=0 和 new-kernel θ=0 sham，
不能把数值积分器更细产生的差异写成 κ 学习收益。
所有旧 source/profile 不改；新 profile 明确包含 rate-domain 和两个固定子步数。

## 3. 能证明什么：概率、输入稳定性和记忆不能混称

对固定 drive 的单个 positive Euler 子步，补上 absorbing-event 坐标后的 P 是
非负列随机矩阵。其 L1 范数为 1；cubic 的正系数形式
`(2I+3P+P³)/6` 同样非负且保质量。release/reset 分布与 queue 平移保持完整概率质量。
因此在精确实数算术、原 reset 归一及 rate admission 条件下，**每条 H 轨**保持
单纯形；这是即使 drive 依赖状态也成立的状态域不变性。

这不证明对两个不同状态有 `||F(p)-F(q)||₁≤||p-q||₁`：两状态会使用不同 rates。
固定 drive 的 stochastic contraction 不能直接用于闭合 feedback。
原 memory study 已有完整 feedback 的局部非收缩反例；此新参数也不删除该反例。
若要证明输入到状态增量界，须给出包含 drive Jacobian、完整 queue 和所有
population feedback 的真实导数上界及外部输入项。未得到这样的界时只报告实际
局部导数和有限扰动，不称 incremental stability、echo-state property 或 fading memory。

ordinary linear 则已有独立的 proposal infinity gain 检查 `q≤0.875`。
写原 proposal 为 `Mz+c(x)`，`||M||∞≤q`。对同输入的两状态，令 half/full
diagonal α 的最小值为 a、b，均在 (0,1)，可得

\[
 \|\delta z_{1/2}\|_\infty\le c_{1/2}\|\delta z\|_\infty,
 \quad c_{1/2}=1-a(1-q),
\]
\[
 \|\delta z_1\|_\infty\le[1-b(1-qc_{1/2})]\|\delta z\|_\infty.
\]

方括号严格小于 1；不同输入还须加实际 input-map 增益项。这是条件性的实数范数界，
不自动成为 FP64 证书。固定 κ 不改变 M，所以同一个原 q 上界仍适用。
tanh proposal 虽有 tanh 的 1-Lipschitz 性，但其实际 R 没有 ordinary linear
的固定归一化，不能冒用 q≤0.875；可证明初始 [-1,1] 域在 convex interpolation
下保持，收缩仍需实际完整增益条件。三种结论在报告中分栏。

## 4. 真实 κ eligibility 与参数切换

新方向必须对**实际新离散映射**求导，不将连续 ODE 的导数当成离散核导数。
H 的 rate derivative 在现有 `rate_tangent` 结果上为

\[
 \partial_\theta q_\theta
 =q_\theta+\kappa\,q'_0(u)\,\partial_\theta u,
 \quad \partial_\theta u=(1-(u/30)^2)\,R\,o(E_\theta).
\]

release、half predictor、中点 drive、cubic 每一实际 stage 和 queue 都要随同传播。
ordinary 的 alpha derivative 为
`(h κ/τ) exp(−h κ/τ)`，half 用 h/2；同时包含 proposal 对 state 的导数。
每个原 R eligibility 继续按新 rates/α 演化，不能保留旧导数值却标为当前。

切点 `t*=40×25 ms` 的 carried state 固定，因此新 `Eθ(t*)=0` 是明确的
条件导数定义；它**不**表示 κ 从 episode 开始就已改变。原 R eligibility 原值
继续 carry。若后续再次改变 κ，必须另立更新 epoch/导数语义；本阶段不做第二次更新。

新 capsule 必须写出原 state bytes、原 source/parameter/history manifest、当前完整
θ/κ/substeps/α、旧与新静态 stamp、三轴的 typed eligibility/epoch、coordinates
及完整 226-head 的新 schema。不得把完整 state 压成 Q24 或把 226×4 头塞进旧
`head.weights=(26,4)`。旧 compatibility checker 应拒绝新 profile。

实际 update 只允许从旧 complete checkpoint 产生新 complete checkpoint：
输入前缀、physical tick、fast/slow/queue 和原 eligibility 的切点 bytes 必须完全相等；
参数 stamp 的变化必须精确落在声明的 kinetics/derived-clock/new-profile 字段。
随后至少一项 fast/queue 真实数值应按参数变化而改变，若未改变应如实判机制未激活。
慢 owner 在同 mesh/同输入下的更新算术不改，故其 θ 配对轨应逐 bit 相同；
不同 mesh 的浮点累计不承诺逐 bit 一致。

## 5. full readout 的用途、样本量和正则

选择 226×4 是为了移除这条 state 试验中未经证明最优的共享 rank3 限制。
它是新的诊断 profile，不是把旧 188 存储系数实验升级成收益。
226=8×28 对齐 fast+2 slow；H fine queue 仅在**读出**时按固定物理 bin 汇总，
完整 native state 仍保存全部队列。tanh 保留 actual/matched 双轨，linear 单轨。

原每个 stream 的 target shape=(64,4,4)：1,024 个唯一 scalar 位置；两个 stream
目标 bytes 不同，共 2,048。两 mesh 广播后每配置为 512×4=2,048 方程，不能当成
2,048 独立标签。每个 stream 仅四个成员，时间行相关；新模型 seed/后端不增加独立 N。

原 `supervised_basis_v1/basis_math.provisional` 已用 TRAIN RMS 和
`sqrt(1e−4)*I`，其 λ 是 **1e−4 normal-equation 系数**，不是行幅度 1e−4。
本机制沿用 λ=1e−4、mesh=10，零中心化、零网格搜索；尺度由旧 θ=0 的同一 TRAIN
确定并对 old/sham/κ± 全固定。tanh 也只从对应 TRAIN 算尺度。各后端使用同一规则，
不声称该规则赋予不同特征相同的函数先验。

每配置 old/new-sham θ=0 用相同增广目标、尺度、目标 bytes 与拟合算法；κ± 使用
new-sham 原头，不重拟。旧 full-head 若与完整输入/尺度/算法 recipe 逐 bit 相同则
复用原件；其成本仍在旧账中。24 个零更新头的保守新拟合上限是 24。
原先 16 次估计假设 H/linear 的 8 个 full-head 与本 recipe 完全同一，现明确
该身份仍须实证；在全数组/尺度/样本顺序/核/正则逐项证同前，不预记缓存命中。
tanh old/sham 若 identity 相同也可复用，不能只因 MSE 相近而认定相同。

正则增广 `A=[X/sqrt(512); sqrt(λ)I; sqrt(10/256)ΔX]` 的
`AᵀA≽λI` 在实数算术下成立，避免精确线性欠定；这不增加数据 rank。
必须报告：未增广 X 的完整奇异谱和固定 rcond rank、增广谱/condition、原
lstsq 返回、stationarity、特征尺度 min/max、规范/物理 head 范数以及每 view 风险。
近满秩、良好 TRAIN 拟合均不解释为泛化；4 个成员和所有搜索/标签访问必须醒目标注。

## 6. 固定有限候选及资格分层

本参数网格只有 κ∈{0.8,1.25}；不借用旧 common 方向，不用已揭晓 future 定 κ。
新核 θ=0 的 head 一旦封存，两个候选都从完全相同的 cut state 真正推进到 TRAIN end。
必须同时有 J 严格下降、四个 view×family 风险不增、mesh 项不增，比较原/新零
更新条件的规定基准。新头的尺度完全共享，regularizer 是同一坐标目标。
两个候选均完成/留存后才择 J 最小者，固定 κ 较小者为完全平局规则；无通过则 HOLD。
不能用 raw slope、概率合法或 theta 非零替代这些门。

机械资格先于标签拟合：旧 source replay、rate-domain/checks、固定 ε 的 forward
tangent 核对、完整 mid-prefix checkpoint 的 fresh-process readback。各处用原完整
数组对照；实际 source/hash/clock/shape 不符停止并留 partial，不更换输入、κ 或身份。
精确 eps/误差门、prefix replay 次数、所有 context/step/kernel/head/label/byte 上限，
必须在下一源码审阶段逐条推导并随源码 packet 固定；这里不冒充已冻结的执行请求。

TRAIN 的两个 mesh 只能得到这两个离散映射的一致性证据，不能证明任意 Δt。
若以后验证收敛阶，第三 mesh 须从原共同初态和完整 prefix 建立其真实更细 queue，
不能将粗 queue 分摊复制成未观测细状态；输入不连续点与 refractory clock 必须对齐。
固定 drive polynomial 的阶也不直接等于带反馈、delay 和事件切换的完整方法阶。

保持与泛化独立留待下一预封阶段：延迟、未标记干扰、query 不写、旧预测任务、
完整 cold 再用及新的任务族；新 continuation 必须先封候选/终态/规则后生成。
没有新 future 的这个阶段即使全部通过，也仅关闭原生 κ 状态更新的所列 DEV 接缝。

## 7. 对既有 40 格负面证据的直接含义

原 common 方向六个 raw slope 均负，但 ordinary 20 格中 19 格实际 J 增加。
其 J slope 约为 3.16e−10–1.37e−7，而 H 约为 4.08e−4–5.65e−4；
`R(α)=J(α)−J(0)−α s` 在已测 ordinary 格中足以淹没一阶预测。
R 同时含非线性/retraction、近似 head/gradient 和浮点误差，不是认证的二阶导数。
最后一个 ordinary 的最小 α 虽 J 下降，L0/L1/mesh 仍上升。

这足以拒绝那些实际有限步，不能证明 ordinary 已是 Pareto 最优或不存在更小可行步。
本阶段不继续缩 α；改为独立改变真正的 state operator，并保留强 ordinary 对照。
任何新 TRAIN 下降仍要与绝对质量、完整 CPU/wall/标签/搜索成本并列；当前 H 首对
L 仍为 ordinary 的 1.580021 倍，不能用 H4/4 与 O0/4 的选中率掩盖。

## 8. 尚未关闭的工程与科学门

- 原 tanh cold 元件已完成完整 tar/JSON/source 身份恢复，数组实际解码仍待冻结执行；新 profile 的三轴 eligibility、κ/子步/clock 身份、226-head schema：尚未完成。
- 同参数 true cold continuation 与切点 state carry：新 profile 未测；旧 profile 证据仍保留。
- 含 feedback 的 H 全局 incremental stability、任意 Δt 一致性：未证明。
- 原预测任务保持、长间隔 memory 行为、未见任务效益：新 κ profile 未测。
- 当前 Memory/Dataset/ModelUpdate/Artifact owner 正向 native admission：该研究胶囊仍 UNANCHORED。
- 完整器官 B 的同信息同预算绝对收益与 D/E 结构/递归改善：没有由本计划关闭。

执行仍优先原 heptaruntime 云资源的真实可用性；原 Colab allocation UNKNOWN 和
Kaggle 403 没有变成可重复提交许可。获准的唯一 ROG 回退需保存完整 source/request/
actual receipt、资源限制和成本，历史 UNKNOWN 消耗不并为零。
