# 三角归因 outer：独立源码与保存接口审阅

结论：**ADMIT_CONDITIONAL_SOURCE_ONLY**。在固定 J-priority、同一两输入和同一规范费用定义内，所读源码未见必须修复的算术符号、实际 normal ABI、保存返回或收尾阻断。没有运行 `analyse`、builder、admit、安装器、reader、区间核或任何科学调用；这不是本 outer 的 actual PASS。

审阅对象是 MF `f02829671e469950e297eacb14a3b633a6dc381ec0951fa13f0913e30cc7e877`。逐字全文读 attribution_admission.py 263行、run_attribution.py 294行、interval_split.py 192行、BUILD_REQUEST.py 106行、source外安装器92行，及协议、资源、解释文稿、两模板。完整文件 pin、父包闭包与 AST-only 结果见 READSET_AND_STATIC.json。

## 1. 数学定义与三个符号

原 ce498 中 interval_split.py 的8,955字节完全继承，未换核或放宽 MAX_BYTES / MAX_BITS。五列只取 `J_raw,H_T,H_I,H_A,H_V`，不误把 J_normalized 作为旧冻结 J。实际词差 Δ64 从原 TRIAL 的 before/after 16进制词精确解析；d 从原 PROJECT 的已保存精确词点积读取，并核原 saved difference。十进制浮点显示只保留为文本，不作为分析数值。

设 v0=V(s0,q0)、vh=V(s1,q0)、v1=V(s1,q1)：

- A=v1−vh，是相同 trial 控制下 hard 表变化。
- B=(vh−v0)−d，是固定 baseline hard 表的有限步变化减去保存点积。
- C=Δ64−(v1−v0)，是两定义差距之差。

按有向区间端点 `a−b=[a.lo−b.hi,a.hi−b.lo]` 与端点加法，三个根区间给出 A、B、C 的包含；A+B+C=Δ64−d 的代数方向正确。重复使用 v0/vh/v1 会使包络变宽，不能把 telescoping 检查当成输入包含有效性的独立证明。core 对这一点和原 proof 的依赖没有掩盖。

F64 的符号、正规/次正规指数处理正确；Q192 端点 canonical signed-hex、次序及位数有门。所有参与运算的量是有界 dyadic Fraction，分母2幂检查与2,048位总上界相容。五列合计80个显式 Fraction 加减的计数对应代码，不是重算三个角各288027运算。没有重新 exp/log/cubic、求导或目标评分。

文稿没有把 B 自动命名为纯曲率，也没有把 C 自动命名为纯 IEEE 舍入误差。归因中的 vh 只是保存表反事实，不声称部署可实现；未由区间大小预填主因、泛化、改进或采纳结论。

## 2. 同源与实际接口

parent_closure 核原 ce498 MF7,100字节、完整原ZIP和全部成员CRC/EOF/SHA，再将 core 原成员与本地 core 原字比较；固定 PROJECT 19,195字节和 TRIAL8,548字节也绑定到原 ce498 MF。core 再要求固定 c555 两阶段 source、stage/passed、一份 candidate W，以及三个角的相同 input SHA / all_original_source_bindings。

每角完整8原件必需：request、START、STATUS、LOGS、receipt、process、138行index、最后 result。normal 核原 ce498入口/参数/共同输入SHA、host/cwd/资源，START 的真实 `job.id`、实际 launch字段，成功且完整耐久终态，offset0到EOF的两流字节及无截断/错误。只允许已观察到的 CPU placement 完整原脚本与唯一首行 JSON；余下 stdout 必须逐字等于 receipt，stderr 为空。没有任意日志过滤。

三份最终137.original的 pin 必须等于各 index 最后一行；index 的 sequence/file/count/总字节也对 PROCESS。三个 job与output必须各异。六项 ROOT_REVIEW 默认 false，builder不自动给 true；actual review 同时钉本 source、binding 原字、三组 job/archive/normal/result pins 与1–4份完整 root 归档审阅原件。

本短 outer 没有重新遍历三个大数学ZIP，也没有逐138记录重新证明全部运算。完整 source-before/after、三大档和 literal 来源是根需完成并绑定的显式信任边界。审阅文件的存在/flag不自行构成该事实；未满足时不能启动归因。此边界在 HANDOFF/协议/返回中均明确，没有以 metadata 或本 peer 代替。

另对现成本地三角小原件只作字段/长度/hash关系核对：真实 wrapper 参数、START job、PROCESS/index/末 result 的字段形状与源码相容。没有调用 normal/admit，不把这些观察写成三个完整 archive 或本 outer 的独立 actual 通过。

## 3. 保全与有限资源

`Budget` 在 main 第一项初始化：工作30秒，到期先设 `closing=True` 并武装 `min(entry+45,now+15)` 的硬 `_exit(124)`，然后才抛 WorkExpired。finally 的重复close不延长，同一计时器覆盖源码/输入后像、ZIP与最终stdout，正常结束 flush 后直接_exit。这里 entry是 Budget 的 main 起点；模块导入先于此，完整 normal 外限另为60秒。CPU15/20、AS256MiB、normal512MiB/1CPU保持。

最多31引用：三角24＋共同3＋root审阅最多4，逐类caps合计2,896KiB；binding/review和固定两阶段原件加入后仍在4MiB输入cap。source2MiB、run8MiB、STORED ZIP12MiB、32MiB free门相符。写入开始即占总预算，partial不返还额度；完整 inputs ZIP 文件/目录fsync并回读之后才导入并调用 analyse。

源码与输入读前后 token/whole SHA校验；source后像再核同一完整闭包。每个文件create-only，fd和父目录同步；最终ZIP覆盖输出目录实际全集，包括未完成写入prefix，并完整读回。FILE_INDEX仅列成功耐久ACK而非伪称包含partial；receipt在最终ZIP外。任何 error/secondary、无result pin或无archive均不能PASS。CPU/墙时/存储硬终止只承诺此前durable prefix，不承诺最终receipt。

## 4. 准入范围

允许根继续审阅并按固定输入进行一次新的精确有理归因。没有替代三个角的来源审查，没有修改旧三臂 HOLD/HOLD/ACCEPT 或外部采纳，也没有提前执行任何算术资格。未来 actual 槽保持null。
