# 已完成的独立 Direct 一步训练：只读独立审阅

## 结论与审阅边界

本次证据支持一项明确、有限的实际结论：Direct 从 joint 训练使用的同一 B2 `NEW11_BEFORE` 出发，使用完全相同的冻结监督终端及两条已曝光 development 输入，以固定 static mask 15 为训练目标，独立计算八个生成参数块的梯度，进行一次预声明的 `1/16` 分块归一化更新。保存的硬输出经原评分器实际评价，固定 mask 15 的硬 CE 提高了 `0.0012743403018877775`。这已覆盖我方此前拟实现的等价对照，应保留我方草稿暂停，不能再将重复执行当作尚待补齐的训练。

没有发现阻断上述有限结论的确定源码或保存字问题。本审不将它扩大为完整 Jacobian 认证、硬 codec 可微、全模型训练、全局最优或七视频前瞻增益。Direct 和 joint 使用同容量的八个生成块、相同起点、同一监督终端、一步和共同资源上限；二者的训练计算图、实际调用数、控制参数活动范围及目标聚合不同，不能声称实际计算量完全相等。

本审完整读了 Direct 新接线、执行源及 reader v2，并通过精确差分覆盖保留的 reader v1；对科学包的 12 个成员、原 80 个依赖身份、43 份已发表小原件和正式正常状态/两流做了逐字核验。另用不导入候选模块的标准库程序完成一次保存证据算术检查，共 1,089 个字段/数组/身份断言全部通过。这些断言属于一次只读审阅，不是 1,089 个实验。所有源和输入前后身份相同。

完整科学归档为 `197206803 B`，SHA256 `2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4`。本审没有下载或重新展开该档。原已成功 reader v2 的源码与正式正常结果表明其核了 10,648 个成员、6,604 个 CAS blob 和 4,013 个逻辑记录的字节，并选择 70 张逻辑图做了完整 typed 解码；不得写成 4,013 张图均由本审重新 typed 恢复。43 个本地已发表原件均已亲自重核。compact ZIP 本地没有保留，不能据已展开的 43 件声称本审另核了它的 CRC。

## 1. 精确来源、正常过程和失败保留

Direct 科学源码清单：`frozen_source/SOURCE_MANIFEST.json`，1590 B，SHA256 `ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155`。新源码 12 成员，原依赖清单保持 `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`。五个共享 helper，包括 `supervised_terminal.py`，与已审 joint 版本原字相同；新增 Direct 图及目标缓存门单列审阅。

| 过程 | 唯一已有作业 | 原状态 / 完整两流 | 本审处理 |
|---|---|---|---|
| Direct science | `1a2b8ca3700-49c7-99e` | succeeded / exit 0，695 / 0 B，complete / durable | 全文核 root 保存的 CallToolResult 和解包 JSON |
| reader v1 | `1a2b8cf779c-49c7-9f4` | failed / exit 1，0 / 525 B，complete / durable | 原源码、状态和错误两流均保留 |
| reader v2 | `1a2b8d1841a-49c7-a14` | succeeded / exit 0，256 / 0 B，complete / durable | 完整状态、两流、RESULT 身份互相绑定 |

reader v1 在逐块方向内积的最后总和处使用顺序 `+=`，而原 science 使用 Python 3.14 的 `sum`。保存八个贡献的顺序和为 `-0.00073585835408103`；原 source sum 为 `-0.0007358583540810301`。本审以八个保存 binary64 词的精确 Fraction 总和再舍入，独立复核后者；差异是该归约次序/算法的一位误差，不是科学重新计算。v2 精确源码差分仅变更该总和、版本号和对应诊断字段，不改原资格容差、梯度或训练结果。原 failed1 没有被改写为成功，也没有为了 reader 修订再训练。

正式 normal 原件在 `root_supervised_direct_normal_v1`。这批原件包括 STATUS、LOGS 与提取的完整 stdout/stderr，不包括本审亲见的 REQUEST/START；不据此补造 launch request 或 idempotency digest。科学最后 stdout 的完整归档身份与 reader 记录一致，reader 最后 stdout 的 RESULT 是 3333 B / `8e463379ccf3bccee4dacd454debb2c758c7ef71a940083175b049969febfdf1`。

## 2. 同一起点和固定监督，确为独立 Direct

Direct 的 `NEW11_BEFORE.npz` 为 132796 B / `4469f828165589704a4ed40ff5434f826e2a2677b06102d5a500fde7b70d4cd8`，与 joint before 完整文件逐字相同。其原完整 58 数组依赖仍为 7039982 B / `558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7`，base、kernel 与两输入绑定不变。

目标是已曝光的 `P18_08 / P31_06` development。Direct 在自己的 fresh baseline 前读取了 joint reader 已导出的三份原件：目标返回、冻结终端定义和该 reader 结果。三份完整原件均有固定字节/SHA 准入，原 joint 曾读过的两个 descriptor、八个目标 payload、八次目标 decode 仍在历史账本中。Direct 没有新读这些 private source，也没有重新做文本 alignment DP；但三份已释放的目标/终端/回执读取确实发生，不能把 Direct 称为 blind 或目标从未访问。

`TERMINAL_DEFINITION.json` 与 joint 的同名原件完整原字相同：265652 B / `a1a5956cb995e8a6536603979f46d2f1a8dcaacf7e694e33565c5fe10790f961`；语义 identity `9cbd73f2116f7c3d9b580d519373cb1d6f5547fcc48ea4268e53767491d40ebd`。没有使用 joint AFTER 权重或 joint dynamic 梯度来冒充独立训练。

Direct `AFTER` 为 132796 B / `072a7a6e20bc86d1b611ce1436de4746dbddffa11b2dd7abd6ed32fc0f03b04e`；它与 joint AFTER `4dd888d6…` 明确不同。critic 的绑定 identity 随新 actuator 重新绑定，并不表示 critic 参数被更新；三个冻结块的原始数组字均逐字相同。

## 3. 固定 mask 15 目标、费用和反传

两行训练标量先分别形成

\[
v_i=G_\tau(O_{i,15})-c_{i,15},\qquad
J=-\frac14\log\!\left(\frac12\sum_{i=0}^1 e^{-4v_i}\right).
\]

其中 `G_tau` 是原冻结连续监督终端：文本为四个固定 ASCII 标签的 softmax 概率均值；数值模态为 missing 项 SSE 除完整模态长度；四模态聚合用 `tau=1/32` 的 normalized soft-min 与均值。它不是硬文本编辑距离或 codec rounding 的梯度。`static_total_i[15]` 在每行 **CE 之前**扣除，虽没有本轮参数导数，仍影响 context posterior。不能在聚合后随意改扣一个平均费用，也不能添加未执行的 critic/paid 费用。

实际 `_context` 调用保留原 F64 `-np.log(2)` 公共 log 词，因此绝对机器标量与理想 normalized CE 存在公共 log-mass 偏移。这个公共词在同一固定两行、before/after 环境中一致；posterior 不受公共加法影响，差值也抵消。这里没有宣称完整 IEEE 求值为严格区间，或把 raw 绝对值逐字称作数学 `log(1/2)`。

`direct_live.forward` 检查两行 distinct packet、共同规范价格身份、root/common 四步链、每步相同 root state、同一 input/initial/composed tape、previous-output identity，以及 static15 与四步 common output 一致。固定终端输出的 identity、完整梯度 shape 和 posterior 均保留。

反向从各行真实 context posterior 出发，逐行对四个 actuator 倒序调用原 `pullback_continuous`，沿 `previous_outputs` 传递，累加 text 与三数值模态的 weight/bias。新八块不决定 frozen root/head/readout，因此本轮不继续更新旧 head/feature/initial 不会漏掉这八块自身的依赖；不能因此扩称旧 23 块、encoder 或 foundation model 的完整训练。`modal_drive`、`critic_weight`、`critic_bias` 在这个 static 图中结构不活动，明确给零，不冒充三个非零训练梯度。Direct 无 C0/native 求值；同样不把 fixed hard quality 当连续终端导数。

## 4. 一次更新与保存词核验

每个活动块的规则固定为 `d=g/max(abs(g))`，全零块才取零；再 `theta'=clip(theta+(1/16)d,-4,4)`。没有搜索 step、重选方向、基于 after 硬结果拒绝再试或自动采用。

| 块 | 词数 | 变化词数 | 投影裁剪词数 |
|---|---:|---:|---:|
| T weight / bias | 6016 / 376 | 6016 / 376 | 0 / 0 |
| I weight / bias | 1152 / 64 | 1152 / 64 | 0 / 0 |
| A weight / bias | 4608 / 256 | 4608 / 256 | 0 / 0 |
| V weight / bias | 3456 / 192 | 3456 / 192 | 0 / 0 |
| modal drive | 20 | 0 | 0 |
| critic weight / bias | 110 / 5 | 0 / 0 | 0 / 0 |

本审用标准库 zip/NPY header/struct 完整解码四个小 NPZ，检查每个成员 CRC、EOF、完整字、shape 和有限性；未导入 NumPy 或候选。全部 16,120 个归一化方向与分别乘加再投影的结果均与保存词相同，135 个冻结词完全不变。八块保存梯度与方向的精确有理内积均正；这只是保存数组的代数关系，不替代梯度正确性证明。

原 actual 另做了一个固定联合八块方向、`h=2^-12,2^-13` 的四次 fresh continuous static forward。最大 AD/FD 差 `7.567134852753954e-14`，原容差约 `1.5217167e-7`。本审只从已返回的四个标量重核差分减法和容差，没有运行任何 FD forward。两个 h 不等于八个块分别受检，更不能消除联合方向可能的抵消。Direct 和 joint 的终端资格/实际参数资格范围不同，须保持原矩阵，不将其合并计数。

## 5. 硬输出结果与公平比较

Direct before/after 每次完整生成并评分 16 菜单 × 2 行 × 4 模态，共 256 个实际 payload、128 对比较。before 的全部 128 个 payload 身份和 32 个 joint quality 表项与 joint before 完全一致。本审只核这些保存身份和已保存 exact quality，不重新读取媒体、调用评分器或目标。

128 对中变化 48 对：I/A/V 各 16，文本 0。全部 32 个静态表项的文本硬质量不变；数值模态的已保存质量均不下降。mask0 的八个 payload 原字不变。文本八千级参数有非零梯度/更新并不推出 argmax、编辑距离或硬 payload 必须变化。

| 指标 | before | after | 保存字差值 |
|---|---:|---:|---:|
| Direct 固定 mask15 平滑 CE | 0.4134194618248850 | 0.4162530663761830 | +0.0028336045512980523 |
| Direct 固定 mask15 硬 CE | 0.8158459994477358 | 0.8171203397496236 | +0.0012743403018877775 |
| Direct 16 菜单最佳，事后诊断 | 0.8164151459538317 (mask9) | 0.8176203161778458 (mask11) | +0.0012051702240141182 |

joint 更新后，用其 own owner 评价固定 static15 为 `0.8171315477997928`，比独立 Direct 固定 static15 高 `0.000011208050169186912`；双方各自事后 best16 的差是 `0.00001121089327982272`。这说明两条已训练生成器在本 development 的静态输出很接近；不是 joint 动态策略胜出。

joint 的实际动态 external CE 为 `0.8044550327155113`，低于独立 Direct 固定 static15 `0.012665307034112283`。joint recursive NDU `0.7469696068324795` 与 external CE 是不同泛函，不能把二者数差叫同一风险目标的算法损失。两条平滑训练目标也不同，不比较其 surrogate gain 大小来宣称优劣。

`mask11` 只在完整 after 16 表中做固定规则的事后 development 诊断。实际训练始终 mask15，没有在该表上反向优化、选择第二步或重新训练。后续若冻结 mask11 或把新权重投入前瞻，必须另有明确模型/菜单选择记录；不得静默灌入原 B2 四臂冻结。

## 6. 计算、标签和资源账本

Direct 原规范上限为 1100 s wall、CPU 1150/1200 s、2 GiB AS、原 evidence raw/压缩/磁盘门；实际 science wall `107.64762800489552 s`，自身 user/system `68.980109 / 1.69147 s`，max RSS `256216 KiB`。这些是原实际返回，不以 reader 时间替代训练时间。

原记录器命名行：input65 + checkpoint61 + 两 hard endpoint 各749 + 四 FD point 各28，共1736。terminal、CE、reverse、proposal、保全等另有实际记录，不能把命名行计数称作全部函数调用数。实际12个终端评价、8个 actuator reverse、6个 N2 static forward 图（其中4个为 FD），0 foundation encoder、0 q-step、0 native/C0。

原 codec decode **520**，其中8次是已有公共输入重新 decode，另两个 hard endpoint 各256；不得写 Direct 完全零 codec。0 new private source read 仅限本轮重新打开的目标源；已释放目标导出 1、终端定义 1、原 reader 结果 1 的真实读取必须保留。旧 joint 的监督源访问仍在完整历史中。

共享资源上限和单次 optimizer step 可形成有定义的对照。实际 Direct 与 joint 的图大小、hard 表规模、native 次数、资格机会并不相等。原 joint 有两 full 图、384 hard payload 和 native32 LINEARIZE/8 VJP；Direct 为64 hard bundle、256 payload、无 native，另有四次固定 FD。不能称 equal actual compute；也不应人为填充无用 native 调用来制造相等。

## 7. 尚未闭合的范围和下一项具体工作

1. 本审没有亲自读 197MB 完整科学档；接受原成功 full-archive reader 的可审源码、正式 normal 和完整小结果作为单独证据层。原 23 块/完整 kernel 的 post raw freeze 是执行源 guard，reader 明确未逐字重建所有 post-old23 数组。本审不改写这个边界。
2. 一方向两 h 的参数资格与源级链式推导支持有限连接，不构成所有16120方向的独立数值认证。固定 text probability / SSE / soft-min 的梯度不等于硬质量梯度。
3. 两行均 development，监督已用于设计/更新；无 unseen、七独立 participant 或总体效果结论。
4. 根新增的“文本梯度非零而 argmax 不动”需要已保存 static15 TextTape/原 logits/输出 logits/四固定 labels。当前 compact 43 件只含参数、质量、身份与终端定义，不含完整 TextTape 数值；不猜实际 margin。下一片可从原197MB归档只读提取原 tape 的小投影，先源审、根唯一运行，不模型/codec/新目标/再训练。

我方旧 `ndu_independent_direct_once_v1` 保持暂停与原字，既有 `PAUSED_EXTERNAL_DIRECT_FOUND.json` 指向该真实 Direct 及来源；没有把未完成草稿当可运行源码，也没有新增等价训练。

## 可复核交付

`INPUT_IDENTITIES.json` 固定全部读入文件；`SAVED_PARAMETER_WORD_AUDIT.json` 给逐块完整字核结果；`SAVED_HARD_COMPARISONS.json` 给保存 Fraction 差值；`SAVED_METRIC_COMPARISON.json` 给 F64 原词及其精确有理差；`READER_V1_V2.exact.patch` 是原两 reader 全文差分；`SAVED_EVIDENCE_AUDIT.json` 保留一次检查全部断言。`REVIEW_PROTOCOL.json` 与 `EXEC_COMMAND.original.json` 绑定本次只读入口、限制及真实退出。
