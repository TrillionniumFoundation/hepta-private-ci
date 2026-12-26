# HIA 当前能力与版本边界：只读复核

## 结论

**“HIA 不会浮点”和“已有 native44 所以已经具备通用浮点/张量训练后端”都不准确。** 已核实的 HIA Core primitive 类型集仍是整数、bool、unit 与 byte/resource 类型；同时仓库确实包含用 HIA 整数程序实现的 finite IEEE-754 binary64 解析和最短 round-trip 打印。后者是实际数值能力，但不是 f32/f64 算术指令、张量类型或 GPU 训练算子。

另外，**23-op 是一个特定条件门程序的长度，不是整个 HIA 语言的算子数；native44/41 links 是产品模块/链接数量，不是新增 44 种数学算子或 41 条神经连接。** 应分别记录语言 contract、具体程序的数值/机器码证据、产品调用集成，以及当前部署。

本轮只做远端读取和本地审计材料整理，没有修改、合并任何 HIA 分支，没有发送外部消息，没有运行新的 HIA 原生构建或训练。

## 1. 三个已经核实的源码身份

| 对象 | 精确身份 | 本轮实际观察 |
| --- | --- | --- |
| `hepta-private-ci` PR #8068 | `c51d6b43e34fcad84dede68f4824ed89780e31b4`，分支 `codex/hia-responses-dispatch-20261207-b313` | 仍 open、未 merge；包含 native44 产品迁移 |
| 该 PR 固定的 HIA 编译器 | `TrillionniumFoundation/Hepta@0de5657a80f96b138525ac7ee9ce11712a83a10d` | commit 时间 2026-11-14 22:27:55 UTC；标题为增加 v9 的 64-bit buffer load/store |
| 本轮读取时 Hepta 的 `main` | `56a6b17d4a01da4b11ebba547575e9b7981a9600` | commit 时间 2026-12-07 11:18:55 UTC，合并 #1230；当前 `hia_schema.py` 的 latest primitive 是 v8 |

固定编译器版本由 [`hia/toolchain.json`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c51d6b43e34fcad84dede68f4824ed89780e31b4/hia/toolchain.json#L1-L7) 直接给出，PR 说明再次明确编译器仍固定在 `0de5657…`，独立 Hepta merge 不改变这个选择。native44 是新增产品模块与消费者调用，不能当作另一套新的 float/tensor 语言版本。

`0de5657…` 的 primitive registry 包含 v1–v9，v9 profile 为 `closed-ssa-fixed-width-byte-memory-64-v9`；当前 Hepta main `56a6b17…` 的 registry 包含 v1–v8，latest profile 为 `closed-ssa-parameter-loan-returns-64-v8`。本轮不推断这两个分支的收敛或删改原因，只报告各自实际内容；不能用时间先后自动替代精确 profile 选择。native44 中核查的 request/stream 模块均显式使用 `hepta.hia.program.v8`。

实时 `h.hia_describe(section=manifest)` 本轮返回 `HIA_OBSERVATION_UNAVAILABLE / unknown`。按它提供的原始 job identity 继续只读查询，原 job 已终止为 `failed / exit 127`，原因是配置的 HIA release Python 可执行文件不存在。没有重发请求、重启服务或改配置。因此，本报告能确认 GitHub 源码边界，**不能确认运行中 HIA 服务当前加载了哪一版 language catalog**。详见 `READBACK.json`。

## 2. numeric / float / tensor / layout 的真实能力

| 维度 | 已核实实现 | 不能由此推出 |
| --- | --- | --- |
| Primitive scalar | i/u8、16、32、64，isize/usize=64，bool、unit；checked/wrap integer 算术、比较、cast、select | f32/f64、i128/u128 primitive；隐式精度或溢出规则 |
| Byte memory | buffer/readbuf/mutbuf、显式 borrow/lifetime、界限检查、bulk/range/overlap 操作；链式资源 | tensor dtype/shape/stride/contiguity 语义自动成立 |
| Pin 中的 v9 | 四个显式 endian u64 byte-memory 指令；允许 unaligned offset，先验证完整 8-byte 范围 | float vector loads、SIMD/GPU、tensor layouts；旧 v8 自动接受 v9 指令 |
| Binary64 输入 | HIA 整数程序解析 JSON number，并产生 nearest/ties-to-even IEEE binary64 bits | primitive f64 arithmetic；任意数学函数或训练算子 |
| Binary64 输出 | HIA 整数区间算法产生 shortest round-tripping finite binary64 文本，保留负零等 wire 规则 | host object traversal、完整原生 JSON serializer、全输入机器码 refinement 已全部完成 |
| Nominal layout | composite record/enum/task 类型、实例化身份、flattened offsets、partial-record 状态、loan origin | neural tensor rank/dtype/strides，模型间表示自动对齐 |
| Code layout | `hia_entry_layout.py` 有 opt-in LLVM `guarded-outline-v1`，只处理特定无副作用 unsigned entry guard | Tensor layout optimizer；公共 direct `hia_emit` 路径已经采用它；硬件 refinement 或性能资格 |
| ML 算子 | 整数与 bytes 可手工组织固定点/量化算法；有闭合 primitive 操作表 | 已有 first-class matmul/conv/attention/autograd/GPU 训练后端，或 BP 可被普遍取代 |

### 2.1 类型与操作边界有源码依据

[`Hepta@0de5657:hepta/hia_opcodes.py:16–27`](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/hepta/hia_opcodes.py#L16-L27) 给出封闭类型集与 effects；第 151–206 行生成完整 primitive operation table。当前 [`Hepta@56a6b17:hepta/hia_opcodes.py`](https://github.com/TrillionniumFoundation/Hepta/blob/56a6b17d4a01da4b11ebba547575e9b7981a9600/hepta/hia_opcodes.py#L16-L23) 的 scalar 类型仍相同。两个版本都没有 primitive f32/f64、tensor 类型或 matmul/conv/autograd 操作。

这不意味着整数语言原则上不能编程实现浮点或矩阵算法。已经存在的 binary64 编解码就是反例。准确限制是：**本轮没有发现具备通用 FP tensor 语义、训练 kernel 实现与相应执行/数值资格的现成接口**。必须先明确真实算法、布局、舍入、失败处理和后端，再谈质量与性能。

v9 的四条指令是 `buffer.load.u64.le/be`、`buffer.store.u64.le/be`。[`HIA_WORD_MEMORY_V9.md`](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/docs/HIA_WORD_MEMORY_V9.md) 明确 offset、length 为 unsigned64，先验证 `offset <= length && 8 <= length-offset`；失败 store 不改任何 byte，保留原有 borrow/alias 约束。文档还明确某些独立 native JSON/authoring profiles 仍维持旧范围，不会自动升级为 v9。

### 2.2 已实现的 binary64 是什么

[`HIA_AGENT_BINARY64_NATIVE.md:8–25`](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/docs/HIA_AGENT_BINARY64_NATIVE.md#L8-L25) 与实际 `examples/hia_bootstrap/agent_binary64.hepta`、`hepta/hia_agent_binary64_native.py` 相互对应：HIA 使用三个私有、定长的 128-limb base-2^32 大整数，完成十进制词法和舍入；Python 分配受控 buffer、装载已固定 image，再通过 `struct.unpack` 把返回 bits 装箱为 Python float。

[`HIA_AGENT_BINARY64_FORMAT_NATIVE.md:8–28`](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/docs/HIA_AGENT_BINARY64_FORMAT_NATIVE.md#L8-L28) 与 `agent_binary64_format.hepta` / adapter 对应：输入 8-byte IEEE bits，输出容量 32 bytes，私有 workspace 8192 bytes；整数区间算法生成最短 round-trip 字符串，finite binary64 域有效，NaN/Inf 拒绝。当前 main 与 pin 的这些文档和 adapter Git blob 相同。

源码中有真实独立 VM 与 native 执行测试路径：`tests/test_hia_agent_binary64_native.py` 校验 exact midpoints、subnormal/overflow、canary、并发 private buffers、禁用 hosted decimal conversion 后的选择路径；`tests/test_hia_agent_binary64_format_native.py` 包含每个 finite exponent 邻域、两种符号、随机位串、notation threshold、负零、非有限拒绝和禁用默认 numeric printer 的 Agent wire/digest 路径。

**本轮读取了这些实现与测试源码，没有重新执行测试；不把测试文件存在写成新的通过结果。** 两种 profile 都是明确 opt-in，默认未切换，invalid image fail closed；host object graph、通用 JSON traversal、manifest custody、SQLite 等仍由宿主承担。`SELFHOST_SUPPORT_EXTRACT.json` 保留当前 main 的对应声明，且声明自己不是执行证据或整个编译器正确性证明。

## 3. type / effect / stream / dispatch 的实际边界

HIA 有实际的类型、CFG、资源与 effect 检查，不能说只是给函数起个名字。primitive effects 为 `alloc/read/write/trap`，call 传播已验证 callee effects；borrow 生命周期、mutable alias 拒绝、资源移动/回收、完整 CFG join 与 return cleanup 都有具体规则。composite v1–v4 进一步包含 nominal record/enum、partial record、参数来源 loan return、cooperative task 状态与 poll/cancel/join 协议。**cooperative task 类型不等于已经实现跨主机异步调度器或 WAN 传输。**

native44 产品迁移已经让一部分策略通过 HIA native 真正执行，宿主负责执行经检查的决定：

| 模块 | HIA 持有的决定 | 宿主仍持有 |
| --- | --- | --- |
| `responses_dispatch` | event-name、必需字段、tool-ID 优先级、错误分类 | JSON decode、payload、HTTP/TLS、异步传输、日志 |
| `responses_stream_state` | SSE phase/observation 转换、saved error、EOF/timeout 选择、send ack、完成停止 | async polling/timers、channel send、serde、metadata、opaque payload |
| `responses_websocket_state` | 单请求 WebSocket 生命周期、wrapped-error 优先级、send ack、Keep/Retire | socket pump、async 调度/取消、HTTP/TLS、timers、serde、payload |
| `request_retry` | RetryOn eligibility、完整 u64 retry budget、checked next attempt | f64 jitter/backoff、Duration、RNG、sleep、transport/auth/payload effects |

这由当前实际 Rust caller 再次确认：[`retry.rs:27–53`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c51d6b43e34fcad84dede68f4824ed89780e31b4/codex-rs/codex-client/src/retry.rs#L27-L53) 的 `hia-native` 分支调用 native adapter；[`hia_request_retry.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c51d6b43e34fcad84dede68f4824ed89780e31b4/codex-rs/codex-client/src/hia_request_retry.rs) 调用真实 extern symbol，验证完整 request echo、reply length、保留字段、eligibility、next attempt 后才返回。native reply 失真成为错误，不 fallback 到另一套决定。`retry.rs:57–65` 的 jitter/backoff 仍实际使用 Rust f64；第 113–123 行在决定通过后才做 backoff、telemetry 与 sleep。

SSE 的 `hia_stream_state.rs:68–73` 和 WebSocket 的 `hia_websocket_state.rs:181–187` 同样通过 feature-selected `wire::call` 执行 checked native transition。主机执行 effect 的边界仍在原 Rust owner。

### native44 数字的正确解释

`hia/toolchain.json` 有 **44 个 build modules**；`hia/migration.json.native_link_gate.actual_opt_in_link_modules` 有 **41 个 links**；**42 个 borrowed-buffer entries、2 个 scalar entries、10 个 build owners、38 个 installed-CLI required symbols**。其中 `utf8_boundaries`、`uuid_matches`、`template_parser` 为 oracle-only。数字描述构建成员和连接状态，不代表 whole-product 覆盖率或通用数学算子规模。

PR #8068 报告了 native44 B1/B2/B3 fixed-point、89,296 次 retry raw ABI calls、128 个 receipt mutations、client/API native/default 相关 package 通过；这里标为**已读取的历史资格报告**，不是本轮重跑结果。源码中的 qualification metadata 有些先于 PR 后续 Core policy 测试更新，不能把旧的 pending 标签或新的局部门槛当成完整产品状态。

仍明确为 false 的有 `whole_codex_rewritten`、`production_dispatch_migrated`、`default_release_migrated`、`workspace_qualified`、`performance_qualified`、`legacy_source_retired`。15 capability groups 仍是 **12 pending、3 partial**；`hepta_cells_and_adapters` 仍 pending。已实现的控制模块不能被升级成“整个 Cell 学习和训练系统已经改写为 HIA”。

## 4. 修正旧 23-op 与 refinement 表述

旧研究报告第 281–287 行明确：23-op 是限制 `p∈{4,15,65}`、`lambda=1/8` 的固定条件门；180 个 native 观测来自同一 artifact 的 baseline/candidate 自比较，因此 outcome 是 unchanged，未 adoption，没有速度优势。

其较强结果是独立验证器在固定 caller/loader/栈模型下对同一 Core/object/final ELF 检查五项 SMT obligation，得到 caller nonvacuity SAT 和其余四项反例 UNSAT。它既不是 HIA 全语言仅有 23 个 op，也不是全语言 native、浮点训练、实际 usefulness 的证明。

相应 [`HIA_SAFE_CORE_MACHINE_VALIDATION.md`](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/docs/HIA_SAFE_CORE_MACHINE_VALIDATION.md) 的 profile 是 `hia.safe-core.unsigned-acyclic-single-borrow.x86_64.v1`，限制 scalar/CFG/borrow/机器指令与 ELF/ABI，结论是在独立 Core/x86/ELF 模型内的 all-input 对应；不是硬件 ISA 或 whole-selfhost 编译器的内核证明。

建议主报告使用这段表述：

> HIA 已有可检查的整数/byte-resource Core、nominal 类型与生命周期规则，并已用整数算法实现 binary64 编解码；native44 则把 41 个产品调用连接到特定 HIA 模块。当前读取的 Core 仍没有通用 f32/f64 tensor 算术与训练算子资格。用于 Neural Circuit 时，可以先承担精确接口、预算、消息/状态转换和可复核的固定点 kernel；浮点训练 kernel 仍需单独建立 dtype/shape/stride、数值误差、后端执行与完整成本合同。语言本身不产生表征对齐或用户效用增益。

## 5. ESA 2026 arbitrary MatMul PoUW 原文核对

正式主来源为 Komargodski、Weinstein，[*Proofs of Useful Work from Arbitrary Matrix Multiplication*](https://drops.dagstuhl.de/storage/00lipics/lipics-vol388-esa2026/html/LIPIcs.ESA.2026.2/LIPIcs.ESA.2026.2.html)，DOI `10.4230/LIPIcs.ESA.2026.2`。

摘要直接写：**“We conjecture that our protocol has optimal security”**。§1.3 明确 soundness 依赖新的相关低秩问题困难性；§4.5 明列 Assumption 10，再条件性推出 security。`1+o(1)` overhead 的基线是 naive MatMul，不是针对一切可能算法的无条件最优性。§6 Problem 14 仍将包含 rounding/floating-point 的实数版本列为开放问题。它可以提供具体研究方向，**不能替代 Trillionnium-Chain 的实现映射、全部策略成本、对抗尾界和共识组合证明**。

原文定位：HTML 第 8、85、303–314、370–373 行。以上只是条件与范围核对，不对论文另行声称形式化验证。本轮没有改动 Chain 的 HOLD_NO_GO 状态。
