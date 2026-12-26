# HIA 与真实 critic / Hepta executor 的最小部署映射

状态：仅只读发现、源码和资格输入准备；两个 HIA 程序均未 import、compile、verify、emit 或 evaluate。没有新模型推理、计时或生产 adoption。必须先发布完整源和本计划，再运行首次资格。

## 当前实际安装边界

本次通过实际 hia_describe 与精确 hia_read 读取并核验 13 份原文 SHA。当前安装 catalog 是 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，backend 是 `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`，worker 是 `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642`。所有精确原文与 artifact refs 在 `discovery_exact/`、`DISCOVERY_RECEIPT.json`。外部提交 c74858bd 的 HIA_LOADED_PROFILE_OBSERVATION 给出的同一安装身份与本次一致。

部署合同只有整数、Boolean、byte owners/loans 的操作和整数/Boolean scalar ABI，没有 `f64`、浮点加乘、浮点 cast、exp/tanh、矩阵运算或任意外部模型调用。v8 代表参数绑定 returned loans，不代表 F64 模型能力。实际工具是 direct x86-64、GNU ld shared，非 LLVM codegen，非 selfhost，且没有隐式盈利优化器。

当前独立 native refinement 进一步限定一个 unsigned scalar acyclic 函数、最多 64 ops / 16 blocks / 6 ABI words。其 scalar 集合包含 u8/u32/u64/usize/bool，**不包含 u16**。本稿因而使用 u8/u32/u64。机器检查绑定 exact Core/object/final ELF；有限样本通过不替代独立机器检查，机器检查也不证明整个模型或整个语言。

仓库较新源码并非当前部署：已读 hepta-runtime 固定 4e0225bf 的 MCP 文档介绍 catalog e2f7a237、12 tools 与 asm.v2，而本次实际 manifest 仍是上面的 61325aad 和 asm.v1。不能用源码文档把当前安装能力升级。对照记录在 `SOURCE_VS_INSTALLATION.json`。

## 对 15×6 线性 critic 的明确映射

| 执行段 | 当前承担者 | 当前 HIA 可承担范围 |
| --- | --- | --- |
| observed32 → encoder5 → full400 初态 | 已冻结 F64 Hepta 数值实现 | 不能替代 encoder、tanh 或状态数值更新 |
| 当前8边界+encoded5+legacy2常数 → 15特征 | 冻结 critic_inference / native 执行接口 | 可绑定输入身份；没有 F64 算术实现 |
| 减 mean / 除 scale / 15×6系数+intercept | 冻结 F64 risk_critic.predict | 当前 HIA 不能执行，不改成定点或量化版冒充同一模型 |
| route-specific clip 与 7-way argmin、低索引 tie | 当前冻结 F64 predictor | 可另实现精确有限 binary64 比较谓词；完整 dot-product 与 clip 数据流仍在外部 |
| route 0…6、critic call 0/1 → cap39 费用 | 新 `route_quote_cap39.hia` | 本稿可单独资格的真实整数 HIA 程序 |
| 选定路线的0/16/32真实ticks、完整carry、一次head | 已有 F64 native Hepta executor | 需消费者持有同一初态；HIA 当前没有 foreign model call ABI |
| PNG 与实际token | 冻结输出实现/codec | 当前 HIA 不执行图像 codec |

成本 gate 的最小位置是：一次初始化已得到观察特征，F64 critic 已选定完整 route，**首次 refinement 之前**。它消费的只是 route 和调用模式，不消费目标标签、完整目标图或奖励。后续对实际执行的 route/ticks/init/head/controller/units 做逐项核对；gate 返回值不能把实际上未完成的运算计为完成。

## 可立即冻结的整数费用小核

`route_quote_cap39.hia`：单函数、26 ops、无分配/循环/foreign call，ABI `route_quote(u8 code) -> u32`。

`code = route_index + 8 * critic_calls`。route 顺序为 Emit,A,B,AA,AB,BA,BB；critic_calls 只准 0 或 1。合法 code 只有 0…6 与 8…14。static 的 work=3/19/35；一次线性 critic 的 work=7/23/39。返回 `work + 256*(39-work)`；其余 u8 输入返回 UINT32_MAX。消费者要求根预算**恰好39**，不能用此核替代旧 cap38 逐步 Q 控制或未来另一个费用 profile。

这不是 HIA 求解 NDU 或运行 critic；它把已冻的完整路线收费和预算守恒变成实际机器可检查的接口。`WORKLOAD.json` 枚举全部256个 u8 输入，`route_quote_contract.py` 以独立路线长度算术给出 oracle。全部合法/非法码都纳入，没有只测正常路线。

## 针对低费用树的更小接入点

阈值树只需要比较实际 F64 特征与冻结阈值，不需要 15×6 乘加。本稿另给出 **29 ops** 的 `finite_binary64_le.hia`：ABI `finite_le(u64 left_bits,u64 right_bits)->u32`，0=false，1=true，2=拒绝 NaN/Infinity。它执行 unsigned 位运算与比较，没有向 HIA ISA 假装添加 F64。

IEEE binary64 的有限值可以精确变为排序 key：先把 +0/-0 统一为 +0；负数用全位取反，非负数用符号位 XOR。对两个 key 作 unsigned <=，与有限 F64 数值 <= 相同。理由是正有限数的偏置指数/尾数按位递增；负有限数的幅度排序相反，取反恢复数值次序；负数 key 全在非负 key 之前；零归一化保留 IEEE 的 +/-0 相等。NaN/Infinity 在转换前由 exponent mask 显式拒绝，不使用 payload 顺序充当数值顺序。

这仅是比较语义的实现，不是浮点乘加、exp 或某种新的定点 critic。其独立机器证明最多证明返回值实现该整数 Core；IEEE 排序对应关系仍有独立说明和边界样本，不能把它叫整个浮点 backend 的形式证明。

树正式冻结后，可将**实际选定的特征下标、阈值原64位字、叶子route与树费用profile**编入一个单函数 HIA 程序。对单层树，传入一个真实特征原字即可，阈值和两叶常量可嵌入；不用把15特征、96系数都塞进标量 ABI。至多三次比较的浅树可尝试共享mask并内联，必须实际数 op/block/ABI words 后再决定是否落在64/16/6的已证明子集。超出就明确拒绝此 proof profile，不能靠多函数或任意外部调用假称同一证明仍覆盖。当前树参数尚未收到，故本稿没有伪造阈值、route或新费用。

`PREDICATE_WORKLOAD.json` 固定16种bit-pattern的256个配对，涵盖正负零、正负最小subnormal、最大subnormal、最小normal、±1、最大有限数、±Infinity和两种NaN。它是有限边界资格，不是穷举2^128输入。参数 JSON 必须以原UTF-8文本传给 artifact；不可先经过 JavaScript Number 再 stringify，从而损失 u64 低位。

## 与现有 full400 native 的实际缺口

目前 native 的 `start_cursor`、`BoundaryCursor` 和 `advance_to` 是 crate-private；公开 `infer_static` 会从 observation 重新初始化。现有公开接口尚不能把“critic 取根特征时已初始化的同一 full400 carry”移交给 selected-route 执行。

所以不能用 Python 先跑一次 full400、再调现有 Rust probe 从零跑一次，仍声称 init=1、encoder=1 或同一费用。也不能先调用 Emit 来取特征再额外调用选定路线，隐去第一个head。仅把 HIA gate 加到两个重复初始化之间没有闭合这个缺口。

最小后续 native 接口应是三段，而非全仓重写：

1. `prepare_observed(model,input) -> Prepared400`：完成一次 encoder 和完整初态，持有模型/输入/初态身份、encoded5、full400；这个消费对象不公开可伪造的状态字段。
2. `root_features(&Prepared400) -> [f64;15]`：只读已有8边界和5编码，保留冻结的两个legacy常量；F64 critic或树选路，HIA gate只检查已冻的路线/费用合同。
3. `finish_route(Prepared400,CheckedRoute) -> PairedOutput`：消费同一个carry，真实执行A/B的0/16/32ticks，只调用head一次并返回完整实际ledger。

旧公开 API 可以继续其原契约，新增接口需要自己的源冻结、wrong binding/重复消费/hidden input/预算拒绝与真实 full-state parity。当前根任务要求不改共有Rust文件，因此本稿只交独立 HIA 小核；**没有宣称这三段 API 已实现**。部署消费者在接口存在前应只做独立资格，不连接成伪造完整native流程。

## 首次工具资格顺序

精确源、两workload、objective、cost-policy、profile与本计划发布后，分别为两个程序使用独立固定 request-key 前缀。通过原 discovered artifact profile 保留源/workload/objective/cost，冻结 context，再 import asm.v1。保留同一candidate/Core作为可允许 unchanged 的比较基线；该反身 equivalence 不被当作对 oracle 的正确性证明。

取得 Core admission；用 canonical lowering emit shared，保留原 object/build receipt/final ELF；分别请求实际 encoding_check 和 native_artifact lowering_refinement；然后在**同一实际artifact**上运行完整256-case workload，保留 raw observed values和总费用。对 u8核，256覆盖完整输入域；对 binary64核，256只是上述有限集合。未知/失败保留原请求和结果，不换key假重跑；拒绝后若需改源码，先新freeze并记原失败。

当前 `hia_verify` 工具元数据的 TypeScript签名仍显示 unknown intersection；不能据此猜造任意授权字段。实际请求须使用当前原合同的 subject/claims/profile，原始返回引用逐字绑定，禁止构造artifact URI或用别的image的receipt。生产adopt/rollback、controller配置、profile、密钥与公用Rust文件全部不在本资格中。结果不构成速度提升、全模型proof或整体blocker闭合。
