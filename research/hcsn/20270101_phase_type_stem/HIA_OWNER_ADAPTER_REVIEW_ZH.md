# 完整 HIA Phase 步骤接入既有 owner：最小合同与真实缺口

本报告仅审阅固定源码、接口和既有资格记录，没有构建、调用模型、执行测试或产生新任务样本。
四相过滤模型、实际 17 F32 参数和完整 p4 状态已经具备兼容基础；仍需完成入口适配、真实构建准入及 owner 恢复资格。
现仓已有可复用的安全 HIA crate，不需要新增 parallel owner，也不应把 unsafe 放进 `hepta-neuron`。
但现成 API 与已资格 Phase ELF 的 ABI、构建身份不同，不能只打开 feature 就宣称接线完成。

## 1. 来源与资格身份

Rust/安全桥补查固定于 `TrillionniumFoundation/hepta-private-ci@8e5390d23fde8261f67c2dddbd7ead86122358da`。
20 份固定原件均核对 Git blob；完整路径、SHA256 和固定链接见 [HIA_OWNER_ADAPTER_READSET.json](HIA_OWNER_ADAPTER_READSET.json)。
数值部分沿用已发布 `tools/hcsn/phase_type_stem_20270101/` 的 attempt02，7 份构建源逐件匹配原 SOURCE_FREEZE。
以下是决定接口结论的代表身份；路径均相对于仓根。

| 来源 | SHA256 |
|---|---|
| `codex-rs/hepta-neuron/src/phase_belief_cell.rs` | `f89d10b7dcdf163eaf2bacbca86bbea9acbccd769342cd39e3ba2791a2937a03` |
| `codex-rs/hepta-neuron/src/cell.rs` | `2d4054f16df6598363d87875690a04eca786229dde780ccfeee24da9097a8493` |
| `codex-rs/hepta-neuron/src/cell_journal_transition.rs` | `9b9a5585ea95ec35cfcf1ff6f05a0bcabcd581a0ef2cd233e34e1147692fe25b` |
| `codex-rs/hepta-neuron/Cargo.toml` | `40fef0ac69a615a466daecf2ca74a0e234c88decbd6a3ee426717f52f1dfc897` |
| `codex-rs/utils/hia-native/src/borrowed.rs` | `64befd08864665eaa9bfe8d9bd8364e6ad07eb3bfa47a8a72da7ab423e910228` |
| `codex-rs/utils/hia-native/src/binary64_affine.rs` | `d02842fe4e16fb152729ddc23caa14539d92c7e2fdf72678c330e76e0979d171` |
| `hia/cargo_build.rs` | `14c86695afacc5b2698738c206e3a4b5e069da525c378aa76b76700d39eeb48b` |
| `hia/build.py` | `3b336a429a8b21eb5a18b337c9592e4338e0f6880fb3790790c143886846150b` |
| `hia/toolchain.json` | `ddead03746358f04292fb9ebeb9ba60956b83f44efcb7e2800bd16b7b910fceb` |
| `tools/hcsn/phase_type_stem_20270101/native_full.py` | `2749c4dc4542c7ebd00b07562316966ecb3dbcf3965e230bd610299d2e51a652` |
| `tools/hcsn/phase_type_stem_20270101/native_full_PROTOCOL_V1.md` | `6a275e93dc8ea0e42ca030d2bad0338477501fcff035a7cc5fcd457b5dbfabc6` |

既有完整 HIA source/runtime 为 `f5a0606b38388fdba2de9e0cc3dbba6b1d201ea05e6aaae05caca75b08620c8f`，
ELF 为 `c2e79d1f26949d180f1188392529af916234d0b622e008996788dd19c7765263`，编译器为 Hepta `809f3523b585a33f2229db941de052cce9b35be8`。
其最终有限面板为 179 数值例及 33 ABI/参数例，212 次物理调用；两轮合计 424 次仍是同一面板。
host-order 位差为零的对照是 Python 的 Rust 操作顺序转写，没有执行 Rust binary；不能用于声称 Rust owner 已消费 HIA、跨运行时位等或继承旧 12k 轨迹资格。

## 2. 参数、时间、状态与输出

| 层面 | 已对齐部分 | 接线必须保留的约束 |
|---|---|---|
| 参数 | rate 与两传感器共 17 个实际 F32 word；同相位分组、互补和发射下界 | 搬原 bits，不重算十进制值；rate 端点按 F32(1e−6)/F32(1e6)，不能提升后用精确十进制下界误拒 |
| 时间 | HIA 的 dt/H 为 `[0,2^53−1]` 整数微秒 | owner 保留非零绝对 u64 时间、首事件 seq1/dt0/uniform、后续 checked_sub 且 `1≤dt≤max_gap`、绝对 `timestamp+H` checked_add |
| 状态 | 完整观测时刻 posterior p4，而非只存 p0+p1 | 完整四个 F64 bits、配置/代际/时钟/来源/seq/前驱摘要进入原 checkpoint；forecast 不前移保存状态 |
| 输入 ABI | 200B，25 个 little-endian u64 | 4 prior bits、17 零扩展 F32 words、2 观测码、dt、H；`−Q/0/+Q` 映射 `0/1/2`，每传感器先负行再正行 |
| 输出 ABI | 72B：posterior4、evidence、forecast4 | 解码后沿用原 Rust Q24 round()/signal/checkpoint 逻辑；不要把 LE 原始字节当成现 checkpoint 的 BE 摘要编码 |

HIA 不接收绝对时钟、max_gap、generation 或来源权限，这些是调用前必须完成的 owner 校验，不是放松已有事件合同的理由。
普通后续同刻 tick 仍被拒绝；不能因为纯数值入口接受 dt0 就把它当作重复事件准入。
额外 evidence 可在边界验证和诊断中使用，初次接线不要求修改 journal/checkpoint schema。

存在一个小范围 guard 差异：Rust frontier 校验有限、非负及 sum 误差≤1e−12，未显式检查每项≤1；HIA 明确检查该上界。
例如 `[1+2^-52,0,0,0]` 满足前者的概率数值 guard，却不满足后者。
这不是一个已证明可经私有合法构造产生的坏 checkpoint；它只是验证域不完全相等，接线应显式拒绝，不能 clamp 后冒充旧 bits。
两端均拒绝 prior 的负零；不要在序列恢复时用数值容差替换 `Eq`。

## 3. 原 owner 的调用和精确恢复合同

`cell.rs` 从真实模型输出形成 tick 后调用 native.step，得到提案的 checkpoint 和 signal。
普通无重试的新 journal commit 在 `cell_journal.rs` 再调用 `validate_commit`，后者再次 native.step，并检查完整 checkpoint 等于提案。
随后 `cell_owner.rs::commit` 只发布已验证状态，不再计算 kernel。因此这条普通持久化路径已有两次 kernel step；它不是一次 owner 操作只做一次 FFI。
恢复每个普通 commit frame 时，`cell_journal_codec.rs` 调 `validate_commit` 再算一次；genesis 安装、已有 receipt 去重及额外 readback 需要分别计数。
新 HIA 适配器的一次数值入口只能保证每次 kernel 调用一次 FFI；实际事务、重试、只读复核和恢复的调用总数必须另记。

普通 CJ03 依赖原 tick 和 receipt 摘要重放；仅以≤2e−11 接近旧 posterior 无法通过 checkpoint digest/Eq 合同。
新的数值后端必须同时进入 live proposal、commit 校验和冷恢复，并绑定实际 Rust consumer、入口包装、静态产物、编译器、平台及相应构建身份。
原 Python 包的 f5a… 身份不能单独充当完整 Rust consumer 身份；也不能沿用旧 Rust runtime_digest 隐藏后端变化。
严格 shadow clone 与 forecast-only genesis 都保留同 numerical runtime 条件，不能借 horizon 分化偷偷迁移后端。
最小初次资格使用原 owner 的独立 HIA 配置和新 journal；旧 journal 的跨后端迁移仍需单独合同和回放证据。

## 4. 已找到安全边界，但 ABI 和构建资格不相同

固定提交的 neuron Cargo 已有 `hia-native` feature 和 optional `codex-utils-hia-native` 依赖。
较早本地 Cargo 缓存未包含这些字段，已在此次固定源补查中排除，不能据旧缓存称当前仓库没有安全桥。
现成安全 API 示例为 `binary64_affine(source: &[u8], output: &mut [u8], workspace: &mut [u8]) -> Result<u32, NativeAbiError>`。
unsafe 位于现有 utils crate 的私有 `borrowed::invoke`；业务 crate 可继续 `forbid(unsafe_code)`。

这里有两个实际不兼容点：

1. 现桥是三个借用 buffer、六个 C 参数，返回输出长度，或 `0xffffffff/0xfffffffe` 错误。完整 Phase 是两 buffer、四参数，返回高32 ABI/低32 Core 的 packed status；成功为0。不得 cast 成现 Entry，也不得把成功0解释成有效零长回复。
2. 现 `link_native` 检查命名符号、静态 ET_REL/object/archive、源码与 lock、实际 B1/B2/B3 等准入材料；`build.py` 限定 locked f0 的三buffer/u32 或两u64/u64 profile。现 lock 为 Hepta `dc7c2d68440cc030426054e19665b6f20a85290a`，189 模块没有 Phase。本轮 809f 的独立 `.so` 不是该静态准入材料。

`hepta-infer-core::cell_worker` 是队列/缓存/路由状态机，不执行模型；worker-host 的 `ModelDriver`、`NeuronFeatureDriver` 是已有模型/授权执行接口，后者传 Q24 feature/readout。
它们不是可直接搬完整 p4 bits 的同步 Phase ELF 调用，也不能替代恢复时的纯 kernel 重算。最小数值接线应沿现有安全 HIA crate，而不是增加模型 worker 或用 Python subprocess 假称 Rust 原生消费。

## 5. 最小实现范围与尚待关闭项

建议保留冻结 809f profile 和全部旧资格，另加最小 f0 三buffer入口包装，沿现有 utils HIA feature、模块注册和完整 B3 静态准入构建新产物。
包装可把成功改成72字节回复并按既有桥表达失败；这是新的入口合同，必须明确错误映射与构建身份，不能冒称旧 ABI/ELF 已获准入。
B3 是否完整接受现有 binary64 函数体，仍需实际构建确认；本次没有执行，不能把源码可改写等同编译成功。
现 build.py 没有单 module 选择参数；向 lock 的189模块新增 Phase 后会按190模块及平台件构建，不能把这条实际构建范围描述成只编一个小核。
不得降低现有 B3/源哈希/产物检查来接纳旧 `.so`；若将来选择另一封闭 artifact profile，须单独审定其准入和资格范围。

业务层只增加受限 backend 分派与字节适配：原参数解析、frontier、Q24 读出、checkpoint/receipt、sealed kernel 和 journal 协议保留。
身份的最小实现是私有 sealed numerical_backend_profile 与 admitted_build_seal：旧 Rust 构造和摘要域保留，新 HIA 摘要域再绑定实际后端与准入构建。不能仅用 cfg 替换算法而沿用旧身份。
原 validate_runtime 的 native_config、checkpoint.config 和 journal definition/header 绑定继续生效；strict clone/forecast 兼容比较还须明确包含相同 backend profile/seal，拒绝跨后端借 H 迁移。
完整 Rust 可执行文件摘要由 host attestation 绑定；不要把最终 binary 的自身摘要嵌入自身而产生不可满足的自引用要求。
定义身份/构建不符在准入拒绝；输入域、status 或输出域不符在形成或提交提案前拒绝。不得静默 fallback Rust 后仍记为 HIA。
原四参数入口 Core1/2/3 分别表示形状、参数域、数值拒绝；拒绝不写输出、输入不变。新包装必须冻结对应映射和先失败后提交语义。
旧借用 ABI 对每个区间的最大 extent 为256B，要求200B输入和72B输出不重叠；同一分配中的不重叠区间合法，不能把两区间长度之和误当成256B限制。
有效 allocation、借用不重叠、loader/链接及底层 trap 仍在可信边界内；有限返回码控制不证明任意坏指针或进程崩溃可恢复。

真正尚缺的最小 gate 为：实际 Rust 调用实际静态 HIA，独立数值/实际 Rust 对照，原 owner admission→step→commit→冷恢复的完整 bits/digest，以及错误不提交。
它应记录实际 kernel/FFI 次数与实际运行资源，不继承旧面板的 owner 准入、时延、设备、跨后端位等或任务能力。
可立即开始这一有限接线实现；目前不能只复用已有函数签名就宣布接线完成。没有必要创建新 owner、修改旧权重或新增大模型外壳。

本次范围为20份固定源码及既有完整 HIA 材料的有界接口审查，不是全仓 native loader/worker 的安全证明。
