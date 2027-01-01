# 有限观察头复用真实 Integer Bellman HIA 路径：固定源审查与 R1 实现

## 结论与当前执行边界

固定研究源码基点为 d9510860b5238cfa7aab6b9f272104bfba8c4d4d，有限额度头的原提交为 d6c847e9944d7302d9ac47209a0a94bbf05a760e。现有 Integer Bellman 路径能够承载一个严格子域：完整有限头已经重建校验、所选原状态的剩余额度 h≤3、观察可靠率可以精确表示为 Q16、观察成本在 (0,1]，以及原编译器、整数字宽和完整工件预算均满足。这里没有把有理数舍入为 F32，也没有新造 HIA 指令。

R1 新增四个 Python 源文件，共 26,864 字节。它复用原编译器、原 HIA 文本、原 ABI 和原 owned adapter，完成完整 head、原 row、(k,h)、请求字节与全部返回树节点的绑定。R1 实际 host 机械测试 10/10，通过的是显式 synthetic buffer/receipt 的接线、数值一致性与一次性失败行为；新 HIA 编译、新 Core VM、新 native 和新 provider 请求均为 0。未把原 526 次 Integer native 或原 115 次 Stopping native 资格计入新头。

执行准备已实际核到原 image 字节与本地 Linux x86_64 ABI 相容，并在隔离目录取得干净的原 Hepta compiler pin；最后的 installation 指纹只读命令因执行服务器断连，未创建进程。恢复后首次只读检查确认原临时目录已被环境重置清除，先前 compiler checkout、image 副本与 R1 raw host 日志均不再位于原目录；可恢复的固定源/Git 身份与实际工具观察仍保留。因此需先按同一身份恢复准备文件，再完成新实例的 installation、构建、六次 admission、一次 owned 调用以及 close/release。当前只发布可审阅源码、已观察 host 结果和待执行方案。

## 1. 两条真实原生入口的合同不同

| 项目 | Integer Bellman | Lattice Stopping |
|---|---|---|
| 原 HIA 文本 | integer_mass_bellman.hepta，131,102 B，25 函数 | lattice_stopping.hepta，43,307 B，5 函数 |
| 实际接口 | 三个 buffer：BMC1 1136 B、BMI1 1040 B、BMO1 106136 B | LSC1 624 B、LSR1 96 B |
| 模型与状态 | 二元隐藏状态、两个终止动作、h=0..3 的完整有限树 | p=3/4、hazard=0 的固定九个信念格点，没有剩余额度 h |
| 数值 | exact Q16 概率及多字整数；176 个 u32 score limbs、132 个 mass limbs | 有界 u32 成本分数与 u64 值；原成本区间 [27/2564,9/332) |
| 旧实际资格 | 520 owned + 6 build admission = 526 native | 103 owned + 12 build admission = 115 native，另有 12 Core VM |
| 对新有限头的用途 | 可复用严格有限子域 | 不能以相同 belief 替代带 (k,h) 的有限头 |

Integer 的 [layout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/layout.py)、[raw.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/raw.py) 与 [adapter.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/adapter.py) 是具体接入点。原 raw 包装严格输入和输出，adapter 才负责实际编译、image、租约和服务调用。

Stopping 每次都验证完整九行，包括未选择的行。其实际 query/negative/positive 接口只允许在原可观察内点推进；终止态再观察拒绝。它的完整 head 身份、成本区间与全局停止方程具有价值，但没有 h，不能用于抵消 finite_observation 的剩余额度。详见原 [ABI 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/lattice_stopping_native_20261231/README_ZH.md)。

两份 HIA 源的全部行已作独立结构遍历：Integer 2843 条指令、213 条控制边；Stopping 1073 条指令、39 条控制边。检查包含 SSA 类型、typed 边、调用关系与拒绝前不写入的控制路径；该遍历没有执行数值指令，不等于 HIA 编译、refinement 证明或机器语义证明。另一次实际 Python source() 生成和原 static_check 的结果逐字等于原 Integer HIA，exit 0，新 HIA 编译仍为 0。

## 2. 精确有理头如何进入原整数 ABI

原 [finite_observation.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/binary_stopping_field_20261231/finite_observation.py) 可接受 H≤64、最多 2145 行；其 exact input scalar 为 64 位预算，派生有理数、操作数和工件另有更大但有限的预算。完整 loader 从规范输入重建整个 head；只给任意 row、任意 Q 或任意自称 identity 不能通过。

R1 首先验证完整 head 字节与 SHA256、严格整数 row index、精确 (k,h) 和声明操作。k 是正负观察的净差，不是累计观察次数。原状态自身必须满足 h≤3；若原 head 的 H 更大，只有其中合法的 h≤3 尾部子树进入本 profile，不能把 H64 全域称为原生通过。

令 D=65536。仅当 pD 为整数才接受可靠率，p=2/3 会拒绝，不使用最近 Q16。固定隐藏状态模型由原 compiler 编译 hazard=0、discount=1、单位分类收益、零终止成本与原观察成本 c。该 profile 要求 0<c≤1；原有限模型中更大的合法 c 在这里明确拒绝。

所选目标 row 的原 posterior 为 b=n/d，初始质量直接取 (n,d−n)。不把 posterior 压到 Q16，不删去小概率分支。选择原 ordinary 阶段：hazard=0 的转移仍提供一个 D 因子，每次观察的未归一化质量递推为

    m′0 = m0 · D · e0
    m′1 = m1 · D · e1

其中 e0/e1 为 P 与 D−P 的合法排列。额外 D 与 ordinary scale 的 D² 严格约掉。每个节点的 normalized V 及 observation Q 必须使用

    G / (Qw · S_h · M),   M=m0+m1,   S_h=D^(2h)

原 ABI answer denominator 只含 Qw·S_h，所以漏除 M 会把原未归一化分数误认为有限头的概率收益。R1 每个节点都核实际 mass、total、scale、posterior、Q 与 action，而非只核根节点。

p 严格在 (1/2,1) 内。即使先验为 0 或 1，每个观测分支仍有正总质量；关闭 prune 后 h3 应保留完整 15 个路径节点。它们映射到有限头的 10 个不同 (k,h) 行，重复坐标的不同路径仍逐项核对其原质量，不能用 head 行数代替实际树节点数。

### 字宽与拒绝域

原 compiler 的单个 canonical scalar 上限为 128 位；原 finite 输入的 64 位预算更严格。h≤3 并不自动说明任意有限头 Q 都能放入 64 或 128 位。此实现使用既有多字整数 ABI：4096 位初始 mass、4224 位 node mass、5632 位 score magnitude，保留原 checked overflow 与拒绝。

对于本 profile，可给更小的数学中间量界：规范原先验 b0 的整数对少于 2^64，Q16 发射整数少于 2^16，|k|≤64，因此所选 posterior 的未约分每个 mass 少于 2^1088；所选 posterior n/d 本身不再声称只有 64 位。三步递推最多增加 96 位，单独的总质量上界为 2^1185。Qw 是原 c 的分母，少于 2^64。关键是节点路径深度 t 与剩余额度 r 满足 t+r≤3：M_t<2^(1089+32t)，S_r=D^(2r)=2^(32r)，所以 M_t·Qw·S_r<2^1249。Bellman 的 terminal、observation 与加减项因 c≤1 有有界幅度，3·M_t·Qw·S_r<2^1251，远小于 score 容量；不能把分立最大 mass 与最大剩余 scale 同时取满。该数量级界解释当前域的可表示性；所有实际内核临时运算仍受原 checked limb 实现约束，不把这里的代数界升级为完整机器编译正确性证明。

不支持的概率、成本、输入/派生预算、原 head 重建或 ABI 字宽全部拒绝。没有实现近似/区间 profile。未来若采用区间而保留精确动作，必须另证每个 argmax 比较的严格间隔，并对 exact tie 有专门合同；当前不会把 F32 或 Q16 舍入结果叫作精确 Q。

## 3. h0、停止平局和非法观察

原 h=0 行的 observation Q 为 None、action mask 为 false、没有观察 children。原 native scratch 的 observation 数值 0 只在 h0 的指定 reason/zero 字段中作为不可用槽；R1 输出恢复为 None，绝不让它作为第三个可选动作进入 argmax。

h>0 即使最优动作是 stop，也保留真实反事实 observation Q。R1 禁用 prune 并检查全部子树，因此停止不会把反事实 Q 偷换为 0。native terminal 比较与 observation 比较必须符合原顺序：同 Q 先 stop；stop0 与 stop1 同 Q 时选 stop0。原 policy rank 是完整条件策略的 rank，不是有限 head 的 row index；两者分字段保留，不混用。

negative/positive 只经原 head.observe：原 row 的最优动作必须确实是 observe；h0、终止 row、未知字符串、非字符串符号及非法 row 都拒绝。成功符号转移仅 h−1，保持完整 head 身份。它是模型状态转移，既不证明符号来自真实传感器，也不证明一项外部观察已经收费、获得许可或成功发生。

## 4. 完整身份与一次实际 owner 调用

原 HIA wire 含模型整数、mass、phase 和 h，没有有限 head SHA 或 k。因此两个不同 head 的某两行可以产生相同 config/query。R1 把完整 head、task identity、before/after row 与 (k,h)、operation、compiled model identity、三块 buffer 身份、原 source/image 一起绑定；同一 ABI 字节不合并不同 head identity。

inspect_retained 只证明收到的回执形状和保留数值与完整 head 一致；任意人可以构造一致 JSON 和 bytes，所以它始终返回 execution_origin_authenticated=false。只有实际的原 adapter/service/lease 记录才能建立这次调用来源。R1 不创造可写 Cell owner，不接管主线 journal，也不把 head membership 当作当前 Cell/Agentd epoch、frontier、许可或效果提交。

transport.freeze_protocol 绑定实际源闭包和完整请求。R1 另外冻结原 constructor 使用的三组完整 admission config/query/before：成功 0、坏 magic 10、p_q16=D+1 拒绝 11；其 canonical workload 加换行后的长度与 SHA 纳入 protocol。后续 owned 前又逐字核原 ADMISSION_WORKLOAD.json。

必须先从同一冻结 request 取得 workload cases，再创建一次原 NativeIntegerBellman。constructor 已做 baseline/candidate 各三次 admission；owned 前 workload mismatch 只能保证 owned=0，不能倒推此前六次 native 没发生。若新 run 被准许，最多一次 build、六次 admission、一次 owned，总 native 上限七次；Core VM/reference 依实际构建账本另列。

invoke_once 只接受原精确类型、新鲜 sequence=0、未 fenced、有原 owner、正确 protocol/source/image 的实例。完整 head 与 INTENT 先持久化；失败或 UNKNOWN 后 fence，不自动重放，不换身份再试。原 close 还需真实看到 owner closed、active/blocked 空且 released=[kernel]，之后关闭 service/journal；当前尚未取得这些新执行回执。

## 5. 已完成验证与仍缺资格

| 验证 | 实际结果 | 可支持的结论 |
|---|---|---|
| 原 Integer source() 与 static_check | exit 0，command 0.201110132 s | 生成字节等于冻结 HIA；非 HIA 编译 |
| R0 host 机械门 | 9/9，test-reported 0.061 s，command 0.262032160 s | synthetic buffer/receipt 与失败接线 |
| R1 host 机械门 | 10/10，test-reported 0.144 s，command 0.389476287 s | 增加 admission workload mismatch 拒绝 |
| R0/R1 独立源码审查 | 两份报告，未见必改项 | 纯读取；没有独立重跑以上测试 |
| 原 image 字节和 ELF 只读检查 | archive/image SHA 相同，ELF64 little-endian x86_64，GLIBC_2.2.5 依赖可由本地 glibc 2.41 提供 | ABI 静态相容；未加载/执行 image |
| 原 compiler pin 隔离源码 | 曾实际本地对象定点浅取，clean tracked tree；补齐 157 个声明的例子资产；随后临时副本随环境重置丢失 | 历史准备已观察；当前需按同 pin 恢复，installation 未完成 |
| 新 installation 检查 | exec-server 恢复超时，CreateProcess 未创建 | pending；不是 HIA 数值失败 |
| 新有限头 HIA/native | 0 | 未获得新 native 资格 |

R1 stderr 的实际观察 SHA256 为 46d2b28ca52868665f4a8dc888751d30270131996812286488d46a749b210ae2；stdout 为空。断连后环境重置清除了本次临时目录，恢复后的实际读取确认 R1 原 PROTOCOL/RESULT/stdout/stderr 均已不存在。OBSERVED_HOST_VALIDATION_R1.json 保留工具已观察的 exit、数量、耗时与摘要，raw_log_status 明确为 original_files_missing_after_environment_reset；没有重造原 RESULT 或 stderr。R0 的持久原协议、结果和全部原日志已成功取回并核对旧 SHA。源码四件已经 Git blob 逐字回读。

旧 [Integer 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/research/integer_mass_bellman_native_qualification_20261231/RESULT.json) 的 runtime 是 47b2727aa2cdd2a10e99457caa4f9cb0bc0611c02cb55a30b93c1ef923888bfc。后来 raw.py 加强 reason consistency，主线 [采用记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/INPUT_GUARD_ADOPTION_20261231_ZH.md) 明确该新 host 版只另有 19 项 host 资格、0 native；本桥采用的是新 raw.py，不能继承“新 runtime 已通过 526”的说法。Stopping 的 [结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/research/lattice_stopping_native_qualification_20261231/RESULT.public.json) 与 [Core VM 账目补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/research/lattice_stopping_native_qualification_20261231/ACCOUNTING_ADDENDUM.json) 同样按原身份保留。

## 6. ProgramCell 的简短对照

当前 [ProgramCell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/program_cell.rs) 是 sealed 离散阈值矩阵核：numeric JSON≤128 KiB，state width 1..32 bits、event width 1..16、output width 1..32、规则 1..128，首个匹配规则优先，输出为 Q24 的 0/1。32 是状态位宽，不能误称最多 32 个状态；限制还包括规则矩阵、事件编码与输出语义。

它的 checkpoint 具有原 config/scope/objective/body/input/predecessor/sequence/time 绑定，这是持久 Cell 身份的一层；Integer/Stopping 数值服务没有自动获得这些绑定。反过来，ProgramCell 当前也没有 exact-rational Q、Bellman 有限树或本桥的通用编译器。要把此有限头接到真实 Cell，应另作明确的 typed 数据接口、原输入与状态提交连接及消费者资格，不能只因两者都叫“程序/策略”就宣称已有完整接线。

## 7. 下一项唯一资格的冻结边界

计划固定 b=1/2、p=3/4、c=1/64、H=3、初始 (k,h)=(0,3)、原 row 9，仅 query，完整 15 节点，普通阶段、hazard=0、discount=1、无 prune。原 image 身份必须保持 145824 B / 9738afa1be18a752b607bf0dada64535f29b7e2518d65ac01f7e4642ee6c61d6，原 Hepta pin 为 4959d90065628ef211531e7272e74d4f980d11b3。

NATIVE_PRE_EXECUTION_PLAN_R1.json 是待执行方案，不冒充已经 materialize 的 freeze_protocol(request) 字节。真正执行前仍需重新核本次完整源、实际 installation、完整 head/binding/workload/protocol 并持久化，再提交精确 protocol identity 复核；只在原唯一新实例内执行。环境断连期间保持 native=0，旧 UNKNOWN 不重发，不以任意其他 binary 或修改 ABI 过门。

此实现闭合的是可审阅的精确有限头适配与 host 机械检查；实际 native 资格、真实观察来源、当前 owner 状态、成本结算、物理 deadline、生产采用与系统自我改进仍各有独立门，不能由本切片的存在推出。
