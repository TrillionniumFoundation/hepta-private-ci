# HIA 与 HeptaRuntime 执行链审计

日期：2026-12-29（America/New_York）。本记录属于本轮审计的工程证据，不把历史报告写成此次重新执行的结果。

**固定增量更新：**后续已只读复核 `07111fcb… → 14f3088d…` 的 43 个提交。现在已有单列准入器的真实 native 资格、两细胞特化的独立最终 ELF 模型证明，以及既有 HIA 服务实际执行的 `mac32` scalar 原语，不能只用旧 Q24 renewal 概括现状。新增资格及其仍未覆盖的范围见第 7 节；完整 Temporal V2 借用循环仍保持第 2 节的未闭合状态。

## 检查对象与边界

- hepta-private-ci 基线：`2b59076f64d65e5068fddbbae5590b07c517368f`。本轮数值源升级和 worker bridge 修复由其他并行任务管理。
- hepta-runtime 检查基线：`28bcc3cf2a51cd0614c21a414a2e81b784299f82`。本轮 router 诊断修复后来由主任务发布为 `f45378e7ba37c5c167c28b59711e65123d55b57e`，[PR #761](https://github.com/TrillionniumFoundation/hepta-runtime/pull/761)；没有更换运行中的 provider 或 HIA 安装。
- HIA 通过现有 MCP `describe` / `read` 观察，未创建候选、执行未经资格验证的目标或占用 slot。原始 manifest / backend 响应保留在本地；仓库发布的是主任务整理的 [HIA_LIVE_OBSERVATION.json 字段摘要](evidence/runtime_router/HIA_LIVE_OBSERVATION.json)，其 catalog、backend 和 installation 哈希对应同一次 live 观察。原始本地记录 SHA-256 为 `81ed15fc41cfc26ec080f5539a212e3132e17fa3ad1a562c737fec2276d8c0bf`，27436 bytes；摘要不冒充原始响应字节。
- Cloud readiness、原请求状态和本轮 CPU 任务通过 ROG 上已安装的 `hepta-compute` / 账户 launcher 观察和执行。不读取令牌，不重置身份，不干预其他任务 runtime / lock。

## 1. 当前 HIA 确实能做什么

实际服务 catalog 为 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`，所选 direct backend 为 `18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76`。

所选目标是 `x86_64-unknown-linux-gnu`，支持 Core v1 到 v9 和 object/shared 输出。Core admission、emit、encoding 检查、有限范围的独立 machine refinement、evaluation 和具有原始 gate 的 adoption 是不同环节。发现某个 schema 或生成 ELF，不等于该 ELF 已运行、通过 semantic refinement 或已部署。

本次完整 manifest 的关键字段：

- `selected_capabilities.compiler.worker_owner = hosted-python`
- `whole_worker_self_hosted = false`
- `selected_profile_permits_target_execution = true`
- `discovery_executed_target = false`
- `whole_native_delivery_qualified = false`
- `universal_refinement_proved = false`

当前默认 direct profile 以整数、布尔值和借用/拥有的 byte buffer 为核心。其外部 ABI v1 是 scalar 入口；v2 支持 readbuf/mutbuf 快照。该默认 profile 没有提供完整 Torch 张量/浮点计算图的原生替代。仓库中另有显式软件 F64 / SSE2 profile 的历史有限资格报告，不能从默认 profile 的限制推导“所有 HIA 都不支持浮点”，也不能反过来把可选分支报告当作当前服务已选择的能力。

当前 live 独立 checker 的默认入口范围为单个 unsigned scalar、无环函数，无 borrowed/foreign entry，最多 64 操作。另有明确选择的 scalar-call profile，仍然不覆盖 borrowed buffer 和有界循环的完整 Temporal V2 helper。

### Client 工具暴露差异

本会话 `ALL_TOOLS` 实际暴露 11 个 HIA 工具，缺少 `hia_slot_status`。运行时源码 `src/mcp/server.rs:204,756-766` 和 `docs/HIA_AGENT_NATIVE_MCP.md` 注册/说明该工具。此观察只证明客户端能力目录有差异，不能据此断言服务端没有实现。没有绕过工具目录调用未暴露能力。

## 2. Temporal V2 的 HIA 阻塞仍然真实存在

依据 hepta-private-ci `research/cell_system_review_20261229/temporal_v2/hia/EXECUTION.md:3-15,59-75,130-145`：

- 完整单坐标 candidate 是 1 函数、7 基本块、421 条静态 Core 操作、102 轮恢复除法；不是代替任务的最小乘加 helper。
- 40-byte 输入 / 24-byte 输出保留 authoritative i128 状态、向零舍入和独立 Q24 投影。
- admission 成功，shared ELF 已生成；`encoding_check` 有其原范围的证明。
- `lowering_refinement = unsupported`，实际原因是 borrowed-byte entry 不在独立 machine-validation 的入口范围。
- 首批 evaluate 被 `E_HIA_CLAIM_REQUIRED` 拒绝。512 prepared、0 native workload cases executed、0 comparison passes。

仍需实现并独立验证：准确的借用入口内存语义；该固定 102 轮循环的归纳不变量、终止与 machine SSA/栈保持；完整商/余数和舍入语义；绑定相同 Core、object、最终 ELF、ABI 的 exact receipt。只有这些满足原 objective 后才可正常执行四批 workload。加机器、延长运行时间、重命名 profile 或删除 required claim 都不能关闭这一阻塞。

## 3. 现有 HCSN 原生路径的资格范围

`tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py:289-327` 实际加载哈希绑定的 Linux x86-64 shared ELF，通过两个 scalar export 执行：

`b_next = db*b + g*a + rb`；`a_next = da*a + ra`。

该 adapter 校验 profile / artifact 哈希、Q24 定义域及收缩域。`research/hcsn_foundation_20261227/hia_renewal/README.md:13-21,55-83` 保留了源特定的 6,144 步、12,852 native calls 历史资格证据，同时明确排除投影矩阵、指数函数、sigmoid、channels、norm、heads 和全网络原生执行。报告还明确没有独立 Core-to-machine semantic refinement theorem。

历史 frozen model SHA 是 `ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26`。本轮 stable-duration-affine 源升级不能通过改写这个旧 pin 继承旧 ELF 资格；本轮 39 项 CPU 数值回归也不宣称是新 HIA profile 的重新资格验证。

其他历史范围见 `research/hcsn_rollover_theta_20261229/LATEST_PFT_HIA_ADDENDUM_ZH.md:9-10`：软件 F64 固定 GEMM 201,216 输出逐字节相等和局部 1.261 倍结果，显式 SSE2 profile 的有限输入/拒绝控制。这些是已保留的特定配对报告，本轮没有重跑它们。

## 4. Runtime 与 compiler 的 source pair 不可混用

`docs/HIA_SOURCE_PAIR_INTEGRATION.md:3-8` 的 active Hepta pin 是 `17a779bd834e64f50acdef296e2813e9d23daea1`；这不是 hepta-private-ci，也不是任意 moving main 或已安装服务的身份。

同文档 `120-129` 明确说明 M0 module/native-Core composition 路线是 object-only development installation，不能产生 generated object invocation / evaluation / adoption / production activation 权限。最新 runtime 提交也把 installed-release lifecycle qualification 保留为独立必需 gate。源级测试通过不等于新 runtime 已安装并通过完整生命周期。

## 5. 本轮能闭合的 Runtime 诊断缺口

初始多账户 discovery 对 Kaggle 只返回 `HTTP_ERROR`，无法区分身份刷新失败与其他 HTTP 原因。随后使用 qiqian 的既有 launcher 做单次只读 quota 调用，得到准确类型字段：

```json
{"rpc_action":"refresh","http_status":401,"api_error_code":401,"api_error_status":"UNAUTHENTICATED","remote_effect_unknown":true}
```

这个观察只适用于 qiqian 这次请求，不把其他账户也标成同一原因。没有重试刷新、改凭据或安装 provider。

已完成的最小 source 修复只透传封闭 action/status 枚举、100..599 的精确整数和 boolean 的 `remote_effect_unknown`，并保留原 `LOG_REPLACED` cursor 语义。不透传 URL、token、provider body、异常文本或任意自定义字段。

- 原 source + 新四项回归：3 errors / 4 tests。
- 新 source + 全 router suite：50 passed / 0 skipped。
- 精确 patch 和日志：[router_diagnostics.patch](evidence/runtime_router/router_diagnostics.patch) 和 [VALIDATION.json](evidence/runtime_router/VALIDATION.json)。完整 baseline / candidate 日志保留在本地，验证摘要绑定其结果。
- Source 修复由主任务发布为 runtime [PR #761](https://github.com/TrillionniumFoundation/hepta-runtime/pull/761)；安装更新未执行，运行中诊断行为并未自动获得该修复。

## 6. ROG Rust 与 Colab CPU 实验安排

ROG 已建立独立 detached baseline checkout：

`<TASK_ROOT>/source`

`CARGO_TARGET_DIR=<TASK_ROOT>/build-target`

创建任务 `1a2c4d296bc-49c7-1c491` 已成功，HEAD 精确等于 `2b59076f64d65e5068fddbbae5590b07c517368f`，工作区初始干净。Rust 1.96.0、cargo/just 和 registry/git 缓存可用，home 有约 100 GiB 可用空间。该 checkout 和 target 已交给 typed worker bridge 子任务独占，不修改其他历史 checkout。

Colab 初次 qiqian plan 被 `ACCOUNT_OR_REQUEST_BUSY` 拒绝，随后同 ID inspect 为 `REQUEST_NOT_FOUND`。在确认未创建本请求记录、且该拒绝路径未进入 execute 后，主任务明确授权选择 tomas。tomas plan 成功，绑定 CPU、public-ml-600s-work1g-art32m-v1、300 秒、原 request ID `cell-rsi-0cac303a-20261229-v1`，active runtime count 为 0、authenticated/eligible/profile ready 均为 true。

冻结 manifest 含 81 文件、753,852 bytes、39 项测试。每个文件在封包、云端解包和测试结束后检查 SHA；Torch 必须实际 import，运行数必须 39、skip 必须 0。结果要求保留 `result.json` 和 `test_log.txt`。payload 为 197,127 bytes，SHA `d46ede91203f1cf3a1fd4d8a338a386711fbf183c69d2ebb1045aaef19659be3`，小于现有 runner source 限制。此次运行不分配 GPU。

Colab execute durable job 为 `1a2c4dbff5e-49c7-1c589`，adapter job 为 `33d980fa-4fdd-447c-b237-56a04a64951e`。最终 39 passed / 0 failures / 0 errors / 0 skips；39 项测试运行 8.306 秒，含环境与解包校验的脚本运行 12.347 秒。Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、Torch 2.14.1+cpu，Torch 实际 default tensor device 为 CPU、单线程。

collect durable job `1a2c4ded10e-49c7-1c5dc` 已成功，router 状态 `COLLECTED`，owned runtime 的 `release.phase=released`，运行和释放均只提交一次。`result.json` 为 27,235 bytes、SHA `3ffbed84069db6446d908eebe83b4f8251dcc3458f8b5678249fbe0721a7cf86`；完整日志 6,656 bytes。四个原始测试输出经独立 binary read 取回，并与 provider manifest 的 size/hash 校验；另取回 router 回执，按完整文件 SHA 保留本地身份。可公开的原始测试输出位于 [evidence/cloud_numerics/](evidence/cloud_numerics/README.md)。计划、执行、收集、释放以及首次账户拒绝以字段白名单摘要发布，摘要保留本地原始回执 SHA；不复制 81 份源码、内嵌源码 archive 的 runner、账户身份哈希或内部 endpoint。

## 7. 固定增量 14f3088：新增原生资格与开放接口

本节固定检查 `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4`，相对 `07111fcb2be4c72dd75695acb45d32dd5958f318` 共 43 个提交。复核提取 101 个相关文件，检查发布清单、原始观测和证明回执的绑定，没有重新运行 native ELF 或 SMT solver，没有更改安装或生产 slot。结果位于 [runtime_hia_increment_14f3088.json](evidence/runtime_hia_increment_14f3088.json)。

### 7.1 三项进展分别计数

| 组件 | 保留的真实执行/证明证据 | 路线与范围 |
|---|---|---|
| `hcsn_margin_native` | 原资格回执报告 10,439 次精确 oracle 一致：2,838 准入、5,401 余量不足、2,200 非法输入；另有 12 次行/列方向负控；量化预算补充再用原 ELF 调用 2 次 | 1–4 坐标、正 16-bit 整数度量权重、统一速率尺度 32,768 的单列准入器；hosted Python 编译与 ctypes 执行；未取得独立 machine refinement |
| `hcsn_two_cell_proof` | 29 次新两细胞核调用，另有 42 次与冻结通用核的适配对照；5 项独立义务为 SAT、UNSAT、UNSAT、UNSAT、UNSAT | 固定 n=2、六个 u64 参数、1 函数、5 个无环 block、32 operations；真实 ELF 执行与 supplied-ELF 模型验证；未通过已安装 MCP context/evaluate/adopt 路径运行 |
| `hia_weighted_aggregate_20261229_r2/mac32` | 原 HIA 服务运行 471 个唯一输入，两侧共 942 次 native 调用：926 次正常返回、16 次确认 abort；四项 required claims 都为 proved | 4 个 u64 参数、1 函数、1 block、8 operations 的受 guard 乘加原语；现有 MCP context/verify/evaluate 完成；并非完整 151 元素 native 聚合器 |

原件入口为固定提交中的 [margin README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/wsp_checkpoint_bridge_20261229_c072/hcsn_margin_native/README.md)、[two-cell README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/wsp_checkpoint_bridge_20261229_c072/hcsn_two_cell_proof/README_ZH.md) 和 [HIA_NATIVE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/hcsn_continuation_20261229_r2/HIA_NATIVE_ZH.md)。这些原始运行数不能加到本轮新执行测试数；本次新增的是只读核验。

单列 gate 必须以 `status == 1` 准入；0 为充分条件未满足，2 为编码无效，不能使用“非零即通过”。它验证传入整数界之间的列不等式，不自动证明真实模型的全域 L/ell、封闭域、正度量、零对角物理假设、联合低通记忆稳定性或任务提升。量化补充的两次调用展示充分 gate 因向外取整和极端权重比发生假拒绝，不是模型失稳证据。

### 7.2 原件字节可得性和复核范围

三个发布清单分别索引 15、20、62 个文件，字节数与 SHA 全部匹配。原执行 manifest 与 published manifest 的用途不同：前者列出的附件未必嵌入 Git。

| 工件 | 固定身份 | 本次可核验范围 |
|---|---|---|
| n≤4 margin ELF | 17,824 bytes；`bb0a3d9065a0c870449f7482868e1c5a4288e456c4aae59bf839c9cf722843f4` | Git 保留 source、driver、reference、构建/资格回执；ELF 由原执行附件另存，本次没有重新取得或执行其字节 |
| n=2 object | 2,200 bytes；`6156d4368527cb45a1e516a65613c820ee5ab1e5ce26f988ef44d8184664f792` | 原执行附件另存；Git 中 machine receipt、manifest 和 query 身份相互绑定 |
| n=2 final ELF | 13,728 bytes；`1c3e8175f8a560e4eafbeb22d8820124b4b1446c6b52f96dc055197db5f72ffb` | 原执行附件另存；本次不声称重验二进制或重新求解证明 |
| mac32 object | 1,208 bytes；`03cc2ad99439640e4b4a2135e0f3df78c4a280e120e8f2fb4214e9141307a8e8` | 实际字节在固定 Git 树中，本次重算 SHA 与服务 build receipt 一致 |
| mac32 final ELF | 13,712 bytes；`02e82c8ecaf3bb37104365e00a4938e165c05ffa9c218b7dcddf7d4759f02171` | 实际字节在固定 Git 树中，本次重算 SHA 与 native/evaluation 绑定一致 |

two-cell 的五份 `.smt2` 和各自 result JSON 在 Git 中。本次重算 query SHA，确认保留结果与 machine receipt 一致，其中包含 `core_to_final_image_return_abort_and_caller_bytes`。mac32 有相应五项义务的 native evidence 和服务 artifact 引用，本次核验 evidence 身份与结果，没有额外取回原始 SMT query 字节或重新求解。两者的独立验证均在声明的 Python Core/x86/ELF 模型和固定 Z3 下成立，不是整个硬件 ISA、checker 健全性、并发/故障/侧信道或 whole-language 的 kernel-checked 定理。

本次也用独立 `Fraction` 列不等式重查了 two-cell 回执的全部 29 个输入和结果：6 准入、5 余量不足、18 非法输入；可编码的 21 个输入对应 42 个通用核已记录观测，均一致。这是读取原观测后重算 oracle，不是新运行 71 次 native 调用。

本次运行已审读的 `audit_receipts.py` 默认只读入口，检查 mac32 原始 measurement/ledger、全部 471 输入的两侧 native 和参考 VM 观测、最大 u64 返回值、16 次确认 abort、完整终态和成本范围。脚本通过，Python optimize=0，stderr 为空，101 个提取文件前后 SHA 不变，`native_calls_reexecuted=0`。measurement 解压后 1,823,804 bytes、SHA `43be2f491e44d05a6c6168faf257c7817bcdd2b8f0f5e3c0ee5a35ca058f143b`；ledger 为 1,535,447 bytes、SHA `de90d92a025226e1b37629789796d4a27db6cdab4c32c6ae7343a6bf9783c709`，均与服务回执一致。

### 7.3 既有安装内完成，没有观察到安装身份变化

mac32 原始 evaluation 的 `installation` 与本轮先前 live 观察的四个内容身份完全一致：

- catalog：`e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`
- backend implementation：`b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`
- worker：`66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498`
- native helpers：`7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc`

追加审计时再次实际调用 `hia_describe(section=manifest)`，仍返回 manifest SHA `e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53`，与 mac32 保留的完整 manifest 一致。因此该 scalar 资格在既有服务能力内完成；没有通过改变默认 checker 扩大支持域。没有观察到 capability/implementation 内容身份变化，这个比较不能检测重新安装相同字节或其他未观察的外部变化。

前两项 hosted compiler/ctypes 报告不能改写为已安装公共 MCP route 的执行证明。mac32 确有服务的 context、四项 claim、evaluation 及终态绑定，但 `adopted=false`，baseline/candidate 是同一 ELF，`outcome=unchanged`、`net_optimization_benefit_proved=false`。millisecond FFI 计时不是新旧实现提速；18 个 native child 的 wall 为 3.7408 秒，整个 evaluation 到报告为 7.1435 秒，完整搜索外部成本仍未齐备。

### 7.4 后续开发计划的变化

“受限整数单列 gate”和“guarded scalar limb 乘加”已有实际执行基础，后者的 scalar independent refinement 已有服务可消费资格。后续应复用这些准确接口和原件，避免重复从零编写同一原语。

仍须关闭：151 元素 borrowed-buffer/循环的独立证明与服务准入、carry 提取/符号处理/最终舍入的 host-free 实现、完整 Temporal V2 的 102 轮借用入口证明、真实 HCSN 时序演化集成，以及端到端训练/推理和编辑后质量验收。mac32 的 host 组合维持 Q48 权重、Q61 状态与 `abs(X)<=2**64` 域，不能把 host 不变量自动升级成完整原生程序证明。

新增精度诊断还区分了验收指标：原 Q48 的 `1e-12` gate 约束系数 L1；在物理状态盒 `[-8,8]^151`，固定合法端点的输出差为 `1.0220349737801633e-12`。若另设全状态盒输出误差小于 `1e-12` 的要求，固定权重 Q49 的精确界为 `5.677977232869529e-13`；采用先验通用系数界时，需要所列候选中的 Q51。这是不同指标的明确化，不是已更换 native 精度，也不能把附加指标追记成原 Q48 协议失败。
