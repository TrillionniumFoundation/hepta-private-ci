# Affine HIA 接入原 ordinary Reader 的路径与边界

## 1. 审查基准与结论

审查日期：2026-12-25；固定源码基准：`4aaa00eba8da1eb149821c25ad42a999d5432283`。
本文中的旧调用链行号指上述提交。随后实际增加的参数准入与同步持锁接口已发布为
`88949c5131a69ad91c7fb37ee9e672a5a9969905`；七个最终 Rust 源文件清单 SHA256 为
`b362bc7e41e605285a59675fc09d8add2409b3a6b16be4441ef48230ca5fc89a`。
两包门禁共 598 项通过，原配置的 12 项跳过；见[原始门禁](results/rust_final_gates.json)。
随后仅扩展参数模块与 affine 测试，增加精确 Simplex 模型准入和联合舍入身份；
[新七文件清单](results/rust_simplex_source_manifest.json)及[新两包门禁](results/rust_simplex_gates.json)
记录 405+197=602 项通过、原 12 项 skip。原 598 项是旧版本证据，未重写或合并计数。
参数准入和同步持锁片段已实现。随后新增的研究用 Python 主 ELF owner 已通过独立门禁；
Rust ordinary 路径中的 native owner、Reader 泛化及默认产品接线仍待完成。

结论：现有 Worker/receipt 支持向量；具体 Reader、Cell bridge 和 Agentd Stage 仍绑定 scalar 实现。
本次 affine 参数准入模块不加载 image、不执行模型，也不发放 source/FinalUse 权限。
已核读 ordinary 路径中尚无可以直接承接本矩阵 ABI 的生产 HIA image owner/loader。
可以复用原 acquisition、FinalUse、Cell pending、双 WAL 和 recovery；不需要另建运行时。
真实 native 边界与固定 Reader 类型接缝尚需实现和验证，不能把分离实验的成功相加为闭环。

## 2. 审查覆盖与可复用入口

核读 `hepta-infer-worker-host`、`hepta-agentd` 的 Reader/parameter/native 调用链，
并定点核读 infer-core、learning-artifacts、neuron、native-gateway、runtime、compiled-use 和 inferd。
使用当前树路径索引定位候选，并读取相关实现；没有下载全部历史研究资产。
“未找到生产 loader”限定于此固定分支及所述调用链，不表示逐行排除了所有历史分支。
所有 crate 位于仓库 `codex-rs/`；未标 crate 的 Reader/bridge 文件均属 `hepta-infer-worker-host/src/`。
下文 owner_service/owner_host/owner_current_reader 均属 `hepta-learning-artifacts/src/`。

| 文件与入口 | 已有能力 | affine 应复用的行为 |
| --- | --- | --- |
| `hepta-infer-worker-host/src/neuron_feature_control_v2.rs:32`，`NeuronFeatureBackendV2` | typed 向量 observation | 真实 kernel 结果进入原接口 |
| 同文件 `:77`，`run_authorized_feature_v2` | 校验 ordinary Assigned owner 与原记录 | 禁止脱离 owner 直接写成功 receipt |
| 同文件 `:217`，`FeatureBridge::execute_batch` | intent 后调用 backend，再持久化 observation | native 计算放在既有调用位置 |
| 同文件 `:130`，`recover_neuron_feature_v2` | 同时核 inference receipt 与 worker WAL | 恢复只读历史事实，不再次计算 |
| `sequence_reader_host_v2.rs:40`，`SequenceHostMaterialV1` | `freeze_plan`、`run_authorized` 内部材料接口 | 复用 acquisition 流程 |
| 同文件 `:142`，`run_existing_material` | attempt fence、等待后重核 plan、原 issuer | 不新建签名者或重试路径 |
| `cell_sequence_bridge_v1.rs:66`，`dispatch_prepared_cell` | Cell pending、dispatch 时间采样、原 commit | 只泛化 Reader 材料类型 |

`hepta-infer-core/src/neuron_feature.rs:20` 的请求带 `expected_output_width`。
同文件 `:315` 的 `validate_observation` 检查 drive/prediction 向量长度与每坐标 ±8Q 范围。
因此 V1 wire 不限一个标量；当前 affine 的 state width 和 SignedWire 范围可以保持旧 wire。
`neuron_microbatch.rs:424` 的授权路径持有原 revocation fence，并在调用前记录 dispatch intent。
`neuron_feature_control_v2.rs:232` 在 intent 后重新检查 grant/plan 期限，随后进入 backend。
数值事实与 worker 完成指标都必须由原路径持久化，不能凭 native 返回值直接认定普通任务完成。

## 3. 具体实现为何仍是 scalar

`sequence_reader_provider_v1.rs:249` 的 `SequenceReaderBackend` 调用 Rust `evaluate_sequence_heads_v3`。
其 `:268` 只传一个 `LoadedSequenceHeadV1`，输出一个 Q24 score。
`cell_sequence_reader_v1.rs:273` 的 `CellSequenceBackendV1` 再调用该 scalar backend。
其 `:299` 起把 score 放入指定 `drive_index`，其余 drive 和全部 prediction 置零。
它不是多个独立学习 head 的矩阵执行，也没有加载 HIA image。

具体类型还贯穿以下位置：

- `agentd_sequence_cell_v1.rs:42`，Owners 固定 `SequenceReaderProviderV1` 和 `CellSequenceReadoutV1`。
- 同文件 `:59`，Stage 持有相同具体类型及原 `AgentdCellParameterReaderV1`。
- `cell_sequence_bridge_v1.rs:35`，Dispatch 的 reader 固定为 `&CellSequenceReaderV1`。
- 同文件 `:185`，Readback 也依赖该具体 reader 重建原计划。
- `cell_sequence_input_v1.rs:18`、`:43`，完整 source 编码和 encoder 实现绑在具体 Reader 上。

最小重构是抽取既有 Cell Reader 的内部材料能力，保留旧 reader 的原实现及原身份。
新 affine Reader 只提供完整 source 编码、request/runtime、prepared 校验和受控 backend。
复用原 bridge/readback；不复制第二套 pending、receipt 或 journal。
`SequenceHostMaterialV1` 已有但并非公开任意执行入口；不能仅开放方法便宣称准入成立。

## 4. 已有 native 证据与 image 加载缺口

`hepta-agentd/src/intelligence_mem_native_port_fixture.rs:27` 的 `NativeMemPort::new` 核固定 bridge/library pin。
同文件 `:65` 的 `invoke` 启动原 Python bridge，并检查实际 native 返回及源 buffer 保持。
`intelligence_mem_native_qualification.rs:70` 明确为显式 ignored qualification，不是默认产品 loader。
`hepta-agentd/examples/mem_credit_native/ports.rs:30` 同样是实际 native 子进程桥接 example。
这些调用应保留为历史真实证据；它们并未实现 `NeuronFeatureBackendV2` 的矩阵 image owner。

本目录 `adapter.py:41` 的 `Readout` 实际通过 `ctypes.CDLL` 加载并调用 `readout`。
其 `:42` 的 expected SHA 可选；`:44` 读文件校验，`:47` 再按路径加载。
这两次路径访问不是同一已持有 image 的证明，也没有绑定实际宿主执行镜像。
它是已有研究 adapter，不能把该行为直接提升为 ordinary source admission 或产品 image attestation。

随后新增的 [pinned_image.py](pinned_image.py) 给三个研究 adapter 提供独立 bootstrap：
宿主必选的主 ELF/process-image pins → 一次 bounded regular-file snapshot → sealed memfd →
同一 FD 的 dlopen → 实际导出地址映射的 device/inode/权限/范围核对。
进程期有界 reservation 防止本模块再次使用已尝试加载的 FD 名；外部旧 FD 名缓存也必须通过实际映射核对。
该切片[13 项独立进程测试](results/held_image_tests_v2.json)全部通过，
FIFO 首败、外部 linker 别名和失败 FD 生命周期记录均保留，详见 [HELD_IMAGE_ZH.md](HELD_IMAGE_ZH.md)。
它实际持有的是主 ELF，不是完整 Python/libc 依赖图；`/proc/self/exe` pin 不提供远程 attestation。
这个研究工厂还没有嵌入原 Rust source/CURRENT/FinalUse/receipt 调用链，不能替代下面的产品接线。

其他定点核读结果：

- `hepta-neuron/src/task_head_native.rs:155` 的 `predict` 为 Rust 张量计算，不是 HIA 动态加载器。
- `hepta-infer-worker-host/src/native_app_server.rs:15` 起使用 Codex `RemoteAppServerClient`。
- `hepta-native-gateway/src/lib.rs:1` 是 loopback 查询 shell；名字 native 不代表模型 loader。
- `hepta-runtime/src/lib.rs:1` 组合既有状态库与 topology。
- `hepta-compiled-use/src/lib.rs:1` 明确不接受机器码或写 executable memory。
- `hepta-inferd/src/lib.rs:1` 只生成 dispatch plan，不执行模型。

`hepta-infer-worker-host/src/lib.rs:8` 为 `#![forbid(unsafe_code)]`。
不得为了演示接线先加入未验证 FFI、假 socket 或只返回预设结果的子进程 stub。
真实 image owner 应复用已受审执行边界；当前未发现这种可直接套用的生产实现。

## 5. Host、image 与 receipt 身份

`sequence_reader_runtime_v1.rs:53` 的 `SequenceReaderRuntimeV1::bootstrap` 提供可借鉴的身份流程。
它读取 `/proc/self/exe`，与受保护 host 配置独立选择的 digest 比较，并绑定 source fingerprint。
其 device digest 表示软件目标平台，不是独特物理 CPU 身份或远程 attestation。
其 `:107` 的 ABI 明写 scalar、score-only、no-encoder、no-gpu；不能直接当作 affine runtime。

`AffineParameterProfileV1` 目前的 runtime digest 绑定 HIA image/compiler/export/数值 ABI 声明。
参数 CAS、坐标单位和 source encoding 一致性并不证明实际已加载那些代码。
下一 native profile 还须核验实际宿主、实际持有 image、导出名、adapter ABI 和目标平台。
若上述身份进入 receipt，须用明确版本的 runtime composition；不得改写旧 digest 的历史含义。
原 selected runtime 必须来自独立 host 选择，不能由请求传入相同字符串就算观察成功。

## 6. 原 source admission 与 row×head 授权

`sequence_reader_provider_v1.rs:45` 明确要求 host 准入 source principal/purpose、scope/NDU 与 Cell/Circuit lease。
`hepta-infer-core/src/sequence_feature_v3.rs:49` 的 identity 保留 principal、purpose、generation、authority epoch 和完整来源。
同文件 `:102` 的 immutable sequence 保留 values、mask、空间/时间坐标、expiry 与 content digest。
`cell_sequence_input_v1.rs:21` 的 HCSQ0001 编码应完整保留这些 source 事实，不截断或重新伪造摘要。
Source identity、Artifact CURRENT、RunStart/FinalUse 是不同边界；其中任一校验不能代替其他边界。
原 host 必须在实际 use 边界检查来源当前授权与真实时钟，而不是把旧 snapshot 当可续用租约。

最小 native 接入固定为：一个原 owner × 一个已获准的有效 row × 最多 16 个 head。
当前 affine v3 要求 `shape=(1,d)`、`mask=[1]`、每项输入在 ±Q；不得静默 clip 或 normalize。
UnitInterval 输出是独立 [0,1] score，没有概率校准或头间和为一的保证。
SignedWire 采用每个 head 的 `|bias|+sum|weight|≤8Q` 充分条件，以兼容原 ±8Q wire。

HIA 多行 ABI 对每个 row 与每个 head 计算笛卡尔积，不是只执行同索引配对。
跨 owner/principal/purpose 混批时，所有实际 head×row 读取组合都必须已获准。
例如两个 owner 各有自己的 row，将两个 row 和两个 head 合成一次调用会发生四个组合读取。
只授权原来的两个配对不足以授权另两个组合；共享 Arc 或 buffer 不授予读取权限。
不同期限、时间 mask 或 source purpose 不得靠拼接成同一 buffer 消失。
未解决组合授权前保持单 owner/单 row；未来批量调度必须显式保存每项原 use 绑定。

## 7. CURRENT 检查与实际计算之间的空隙

`hepta-agentd/src/cell_parameter_reader.rs:190` 的 `require_current` 锁住原两个 owner，调用 revalidate 后返回。
原锁序为 parameters → artifacts；局部 MutexGuard 在方法返回时释放。
`agentd_sequence_cell_v1.rs:214` 在 dispatch 前检查，但随后仍有 issuer acquire/await。
同文件 `:277` 是 receipt 回来后、scorer 前再次检查；不覆盖此前整段计算。
原 FinalUse revocation fence 与上述 parameter/artifact Mutex 不是同一把锁。
因此 FinalUse 有效不能自动证明参数 CURRENT 自检查到数值执行结束始终未变。

`OwnedAffineParametersV1::current_material()` 只重新检查 CURRENT 后借出原 immutable material。
返回借用不保留参数 owner 的 MutexGuard；它不保持 CURRENT 到 native 执行完成。
它不续期 source、不发放生存租约，也不证明 dispatch 已进入原 FinalUse。
当前参数准入模块的用途止于绑定和失败关闭，不应在报告中扩大成执行期间锁定保证。

## 8. 已实现的 bounded synchronous with-current 接口

原 `AgentdCellParameterReaderV1` 已增加同步 callback 形式的方法。
实际签名为 `with_current_material<T>(&mut self, f) -> Result<T, AgentdCellParameterErrorV1>`。
`f` 的约束为 `for<'a> FnOnce(&'a CellParameterBundleV1, &'a [u8]) -> T`，分别借原 bundle/head bytes。
T 独立于 `'a`，不返回 guard 或可作为执行授权的 token；native 数值错误可作为 T 内层 Result 保留。
不向 Agentd 引入 infer-core 正常依赖，不把 backend 类型或新 receipt 放进此 owner API。

实际操作顺序为：

1. 沿用现有 invalidated 失败关闭状态，先 `try_lock` 原 parameters，再 `try_lock` 原 artifacts。
2. 两锁取得后采样原 Artifact Owner clock，调用同一个 `LoadedCellParameterClosureV1::revalidate`。
3. 保留两个 guard，调用一次同步 callback；只传原加载 payload 的不可变借用。
4. 回调返回后再次采样同一时钟并 revalidate；锁不能阻止时间流逝。
5. 先释放两个 guards，再传播结束时检查错误，避免持锁析构调用者的结果；仅成功后恢复有效状态并返回 owned 结果。失败不重选 latest 或自动重试。

`OwnedAffineParametersV1::with_current_material` 仅转发原 Reader 的这段使用边界，
把已持有 profile 和原 `Arc<ImmutableFeatureSequenceV3>` 的同一 pointee 借给回调。
它没有重建 source、替换 clock、产生新 owner 或发放 FinalUse。旧 `require_current`
仍只采样一次时钟，原 `current_material` 仍是检查后返回借用；调用者必须明确选用同步方法。

`hepta-learning-artifacts/src/cell_parameter_closure.rs:83` 的 revalidate 已核原 receipt/current 与 manifest 时效。
`owner_service.rs:174` 明确 shared borrow 只在借用期间排除该 owner 的 publication，不提供分布式 effect lock。
`owner_service.rs:285` 的 publish 需要 `&mut self`，同一原 Mutex 跨 callback 持有可排除该发布路径。
`owner_host.rs:363`、`:451` 的原 artifact host 整个生命周期持有 OS writer fence。
保持原 owner/受保护目录/协作式 writer 假设；不新开第二个 owner 或另发 writer lease。
`owner_current_reader.rs:82` 的独立 CURRENT reader 明确只是 point-in-time view，不能替换上述持锁 owner。

外层顺序为原 FinalUse effect fence → 原 parameters Mutex → 原 artifacts Mutex → 短同步 kernel。
不得持 parameter guards 去 await issuer、请求新 grant、执行网络 I/O、重新锁 owner 或写 journal。
使用 `try_lock`，忙时立即失败；不能 spin、阻塞等锁或自行重试。
Callback 返回 Future、启动后台线程或复制材料后延后计算，不属于受该同步段保护的执行。
Rust callback 类型本身不能证明墙钟上界；调用点必须是已验证有界 kernel，禁止任意插件工作。
若结束时检查失败，物理调用可能已经发生；应保留原 intent，交原失败/不确定恢复处理。
绝不能把这个错误重新标成 known-not-started，再自动重跑一次。

## 9. 已执行验收与下一小切片

第一切片已通过实际编译与测试：独立 sibling tests 使用原 ArtifactOwner fixture 和原时钟，
覆盖回调期间两个原 owner 的竞争、CURRENT 改变、Busy、poison、时间倒退、到期、回调次数、
旧方法一次/新方法两次时钟采样、回调内部错误保留及 panic 后失败关闭。
额外 affine 转发测试核对同一个 profile、原 Arc pointee、两个原 owner 锁及 CURRENT 失败。
高阶签名限制返回值借出所提供材料；复制字节或启动后台任务不会因此取得使用授权。

ROG 独立检出先运行 scoped `just fix` 和 `just fmt`。原 affine 10 项首次通过，
收集器误读 JUnit 路径的原记录与更正另存；首轮完整 agentd 为 397 通过、3 项因缺少
同源码 `codex` 测试前置二进制而失败，原始失败见[rust_agentd_initial.json](results/rust_agentd_initial.json)。
随后在同一私有 target 构建 `codex-cli --bin codex --locked`，没有排除失败用例。
最终 targeted 17/17、完整 agentd 401 通过及原配置 12 跳过、worker-host 197/197；
前述 17 项包含在 401 项内，不能累计成 615 项。两个完整包用时分别约 90.00 秒与 54.82 秒。
所有七个源文件在两包门禁前后保持同字节；没有进行全 workspace gate 或 native loader 测试。

第二切片泛化现有 Reader/bridge 的内部材料能力，保留 scalar 路径及原 receipt 编码。
第三切片在经验证的真实 native owner 中调用一次 readout，将结果映射进同一 NeuronFeatureObservationV1。
实际计算前校验同一 source、CURRENT、host/image/export/ABI；实际调用后分别处理 wrapper 与 Core status。
按明确坐标写 drive，未映射 drive 和 prediction 置零；不可把缺失输出补成伪成功。
通过原 Worker 记录真实 runtime 和数值事实，并用原双 WAL/Cell readback 测恢复不重算。
仍须测试拒绝原子性、源/尾字节保持、加载身份替换、过期拒绝、intent 后故障与不确定结果。

估计：数值/observation 映射约 120–200 行，内部 Reader 接缝泛化约 80–150 行改动。
这是设计估算，不包含 Rust ordinary 调用所需的受审 image owner/FFI 或进程边界，也不是已实现或已通过门禁的承诺。
完整 native ordinary 链不能以一个未验证 loader/stub 被算作小于 500 行的“已闭合”改动。
本文件记录已验证的第一切片及剩余接缝；没有自动激活产品路径。
