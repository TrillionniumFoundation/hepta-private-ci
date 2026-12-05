# Hepta LocalRead 原 journal 导出的独立源码审查

结论：**在下述实际读取、身份和依赖范围内，未发现新增的确定静态阻断。可进入明确组合后的原生资格队列；不是编译、测试或跨库运行通过。**

本审固定 `local-read-chain-profile-source-v1/hepta-export-stage-v1`：manifest 7,900 B，SHA-256 `db7531b63682ba7dda09ecd1867fe182fff879c42b4e4ed1c6bf0eaaedc62552`；完整补丁 29,508 B，SHA-256 `724489f3f908071fe315059316ffe0b330ccf6e8b5d3cc570026a61036b52315`。没有编辑作者源、执行作者脚本、Rust formatter、Cargo、项目测试、模型或外部工具动作。

## 1. 实际范围与可复核身份

已全文读新 export、wire、test helper 三个正文、六个旧路径完整增量、作者说明；补读整个原 `positive()` 实际调用块及既有两 episode transport caller。对原 Neuron journal、types、dual completion、普通 completion、dense artifact codec 完整读取；storage/codec 的确切读取范围列在回执，不把选段称为全库审查。

9 个 after 与 6 个 before 的大小、SHA-256、Git blob 全部吻合。六个前像另与 Root V4 的实际 source body 和 recorded map 逐字相等；三个新路径不在该 recorded map。这是 V4 记录输入的缺席检查，不外推未物化远端整仓。独立用标准库从前像重生完整 unified diff，与作者补丁逐字相等；再按每个 hunk 的原始行号和完整旧上下文回构全部 after，无搜索、fuzz 或 offset。

实际增量 **530 行增加、1 行删除**。唯一删除是原测试中直接 `drop(handle.take_original_journal())`，由同 journal 的历史读取替换。五个旧生产文件没有删除原行；旧 Ordered exporter/wire 两个完整正文保持 V4 原身份且不在本片。原测试的 52 个 assertion 起始行按原顺序保留，全文检查还核对了它们的上下文。既有 test body 因新增 await 和读回步骤不是字节相同；不能用“所有旧函数体不变”覆盖测试。

## 2. 新 context 来自实际 LocalRead attempt

入口是实际 `NativeFiniteTrainingAttemptV1`。它检查私有 `MaterialSources` 的分支，仅 `Local` 可创建新 context，原 finite ByteClass/Ordered 分支返回 ContextMismatch。不是以相同 64 维或调用者提供的摘要选择配方。

`LocalSources::candidate_export_context` 先调用既有完整 `require_preview`，比较 request、完整 parent、binding、supervision、source context、数值 input recipe 和来源 owner/authorization。新增条件还要求原 Dual fit profile、64 输入、3 动作、实际 LocalRead encoder、有序动作 `[read_primary, read_backup, stop]`，以及原 canonical dataset 不超过 1 MiB。这里不会放宽旧 sparse 或 Ordered 域。

context 保存完整经过 journal 预览验证的 inputs 和原 SourceCut，包括 canonical plan、训练/retention 行、身份和标签字节。字段不能由外部构造，没有 Deserialize；Clone 复制的是历史数据，没有生成 SharedFeatureBatch、许可或 current lease。其 `authority()` 恒为 DENY_ALL。一个 clone 可另持有原有界 payload，不能据每个对象的限额宣称进程总 RSS 有界。

原 source cut 是逐条 current Replay 读取后的保守集合。导出不把它升级成 Memory 与 ModelUpdate owner 的原子快照，也不让旧的 source authorization 成为当前用途许可。

## 3. 原 journal、完整 owner 与候选因果

新 async reader 使用同一 executor semaphore 的 `try_acquire_owned`，随后在原 blocking pool 持有 slot 和所传 journal。内层 read 的成功或拒绝都把该同一 journal 放回 readback；没有打开替代路径、重新拟合或制造 live permit。future drop 可能让 blocking 工作继续；外层 capacity/runtime/join 错误不会保证返还 handle，也不等于原 journal 回滚。调用者仍须按原宿主规则找回原文件与独立 witness，不得重建新 attempt 当作重试。

实际 journal 的 `readback` 先 `require_healthy`，读取原 witness 当前 anchor；核 request 的规范编码指纹及原 attempt id。storage header 绑定完整六个 original-owner 字段，cold admission 再用完整 owners 和 inputs 重算 use digest；这补足新 export 没有逐字段重复检查 training_owner 的地方，不是只看公开 proposal 名称。

新 `require_context` 比较完整 inputs 与原 preview，而不只比较 dataset digest；另逐字段比较 source owner、authorization、revision、frontier、authorization digest、use digest，及实际 ModelUpdate owner、authorization、use 和非零 revision。model 许可在 preview 后才可能获发，导出无需假设 preview 已保存一份“当前许可”。此处所用是 admission 的原历史读回。

只有原 completion 的 `Candidate` 可以成为 packet。Empty、AdmittedUnknown、NoUpdate 和原错误各有独立返回；后两者不能带 artifact。candidate 必须与同一 journal 的原 dual evidence 相等，receipt/certificate 必须是原 Dual/整数证书域，parent/candidate semantic digest 和 artifact hash 相符。所有观察上的 authority 均不得 grants_any。

另核 parent/next 都是 64/3、cell 与 encoder 相同、generation 恰加一、value/uncertainty 的完整权重尾部和 bias 尾部不变、abstain threshold 不变，动作参数实际发生变化。这保留完整 affine head 的意义，不把只加 generation 的旧权重包装成新候选。

原 completion validator 已核完整 request/dataset/parent、真实 fit 标记、两次 retention 计数、原 budget、changed_parameters 和候选 artifact。cold dual decode 还重建原 statistics 并调用原整数验证器，验证精确 objective bound 与原计划。**冷读没有重跑浮点求解或 retention 评估，也不证明当前权限、生产发行方或已采用。** 原 writer 的执行历史仍是宿主可信边界；搬运 packet 不能远程认证这段历史。

## 4. JSON、framing 与域隔离

新 magic 固定为 `HQLX0001`，checksum 域固定为 `hepta.native.local-read-candidate-export.v1\0`。四个 section 分别是 canonical metadata、binding、原 parent artifact、原 candidate artifact，长度各为大端 u32；完整 prefix 连同所有长度和内容进入 checksum。固定域加已 framing 的单一 byte string 不存在可变字段拼接歧义。它仍只是内容完整性摘要，不是签名或来源证明。

上限独立为 metadata 16,384 B、binding 8,192 B、两个 head 各 1,048,576 B；总 wire 上限由 `8 + 4×4 + 16,384 + 8,192 + 2×1,048,576 + 32 = 2,121,784` 得出。JSON writer 在 extend 前 checked_add，超界拒绝；frame 对每段非空、每段限额和总额复核。这只是 wire/payload 上限，head 临时缓冲、dataset clone、journal 和并发调用的资源不都包含在这个数里。

新 metadata/binding 用固定 Serialize struct 字段顺序，经 `serde_json::to_writer` 产生紧凑 UTF-8。parent/candidate 直接用原 `CellHeadArtifactV1::to_bytes()`；原 codec 保持 profile、字段次序、StableId/Generation 验证以及 `from_bytes` 后重序列化逐字相等的规范要求。没有把 head JSON 改成新的宽松解析格式。

LocalRead binding schema 是 `trnm.cell-q24.local-read-binding.v1`。此 profile 明确规定 recipe_digest 与 feature_schema_digest 同为 `local_read_state_feature_schema_digest_v1()`；原函数实际包含配方文本、固定 instruction、canonical JSON 键序/空值/重复约束、64 维和两个字节上限。encoder 则是不同的 feature-space 摘要，另外绑定 identity-64、onehot18 和禁止 generation retag。不是把 Ordered recipe 改名。

metadata 保留原 source profile、完整 source-use context、数值 binding、action/target law、dataset 与 canonical artifact 摘要，四个跨边界声明固定 false：current_authority、adoption_permission、transported_training_history_verified、task_utility_verified。packet 不包含全部 dataset、witness 或可独立认证的历史；接收者只能把这些元数据当未认证声明，再自行执行原 current/selected-owner/adoption 门。

## 5. 真实测试接线、预算与 cold 范围

新增测试代码没有新 `#[test]` 或新的模型调用。它接入原 `actual_two_local_states_reach_original_dual_fit_with_exact_source_and_model_use`：两个真实 L1 只读 episode、两个 mock-provider 回复、两个原 FinalUse claims，实际形成 Observed 类 2 和 8 的不同数值输入，再经同 source owner、真实 current Replay 与 ModelUpdate fixture进入原拟合。没有直接构造 private join/export、注入解析设计权重或改变原 fit/retention 门。

新控制使用已有另一个真实 prepared request 的 context 读取当前 journal，要求 ContextMismatch 且同 journal 可取回；正确 context 随后读取实际 Candidate。原 model registry 的撤回发生在导出之前，所以断言的是撤回后仍可读历史、且 DENY_ALL，绝不是撤回后可继续采用。

packet helper 解码 actual exporter 的返回字节，核 magic、独立 checksum 域、四段边界、原 parent/candidate 全字节、LocalRead binding、训练/retention 计数及四个 false。它是受控产物的断言 helper，不是面向任意恶意 packet 的生产解析器。

之后 cold 打开原 journal，用保留在同一进程中的 private context，要求整个 packet 逐字相等。保留原文件内容不变及再次 prepare 同 attempt 被拒的断言。这里并未从 JSON 冷恢复 live context/capability；也没有取消/丢失 ACK 的新增并发实验。

原损失断言仍明确：训练行 stop 可超越 primary，但 heldout/retention 行仍是 primary 大于 stop。只能说该夹具原损失降低并通过原 retention 条件，不能说任务已学会或外部 holdout 胜利。所有这些仍是**测试定义 NOT_RUN**。

## 6. 后继边界与审查结果

本片的具体 non-test 调用链是 actual attempt → private Local context → 原 executor/journal → typed packet；当前唯一新增使用该链的 caller 是上述原真实 harness。它没有安装生产 issuer、默认训练流程或 Chain adoption。不能从 pub API + 夹具称默认产品已闭环。

新 packet 严格绑定既有 Dual profile。另行开发的 OneHot B1/B2 是不同 numerical profile，不能只换 metadata 或把它的冷证据默认为本片接受域。任何后继需另作明确分派和完整资格。

旧 Ordered exporter 与 wire 全字节未改。Chain 新 LocalRead selected consumer 是另一源码片，本回执不替代它对原 selected-owner fence、canonical input、immutable parent/binding、cache/wire、文件发布、当前用途及权限的审查，更不构成跨二进制 handoff 成功。

没有要求作者更改本次冻结。建议沿原授权，把本片与真实父层完整合成，再由唯一 runner 执行既定原门；所有既有 FAIL/UNKNOWN 和未执行状态继续保留。

附：一次读取时我错误假设 `prefmt-cut-02/source/native_cell_input.rs` 存在，实际 rg 返回 FileNotFound。随后使用该层 retained `references/.../native_cell_input.rs`，逐 V4 SHA/blob 确认并读其实际 module/reexport；未将缺文件当源码缺失或编译错误。
