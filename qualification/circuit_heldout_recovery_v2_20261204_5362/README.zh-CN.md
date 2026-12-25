# Circuit 留出评估：恢复版本 v2

## 状态与恢复来源

这是 **新实现的 recovery-v2 源码**，不是旧四文件的逐字恢复。

- 本地工作区：`/tmp/hepta-circuit-heldout-recovery-5362-v2`。
- 固定基线 commit：`7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4`，tree：`8055cd69ec177f91fd59db3125b43a9e3996e8ca`。
- 原临时工作区丢失，保留的旧审阅摘要和旧哈希不能恢复完整正文。这次从上述固定原源码 API 和幸存的设计/独审记录重新实现。
- 旧清单 `eacdf9f4e1b902863ca9ddaacca7c1e11e625f0d606ae618055020d14bf83fd7` 仅作损失背景；本版不继承它的内容身份、审阅结果或任何测试资格。
- 本版尚未格式化、编译或运行 native 测试。唯一的后续 native gate 由 root 协调；本任务未增加计算任务。
- 新源码精确身份以同目录 `source-review-recovery-v2-test-v3-before-format.json` 为准。每份完成文本即时 create-only 备份到 desktop 的 `/home/qian-qi/hepta-circuit-heldout-recovery-5362-v2`；较早备份保留，不覆盖。
- 基线尚未包含后续 61361 durable/source-set 栈。合入该栈时必须逻辑合并 `lib.rs`，不得以此旧基线文件覆盖新模块。其他三份是新模块。

## 本切片实际做什么

`evaluate_cell_edge_holdout` 接收四份完整冷 artifact：NoChange 原 parent、Direct 候选、ReLU 候选及固定 upstream；接收带完整 action logits 和 value 目标的留出行，以及各候选训练和优化 retention 行的**完整声明排除集合**。执行固定三个路径，不做选择、拟合或自动采用。

| 路径 | 实际使用的内核 | 必须保留的身份 |
|---|---|---|
| NoChange | 独立创建的原 SharedEncoderOwner + 原 CellHead | parent 的 encoder、generation、Cell ID、完整冷 artifact |
| Direct | 独立 base owner + 实际 CellEdgeEncoder Direct + 冷候选 head | 从真实 edge constructor 派生的 encoder 和输出宽度 |
| ReLU | 独立 base owner + 实际 upstream head/ReLU 拼接 + 冷候选 head | upstream 原 bytes/head、base identity、edge identity、输出宽度 |

候选必须与原 parent 同 Cell、同 action width、恰好下一 generation。uncertainty threshold、bias、原特征上的 uncertainty 权重冻结；扩展特征的 uncertainty 权重必须全零。每份 artifact 经原 canonical codec 完整冷解码，不接受调用者替换的 head digest。

每个路径都会调用一次工厂。一个路径 setup 或逐行失败不阻止其他路径；每条输入均保留观察槽。只有全部行成功且无 abstain 时，才提供该路径完整 metrics。真实 abstain 的 logits、value、uncertainty 和动作摘要仍完整保留。

三个路径的共同 base-feature 前缀使用各自实际返回的 batch 计算摘要，再逐行相等比较。相同的声明 encoder digest 不能掩盖实际 feature drift。任何路径缺失完整 metrics 时，整体比较标记 Incomplete；全部成功但前缀不一致时标记 Binding。逐路径数值结果保留，不把不公平对照标记为完整比较。

## 前置边界与内容绑定

在任何工厂或 forward 前，检查所有借用输入和全部留出行：

- 1–256 行；1–512 条声明排除项；每个原 artifact 不超过原 codec 的 1 MiB 界限。
- 输入向量使用原 1–4096 项、每项 ±8 Q24 界限；目标必须恰好包含全部 action 和 value、每项 ±8 Q24。
- row ID 唯一，scope、semantics、row/source/exclusion digest 非零。
- 与任一声明训练/优化 retention 项的 row ID **或**实际 input digest 相交即拒绝；换 row ID 不能绕过相同输入检查。
- 原 base width、扩展 ReLU width 均至多 64；保持代际、宽度和 uncertainty 约束。

完整 input binding 包含 profile、evaluation scope、action semantics、固定顺序四份 artifact 的实际 bytes hash、完整有序排除集合、有序 row ID/source digest/实际 input digest，以及每行全部有序目标。行顺序变化也产生不同绑定；没有排序后冒充同一次执行。

实际发送给 owner 的 request ID 为 input binding + 固定 path 名 + 行号，最大 90 个 ASCII 字符。它们按 path、row、scope 分离。完全相同的评估重试会使用相同 ID；本切片没有把 request ID 当作硬件新执行、远端去重或防重放的证明。

## 成本与指标

记录三路径每个 setup/行的失败、实际 base-owner attempt、下游 head attempt、实际 edge 的 upstream/call/失败计数与输出规模；下游 affine products 是尝试完整 head 形状的上界。失败到一半不能解释成已执行了上界中的全部运算。

指标包含 action argmax 一致数、**全部** action logits 的 Q48 平方误差和 value 的 Q48 平方误差。相等最大值使用最早 action 下标。任何失败或 abstain 都不输出完整指标，没有通过过滤困难行改善分数。

墙钟覆盖 preflight、工厂、构造和执行；各路径和 edge 时间存在包含关系，不能相加成为 CPU 时间。这里未测 GPU、RSS、网络、获取 teacher 数据、历史拟合/搜索、候选全部试错或远端生命周期成本。宿主还必须给实际 driver 设置 deadline 和并发预算；Rust trait 调用本身没有硬件计费或中断能力。

## 八项新测试源码

测试是明确的 authored 数值夹具，不是真实用户 B 或外部 foundation model：

1. 原 `select_cell_edge` 和 FP64 ridge 实际拟合 `x=-1,0,1 → |x|` 的 Direct/ReLU 冷候选；再用独立三 owner 对 `x=-2,2` 留出前向。完整动作/value、原父/Direct/ReLU 的精确 SSE、独立岭方程期望及实际成本逐一核对。
2. 首行有效、后行非法/训练或优化 retention 重叠/目标宽度或范围错误/输入超限/重复 ID/缺 source/行数超限全部在工厂前拒绝；旧 generation 或 uncertainty 偏移也拒绝。
3. 实际 driver 在第二行拒绝时，三个路径仍各留下两行，失败调用计数保留，完整 metrics 全部缺席。
4. 更换 canonical upstream 原文导致 ReLU 实际构造 identity 与候选不符；原/Direct 仍执行。独立工厂拒绝也不短路另两路径。
5. 第二个真实 base driver 改变输出但沿用同一声明 encoder，逐路径可有完整 metrics，整体仍必须报告前缀 Binding 失败。
6. 三 head 的实际 uncertainty 导致 abstain，所有完整输出保留且不产生完整 metrics。
7. scope、行顺序、value 目标、source、实际输入及排除项改变均改变内容绑定。source-test-v3 另对全部三个路径断言：非零 value 目标精确增加 value SSE；非赢家 action 目标精确增加 action SSE，而 action argmax 一致数保持。比较整个 metrics 对象，避免只测内容绑定而漏掉指标分量。
8. Driver **实际收到**的 12 条请求与 observations 中 request ID/input digest 逐一一致；两个 scope、三个路径的 ID 全部区分且长度受限，NoChange 数值输出不受改 scope 影响。

原数值控制的独立岭解为 Direct bias=1/2，ReLU 的 `(x, ReLU(x), bias)=(-2,6,7)/17`。本版测试源码使用该解的 Q24 舍入结果和实际 kernel 输出比较。测试尚未运行，因此这里说明验证目标，不宣称结果通过。

## 明确未闭合的原目标

本模块只给有界、实际调用的数值对照。它没有认证 caller 提供的排除集合是完整的，没有证明语义标签正确、持出样本独立、未经调参窥视，也没有认证 source 是不同用户、真实 teacher trajectory 或真实 owner grant。

工厂仍由宿主提供原 `SharedEncoderOwnerV1`。显式 identity 构造不认证真实模型、硬件或来源；测试使用受控 driver。真实 backend 的宿主验证及采样权限是另一个边界。

结果只可通过 runner 构造，authority 永远 DENY_ALL；没有序列化重铸权力、签名、source relation、ModelUpdate、selection/adopt、final-use、链上支付或 PoUW 接口。实际三路径数值通过也不能关闭跨用户收益、全局 foundation model、自动结构发现或公共奖励的 blocker。

## 集成范围与剩余 gate

仅新增三个 Neuron 私有模块文件，修改 lib 的模块与显式导出。无 Cargo/Bazel 依赖变化，无生成资源；原 `defs.bzl` 的 `src/**/*.rs` glob 覆盖新增源，原 pretty_assertions 已存在。

源代码静态核查和 `git diff --check` 已完成；还需新版本独立审查、root 合入当前栈时检查 lib、仓库规定格式化/Clippy 及唯一有界 native 测试。不能以旧失败/成功记录替代本版 gate。
