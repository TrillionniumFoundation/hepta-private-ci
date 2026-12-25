# sameμ 真实保存表后处理：最小执行合同

## 任务和适用域

固定消费已完成的训练 H `1a2ace61f47-d253-25ef5`，请求摘要 `9a99e002ae295bfd9dfa98b4329a2cec440dd5a5f9d35e20c719682a4e158a67`。原件来自正常 ref `f0a3647cc71bbb0f02b30bc18d5f904a6727109d`；完整 outer、inner、18 成员 MANIFEST 的原字节已由作者全文核到，不把 Root 的“原20件全部内容已重读”作前提。本入口实际再读原 outer/inner/MANIFEST、三个保存表和两份原数据文件，全部按固定大小/SHA与当前首末 metadata 核对。

一次新 H 的动作是：10 个原样保存值案例 → 原训练闭合证据准入 → 五个固定 NPZ 中17个 NPY 成员 → 一次原样精确核 → 五个结果文件。没有模型、反向、优化器、exp、log、LP、checkpoint 选择或训练重放。源内20秒、收尾27秒、H30秒、512MiB、CPU100均沿旧纯标准库入口。

P1078 的主目标与 C512 的四约束分开。原训练的 `hard_gate_evaluation=not_evaluated` 原件不改。新的 `passed` 只表示此次后处理和收尾完整；即使发现违约也允许程序以0结束，但 ENDPOINTS 的具体布尔与精确有理数照实保存。负科学结果不转换成程序错误，程序错误也不转换成科学结论。

## 精确来源与身份

完整 PRODUCER_RECEIPT 为 Root 的原 JSON，保持原整数和字符串，不以 JavaScript 重新编码历史纳秒。INPUT_PLAN 固定八个当前读取文件、完整旧18成员表、原16案例资格回执、训练 profile 和600行批表SHA。H须整数exit0、完整/持久/终态与双EOF，且无timeout/cancel；outer成功、内外fit全文对象相同、600次begin/draw/form/backward/Adam/dual、34次完整评分以及14关键运行库首末一致都须满足。

新入口不重新导入或重新资格化旧 Torch 运行库，也不声称重新读取其全部703文件。当前纯标准库解释器固定为 /usr/bin/python3.14 的7477160字节原SHA，使用 -I -S -B，首末重读解释器和11个业务源。模块观察只准解释器标准库与固定业务源；不宣称158文件完整运行库认证。

原 train/cohort 的完整压缩字节都被核对，但只解码 id.npy；x/target/label 不解码。它们的真实ID顺序必须与初/末表、baseline、原producer中C512表完全一致。baseline 的 train_ids/id/metrics 三项同时和原保存哈希相等；核心再逐行核 baseline 是初始 metrics 的真实ID投影，不能以行号替代ID。

端点 archive 的闭合八成员表均检查，实际只解码 metrics/id/macs/root_moment_eta5/quality/pixel 六项。moment 与 pixel 字段逐字等于四列对应列；negative_quality 必须是保存 quality 的精确符号位翻转，包括零的符号。原 utility/route_mass 保持压缩文件来源认证，不为本任务额外解码或重算。

## 核心与资格

same_mu_saved_endpoints.py、十个测试及 ORACLES 完全复用 theory 冻结版本；没有数学改写。10例中6个正常返回与4个指定拒绝，必须所有测试名、unittest状态和注册费用完全相符。第10例的 planned_checkpoint_stop 是专门局部回归；不捕获入口的全局 deadline 当成预期成功。

实际一次核接收九份固定 little-endian bytes，枚举全512同μ顶点。输出四列支持值、raw MAC支持、保存MAC/18000列与原raw MAC精确有理归一化的差、P1078均值差，以及同权重 moment 比值。对于 r>0，使用零新增log的界
\[
(1-r)/5\leq-\log(r)/5\leq(1/r-1)/5 .
\]
这些是“已保存F64 moment的精确有理解释”所得的CE界，既不是 Torch exp 的正确舍入认证，也不是物理q+或外部域结论。最差同μ比值不是两个独立最差目标之差。

## 读取、费用与失败

保留旧read_pin的完整pin、FD/path稳定和首错收尾；新增8输入使两遍94次read/40次file attempt，返回上界18042352字节；只把read调用帽64明确改128，原20MiB返回帽不增。读每块前核剩余字节，EOF哨兵也在允许量内。

只调用旧 Reads.selected 的预预约分支；5个ZIP、17个成员、原始payload197056字节，含最大NPY头和哨兵的预约上界232093，低于独立1MiB帽。原ZIP内部编解码CPU归入整个进程，不把它称为无成本。核心Book、案例Book、NPZ读、原producer历史费用和外层文件IO分别报告；不把原2651998592 MAC重新计作新增工作。exact_cost仅为原NPY的need依赖而加载；其原一个Fraction.from_float常量初始化没有被称为核心Book或模型费用。

原kernel每次Fraction4096位、整数8192位及注册CAP不变；正常实际37534 Fraction、9202整数乘、4601比较、5647编码。外层不合并掉失败实例；10案例的697次Fraction尝试/696返回另列。实际只调用一次，任何失败不重试。

所有结果文件create-only、flush/fsync、完整字节回读，再核最终库存与全部SHA。普通输出保留TEST_OUTPUT、QUALIFICATION、ENDPOINTS、RESULT、OUTPUT_MANIFEST五件；晚期出错另存FINALIZATION_FAILED，原件不覆盖。当前输入首末或收尾失败时，已算出的endpoint可保存，但source_input_closure_passed=false且H非零。最后stdout之后仍核27秒终末门；最终实际H由Root独立收集，源内结果不能替代H终态。

输出写预约总18MiB、两遍输出读预约36MiB，与输入20MiB及NPY1MiB分别列账。RESULT中输出IO明确是写自身前快照；完整输出IO在最后stdout。原首错优先，cleanup与late_error分列；不存在删除失败文件或替换原历史结果的路径。

## 执行边界

作者仅创建不可变Git blobs并全文读回；没有H、宿主创建、Python导入/AST/案例执行、NumPy/Torch、分支或ref写入。Root审阅并物化 SOURCE_FREEZE 所列11件后，按 REQUEST.proposed 原参数单次派发。该包的实际H与实际结果目前均未知；旧训练H0只证明消费前件闭合。
