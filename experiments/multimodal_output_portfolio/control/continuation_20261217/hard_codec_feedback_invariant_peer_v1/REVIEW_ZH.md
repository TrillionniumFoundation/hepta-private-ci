# 严格 codec 界与反馈不变 head 方向：独立静态审阅

作者：/root/torch_finalize_v3。被审理论作者：/root/ndu_phase2_v3。

## 结论与范围

对作者最终 DEL 3d093a3df337b03878d759656d9622791df4b2d7 的七件完整静态闭包及下列实际实现的对应段落，未发现阻止继续制定有限后继协议的代数错误。量化器单调包围、整数 SSE 预算、Hamilton 严格/tie 条件、音频反馈整数和不变量，以及冻结 flow 后的物理路由归纳，都有成立的明确条件。

这支持一个有意义的受限候选族，尚不证明当前 96 个原 κ 同时可行。最重要的缺口仍是：同一组实际 F32 head 参数，是否能在原 θ0 半径内，同时实现改善所需的输出事件并保留其余全部约束。理想仿射零空间、formal VJP 或历史 residual 都不能替代这一事实。

本审阅仅静态读取源码、原文身份与纸面推导。没有运行模型、codec、VJP/JVP、Gram、LP、科学或接收器；没有 H、本地进程、Python import/AST、项目测试、工作树或 ref 操作。F55 的作者工作和 P 的独立 peer 属于另一个交付，不计入本报告。

## 1. 精确读集与来源

| 编号 | 对象及不可变 Git blob | 本次语义阅读范围 |
|---|---|---|
| P1 | 严格质量界 c5870540a4a5c5c1c42f24c1f0a8646bd0771590 | 全 163 行 |
| P2 | 反馈不变方法 b932d4aad1df86a298e56cbce7fa8b43f451615d | 全 124 行 |
| S1 | codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97 | 全文，292 个内容行及末空行 |
| S2 | model 281650ab9c84f747bf87d44b771c5837e12ae51b | 1–180 |
| S3 | tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f | 15–66、364–474 |
| S4 | assessment 496220f29ebef58f818ae9a0331ce38c8f664295 | 1–300 |
| S5 | CPython bltinmodule.c 84fbc33a48ca61043f111f62946dea956b22c616 | 2492–2685；官方 v3.12.3 path/tag 绑定 |
| S6 | fixed_cell_quality 0b31bf90c0f0883671fee530d47bacb8834d662a | 全 83 行 |
| S7 | primal32_adjoint64 6072b1074c5e68543b494dda9a62709d829f7ca4 | 全 335 行 |
| S8 | joint_ndu_bundle 629c309072f0d4a79d86c4131af92b53462667b6 | 1–75、251–375、387–544、611–660 |
| P3 | 量化单元/成本 638b3371a73790e3b69ac4ebe6f47aa3b98e5b40 | 全 77 行 |
| P4 | 证据/限定更新 37d7480037150136fe47d5bbd7e6c7bba0e15167 | 全文 |

作者的 SOURCE_MAP、README、SCOPE 及 DEL 均全文读，原七件 bytes/SHA/Git 全相等。除 S5 属于官方 python/cpython，其余对象位于 TrillionniumFoundation/hepta-private-ci。完整字节均已读取并按 bytes/SHA256/Git blob 再核身份。完整 blob 身份不被写成所有未列段落的语义审阅。

S5 的版本来源是官方 [v3.12.3/Python/bltinmodule.c](https://github.com/python/cpython/blob/v3.12.3/Python/bltinmodule.c)。本结论使用该版具体浮点分支，不依赖“Python 求和更准确”的概述，也不外推其它解释器或任意编译浮点模式。

## 2. 原科学对象保持准确

S1 的 numeric quality 是 1−E/B，E 为解码整数相对固定目标的平方误差和。image/video 的跨度是 255，audio 是 65535；长度分别为 3072、12288、16000。S4 对每个真实 checkpoint 重新构造三种 law 和全部 73 叶，再计算同一 8 context×3 law×4 modality 的 96 行。P1/P2 没有把 joint min、cubic 或 Q32 终值误当这些线性模态质量。

S2 的 head 每个输出行含 16 个权重及 1 个偏置；numeric 三个 head 共 533120 个参数字。只改这六块的方向比原四保护块之外的 535203 字方向族更窄：额外冻结了 flow 与 policy 共 2083 字。这是从 SHAPES 得到的架构关系，不是新的参数几何运行结果。

原球心仍是 θ0，实际候选仍须经过原 F64 乘加、box、F32 RNE，并对写入后的完整字重新核相对 θ0 的 L2 半径。不能把新的 anchor 当成新球心，也不能用一条 row 的小范数替代全 checkpoint 的总范数。

## 3. 量化、整数质量与 Hamilton 条件

### 3.1 图像/视频的中间舍入不能省略

S1:155–184 显式先在 Python float 中计算 127.5·(v+1)，再整数 ties-even。对真实 F32 v∈[−1,1]，加法误差至多 2^−53；随后处于 [0,255] 的乘法误差至多 2^−46。因此

|RN64(127.5·RN64(v+1))−127.5(v+1)|
≤127.5·2^−53+2^−46
=511·2^−54<2^−45。

v=−2^−149 的纸面阈值例成立：机器先把 1+v 舍为 1，最终整数为 128；理想实数结果略低于 127.5，最近整数为 127。小浮点误差不能据此被忽略。

audio 的 32767×F32 乘积至多 39 位有效整数精度，非零最小指数仍远大于 binary64 下溢范围；在声明的 RN64 语义下该乘积精确。零词按 codec 的整数转换处理。没有把整个 Torch tanh/linear 当成正确舍入函数。

### 3.2 区间下界与整数预算

已证明包含真实 F32 head word 的非空闭包围，经真实单调量化器得到合法整数端点 z−、z+。对固定合法目标 y，

(z_actual−y)^2≤max{(z_lower−y)^2,(z_upper−y)^2}。

各坐标求和得到 P1 的 q 下界。这个最大值是盒上的保守值，未假设共享 head 可同时取各坐标最坏端点。实际实现应对空 F32 交集、非法整数范围和缺失 payload 明确失败。

P1 的增量式 2rδ+δ²、单事件 −(2σr+1)/B 和音频成对事件 2(rj−ri−1)/B 均成立。旧残差的符号及二次项都不能丢弃。

legacy 物理叶的统一分母为 1024：最深路径包含两个 /16 actor 和两个 /2 chance。占用整数 Cp 满足总和 1024，故原 κ 门等价于

Σp Cp Ep ≤ floor(1024 B(1−κ))。

这给出固定媒体与固定 legacy law 的真实必要边界：若坏行所有相关整数输出和 law 完全不变，质量不可能改善。它只排除此子集，不排除原完整神经问题。

### 3.3 Hamilton 的严格与 tie 分支

实际正 F32 raw 词乘 2^149 得正整数 Ui。令 T=ΣUi，原 residual quota 是 11。固定 floor ki 与 winner set W 后：

- 11Ui−kiT≥0；
- (ki+1)T−11Ui≥1；
- winner i 对非 winner j 的余数差为 11(Ui−Uj)−(ki−kj)T；
- i<j 可取等号，i>j 必须至少 1，因为较小 index 赢 tie。

加上完整五动作、各 Ui≥1、W 的基数及 counts 总和，这些条件精确对应原 Hamilton16。整数严格余量 1 不能在实数/F64 中随意改成 0；所有 winner–loser 对及 floor 行必须保留。

P1 对 g·U 的带符号盒最小值正确。对 raw 实数预测 w~，只有已经成立的 |w−w~|≤ε 才能代入 g·w~−Σ|gj|εj≥δ2^−149。formal Kc、half-gap 或被固定的 policy 参数本身均不给此 ε。弱 tie 的零 gap 若带负方向，任意正的径向缩小仍保留负号。

## 4. 三 law 及分区必须分开

S4:113–125 的 STOP index 为 4。根的前四个动作各有 ±1 两个同权分支；八个后继是互斥分支，不是连续八次控制。把根先替换，再替换条件后继核，可得

TV(P',P0)≤TV(q0',q0)+Σn=0..7 q0[n//2]·TV(q'n+1,qn+1)/2。

这是 P1 的物理叶 TV 式；它要求同一完整物理拓扑、相同 chance 和完整合法菜单。另一替换顺序允许用新根占用，不能混合两个顺序的有利项而失去完整分解。

对 raw 归一化 p=w/S，精确差式 (δw−pδS)/S' 成立；在实际候选正且 ε=||δw||1<S 时，TV≤ε/(S−ε)。floor mixture 的 TV 系数为 11/16。

fine64 的单节点 TV 常数可直接证明。五个 fractional remainder 总和为整数 k；选 top-k 后，rounded p 的 TV 是 (k−Σtop-k f)/N，且 Σtop-k f≥k²/5。k∈{0,…,4} 的最大 k(1−k/5) 为 6/5，乘 11/16 得 33/(40N)。两层使用上式即可得到 P1 较保守的 33/(20N)。

**澄清 C1（已由 P4 单独采纳，P1 原件保留）：P1:102 的“最终分母 2^64”明确指每个 actor 节点。** 最深物理叶有两个这种 actor 因子及两个 1/2 chance，因此整个 73 叶 law 可用 2^130 通分。原 TV 常数与结论不受此文字澄清影响。

S3 的公共 child key 是 (root h0 字节, mask 字节, action, first payload bytes)。反馈相同而首次 payload 字节不同，物理 actor 可以相同，公共分区仍可能变化。必须重建完整 cohort alias。不能以 PARTITION_UNCHANGED 推出 Hamilton counts 不变，也不能以物理 law 不变推出递归 NDU 分区不变。

## 5. 反馈不变路由命题与 CPython 细节

### 5.1 确定性逐层归纳成立

在 P2 明示的同输入、同数值环境、确定性实际算子条件下：

- 冻结 adapter 保持 h0 和 persistent text memory；
- 冻结 policy 并保持 h0，根 raw 词保持；
- 八个首次 emission 各自的 16 个实际 F32 feedback 词保持，且 flow、action、budget、mask 保持，h1 逐字保持；
- 因而八个后继 raw policy 词保持；
- 全部 payload/菜单完整时，三个物理 law 的每个节点及 73 叶质量权重保持。

这一归纳使用的是实际操作的相同输入，不要求给 tanh/BLAS 宣称几 ulp 误差。初始 numeric payload 和最后 emission 不再送入 advance，故允许在不改变后继状态的情况下变化。text 使用冻结的 persistent c，原文本字节保持；若锚点所有相关 payload 已满足原 κ_text=1 门，该等式门继续满足。仅 valid UTF-8 并不足以推出质量为 1。

但原树先从 first payload 形成 feedback，再推进 flow。仅冻结 policy 权重而让反馈改变，显然不能使用上述归纳。

### 5.2 音频整数和充分条件成立

S1:239–250 对音频先计算 zj/32768+0.0，再按固定 bin 次序求和并除以 b。b≤1067，所有项和任意部分和都是分母 2^15 的 dyadic，整数分子绝对值小于 2^26。

S5:2588–2619 使用 Neumaier。这里每一次主加法精确，补偿表达式的中间值仍是相同短 dyadic，最终为 0；补偿 c 始终为 0。末尾只有 c 非零才做补偿加法。SLOW_SUM 的逐项加法在这一特殊输入域同样精确。

故在所声明的标准 binary64 环境下，反馈是

RN32(RN64((Σzj)/(32768 b)))，

最后一个通道为 1。输入整数零转为正浮点零，精确消去在 RN-even 下为正零，正 b 的除法保留该零；不能另外引入未声明的舍入模式。同一 bin 整数和相同，整个 audio feedback F32 向量逐字相同。

image/video 的每项是 RN64(RN64(z/127.5)−1)。不同样本的舍入与补偿路径不同；相同整数和并不单独提供最终 F32 字相同的证明。P2 没有把音频结论错误推广到这两种媒体。保留其真实反馈字，或给完整运算的 sound 包围，是必要的另一个门。

### 5.3 头部存在性尚未闭合

19 个调用位置/模态/context 的计数与 S3 相符：1 个 initial、2 个 first refine、8 个 h1 上各 2 个 final innovation。8 context 最多 152 个输入 view 共同使用同一行 17 个参数；各行之间还受总球约束与固定选择规则耦合。

附录给出一个更精确的纸面可达性结论：只保持 16 个 first-refine 理想仿射值时，总有非零实数零空间；某后续 view 能否改变，由它是否属于这 16 行的行空间决定。这不等于存在非零 F32 参数方向，也不证明整数改善模式可实现。

## 6. 从证明界到下一协议的边界

P1 的 Ecert=max(0,Qa+λa−L) 正确给出单侧余项下界；这里 a 可以仅是 represented 有理数，不必是真 hard-map 导数。λa≥κ−Qa+Ecert 是充分条件，并非所有真实可行点的必要条件。若 L 已按实际候选取得，它是点态验收材料；不能循环把它当成执行前独立于 D 的固定 LP RHS。

S6 只 detach legacy quality 的物理 mass，不 detach 媒体→feedback→flow→后续 head；continuous 原 tensor 保留。S7 显式声明 F32 forward/F64 first-order lift，并禁止高阶 backward；_Tanh32 以保存 F32 output 给 1−y²，feedback backward 传回声明的 F64 cotangent。有限 216/960/24 一致性不由此成为 hard codec、F32 写入或全域 Hessian 的证明。

**澄清 C2（已由 P4 单独采纳，P2 原件保留）：P2:79–85 的 atanh 走廊保留端点拓扑。** 目标整数 ties-even 可能产生开、闭混合的原像；缩紧误差后区间可能为空。±1 应作为单侧无界约束或另选严格内点处理，不可直接调用 atanh(±1)。本澄清针对将来实现，未发现已有代码正在错误调用这一走廊。

下一最小方法可采用点态路线，不必先声称已有 Torch 全域误差界，但具体可执行协议至少要预先固定：

1. 唯一已完整接收的 anchor 与原 θ0、四保护字；R3 各点的 κ 通过数量不能替代原 H/S 选择或自动改变 anchor。
2. 全 96 原 κ、全模态、全 context、全三 law；不丢最坏 video 行，不把 nonregression 或经验 reserve 作为新原门。
3. 一个有限 pattern 规则、有限问题规模/求解次数、一个 D 和三 λ。audio pair 必须保持各实际 bin，所有共享调用的副作用同时计入。
4. 确切输入 views 的来源。TREE 保存的是 innovation 前 state；把它直接当 linear 的 private view 是错误接线。若需重新构造或捕获 private F32 view，应在菜单中计费。
5. 原 F32 写入、box、全 checkpoint θ0 球；冻结更多块须逐字核，包括负零。
6. 逐点的 first feedback 原字、9 actor raw 词、实际 Hamilton/fine64/continuous law、全公共 alias、原输出完整性/domain 和全部 96 actual 门。
7. 若 routing invariance 未成立，将该候选如实标记为本受限方法失败。是否仍允许按原 actual filter 保留跨 cell 的实际合格点，必须在新合同里先固定，不能执行后追改。
8. 三点全量报告与独立冷验。仅需存在同一个 λ 通过全部 96 行；各行分别找不同 λ 不构成可行 checkpoint。

这些项目是下一实现的输入/验收缺项清单，不是新的运行授权或已完成科学菜单。原 F32/JVP 功能结果、旧失败与 θF 为空状态均保持。

## 7. 新增成本稿的独立限定

P3 的 codec 偏差恒等式正确。令 e=z−s、β=q(z)−qsoft(s)，则

Bβ=−2Σ(z−y)e+Σe²=−2Σ(s−y)e−Σe²。

由 |e|≤1/2 和 Cauchy–Schwarz，得到 |β|≤sqrt(1−q)/L+1/(4L²)。这只约束 codec 层；不能把理想 qsoft 的变化直接换成 λAc。已知锚点 β0 时，候选 βλ≥−ζλ 给 Δq≥Δqsoft−ζλ−β0；保留该有符号锚点项比总取两个最坏绝对界更精确，但仍需有效候选界。

P3 的 payload/样本/first-feedback 与 Hamilton 行成本计数同 S2/S3 的固定菜单一致。S8 的每 context 保存菜单是 1 个 initial、76 个 head、18 个 actor/state、7 个 F64 汇总、101 个 linear input 与9个 policy pre-tanh，共212段；8 context 为1696段。这是源码计数，没有读取或重新运行这些二进制 trace。

R3 原 manifest 5e5dd84a47936cf3a9e2133d5787686f2ee9dcd3 已完整身份读取；其中八个 quality/FORWARD.bin 各3647856B，与 P3 所列字节一致。这里仅核 manifest 声明，未重新获取这八份 binary，不能把此核对写成其内容已由本 peer 解包验证。

有一个后继实现必须明示的身份边界：这些 forward trace 属于 R3 当时锚点；P4 提议下一方向可从被拒绝的 full93 提出。旧 h1/private-last views 不能直接转作 full93 的输入。由于 adapter 保护，first 的16个 private views 可能可复用，但须核同一实际 h0、innovation 算子/环境和已保存词。后继 view 须来自 full93 实际 state 与原 transform，且该取得过程计入预算。新 proposal origin 不改变 retained-quarter 的接受参照，更不改变 θ0 球心。

## 8. 实际证据的历史层次

P1/P2 冻结时的“cold 待完成”保留当时事实。作者 P4 已另行绑定 cold RESULT 40ab626c9cb7bbe5cbf14473794a3277313e74b1 和 ROOT 算术 RESULT 8867ec12c318bbce8872781fcd02a74e47091897。本侧完整取回两个 JSON 的原字节；对 cold 只读取其顶层完成/同字/选择字段，对 ROOT 算术结果全文静态读取；不重算任何质量或节点行。

ROOT 原记录显示：full 为93/96，失败是 context2/video 三 law，且 filter_pass=false；half 为90/96、legacy32/32，失败是 continuous/fine 的 context0/audio、context2/video、context7/audio；quarter 为79/96。原 H/S 选择 quarter，thetaF_label=null，all96_common_feasible=false。不能把 half 的 modality2 误称 image，不能按通过行数重选 full。

这些数值是 ROOT 已执行并保存的结果，不是本 peer 新做的独立科学计算。cold 完整二进制比对、ROOT 的14947项原核验仍属于其原接收范围。本包只核原报告身份、字段意义与作者数学所引用的状态一致。

## 9. 后继方向的静态支持范围

本报告支持继续形成有限 head/feedback 方法的完整源与合同。附录另给两项可复核条件：

- 16×17 first-view 零空间与后继行空间的充要可影响关系；
- 固定 payload 子集时，从不可改变 SSE 得到整个候选族的质量上界，若低于原 κ 可先排除该模式。

它们都不要求假定当前存在成功方向。对于多个音频 pair，须先聚合每个 sample 的总 δz 再计算 SSE；重叠 pairs 不能省去平方交叉项。

本报告不给“可行点已经存在”“93 行的点应替代旧选择”“固定 policy 即固定配额”或“formal 零空间即机器不变”的许可。作者七件已冻结原件均不修改，后继源码必须单独取得完整静态审阅与 ROOT 实际门。
