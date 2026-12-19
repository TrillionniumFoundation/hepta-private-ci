# HIA 当前主干的数值、缓冲与原生执行能力：NDU 窄审

本次结论：**HIA 已有可实际使用的 CPU 整数控制与证据算术路径；当前公开准入面还不能直接承接 NDU 的 F64 密度、风险目标、梯度或大模型张量计算。** v9 的新增能力是 64 位字节缓冲访问和更完整的有限原生证明接线。研究的训练与推理数值部分可以继续使用已验证的 Torch/F64 链路，将 HIA 用于预算、合法动作、停止判据和量化后验收；不必等待完整 HIA 浮点后端才推进科学实验。

## 1. 固定观察对象与方法

| 仓库 | 本次实读 main | 对应 tree |
|---|---|---|
| Hepta | `8e31166f889349bc6dff811b2c7027191c91dd21` | `32c5ee9fa7350a25eefe3fee11320e2470714e17` |
| hepta-runtime | `4c68a0c961904d57d6d3366e8f9126486b28594e` | `cbf4d0da660a60729b8e3dbd33f7c12397fb23eb` |

观察日期为 2026-12-17 UTC。本次只读 Git 路径树、19 个相关源码/合同 pins、既有 CI 元数据和一份完整原始 job log；没有重新审阅两仓全部文件内容。没有 H/SSH、环境探测、模块导入、AST、编译、模型调用、CI 重跑或部署。旧 x230 的 exit127 仍只是那次原观察，不能用来裁定此刻在线服务能力。

完整源清单、读取范围和原始 CI 摘要在 `capability_evidence.json`。原 exact-pair job log 已按工具返回的完整文本保存，203,803 bytes；其 Git blob 为 `c9c3c79cf34b57af69e22ac45795c24b171ac3d9`。本次没有下载或独立核验该 CI 的 152 MB artifact ZIP。

## 2. 实际能力边界

| 需要的能力 | 当前源码与证据 | 对本研究的含义 |
|---|---|---|
| int/bool、条件选择、有限控制 | v9 catalog 有 54 个 opcode、16 个类型；直接 Linux x86-64 后端支持固定宽度整数、bool、资源类型 | 可承接整数预算、计数、合法动作、量化阈值和有限状态控制 |
| F32/F64 算术、exp/log/erfc | catalog 没有浮点类型，也没有这些特殊函数；direct backend 的闭合导入仅 abort/calloc/malloc/free/memset/memcpy/memmove | 现有 admitted HIA 表面无法直接实现本研究的浮点 law/CE/score；需要外部数值层或另行新增、验证实现 |
| binary64 名称下的 native 模块 | 实际功能是十进制 JSON 转 nearest-even IEEE754 bits，Python再用 struct.unpack 装箱 | 这是转换与位表示，不构成浮点运算库 |
| 字节缓冲 | owner/borrow 语义及 readbuf/mutbuf 已存在；v9 新增 u64 LE/BE load/store | 可打包固定宽度控制记录与有界批量数据 |
| 张量 | 所查 buffer ABI 不声明 dtype、shape、strides、device、autograd | 不能把字节缓冲直接当成已准入的 tensor runtime |
| 原生 CPU | Linux x86-64 ELF shared 路径有真实执行证据；ARM 路径另有有限 object producer/proof | 可以复用已限定的原生整数组件；ARM object 产生或证明不自动包含设备执行 |
| GPU | build_core 的五个公开 backend 中没有 CUDA/Metal/Vulkan/OpenCL/NPU 后端 | HeptaRuntime 分配 GPU 与 HIA 在 GPU 上执行张量程序是两项不同能力 |
| 异步 | Runtime 有 durable native/jobs ownership、原 request 身份重观测及终态报告绑定 | 异步任务生命周期已接线；未见由此导出的异步 GPU stream/tensor 计算 ABI |

16 个类型精确为 bool、buffer、chain、i8/i16/i32/i64/isize、u8/u16/u32/u64/usize、mutbuf、readbuf、unit。新增 word ops 精确为 `buffer.load.u64.le/be` 与 `buffer.store.u64.le/be`。闭合 catalog/dispatch 足以界定这些已准入接口；这不是对所有 Python 包或未来实现能力的否定。[v9 catalog][catalog]、[direct emitter][native]。

Borrowed-byte native ABI 是同步调用：最多 8 个 loan range，每段显式 extent 为 1..1 MiB，要求单个 u32 结果；wrapper 检查长度、空指针、地址溢出和可变别名。内存存活仍是 caller 前提，通用循环也没有自动继承解释器 step quota。它适合有限记录交换，不能把这些 guard 扩大成任意 tensor 或完整程序的安全/终止证明。[borrowed ABI][byteabi]

## 3. CI 确实证明了什么

### 当前 Hepta main 的 formal gate

原 run [50127115525][formal] / attempt 1 / job 154564268814 已 success。实际 jobs/steps 中，v9 borrowed word-memory supplied-ELF、acyclic scalar-call supplied-ELF、Agent scalar-call 的 proof replay/evaluate/adopt 和 loaded executable byte binding 均成功。该证据足以确认有限证明接线已有真实 CI；本次没有重放 proof artifact，也不据此声称全部 HIA 语言均被证明。

### 当前 Runtime main 的 Rust gate

原 run [50094190987][runtimeci] / attempt 1 / job 154448197424 已 success，含 all-target check、Clippy、nextest、release cancellation/recovery。prospective-merge job 154448200913 是 skipped，不能算一次执行通过。这个主干 CI 不是当前现场 HIA worker 的部署证明。

### 新 scalar-call 的完整 MCP/SSH/native 联调

原 run [50098320424][pair] / attempt 1 / job 154462877439 success；本次实际读取了完整原 job log，看到：

- scalar-call 的 8/8 原检查为真，包括 true export 输入35返回37并释放、fresh SSH worker 重新核相同 proof、实际 evaluate/adopt，以及同 request 重启不创建新 job。
- 原 cold replay 11/11；language checks 1330/1330。
- 原生命周期报告的 121 个 bool 均为 true，包含真实 stdio MCP、SSH、native execution、lease/rollback/restart、Typed compile-only 拒绝边界。

这次 exact pair 固定 Hepta `21328c9acefd6edc105cf92106026b15758ca11c` 和 Runtime `e54bbd34e8f5dadc21ef8487146355a28fb0398a`。前者与本次 Hepta main 的 tree 精确相同；后者相对于本次 Runtime main **diverged：ahead15、behind3**。因此不能把这份成功记录改称“当前两个 main 已成对部署”。[固定 workflow][pairworkflow]

另一个实际兼容点：本次 Hepta catalog 有 12 个工具，增加 `hia_slot_status`；本次 Runtime main catalog 仍为 11 个工具。使用当前服务时必须按其真正发布的 catalog/profile 准入，不能直接抄另一提交的 schema。

`CURRENT.md` 顶部保留了早期 standalone scalar-call 的 unavailable 描述。当前 `hia_agent_service.py` 已在 direct backend 显式生成 `validation_scalar_calls`，discovery 会据实际 issued profile 把其可用性置 true；以上 CI 也确实通过。该有限 profile 仍排除浮点、SIMD、内存、循环及递归等范围，不能因文档更新或新联调成功而扩张。[service][service]、[discovery][discovery]

## 4. 现在可直接复用的最小接口

### 编译与执行分开

当前本地源码 API 是：

```python
verify_core(program)
build_core(program, output, backend="native", kind="shared", linker="ld")
```

`build_core` 产生直接机器代码并由 GNU ld 链接；当前 direct producer 的编排仍是 hosted Python。需要受界限的自举编译时可选 `backend="selfhost"`，但必须给固定 manifest 和其 SHA，公开 API 的这个分支仅支持限定 scalar ELF object。其它三个 ARM backend 分别服务 Linux AArch64、macOS ARM64 和 Android ARM64 的显式 object 生成，不能隐式 fallback。**`execute_core(...)` 调用的是 reference interpreter，不是原生 ELF 执行接口。**[Core API][coreapi]

MCP 正常入口仍是先读取 `hia_describe` 的 manifest/language/backend，绑定实际 catalog、context、candidate、proof 与预算，再使用该 profile 允许的 emit/evaluate/adopt。长任务经 native/jobs 持久化；unknown 后按原 request_key 和完全相同参数观察原 job，不重新发射。当前 main 的 11-tool transport 合同已明确这些规则；本次没有调用在线工具来声称已部署可用。[Runtime catalog][rtcat]、[provider][provider]

### 仓库已有真正执行过的 NDU 整数内核

Runtime main 保留 `qualification/ndu_paired_mean_eprocess_20261217_77ebb/`。它提供三个 HIA 导出：

- `ndu_eprocess_initial`：4个 u64 参数，返回 u64。
- `ndu_eprocess_step`：6个 u64 参数，返回 u64。
- `ndu_eprocess_status`：5个 u64 参数，返回 u64。

对应 Python 边界是 `NativeKernel(artifact, expected_sha256)`，以及 `initial(config)`、`step(capital, q, config)`、`status(capital, config)`。它先核所选 ELF SHA，再用 ctypes 调用实际导出。[wrapper][eprocesswrapper]

原 `NATIVE_QUALIFICATION.json` 记录 68,264 次 raw native calls 全匹配（initial1354、step58590、status8320）、4条 wrapper sequence、10项拒绝；实际 ELF 为13,936B，SHA256 `b6f403064158f0aa9533c7579471cda9d9899ae1e3ceea7e36bbcbf8aa266aaf`。原执行绑定38个实际载入 compiler 文件及当时 checkout `0ff780faf809fc111aaa89a6531c34a2171e429a`，不能重新标记为本次 current-main 全编译器验收。本次是读原执行证据，没有再次载入该 ELF。[原 qualification][eprocessreceipt]

其算术更新为 S'=min(CAP,floor(S(B+q)/(B+G)))，在声明范围与条件均值假设下可构成候选验收的 e-process。原件明确 production_deployed=false、public_MCP_handler_implemented=false、real_checkpoint_quality_tested=false。公开内核无状态；调用者可以直接传阈值资本，因此还须外部绑定完整 episode、support bounds、量化方向、候选/source、alpha ledger 和顺序，才能把 crossing 解释成证据。它也不保证功效优于原 Hoeffding 门。[组件 README][eprocessreadme]

另有文档名为 “HIA NDU native value” 的路径，实际是 Rust Q32 候选 value adapter，不是 HIA 的 F64 exp/log 或已训练 FBSDE。接口与已实现算术应分开计入能力清单。[Q32 value][q32]

## 5. 对本项目下一实现的具体选择

近期可以把 HIA 接到固定单位预算、合法 mask、付费决策/强制终端、量化后的保守 bounds 和候选接受算术。传入量化 bounds 前必须保留方向、溢出和数值误差合同；HIA 的整数执行正确不能替代这些外部统计/数值前提。上述 e-process 可作为候选组件参考，但本审计不授权替换已冻结的评估方法或统计预算。

encoder、reset/first-passage law 的稳定 exp/log/erfc、NDU partition/CE、score与VJP、MUNI/Torch 张量 forward 仍沿现有数值后端执行。HeptaRuntime 负责其有界进程和 CPU/GPU 资源调度；HIA 可以在结果边界做已限定的控制与验收。没有性能数据支持“把它们改写成 HIA 即更快”的结论。

若以后要把数值核心迁入 HIA，实际缺口是：F64 类型/运算/异常舍入语义；稳定特殊函数及误差界；张量布局、设备存储和GPU调用；一阶导数/VJP接口；所选编译器和已部署实例的 source/profile/ABI 资格。它们需要分别实现和验证，当前已通过的 integer、buffer 和 scalar-call gates 都不能代替。

[catalog]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/docs/hia-opcode-catalog.v9.json
[native]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/hepta/hia_program_native.py
[byteabi]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/hepta/hia_native_byte_abi.py
[coreapi]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/hepta/hia_core_api.py
[service]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/hepta/hia_agent_service.py
[discovery]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/hepta/hia_safe_core_discovery.py
[formal]: https://github.com/TrillionniumFoundation/Hepta/actions/runs/50127115525
[runtimeci]: https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/50094190987
[pair]: https://github.com/TrillionniumFoundation/Hepta/actions/runs/50098320424
[pairworkflow]: https://github.com/TrillionniumFoundation/Hepta/blob/7387fa23710f93e4ee3901ab9d0e4475e01d7cf7/.github/workflows/hia-runtime-exact-pair.yml
[rtcat]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/hia_tool_catalog.json
[provider]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/hia_provider.rs
[eprocesswrapper]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/qualification/ndu_paired_mean_eprocess_20261217_77ebb/eprocess_native.py
[eprocessreceipt]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/qualification/ndu_paired_mean_eprocess_20261217_77ebb/NATIVE_QUALIFICATION.json
[eprocessreadme]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/qualification/ndu_paired_mean_eprocess_20261217_77ebb/README.md
[q32]: https://github.com/TrillionniumFoundation/Hepta/blob/8e31166f889349bc6dff811b2c7027191c91dd21/docs/HIA_NDU_NATIVE_VALUE.md
