# HIA 固定实现到 Cell Circuit 的类型、数值和调用合同

## 1. 结论与本次证据层级

固定 HIA 后端已经声明了整数标量、显式控制流、直接函数调用、内部 buffer/borrow/owner 操作，以及与其相配的若干验证入口。实际保留的 Q24 Core 确实使用这些整数操作表达了仿射行。它不是只能写注释的符号描述；但目前证据也没有闭合“真实 Cell 数值调用 → 这个 HIA native artifact → 完整原 API 语义”的链。

最小有意义的实现位置是已有 `CellHeadV1::evaluate` 内的逐行数值计算。在这里保留真实 `SharedFeatureBatchV1` 的 encoder、generation、membership、width 校验；每行返回后立即执行原输出范围检查，失败即停止后续行，只有通过的分数进入私有缓冲，全部行通过后再执行原 uncertainty、abstain 和 action digest 逻辑。单独新增一个接受 JSON/摘要便返回结果的外部接口，不能补上这条调用链。[S1, S2]

本次实际读了七份保留的完整 HIA 文档、两个完整 Rust 原件、原生成器、既有回执和两份 Core 的所有 function/block/op/terminator；仅做文件复制、哈希、JSON 结构读回。没有运行生成器、Core、HIA 编译、Rust、模型或原项目测试。固定 compiler/backend 的实现摘要可核，但本次未恢复到它们的 Python 实现全文，不能将文档阅读写成 compiler implementation 审计。完整 Core 语言文档 56,879 B 的原身份可核，正文本次不可得。[D1–D7, R1, R2]

本次尝试读取原服务器发行的 Core 文档引用后，得到只读 job `1a2423bcaef-e37d-ad69`；同一请求的观察结果仍为 UNKNOWN。它与旧 candidate emit job `1a23fc0978a-e37d-81db` 是两件事，均保留原状态。没有用新构建、替代作业或推测路径填充任何一个结果。

## 2. 固定实现的身份和确切可见能力

| 层 | 固定观察 | 能支持的结论 |
|---|---|---|
| Catalog | `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` | 本报告的能力表属于这次安装快照 |
| Backend | `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe` | 有可绑定的后端实现身份，不是已证明正确 |
| Worker | `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642` | 有可绑定的执行服务实现身份 |
| Target | Linux x86_64，SysV AMD64，LP64 | 不能不加验证外推到另一 ABI/平台 |
| Core schema | v1 至 v8 | 多个语法版本被列出；不等于每个证明 profile 覆盖全部版本 |
| 后端外部 ABI | integer/bool scalar 输入，至多一个 scalar/unit 结果 | 不可把 Rust slice、借用 tensor 或模型对象自动当作已支持的外部参数 |
| 边界 | exports ≤128，stack frame ≤65,536 B | 这是声明的资源边界，不是循环步数或运行时全成本上界 |

本次后续读回补充：原 direct 后端的 `self_hosted=false` 仅描述该 direct profile；同一 catalog 还发行独立的 `selfhost-core-linux-x86_64-v9` 文档，具有受限 unsigned/borrowed-buffer 语法与自己的 successor ABI。下文关于 Agent scalar ABI、raw SafeCore 证明限制的结论不跨 profile 套用；新读回是文档和源码摘要清单，未取得对应编译器正文或新自举执行回执。详见独立 `REACHABILITY_AND_ROW_PORT_DESIGN.zh-CN.md`。

后端的实际 opcode 列表含 checked/wrapping add/sub/mul、checked div/rem/neg/shift、cast、bitwise/Boolean、比较/select，以及 `call`。列表还含 buffer 的分配/长度/读写/填充/拷贝/区间移动，borrow/read/mut、loan.end、owner.move/drop，以及 chain 的 push/pop/head/is_empty。[D1]

应分清以下三件事：

1. **内部数据表达。** buffer/borrow 的存在说明后端有内部聚合存储和借用语义，不能概括为“整门语言只能标量”。
2. **当前 Agent 外部 ABI。** 同一文档明确将入口限制为 scalar。内部 buffer 不会自动变成跨 Rust/HIA、跨 Cell 或跨进程的所有权合同。
3. **跨 Cell 协议。** 已读 op 列表没有消息路由、远端发送、当前模型许可、事务日志或 source withdrawal 操作。这里的 `chain.*` 是已列出的容器操作，不能仅因名字推断它是 Cell 网络调度器。完整语言正文未恢复，故本报告也不作“整个 HIA 永远不具备某种表达”的全称判断。

## 3. 控制流、循环、闭包和调度：能证明到哪里

保留 Core 有显式 block 参数、branch、jump/return/trap 形式。原程序的 `call` 用字面函数名引用 `accumulate_in_range`。证明文档里的 **direct-call closure** 是所选入口的可达直接调用图；它不等于带捕获环境的 first-class closure、动态函数对象或可迁移执行闭包。[G1, D6]

验证文档列出了 `validate_translation`、`validate_scalar_calls`、`validate_bounded_translation`、`validate_scalar_totality` 和 `validate_scalar_call_totality`。其中 bounded 检查须另外证明反馈边界，totality 的正常返回结论也有相应 profile 前提。不能用“Core admission 接受”代替循环终止或所有输入均正常返回。[D6]

已保留的两份 Q24 Core 是**无循环的展开计算**：每个 row 只有 entry、compute、reject 三个块。它们不能实证动态循环调度、异步任务、跨 Cell 并发或环形 Circuit 的状态提交。HIA manifest 的 slot 生命周期是另一层：`HIAAgentService.acquire_slot/invoke_lease/release_slot`、generation/epoch 条件采用和 in-flight lease 保留是执行代码版本的服务合同。它既不替代 Hepta 的模型 generation，也不替代 Cell 的 source/model 当前授权或持久状态事务。[R1]

这组服务 API 的名字和契约已读，实际实现正文没有取得。报告没有据此证明其跨线程锁、跨进程恢复或持久 CAS 正确；下一源码恢复应精确取该固定 backend/worker 对应实现，而非寻找一个同名最新版。

## 4. Q24 原实现与生成 Core 的真实交集

### 4.1 原 Rust 是完整 head 的精确整数行为

原 `CellHeadV1` 的参数和分数单位为 Q24，令 Q=2²⁴、M=8Q。每行先在 i128 中形成

\[
N=bQ+\sum_i x_iw_i,
\qquad s=\operatorname{trunc}_0(N/Q).
\]

随后要求每个分数落在 [−M,M]。这不是每个乘积先截断，不是 round-to-nearest，也不是饱和输出。行排列是 action 行，接 value 行、uncertainty 行；uncertainty 负值另拒绝，abstain 与最后 action digest 又是后续原逻辑。整个定义还绑定 cell ID、generation、encoder、width、threshold、权重和 bias。[S1]

进入数值循环之前，`evaluate` 精确检查 batch encoder、generation、membership、width；这些不能从某份冷 JSON 或同值向量重新构造为 live batch。`SharedEncoderOwnerV1::encode_for_cells` 在真正 driver 调用前检查请求与 cell 列表，实际只调用一次 encoder，之后再核返回身份、generation、feature digest、范围和长度，保存一个共享 Arc 特征向量。[S2]

这些已有共享行为不能被宣传为本次 HIA 新优化。也不能把 head 数值内核错接到 `SharedEncoderDriver`：该 trait 是实际 encoder 边界，head 与 encoder 是不同计算。

### 4.2 实际生成程序不是完整 Cell API

本次静态重算 canonical primitive JSON，精确等于原 admission 回执：

| 程序 | canonical SHA256 | row64 参数/结果 | row64 语法 op 数 |
|---|---|---|---:|
| baseline | `278d32eb07e8da2b7ce203c38fe0663c9f1c646051f896053140eb044ff5a3f3` | 64 个 feature + bias，单 i64 | 262 |
| candidate | `63c158690f57842b5a0474961ba0f03a73ea0fee00903a24899e6a1de4774c80` | 同左 | 463 |

每份程序另有 row2 和共同的 6-op 范围 helper，三函数总集合。row64 的 64 个权重是生成器固定的边界测试 pattern，**不是训练结果**。row2 是两个 feature、两个 weight 和 bias 的五标量入口。两个 row 都先检查参数范围，失败走 bounds trap；成功仅返回原始商值。[G1, G2]

该 Core 没有完整 head 输出范围检查、uncertainty/abstain、action digest、真实 Cell generation/current gate 或多行原子结果。原 `scope.json` 正确保留 `trained_weights=false`、`adoption_requested=false`、`full_cell_api_equivalence=false`、`independent_signed_native_refinement=false`。新报告不把这些 false 改写为通过。

candidate 用按乘积 floor 商与非负余数分别累计，再补一次负数 trunc0 校正，数学动机是避免大宽度 i64 累加溢出。对于 d≤511，原边界下直接 i64 累加所有前缀已经安全；当前 row64 本身没有必须付出该额外表达成本的理由。对于更宽度可用原分裂证明，但“可表达”与“更快”是不同结论。[R2]

这里采用的 floor 分解，要求 signed 右移为算术移位、bit-and 具有相应位向量语义。生成器确实写了 `int.shr.checked`/`bit.and`，原数学证明也列了这个条件；本次没有完整 Core 语言正文或 native execution 来重新证明该 lowering。opcode 名称本身不足以填补它。新的 backend proof 应直接核此语义，而非仅对比文本中的 `>>`。

262/463 是语法 op 数，不能当机器指令数、周期、编译时间或净性能。原工作负载还把目标设为 artifact bytes、最低改进比 0、允许不变、`require_net_benefit=false`、expected_invocations 为 0；这本来就不是生产速度或训练收益资格。[G1]

## 5. Core admission、结构证明与 native proof 不可混用

| 现有层 | 真实保证范围 | 对本 Q24 场景尚不能声称的内容 |
|---|---|---|
| whole-program Core admission | 安装的 verifier 接受 exact canonical Core | 不证明相对 Rust 行为、native 行为、收益或执行许可 |
| canonical identity | 完全相同 Core 的反身关系 | 不证明不同程序的语义相等 |
| finite pure acyclic scalar | 已声明小有限输入 profile，至多 12 input bits | 不覆盖 64×Q24 的完整域 |
| structural scalar/effect/Z3 | 所选 v1–v7 profile 的明确义务 | 不自动覆盖每次 rewrite、native 或 VM tick 等价 |
| machine choices / encoding check | 相对 canonical lowering 的计划与同实现重发字节身份 | 不能排除共同 lowering/encoder 缺陷 |
| independent native refinement | exact ELF 在独立 Core/x86/ELF 模型中的窄 profile | 不等于完整硬件 ISA、真实 caller 资源、所有符号整数程序或整个 runtime |

原 raw independent SafeCore profile 只列 u8/u32/u64/usize/bool，单函数、无环、≤16 blocks/64 ops；列出的算子包含 unsigned add/sub 等，但没有本程序所需 signed multiply/divide。raw profile 可有至多一个 readbuf/mutbuf 借用入口，SysV 展开≤6个参数字，并附严格 stack、loader、abort、caller-memory 条件。[D5]

Agent 的 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1` 是更窄的 scalar 投影：一个无符号无环函数、空 foreign export manifest，不开放 raw 的 borrowed entry。当前 Q24 程序是 signed、三函数、row64 65参数且463 ops；至少这些独立轴不兼容，不能通过把 schema 或 profile 标签改名来取得证明。[D5, D6]

该 native 模型把 trap 对应非返回 abort；不同 first trap code 并非全部保留。Rust 的 typed `Result` 与 native abort 不能不加合同地等同。caller allocation/liveness/exclusivity、真实 stack、signals/hardware faults 等也在明确假设之外。独立 checker 的模型和 solver 本身仍是可信计算基的一部分。

## 6. 最小实际接线切片：保留一个真实 caller

下一片应从 `CellHeadV1::evaluate` 的原数值行循环取最小 private seam，原公开 API、head 定义与 batch 构造不迁移到 HIA。分四个自然步骤，任何一步未闭合仍保持原 Rust 路径。

**A. 定义精确 row contract，先不声称采用。** 初始只覆盖当前 64D 固定 head。caller 用原 constructor 和原 batch 检查排除错宽、错 generation、错 membership、错 digest、越界参数；kernel 只产生一行 raw score。权重若作为 Core 常量，编译身份必须绑定每一行原 weight/bias/layout/head digest。更新 head 必须产生新的代码/绑定，不能只改外层摘要。若 bias 仍是 scalar 入参，也要同原 row index 一起绑定。

**B. 放在原循环中调用，结果先不公开。** 在 current ABI 下，可每行一次 scalar invocation，最多 action16+value+uncertainty=18行。保留原顺序：每行返回后立即检查原分数范围，失败不再调用下一行；结果先存私有缓冲，全部行及原 uncertainty/abstain 后检查成功后才形成原 action。generation/current 检查与代码 slot lease 应在明确 cut 上相容，不能半个 head 使用旧代码、另半个用新代码。跨行融合未来可减少 ABI 次数，但不是当前 ABI 已有能力。

**C. 验证完整数值与错误合同。** 在前置合法域内证明无 arithmetic trap 和与 i128 原式的整数相等；原输出超界仍由 caller 拒绝。加载/子进程/原生异常属于真实可能失败，不能伪装为合法分数或原成功。若要求完整 `Result` 错误身份等价，还须逐项定义并证明 trap/status 对应；现 profile 没有给这个结论。原范围内的符号零、负 trunc0、临界 ±M 和跨行失败顺序必须保留。

**D. 才对真实 adopted code 增加 runtime caller。** 真实 host 接收由已配置 authority 安装的 provider，按原 acquire/invoke/release 使用 code lease；不能从新 source digest、context digest 或冷 report 构造执行权。它还必须和原 model/source 当前门组合。当前已读 `CellHeadV1::evaluate` 中没有这条 HIA 调用；本次不创造一个无调用者 facade 来声称完成。

后续实际固定 `113391` 的 `FrozenCellActionHeadV1::execute` 源码还给出必要的失败边界：现有持续 dispatch fence 只识别 `Encoder(Driver(Indeterminate))`，当前纯 Rust head 不会产生外部执行未知。新 HIA 行端口若有未知终态，必须由新的 typed attempt/真实 host 恢复路径保留并隔离，不能降格成普通 `Head(ArithmeticOverflow)` 后允许再次调用；cold bytes、drop 或 timeout 都不证明旧 backend 已停止。这是一项未来接线义务，不是对现纯 Rust 路径的漏洞声明。详见本次 `SOURCE_READ_SCOPE.json` 和独立 row-port 设计。

上面是可审实施位置和约束，未写生产代码，未授权新的 HIA 执行。恢复固定实现源码后应先定位现有 `HIAAgentService` 调用对象的真实所有者和生命周期，证明 C/D 可用；若它只能由另一个服务进程持有，则显式做该 host 的 typed port，不能绕过管理员安装边界。

## 7. 可共享、可融合和必须留在 host 的边界

| 合同 | 必须绑定的实际数据 | 可以节省的重复工作 | 不能省略的语义 |
|---|---|---|---|
| 数值 port | Q24、signed width、shape、row-major、threshold、输入范围、输出及失败规则 | 已兼容 batch 的载入、固定布局转换 | 不同 Q12/HardTanh 与 Q24/trunc0 profile 不可混用 |
| 参数/version | exact head bytes/digest、generation、encoder identity、code/backend/target/profile | 同一 immutable version 的代码复用 | HIA slot epoch 不能代替 model generation/current use |
| borrowed buffer | 元素/字节序、长度、stride、alignment、alias、lifetime、访问权限 | 多行共享 immutable features/weights | 内部 borrow 不能授跨进程持久所有权或 source 用途 |
| 状态 | initial state、state version、可变 owner、commit cut、恢复与取消 | 一个允许域内批量计算 | 不能越过 journal、withdrawal、model CAS 或 terminal ACK |
| effects | pure/read/write/trap/host I/O 的顺序与范围 | 纯数值块内 load 或调度共享 | 不能把执行了输出/工具的旧状态当成可撤销纯函数 |
| cost | 形成特征、check、compile、link、ABI copy、invoke、调度、验证和持久化 | 经过实测证实的重复部分 | op 数、slot 数或产物摘要不是实际 cycles/能耗/奖励 |

若未来扩展为 typed buffer ABI，需版本化 external entry 和 Agent proof profile，不能直接套 raw borrowed checker 的结论。当前 raw checker 的单借用、unsigned、无乘除/无调用限制也不足以验证一般 dense signed tensor kernel。

安全的 kernel fusion 应保持每个原节点的量化、范围拒绝、activation 与 effect 次序；它可合并 dispatch 或共享读入，而不必代数合并权重。Q24 每层截断、Q12 div_euclid 和 HardTanh 都可能使朴素矩阵合并改变函数。只有额外证明某些中间量处于精确无舍入/不触发阈值的域，才能删去对应边界。后端明确 `implicit_profitability_optimizer=false`，不应说 compiler 会自动选择这些优化。[D2]

同一 shared feature batch 的 cell 扇出已有 O(log C) membership 和共享 Arc；不应为每个 head 再调用 encoder。反过来，不同 encoder/preprocessor/normalization/quantization digest 或不同 required generation 的 batch 不能因为向量长度相同就共用。对于有环 Circuit，若状态/历史参与输入，初始 state 与跨轮更新协议也必须是 port 的组成，而不是隐式捕获的任意进程状态。[S2]

## 8. 完整成本与后续验收

固定 code 的摊销比较至少应记

\[
T_{\rm total}=T_{\rm feature}+T_{\rm prepare/check}
+T_{\rm compile/link/verify}+N(T_{\rm ABI}+T_{\rm kernel}+T_{\rm schedule/postcheck})
+T_{\rm persistence/recovery}.
\]

比较必须同输入、同权限/代次/失败合同、同输出精度、同实际 current caller。常量 head 每次编辑的重新编译不能隐藏在 amortization 假设里。current cost schema 允许外部 discovery/model 时间及 tokens 为 null，并有 `external_costs_complete`；因此有成本字段不代表这些成本已被测量完整。[D7]

最短可执行验收顺序是：恢复固定 compiler/slot 实现与完整 Core 文档；冻结真实64D参数绑定与原 caller seam；源级核所有量化/失败合同；为该 signed/multi-call 场景取得适用的验证证据；由 sole runner 在真实 caller 上跑原负例与完整资格；最后才报告编译/调用/完整成本。这里既没有把旧 UNKNOWN 判失败，也没有把 Core admission、有限 Python 代数或未来计划判 native PASS。

## 9. 本次保存的索引与未闭合项

`SOURCE_READBACK.json` 保存24件原 source/receipt/Core 的全字节身份、两份 canonical Core 与完整语法 inventory；`RETAINED_DOCUMENT_INDEX.json` 保存七份文档 envelope、正文及服务器发行引用身份。`read-only-discovery/` 保留本次只读请求、受理和 UNKNOWN 原响应。

明确 OPEN：完整 Core 正文、固定编译器/运行服务实现源码、signed Q24 的适用 native refinement、完整 head/Cell 权限调用接线、跨 Cell buffer/state 协议、实际 native 成本。这里没有将没找到源码写成“不存在实现”，也没有将本 profile 的外部 scalar 限制写成 HIA 所有内部数据必须 scalar。

### 证据引用

- [S1] `source/cell_head.rs.txt`，`CellHeadV1::new/evaluate`、两个 canonical digest 函数；原路径 `codex-rs/hepta-neuron/src/cell_head.rs`，commit `8456afe2fd6b645cb6e9f2118b36c1d1e359f35e`，blob `43e2259fd71a000c953cad69b85f024e506de1e3`。
- [S2] `source/shared_encoder.rs.txt`，`SharedEncoderOwnerV1::encode_for_cells`、`SharedFeatureBatchV1::features_for_cell`、`validate_request/validate_cells/validate_output`；同固定 commit，blob `cec2720fafd682e02bcc42b44a08dd63ac316504`。
- [G1] `prior/build_hia_conformance.py`，全文源读，不执行。
- [G2] `generated-core/{baseline.core.json,candidate.core.json,scope.json}`，完整 JSON 结构及 canonical identity 静态读回。
- [D1] `retained-documents/HiaDocument_backend.txt`，正文 SHA `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee`。
- [D2] `retained-documents/HiaDocument_compiler.txt`，正文 SHA `94bfd4ff8f4710cbbcebcdbec9fc4bc509ddae5e1bf29c22f401dca129bdcc06`。
- [D3] `retained-documents/HiaDocument_target.txt`，正文 SHA `7713a9bb956eb35d0b6f0863918f63687b331f475fa4e2e0917d83f52e609538`。
- [D4] `retained-documents/HiaValidationProfile.txt`，正文 SHA `32cab06e6b8b75e9afb7aea35041e69c6ab002b8084930c8fa6477b07d1f7b32`。
- [D5] `retained-documents/HiaDocument_machine_validation.txt`，正文 SHA `4c679d0e198c3b0b3b8f81c02b03626d4179405955f3f474aa7f67e2b1f9381e`。
- [D6] `retained-documents/HiaDocument_proof_guide.txt`，正文 SHA `94b994d8cec3abe8fda89852ca2c9ad6b67d519f48f86f328303a3e0eb480601`。
- [D7] `retained-documents/HiaDocument_cost_policy_schema.txt`，正文 SHA `ee3a4252feca5e550148db8cf5310c3e3b0b29ef872394ec45d5ae3ad8839972`。
- [R1] `original-receipts/HiaManifest.json` 及 `Hia*VerifyReport.json`、`Hia*Emit*.json`，完整原回执身份在 `SOURCE_READBACK.json`。
- [R2] `prior/README.zh-CN.md`、`prior-v4/HIA_Q24_AND_GENERATION_COST.zh-CN.md` 与原身份表。本报告引用原数学和历史结果，不重跑其检查。
