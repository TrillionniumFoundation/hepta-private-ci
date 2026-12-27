# HCSN 干细胞接口、真实事件时间与可分化角色

本文保留首次设计与对应资格的技术说明；后续三档训练、完整 latent、冻结测试及新增角色的当前状态见 [HCSN_Stem_Architecture_Audit_20261227_ZH.md](HCSN_Stem_Architecture_Audit_20261227_ZH.md)。复现命令以 [源码 README](../../tools/hcsn/rsi_stem_20261227/README.md) 为准。

日期：2026-12-27。对应 `runtime_contract.py` 与 `qualify_runtime_contract.py`。这是已经执行数值资格的 Python 研究桥；当前未接入 Rust owner 生产启动、原生日志提交、制品发布或实际效用闭环。`config.py`、`model.py` 和权重编辑器保持不变。

## 1. 基座实际要提供什么

以 `hepta-private-ci@bf0c17bac93e3cabe991dc5b399316f579554117` 为需求快照，基座的第一职责是把一次获准事件和所属流的状态变为可共享的有版本特征，再向 Cell 提供有明确语义和监督来源的数值头。是否生成自然语言取决于下游任务；现有接口没有要求基座首先是自回归语言模型或 BERT。

当前 `CellRoleV1` 的 11 个角色及原始 tag 已逐项对齐：Representation=0、MemoryRead=1、Predictor=2、Value=3、Decision=4、Evaluator=5、Planner=6、Router=7、ActionProposal=8、Plasticity=9、Communication=10。`declared_role_inventory()` 返回这些角色的制品状态；没有训练制品的角色明确为 `no_trained_artifact`，传入一个制品摘要也只显示 `artifact_declared_not_evaluated`。枚举覆盖不等于已训练能力。

### 已实现的桥接契约

| 原始接口 | 实际限制 | 研究桥的处理 |
|---|---|---|
| `shared_encoder.rs` | 每次共享输入、输出各 1..4096 个 Q24 特征；最多 4096 个 Cell | `FeatureBinding` 明确输入和输出各自宽度、schema；`SharedReadout` 只保留一个不可变 tuple，所有获准 Cell 返回同一对象 |
| `runtime_types.rs` | 旧 NeuronRuntime 输入上限 512 | `port='legacy_neuron_runtime_v1'` 超过 512 立即拒绝，不把 4096 特征截成 512，也不修改旧 ABI |
| `cell_types.rs` | drive 和 prediction 等宽，宽度 1..256，Q24 范围 [-8,8] | `export_representation` 校验两通道，不把它们当作动作概率 |
| `cell_head.rs` | action logits 1..16，另有 value 和非负 uncertainty；所有数值 [-8,8] | `HeadBinding` 绑定有序 action IDs、输出单位和 threshold；`export_cell_head` 校验范围、合法 mask、fallback |
| 共享 encoder / head 的身份 | encoder、generation、输入身份和 feature 身份一致 | `FeatureBinding` 还显式携带 weights、observation/feature/output schema、normalization、input units、objective；不同绑定不能复用本 session |
| `CellScopeV1` 与 source frontier | agent/run/principal 与 source/objective/NDU 不能丢失 | `EventScope` 按 agent/run/principal/stream 隔离；每个事件保留 frontier、input、objective 和 NDU 摘要 |
| 源中的 cost 语义 | 缺失测量不等于零 | `SharedStemSession` 实测同步 forward 壁钟；未测 resident/transient bytes 为 `None`，因此还不能伪装成完整 native receipt |

源文件对应 blob：

- `cell_role.rs`: `b199071fc551314263d1904c537c83bae3e5084b`。
- `shared_encoder.rs`: `de693d7e60bbee25ce132f63c6c93d643e65f5a7`。
- `cell_head.rs`: `43e2259fd71a000c953cad69b85f024e506de1e3`。
- `cell_types.rs`: `712fe850d16abeea3dc859827e0082bf3343c780`。
- `runtime_types.rs`: `79eb64c6dbbcb8cf09f6178352fc73c626eae2f4`。
- `identity.rs`: `5dd1c69efc956909c17662932ce08daf973c178c`；StableId V1 限 1..128 字节 ASCII `A-Za-z0-9._:-`，Generation 非零，本桥同步检查。

资格程序重算这些本地完整源文件的 Git blob 身份，检查 registry、512/4096/256/16 等限制与桥接常量一致。验证使用已审计源文件，不依赖旧摘要。

## 2. 一个共享 forward 与可分化的小头

`SharedStemSession(model, binding, projection_head=...)` 要求真实模型存在一个宽度与 `binding.output_width` 相符的投影头。原始内部 hidden 可以是 1024、2048、2560 维；交给旧 Cell 数值端口的宽度由显式投影决定，不得直接截取前 256 维。该投影的训练数据和目标必须纳入模型制品。

一次 `forward(event, input_q24, cell_ids)` 先检查 scope、schema、units、generation、特征宽度、重复 Cell 和连续序号，然后仅调用一次 HCSN。它导出投影结果、不可变原始头值和后继状态。输出超出 Q24 范围会拒绝，且不提交本 session 的时间或状态。4096 个 Cell 可以从同一个共享对象读取特征；这项共享能力降低重复 backbone 推理，不意味着 4096 个任意 Cell 之间可以共享不相关的私有状态或来源。

每次权重编辑产出新制品和 generation；新的推理 session 从明确的 checkpoint 映射或冷态建立。普通 Torch 原地编辑会被参数版本守卫发现并拒绝；版本守卫不替代真实 checkpoint 字节校验，也不能保护绕过 Tensor API 的任意内存写入。真实制品 loader 必须校验 bytes 与 manifest，owner 负责 admission、journal 和发布。

`export_cell_head` 提供的是一个明确的研究策略：先应用 owner 给出的合法动作 mask，再按最大合法 logit 产生 advisory proposal。相同 logit 使用声明的 action 顺序打破平局。uncertainty 超过 threshold、无合法动作或没有声明 calibration artifact 时，优先返回允许的 abstain，其次允许的 slow path；二者均不允许则拒绝。它不自行赋予执行权限，不用 uncertainty 编造 `confidence_ppm`，也不把这个局部规则称为全局 NDU 最优。

调用方提供 calibration artifact digest 仅表示“声明有这个制品”。本桥不读取其统计内容，不验证其独立数据来源，不认证其签名，因此结果字段叫 `calibration_declared`，不是 `calibrated`。生产 owner 仍需核验这些条件。

## 3. 缺失模态和真实事件时间

### 缺失不是零观测

`pack_projected_modalities` 接受已经获准、已投影的模态数值，而非声称已经训练好图像、音频、视频前端。每个模态必须明确给值或 `None`；缺失的向量填零，并追加对应 missing flag。观测到的全零向量与缺失模态具有不同标记。模态顺序、宽度、前端版本与 mask 位置必须进入 feature schema，32 模态、单投影 1024 维与最终 4096 维上限均明确检查。

### 当前 HCSN 时钟仍是内部时钟

现有核心 `dt_min+(dt_max-dt_min)*sigmoid(W_time x+b)` 是学习到的内部时长。默认范围 `[0.05,1]`，没有自动对应秒或微秒。仅把单元写成 ODE，不能证明它在事件停顿几小时后正确衰减记忆。

本次新增 `EventClock` 明确保留 `monotonic_micros`，检查时间不倒退、序号连续、scope/模型代际/单位一致。第一事件前的间隔未知，返回 `None`，与真实同一微秒发生的后续事件 `0` 区别处理。序号跳跃不会被当成完整连续轨迹；需上游 replay/repair 或新建 session。

`elapsed_time_features(dt_seconds, timescales_seconds)` 提供一个可选确定性前端：第一维为未知首间隔标志，其余为 `dt/(dt+tau)`。这些特征全在 [0,1]，明确以秒为单位。是否使用、采用哪些 tau，都要固定进 feature schema 和训练配置；现有核心及它的本地编辑敏感度计算不因此偷偷改变。

### 可选的物理时间多尺度记忆前端

`PhysicalMemoryBank` 提供独立的精确时间常数滤波器：

\[
\dot m_j(t)=\frac{x_{\rm hold}-m_j(t)}{\tau_j},\qquad
m_j(t+\Delta)=e^{-\Delta/\tau_j}m_j(t)+(1-e^{-\Delta/\tau_j})x_{\rm hold}.
\]

这里的 `x_hold` 是**上一事件已观测到的输入**，持续到当前事件到达。首次事件从零记忆开始，只安装第一次观测；当前新输入不被倒灌到此前尚未观测的时间区间。该零阶保持是假设，适用于有明确“保持值”语义的已编码特征；对事件脉冲或离散消息，应另设 pulse 状态模型，不能强行套用连续保持假设。

在每维输入和初态均属于 [-8,8] 时，上式是凸组合，记忆保持有界。固定相同输入时，两个初态之差乘以 `exp(-Delta/tau_j)`；最大时间常数决定最慢的收缩。多时间尺度让系统显式表达快、慢历史，但较长 tau 同时会保留更久的过时信息。这里的有界性和收缩仅属于这个固定前端，不是整个稠密 HCSN、NDU 控制器或 RSI 系统的稳定性证明。

该前端没有新增可训练的大参数，不计入三档大模型的已训练参数数目，也不替代 MemoryRead 的带来源精确存储、修订撤销与检索。是否有任务收益仍需与没有 bank、固定较短 bank、外部精确记忆进行同数据同预算比较。

## 4. 当前架构为何适合继续做干细胞实验

基于需求的优势是结构性的：共享事件计算与单元状态符合 runtime；角色头独立寻址，便于按真实标签进行局部编辑；owner/run/units 和 generation 的隔离使模型升级可追踪；解析冻结率 renewal 支持一致的流式执行与扫描；内部状态存储随层数和宽度增长，不必随完整历史长度线性增长。公开的 dense 权重矩阵也允许检查哪些参数实际被编辑。

这些优势各有成本。冻结率仿射化去掉了同层旧边界对率的即时反馈；扫描是 O(T log T) 的可移植实现，还没有融合成 O(T) 工作量内核；当前每次事件仍执行四个 dense 矩阵，不能凭 spiking 命名宣称事件稀疏跳算；共享 core 的编辑可能影响所有角色，必须保留跨角色回放和独立未来评价；默认内部最小时间步仍会使单 cell 慢记忆只有数十事件量级，不能当作开放式长时记忆。

因此，选择它作为当前三档工程候选的依据是与接口相合、可解释状态、可编辑性和可以实际运行的扩展路径。全仓“最优”仍需要相同任务、数据、预算下与现有 HCSN、仅编辑头、固定/精确记忆和合适的既有模型比较。用几十条同一任务标签训练 1B 参数不会自动产生跨角色 foundation 能力。

## 5. 已执行验证

`qualify_runtime_contract.py` 目前 21/21 通过，0 skipped，CPU Torch 2.10.0。

- pinned Rust 角色/数值限制/源文件 blobs 对齐。
- Q24 边界、先验超限、NaN/Inf、整数类型和明确舍入规则。
- legacy 512 与 shared 4096 端口区别、输出 256 与 4096 区别。
- 缺失模态与真实零观测区别。
- scope、generation、units、sequence、monotonic time 的错误隔离。
- 物理时间 bank 分段与整段 semigroup 最大绝对误差 `8.881784197001252e-16`；500 次随机事件保持有限且在 [-8,8]。
- legal mask、uncertainty abstain、slow path、拒绝、无 calibration 不编造 confidence。
- 真实两层 HCSN（2290 参数，仅接口资格、未训练）对 4096 个 Cell 单次 forward；两事件流式输出与完整序列导出的 Q24 完全相等。
- 无效输入未执行模型；无效输出未提交状态；同一 generation 中普通原地权重变更被拒绝。

重现：

```bash
/workspace/scratch/4ee13ef21c5c/py/bin/python /tmp/hcsn_stem49878/scale_design/qualify_runtime_contract.py
```

资格工件为 `runtime_contract_qualification.json`。测试身份摘要全部明确标为 qualification-only；它们不是生产签名或实际模型制品摘要。当前还需完成真实制品加载校验、Rust native consumer、owner journaling/checkpoint、真实 calibration/cost、源授权与各角色独立任务验收。这里没有把这些未接入项写成通过。
