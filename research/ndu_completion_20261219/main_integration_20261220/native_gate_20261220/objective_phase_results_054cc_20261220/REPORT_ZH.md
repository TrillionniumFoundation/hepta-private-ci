# 固定 054cc 的 objective 插桩诊断

本次单次诊断实际运行 2 项，**0 PASS、2 TIMEOUT，333 skipped**。两例分别耗时 60.488 秒、60.355 秒，nextest 总结为 122.540 秒；原 nextest、原 just 与 native 作业退出码均为 100。完整流将观察范围缩小到了多次真实 fixture 初始化与存储打开过程，尚未确定内部具体根因，也没有消除原超时。

## 固定源码和实际执行

基线为 `054cc78a4c32295b627f464f465b5c44ebefd54d`，tree 为 `f060280a92bba94f7b4be2ef5ddb76e6cba2e198`。在独立 checkout 应用执行前已发布的四文件 overlay，18,144 字节，SHA256 `965f82c0cf016afa2dbc74cf04349ecf0fde4a08a0530306683fc2dca95b47f4`。必要 scoped fmt 成功后，四个完整后像仍与冻结清单一致，随后才调用测试。

插桩清单和前后核对见 [INSTRUMENTED_SOURCE_MANIFEST.json](INSTRUMENTED_SOURCE_MANIFEST.json) 与 [PHASE_RESULT.json](PHASE_RESULT.json)。作业结束时，插桩 494 项输入、原始未插桩 493 项输入、Cargo.lock、helper、observer 和仓库 launcher 均保持各自绑定身份。原始 checkout 在本次诊断过程中没有变更。

实际只选择 `objective_input_capture_bounds_before_clone_and_preserves_durable_replay` 与 `objective_input_replay_keeps_real_provenance_and_current_explicit_permission` 两个完整名称，详见 preflight。保持原 just/launcher/observer、capture、单线程、零重试和原 60 秒名义 watchdog，仅增加已预先批准的 `--success-output final`。没有改输入、fixture 数量、断言或 drop 顺序。

编译器报告用时 12 分 04 秒；含编译的原 just 调用耗时 863.376365 秒。122.540 秒的 nextest 总结属于其中的测试执行阶段，不与前者累加；fmt、clone 和源码核对不计作测试通过。

## 原始标记与时间边界

完整 stderr 中有 **124 个实际标记**：PID `549084` 和 `551211` 各 62 个。独立解析得到 58 个有 begin/end 的区间，以及 8 个仅观察到 begin 的区间。完整事件、原始行号和配对见 [PHASE_MARKERS.json](PHASE_MARKERS.json)。结果计数只采用最终 summary 之前的两项实际行，不重复计算末尾的 TIMEOUT 回顾。

`total_us` 分别属于对应函数、对应 PID 的单调时钟起点，不能跨 PID 相减。`phase_us` 是经过时间，包含调度和等待，不等于 CPU 时间。fixture.total、iteration 和其子阶段互相嵌套，不能重复相加。也不能用外层 nextest 用时直接补齐缺少 end 的内部区间。

日志增加了时钟读取、格式化、stderr 锁和输出开销，可能改变调度。所有时间属于本次插桩执行，不能替代未插桩源码的未观测耗时。

## 实际初始化阶段

下表来自真实 end 标记，单位为秒；后两列已包含在 fixture 总时长中。

| 用例与 fixture | fixture.total | evidence.open | cognitive.open |
|---|---:|---:|---:|
| capture bounds：main | 24.655121 | 6.615825 | 15.635170 |
| capture bounds：fault_generation | 22.609667 | 9.215067 | 9.021320 |
| replay provenance：withdraw_grant | 36.433015 | 14.087898 | 14.624021 |

首例 main 的前两次请求分别为 0.097818 秒与 0.104379 秒；fault_generation 的故障请求为 0.159187 秒，server.join 为 0.000159 秒。这几个实际闭合区间短于该次运行的初始化区间，不覆盖后来未完成的 fixture 或全部请求路径。

首例在自身函数总时间 48.286792 秒开始 fault_agent iteration；49.814201 秒出现其 `fixture.evidence.open begin`，之后未见该阶段 end，最终 TIMEOUT 60.488 秒。

第二例 withdraw_grant iteration 在自身函数总时间 49.971543 秒结束，耗时 49.971420 秒。其中另一次 `replay.receiver_store.open` 为 9.577504 秒，objective_start 请求为 0.528206 秒。之后开始 withdraw_memory iteration，54.809152 秒进入其 `fixture.evidence.open`，未见 end，最终 TIMEOUT 60.355 秒。

两例各有 4 个未闭合的嵌套区间：test_body、最后一个 iteration、fixture.total 和 evidence.open，不能解释成 8 个独立故障。缺少 end 只说明终止前未观测到正常离开，不能单独证明死锁、某条 SQL 未返回、fsync 是瓶颈，或操作从未发生。

## 下一步与未证结论

本次证据支持继续分解初始化、evidence/cognitive 打开与迁移路径的成本，核对反复执行的数据库工作。具体 SQL 往返、同步落盘、调度和其他资源因素仍需各自证据；本报告不将超时归因为环境。

后续 evidence schema 批量读取候选属于另一个固定源码和验证阶段。本诊断不证明该候选已经运行、有效或解决超时。原 331 的两项未插桩超时、054cc 的两项容量超时和 signed 失败继续保留各自范围。插桩结果也不能当成未插桩源码的通过证据。

## 完整原件和公开表示

完整 stdout 为 15,512 字节，SHA256 `1eabef9cbf0569e53053d80acf106b855bdea8cf035f13b37e9f60eccebc752d`；完整 stderr 为 107,999 字节，SHA256 `9e34ac0a07933710d7a9c5b4b36d1af7204dffa5e0d61263dea6412ea079eeaf`。stderr 和 92,465 字节的插桩清单分别以固定 version 分两块读取，逐块及完整 SHA 均一致。native 终态确认输出完整、持久，无截断、自动重试或外层 timeout；用例自身确实发生 watchdog TIMEOUT。

公开日志保留全部行和空白，只替换私有宿主路径、传输地址/别名、邮箱形态字符串与 launch nonce，再无损 gzip。公开 exit/witness 是派生表示；witness 中的 exit SHA 仍指完整私有原件，不认证公开替换后的字节。身份详见 `ARTIFACT_IDENTITIES.json`。helper 二进制 SHA 是宿主观测值，没有冒充下载后重算。中途 SSH/读取 deadline 错误仅记为回收错误，没有重新提交执行。

旧 7fc 编译期 254 的根因仍未确定，本次诊断不能追溯解释它。
