# 一个可接现有真实调用链的有序 UTF-8 64 维配方

状态：**实施提案，尚未修改生产源码、冻结候选、格式化、编译或运行测试。** 原 Finite 实际格式化层、训练 A/B 冻结和当前 native 输入均不变。本提案只增加可明确解释的固定有序表示，不把它称作学习表示、语义编码器或 foundation model 能力。

## 1. 结论与具体配方

建议增加一个显式选择的 `plain-utf8-edge31-position-moment64-q24-v1` 配方。64 个坐标分别保存 **31 个开头字节位置、31 个结尾字节位置、长度、全串一阶位置矩**。它不使用字符串哈希作为数值特征。

沿用实际 plain profile 的原输入域：一个真实 `UserInput::Text`，UTF-8 字节数 `1 <= n <= 32768`，无 text_elements、无 additional_context、environments 为原要求的显式空列表。这里编码的是 UTF-8 **字节**，不做 Unicode 归一化、分词或字符语义推断。

令 `Q=2^24=16777216`，字节序列为 `b[0..n)`。精确坐标定义如下：

| 坐标 | 定义 | 精度与范围 |
| --- | --- | --- |
| `0..30` | `i<n` 时 `(b[i]+1)*65536`，否则 `0` | 所有 256 个字节值精确可分；0 仅为未占用位置 |
| `31+j, j=0..30` | `n+j>=31` 时 `(b[n+j-31]+1)*65536`，否则 `0` | 后 31 个字节按原顺序右对齐；短输入左侧补空位 |
| `62` | `n*512` | 沿用 32768 的固定长度分母，精确 Q24 |
| `63` | `floor(Q*M/D)`，`M=sum((i+1)*(b[i]+1))`，`D=256*n*(n+1)/2` | 全串一阶位置矩；使用整数计算，范围 `[0,Q]` |

短输入的重叠规则是配方的一部分：`1<=n<=31` 时整个输入分别出现在左对齐的前缀和右对齐的后缀中；`32<=n<=61` 时两段重叠 `62-n` 个实际字节；`n=62` 时两段刚好无重叠地覆盖全文；`n>62` 时中间 `n-62` 个字节仅进入长度和位置矩，不进入位置槽。重复坐标不能算成独立的 64 维有效秩。

这里截取的是特征的两个边缘窗口，**不会截短实际请求、完整文本摘要或位置矩所扫描的文本**。`n=32768` 合法，超过该上限拒绝可选投影而不截断后继续。空字符串沿原 plain 捕获门拒绝，所以不会出现 `D=0`。UTF-8 中的 U+0000 是一个合法的 byte0；原单 Text 条件若允许它，新配方也保留它，将其映射为 65536，从而与空槽 0 区分。最高 byte255 映射为 Q；合法 UTF-8 并不覆盖任意字节串，本配方不作全字节组合可达性声明。窗口可以切在多字节字符中间；这是明确的字节配方，不尝试将半个编码单元解释为字符。

位置矩的量化规则固定为正整数除法的向下取整，不是四舍五入、最近偶数舍入或各项分别舍入再相加。先精确累加整个 M，再只做一次 `floor(Q*M/D)`；即使同一输入被分段读取，也必须得到这个相同的整数。长度和位置槽不需要舍入。

`n<=32768` 时 `D<2^38`、`Q*M<2^62`；用 checked `u128` 累加和除法可保留明确溢出边界。位置坐标最多读取 62 个字节，位置矩只扫一遍输入，额外保留恰好 64 个 i64。没有模型调用、可训练参数或数据相关循环嵌套。

## 2. 现有两个反例在 Q24 中确实可分

旧 ByteClass64 将 A=65 与 B=66 都归入 `[64,67]`；ExactByte257 和 ByteClass64 都丢顺序。本配方的第 0 个坐标对 A 与 B 分别是：

- A：`66*65536 = 4,325,376`。
- B：`67*65536 = 4,390,912`。

因此 `A/B`、`AB/BA` 的第一坐标相差 **65536 个 Q24 tick**，不依赖浮点或极小实数差被量化保留。

`AB` 的位置矩是 `floor(65536*200/3)=4,369,066`；`BA` 是 `floor(65536*199/3)=4,347,221`。长度坐标都为 1024，后缀最后两个坐标也按原顺序不同。这些是直接代数结果，本次没有执行数值脚本或模型实验。

如需检查当前 affine head 是否能消费这点区别，可使用一个明确的解析测试模型：两个动作的第 0 坐标权重分别 `-2Q,+2Q`，bias 分别 `+133Q/256,-133Q/256`，其它动作坐标为零。A/AB 与 B/BA 的两个 logits 恰为 `(+Q/256,-Q/256)` 与相反值。所有系数在原范围内。这个测试仅证明该特定分类可以由现有数值头表达，不是已训练、已获准或已采用的模型。

### 明确保留的新碰撞

取共同前缀 `x` 重复 31 次和共同后缀 `y` 重复 31 次。中间四字节分别放 `ABBA` 与 `BAAB`：

- 前后 31 个位置完全相同，长度同为 66。
- 四字节总和相同，一阶位置权重中 A 占的位置和均为 `1+4=2+3=5`。
- 加上共同的全局位置偏移仍相同，所以全串 M、D 也相同。

两条不同实际输入得到完全相同的这 64 个数值。Q24 向下取整还可能增加其它碰撞。因而完整 `text_digest`、`user_input_digest`、`request_digest`、payload 身份必须继续保留；不能用新数值向量当原文身份或样本去重键。增加更多只读相同 64 维的 Cell 仍不能分开这一新反例。

## 3. 实际接线点已经存在

完整路径位于 `codex-rs/hepta-infer-worker-host/src/`，不是新建无人调用的 encoder façade：

1. `native_app_server.rs::run_once` 在原 final-use claim、真实 `dispatch_native_with_pre_effect_abort`、dispatch 读回和材料写入之后，持有实际 `turn_params`、`turn_payload`、`adapter_intent`。
2. 当前它调用 `capture_lexical_input_before_send(config, &turn_params, &turn_payload, &intent, plain)`。该方法检查真实 DTO 与完整序列化 payload 相等、input digest、owner generation、request/thread/client ID；成功产生没有公开构造器/Deserialize 的 `NativePreTargetLexicalInputV1`。
3. 紧接着当前 `capture_cell_input_before_send(&intent, plain)` 在 `send_authorized_turn_start` 之前，由实际 `SharedEncoderOwnerV1` 产生 batch。

最小 hook 改动是只给第三步增加同一 `&turn_params` 借用。已有 plain 标记仍由 run_once 的私有实际分支产生。新私有投影模块必须取得已存在的 lexical 观察，检查该 Text 的 SHA 与其 `text_digest()` 相等，再在原 Cell 容量门后生成新坐标。完整 intent/payload/input/owner 身份继续取自上述实际 lexical 观察，并继续与当前 intent 一致比较。

不需要扩展公开 `NativeLexicalRecipeV1` 枚举，也不需要改 ExactByte257/ByteClass64 的字段、原向量或原摘要。可以把新坐标只放在 Cell 私有输入对象内，从而避免给所有现有 lexical-only 捕获增加开销或改变旧 digest。

## 4. 新 profile 与旧身份严格分开

提议在现有公开 `NativeFiniteCellProfileV1` 上增加**一个明确命名的新构造器** `new_ordered_utf8(...)`，参数继续是实际 canonical parent artifact、ordered actions 和 consumer。旧 `new(...)` 仍只接受原 ByteClass64 parent，原 hash 输入序列和 Replay scope 逐字保留。

内部使用封闭的私有配方选择，例如 `InputProjection::{ByteClass64, OrderedUtf8Edges31Moment64}`。新配方必须有新的：

- 完整 recipe 文本和 recipe digest：固定所有位置、补位、长度分母、矩分母、floor 规则、UTF-8 byte 解释及边界。
- feature-schema digest：固定 64×i64/Q24、坐标顺序和 `[0,Q]` 范围。
- encoder feature-space digest：该新 schema + 无参数精确映射实现身份。
- finite-profile 与 pre-target-input domain；新 Replay parameter scope 用单独前缀，例如 `native.cell.ordered64:`。

输入类别也必须进入新 recipe/schema 的固定文本：原 plain native 分支、一个非空 `UserInput::Text`、无 text elements/附加 context、UTF-8 原始字节、原上限和无归一化。recipe 标签不能由调用者任意字符串指定，driver 由这个封闭内部分支产生。实际 source 身份继续绑定完整真实 TurnStart，不把“plain”升级为线程隐藏状态已封闭或人类身份已认证。该 finite profile 仍主动采用既有有限动作 output schema；新前端不扩大为任意普通会话或自由文本答案已可训练。

新构造器拒绝旧 ByteClass64 encoder digest；旧构造器拒绝新 digest。不能自动把旧 parent 权重重贴新 encoder 身份，不将旧 batch 转换为新 batch，不取消 `head.generation == batch.generation`。host 必须显式提供真正绑定新 feature-space digest 的 canonical parent。它仍是未认证的配置材料，不因此产生 model grant。

可以通过 `NativeFiniteCellProfileV1` 的 associated digest 函数给现有调用者提供新固定空间身份，避免额外的根模块 export 链。driver 采用私有封闭分支，分别只接受对应 encoder digest；不能写成“旧新两种摘要之一就行”的宽松 backend。

`NativePreTargetCellInputV1` 新增一个私有、不可反序列化的有序投影载荷，仅新分支有值。`validate()` 根据 profile 精确选择预先冻结的旧或新数值，继续逐项核 request ID、generation、encoder、input digest、feature digest、实际 vector、唯一 cell membership 和 width。后来的 target、Memory 文档或公共调用者都不能提交替换数组。

## 5. 样本与训练边界

现 `native_cell_sample.rs::read_action_sample` 已经先比完整 expected profile、调用 input.validate，再向真实 Memory owner 读取当下 Replay，核同一 private observed turn、实际 finite teacher profile、action 顺序和 request。原 sample-source digest 包含 pre-target/profile/实际 observation/answer，适合继续绑定新表示；原 physical row ID 不含 policy revision、数值 profile 或 elapsed cost，应保持原样。

同一次物理观察不能因为新配方、再次读取或 policy 更新就变成另一份贡献。`NativeCellActionSampleV1::authority()` 仍为 `DENY_ALL`；没有 Decision/value 标签、生产 ModelUpdate grant 或采用资格。

**具体尚未可直接复用的消费者是训练 B 的 retention encoder。** `native_cell_training.rs:171-173` 仍显式构造 `SharedEncoderOwnerV1(..., ByteClass64Driver)`。新有序 profile 不能只通过前端校验就被称为已可训练；该 driver 对新 encoder 会拒绝。当前 B 冻结必须保留这一事实。

若实施范围随后包括训练，另一个自然小阶段应让 retention encoder 从**同一个冻结 profile 的私有 driver 选择**构造，以实际 `head.generation().next()` 重编码相同已捕获数值。不能重贴旧 generation。需要原 train/retention disjoint、actual Memory 再读、expected recipe、full parent/action order、exact authority intent、双 task/取消/去重与 durable single-fit 门全部继续成立。Stage A 的显式 numerical-shared-feature recipe 与旧 sparse recipe 分界仍不能变成任意两域都允许。

### 32 行边界如何覆盖来源与 retention

这里的 32 是训练材料中的**总行数上限**，不是捕获 owner 的总槽数：原 `prepare_finite_training_material` 先 checked-add `training.len()+retention.len()`，要求两组均非空且总数不超过 `MAX_ROWS=32`，因此每一组至多 31 行。原 capture 可有更多记录，但不能在这一片里把它们全装入一次训练。

原代码在同一 capture 锁内按先 train、后 retention 的固定顺序取得行，使用同一个 BTreeSet 拒绝跨两组重复 request ID，并对每行比较同一 owner 的完整 profile；锁释放后，`read_current_sources` 顺序重读这同一组至多 32 个 private Replay handle。`LiveSources` 此后保留该固定行集合，每次使用再次读取全组并比较实际 sample/cut，不从调用者重新取一份不同列表。这些是有序的多次当前读取，不是一个跨 Memory、权限与 journal 的原子快照。

C2 只将原 retention 的 `ByteClass64Driver` 替换为从这同一个 profile 构造的封闭 driver；train 保留原 pre-target parent-generation batch，retention 的 parent batch 也不变，candidate batch 则用同样冻结数值、原 request/input/encoder 身份和真实下一代重编码。所有行必须匹配同一新或旧配方、parent 和动作顺序，不能让旧 train 与新 retention 混合。读取时的完整 `numerical_binding(profile)`、source scope、request generations 和完整 parent 对比继续使用，不能仅检查“某个允许的 digest”。

每个有序输入新增 512 B 数值载荷，单份 32 行材料至多多持有 16,384 B（可能通过共享 Arc 保留）。这不增加 32 行限制，也不放宽原 learner 的 1 MiB dataset 上限、32 行 selection、source read timeout 或 fit 成本门。原授权读取、撤回竞态、两个 task 的持有/释放与 durable attempt 语义完全独立于表示扩展；C2 要通过原真实两请求测试验证配方和 retention 的一致性，不以这个设计推断已编译或已执行。

本提案不修改 A/B，不把未来接线的预期当作它们已支持的新能力。

## 6. 容量、失败及默认行为

旧 Cell 预算按每记录 `(257+64+64)*8=3080 B` 保守计费：两个既有 lexical 向量加 batch。新分支另保留 64 个 i64，所以下界为 **3592 B/记录**，256 条为 919552 B。这是保留的数值 payload 界，不是进程 RSS；Arc/容器元数据、parent、短期 copies 和 caller 取走的副本仍需原合同限定。

Cell rows/bytes 门在新投影计算和分配前检查。此前独立 lexical 捕获可能已经计算成功，它有自己的预算，不能据此声称 Cell 拒绝时整个 turn 没有计算。旧 profile 数值预算不变，新 profile 按固定额外 512 B 计入；同一 owner 仍只有一个不可变 profile，不能混合后低计。

新计算只有显式新 profile 才执行。任何新投影错误、缺少原 lexical observation、文本绑定不一致、容量不足或 checked arithmetic 拒绝，都沿现 `capture_cell_input_before_send` 的 optional-refusal 分支，不改变原独立授权发送、不重发 teacher、不制造一个可用 input/sample。原 lexical/config/dispatch/final-use 既有错误合同不在这片中改写。

成本记录应单独说明 input bytes scanned、position reads、位置矩项数、64 坐标、额外保留字节、计算耗时；它不是 pre-target 时间戳证明、工作计费或已完成教师证据。完整物理调用顺序才建立 pre-send 边界。

## 7. 最小候选路径与自然阶段

以下是实施范围提案，不是已经存在的 patch，也没有预称最终行数。

| 阶段/路径 | 实际改动 | 可验收行为 |
| --- | --- | --- |
| C1 新 `native_ordered_input.rs` | 私有 fixed recipe/schema、整数投影、sealed 数据/成本 | 对真实 Text 的固定有序数值；本身没有公共 raw→verified 构造器 |
| C1 `native_cell_input.rs` | 新显式 constructor；私有配方/driver；input validation；按 profile 计算容量 | 真实 SharedEncoderOwner 在原发送前产生绑定新 parent 的 batch |
| C1 `native_app_server.rs` | 原唯一 hook 多传同一 `&turn_params` | 不改请求 payload/schema、授权、dispatch、发送/恢复顺序 |
| C1 `native_cell_sample_tests.rs` | 原 component fixture 中补新 recipe/counterexample/跨域/预算 controls | 原样本原型继续 current Replay，不能由冷 JSON 铸造 |
| C1 `native_app_server_tests.rs` | 同原 Agentd→真实 worker→mock transport harness 的新显式 profile 对照 | mock 在发出任何目标之前能观察到新私有 batch；请求数不因容量拒绝增加 |
| C2 `native_cell_training.rs` + 原训练 helper 测试 | 只有获准后，retention 构造改从 exact profile 选择 driver | 新表示的 candidate-generation retention 真正执行；不能仅重标 batch |

C1 已有真实调用者和原 sample consumer，能作为独立、可编译且可审的有限前端阶段；不需为凑接口造新全局 owner。C2 不借 C1 或原 A/B 的格式/编译/测试资格。

### 拟定意义测试，不增加外部模型调用

1. **精确坐标与旧反例：** 原实际 owner/pre-send 路径输入 A、B、AB、BA，断言上面的精确 Q24 差异；旧 ByteClass64 对照仍相同，新 profile 真正不同。不是只测一个公共 pure helper。
2. **新残余碰撞：** 对相同31前后缀中间 ABBA/BAAB，断言数值相同但 text/request input 身份不同；防止未来误把表示声称为无损。
3. **域/代次/配置控制：** 旧 parent 配新 constructor、新 parent 配旧 constructor、teacher action permutation、generation 不匹配、builder 重配之后实际 driver attachment 均拒绝。保持原相应断言。
4. **真实发送前与 optional 拒绝：** 原 transport fixture 在首个 teacher event 前检查 private batch；新数值 bytes cap 不足时不留 sample、不增加 provider 请求次数；正常原发送/终态仍按原流程完成。
5. **边界：** 1/31/32/62/63/32768 字节、UTF-8 多字节被位置边界切开、byte0 与 padding 区分、空/超限输入沿原已定义拒绝；不以字符数替代字节数。
6. **若落 C2：** 同原真实两请求 fit/retention fixture 使用新 parent/recipe，断言原 Candidate、实际变化、cold readback、双 task 取消/去重。不是新的原生或模型实验计划，也不自行执行。

## 8. 证据与资格

`SOURCE_REFERENCES.json` 记录实际源身份。新读回的 lexical 14,435 B SHA `191eea1998b99906325e7d0a47dbda2172921b116f769b43baef826dd22bea96` 和 sample 4,876 B SHA `fa62bcc08c6658459c9bb75c15c695003b704217b0e96efac248b75b36e80442` 均从原 formatter 持久目录按原文件读取；全文读完，并从带行号返回恢复原字节后逐 SHA 核对。

`native_cell_input.rs`、`native_app_server.rs`、`native_cell_sample.rs` 三个复用实体均与原 Finite actual manifest `9ecf0a9cd815d2a1fe2a30d392174d362b8594d9899145a77b7c0bcb27bee546` 精确相等；训练 B 文件是另列的 prefmt v2 source-only 依赖，不混作已格式化 Finite 文件。对本提案未跑任何 Rust、formatter、Cargo、模型或数值脚本。待 root 决定实施范围后，才在独立目录形成真实 patch 和相应源审/native 队列。
