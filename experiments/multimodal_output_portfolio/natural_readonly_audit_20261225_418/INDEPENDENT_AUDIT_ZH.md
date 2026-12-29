# 自然媒体 memory 阶段：梯度、离散策略与费用的独立只读审计

日期：2026-12-25。对象是本请求的 `natural_local_cpu600_v1` 已封存 prepare/train 原件；eval 仅读取父代理随后授权的 `COMPLETE.json` 摘要。本审计没有重新执行模型、求梯度、训练、解码媒体或读取目标数据，没有修改八候选及其选择结果。

## 1. 结论

这次自然媒体执行真正闭合了原先缺环境和未完成三阶段执行的工程缺口，但它提供的训练证据应分成四件事理解。

1. **真实梯度与提案已产生。** 保存的 22 个参数块共有 827,196 个坐标；18 个活跃块有 825,228 个坐标。两份完整梯度各基于同一次冻结 forward，六个提案各自从同一个 anchor 做一次更新。六者都实际改变 17 个块，并不是只动输出 head，也不是连续训练六步。
2. **零 projection 切断了 anchor 的“输出反馈影响后继状态”通道，但没有让整个物理模型失去梯度。** 初始 adapter、原物理 body 的三个块、actor、四个 head 与 projection 都有非零梯度。唯一活跃但梯度严格为零的块是 `phase.U_0`；另外四个旧 `flow` 块按原接口设计不进入优化器。
3. **实际费用改善已经可以精确归因于 count16 策略变化。** anchor 的所有 72 个训练节点都是 `(4,3,3,3,3)/16`；每一个更新候选的所有 72 个节点都是 `(3,3,3,3,4)/16`。六个候选的叶费用逐项与 anchor 相同，只是路径概率不同，平均费用因此都下降同一个精确数值 `5369973/1073741824 = 0.00500117707997561`。直接原因是零 actor 平局处的整数分配跳变，不能把这部分称为 feedback 学习带来的节省。
4. **八候选内的赢家仍是未更新的 memory_anchor；强 copy-only 参考在净 CE 上更好。** 六个梯度候选虽然提高了训练 pooled CE，但都违反事先固定的逐模态均值不下降门槛，正确被拒绝。`memory_anchor` 相对 `legacy_anchor` 的主要实证进步是输入记忆组合器保留可见内容；两者的参数、物理状态、actor 和 head words 在原成对资格中相同。当前不能据此宣称已在自然媒体上训练得到优于复制基线的动态反馈政策。

本阶段使用的是 **四模态联合终端效用、随机路径费用内置、再跨上下文汇总的 entropic pooled CE**。它不是本项目其他独立 profile 的一般非熵递归 NDU。物理 stateful rollout 的递归执行，也不自动等于递归偏好目标已接入。

## 2. 证据与读取范围

实际只读脚本为 `readonly_originals.py`，ROG 任务身份 `1a2adf3e071-d253-27c57`。脚本只用 Python 标准库读取已封存 checkpoint/gradient words、布局、TREE 元数据与 SCORE 摘要，核对整个文件及每个参数块 SHA，再重算计数和费用；不导入 Torch 或任何模型。保留结果 `SEALED_ORIGINALS_AUDIT.json` 列出 134 个已读原件的身份。所有断言完成后输出完整 JSON；stdout 62,594 字节、EOF，stderr 为空。

| 证据 | SHA-256 |
|---|---|
| prepare `PREPARATION.json` | `08a02d5cca8fa6c6583f02f8448a419c4c18d0a4e6f0e4e2227c9c006343ba7f` |
| prepare `FILE_MANIFEST.json` | `364f447e3163b0b9aa36856f77067af8e7b01e7fbdf7c2d217d8184ce622514b` |
| train `COMPLETE.json` | `42d0f5361bfc9bc84617d0305f6bb020ddf2fbf024c82a89b56f0bec4741c5a7` |
| train `TRAIN_SELECTION.json` | `30bc9512734537b87e898c759e877f0d614f7983847d2ee929d0737f089869e3` |
| eval `COMPLETE.json`，仅摘要 | `26688dda29fae5f6cd5ced8eb616326188a1a1abdc19b193a46a6a74dd392ea7` |
| 实际 core `SOURCE_MANIFEST.json` | `23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526` |
| 完整 22-block anchor words | `adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe` |

本地 core 的 27 个 manifest 条目均逐字匹配实际 admission 引用的 manifest。另从本请求 ROG staging 读取并核对原 `stateful_phase_media.py`、`neural_media_model.py`、`neural_media_tree.py`、`carry_reference.py`、`carry_torch.py`、`neural_media_codecs.py`，全部匹配 `UPSTREAM_PINS.json`。`source_readbacks/` 保留这些源码，不包含私人媒体或目标。

执行环境由已封存 admission 证明：Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，CPU；foundation encoder 调用数为零，使用既有保存的四模态 embedding。本审计不是一次新的环境或科学资格执行。

## 3. 22 个块到底发生了什么

下表的范数来自保存的 pooled 梯度原始 F32/F64 字节；不是根据参数名字猜测。

| 参数块 | 形状 | pooled 梯度 L2 | 六候选状态 |
|---|---|---:|---|
| base.adapter_w | 4×4×768 | 0.00905232 | 均改变 |
| base.adapter_b | 4×4 | 0.00947825 | 均改变 |
| base.flow1_w | 32×44 | 不进入本 profile 优化器 | 全部原字节保留 |
| base.flow1_b | 32 | 不进入优化器 | 全部原字节保留 |
| base.flow2_w | 16×32 | 不进入优化器 | 全部原字节保留 |
| base.flow2_b | 16 | 不进入优化器 | 全部原字节保留 |
| base.policy_w | 5×22 | 0.0535329 | 均改变 |
| base.policy_b | 5 | 0.0245594 | 均改变 |
| base.head0_w | 16448×16 | 0.0000732117 | 均改变；许多微小 F32 更新会舍入为原值 |
| base.head0_b | 16448 | 0.000830545 | 均改变 |
| base.head1_w | 3072×16 | 0.0000182308 | 均改变 |
| base.head1_b | 3072 | 0.000204562 | 均改变 |
| base.head2_w | 16000×16 | 0.000000397782 | 均改变；最小步长仅 651 个坐标实际变化 |
| base.head2_b | 16000 | 0.00000428441 | 均改变 |
| base.head3_w | 12288×16 | 0.0000117970 | 均改变 |
| base.head3_b | 12288 | 0.000133834 | 均改变 |
| phase.U_0 | 4×1 | **0** | 全部保留 `1/16` |
| phase.bias_0 | 4 | 0.0197908 | 均改变 |
| phase.U_1 | 4×4 | 0.0122261 | 均改变 |
| phase.bias_1 | 4 | 0.0203028 | 均改变 |
| projection.weight | 44 | 0.000447283 | 41 个坐标改变；全部 16 个反馈坐标梯度非零 |
| projection.bias | 标量 | 0.000173343 | 改变 |

conditional 梯度也恰好只有 `U_0` 全零。两份总梯度范数分别为 `0.06778683438322444`、`0.06765588363671166`，都小于 1，所以 `step/max(1,norm)` 本轮就是原步长 `1/8、1/32、1/128`。两目标梯度的平方距离为 `8.799186776334536e-08`。本轮 pooled 梯度平方范数约 75.49% 位于 actor、20.75% 位于物理 body、3.74% 位于 adapter；projection 约 0.005%。这解释了为何“加入反馈可训练参数”不能直接当作已经学成了强反馈策略。

实际只有 17 个块改变，也不等于这些块的每一个坐标均改变。例如最小 pooled 步长的 text head weight 有 18,048 个非零梯度坐标，但仅 308 个 F32 参数字发生变化。此处是原 F32 更新分辨率的实际现象，不是少保存了梯度。

### 零 projection 的精确作用

`StatefulPhaseMedia.begin` 将 `(4,768)` 保存的 embedding 经 typed adapter 变为 16 个 F32 初态数，再用 `-0.2 + 0.1 h` 放入完整 `(1,2,4,2)` F64 物理状态；初始 carry 固定四个宏步，held input 为零。第一次 refinement 后，`observe` 构造

\[
x=(\underbrace{r(S)}_{16},\underbrace{e_a}_{5},\underbrace{f(O)}_{16},\underbrace{e_b}_{3},\underbrace{mask}_{4}),
\qquad u=\tanh(x^\top w+b),
\]

再把完整旧物理状态、`u` 与四块 body 交给原 carry。第二次 refinement 已终止，不额外走物理时间。

anchor 的 `w=0,b=0`，所以 `u=0`，`∂u/∂f(O)=0`。因此先前 head 不能经“它生成的反馈→未来状态”这条路径取得梯度，实际后继状态也不随该反馈改变。保存的八个训练 context 中，每个 context 的八个第一步后继物理状态确实只有一个唯一值。

但 `∂u/∂w=x`、`∂u/∂b=1`；`U_0=1/16` 非零，能把 held-input 方向的物理伴随传回 projection。原 carry 的状态伴随及 `bias_0、U_1、bias_1` 伴随也继续存在，所以不能称为“body 梯度全部被零 projection 阻断”。反过来，`U_0` 始终乘到零 held input，它的本轮梯度严格为零，与原件一致。

六提案的 projection 已非零，各 context 都出现八个不同的后继物理状态，这是反馈通路在候选 forward 中开启的真实证据。可是其所有实际 actor 节点仍量化成同一个计数向量，且全部候选被门槛拒绝。因此，这还不能证明最终被选政策已经按观测内容作出不同动作。

本阶段的 actual feedback 来自真正序列化后再解码的输出，并作为新的 F64 常数进入模型；actual codec 不可微。两份梯度使用另一个显式 soft-memory 图。`carry_torch` 通过实际 forward trace 调用原离散物理 VJP，可对初态、held input、四块 body 求一阶导；没有提供真实离散 codec 的导数或二阶导。

## 4. count16 的边界跳变与精确费用核对

原 `integer_policy` 对五个正 F32 概率归一化，先给每个动作 1 个计数，再按 `11p` 的最大余数法分配余下 11 个计数，平局按动作序号。anchor 的 policy weight/bias 全零，五个 F32 概率字完全相同；`11/5=2.2` 的唯一剩余计数因此给动作 0（文本 refinement）。候选把 STOP 的余数提升为最大，唯一剩余计数转给动作 4。

| 量 | memory_anchor | 六个更新候选 |
|---|---:|---:|
| 72 个训练决策节点的实际计数 | 全部 `(4,3,3,3,3)` | 全部 `(3,3,3,3,4)` |
| 根立即 STOP 概率 | 3/16 | 1/4 |
| 一次 refinement 后 STOP | 39/256 | 3/16 |
| 两次 refinement | 169/256 | 9/16 |
| 期望 refinement 次数 | 377/256 = 1.47265625 | 21/16 = 1.3125 |
| 不含 memory 增量的旧路径费用 | 13191/65536 | 201/1024 |
| 含 memory 增量的实际平均费用 | 1748649105/8589934592 | 1705689321/8589934592 |

对 504 个已保存节点，本审计从其原 F32 policy words 重新运行独立 Fraction 最大余数计算，与全部计数逐项一致。对 56 棵树的 4,088 个叶子，本审计按保存的 `count/1024` 与精确 fee 分数重新积分，逐项等于 SCORE 的 expected fee，且六个候选的每个相应叶费用与 anchor 完全相同。固定基础费差为 `327/65536 = 0.0049896240234375`；余下约 `0.0000115530565381` 是少走路径带来的 memory-copy 计价差。

这里可以确证费用变化的数学来源。不能从现有记录进一步分解“实际 CE 提升有多少来自 actor、多少来自 head、多少来自 body/projection”的因果份额；那需要预先声明的组件控制实验。此次审计没有做该新实验。

## 5. 已封存选择与模型目标的含义

| 候选/参考 | train pooled CE | train 文本质量均值 | train 平均 fee | 已封存 development-eval pooled CE |
|---|---:|---:|---:|---:|
| legacy_anchor | 0.2754760301 | 0.2046814866 | 0.2012786865 | 0.2358095211 |
| memory_anchor，已选 | 0.6307441016 | 0.7625168993 | 0.2035695483 | 0.5551398881 |
| pooled 1/8 | 0.6419752048 | 0.7739076990 | 0.1985683712 | 0.5588557364 |
| pooled 1/32 | 0.6392278146 | 0.7686761142 | 0.1985683712 | 0.5583725406 |
| pooled 1/128 | 0.6392277592 | 0.7686761142 | 0.1985683712 | 0.5583725851 |
| conditional 1/8 | 0.6419751950 | 0.7739076990 | 0.1985683712 | 0.5588557419 |
| conditional 1/32 | 0.6392278057 | 0.7686761142 | 0.1985683712 | 0.5583725416 |
| conditional 1/128 | 0.6392277596 | 0.7686761142 | 0.1985683712 | 0.5583725846 |
| input_copy_only，独立参考 | **0.7363926190** | 0.6020874958 | **0.0077346787** | **0.7302111244** |

train 与 eval 各自都是 64 棵完整 actual tree、56 棵 soft tree。eval 摘要保持原 train selection 和全部模型字不变；没有再挑选赢家。这 8+8 个 context 是已经多次使用的 development 数据，不能称为新 holdout。

更新候选失败的是 `all_modal_means_nondecreasing`：较大两档步长的音频均值下降，最小步长的图像均值下降。量级虽小，原门槛没有容忍区间，保留拒绝结果符合原合同。不能看见这些结果后回改门槛来宣布本轮成功。

copy-only 的文字修复较差，却省去 stem、物理演化、head 与 actor，净 CE 更好。这不证明文字质量不重要，而是说明当前联合质量和费用标度下，八候选集遗漏了重要的低成本策略类别。原选择器在 copy-only 参考产生前已封存，它没有把 copy-only 纳入八候选竞争，故 `memory_anchor` 只是在指定候选集内胜出。

数学上，actual 每条完整路径的四模态质量为 `sum(q)/8 + min(q)/2`，随机费用先从该质量扣除，再对路径积分 `exp(-4 reward)`，最后对八个 context 等权汇总指数矩。soft 图将离散 count16、实际字节解码和文字编辑质量替换为各自显式代理；例如文字代理是被遮挡 ASCII 位置的期望字节匹配，并非实际编辑距离的无偏期望。anchor actual 与 soft pooled CE 相差约 0.0899，候选差约 0.098–0.101。不能把一次 smooth surrogate 上升直接认作实际目标导数或一般非熵 NDU 上升。

## 6. 下一实质 blocker 与可操作改进

**首先闭合强基线的比较。** 附件 `STATIC_ROOT_PROFILE_DESIGN_ZH.md` 给出立即交付与 16 种 copy/generate 静态组合的独立新 profile。它使用同一真实 head/codec、只计算被选 head、冻结参数、不读 target 决定动作，并给出与旧 bundle tariff 可比的保守费用；不改本轮选择。

**其次闭合实际离散控制与训练代理之间的差距。** 下一版本应把 count16 的真实五动作概率律纳入有限政策搜索、部署一致的随机政策训练或有明示误差的 surrogate 资格。不能用软概率的微小差异声称实际 actor 已对反馈作不同决策。项目已有的三动作 14/1/1 HIA kernel 不能不经新五动作接口验证就替换这里的 11 个剩余计数分配器。

**再检验被接受的反馈收益。** 可另立冻结候选序列：先在声明范围内 warm-start projection，再从该新状态重算完整梯度，检查 `U_0` 与反馈路径伴随、实际量化策略和输出质量是否有变化。或者预声明非零 projection 初始化。两种做法都必须有新的模型身份和最终相同的外部门槛，不能覆盖兼容原 checkpoint 的 zero-drive anchor，也不能把本轮已拒候选当成已接受模型继续报告。

**最后接一般递归 NDU。** 需要把自然 decoder 的真实可见输出、停止/预算、完整物理状态与冻结/经独立数据校准的条件目标律，接到已经另行验证的递归 value/伴随接口；随机费用保留在其约定时间位置。此处也要保留联合外部净风险约束，避免优化偏好数值却输给 copy-only。自然阶段目前未展示这一步，16 维 fixed-H state 与另一个 400 坐标 QVI profile 不能混称为同一接线。

### 源码索引

- `memory_parameters.anchor/proposal`：22 块迁移、18 块更新、三固定步长与裁剪。
- `StatefulPhaseMedia.begin/observe/named_optimizer_tensors`：真实初态、44 维公开反馈投影、全状态 carry 与终止时序。
- `carry_torch._Carry.backward`、`CarryReference.pullback`：实际 forward trace 的完整一阶 VJP。
- `neural_media_tree.integer_policy`：最大余数 count16 与平局规则。
- `memory_rollout.generate`、`memory_store.retain_tree`：4 个初始 head、72 个 refinement head、9 actor、73 叶的完整枚举。
- `memory_objective.path_fee/actual_score/soft_logmoment`、`pooled_objective.aggregate`：随机净费用、actual/soft 区分和跨 context 汇总。
- `memory_phases.evaluate`、`memory_selection.select`：先冻结 train 选择再进入 development eval。

本文件所有数值结论均可回溯至同目录 JSON 和上述冻结原件；本轮没有执行新模型比较或新训练。
