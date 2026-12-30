# HIA 当前公开源码能力审计：对 NDU 数值核与训练的实际用途

## 结论

HIA 已有实质的原生整数、字节缓冲区、受限浮点与固定形状矩阵计算实现，也有生成 ELF、加载、执行、逐字保留结果的服务代码。因此“只有声明、没有原生数值用途”不成立。

当前这两个 main 的公开服务合同，尚不能直接提供本研究所需的完整概率约束 G+ / sqrt 区间根 / logcosh / 共享参数 VJP / cyclic adjoint 训练闭环。已有部件、历史研究资格、当前 MCP 选择和当前部署身份必须分别准入；本次没有证明当前部署已选择任何新增数值 profile，没有性能或训练效果的新 actual。

## 固定来源与审阅方式

- Hepta main: 809f3523b585a33f2229db941de052cce9b35be8，tree 8ac4010707b78713693f9113081e0cbeb27464ac。
- hepta-runtime main: 41091c355af0eb91dc3d9eff1bc72ef3944e4ac2，tree 5526e05beab8e8b409feb08510a5965054ccb068。
- 46 个完整源码/文档/报告返回，UTF-8 正文合计 1,556,874 B，Git 原封套及正文均保存在 functions cache。该计数是完整取回范围，不代表所有行或仓库所有 tree leaf 均完成语义审查。
- 重点全文或定位追踪：工具登记→provider→service 编译/执行→machine emitter/ABI；两个 F64 特化；SafeCore 资格；NDU Rust 桥；历史 F64 qualification。
- 0 H、0 本地命令、0 项目/数学执行、0 Git mutation。没有把离线状态说成文件消失。
- 一条历史脚本引用 hia/tests/hia_native/bellman/qualify_binary64.py 的直接 Git 取回失败，原错误保留。因此本次不声称那个私有 Bellman recipe 的全部依赖已可直接复建。

## 1. 公开服务不等于所有仓库内编译选项

[公开工具目录](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/hia_tool_catalog.json) 登记 12 项 describe/artifact/read/context/inspect/candidate/verify/emit/evaluate/adopt/rollback/slot_status。工具目录内历史 source_scope 不是本次 main 或已部署 worker 的证明。

[provider](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/hia_provider.rs) 的 prepare_request/process_params 先验证管理员 profile、catalog、host 权限和 exact request，再运行固定 worker；worker/backend/catalog 等身份由 profile 提供。源码不能证明现场部署参数。

[service](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_agent_service.py) 的 _compile 当前普通分支调用 emit_program_machine/compile_program_machine，没有传 binary64_sse2。hia_emit 的封闭 schema 也没有该选项。因此两个 F64 research profiles 不能仅靠给当前 MCP 增加一个未注册参数来启用。

candidate 是 Core 准入；emit 返回 native_execution_observed=false；执行与 adoption 独立。compile-only Typed/完整 pipeline 路线也不能因成功生成 object 就当作有运行/adoption 资格。

## 2. 真实原生整数与执行路径

[opcode registry](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_opcodes.py) 与 [schema](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_schema.py) 的普通 Core 以固定宽整数、bool、unit、owned/borrowed bytes 为基础，没有通用 f64、tensor、VJP 原语。

[direct emitter](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_program_native.py) 实际生成 x86-64 add/sub/mul/div/shift/compare/select/call 与字节内存代码。它不是把数值计算转交 Python 的“native”名称包装；Python 在这里承担生成器/管理宿主职责。

[runner](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_agent_runner.py) 明确有独立 native 与 reference 分支。native 分支封存完整 ELF、验证实际 loaded symbols、用 ctypes 调用机器函数；独立 child 有 AS/CPU/wall、process group 和 parent-death 条件，并在终态后保存完整 buffer。reference 分支执行 VM，输出 native_code_executed=false。core_api.execute_core 走解释器，不等于 native execution。

[retained invocation](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_agent_service.py) acquire_slot→invoke_lease→release_slot 绑定 generation/artifact/signature。对一次调用，预算包含 snapshot/序列化/子进程工作；计时字段把 ctypes 调用与整体 wall 范围区分。没有依据把 Python 宿主全时延或整个模型费用省略。

## 3. 浮点能力有三类，不能合并陈述

### 当前 Hepta main 的真实 SSE2 叶核

[hia_binary64_sse2.py](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_binary64_sse2.py)：
- selection r50-scalar-rne-canonical-v1；导出 add64、mul64。
- 参数/结果是 u64 IEEE754 原词，不是通用 f64-by-value ABI。
- 输入完整 Core 必须逐字等于固定软件参考的 canonical graph。
- 实际机器模板执行 ADDSD / MULSD；保存/恢复完整 MXCSR，设 RNE，保留渐进次正规；无 FMA、无外部算术回调，NaN 结果规范化。
- 代码自身明确这是封闭特化和有限资格，不是全域 machine-checked refinement。

[profile dispatch](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_binary64_profile_dispatch.py) 只接受两个具名研究选择，不支持隐式 fallback。

[build_core](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_core_api.py) 的 native Python API 可把明确 binary64_sse2 选项传给 backend；这是源码中的可用构建接口，须完整源码/profile/目标环境准入。本轮未构建或执行它，也未把它当已公开 MCP 选项。

### 当前 runtime 的整数实现 binary64 软件库

[finite_binary64.hepta](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/hia/native/finite_binary64.hepta) 不是仅字符串解析器：f0 接收 24-byte 请求，operation 0..4 分派 add/subtract/multiply/divide/compare；所有运算由整数、位操作、分支与调用实现，输入先拒绝非有限词。它与硬件 SSE2 opcode 是不同实现路线。

[qualification source](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/hia/scripts/hia_native_bellman_qualification.py) 固定 5×33,162 算术输入及完整 hardware-reference stream 等式，另有 Bellman/signed-zero 样本。这是资格代码/固定证据合同，不是本轮已重跑的 all-input 证明。

[port component](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/hia/native/bellman_port_component.json) 明确 public_handler_qualified=false、public_request_scheduler_qualified=false、whole_runtime_replaced=false，并保留 fresh_successor_full_domain_qualification_pending=true。
[port README](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/hia/runtime_support/bellman_port/README.md) 绑定另一个旧 Hepta compiler commit，要求完整 worker build 和新的全量 replay。不能把该源码部件当现场公开 handler 已替换。

### 历史更宽 F64 研究编译器与实际

[历史 PUBLIC_RESULT](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/experiments/weight/hia_newlp_f64_native_20261221_0b80/PUBLIC_RESULT.json) 保存 240 次 native 调用、177 个固定 worlds、76,984 states、461,904 Q words、13,164,264 trace words 的有限等价结果。原候选结论仍是 REJECT_FRESH64_REGRESSION，无新模型质量主张、无 parent Actor 重新资格。

[历史 BUILD](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/experiments/weight/hia_newlp_f64_native_20261221_0b80/qualification/BUILD.json) 使用 fp64_words_research.v1 和 f32.bits.widen.rne / f64.bits.add.rne / f64.bits.mul.rne。
[compiler identities](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/experiments/weight/hia_newlp_f64_native_20261221_0b80/COMPILER_INPUT_IDENTITIES.json) 钉住独立编译器快照，不能用当前 main 身份替代；当前普通 opcode registry 不含这些研究 opcode。

本轮只读取原报告/构建身份，不把所有历史 corpus bytes 宣称已独立读回，也不推导 speedup。

## 4. Tensor / model / NDU 名称的真实范围

[hia_binary64_gemm.py](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_binary64_gemm.py) 真正有 fixed 2×128×N，1≤N≤512 的矩阵核；输入须是 finite F32 精确提升到 F64，完整固定 Core，原 k 顺序，MULSD 后 ADDSD，非 FMA、不用 BLAS，最大借用范围 1 MiB。它不是任意 tensor shape、GPU、训练/autograd 接口。

runtime [weight_forward.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/weight_forward.rs) 是 Rust sequential F32 bounded linear forward，并明确 training=false / production_eligible=false。它不因文件名含 native/weight 就成为 HIA 梯度核。

[hia_ndu.py](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_ndu.py)、[NDU native value contract](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/docs/HIA_NDU_NATIVE_VALUE.md) 和 [Rust actual adapter](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/rust/hia-ndu-value/src/main.rs) 提供固定 Q32 scalar recurrence：
instant + ties_even(discount × continuation / 2^32)，每请求 1..32 个候选，资源/风险可行性及 Pareto 选择，authority=DENY_ALL。这是有实际实现的 advisory 原 Rust 桥，不是本研究概率约束平方根 G+，也不自动提供 learned preference、参数梯度或优化器。

## 5. 当前明确缺口

在此次固定公开目录、opcode registry、emitter 与执行路线中：
- 未发现可调用的 HIA sqrt / directed-outward sqrt 区间根 profile。
- 未发现 logcosh、tanh、exp/log 的闭合数值 profile 与误差合同。
- 没有通用 f64 FMA 原语；现有 SSE2 两条路线明确非 FMA，不能擅自替换原舍入顺序。
- 未发现自动 JVP/VJP、tape、共享参数梯度聚合、概率约束 q/ψ 解算、cyclic adjoint 线性系统及残差验收的公开 HIA 接口。
- hia_native_differential 是 reference/native 差分验证，不是求导器。
- 未证明当前 worker 安装身份、已选 profile、预算/target 条件与上述 main 相同。
上述是本审阅范围的接口缺口，不是对所有分支、压缩研究归档或尚未取回正文的全球不存在断言。

## 6. 证明范围与对本研究的最低接入路线

[SafeCore discovery](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_safe_core_discovery.py) / [validator](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_safe_core.py) 的 64-op / 6-word 是特定 scalar/call refinement profile 的限制，不能说所有 HIA 程序都只能有 64 ops；也不能把更大 buffer/loop 程序继承为该证明已覆盖。浮点/borrowed-buffer 等有另行限定。

[byte ABI](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_native_byte_abi.py) 提供 bounded borrowed bytes→u32 结果，实际 machine return 打包 status/core value，明确 live-pointer provenance 假设；不是 F64 by-value 或任意 tensor ABI。

可立即复用的研究方向：
1. 将已定义的精确整数 probability/CDF 分类、掩码选择、limb 比较/加减拆成当前实际允许的核与 ABI；每核及组合单独闭合，不把宿主串接称单原生网络。
2. 对固定 F64 点积/矩阵热段，按精确输入域、完整 Core、原运算顺序建立独立 profile/custody；先问当前服务是否正式允许该选择，不伪造 MCP 参数。
3. 对 G+ / q / ψ 和 reverse recurrence，缺的是一套具名完整数值库及 native verifier/误差预算：sqrt enclosure、支持切换、p=0/β=0、正负零、输入范围、源→机器绑定、saved 根/残差核验。数学推导和 Python/Fraction reader 的通过不自动填入这层资格。
4. 只有完整同 workload 实际编译、调用、所有结果/失败和总费用闭合后，才能判断是否带来性能收益。HIA 的现有价值是提供可约束的原生执行与来源链；它不替代 NDU 目标、导数证明、校准和训练接受门。

## 保存边界

原件 cache 前缀 hia_current_audit；完整 manifest 在 hia_current_audit.READSET，报告在 hia_current_audit.REPORT_ZH.md。每份文件保存 Git repository/commit/blob、全文和原始工具封套。没有声称本地已落盘；没有创建或移动 Git ref。