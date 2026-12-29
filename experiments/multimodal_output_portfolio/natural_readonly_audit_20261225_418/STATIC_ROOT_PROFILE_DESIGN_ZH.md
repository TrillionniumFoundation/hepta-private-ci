# 下一自然实验设计：根立即交付与 16 种逐模态复制/生成组合

状态：**静态设计，尚未准入、冻结或执行新实验**。本设计不改变已封存八候选、`TRAIN_SELECTION.json` 或任何模型字。本轮已看到的 16 个 context 只能用作 development 比较；不能再称为新 holdout。

## 1. 要回答的具体问题

当前 memory_anchor 在训练数据上的文本均值约 0.7625，高于直接复制的 0.6021；但其平均 fee 约 0.2036，而复制仅约 0.00773，净 pooled CE 因此输给复制。下一步最有信息量的比较是：**保留有价值的生成，避免无收益的初始 head 或继续 refinement，是否仍能在完整费用下胜出？**

比较应分清两种动作：原 rollout 的 STOP 是在四个初始 head 都生成以后交付缓存；新静态计划还允许某些模态从一开始就直接复制。两者不是同一执行成本。

冻结模型采用本轮已选择的 `memory_anchor`，完整 22 块 SHA 为 `adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe`。原 saved embedding、input availability mask、physical body、head、memory composition 和 codec 均保持原接口。新选项仅是四位 `generate_mask=(g_text,g_image,g_audio,g_video)`，按 `0000` 到 `1111` 的词典顺序预声明全部 16 项；0 为复制该观察原件，1 为用该模态真实 head 修补缺失位置。`generate_mask` 不得改写原四模态输入 availability mask。

## 2. 现有 baseline 到哪里为止

| 对象 | 现有代码/证据 | 是否已作为独立实际低成本执行 |
|---|---|---|
| 0000，全复制 | `memory_objective.copy_only_score`，`memory_phases.evaluate` 保存四个观察原件 | 有现成独立 copy-only 参考；不在原八候选选择器中 |
| 1111，四 head 后立即交付 | `memory_rollout.generate` 的第一个 STOP 叶保存四个 `innovation=0` 初始 head | 有其叶输出和质量，但本次产生该叶时实际执行了整棵 76-payload 树；没有独立 lazy 根立即交付回执 |
| 其余 14 项 | 可用 `head/compose` 与直接复制组合 | 原八候选和 copy-only 参考中均没有该项 |
| 反复 refinement 的 memory_anchor | 9 节点、73 叶完整 actual law | 已执行完整离线树；部署单路径成本与本次枚举计算成本必须分别报告 |

不能从整棵树挑出四个 payload，改一个 fee，就宣称执行了新低成本 baseline。已有 payload/hash 可以在新执行以后用于对照相同的生成字节，不能代替真实按选择执行。

## 3. 最小执行接口与调用顺序

建议独立模块 `static_root_memory.py`，不改原 `generate`、`retain_tree`、source manifest 或 runner 权限：

```python
def execute_static_root(
    model, body, observation, *, generate_mask, ledger, output_store,
    model_sha256, input_identity, tariff_id,
) -> StaticDelivery:
    ...

def score_static_delivery(delivery, targets) -> StaticScore:
    ...  # 只能在目标不可见的生成产物已冻结后调用
```

`observation` 仅含原 `(4,768)` F32 saved embedding、原 `(4,)` availability mask、四个由原 `memory_codec.admit` 验证过的 `Memory`。`execute_static_root` 的签名不含 target、reward、数据 split 的目标对象或隐藏创新符号；本 profile 没有随机创新，所有生成调用均为 `innovation=0`。

应按下列顺序实现：

1. 做廉价形状、四位计划、身份、单请求与容量检查。核对完整模型、源码和输入的冻结身份，开 create-only ledger。选择计划不依赖 target。
2. 在相应操作发生前收取 admission/setup 和声明的初始化 reservation；任何已开始的付费操作失败，都保留已付 ledger，不能把失败计成零工作。
3. 若 `generate_mask` 全零，不调用 `model.begin`、adapter、carry、head 或 actor，直接按四个观察原件的真实长度交付并保存四个原始 payload。
4. 若有至少一个生成位，只调用一次 `model.begin(embedding, mask, body)`。这会真实执行原 typed adapter、`-0.2+0.1h` 初态映射和四宏步 initial carry；物理状态仍是 `(1,2,4,2)`，不是其他 400-state profile。
5. 对每个生成位，在操作前记账，调用 **该模态完整的** `model.head(state, mode, 0)`，再调用原 `memory_codec.compose(memory, head)`。不因为仅修补一部分位置就按稀疏 head 计费；原 head 整体确实被计算。文字仍为 `(64,257)`，图像 `(3072,)`，音频 `(16000,)`，视频 `(12288,)`。
6. 对每个复制位，只交付该 `memory.raw` 原件，不调用该模态 head，不以别的计划已经生成的 head 作为免费缓存。不改原 input memory，不读目标来决定修哪些位置。
7. 四个输出均准备完成后直接停止。没有 actor、`policy_logits`、`integer_policy`、`observe`、continuation carry 或 refinement head。若需要原 state 的停止标记，可以调用 `model.stop(state)`，其状态检查也记入执行回执。
8. 保存四个实际 payload、各自 hash/有效性、固定计划、源码/模型/输入身份、开始/成功/失败事件、实际调用计数及费用。只有在产物已冻结以后，外部 scorer 才能取目标并使用原 `codec.quality` 与 `joint_quality`。

原 `begin` 会检查全部活跃参数，包括未被本计划计算的 head 参数。应保留这些检查，不声称未生成 head 完全没有参数读取或 admission 工作。真正减少的是未选 head 的矩阵计算、相应生成 codec 以及整棵树的 refinement/actor/carry；应以真实调用计数和时间观测报告，不能用抽象 fee 代替硬件性能。

| 每个实际请求 | 0000 | 有 k 个生成位 |
|---|---:|---:|
| 新 foundation encoder 调用 | 0 | 0，仍用 saved embedding |
| typed adapter / begin | 0 | 1 |
| initial carry | 0 | 1，4 宏步 |
| 完整 head | 0 | k，且模态集合严格等于计划 |
| actor / count16 | 0 | 0 |
| continuation carry | 0 | 0 |
| 输出 payload | 4 | 4 |
| 实际终止路径 | 1 条，概率 mass=1 | 1 条，概率 mass=1 |

## 4. 第一版费用：与旧 root bundle 可比的保守 reservation

原 `INITIAL=1/8` 是初始整段的 bundle；四个 refinement emission 费分别为 `1/64,1/32,1/32,1/16`，其和为 `9/64`，已经大于 `INITIAL=8/64`。因此不能把旧 `INITIAL` 当成四个同价 head 加非负 stem/actor 成本的精确可加分解。直接拿旧 refinement 费逐项从 INITIAL 减去，会得到不自洽的初始化价格。

为了立即得到可执行且不夸大节省的第一版，建议采用明确的新 profile：

**`natural-static-root-memory-subsets.legacy-bundle-reserve.v1`**

设 `g_m` 是生成位，`V_m` 是该 Memory 的可见样本数，`B_m=len(memory.raw)` 是实际观察原件字节数。冻结费用为

\[
C(g,o)=\frac1{1024}+\frac1{256}
+\mathbf1\{\sum_m g_m>0\}\frac18
+\frac1{2^{24}}\sum_m\big[g_m V_m+(1-g_m)B_m\big].
\]

定义来自原费用的数值，意义必须写清：

- `1/1024` 是一次 memory admission/setup；`1/256` 是一次立即 STOP/交付。
- 只要生成至少一个模态，就支付完整 `1/8` 初始化 reservation。它保守地覆盖原公共 stem/initial physics 和最多四个初始完整 head；少算 head 不在第一版获得额外抽象费折扣。
- 生成位沿用原 composition 的 `V_m/2^24` 记忆复制项；复制位沿用原 direct-copy 的 `B_m/2^24`。前者数的是样本位置，后者数的是原始字节，这本来就是旧抽象 tariff 的语义；不能把该数值称为实际内存总线字节成本。
- 此 profile 没有 refinement，因此不收 `TRANSITION` 或 refinement `EMISSION`。ledger 仍逐项记录真实 head 调用，即使 reservation 已支付。

此定义有两个可审计的锚点：`g=0000` 完全等于现有 `copy_only_fee`；`g=1111` 完全等于现有 memory `path_fee(depth=0)`。中间 14 项没有用免费旧树输出，也没有用猜测的 marginal head 折扣获得不公平优势。这一版能直接检验“避免继续 refinement”和“只改变某些模态输出”是否有价值；它不能单独量化逐 head 的经济节省。

若下一目标就是估计精细的 head 投资组合成本，应另立 additive tariff profile，先固定非负的 `begin/initial-physics`、各模态完整 head+codec、actor、continuation、复制和交付价格，或实际硬件计量映射，再用同一套价格比较所有新基线。旧 `1/8` 不能无依据拆成这些价格。新 profile 的结果应与旧八候选账单分开列，不追溯改写本轮 fee。

## 5. 质量与 CE：延续原科学定义，单独保存执行成本

对一个 context 的四个已经冻结的 payload，外部 scorer 计算原四个 `codec.quality`，再取

\[
R_g(o)=\frac18\sum_{m=0}^3q_m+\frac12\min_mq_m-C(g,o).
\]

静态计划没有内部随机路径。八个 context 的 pooled CE 是 `-log(mean(exp(-4 R_g)))/4`；逐模态均值、非空文字、四输出有效性、实际 elapsed 时间和全部调用数同时保留。费用在指数内；不把不同 context 的费用先求均值再从 CE 外减掉。模型训练与真实执行时间、保存完整输出的离线开销单独报告，不从单请求抽象 fee 推断速度或能耗。

所有 16 项都要完整保留，包括失败、较差结果和完全复制。固定计划可以在 train development 上比较，但不能把已使用的 eval context 再作为独立确认集；后续真正确认改进需要另备此前未观察的数据。这里先不规定事后可挑的“最优组合”，也不把候选结果并入本轮八候选 gate。

## 6. 冻结前的必要接口检查

这些是实现后的检查要求，本次没有执行：

- 对每个 `generate_mask`，真实 head 调用序列必须只包含选择的模态；四输出始终完整。
- `0000` 必须零 begin/carry/head/actor；字节输出等于原 direct-copy；费用逐字等于原 copy-only 规则。
- `1111` 的新实际初始 head 与 compose 输出应与同参数、同输入的原 root 初始四输出逐字一致。先实际生成，再比对旧 hash；不从旧树复制输出。
- 全部计划都使用相同 input availability mask、同初态映射和同 body。不能为了跳过输出 head 而关掉输入模态、改变物理轨迹。
- 支付后失败、单请求形状拒绝、输出容量和截止时间采用新的诚实 local/Colab execution 身份；不修改既有 runner 权限或假造旧 attestation。
- scorer 的目标读取必须发生在生成产物冻结以后。生成 API 和 ledger 不持有 target；新 static 结果不改旧 TRAIN_SELECTION。

该设计首先消除“与强复制策略的比较缺项”，随后才能判断值得把哪种控制问题接到自然媒体的一般递归 NDU。它不预言 16 组合中哪一个会赢，也没有把潜在成本节省当作已发生的实验结果。
