# 固定 Hepta 4959 的 buffer reference 步数预算：只读接口复核

状态：source_only_review；本审没有导入/运行 Hepta、创建 HIA service、构造 NativeIntegerBellman、运行 CoreVM 或 native case，执行计数全部为 0。它解释固定源码的预算入口，不重新判定另一个执行者保留的 R2 运行结果。

## 结论

固定版本没有现成的 context/profile 参数可把 foreign-buffer reference 的每例 10,000,000 步提高。增加 context wall 或 memory 不改变该计步门。若选择扩充它，需要一个明确的新有限执行合同及安装身份；不能将未存在的字段放入旧 context，也不能把内部 Python helper 当已声明的 service API。

## 原路径

1. `HIAAgentService._hia_evaluate` 从原 context 读取总 wall deadline 和 memory，顺序调用 baseline/candidate 的 `run_reference_batch`。一次 reference 不完整时即停止，不由后续 native 结果抵销。它没有向 runner 传 reference steps。[service](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_service.py)
2. `run_reference_batch` 参数只有 program/cases、timeout_ms、memory_bytes、foreign_buffer_exports 和内部 temporary root。它调用同模块 `run_native_batch(...,_mode="reference")`；真实 disposable child 是 `python -m hepta.hia_agent_runner`。子进程 `_run_request` reference 分支调用 service 的 `_vm_observation`，未传 steps。[runner](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_runner.py)
3. `_vm_observation` 虽有内部 scalar 参数 `steps=1_000_000`，foreign-buffer 分支无条件使用 `reference_observation(...,steps=10_000_000,heap=heap)`。给这个内部 helper 的 scalar steps 参数换值也不会改变该 buffer 分支。[service](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_service.py)
4. `reference_observation` 从 `hia_program_runtime` 导入真实 `_Machine`，验证原 Core/export/arguments 后，用 `_Machine(checked,steps,heap,None,256)` 执行。其 Python keyword 是内部实现入口，未通过原 context/runner 暴露为可选 profile。[buffers](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_buffers.py)
5. 原 catalog 的 `hia_context.inputSchema.properties.budget` 只有 max_candidates、max_model_tokens、max_total_wall_ms、max_native_wall_ms、max_memory_bytes、cost_policy，且 additionalProperties=false。`hia_evaluate` 也没有 reference steps 字段。因此自行添加 reference_steps_per_case 会违反旧 wire 合同。[catalog](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json)

## 身份及下一步界限

`installation_manifest` 把所有实际 `hepta/*.py` 字节及声明资源纳入 worker identity，catalog 另有精确 SHA。改变 service/runner 的源将改变 worker identity；新增公开 schema 字段还改变 catalog identity。backend identity 是否变化取决于实际改动是否进入其原实现哈希范围，必须实际重新计算，不能假定三个摘要全变或沿用旧 pin。[contract](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_contract.py)

正式扩预算若被选择，应明确可接受的有限上下界、原 context 冻结、worker 请求和原报告携带的实际值、计步/时间/内存的不同口径，并使用新 source/installation/protocol 身份和新准入。此文没有编写该参数、修改旧 4959、建议直接绕过 runner、执行失败 case，或把扩大预算等同算法改进。ABI 保持的算法优化是另一条需独立证明和实际资格的路线，本审不判断其数值复杂度或 VM 计步上界。

另核原适配器 `NativeIntegerBellman` 只冻结 context 的 max_candidates=1、max_total_wall_ms=600000、max_native_wall_ms=5000，没有隐藏的 reference step override。[adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/adapter.py)
