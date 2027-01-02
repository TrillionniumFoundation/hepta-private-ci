# 有限观察头到既有整数 Bellman native 桥 R0：独立静态审查

## 结论和范围

本轮已全文读取候选 bridge.py（Git blob 9ec5ab8e53929007decd242cf2478c4840bdc0d4）、transport.py（caf71081b2a9c118632e672cc7f079852bc176b5）、test_bridge.py（e568d8079f1baeaf900d4b6e557e80e521641363），并对照固定 d9510860b5238cfa7aab6b9f272104bfba8c4d4d 的完整有限头、原 compiler/raw/layout/adapter。**未发现必须阻断这三个候选源的数学映射、状态身份或单次调用边界问题。**

这是源码审查结论。本人模型/native/HIA/provider 执行 0、Rust 编译 0、host 测试重跑 0。作者报告机械 host tests 9/9；本审查已读九项测试代码，但未独立读取其原执行回执，不将作者报告升级为本轮独立实测。测试明确以 fabricated buffers/receipt 检查 host 机制，不能用来证明真实 native 已运行或生产观察已发生。

## 1. 完整 head/row 与原 ABI 的绑定

BoundRequest 先通过 LoadedFiniteObservationHead 完整重编译比对原 artifact，再核 caller 预期 head identity、原 row index 和精确 (k,h)。bool 不当整数 row；坐标必须精确 int tuple。query 保持原 row，negative/positive 调用原 head.observe，因而只允许原策略的有效 observe 转移，并保留原 head 和前后行身份。

现有 native 域被严格保留：所选源 h≤3；p 必须是精确 Q16；0<c≤1；固定二元隐藏态、hazard=0、discount=1、0-1 终值效用、零 terminal action cost。原 compiler 还保留有理位数、共同分母及初始质量位数限制。没有舍入 p，也没有用重设 h 适配更大的 horizon。

完整头可以 H>3，但只能选择真实 h≤3 的已有行；这不把原 native 能力扩大成 H>3 的根求解。两个 head 可以得到完全相同 config/query，binding/protocol 仍保留不同完整 head identity 和原状态，测试直接覆盖这一点。

来源：[有限头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/binary_stopping_field_20261231/finite_observation.py)、[原 compiler](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_20261231/compiler.py)。

## 2. 数值转换与完整树

原 posterior b=n/d 转为整数质量 (n,d−n)，M 为二者之和。ordinary hazard=0 时每个正/负子节点的质量按原 D=65536 和对应 emission 再乘 D 演化；这个共同尺度不改变 posterior，但必须保留在 Bellman 归一化中。

inspect_retained 使用 q_w × ordinary_scale[h] × M 恢复归一化的值和观察 Q，而非仅除原输出的 value_denominator=q_w×scale。它逐节点核原质量、total、scale、first/depth、posterior、value、best terminal、action、终值平局优先、observation Q 及 upper bound。raw.parse_output 另核原 child ranks、树结构、counter accounting 和 committed root。h≤3、prune=False 时全部 2^(h+1)−1≤15 节点都核验，包括最终 stop 时仍存在的反事实观察 Q。

h=0 的原观察候选继续为 None，mask 为 false；没有以原 ABI 的零占位冒充数值 Qobs=0。输出首个终值优先及 stop-before-observe 平局规则与有限头一致。根最终 q/value/action 来自已核原 returned frames，不是忽略 native 输出后直接返回 head 的预存答案。

来源：[原 raw parser](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/raw.py)、[原 layout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/layout.py)。

## 3. 返回字节一致性不是执行来源认证

inspect_retained 先复用原 validate_receipt 校验 image、returned/termination、三个 buffer 的角色和摘要、只读字节不变与成功 commit，再做数值复核。调用者确实可以自己构造数值一致的 receipt/buffers；函数和返回值已明确 execution_origin_authenticated=false、owner_currentness_verified=false、native_profile_qualified=false。因此它是保留字节的数值一致性检查，不是独立服务认证器。

native_profile_qualified=false 也保留在实际 invoke_once 的 checked 结果中，正确避免一次数值调用自动变成整个新 profile 的资格。原旧 profile 的资格次数不能直接算给新桥。外部 symbol 的真实来源、预算、时钟、原 Cell 与 observation owner 当前性均未由该数据桥证明。

## 4. 单次 transport 与失败留存

freeze_protocol 绑定本候选和被用到的原 Python/native source closure、完整 head/state binding、原 source/image 及调用预算。invoke_once 核 exact native 类型、protocol/source/image、sequence=0、非 fenced 和原 owner；不创建第二个服务。

首次 owned invoke 前，原 workdir 中以 non-overwrite durable writer 保存 PROTOCOL、完整 HEAD 和 INTENT。实际调用仍由原 NativeIntegerBellman.invoke 使用其原 owner、request_key 和原 calls journal；失败后 native.fenced=true，保留 BRIDGE_FAILURE，绝不自动重试。若 INTENT 保存后就失败，围栏仍保守；若 native 已完成而后检查/保存失败，原 calls 回执仍是恢复事实，不能当“没有调用”。

调用预算是原 constructor 的六次 admission + 一次新 owned call，总上限七次；不是“整个过程只有一次 native”。BoundRequest 的纯 preflight 应在 constructor 前做，避免不适用输入先支付构建成本。使用者仍必须按原 context manager/close 合同关闭 owner/service，桥不新增自动重建或取消未知调用的逻辑。

**说明范围：freeze_protocol 的 sources/head binding 不直接包含 caller 传给原 constructor 的三个 admission case 的具体 bytes。** 原 constructor 会在执行前另存完整 ADMISSION_WORKLOAD，并保留六次 admission 的完整原记录。当前函数注释仅承诺 source closure 和 head/state 冻结，可以成立；若发布协议要宣称“六次 admission 输入也被同一个 protocol hash 预先冻结”，还需显式绑定其 workload identity。该区别不改变本次 owned config/query/head 的绑定结论。

来源：[原 NativeIntegerBellman/validate_receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/adapter.py)。

## 5. 已读测试的范围

九项测试覆盖：h=0..3 的完整节点与 None；终值/观察平局；合法 observe 转移与非法符号；完整 head/坐标替换；Q16/cost/h 子域拒绝及大头小行；相同数值 ABI 的不同 head 身份；只读 buffer/model 替换；反事实 Q 变更；真实临时文件 INTENT 与一次模拟 unknown 后拒绝第二次调用。

它们使用明确 fabricated BMO/receipt，最后一项用 patch 的 invoke 抛 synthetic unknown。这可以验证包装器的路径和磁盘留存；不能宣称 original HIA 服务、资源生命周期、实际模型结果或 owner 预算已在这些测试中验证。未发现需要为本次源码结论而重跑 native 的理由。

## 6. 与真实观察 owner 的关系

该桥绑定数值问题，不接受或变更原 h 账户、费用账户、Control attempt 或 FinalUse。真实闭环仍要由原 owner 证明 head/row 当前性、一个有效符号的来源、原尝试/费用及绝对 deadline。即使未来允许跨流并发，单一自适应策略流应先限制一个未决观察；否则第二个提前派发的观察可能发生在第一个符号已决定 stop 之后，守住总成功额度也不能证明执行了原有限 Bellman 策略。

本审查不改候选、不创建服务、不执行任何科学/优化器/native 工作。
