# Strict SourceSet 原始训练 owner：独立 durable profile

父基线：`61361a05ab7e5f57e301d2472ac258a83ff66c62`。
本文记录设计和可检查的静态界限；本文件编写时尚未执行本阶段原生资格。
原来的 raw owner 资格与本阶段新增源码分别记账。

## 1. 这次闭合的代码切面

原来的单来源 raw owner 显式拒绝 moments、SourceSet 和 strict retention。
它不能在保持真实语义的同时接受多来源训练材料。
新增 `CellHeadSourceSetTrainingJournalV1` 只接受实际私有
`new_for_action_only_source_retention` learner：

1. 从这个 learner 读取实际规范化后的全部 contribution、完整训练行、全部
   Gram/RHS 和实际保存的 holdout `row_sources`；调用方不能用另一套组替换。
2. 绑定独立的 grant 列表以及每个 grant 的训练/holdout 行与 context 覆盖。
3. 对每个原 grant 单独执行 admission 读取，并在消费前再次读取和比对。
4. 实际 `propose`、原始 attempt、普通 artifact、completion 验证、编码和
   写入都位于强制 `with_model_update(... consume ...)` 闭包内。
5. 冷启动只恢复已保存事实；`AdmittedUnknown` 不能发新 permit 或再次拟合。

新增类型没有 `Deserialize` 到可信 Statistics/SourceSet、私有
SharedFeatureBatch、learner 或 live permit 的通道。

## 2. 来源 context、用户和 grant 是三种不同东西

规范化 context 包括源 scope、头 scope、父 artifact、feature binding、route、
action semantics 和 target recipe。它是内容与解释的身份，**不是用户身份，
不是 Memory grant，也不能证明调用方声明的来源归属真实**。

新 API 最多 16 个规范化来源和最多 16 个原 grant，是两个独立上限。一个 grant
可以覆盖多个 context；一个 context、甚至同一行可以同时需要多个 grant。
每个 grant 的 `(owner_id, authorization_id, frozen_frontier, rows)` 都进入
owner header、完整 use 和材料 envelope。每个 grant 必须非空；同 grant 内
重复 `(Training/Retention, row_id)`、未知行、错误 context、未覆盖行、重复
grant 拒绝。完整 grant cover 最多 `16 × 512 = 8192` 项。

数值验证只能证明“声明的完整行集得到覆盖”。**真实 source adapter 必须独立
认证原归属、完整的共同授权集合、当前策略、撤销、期限和固定源切片**。若 grant
A 自己覆盖全部行，移除仍然必需的 grant B 后数值 cover 仍完整；本阶段测试明确
构造这个例子，再由 fixture 的原始完整授权策略拒绝。没有把 cover hash 等于
某个 caller 字符串当作生产权限。

fixture 以实际原 owner 产生的私有 feature batches 构造数值输入，并用明确的
受信测试管理者写入独立授权文件。新 context 仍是声明的测试分组，测试管理者
不是生产 Memory/AuthorityRegistry 实现，不证明真实跨用户训练。

## 3. 冷数据不能把任意矩阵升级为可信统计量

冷 codec 接收的是描述性的 JSON。它依次执行：

- 原 strict dataset 的固定 domain、canonical bytes、父头、scope、代际、
  feature hash、one-hot targets、完整 request 和数值 budget 检查。
- 从每个 contribution 的完整原始行逐项重算 i128 Gram/RHS，再逐项比对保存的
  矩阵；按原 statistics 规则重算行 content digest、context 和完整 contribution
  digest。即使攻击者修改矩阵后把 contribution、union、group、dataset、base
  和 use digest 全部重新计算，仍不能通过标量矩重算。
- 从规范化 contribution 重建完整 union 和 row membership，拒绝少行、重复
  row ID、错误输入/内容承诺、错误维度、来源解释不一致或不规范的顺序。
- 每个 strict group 必须指向当前规范化后的完整 contribution digest，并从实际
  paired holdout 内容重算组内承诺。每个来源非空、全部来源出现一次、每个 holdout
  行出现一次。旧 shard 或撤回前的完整 contribution digest 不可复用。

保留原数值规则：训练内部相同 input 配不同 row ID 合法，代表重复权重；训练
row ID 不可重复。所有 holdout input 彼此不重复，且排除全部训练 input 和 row ID。
重复输入不是新增独立信息或新增 PoUW 的证据，奖励层仍需要自己的归因规则。

等价分片、来源顺序和 grant/行列表顺序规范化后不改变完整 use。改变训练归属或
holdout 分组会改变相应承诺、strict base 和 use，原 grant cover/lease 不能沿用。
原数值 dataset 的行顺序语义保持不变，没有把任意训练行重排静默改成相同输入。

## 4. 独立预算及完整 JSON 上界

新 `CellHeadSourceSetTrainingBudgetV1` 两个字段均可调小且至少为 1：

| 字段 | 硬上限 | 内容 |
|---|---:|---|
| `maximum_material_bytes` | 16 MiB | 完整材料 JSON 及返回 retained Vec capacity |
| `maximum_frame_payload_bytes` | 64 MiB | 一个 canonical admission 或 completion payload |

二者进入 owner/header/use 身份，改变任意字段会拒绝旧 journal 的冷解释。不是在
raw 1 MiB / 8 MiB API 上加例外，raw 常量和拒绝 guard 保持。

### 4.1 矩阵本身的最大组合

原数值约束为 `d ≤ 64`、`p = d+1 ≤ 65`、`a ≤ 16`、`a p ≤ 1024`，
训练最多 256 行、holdout 最多 256 行、规范化来源最多 16。
每个来源和 union 都保留 `p² + a p` 个 i128。整数枚举最大值在
`p=65,a=15`，是 5,200 项；17 套为 **1,414,400 原始矩阵字节**。
这已经超过旧 raw 1 MiB，因此旧 owner 材料上限不能直接挪用。

但矩阵字节不是 JSON 最坏值。Q24 feature 的绝对值最多 `2^27`，所以每个
Gram 元素绝对值最多 `256 × 2^54 = 2^62`；带符号十进制最多 20 字符。
每个 RHS 绝对值最多 `2^59`，用同一 20 字符界限保守覆盖。

`material_bound.py` 单独枚举合法 shape 并累加 canonical JSON 的保守上界：

- 矩阵：每项最多 20 数字字符加一个分隔符，另加数组括号。
- contribution 与 union 共最多 512 个完整三 digest 行承诺；一个 32 字节 digest
  的 JSON 数字数组最多 129 字符。
- 最多 256 个 paired holdout 行承诺、16 个 group 的两个 digest。
- 每个来源三条 StableId（每条最多 128 ASCII 字符）和全部 scope/interpretation
  digests；32 KiB 已超过这些固定字段的上界，另给其余字段 64 KiB 余量。
- 原 numeric dataset 保持原 1 MiB 硬上限，嵌为 JSON 字符串按最多二倍计算。

所得完整材料界限小于 **5 MiB**；16 MiB 是明确的宽松硬上限，不是实测 RSS。
新的回归使用实际 owner 生成 `d=64,a=15` 的 512 行、16 个 normalized sources
及 16 grants 各覆盖 512 行，验证完整材料超过 1 MiB、严格容量边界以及少 1 字节
拒绝。大材料测试只 preview/冷验证，不拟合大模型。

### 4.2 完整帧还必须包括 grant cover 等数据

保守地直接用 16 MiB material 硬上限再按二倍字符串转义计费，另加：

- 最多 1 MiB 的普通父 artifact 字符串（按二倍）；
- 原 request decoder 最多 131,072 字节的 canonical request（按二倍）；
- 最多 8192 个 `(kind,row,context)` cover 项、16 个 grant owner/authorization/
  frontier；这些不在 material 的矩阵预算里，必须额外计入；
- feature binding、17 份 source/model readback、字段名、标点另给 64 KiB 余量。

这个 admission frame 保守界限小于 **40 MiB**，低于 64 MiB 上限。
completion 不含所有输入材料，包含最多 1 MiB 的普通 artifact 和原 request
允许的最多 1024 参数名及固定 receipt 字段，同样低于该上限。

预算约束逻辑写入长度、预先检查的请求扩容及返回 retained Vec capacity。
allocator 扩容后 capacity 会再次校验；allocator 自身超额配置、serde 解析临时
对象、admission/status clone、两帧整文件读回、矩累积/验证 CPU、I/O 和 solver
全过程 RSS **不在这两个字段承诺之内**。执行宿主仍必须施加独立总内存和 CPU
限制。没有把 construction/cold validation 成本冒充 proposal 内省掉的 BP 成本。

## 5. 原始两帧存储与 raw 兼容性

将已有的锁、header、frame、witness、丢 ack 恢复和已确认历史先验检查提为私有
`frame_store::Store<P,W>`。profile 只提供独立 header magic/domain、owner bytes、
frame cap 和冷状态转换。物理协议仍最多 admission/completion 两帧：

- raw 使用原 `HPTCTB01` 和所有 budgeted-raw domains；
- strict SourceSet 使用新 `HPTCSS01` 和 strict-source-set domains；
- 两个 profile 都不能冷解释另一 profile 的文件或 completion；没有自动 fallback；
- 只有完整原帧可以在 lost-ack 后补 witness，不能合成训练结果；
- 已确认历史缺失时先拒绝，之后才允许处理未确认尾部；
- 失败 constructor 不产生 permit；文件/witness 路由仍由原宿主负责，复制文件
  不等于转让原 owner。

共享 completion 验证保存原 request、frozen readouts、普通 artifact、精确错误/
NoUpdate 与 `DENY_ALL`。冷读验证保留事实的内容一致性，不重新求解 ridge，也不
重新执行逐组 SSE 评估，更不是证明物理训练已经发生。它得到 profile 的冷验证 retention 行数，不依赖单来源
raw supervision 去猜 SourceSet。整个原 Neuron 包必须回归，不能把旧 412 项资格
直接授予本次共享 core 改动。

## 6. 明确没有闭合的事项

本阶段只为 strict 数值 profile 增加可恢复的原始 attempt owner。仍未证明：

- 生产 Memory 对全部 source/holdout 原归属与共同授权集合的适配；
- 生产 ModelUpdate adapter 对这个新 profile 的真实授权和消费资格；旧 raw
  adapter 不会自动获得新 profile 权限；
- 多个独立 source owner 与 model owner 之间跨主体的原子撤销事务；
- preview 之前的 source 读取/处理权限。preview 已经会读取、编码和冷验证材料，
  宿主必须预先有覆盖这些操作的权限；晚到的 grant 不能追溯授权；
- 跨用户、未知任务泛化，长期遗忘，物理训练工作证明、PoUW 结算，adopt/finaluse；
- 神经回路搜索、新 foundation model，或者替代 BP 的端到端速度优势。

这些限制保留为后续真实接线和实验要求。`DENY_ALL` 的训练 artifact 仍不能仅凭
保存成功成为执行能力或获得奖励。
