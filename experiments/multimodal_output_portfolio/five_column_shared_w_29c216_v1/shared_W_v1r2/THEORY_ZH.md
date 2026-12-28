# 共享投影 W 的一个真实候选与完整新端点验收

本包状态为 **source-only**。作者没有运行列合并、Torch、候选更新、模型、codec、native、区间或目标评分。本包不修改 same-point V1R1、原 F/R 或 GC 原件。

## 1. 要闭合的具体问题

现有 same-point 源把两个新 F 的 4×768 单位向量送入一个真实 N2 GC 图，生成每行 Stop 加八个实际 child；真实输出先做 18 bundles / 72 payload 完整封存，再读三份早已曝光的开发目标导出，求同图 J、H_T、H_I、H_A、H_V。原反向一次消费图并给十个同点 embedding cotangent。两行、五列分别做 R，合计十个真实共享投影 VJP。

本包补两个此前没有完整 actual outer 的出口：

1. `project` 在绝对资源期限内读回十 R、逐列合并，提出一个新的共享 W，复用原完整固定 tower H/mask 重算八个 Linear 与八个 pool，发**新 profile 的新 value tickets**。
2. `trial` 在独立无 Torch 进程中，从两个新 tickets 重新初始化完整 GC 状态，重新生成并硬评分整个 N2 图，比较同一定义的五个完整端点值。不会把旧根动作表、旧 child、旧 native handle、旧 payoff 或旧 F ticket 改名当作新结果。

## 2. 缓存可复用的精确条件

指定参数是原 `language_model.embedding_projection.weight`。固定 Transformers 实现的 `EmbeddingGemma2TextModel.forward` 在全部 fixed layers 与末层 norm 之后，仅调用一次无 bias 的末层 Linear。其他 vision/audio 模块中名称相似的 projection 不属于本次参数块。

对固定观测行 i、模态 m、token t，令原完整保存值为 h_imt、mask a_imt。若其余 tower/processor/tokenization、mask、输入和状态均固定，且所选 W 没有其他使用位置，则

\[
o_{imt}(W)=W h_{imt},\quad
n_{im}=\sum_t a_{imt}>0,\quad
q_{im}(W)=\frac1{n_{im}}\sum_t a_{imt}o_{imt}(W),\quad
u_{im}(W)=q_{im}(W)/\|q_{im}(W)\|_2.
\]

这是实数表达式上的同函数替换，前提包括 h 对 W 独立；仅有 `requires_grad=False` 本身不能证明独立。独立性还依赖固定实际模型源码、唯一被选参数位置和原 hook/完整 F 来源。

实际代码保持**逐 token `F.linear`，随后原顺序的 mask 乘法、sum/count、vector_norm、normalize**。不把实数恒等的“先平均 h 再乘 W”替代为另一条 F32 计算图。原 H、mask、完整 hidden、五个 pool 字段均来自原完整 typed F，且两行原 W 字节严格相同。新结果只要求自身有限、count 正、norm 大于 1e-12，不要求新结果等于旧结果。

缓存身份与新计算身份分开：原 F 的 model revision、source、packet、观测哈希、journal、全部 tensor words 作为来源；新票据记录新包 MF、新 run identity、候选 W pin、原 ticket、每模态完整新返回 ACK。它的 schema 为 `ndu.cached-shared-W.value-ticket.v1`，原 `ep_boundary.validate_ticket` 不会把它当成原 fresh-F。原 F/R admission 不被修改。

这只节省这两个已计算输入上的重复 tower 运算。新输入仍需真实 tower；本包没有证明一般线上 encoder 的计算量下降。旧 F/R 的既有计算和读取成本不能从总训练账中消失。

## 3. 同点五列如何合成一个共享 W 梯度

在实数可微分支及 \(\|q\|>10^{-12}\) 下，对任一标量 k 的 embedding cotangent \(\bar u_{im}^{(k)}\)，

\[
\bar q_{im}^{(k)}=
\frac{I-u_{im}u_{im}^{\mathsf T}}{\|q_{im}\|_2}\bar u_{im}^{(k)},\qquad
\bar W^{(k)}=\sum_{i=0}^1\sum_{m,t}
\frac{a_{imt}}{n_{im}}\bar q_{im}^{(k)}h_{imt}^{\mathsf T}.
\]

原 NDU context posterior 已经乘入各 row seed；合并两个 R 时**不再除以 2**。`eg_replay_sum.aggregate_column` 原字复用：每列核两份真正 R 的完整 journal、typed return、原 F/seed 同点身份，然后 F32 partial 精确提升到 F64，再按 row0+row1 求和。五列均必须来自同一 point 和同一共享 W。

实数公式不等于整个 IEEE 程序的导数。实际链有 F64 NDU seed→F32 的明确舍入、真实 Torch VJP、F32 partial→F64 精确提升及 F64 加法。现无统一 roundoff/Jacobian 区间，本包不补造这些界。

尤其原 same-point terminal 是 `actual-hard-words-held-fixed-for-conditional-adjoint`。hard argmax、round、codec、编辑距离或其他硬质量对改变输出的依赖没有被求导。五列仅是给定当前硬终端词的条件伴随：它包括 actor/value 共享参数路径、事件概率、原 C0/CE 及固定 ψ 映射的状态路径，不能称 changing-generator hard objective 的完整梯度。跨 clipping/停止/支持边界也不能直接套光滑链式法则。

本步仅训练已有最后共享投影 W；其他 encoder towers、原 23 块、kernel、旧 11 块 generator/controller 都固定。它既不是 foundation encoder 全参数训练，也不把 encoder embedding bar 当成缺失 tower 参数梯度。

## 4. 预声明的一个候选，非 Pareto 最优宣称

为使下一次真实闭环最小而确定，固定

\[
c_k=\max(1,\|g_k\|_\infty),\quad
d_0=\tfrac15\sum_{k=0}^4g_k/c_k,\quad
d=d_0/\max(1,\|d_0\|_\infty),\quad
W'=\operatorname{F32}(\operatorname{F64}(W)+d/16).
\]

上式 1/5 是五目标**提案算法**的固定平均，不是重复 context 平均，不改变原 J/H 的定义。代码固定五列顺序，不试不同权重、步长、方向或条件子集。完整梯度列、所有归一项/累加、direction、F64 trial、实际 F32 W、实际词差和五列点积均保全。

该 blend 不保证五个条件点积都非负。最简单反例是两个非零梯度互为负数，其和为零；一般五列还可能冲突。代码仅记录方向与真实 word-delta 点积，不据评价挑选混合，也不把它们当成硬质量证明。若 F32 后完全未改变 W，明确 `NO_WORD_CHANGE`，不再启动新投影或 NDU trial；非有限返回保存后拒绝。候选没有使用旧 11 块的 ±4 参数盒，因为那个盒不是共享投影 W 的合同。

这里选择简单提案是一次有限工程闭环，非最优算法结论。后来若采用精确小 Gram QP、约束下降方向或训练选定的其他提案，必须另冻 source/profile。只要实际完整端点被独立核定，有限端点接受本身不要求提案已有全域曲率证明。

## 5. 为什么必须重新生成完整 NDU 图

W 变动改变单位 embedding，继而改变实际 input fusion 和 direct initial-state 两路、400 state、head/readout、raw/output、16 tick child、event law、routing critic 和 ψ 输入。即使偏好头参数固定，ρ、κ、A 的**值**仍可因状态改变。本包固定的是原偏好映射及 η=4，不把固定权重误称所有节点偏好数值固定。

V34 的逐节点改进归纳要求相同状态/law/偏好/费用/公共单调域，并在所有被改变节点用旧 children 比较。W 更新不满足这种“仅改固定图 policy”的假设。它也不是自由 π LP 的可实现性放宽：新共享 W 通过真实同一个 actor/generator 重新计算，任何输出配置都必须由这一个参数矩阵实现。

所以 trial 不用局部动作表作接受。它从两个新 tickets 分别调用原 `gc_forward.generate_row`，每行真实 common parent、八个16tick child、active raw/output carry、实际预算和原 fee，形成新的两个根与十六 child。随后原 `gh_codec.emit_and_seal` 在新的 normal 中消费其第一个 `before` gate，生成 18 bundles / 72 payload 并做完整 typed/byte readback。`before` 是旧 helper 的合法序号，报告明确这是新单 trial，绝不称旧两端点 GH 实验已完成。

只有此新 seal 成功后，`Targets.release` 才读取已曝光的三原导出，再由原 `exact_reward` 求十八个真实四质量及 mean/min joint。没有新的七视频目标、heldout 或额外目标搜索。

## 6. 价值语义与接受条件

trial 原字调用 GC scalar graph：

- J：原 raw-log action/context CE，原 native C0，terminal/current/dynamic/critic 费用仍在原位置，各一次。
- 四 H：同实际事件/行动/context 的 normalized CE，终端是对应模态的真实 gross hard quality，无现金项放进 H。

原 raw J 与数字消费者的 normalized J 不相同，不能互换。新旧 node 的 source/target law/owner/fee 定义逐项绑定；原 fee 行完整 Fraction 比较相等。新 ρ/κ/A、event/routing、children 均由新状态重新求值。

本版选择的可执行接受语义是**已实现五个有限 F64 标量词**：把每个实际保留词精确解释为一个有理数，要求

\[
J_{\rm trial}^{\rm word}>J_0^{\rm word},\qquad
H_{m,\rm trial}^{\rm word}\ge H_{m,0}^{\rm word}\quad(m=T,I,A,V).
\]

差值用 Fraction 精确表示原 F64 词，不先做有舍入的相减再判号。此处零错误是**词比较**，不是原 C0/libm/完整数值图对实数 utility 的零误差。若以后需要实数严格保证，必须对同一 raw-log、同费用、同 ψ/node/output words 的全新图建立包含区间，换成 `J_trial.lo>J_0.hi` 与 `H_trial.lo>=H_0.hi`；旧另一语义的 interval PASS 不自动适用。

四个下限是本新研究明确选定的规范，不是 NDU 公理。若 ν 校准后允许质量换风险/成本，J 升 H 降可能是合法取舍。本研究只是选择保住四个全局 N2 H；它没有承诺每个 context 或每条路径的质量都不降。

只有一次候选，故 current 与 initial 是同一 baseline。多步研究不能把 initial floor 偷换为逐步 current，也不能把源中的两端点比较推广成三端点协议。这里 `ACCEPT_IMPLEMENTED_WORD_ENDPOINT` 仍只是本地研究选择；不覆盖安装权重、不自动部署、不宣称一般化或全局最优。

## 7. 条件伴随与实际接受的逻辑分工

设 P 是任意预声明提案算法，B 是完整 baseline，E 是完整 trial evaluator。若所有实际输入/source/owner/观测/目标/定义身份一致、两个端点都实际完整计算且有限，则上节词门通过直接蕴含本定义的有限样本词不等式。这一命题与 P 的梯度正确性无关。它不蕴含邻域单调、收敛、真实未知分布收益，也不修补硬 codec 导数。

反之，条件点积为正、一次 replay 的 AD 成功、五列归一 blend 非零、某个固定动作表更好，均不足以跳过 E。失败/阴性和原 baseline 保留；不会通过改目标温度、费用、候选次数或隐藏样本来制造接受。

## 8. 来源和尚未实际具备的输入

源码绑定 same-point MF `58b6b8de…`、Desktop V4 MF `026960b9…` 及其完整继承闭包。必须等待两个真实 F、同一次真实 NDU point、十个真实 R、完整 normal/archive/typed 来源的独立 root admission。作者此刻没有把未来输入填成 PASS。

原 provider 的 `unit_config` 只接受 forward/replay；新 cached projection 不能借它的 key/profile 冒充 F。本包使用独立 normal、自己的 source/key/资源合同，重核同一准备环境完整 inventory/39 packages/11 实现源。当前 cached 运算不加载模型资产；原资产与 H 的来源由实际 F 原件绑定。任何未来安装 W 到实体模型，还需 root 核相同原 tower/processor 资产，不在本步骤中自动完成。
