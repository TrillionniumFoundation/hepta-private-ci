# HIA 名称分支补审：源码覆盖、实际执行与复用边界

审阅日期：2026-12-13，America/New_York。方式：冻结 Git 对象与原始归档的只读检查。本补审没有编译、运行 HIA/VM、重跑旧实验、提交云任务或修改目标分支。

## 1. 结论与覆盖深度

这些分支包含实际机器码路径、可执行 Cell 模型及学习器、持久续体协议和数值证书，不能统称为名称或 fixture。它们也没有因此成为“七类神经细胞均由 HIA 原生学习”的统一系统。工具逻辑的原生迁移、已完成的 3D/64D 预测头资格、HIA 续体、Python 学习器、Rust Q24 工作器和持久 owner 是不同层，须按实际调用链判断。

本次对 301 个 HIA 名称头对应的 298 个 commit、295 个 tree 作内容补审。索引中 260 个头含 `.hia`/`.hepta`；全部 58 个不同路径、67 个不同语言源码 blob 均读取并完成结构分类及同路径版本比较，合计 **2,130,122 字节、38,916 行**。没有这些后缀的头仍可能用 Python 生成 Core 或调用外部固定 HIA 编译器；后缀计数不是能力清单。逐路径、blob、代表 commit、覆盖头数见 [language_catalog.csv](language_catalog.csv)，字节身份见 [read_blobs.csv.gz](read_blobs.csv.gz)，补取调用边与归档见 [supplemental_sources.json](supplemental_sources.json)。

“全部读取”的具体深度是：逐 blob 检查头部、函数/ABI、effects、指令与调用目标，比较全部九个额外同路径版本；再对下文四类执行链的关键函数、调用者、协议与原始回执作人工语义深读。**没有逐行证明全部 38,916 行，也没有将 5,343 个已取回文本/source blob 的哈希实读宣称为全部语义深审。** 原记录中的执行次数不属于本轮新执行。

| 类别 | 不同路径 / blob | 实际职责 |
|---|---:|---|
| Prefix、policy、command、example validation | 7 / 9 | 前缀准入/匹配、策略、命令分派、有限验证续体 |
| Network domains/host | 2 / 2 | 字节级主机名和域规则 |
| Request/retry、responses dispatch/stream/websocket | 5 / 5 | 请求重试及传输状态机 |
| Token/output budget、text helpers、lines、truncate | 5 / 7 | 输出预算及截断 |
| UTF-8、ASCII JSON、assistant/stream text、metric、markdown、UUID、env display | 11 / 11 | 编码、格式化、文本位置辅助 |
| Citation、proposed plan、hidden tag、fuzzy | 4 / 4 | 解析与确定性文本匹配 |
| Seek/source/file update、patch 系列、unified diff | 9 / 10 | 补丁解析、计划、效果调度、差异生成 |
| Template 系列 | 4 / 5 | 模板解析、索引、渲染协议 |
| Datetime、duration、model cache TTL | 10 / 13 | 日期运算/解析、时长、缓存有效性 |
| `row4.hia` | 1 / 1 | 单行非负增益整数证书 |
| **合计** | **58 / 67** | 工具/协议移植占多数，不是 67 个神经学习规则 |

67 个版本中有 v9 36 个、v8 30 个、v6 1 个；按版本累计 654 个函数声明、1,787 个 `call` 指令，目标均在同一程序定义。所见指令为整数/布尔、buffer 访问、局部调用及控制流，没有这些源中的外部模型调用、浮点张量或梯度指令。这是该源码集合的观察，不是对整个 HIA 语言今后能力的断言。

九个额外版本不是一律机械改名。`datetime_order`、`output_item_budget`、`model_cache_ttl` 的部分变化是 SSA 名称或 schema 头；`example_validation_continuation` 是模块名。`example_validation_step` 删除未使用的 workspace 参数，改变入口 ABI。`source_file` 的一版允许带 trusted 标志的 op 0–15 并跳过该路径的 UTF-8 验证，另一版只收 op 0–7 并始终验证。`template_render` 的 v9 完整 frame/entries 验证、计划与复制，和 v8 由宿主提供 lookup 的 continuation event 协议不同。`truncate` 的 v9 用 `buffer.load.u64.le` 替换逐字节移位拼接，意图相同，但本轮没有编译器等价重证。不能用一个版本的行为回执覆盖 ABI/协议变化。

## 2. 重点链的固定版本

| 链 | 固定 commit | 主要入口 |
|---|---|---|
| 工具逻辑原生迁移 | [`00274a5032a2a7bb294dc352a56e0f4df5eef8db`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/00274a5032a2a7bb294dc352a56e0f4df5eef8db) | `hia/build.py`、`hia/cargo_build.rs`、Rust `hia_native` 包装及 feature 调用者 |
| 小型 CellHead 原生资格 | [`844f2272620510b06f08fdc9d5551bb8a65e6fc9`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/844f2272620510b06f08fdc9d5551bb8a65e6fc9) | `qualification/hia-cell-q24-20261130/` |
| 已训练 64D/10-action head 原生资格 | [`a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e) | `qualification/hia-native64-results-20261201/` |
| 更宽 Q24 桥接 | [`ff441193f25156c66db59754e788c6d28337208a`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ff441193f25156c66db59754e788c6d28337208a) | `qualification/hia_cell_q24_bridge_20261204_3f50/` |
| Cell/Q24 工作器、HIA 续体及 population | [`f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb) | `codex-rs/hepta-agentd/src/cell_*q24*.rs`、`scripts/hepta_cells/` |
| 续体的后续 idle 迁移 | [`0c2b0c529882a0caeae23f8060a14e69475f4a14`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0c2b0c529882a0caeae23f8060a14e69475f4a14) | `scripts/hepta_cells/hia_component.py` |
| row4 与限定 condition gate | [`5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b) | `qualification/decentralized_learning_20261206/hia_circuit_row4/`、`hia_condition_gate_20261207/` |

路径通过 `heads.csv.gz` 与 `selected_paths.csv.xz` 的 commit→tree→path→blob 关联核实（后者只改变压缩格式，CSV 内容未变）。Q24 四个 Rust 文件属于 f8e54 及另外三个 Cell/HIA 头的共同内容，不属于 ff441 的桥接资格目录。

## 3. 工具逻辑：确有静态链接的 HIA 机器码

在 00274 头，[build.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00274a5032a2a7bb294dc352a56e0f4df5eef8db/hia/build.py) blob `10f4267fc8cb78b7c35ad091f51883a9205ac1b2` 与 [cargo_build.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00274a5032a2a7bb294dc352a56e0f4df5eef8db/hia/cargo_build.rs) blob `9484793dbd06a8858bbf477318a2fe5a98a4bc8f` 形成真实构建入口。toolchain 固定外部 Hepta commit `0de5657a80f96b138525ac7ee9ce11712a83a10d`，锁含 43 个模块。

默认构建由 Python 引导 B0，再生成原生编译器 B1/B2/B3，并要求相应阶段输出字节一致。B3 `compile_stage` 直接发出 ELF object；GNU ld 链接，objcopy 只命名空间化入口并检查 `.text` 未变，最后生成静态 archive。`--seed-only` 明确是开发路径，不能产生与完整 self-host 链相同的声明。构建回执本身标注尚未行为验证；不能把“能发出代码”写成当前每个调用路径已验证。

Cargo 只有启用 `hia-native` 才调用链接助手，目标限制为 Linux x86-64 GNU、64 位小端。它核对当前 HIA 源码、toolchain、编译器阶段文件、ELF 单一导出/无未解析导入、归档与代码段身份，将已读取 archive 字节放入 `OUT_DIR` 再链接。哈希和相同输出证明身份一致及构建闭合，不是编译器正确性证明，也不抵抗控制整套构建输入的主体。

实际函数体的 feature 调用边已读：

- `execpolicy/src/rule.rs` 的 Prefix 路径经 `hia_native_prefix.rs` 调用 `extern "C" codex_hia_prefix_admission`/`codex_hia_prefix_match`。Rust 编码 frame、持有 buffer、校验状态及输出；契约失配会失败，不会冒充普通“不匹配”。
- `utils/string/src/truncate.rs` 的 feature 分支调用 HIA，未启用时使用原 Rust 路径。后缀文件存在不等于默认发行已启用 feature。
- `utils/stream-parser/src/utf8_stream.rs` 调用 `hia_native_utf8_stream.rs`，但 `pending_utf8` 所有权、chunk 提交/撤销仍在 Rust。返回 extent/version 验证先于 `from_utf8_unchecked`。
- `apply-patch/src/hia_native_patch_effects.rs` 让原生状态机返回动作代码；实际读取、mkdir、write/remove 仍由原 Rust 异步宿主通过 `ExecutorFileSystem` 执行。发生效果后的原生错误保留已知前缀并将 `delta.exact=false`，不是所有外部效果的原子回滚。

该链是真正的本地机器函数调用，工具决策逻辑已有 HIA 实现；操作系统 I/O、调度、buffer 生命周期、策略边界与持久化仍由宿主负责。FFI 依赖正确长度、活跃且不冲突的借用、调用期间内存存活；原生 trap/panic 本身不提供事务恢复。工具迁移完成度不能转写成神经学习内核完成度。

## 4. CellHead：已完成的 3D/64D 原生资格与未完成的广域桥接

### 4.1 已完成的是受限标量 head

844f 头的历史 [compile_cell_head_hia.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/844f2272620510b06f08fdc9d5551bb8a65e6fc9/qualification/hia-cell-q24-20261130/compile_cell_head_hia.py) blob `08cf98b0299b118dfff3815fdb97be15981292fc` 生成 v8 Core，不需要仓内 `.hia` 文件。输入宽度 1–3、action 宽度 1–16；Q=2²⁴，feature、weight、bias 有明确 ±8Q 范围。它为 action rows、value、uncertainty 生成独立标量出口，检查输入/输出范围与 uncertainty 非负。宿主绑定 cell、encoder、head、generation、feature batch 摘要及确切程序/导出映射。

计算为 `bias*Q + sum(w*x)` 后一次向零截断，使用范围可证安全的 i64；不执行训练、完整 action 选择或候选安装。宿主仍须将全部 row 的成功组成有效 head 结果，不能部分成功后发布。

[run_native.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/844f2272620510b06f08fdc9d5551bb8a65e6fc9/qualification/hia-cell-q24-20261130/run_native.py) blob `90e97fa5ee6b85593306c43f196a0ffd7125027d` 固定外部 Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`，经 `verify_program`、`build_program_machine` 与 native batch 子进程调用实际 ELF。该次为 Python 宿主直接 emitter + GNU ld，**不是 self-host 编译器，也不是 VM 代替 native**。

原 [RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/844f2272620510b06f08fdc9d5551bb8a65e6fc9/qualification/hia-cell-q24-20261130/RESULT.json) 记录 2 次构建、51 次精确标量返回、7 项 native trap 控制、11 项 compiler/binding 拒绝。主 ELF 18,024 字节，SHA-256 `044c3ba9caddd981fc33883df34d36acad2b82e447cf7e38b5c107d8ef201b92`。原记录总 wall 10.307616488 秒、self CPU 0.259741 秒、children CPU 0.896352 秒，外部成本未补写为零。此处源码与记录相符，但未重跑原 Rust reference crate，也没有 end-to-end 收益或 runtime adoption 证据。

该头已经另存输入域纠正：历史编译器允许 generation=0，而固定 Rust `Generation::new` 拒绝零。后续 [generation-domain-v2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/844f2272620510b06f08fdc9d5551bb8a65e6fc9/qualification/hia-cell-q24-20261130/generation-domain-v2/README.md) 将范围改为 `1..=u64::MAX`，保留历史源与全部原生记录。八项回归和对 51 项归档的核对已记录；generation=1/u64最大的新边界产物没有执行 native，本跟进也没有新 Rust 跨运行时测试。后续复用应选 v2 入口，不能把旧允许零的接口称为完整 Rust 域等价。

### 4.2 已训练 64D head：真实跨运行时资格已完成

`a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e` 的 [原生 64D 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/README.md)，blob `d1710e84da3cd7f8cc5325de101909fb6f695165`，以及该头 CI/local 两份 `RESULT.json` 明确记录了两次完成的真实执行：GitHub Actions 46542842215、ai395 原 job `1a22efcfd10-4d5a-252`。本轮补读 README、两份结果及原离线验证回执，没有新跑其资格或把原归档离线检查算成模型执行。

它使用已有训练产物的 parent generation 2 / child generation 3，输入为 64 features、10 actions，另有 value/uncertainty 共 12 output rows。原始 Rust `CellHeadArtifactV1` codec、`SharedEncoderOwner` 和完整 head evaluation 来自固定 subject `3d33174a7d2d50c80b666f86000c10c3aec736f3`；research runner 固定 `278043effcdef6e38662b4fe0669f82350910c64`、compiler 固定 `cbbf9240cdbc42386fbe1e32feb94a626d52dc17`，外部 HIA 为 `f33d8da316de8fdf27b504371f1a5310997ff548`。原 Rust 两次各 239 tests 全通过；不能加上其他 subject 的测试数。

每次实际执行均记录：Rust 初次 128 个完整 head、测量重复 640 个；HIA 初次 2,520 次 scalar-row 返回、测量 warm 12,600 次；buffered 初次 8 次、测量 warm 40 次；8 项真实 SIGABRT 和 4 项调用前身份拒绝。batch 1/8/32/64 是同一预先固定前 64 行的重叠前缀，这些计数不是独立样本、留出准确率或新训练收益。

三份 ELF 在两机器字节一致：通用 borrowed-buffer kernel 22,000 字节，SHA-256 `e5e0b4673bc5f9346929c0c520e3c99a35ee2006cd24d3c1553abe69ac71cc3e`；parent/child 常量权重 scalar ELF 各 215,216 字节。scalar 每行有 64 个有符号整数实参；buffer kernel 接收只读 weights/bias/features、独占 output buffer 及 batch count，一份 ELF 可计算两个真实 head。合格域的每一个前缀累加（含 bias）绝对上界为 `1155173304420532224 < i64::MAX`；checked 乘加和一次向零除法保留原 Q24 算式。此证据说明 HIA 资格已经超出 1–3 维，但不覆盖更广 Rust API 的所有 width，也不是整个后端 refinement。

**晚到 trap 的输出不是事务回滚。** negative uncertainty 例在前 11 个 output words 已写且与 Rust 一致之后触发 trap，末 word 保留初始化零；整 batch 被拒绝，部分 buffer 字节仅为诊断证据。因此 typed receipt/readback 只能基于完整调用正常终止及全契约验证记录 Succeeded，不能从部分字节或可解码前缀恢复成功。通用 kernel 自身不鉴权模型；外层仍需绑定 canonical asset、head/encoder/cell/generation、layout、原始 row/request 身份和确切 ELF。

该实现在所观测计时中没有优于 Rust。CI/ai395 runner（包括原仓测试/格式门槛）分别约 47.759340/43.700279 秒；FFI、子进程 wall、Rust in-process full-head 等计时 scope 不同，不作速度比。原 CI 排队 948 秒单独保留；本地主机未测的一体化 job/queue 成本不能填零。原记录 training=false、runtime adoption=false、whole-model equivalence=false、production authority=DENY_ALL。它是后续具体数值后端的复用候选，不是持续学习或生产授权证据。

### 4.3 更广数值域的商余数桥接仍是未知原生终态

ff441 的 [build_hia_conformance.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff441193f25156c66db59754e788c6d28337208a/qualification/hia_cell_q24_bridge_20261204_3f50/build_hia_conformance.py) blob `de31505c7a8c102162af0791432edf7969f5e642` 将 Q24 i128 点积用有符号商/余数分解为 i64 运算，目标推导覆盖宽度 ≤4096，实际资格函数只有 row2 与冻结权重的 row64，共 24 个预定输入。

这不是既有 head 的重复成功：首版 81,398 字符超出 inline 65,536 限额，v2 因式分解范围助手后 Core 准入成功；baseline build 被接收后原 context wall 预算结束，没有可用 artifact。candidate 原 job `1a23fc0978a-e37d-81db` 的 reconcile 为 `HIA_OPERATION_UNKNOWN`，取消回执 `termination_confirmed=false`。原目录没有完成 24 个 native case 的 evaluate。不能用 4.1 的 51 次小域返回、4.2 的 native64、row4 或 condition gate 的成功替换该历史未知，也不能把新 job 当作原请求完成。见 [README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff441193f25156c66db59754e788c6d28337208a/qualification/hia_cell_q24_bridge_20261204_3f50/README.zh-CN.md) 及 `hia-evidence/` 原始 build/reconcile/cancellation 回执。

该未知与 4.2 已完成的 native64 是不同 subject、编译方式及资格，不得写成“64D HIA 尚未执行”。本轮 root 沿原 x230/job 的 [status/read 原位查询](../hia_bridge_reconciliation.json) 均收到原任务目录 `FileNotFoundError`；这只说明当前 host helper 无法读到目录，不能证明历史未执行、完成、已终止或零费用，也没有产生替代请求。

## 5. Cell 执行：HIA 续体、Rust 数值工作器与 Python 学习器

### 5.1 四个 Q24 Rust 文件不是 HIA 神经算子

f8e54 的 [cell_composed_q24.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb/codex-rs/hepta-agentd/src/cell_composed_q24.rs) blob `a7686dd6dd72691f0121176b6f04ba675f416320`、codec `0ad578d240073dcf4114f567e61d78507ce69df7`、backend `db36f40ca33bd117c23511500faa4fa6b23c9bc8`、temporal `ff2140bcd573a483c8836b6a872683a3084e9ef5` 直接执行 Rust i128/Q24 matvec，没有 HIA FFI。

Composed 路径读取宿主已打开的固定文件，核对 digest/形状；width ≤64、adapter rank ≤16、数值在 ±8Q。encoder→base+organ/cell adapter→drive/prediction heads 是实做，权重固定、one-shot reset-only，没有通用 decoder、world model 或所有七种能力。Temporal 路径在 base 输入上加入 diagonal 递归状态，再 clamp 到 ±8Q；状态携带 weights digest、count、width，改模型不能沿用不匹配状态。manifest 明确 `CellLearningBindingV2::Frozen`，递归状态不是权重学习。

`cell_q24_backend.rs::load_cell_q24_backend_v1` 校验原 journal 的 genesis 后返回 `CellGenerationWorkerV2`；它不重建或安装当前状态。工作器产生 candidate successor state、delta、disposition 与已测 wall cost，由外部 generation owner 接受/持久化。取消、迟到或拒绝提案保留 predecessor 并清空输出；直接返回错误时没有新提案，持久状态是否改变仍由原 owner 协议决定。source/model load、energy 等成本没有由单次 inference wall 反推。

同头实际构造边有限：factory 调用命中在 `cell_temporal_q24_tests.rs`，composed 模型外部构造在 `cell_composed_q24_tests.rs`；library 公开导出和 `neuron_generation_update_adopted_learning.rs` 接受 manifest profile 是实质接入点，但没有因此证明 daemon 正在加载它。该范围中 `CellInferenceReadbackPortV1` 具体实现命中均为 tests/test_support；Circuit owner 使用泛型约束。原 [PRODUCTION_GAPS.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb/qualification/cell-integrated-20261108-08b6/PRODUCTION_GAPS.zh-CN.md) 已区分 typed feature V1/readback 与 generation V2 的类型和 journal 协议。该局部搜索不构成整个远端仓库不存在其他装配的断言。

### 5.2 HIA 续体实际保护调用/恢复边界

[hia_component.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb/scripts/hepta_cells/hia_component.py) blob `e57a4fbf591ac4a3fecf75e239188c4f1b62655e` 的 SQLite owner 先保存 pending intent；native `begin` 消费 256 字节续体及 candidate/model/request/input 绑定，返回 `INVOKE_CELL`，pending native state 持久化后才调用真实 `inner.step`。保留 inner result 后再 native `resume`，由同一事务保存完成结果。readback 使用已保留结果，不重新推理；无保留结果的冷恢复调用 native `recover` 标记 unknown，不自动重复可能已发生的 inner 调用。取消也先保存 durable intent。

这是原生 HIA continuation 对真实模型调用的约束，不是把 inner tensor forward 改写成 HIA。`qualify_hia_cell_joint.py` 内层有真实 MEM/PRED GRU checkpoint 推理，不能因资格入口存在 fixture lane 就抹去真实模型调用；固定资格调用也不是持续生产装配或任务收益证明。外部 `tools/cell_bridge_native.py` 与 `examples/hia_cell_bridge/continuation.hepta` 由 candidate 包固定，本轮未将它们当作 67 个仓内后缀源的一部分，也未声称已证明外部编译器。

0c2b 后续 [hia_component.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0c2b0c529882a0caeae23f8060a14e69475f4a14/scripts/hepta_cells/hia_component.py) blob `f8c2bc0dd6dd6cefc9ad19fb8d5127f66aad8a18` 的迁移只对 idle、同 canonical wrapper、同 SQLite owner/native transport/image、同 inner 类型且非 effectful 的实例开放，要求内层 checked migration；不授权迁移 in-flight 外部效果。

### 5.3 七类已有执行约束，但不是七套 HIA 学习规则

[population.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb/scripts/hepta_cells/population.py) blob `6da0724e78f917fcd8992653351ed554620008a2` 明确 `PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN`，把职责与 family、kernel、learning mode、objective、update rule、eval profile、实例预算关联。

| 执行 family | 允许 lineage | 已有学习/状态机制 |
|---|---|---|
| `shared_semantic` | PERC、MEM、VERIFY | frozen 或 private heads；共享语义 encoder/provider 固定，head 候选使用 SGD |
| `stateful_temporal` | PRED、CTRL、ACT | GRU/diagonal SSM；frozen 或 kernel+heads；Python BPTT/Adam 候选复制参数/optimizer 状态 |
| `deterministic` | 全七类 | retrieval、rule verifier、numerical、tool wrapper；frozen |

PopulationPlan 允许 7–128 个逻辑实例并要求七类覆盖，默认最多 2 个、上限 3 个可学习实例；限制按逻辑 Cell，而不是重启一轮就重获额度。TemporalConfig 独立代码另有 CfC，不能把未纳入 population registry 的选项写成已准入；HCSN 在这里仍明确未准入。候选不可变、原 owner 控制采用。故现状强于“只有 enum”，弱于“七类分别已有完整原生神经学习协议”。真实训练/部署研究的效果及负结果由研究回执审阅单独说明，本文件不从执行可达性推导 RSI 或净收益。

## 6. row4：应直接复用的原生单行证书

### 6.1 精确身份与接受域

固定 5824 头的 [row4.hia](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hia_circuit_row4/row4.hia)：Git blob `9cd8fdd98b183acd6d715440f102c6013a62b10b`，SHA-256 `7ddf35a51a2d66888d0bbcc2a60a86f1a25db17c400332e899c9eeb30a8c0a25`，2,063 字节、44 行。

入口参数全为 u16，顺序 `a0,w0,a1,w1,a2,w2,a3,w3,own,scale,qnum,qden`，返回 bool。核检查四个 source weight、own、scale 为正及 `qnum<qden`；a 非负由 u16 域保证，qden 正也由此隐含。所有乘加先提升至 u64，返回：

\[
\left(\sum_{j=0}^{3}a_j w_j\right)q_{den}
\le q_{num}\,scale\,own.
\]

全部原始 u16 输入下左侧至多 `4*65535^3 = 1125848368021500 < 2^50`，右侧至多 `65535^3 = 281462092005375 < 2^48`。即使 guard 为假，先算算术也不会溢出。没有循环、分配、外部调用或状态写入。令 `M_ij=a_j/scale`、`own=w_i`、`rho=qnum/qden` 时，它能检查一个最多四项的非负增益行。

**核本身没有检验** own 是否确为全局 w_i、每个 w_j 是否属于真实边源、全部行是否共用 w/rho、所有节点/边是否覆盖、系数是否真是实际模型的增益上界、模型/拓扑版本与状态域是否一致、驱动与延迟是否有界、reset/split/merge 的实际状态映射是否满足界。零填充只可表示真正不存在的项；把一行拆成多个各自使用同一完整预算的 row4 调用不能证明原来的总行。其 [PROTOCOL.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hia_circuit_row4/PROTOCOL.json) 已明确要求 caller 绑定完整 M/v/q 与版本。

### 6.2 原始 ELF 和有限执行证据确实存在

[hia-row4-native-evidence.tar.xz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hia_circuit_row4/hia-row4-native-evidence.tar.xz) 的 Git blob 为 `08934649b74d231ceba9dc75a279c86c6e8ba79d`，18,584 字节，SHA-256 `d0ae07db5af009e0826a0117bf7230a4111c7ea1e371e28002781cc22590cdf1`。本轮只在内存读归档：13 个 manifest 列出的成员均重新核对 bytes、Git blob SHA-1、SHA-256；另有 manifest 自身，共 14 个普通文件。

其中 `row4.so` 为 13,712 字节、ELF64 little-endian x86-64 ET_DYN，实际字节 SHA-256 `1d96f593a3ba115d8aa2912de331b01b82e2160c10ec968bf393aba3d2ec3520`。原 build receipt 绑定 Core `c4de9381c488bc6eecb56ab018380bc307b6c74ed39414855b0b8f2f3c017e6f`、object `c3a0732cc9b32f79f4e4525253412cb93fede12a6dfc8a972a6b303f4acf70e8`、backend `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`。代码段 1,501 字节，导出 `row4`，导入 `abort`；SysV scalar ABI 为 12 个 u16→bool。记录明确 direct machine code=true、fallback=false、self_hosted=false，GNU ld 2.42 只链接已生成 object。

归档 `MEASUREMENTS.json` 中 24 个冻结输入，各自 baseline/candidate 都做 VM 与 native：**48 VM +48 native**。本轮用独立 Python 整数公式重算 24 个预期，逐项对照 96 个已保留结果，全一致；这是读记录后重算公式，新增 native/VM 执行数为零。原 native 两组各完成 24 个调用，均正常返回且 termination confirmed；两组 FFI 调用时间合计分别 111,511 ns、108,838 ns，子进程 wall 分别 111,764,649 ns、94,042,610 ns，不能据此宣称系统性能。

baseline/candidate 是同一 ELF，outcome=unchanged、adopted=false、net benefit=false。原 attempt 01 context 到期失败保留，后续只增加编排预算；外部成本未知、完整搜索成本未闭合。build 阶段的 `native_emitted_not_executed` 与后续独立 evaluation 回执并不矛盾。

### 6.3 Safe Core 缺口不能由同实现重发字节填补

row4 原始 scope 明示：独立 Safe Core profile 不覆盖其乘法、u16、十二参数 ABI。`encoding_check` 通过同一安装实现重发 object/ELF 并比对身份，不能排除共同实现缺陷。源级整数全域无溢出、有限 VM/native 对照、实际 ELF 身份是三个实质证据，但没有建立全部输入的 Core→最终机器指令 refinement。原 `universal_equivalence_or_native_refinement_proved=false` 应保留。

### 6.4 同头已有数学与 circuit host，不要重复发明

5824 的 [certificate_study.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/circuit_gain_certificates/certificate_study.py)，blob `63f463fcc2084881abd74ffc5fb335f9579f79f8`，已用 `Fraction` 实现完整方阵的 `certificate(a,v,q)`：检查 M≥0、v>0、0≤q<1、全部行的 `Mv≤qv`，并返回 slack 与权重条件数。还有 `append_cell`、保留共同权重的新增 Cell 算法、bounded-delay envelope、ordered products、单独稳定但切换发散的反例等。其 [CERTIFICATE.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/circuit_gain_certificates/CERTIFICATE.zh-CN.md) blob `98d2cf389263f62584feaa03a7141cafc798e95e` 已写共同范数、时变边、初始历史、状态维度/范数改变及持续增长条件。R12 的相关推导应注明这是既有研究，不应称为首次提出。

该 study 的输入是在 `study()` 中固定的精确矩阵案例，未导入模型或 HIA。原 `run_attempt_01.py` blob `e89abd93afb994b26d6954ef1e052a05aaef1016` 固定三源哈希、禁止 Python 优化、保留原日志和资源，仍是离线数学计算器的执行封装。它**不是完整真实图/参数的绑定器，也不是 row4 的 FFI driver**；其任意精度算术结果不能代替有限整数后端资格。

同头真实 [circuit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/codex-rs/hepta-automation/src/circuit_v2.rs) blob `c519558a37ebf595cd0a537de3441f6a58de18a8` 确有 durable sequential runtime：`CircuitDefinitionV2` 持有全部 nodes/edges、route/parameter/resource digests、max rounds/activations；compile plan 区分同 round DAG 与显式 feedback delay，`AutomationStore` 持久注册和推进 activation。另 [neural_circuit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/codex-rs/hepta-automation/src/neural_circuit.rs) blob `e9a492aad2a5caf4d72ea73cee3f947f4c505843` 的 successor 验证绑定旧 digest、版本单调及 capability 不扩张。

这两个文件的全文搜索与所选定义/校验/注册函数深读未发现 row4/HIA 调用、M/w/rho 的数值证书字段或 gain verifier。`parameter_bundle_digest` 标识固定材料，但不证明其中参数的真实增益；round 上界和显式 feedback 边也不自动等于数学定理要求的每 Cell 更新公平性。已有 graph/owner 可作为接入位置，无须再造调度器；仍需要把图身份和实际算子数值证明连接起来。本结论限定于这些精确源与所选调用搜索，不宣称远端所有路径都无其他实现。

### 6.5 最小真实复用切口与可重建性

直接复用原 `row4.hia`；已经有身份可验证的原 `row4.so`，不必再造同功能 kernel。最小新增层是宿主：从固定模型/图与有证据的非负有理增益上界构造完整行表、向上量化、共同 w/S/rho、own 与 source 节点绑定，并把初态、版本切换与生命周期映射纳入同一条件回执。缺真实增益推导时，只能称“对声明参数的条件检查”。当前最小范围应拒绝超过四个入项、不可表示整数、未知迁移与未证明调度，而不是静默截断或补零。细化设计见 [circuit_certificate_design.md](../circuit_certificate_design.md)。

原归档 `ARTIFACT_REFERENCES.json` 保留 HIAAgentService 的 context→candidate→Core admission→canonical emit→encoding→evaluate 合同和原 artifact 引用；编译由外部安装服务承担，不在 `package_existing_01.py` 中。后者只封装现有结果，不是 compiler 或全回路 driver。原 ELF 可作为后续受限兼容宿主的固定执行对象；若要求重新得到相同 ELF，须取得并核对同一 backend/worker/linker，不能只凭源码相同假定字节相同。该安装回执的 backend/worker 身份不等于本轮已取得它们的全部源码。

本 R12 基础上的 `research/cell-r10/hia/input/hia_sources.zip` 另有 65 个固定编译器源，`hia_agent_assembly.assemble_program` 与 `hia_program_native.build_program_machine` 提供本地直接发码入口；zip SHA-256 为 `3f5d78a3210af662ee8bb63bea6c6305aab8f6fd5e7831deee024f126ab017cb`。但其中 native module SHA-256 为 `df9b5dd322ff0d4fa896704fcba042ced1fa4361d52fa335bf2411bab1b3a05b`，不同于 row4 原回执 backend `929d12...`。它是可继续审查的本地重建途径，不是本轮已证明能重建原 ELF 的同一工具链；本次未编译或调用它。

本地复核裸库为 `/workspace/scratch/b1390e117dcd/hia-audit-git`；源字节缓存为 `/workspace/scratch/b1390e117dcd/hia-audit-sources/9cd8fdd98b183acd6d715440f102c6013a62b10b`，归档缓存为 `/workspace/scratch/b1390e117dcd/hia-audit-sources/08934649b74d231ceba9dc75a279c86c6e8ba79d`。这些路径方便当前工作区检查，远端可复现身份以前述 commit/path/blob/hash 为准。

## 7. 相邻 condition gate 的独立证明不可挪给 row4

5824 的 `hia_condition_gate_20261207/` 有更窄但更强的独立证据：固定 p∈{4,15,65}、lambdaQ24=2²¹，四个 u64 参数、23 个操作、单 block。它把 `p*M <= 10^6*lambdaQ24*2^24` 约束化为高字为零及固定门槛比较，避免乘法。原 native 90 个 case ×baseline/candidate=180 次调用，仍为同 artifact 的 unchanged 资格。

该目录的 [DIRECT_PROOF_RESULT_V2.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hia_condition_gate_20261207/isolated-proof/DIRECT_PROOF_RESULT_V2.json) blob `0ef43b3aa1168c6213c2aa99db30a45ecf2614c9` 记录独立 supplied-bytes 检查，`producer_reemission_used=false`，以 Z3 4.15.4 检查 caller contract 可满足及四项反例不可满足；覆盖实际 ELF 的 memory、SysV preservation、termination、Core-to-image 返回/abort/调用者内存关系。scope 是 `hia.safe-core.unsigned-acyclic-single-borrow.supplied-elf.x86_64.v1`，不是 HIA 全语言证明，也不覆盖 row4 或 Q24 有符号宽域函数。

证明仍假定硬件 ISA、checker/solver、loader、有效 caller、非返回 abort 等条件；不证明并发、故障、侧信道，也不授权执行。p/M 输入来自何种真实 Gram 构造、是否满足条件数推导前提，要由外层证明；返回 true 不证明任意声称为矩阵证书的输入有效。另一个 47-op 通用双字乘法方案仍保留历史 native 未知，不能与这个 fixed gate 混写。

## 8. 本次补审支持的工程判断

已有 HIA 工具静态链接、实际小域 native 计算、持久续体与原生 row4，值得按原语复用。下一步缺口主要是 **真实模型/输入/状态绑定、完整 owner 接线、具体学习规则及增益证明、跨版本和恢复语义、独立任务效果**，并不是再增加七个名称或再写一次单行不等式。

七类系统的判断须同时保留三件事：真实细分执行和研究工作已存在；部分原生构建与生产装配仍未完成；有限资格、静态证书、实际原生调用、学习改善、RSI 是不同命题。本文补强执行链及可复用边界，不关闭 RSI、开放任务净收益或动态全网络稳定性目标。
