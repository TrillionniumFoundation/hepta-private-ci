# Q52 四格整数质量的 HIA 原生验收边界 v1

状态：源码冻结；尚未创建本程序的 HIA context/candidate，尚未编译、验证、评价或调用。Root 是唯一执行与普通 ref 发布者。已有 HIA40、JS26、Rust24、统计16资格均不重跑。

## 1. 直接用途与边界

本程序仅验收原精确 F64→simplex→Hamilton Q52 投影的四个整数输出，供后续联合错误分布读出使用。ABI 为：

    u64 q52_four_mass_admit_v1(u64 q00, u64 q10, u64 q01, u64 q11)

Q=2^52=4503599627370496。返回 1 当且仅当每个输入属于 [0,Q] 且整数总和等于 Q；否则正常返回 0。本版本状态码与旧 S7 “0=通过”的状态约定不同，不允许复用旧状态解释器。所有 16 输入都在 u64 语法域内，预期无 trap。非 u64、错误参数个数或畸形 wire 应在调用前拒绝，不能转换成正常返回 0。

q00/q10/q01/q11 分别表示两个输出的错误指示 (0,0)/(1,0)/(0,1)/(1,1) 的 Q52 质量。这一顺序由调用方真实任务合同绑定；数值核不能识别语义标签。它不等于策略随机化权重 w，也不等于偏好参数 P。另一个 simplex 上的 w 即使具有同样数值，也需要独立的策略列表、共享 seed、信息时序和成本合同。没有任何 q→w 或 q→P 隐式转换。

本验收既不重新证明 F64 投影的欧氏最优性、rho/active_mask 或 Hamilton 平局规则，也不证明概率校准、分布识别、置信覆盖、同 μ 风险门、策略增益或物理资源安全。它阻止越界、质量丢失及模加法伪造进入后续四格概率接口。

## 2. 当前真实语法、后端与 LIVE 身份

源码使用 hia-asm.v1 和 hepta.hia.program.v6。三个仓库的实际读取 HEAD、具体源文件、全文字节 pin 和有限语义阅读范围列在 SOURCE_BINDINGS.json。它们是仓库源码证据，不冒充当前已安装实现。

另依 Root 的明确只读授权，独立 hia_read 读取 LIVE manifest 与其给出的 7 个精确资源，8 次均 completed、完整内容与 SHA256 相等；完整结构响应和原内容保存在 LIVE_DISCOVERY.json。本次 LIVE catalog 为 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；backend/worker 三元组及 compiler/target/lowering/validation profile 都从本次 manifest 取得。相同历史 pin 只是核对结果，不是预先假定的现装身份。

LIVE language 最新 primitive 为 v8；其规范明确 primitive v6 保持原字节身份，不能无条件升成 latest。LIVE direct Linux x86_64 backend 明列 Core v1..v8 和本程序全部指令。LIVE compiler 不用外部 assembler/LLVM；shared linker 为 GNU ld，self_hosted=false。不把另外的 u8 selfhost leaf 路线当成本四参数 u64 路线。

所选 Safe Core supplied-ELF profile 的上限为单函数、6 ABI words、16 blocks、64 operations；本程序是单函数、4 words、1 block、20 operations，且无借用/外部内存。它使用 const、compare.le、compare.eq、bool.and、select、int.add.wrap。无需新增 opcode、u128、乘法、除法、GCD 或 F64 支持。

LIVE validation 将一般 canonical lowering refinement 标为 unsupported，同时提供明确范围的 independent supplied-ELF Safe Core refinement。必须取得后者对本次实际 Core/object/final ELF 的新证明；旧 HIA40 的成功不替代它。证明依赖真实 caller、栈、loader/libc、验证器/SMT 模型等列明假设；不扩成操作系统、信号、并发或硬件全局证明。

## 3. 对全部 u64 输入的数学证明

记 r_i=[q_i≤Q]，s_i=select(r_i,q_i,0)。无论原 q_i 多大，0≤s_i≤Q。因此：
- sum_left=s00+s10≤2Q=2^53；
- sum_right=s01+s11≤2Q；
- sum_all=sum_left+sum_right≤4Q=2^54<2^64。

所以三个 int.add.wrap 的实际整数和从不溢出；这个证明适用于所有四元 u64，不只适用于有效概率。核心最终判定为 AND_i r_i AND [sum_all=Q]。

若返回 1，全部 r_i 为真，故 s_i=q_i，原四数整数和 Q。反之，原四数均≤Q 且和 Q，则所有 r_i 为真且 sum_all=Q，返回 1。每个输入均是 u64，非负已由 ABI 类型保证。因此验收与声明谓词严格等价。所有操作都定义于所有 u64，固定直线控制流终止，没有源级 trap 或用户内存读写。

先清零越界值再相加，且始终保留原范围 AND，两个条件缺一不可：
- (2^64−1,Q+1,0,0) 的未经保护 wrap sum 恰是 Q，但本核拒绝。
- (2^63,2^63,Q,0) 的未经保护 wrap sum 与清零后的 sum 都是 Q，但原范围失败，本核仍拒绝。
仅验 sum_all=Q 会错误接受后一种输入。

源码 20 operations 精确分解为 3 const、4 range compare、3 range AND、4 select 清零、3 add.wrap、1 total compare、1 final AND、1 result select；另有 1 ret。没有隐藏循环或调用。此逻辑计数不是 CPU 指令数、壁钟、能耗或旧 VM/Rust limb 计数。

## 4. 原 Rust 用户数据路径

q52_joint_adapter.rs 只借用原 exact_f64_q52_18limb::Receipt。原核 7731c5f071d09e0790e736f38504d6e1ee09573b、12147 B、SHA256 67f1f972d9ed15bdc65934a968cc2d1d3c33a6aa7d6b00b0540595a404060b38 完全不改。Root 报告该核真实 native 资格已正常保存在 fbb9dacfbea6be2fd4c5f16727da9874cc98457a；本次未重新运行或独立重收那个完整 actual。

适配器要求 complete=true、first_error=None、Phase::Complete、output=Some；只取 output.counts，不把原 input_words 重新转 F64 或再投影。独立参考使用原范围早拒和 checked_add，而非复制 HIA 的清零图。参考失败为 0 native 尝试；完整合法 counts 恰有 1 callback 尝试。真实 callback 必须由 Root 所接的原 loader/Owner 绑定本次新 ELF 与四参数 ABI；本模块不提供假 native 或回退。

callback_attempted 在调用前写入外部借用 receipt，callback_returned 在回调返回后写入，native_status 只在回调返回 Ok(u64) 时记录。Err 不证明 native 从未运行或已经终止。panic 会保留 caller-owned 的 attempted=true、finished=false 前缀，外层须按真实 Owner 失败处理。超时/kill/晚期写出失败不能冒成返回 0。已用 receipt 直接拒绝重用，不覆盖首个结果。

成功后私有 JointErrorQ52 类型只暴露 counts 与左/右/双错质量；两边际和≤Q 由总质量保证。该类型没有公共构造器或到 w/P 的隐式转换。原 ProjectionReceipt 字段是公开的，故其来源身份、实际生成链和语义顺序仍须外层绑定；不能仅凭一个可伪造 Rust struct 声称已运行精确投影。

这个 Rust 适配器尚未编译/资格。当前 HIA16计划不调用它，也不重跑原 Rust24。未来接入只需在原 caller 保留 receipt 后附加此一层；实际编译和真实用户数据 FFI 必须另有精确工作量与通过原件。

## 5. 固定 16 例和逐项参考

FIXED16.json 保存所有四元参数为十进制字符串，防止 JS Number 损失 u64。q52_four_mass.workload.json 使用 HIA 正式 scalar workload 的整数 literal，按相同字符串直接写入。尤其 2^63 与 2^64−1 不得先经 JSON.parse/Number 再序列化。Python 原 JSON 整数或逐字传递可保留原值；若走 little-endian 字节桥，必须显式 u64::from_le_bytes，不能转 F64。

Q01..Q16 的预期由整数关系手工固定：8 接受、8 拒绝，所有均 returned。包括四顶点、均匀、两个 3 个单位尾项、半分、缺/多一个单位、单项越界、两种模和伪造、四个 Q 和四个最大 u64。没有按运行结果改 expected，也没有执行本包参考函数。

每个实际 case 必须同时保持：索引/参数/function 等于冻结 workload、baseline_vm 与 candidate_vm 返回预期、baseline_native 与 candidate_native 返回同值、无 mismatch、每臂完整 16 个观察。原始 stdout/stderr、双 EOF、Owner/工作预算、对象和 ELF 全字节、验证/测量/成本 ledger 全部保留。任一缺失、trap、unknown、超时、截断或晚期关闭错误都不通过，不能丢行补足。

## 6. 最小实际链与费用

REQUEST_TEMPLATES.json 沿已有原工具构造唯一顺序链：5 retain、1 context、1 candidate、1 Core verify、1 emit、1 native verify、1 evaluate，共 11 个逻辑请求。baseline 和 candidate 指同一个本次新 ELF，objective 为 artifact_bytes、allow_unchanged=true、require_net_benefit=false；预期 outcome=unchanged，不是优化收益。

原评价器 _hia_evaluate 对 baseline/candidate 各调用一次 reference batch 和 native batch。本包 16 cases、warmup=0、repetitions=1，所以完整执行恰为 32 次新 native 和 32 次 VM；不是 16 次。每臂 16 次计入本身输出；不能因 ELF 相同把其中一次称作免费。对应 native 图计数为 640 Core operations 加 32 ret；VM 也是 640 加 32 ret。该数不包括编译、SMT、loader、FFI、读写、日志和 Owner 实际工作，不能直接作物理预算。

context 固定 memory 268435456 B、native wall 60000 ms、total wall 300000 ms、1 candidate、0 model tokens，均复用已实际路线的请求尺度，作为未来上限而不是充分资源证明。total wall 从 context 创建开始，包含中间等待；先保留输入，后创建唯一 context。任何到期或未知状态只保留原请求，不自动新 context/重试。没有 adopt/rollback、slot 修改、新 Rust 编译或投影、旧案例、科学模型、数据/标签读取。

COST_POLICY 的 expected_invocations="0" 指未计划部署后的未来生产调用数，不是资格调用数；其外部成本仍 null/incomplete。实际32次、2 VM子进程、2 native子进程及所有工具/编译/失败前缀由原 ledger 记账。没有性能提升主张。

## 7. 验收分层和未完成事项

数学证明是本文对已写20-op源码的有限整数证明。源码静态结构核对不等于编译成功。当前 LIVE profiles 只确定可用边界，不构成新程序资格。未来必须分别取得：
1. asm 规范化与 authored Core 完全同一语义身份，以及 whole-program admission；
2. 本次 object/final ELF 完整身份、编码验证与独立 Safe Core all-input refinement；
3. 固定16输入双臂32次的完整实际观察和费用；
4. 若以后接原 Rust 用户数据，另核 adapter 编译/类型/FFI/计账与调用来源。

即使四层都完成，也仅得到此质量守恒边界的执行资格，不得到学习、校准、同μ风险或动态 portfolio 最优性。所有新的实际槽保持 null。失败原件和旧各项成功证据都保留各自原范围。
