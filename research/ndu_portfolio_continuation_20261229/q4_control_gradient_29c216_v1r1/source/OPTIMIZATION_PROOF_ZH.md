# Q4 v1r1：完整负例保存的等价优化与失败观测

状态：SOURCE_ONLY。作者只做源码编辑、纸面证明及标准库字节／JSON／AST／SHA／ZIP元数据检查；没有调用构图、求值、导数、变异生成或保存验算函数。新 producer、saved reader、性能观测和 root actual admission 均为 null。

## 1. 原失败是什么

父源是 MF `687da1ee13f86a1fb9ba6bdadfd80cd4eb3bba846ac6eb35309164c667492504`。其第一次实际 producer 的唯一 session 是 6172，最后原响应 chunk `2df4fe`、exit_code=1。完整 stdout 为空，完整 stderr 记录 TimeoutError、preservation_errors 为空。目录保留 101 个普通文件、87,514,966 字节；包括 13 个图、18 张值表、40 个数学文件及 MATH_INDEX，以及 N01–N05 五个完整变异。没有成功的 PROCESS、NEGATIVE_INDEX、OUTPUT_MANIFEST 或 RECEIPT。旧失败不能进入成功 reader 的来源门，不能被本修订追认。

完整失败前缀仍在 root 的 `q4_control_gradient_v1/producer_v1`。本包 `FAILED_PARENT_EVIDENCE.original.zip` 保存完整 101 件的逐字 SHA/bytes/token 索引及 27 个小原件，明确不是整个失败前缀的副本。旧全部数学和变异原件没有删除或覆盖。父完整冻结源另在 `PARENT_687D_SOURCE.original.zip`。

root 只读文件完成时间给出：MATH_INDEX 相对首 LOCAL_BEFORE 的 mtime 差为 70.295151443 秒；N01、N02、N03、N04、N05 分别为 76.087081633、85.374971001、94.934857387、108.290697723、117.254591334 秒；ERROR 为 119.930560243 秒。这些是文件系统时间差，不是 CPU 测量，也不能严格识别旧 alarm 是 SIGALRM、SIGXCPU 或 SIGXFSZ。旧 handler 共用异常文字且未保存 signum。我们据源码定位重复整对象工作，不由单个时间差宣称某一底层函数是唯一瓶颈。

## 2. 不变的目标与范围

原 physical_model、六份 Gplus／有理／独立平方核、控制、方向及四份保存数值验算代码逐字不变。FIXED_INPUTS 与 MUTATIONS 两份注册原字不变，仍是 13 参数点、每图 564 节点、18 张完整值表、40 个数学文件、16 个完整非 no-op 负例。Gplus、随机 post_fee、Reset 来源、固定外部 μ、共享参数总 JVP 与 q/ψ 反向的数学目标完全沿用父源。

新运行仍从原固定输入构造完整数学结果；它不会把失败前缀当新成功 producer 输入。正例生成、保存 reader 的数学验算调用和各原接受／HOLD 门未删减。改动限于负例对象的保存与重建方式、运行阶段观测以及新的任务身份。

## 3. 路径复制与整树复制等价

设 B 是严格 JSON 树，r 是固定的非空已有路径，x 是替换子树。旧实现先复制整棵 B，再在 r 处赋值。新 producer 的 copy_path 只复制 r 沿途的字典／列表，在最后一层赋 x，其他子树只读共享。对路径长度归纳：长度 1 时两个结果仅 r[0] 子树变为 x；长度大于 1 时两者其他第一层分支都等于 B，只需对所选分支使用归纳假设。因此两个结果作为 JSON 值完全相等，且 B 未改变。

独立 reader 的 rebuild_path 采取另一顺序：先检查整条路径并保留父容器栈，再从最后一层向上创建浅副本。这同样由反向归纳得到 B[r←x]。两实现没有互相导入或调用。

复制路径并不允许后续更改被共享的旧子树。已全文审阅的 q4_read_graph、q4_read_control、q4_read_directions、q4_read_exact、verify_gplus、asr_support 和 asr_exact 只读取输入对象。其 append/update／下标赋值都作用于本次新建的预计表、累积器、检查列表或输出；没有对传入的 B、changed 或其子树原地修改。变异用到的 donor 子树仍单独复制；新源码不向缓存暴露可变写入接口。该只读条件是此优化的明确前提，不是对任意 Python verifier 的泛化结论。

## 4. 缓存不代替原件复核

producer 保留最多两条 (完整原字, parsed tree) 缓存。每一次 base 或 donor 使用，仍执行原 read_file 的完整读取、文件帽、单链接普通文件、前后 token、实际 EOF 和完整 SHA 验证；随后另要求本次原字与缓存原字逐字相等。只有这个门通过，才复用已经解析的树。原件有任何一字变化，缓存不能掩盖它。

reader 同样最多缓存两条原件，且每次使用仍调用原 load_raw：工作截止、原目录／注册名、完整 read_file、pin、token 继续执行。解码仅在同一原字的首次需求执行。缓存淘汰只释放对象，不删原件，不退款预算。

固定 16 例有 16 次 base 访问和 6 次 donor 访问。其顺序只涉及 P00.GRAPH、P00.OWN、Q1.OPTIMAL、Q4.MOMENT、Q4.REVERSE 五个不同文件。两条 LRU 容量足以使这五个 wire 各解析一次；额外的固定 graph／own 数值上下文继续独立保留。这里减少的是重复 JSON 解析和复制，不减少 22 次 base／donor 的完整原字读取。此结构计数不是实测耗时或内存保证。

## 5. 完整 canonical JSON，没有摘要变异

canonical 编码约定仍是父 encoded：键排序、紧凑分隔符、ensure_ascii、禁止 NaN，完整对象末尾单个 LF。producer 对 B[r←x] 只作一次完整编码，仍要求其完整原字与 base_raw 不等。complete_record 按顶层键的同一排序逐项拼接，其中 mutated 槽插入这个已经 canonical 的完整 JSON 值，去掉的只是其顶层末尾 LF。

JSON 对象的序列化规则按键串与每个值的序列化拼接，因此结果逐字等于旧 encoded({schema,registration,base_file,base_pin,donor,mutated})。没有省略任何 mutated 子树、字段或整数位。

reader 不调用这个拼接器。它独立重建完整 expected 字典，再用标准完整 canonical 编码，要求实际 Nxx 的每一字节等于该编码。相较父版本的 parsed(record) 与 expected 的完整类型比较，这一门还固定 canonical 原字；非 canonical 的等义 JSON 也会拒绝。原 producer 本来就只生成 canonical JSON，故合法父输出的表示没有改变。

每个负例仍写出并 fsync/readback 整个 Nxx.json，仍在 NEGATIVE_INDEX 保存完整 pin。16 个原件没有变成 patch-only、digest-only 或摘要。

## 6. Wire 解码与路径替换可交换

R.unpack 逐树遍历，唯一改变容器形状的是把恰含 `q` 一键的有理标记变为 Fraction。固定 MUTATIONS 的全部路径都停在某个完整标记、区间、子数组或普通字段处，不穿入 q 标记内部；作者仅用旧已保存原字作 JSON 容器／索引元数据核对，未执行任何数值变异或验算。

对这种路径，记 D 为原 R.unpack，则

    D(B[r←x]) = D(B)[r←D(x)].

证明仍对路径长度归纳。沿途都是普通字典或列表，D 保持其索引结构；到目标槽时 D 只作用于整块 x。若路径穿入会折叠的 q 标记，此恒等式不成立，新 rebuild_path 明确拒绝这种路径。

因此独立 reader 可在已完整解码的 base 上做第二次独立的路径重建，只解码替换子树，而不用每次重新遍历全部 unchanged 有理值。原数值 verifier 收到的 changed 与旧完整解码结果在严格类型和值上相同。producer 的 full-object 非 no-op 门继续保留；reader 由独立 prior≠replacement、路径存在、正确替换且其余分支不变，推出完整对象非 no-op。此推导没有依赖错误结果被拒绝才倒推变异有效。

## 7. 独立拒绝门与错误码范围

16 例仍各自调用原 RG.verify、RC.table、RD.verify_moment 或 RD.verify_reverse；所有被调用数值函数逐字不变。只有这些 verifier 抛出的 asr_exact.Rejected 才计为数学拒绝。其他异常、来源不符、重建错误或意外通过都失败。完整 code/path 逐例保存。

本实现没有预登记每例允许的 code/path 集合；不能声称程序已把返回码与预期关系名称逐一匹配。root 最终仍须核这些原码与本次变异是否对应。作者没有在本地执行任何负例以挑选更容易通过的输入。

## 8. 失败观测不改变期限

新 namespace 是 ndu-four-coordinate-control-gradient-local-29c21622-v1r1。Clock、不可延长 close_state 与所有资源帽沿用父修正版。work_phase 仅记 initialization/input/math/negative/Nxx/saved-origin/saved-math/saved-negative/Nxx/saved-final-revalidation/close 等阶段。

工作信号先调用原 begin_close 安装硬退出并 arm，再尽力保存实际 callback signum、观测 monotonic_ns 和当时阶段。first_work_alarm 指最先保全的这类 callback 记录；不能由它反推旧运行的信号，也不宣称信号处理被强制中断时必能写出该字段。协作 work() 自行发现过期时可能没有 signal callback，字段保持 null。

失败仍先保全 ERROR，然后在同一已 arm close 下尽力取得 monotonic/process CPU 纳秒及 rusage。CPU 秒用原 binary64 的 hex 字符串保存，Linux ru_maxrss 的单位明确为 KiB；JSON 数学层仍不引入浮点。诊断采样失败只写 unavailable，不阻止 ERROR／FAILURE 的普通保全尝试。FAILURE_PROCESS 还记写本记录之前的不可退款预留 names/bytes、成功 names/bytes 和最后完整 artifact。其自身写入也照常收费，不能借诊断扩大输出帽。

所有 work120／close60／absolute180、CPU90/120、AS768MiB、FSIZE40MiB、单件32MiB、总512MiB、256文件名、NOFILE64、one CPU、nice15 及外部210秒 timeout 均不变。新代码没有 sleep、额外工作循环、自动重试或自动扩大帽。诊断是 best effort；硬关闭仍可能只留下更早 fsync 原件和外部日志。

## 9. 来源与下一次实际验收

新 source MF、root review 和 producer/reader 输出必须使用独立 v1r1 身份。旧 687d 的失败证据只作为历史来源；原成功门仍要求新 producer 的 COMPLETE/exit0/全日志/全部原件，之后才能填入 fresh reader review。新 normal 的 cmd 初始为 null，root 先填实际 argv，再用 shlex.join 生成固定 timeout/tee shell；不能把带引号占位命令当字符串替换模板。

下一次 root 实际若完成，建议独立作以下原字关系：全部 40 个数学文件与旧失败前缀同名原件逐字比较；N01–N05 与旧完整变异逐字比较；N06–N16 由新独立 reader 的完整重建和原 verifier 核验。前两项是额外等价性检查，不能替代整个 fresh reader。旧失败源本身始终保持 FAILED。

本冻结只证明代码改动的结构等价性并保留可反驳的原件合同；不预填时间改善、内存改善、16 例实际拒绝或新结果通过。若本版仍触帽，保留失败并报告实际阶段与观测，不缩减科学范围。
