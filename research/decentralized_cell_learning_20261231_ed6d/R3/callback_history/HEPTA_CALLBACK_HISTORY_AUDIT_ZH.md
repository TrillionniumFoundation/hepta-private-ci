# Hepta MCP 观测轨迹的因果边界审计与修复

审计日期：2026-12-31。本文记录本次独立源码检查与隔离修复；不把分支中的历史实验等同于本次执行，也不把研究接口等同于生产部署。

## 1. 冻结基线与并发开发

- 修复基线：`TrillionniumFoundation/hepta-private-ci`，`feature/hepta-ordinary-mcp-trace-20261231-ed6d`，`b3b23882307b27cf3c343dc3ac80190b40ab0c89`。
- 本轮初始 main：`a38fbc612f75d3eee608ac9e146e5cc0f2682879`。
- 本轮收到 main 更新后，关键 Cell 源码重新直接读取于 `99f098c1dc661a91fa2d2233437c6b522b60d833`。这不代表逐行审计了其全部新增提交。
- 研究分支曾读取 `00f39e2102109298d7d6401d149fcc35dd0d0450`。该分支后来推进至 `3ccee476b520bb2d46d597c9cbf4f33cf48881e5`；旧实验边界不能覆盖新提交，最新 codec 与研究结果由总审计独立核实。
- 修复过程中重新 GET 普通 MCP 分支的 Git ref，读回仍为 `b3b2388`。提交前仍应再读当前 head；不能用旧 ref 强推覆盖并发开发。

交付前进一步直接读取 `refs/heads/main` 得到 `9d590dfbf58008fc808e2c0d1a8a2374cdee2238`。GitHub compare 显示它在 `99f098c1` 之上 20 个提交、105 个文件变化；其中 6 个 Rust 文件均属于 `hepta-intelligence-eval` 的时间/选择边界。定点直接读取显示 `cell_split_owner.rs` 仍为上述同一 blob，`core/src/client.rs` 为 `9589153ebe0e289f109b78e8b7dac82f0adbfafe`，默认 observer 仍为 None，并保留显式 setter。此段只更新相关源码边界，不把该增量视作全量重新审计或实际部署发现。详细固定引用见 `LATEST_BOUNDARY_REFRESH.json`。

PR 的 `base.sha` 只描述 PR 关联基线，不等于实时 main tip。另一次 PR 读取返回的 `dbe48fa...` 经 compare 确认为 `99f098c1` 的祖先，不能当成 main 向前推进的新快照。

## 2. 现有能力与未闭合边界

| 项目 | 已读源码支持的能力 | 不能由该能力直接推出的结论 |
| --- | --- | --- |
| Ordinary MCP capture | 既有 App Server 连接上的单次 `turn/start`、源绑定、start/completion 配对、终止与撤销检查 | 每个工具动作的真实模型输入、同一次模型响应的 decision cohort、普通用户全量轨迹的完备性 |
| Frozen affine weight edit | 固定特征上的 row-QR 最小范数仿射编辑、数值秩与残差检查 | 缺失表征的学习、全模型训练优势、通用 BP 替代或生产采用 |
| Native Cell head | Q24 参数/输入、i128 累积、有界输出、uncertainty/abstention | f64 编辑候选在实际解码器上的同等行为；编辑后的任务质量须重新测量 |
| Native circuit router | 实际计算 router head；margin/uncertainty gate；只计算选中 child；固定 first-maximum tie break | 自动形成任务最优的网络、长期组织分化、更多 Cell 必然增加效用 |
| Cell split owner | 有编排 seam、ledger、owner 边界 | 启动时已装配生产端口；源码开头仍明确没有安装到 Agentd startup |
| Learning plasticity | named producer、long-lived Agentd owner、参数/拓扑 proposal、恢复与外部 adoption 接口 | 已接入非 test self-iteration coordinator、目标主机验收、activation/release |

最新固定 main 的直接来源：

- [Cell Circuit router](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)，Git blob `fb5986c9de97e1a3f2b24b7363a44b9e8cd76d3e`。
- [Cell head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-neuron/src/cell_head.rs)，Git blob `43e2259fd71a000c953cad69b85f024e506de1e3`。
- [Weight edit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-neuron/src/weight_edit.rs)，Git blob `3deb8df3bb722d27858d9dd0929b35af0ba8ed06`。
- [Cell split owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/codex-rs/hepta-agentd/src/cell_split_owner.rs)，Git blob `60e66fe5b1ecbbd8e2b63f137fa645f56c17771f`。
- [Plasticity current implementation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md)，Git blob `a66189d218261293ba565929d7841fc767f142f7`。文档分别列出 source capability 与 activation/release，不能合并为一种状态。

### HIA 的实际用途与版本边界

不能把早期整数 profile 的能力上限当成全部最新 HIA 的能力上限。固定 `99f098c1` 的 [leased-stem HIA kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/tools/hcsn/leased_stem_20261230/hia_kernel.py)，blob `04e99b214cf4a65c087bf557ee2b105b817781b7`，已包含一个明确的 Linux x86-64 software-binary64 原生研究 profile。它固定编译器身份，以 u64 搬运 IEEE-754 位，并把逐步 multiply/add 的 nearest-ties-to-even 舍入写进合同；源码明确没有 FMA 重结合、SSE2 specialization 或 Q24 转换。Python 仍负责数组逐项循环、系数准备、encoder、矩阵投影与 readout，不能把这个 kernel 写成全模型 HIA 原生执行或性能优势证明。

[moving-implicit phase 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/research/hcsn_foundation_20261227/hia_phase/README.md)，blob `a47cf7528ed9945776830a7cd9eac1faf5864efa`，还保留了有界 Q24 单 Cell phase 的原生执行与有限轨迹比较。该记录明确没有完整 backend refinement、跨 ISA/GPU 资格、完整角色 head 与真实 Neuron/Cell 消费链资格。本次读取这些源码和记录，没有重跑其历史执行。

因此 HIA 在此有明确工程价值：固定算子语义、数值格式与舍入，约束 buffer/owner 生命周期，保存可重放的来源身份，并把已合格的热点算子下沉至明确 backend。它不能提供缺失的训练目标、信用分配或跨 Cell 表征兼容性；是否更快还需要同语义、同数值域的批量 ABI 和端到端 benchmark。

主分支新增的 [renewal belief compiler](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f098c1dc661a91fa2d2233437c6b522b60d833/tools/hcsn/renewal_belief_20261231/compiler.py)，blob `1e50703c9a7060d2f03a0884bee63725587c2093`，是固定基座上的显式参数构造：源码报告 gradient/optimizer steps 为 0，同时明确 `new_native_execution_claim=false`、`production_adoption=false`、不继承旧 HIA 资格。零梯度构造的事实不能单独证明通用任务学习优势。

## 3. 核心缺口：观测前缀不等于模型决策输入

基线 `ordinary_mcp_trace.rs` 的 V1 `contextProfile` 为 `turn_start_request.v1`。它绑定初始请求，而一个 turn 中后续工具动作所依赖的模型输入会随工具返回而变化。最初请求的 digest 无法证明后续动作看到过哪些结果。

单看 `start A → complete A → start B → complete B`，至少存在两种不同上游过程：模型在收到 A 结果后才决定 B；或模型在同一次响应中已经决定 A 与 B，执行系统只是依次通知。两个过程产生同样的可见通知，但 B 的可用训练上下文不同。不能从该通知序列恢复缺失的 decision cohort。

还存在更低一层的顺序限制：基线 `RemoteAppServerObservedEvent` 没有不可变的 transport receive ordinal。调用方可以先收到 `start A, start B, complete A, complete B`，缓存后却按 `start A, complete A, start B, complete B` 调用 observer。配对仍然合法，B 的“先前已完成”掩码却改变。因此本修复只能准确承诺 **observer 调用顺序**，不能承诺真实传输顺序。

真实模型请求 owner 另有 `EncodedRequestBodyObserver` seam，但普通 RemoteAppServerClient 不是内部 `ModelClientSession`。已有 setter 不等于可安全直接安装的 observer。该 owner 路径还有请求发送前 await/失败阻断及 WebSocket 行为边界；本修复没有另造请求或悄悄改变原模型传输。

来源：[ordinary trace](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b3b23882307b27cf3c343dc3ac80190b40ab0c89/codex-rs/hepta-codex-adapter/src/ordinary_mcp_trace.rs)、[observed event owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b3b23882307b27cf3c343dc3ac80190b40ab0c89/codex-rs/app-server-client/src/remote.rs)、[encoded-body observer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/codex-api/src/encoded_body_observer.rs)。

## 4. 本次修复的精确范围

新增 `with_callback_history()` opt-in wrapper，继续调用原 capture 的同步单次 dispatch，继续使用原 caller event loop 的同一条 borrowed event；不创建新 receiver，不发送额外 provider/tool 请求。

这是可由既有 event loop 显式调用的库级能力。本次用真实 RemoteAppServerClient 的受控 socket 回归验证组合，没有在生产产品入口自动安装该 wrapper，也没有声称普通用户已经自动贡献训练样本。

每个首次出现的 call-start 固定一个 completion bitmask。位索引对应 V1 trace 内的 first-start callback order，最多 64 个调用。某位只在其匹配完成事件被当前 observer 接受后才置 1。重复回调消耗 ordinal，但不能改写此前的首次 start 快照或首次 completion ordinal。

归纳不变量为：第 i 个调用的 mask 仅包含首次 start callback 之前被接受的 completion callback；自己的结果与之后才被观察到的结果不会反填进入该 mask。该不变量仅关于当前 observer 的操作顺序，不涉及模型已经读取这些数据。

Sidecar 使用独立 schema `hepta.observable_mcp_callback_history.v1`，绑定旧 V1 trace 的精确 digest，并明确记录：

- `orderBasis = observer_invocation_order`
- `transportDeliveryOrderBinding = unknown`
- `modelInputBinding = unknown`
- `decisionCohortBinding = unknown`

V1 trace 的 payload 与 digest 保持原语义。Sidecar 不复制工具结果内容，且 V1 trace 加 sidecar 的最终编码共同受原 capture byte budget 限制。撤销、过期、丢流、源矛盾或超预算继续阻止导出。

`context_for_call(..., InspectCallbacks)` 可读取该有限前缀；`TrainCausalPolicy` 对这种未知输入绑定一律返回 `MissingModelInputBinding`。这只是 **新 accessor 的局部类型边界**：旧 trace/raw byte accessor 仍在，不能宣称全系统已封锁所有误用，也不能把空工具列表当作已证明的 NoTool 训练样本。

## 5. 独立复核与有意义的回归

独立复核指出并修正了两项问题：

1. 原候选把 callback order 写成 delivery order。现已修改 API、字段、schema 与文档，并新增缓存重排反例。
2. 原 byte-equivalence 测试先 freeze 对照 capture，再替换包含 deadline 的 intent，可能跨毫秒导致内部已冻结 request digest 不一致。现用同一 intent 重新 freeze 对照，避免时间竞态。

新增回归涵盖：两工具串行前缀、旧 V1 byte/digest 对照、重叠与重复回调、Unknown 模型输入拒绝、缓存重排、terminal 重放及终止后事件、64 位全部置位与第 65 个拒绝、late attach、gap、共享预算与 ordinal 溢出、撤销/取消、未 poll dispatch 的单次状态转换，以及真实初始化 WebSocket fixture 的单请求和原通知值序列保持。

WebSocket fixture 是实际本地 socket 与原 RemoteAppServerClient，但对端是受控测试 peer；它没有执行真实用户任务、调用真实模型或运行训练。

本次已实际执行两轮原生验证，均使用 Rust 1.96.0、仓库 `just test`/nextest 路径、`--locked --offline`、单测试线程与零重试，且在本轮新建的独立 clone/target 中执行：

| 执行 | 对应源码 | 结果 | 总 wall time / test time |
| --- | --- | --- | --- |
| native-001 | 原候选，尚未完成 H1/H2 复核修正 | 61 passed，0 skipped | 841.167 s / 6.840 s |
| native-002 | 6 文件复核修订版，新增 reorder、terminal/replay、64-boundary 控制并修正相同 intent 构造 | 64 passed，0 skipped | 20.178 s / 6.872 s |

native-001 的通过不抹去其后来发现的语义问题；最终行为资格采用 native-002。第二轮复用的是本次第一轮实际编译的依赖缓存，没有复用别的工作任务的测试结论。两轮均记录 `source_before == source_after`，并且 durable process 状态已实际读回 `succeeded`、exit code 0、terminal publication confirmed。

精确命令为：`just test -p codex-hepta-codex-adapter --lib --locked --offline --test-threads 1 --retries 0`。已测源码清单见 `NATIVE_002_RECEIPT.json`；`just fix` 与 `just fmt` 的最终结果另记，不将格式化后的文件 SHA 冒充测试时 SHA。

随后 `just fix -p codex-hepta-codex-adapter --locked --offline` 成功退出 0（371.493 s），`just fmt` 成功退出 0（0.315 s），`git diff --check` 成功退出 0。Clippy 留有既有依赖 warning，没有记录本次代码的自动 `Fixed`；格式化 diff 另存 `TOOLING_ONLY.patch`。按照仓库 AGENTS 指令没有在格式化后重复测试。最终 manifest 同时记录 tested 与 final SHA-256，文件只在这 6 个预期 Rust 路径内变化。

最终源码 diff 为 6 个文件，`+872/-19`；新增 history、history tests、transport tests 模块分别为 280、404、147 行。完整源码为 `FINAL_SOURCE.json`，可应用补丁为 `CALLBACK_HISTORY_FINAL.patch`，逐文件哈希与统计为 `FINAL_MANIFEST.json`。本次独立进程的原始测试日志和 tooling receipt 位于 `evidence/`，旧候选 61/61 的 receipt 单独留存，不能替代最终 64/64 资格。

最终独立只读复核已重新计算六个 tested/final body hash，逐项检查 `native-002 before/after → tooling-003 before/after → FINAL_MANIFEST`，并阅读实际 64/64 日志及完整 formatting diff。结论为没有新增阻塞；后续差异仅为 import/export 排序拆分、换行、逗号，以及等价 match-arm braces/return 分号。测试资格仍严格对应格式化前固定字节；格式化后的改动经该独立复核，没有另称格式化后实际重跑。详见 `INDEPENDENT_FINAL_REVIEW.json`。

## 6. 集成建议和仍需继续推进的 blocker

现有 PR 8913 的 ordinary 分支仍以 `b3b2388` 为 head、`6ad1febc` 为关联 base 时，可在该分支上提交此有限修复和原生 receipt，再作普通非 force 快进。最终写入前必须再读远端 ref；若并发推进，先比较和集成，不能覆盖已有提交。也可另建精确 `b3b2388` 的 feature 分支保留隔离资格。与 main 合并或 rebase 后应针对发生的语义冲突重新验证，不能把旧二进制结果自动转移给新源码。

真正闭合 per-tool causal training 还需要实际模型请求 owner 提供输入绑定、响应/工具 decision cohort、不可逆缺口与结束语义，以及该证据到 typed training sample 的真实 consumer。还需要独立任务 outcome、相同预算的 no-change/常规学习控制、实际 Q24 解码检验和采用后可回滚的 owner 路径。当前补丁改善观测证据并阻止一个局部错误升级入口，不证明在线学习效用、Proof-of-Useful-Work 奖励正确性、自发 Neural Circuit 或 foundation model 能力。
