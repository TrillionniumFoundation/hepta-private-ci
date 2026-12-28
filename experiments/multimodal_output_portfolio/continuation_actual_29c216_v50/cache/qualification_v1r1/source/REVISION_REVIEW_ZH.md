# 缓存资格 V1R1：计时观察器的最小修订

## 结论与实际边界

本包可供根进行源码审阅、独立安装与固定资格执行。作者只做源码阅读、原件 JSON/ZIP/哈希与 AST 检查，未运行计时夹具、缓存、解码器、资格函数、模型、数学实验或 H。新实际结果仍为 null。

旧资格 job `1a2bed58dd5-49c7-daa7` 实际 exit 1。原完整 normal、PROCESS 和 RECEIPT 显示 `read_timer_stop` 报 `ValueError('Complete read-call timing stack')`，最终为 `RuntimeError('Complete readback observations unavailable: ...')`。PROCESS 的 work 为 19.161874320998322 s，receipt 总时长 27.365814381017117 s；work_expired=false，closing_errors=[]。它是观察器失败，不能改称缓存资格通过、速度收益或模型失败。

本次作者读取的是根保存的完整小原件封套及其原 text；没有读取旧资格的完整 90-member 实际归档，也不据小原件补称全档或具体 readback 序号已经独立验收。旧源 `c253753a315b92204e5a0f43001f3b547fd343e26d79c07bb0bd903bbddca0c2`、源码 ZIP、HANDOFF 与失败五原件均逐字保留于 `revision/`。

## CQ-T01：事件包装对象不是稳定调用身份

原 `cq_saved.ReadCallTimer.event` 在 c_call 保存 arg，只有 c_return/c_exception 的 arg 与栈顶对象满足 `is` 才弹栈。实际冻结环境记录为 CPython 3.12.3。

官方 CPython v3.12.3 `Python/legacy_tracing.c` 中，`sys_profile_call_or_return` 遇到 method descriptor 时，每次事件都经 `tp_descr_get` 创建 bound-method 包装，传给 profile callback 后释放；同一个分发器分别注册到 C_CALL、C_RETURN 和 C_EXCEPTION。因此临时包装对象的 `is` 不是这些事件的配对合同。原计时器保留 c_call 包装，下一次新包装无法与它同一，留下未弹出的栈。这个源码机制与实际完整栈失败吻合；作者没有把该公开源码版本误称为实际定制 Python 二进制的全源码证明，也没有重跑复现实验。

主要参考：[CPython v3.12.3 legacy_tracing.c](https://github.com/python/cpython/blob/v3.12.3/Python/legacy_tracing.c)，尤其 `call_profile_func`、`sys_profile_call_or_return` 与 `_PyEval_SetProfile`；[Python 3.12 sys.setprofile](https://docs.python.org/3.12/library/sys.html#sys.setprofile)。公开文档定义 arg 为 C 函数对象，没有要求两个事件携带同一个临时 bound-method 包装。

修订以强引用保留的调用 frame、receiver 身份和精确 name/module 组成稳定身份，按 LIFO 配对。不会调用任意对象的用户自定义相等函数。原 read/readall/readinto/read1 过滤、posix/os/_io 限定与 /proc 排除保持。c_exception 也必须完整配对；每一个完成事件计数，只有最外层区间累计时长，避免嵌套时长重复加总。

未匹配或错序的事件锁存首个观察错误，后续不能恢复为 PASS。stop 还要求原 callback 未被替换、entered==completed、栈为空。新增 entered、exception、wrapper-rebinding、open-count 仅为原事件诊断；不把重绑定数量强设为正，也不利用它选择数据或模式。clock 仍用原 perf_counter_ns/process_time_ns，未把 wall−CPU 当磁盘等待。

## CQ-T02：负例不能掩盖观察失败

逐条复核 fault ABI 时还发现原 `cq_suite.call` 的两个观察失败分支：若已有原 ValueError/TimeoutError，它只加 note 后重新抛原错误。`faults()` 恰好按原错误类型/消息接纳预期拒绝，所以“正确数据拒绝 + 计时/采样失败”或“正确数据拒绝 + OBSERVATION 保存失败”可能被当成合格负例。

新分支保留原错误、原 traceback、原 note 与 OBSERVATION 的内容格式，但观察失败作为独立 RuntimeError 抛出，并用原错误作 cause。faults 仍仅捕获 ValueError/TimeoutError，因此它不能吞掉这个观察失败。正常成功、原预期负例且观察完整的路径不变；原 cache/readback 的错误类型与五个预期消息不改。这是资格观察层修正，不修改缓存算法或增加试验。

## 一次完成的同类 ABI 静读

| 范围 | 实际核对的关系 | 修订 |
|---|---|---|
| 六次性能读取 | original/cold/warm 各两次，原 full-CAS 审计与 readback 分时、每次 open 审计与 typed report 全字比较 | 顺序、调用及门原字不变 |
| 计时退出 | C 返回、C 异常、零读的过期负例、stop 前 callback 仍在、完整 LIFO | 仅稳定身份与完整性诊断 |
| 整图别名 | `cq_words` 双向对象映射、准确类型、顺序、F64 原字、array shape/layout/readonly；旧和新 GraphView 的原 materialize | 原字不变 |
| bytes/dense | 每 slot 新 bytes；同一引用共享；不同 dense instance 新 tuple；`(a,a,b)` 控制保持 | 原字不变 |
| 本地池命中 | fresh view 的第一个真实 array/bytes 节点连续两次读取，校核原 pool words 和同一次实例命中 | 原字不变 |
| compressed_flip | `hl_io.read` 原 compressed 全 SHA 先拒绝，不能被 memo 绕开 | 原字不变 |
| zlib_eof | 仅私有副本截断并换 mutant compressed pin，`RetainedView.raw` 必须核 zlib EOF/raw SHA | 原字不变 |
| entry_flip | `gh_io.read_file` 全 entry 原字身份拒绝 | 原字不变 |
| midpass_change | 原完整 CAS 审计后私有改字，最终 registry/file-token bracket 拒绝 | 原字不变 |
| deadline | 原 Store.gate 的过去 deadline 拒绝，failed latch、三 memo 清空、active/ready 关闭 | 原字不变 |
| 负例观察 | 原拒绝不得吞掉计时、采样或观察原件保存错误 | 独立 RuntimeError；原错误保留为 cause |
| 绝对关闭 | 原 work alarm 先武装同一 close deadline，hard expiry 与最终退出均直接 `_exit` | 原字不变 |

上述为源码/字段审阅，不是已运行的 alias、fault、时序或性能资格。`cq_suite` 除 `call` 的两个观察失败传播分支外全部原字一致；`cq_saved` 除 ReadCallTimer 外全部原字一致。四件缓存实现与其十一件支持源、额外两件 lane identity 参考源均不改。

## 身份、准备与预算

独立远端根：`/home/qian-qi/HeptaRuntimeTasks/ndu-full94-cache-qualification-29c21622-v1r1`。prepare/fixed 两个 key 均加 r1，旧输出目录不写入。

`load_corpus` 和 `MAKE_QUALIFY_REQUEST` 的 source-identical 门保留。根必须在新根运行同一个固定 closed-lane metadata preparation，然后用它的真实 receipt SHA 生成唯一新资格请求；旧 prepare 不改身份，不用于伪造新 receipt。新准备只消费同一原 lane、同一预声明前 128 条筛选和 ≤3 图，不生成模型或编码目标。

固定矩阵仍是 6 性能 pass + 5×(warm,reject) = 16 readback_all，另一个完整 CAS 语义会话。准备 120+30=150 s，资格 240+60=300 s，normal 分别 180/360 s；CPU 90/120 与 210/240 s、AS 512 MiB/1 GiB、128 MiB evidence、136 MiB ZIP、4096 文件、所有 corpus/cache caps 均原值。源与历史附件增加少量元数据，但仍受原 8 MiB/128-member source 安装门。

六次耗时依然只是固定小语料上的观测：两次/模式、OS page cache 不复位、无统计收益结论。新 qualifier 成功也不代表整个 FULL94 已完成或变快，不改变后续原独立 full saved-reader。

## 交接

根先审 SOURCE_MANIFEST、SOURCE_ONLY_READBACK、完整差分与本报告；再按 delivery 的 NORMAL_INSTALL_REQUEST 和 NORMAL_PREPARE_REQUEST 一次执行。准备真实成功后调用原字 MAKE_QUALIFY_REQUEST 序列化新资格请求。任何非零、未知或资料不齐均保留原失败；本包不自动重试、不自动增加预算、不提前填写新实际 PASS。
