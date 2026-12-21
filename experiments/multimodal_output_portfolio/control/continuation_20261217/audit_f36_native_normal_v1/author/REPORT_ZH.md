# F36 原生构建绑定与普通功能回归交付

## 结论与执行状态

F36-01 的原仓构建入口已经定位：`tools/hcsn/identified_content_r13_20261101/native/ABI.md` 64–78 行明确给出 Linux 上的标准库 Rust 动态库和 checkpoint CLI 两条 rustc 命令；这份原文的 Git blob 是 `2e4516e553284af2e9b372525bb5fdaa7c2c955b`。F36-02 的 forward 入口和完整模块图也已核实，可用标准 rustc 编译，不需要 Cargo 包；仓内尚未找到针对该入口的历史构建脚本或 LEARNED2 model/tape fixture。因此这里将 R19 命令准确标为“由实际模块图新绑定”，将随附有限 fixture 标为“新准备的正常功能数据”。它们都不是历史训练或历史测试成功证明。

所有动作只有只读源码、普通 Git 完整性和静态文件准备。本 agent 没有执行 rustc、Cargo、Python verifier、native、H、模型或测试，没有写 ref，也未将上述命令作为远端 PROCESS 派发。B36 原 postimages/DELIVERY 未改；B37 RSS 提案也未改。B38 已 normal fetch 50 个原 blob，但新语义阅读仍为 0；本优先任务不增加全仓 coverage。

## 1. R13：原文直接给出的两个构建产物

固定源仍为 main `9b849ab60cb26677831b3fcac409317093e9585e`，完整树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。R13 原 ABI 文档 66–74 行明确 library 和 checkpoint CLI 都只使用 Rust 标准库：

```sh
rustc --edition=2021 -C opt-level=2 --crate-type cdylib --crate-name hcsn_r13_prepared lib.rs -o "$F36_OUTPUT/libhcsn_r13_prepared.so"
HCSN_NATIVE_SOURCE_SHA256="$F36_SOURCE_DIGEST" rustc --edition=2021 -C opt-level=2 --crate-name hcsn_events_r13 events_main.rs -o "$F36_OUTPUT/hcsn-events-r13"
```

命令的 cwd 是上述 native 目录。此处 F36_OUTPUT 由 ROOT 在隔离 worktree 外绑定到一个新的实际目录；不是假定目录已经存在，也不改变 HOME。SOURCE_BINDINGS 与 BUILD_COMMANDS 将每一源、参数和环境增量列明，ROOT 只需正常绑定绝对路径和既有资源配置。

第一产物 lib.rs 3–5 行直接声明 core/prepared/sha256；第二产物 events_main.rs 2–6 行声明 checkpoint/core/events/prepared/sha256。core.rs 是二者共用的实际数值模块，修复并非只改无人引用的文件。C ABI 的 propagate 和 observe 通过 prepared/core 的 probability_mass 路径执行；events 94–99 行及 checkpoint 30–54 行也实际调用它。原 sha256.rs 仅作为未变的普通完整性依赖保全，没有研究密码算法或寻找弱点。

| 原源文件 | 固定 Git blob |
|---|---|
| checkpoint.rs | 01b800a5d3a68115c2343d02b7751b932d805a91 |
| core.rs | 76a39ffd78be92601b9a48af7c375d30133046e4 |
| events.rs | 0c9ca47f91786a1f3fb0283cc0afbcbe33c8fc11 |
| events_main.rs | 6a7444d65016ceee3583e532ab999fe3e780cf00 |
| lib.rs | 4837df6ec4c9369c15257f01ab82dc7297ed02d4 |
| prepared.rs | 678031ffbbcf8598811527caf4ef54de597404dc |
| sha256.rs | bbfb33fb099cca106e40a21a35d3c7eb52d076d6 |

原 ABI 要求恰按表中顺序拼接七个完整文件，再取 SHA256。普通完整性计算得到原源 `28c61eda4094fe95ab1d9d367395fed1e9f16d78595213bd7a58079035f8bd02`；只替换 B36 core postimage 后是 `d1b47ad48e4db55e8ef11268aaa0c8c0caea3d0f6364444ae624529279bf81b9`。两者不同是正确现象。checkpoint.rs 15、65–66 行把编译时 SOURCE 与 cold restore 绑定；不得为了新版本读取旧 checkpoint 而放宽这个检查。回归将原版本生成/恢复自己的 checkpoint，新版本生成/恢复自己的 checkpoint，保留实际不同 source/checksum 字段，再比较正常状态/时间/计数/历史字段。

B36 core postimage 仍为 `4ac8c43df4ce462f649b429b93201f317b80f71e`（6194 B），唯一生产差异是在质量容差条件加入 `!mass.is_finite()`。没有改 MASS_TOLERANCE、生成元、传播 tail/work 预算或 ABI。

## 2. R19：真实 main → model → numeric/common 模块图

`tools/hcsn/learned_native_r19_20261102/main.rs` 的 3–10 行是完整依赖声明：同目录 model.rs、相邻 R18 common.rs、相邻 numeric R19 numeric.rs。四个文件已完整查看；只调用标准库，不需要 Python callback 或任何训练框架。适用的正常构建命令从仓根执行：

```sh
rustc --edition=2021 -C opt-level=2 --crate-name hcsn_learned_r19 tools/hcsn/learned_native_r19_20261102/main.rs -o "$F36_OUTPUT/hcsn-learned-r19"
```

这条命令是根据真实模块声明新绑定，不能写成已经找到的历史脚本。相邻 owner_main.rs 是另一程序：它还链接 learned_owner 与 mailbox/provider；F36-02 改的是纯 forward main，不需要运行 owner/fault/恢复注入流程，也不因 owner 存在就声称模型生产接入闭合。

| 真实编译文件 | 固定 Git blob | 消费关系 |
|---|---|---|
| learned_native_r19_20261102/main.rs | 0fd880b8e0f5e6f1a891c5131e32a77643a0d129 | 原 MODEL/TAPE/OUTPUT 三参数入口 |
| learned_native_r19_20261102/model.rs | f1391e85b38449b2214b6d9968966d2b271539a8 | Model::open 与 initial/write/advance/choose/apply_read/answer |
| native_owner_r18_20261101/common.rs | 714653c8ec601af313ea10a694542e885fb8027c | Result、ensure、bounded read；模块内还有 std File::lock |
| native_numeric_r19_20261102/numeric.rs | 8001d0808a896c681a3f40dc59114f8e5c6fffd5 | 真实 40×40 有限生成元传播 |

仓内 `codex-rs/rust-toolchain.toml`（917d2492264a35bc9c0feaef41878d8825870866）声明 1.96.0。ROOT 必须正常记录实际编译器身份；这里没有假定本机装有此版本，没有安装或修改 toolchain。公共模块即便有未调用函数，仍须编译器支持其中标准库 API，不能只因为 forward 不走 lock 就忽略编译要求。

B36 main postimage 保持 `1c8bb3b4185e6f6036f313fcbfb64c0724906670`（2550 B）：split_whitespace 后仅加普通非空检查，原合法 WORLD/QUERY 行全部保持。真实 CLI 是 `hcsn-learned-r19 MODEL TAPE NEW_OUTPUT`；输出用 create_new，错误通过既有 main Result 打印并 exit2。

## 3. 已有 fixture 与新正常回归数据分别说明

准确的 repo code-search 结果和完整目标前缀清单随 SEARCH_OBSERVATIONS 保留。R13 的原 ABI 文档给出了模型/脚本语法，但本次未找到该目录的具体输入 fixture 或测试 driver。R19 的 LEARNED2 检索仅命中 model loader；没有找到可固定的历史完整 model/tape。搜索不覆盖未跟踪目录、远端临时文件或所有历史版本，故本报告只说“在这次已核固定树及正常检索中未找到”，不把零结果当无条件不存在定理。

为使 ROOT 可进行实际正常功能验证，随附六个新的有限文本 fixture，且 verifier 完整静态源已准备：

- R13 C ABI 使用二维对称生成元、归一化先验和普通正似然，覆盖 mode0/1、Bayes、既有 Normalization 返回以及 caller 输出不变。全部 ctypes 缓冲区按原 ABI 的实际尺寸正常分配；没有空指针、错位、极端聚合、攻击或密码相关输入。
- R13 event fixture 是六状态零生成元、version7、state0 的合法先验。init advance0.25，再用同一 binary 的 checkpoint resume advance0.25；应保持 state0、零事件、正常时间累加。这是正常持久化链 smoke，不能替代随机源、一般迁移或整组科学证书。
- R19 fixture 是明确的 synthetic constant-head LEARNED2：40 状态对称配对生成元，gamma1、phase0、uniform symbol fold/channel、全零 hidden 权重与固定 H2B=[3,2,1,0]。header 的64字符身份来自 fixture 标签的普通 SHA256，明确不是训练 checkpoint 身份。
- 合法 tape 有两条 QUERY：light controller 固定阈值0.125，费用0.25与0.0625，预期分别不读/读，固定 head 选择0；它仍实际调用原 loader、传播、选择和输出代码。验证两行完整205列、有限值、belief mass，并要求原/新正常输出逐字一致。
- patched-only 空记录检查要求受控 exit2、原普通错误文字、已完成正常输出前缀保留；不执行原 baseline 的空行 panic。另验原/新空文件行为和 patched create_new 不覆盖已有正常输出。

该有限菜单没有训练、没有检验新方法优于 baseline，没有验证模型学习质量，没有运行全仓测试。特别是它不以极端浮点输入复现 F36-01；新成功返回有限性的代码条件通过静态审阅确认，正常数学接口的实际回归由 ROOT 运行并判定。

## 4. F37 RSS 目标：已有测试源，但构建 manifest 仍缺失

原 `digital_read_before_20261031/native/main.rs`（dd8ad7f25e29e412e8cc102f06275697ddafa086）2–11 行声明 cell/content/owner/policy/port/runtime/store/task 和 cfg(test) tests。它还需要 serde、serde_json、libc、codex_hepta_neuron 及相关 types。原 Cargo.lock（a14fb585ad997fe1bfd7f03e8e2fe5234d0d4d1c）92–101 行记录包 `hepta-digital-read-before-native` 和依赖；110–113 行记录 libc0.2.191。编译还需 main.rs187 行及其他实际源使用的 HEPTA_TASK_NATIVE_SOURCE_DIGEST。不能把一份 lock 当 Cargo.toml，也不能由 lock 自动推导精确 feature/path/edition/bin 声明。

已存在 tests.rs（89c5126e6032414d8bb8292351e15293aeda380f，5980 B）中有8个普通单元测试：延迟 READ、终态取消、失败/修复、非法状态转移拒绝、deadline mask、既有仿真已知向量/事件状态、控制器选择、受控 packet basename。这里仅记录原测试接线与正常状态用途，没有执行测试、构造外部攻击或研究仿真 PRNG 的密码性质。该测试文件不直接验证 resident_bytes 是进程 RSS；F37 的新观测还需 ROOT 在正确 target/build 绑定后单独核。

固定树目标目录没有 Cargo.toml，且正常搜索未找到生成它的脚本。不能提供一个伪造 `just test -p hepta-digital-read-before-native` 并声称其可执行。F37 仍是静态 postimage；ROOT 如恢复原未跟踪 manifest，应先保全真实字节、依赖/feature与source identity，再跑原门。若另建新 manifest，则必须作为明确的新构建提案，不冒充旧合同，并遵循实际依赖/锁文件规则。

## 5. 原仓门槛和验收边界

根 AGENTS 的正常原件为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a。原 justfile a215a76cf407ace9715bca39c20497014e7dd4dc 的49–51行是 just fmt，81–93行是 just test→run-nextest。任何涉及实际 workspace Rust tests 的门仍用 just test，不写直接 cargo test，不跳过原测试/放宽 deadline/retry。本次新增 verifier 是独立 process/C ABI 的普通功能回归源，不替代已有 workspace 门，也不声称将尚不存在的 standalone Cargo target 接进了 nextest。

本批两生产改动未增加依赖，因此没有自行改 Cargo.toml/Cargo.lock/MODULE.bazel.lock。若 ROOT 后续为 F37 正式补依赖构建声明，仍须按 AGENTS 做 just bazel-lock-update 与相关锁文件；不能用本报告免除。

ROOT 的实际执行回执、完整退出状态、source pre/postimage、compiler 和 binary 身份、未改输入以及完整正常回归结果，才可将“可构建/正常回归”标为实际完成。本报告保留构建与 fixture 的历史缺口，且已经给出不依赖训练重跑的最小可审执行材料。
