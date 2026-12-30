# DS 工作超时与失败保全期限：原件诊断和最小控制后继

## 1. 结论和范围

这次失败暴露了可由原源码和原失败链同时确认的生命周期缺陷：工作信号先安装了关闭期硬退出计时器，但内层 `Store` 仍使用已经到期的工作 deadline。它直到最外层 `ds_run.main` 的 `finally` 才改用关闭 deadline。因此，内层逐层展开时，本来应允许的失败对象、完整 ledger、释放记录和失败前缀保存，都可能立即被旧工作期限拒绝。

本包修复这一控制接线，保留原工作/关闭/CPU/内存/文件预算、请求与返回 ACK、逐字读回、完整 typed 校验、来源校验和非退款预留规则。**不是已完成的新 DS 实验，不是原失败的重分类，也不是性能瓶颈结论。** 所有新实际为 `null`。原 `bfd3251a…` 包和原 job 不修改、不重放。

交付包含四份完整替换控制文件、一个新的共同期限模块、精确补丁、完整读本和一个可独立执行的十二例虚拟时钟诊断及不同路径的保存检查器。完整科学后继尚未组装；不得直接把本包的 manifest 当作完整 DS source manifest，或把旧 reader 的来源门放宽到这个包。

## 2. 原始证据逐项区分

所有下列原封套都在 `provenance/originals/` 保留完整字节，完整原路径、大小、SHA256 在 `READSET.json`。

| 原件 | 能确定的事实 | 不能由它推出的结论 |
|---|---|---|
| `producer__STATUS17.original.json` | 原 job `1a2c6f4dd2e-49c7-222f6` 终态 failed，exit 124，日志 complete/durable | 不是数学成功；单靠 124 不能区分内部墙钟硬关闭与 CPU 硬关闭 |
| `producer__LOGS05.original.json` | 最终 stdout/stderr 都为空且传输完整 | 空日志不等于没有已写文件，也不等于完整输出归档存在 |
| `terminal_observation__FAILED_PREFIX.original.json` | 工作超时异常及随后多层 `Absolute raw-gain retention deadline` 保存错误 | 被中断的 `seal(array.tobytes)` 栈不是总体耗时剖析 |
| `terminal_observation__ROOT_FAILURE_OBSERVATION.json` | 根保留了失败及缺失完整交付的观察 | 不能替代逐文件 semantic admission |
| `terminal_observation__STDOUT_READONLY.original.json` 和完整只读请求/终态 | entries 目录 26052 个普通文件，stat 累计 38654074 B；最新可解析 `026046.json`，seq 26046，phase `ds_current_r1_generate`，label `active.candidate.2.return`；原 PID 不存在 | 26052 不是有效完整 capture 数；38.65 MB 不是整个 retained graph、展开字节或归档大小；最新一个 JSON 可解析不是整套 retained source/typed 资格 |

只读观察 job `1a2c808e12e-49c7-256ca` 已结束；本包没有发起任何 H 操作。完整科学 RESULT、RETENTION_CLOSE、PROCESS、RECEIPT、ARCHIVE_REPORT 未形成这一事实按原观察保留。已完成的进程日志传输与未完成的科学输出是两个层次。

原失败前缀 5707 B，SHA256 `da662fe82de4606c65d394725eaa5ad50bcdb14a49be8e27295ca13da3a73aa4`。原 source manifest 150030 B，SHA256 `bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758`。

## 3. 源码因果链

原 `ds_run.py` 的 work signal 回调调用 `closing(now)`，安装不可捕获的 `os._exit(124)` 关闭 handler，然后抛出工作超时异常。原 `Store(... absolute_math_deadline=entry+WORK)` 保存的独立字段并没有同步变化。

`ds_generate`、`ds_endpoint`、`ds_experiment` 随异常展开时保留原 ledger、失败对象和已创建上下文。原 `Store.snapshot/blob/_write/readback` 的 `gate()` 却仍检查 `time.monotonic() >= self.deadline`。外层 `finally` 最后才执行 `store.deadline=end`。原失败前缀的 successive notes 恰好出现 forward prefix、retention、complete primitive ledger、failure capture、owned context cleanup 和 row closure 都受到旧 deadline 拒绝。

这是保全生命周期的确定缺陷，而不是删除完整保存工作的理由。更早的读取、解码或模型计算可能本来就很慢；本次有限原件不足以给出占比，也不能断言修复后四小时一定足以完成科学图。

## 4. 最小修订

新 namespace 为 `ndu-fixed-w-dynamic-preservation-29c21622-v1`。原布局与原预算值不变。完整替换见 `BFD325_CONTROL_EXACT.patch` 与 `CONTROL_DELTA.json`。

1. `ds_lifetime.Lifetime` 是由 `ds_run` 与 `Store` 共享的唯一时钟状态。工作模式只有一次不可逆转换到 preservation。首个关闭时刻为 `min(entry+16200, first_close+1800)`，以后只重装同一绝对 end，不能刷新延长。
2. 工作 signal 和合作式工作期限检查，先发布共同 preservation 状态并安装硬关闭，再抛出 `WorkExpired`。内层异常展开立即看到同一关闭 end，无须等外层 finally。
3. `Store.gate()` 保持工作准入语义；新增 `preservation_gate()` 只准许在同一关闭预算内写、读回、完整校验已有材料和失败对象。原 `set_phase`、`Capture.gate`、native `before_compute` 不被改成保全门。
4. 原 H2 的 `.request`、Recorder 的 `:request`、NativeClient 的两个 request envelope 在完整保存前及返回 ACK 前都经过工作门。请求慢写跨过工作期限时，原字可能已耐久，但不给新数值调用的 ACK。预留不退款。
5. 原 `.return`、`.failure`、`:failed_prefix`、host-only release 和失败原件保存走 preservation。这里不授予新的 native `QUIT` 数学命令；原故障终止用原 `abort()`/owned process kill。释放 Python context 及保存其原件，与新科学 dispatch 分开。
6. 普通异常在最外层格式化 traceback/保存之前也先进入同一关闭期。`CLOSING_CONTROL.json` 若有时间完成，只说明外层已开始关闭和当前预算，不声称 full readback 或 scientific success。

`ds_lifetime` 适用本进程主线程、原 Python 信号回调和原同步调用序列；它不是任意多线程权限隔离器。新增直调科学入口必须显式调用工作门，不能依赖命名约定替代代码审阅。工作 signal 抛出的异常、原嵌套 except 的重新抛出、原请求→ACK→实际调用顺序，是本包的确切适用条件。

## 5. 保持的完整性与资源

不修改 `ds_experiment`、`ds_generate`、`ds_endpoint`、数值 forward、law、hard codec、费用、策略、目标、native 算子和 505 依赖。四个替换文件中，`ds_resources` 只换 KEY，`ds_storage_contract` 只换该 KEY 的绝对路径；其余限制逐 AST 字面值核同。

原工作 14400 s、关闭 1800 s、总 16200 s、外部 normal 16500 s；CPU soft/hard 15300/16200 s；AS 8 GiB，normal 10 GiB；单 CPU、nice 15；evidence 48 GiB、raw 44 GiB、900000 文件、262144 entries 和全部单图帽不变。新增一个关闭 marker 使用原 metadata 额度，不增加预算。

原 graph typed validation、CAS 全字节读回、源前后、file/dir fsync、readback、archive CRC/SHA/EOF、完整归档来源和成功门全部保留。`Store.raw` 与关闭循环新增合作式 preservation 检查，并不删除任何原 reader 比较。完整关闭仍可能超时，届时只保证已完成 fsync 的前缀和外部进程日志；不能保证完整 INDEX/PROCESS/归档/receipt。

原非退款规则在数据写出前预留文件名、文件数和字节数，异常不撤销。新工作门拒绝已经耐久的 request ACK 时，同样不退款，也不把该请求计成成功科学调用。

## 6. 为什么不把这次修复称为性能优化

`provenance/audit/` 保留原 pack-barrier 审计。按原逐文件写实现，若逻辑文件总数 F，文件及父目录各至少一次 fsync，基础计数为 2F；capture 通常有 entry 和 comparison，故仅这两项至少四次 fsync，另加 blobs 等。写屏障数量来自源码计数，**不是本次实测延迟**。

设 N 为完整 capture 数、B 为新增 blob 数、X 为其他逻辑写，则 F=B+2N+X 是说明结构的计数，不允许把目录 stat 文件数代入 N。全 close 会遍历保存的 graph、dense 和 stencil；多个 entry 可能重复引用/读取同一 CAS。48 GiB unique storage 上限不是累计 decode/read I/O 上限，也不是 1800 s 完成保证。

固定 ledger 成功最多 5376 行；原 call 先 append 再拒绝，因此失败可多一行 5377，对 64 行分页最多 85 页加 header。codec 12288 的失败前缀最多 12289 行，即 193 页加 header。无论关闭是否够时，这些完整页不应被削成摘要来宣称完整保存。本包不引入 packing、丢页、缓存跳验或修改账本。

## 7. 可立即审阅、但尚未执行的有限诊断

`diagnostic/control_scenarios.py` 只调用新的纯时钟对象，固定 12 例、34 事件、7 个保全标签。虚拟时钟用实际原 14400/1800/16200 数值，不等待数小时。合成 stub 计数不调用任何模型、native、codec、target、solver 或原 DS 保存器。

`diagnostic/check_control.py` 不导入 Lifetime 或 producer；它按独立整数分段转移关系核全部保存事件、时钟、第一次 reason、每次 alarm end、请求跨期拒绝和 stub 次数。原 fixture 序列从 AST 字面值转为 source-pinned `CASE_SPEC.json`，不是运行函数取得。两条路径的结果只验证控制代数，不冒称真实信号调度、文件系统耐久或原大图已通过。

`controls/RUN_DIAGNOSTIC.py` 提供独立 produce/check 两个进程入口，30 s work、最多 15 s close、45 s absolute、H normal 60 s；CPU 30/40 s、AS 128 MiB、normal 256 MiB、一个 CPU、nice 15；输出 create-only，逐文件 fsync→父目录 fsync→整字节 EOF/hash，完整 ZIP 和 receipt。模式 check 只读先前保存 RESULT，不重新执行 producer。默认 input/root review 未准入，actual 全空。

未执行的 OS/Store 故障注入见 `FAULT_INJECTION_PLAN_ZH.md`。其必要性独立保留，不能用虚拟时钟的 PASS 替代信号/真实 retained I/O 的实测资格。

## 8. 后续真实接入仍需什么

先由根独立读完整控制补丁和诊断源。若需要真实诊断，根提供新 source install 身份和 source review，只执行小诊断的新 key；旧 DS 原 job 不重放。

若以后组装完整 DS 后继：必须从完整 bfd325 父 source inventory 逐字装配，仅应用本补丁及新 Lifetime；生成新的完整 MF/source ZIP、binding/root review/normal/reader 来源门，独立核全部数学依赖未改及新 metadata 字段。必须以实际环境和已有失败材料判断是否值得启动，而不是因本包修了时钟就自动批准再跑四小时。

## 9. 读集和自审范围

原 13 份指定/必要 DS 控制全文、全部列明失败/只读封套和两份 pack-barrier 正文已经全文阅读。support 完整原字均保存：`h2_calls`/`modal_recording`/`gc_capture` 的完整调用与 ACK 部分、NativeClient 的 worker-start/_command/abort/close、`am_step.release`、Row.close 与 RetainedView/IO 的相关读取段用于本次定位；不把未审余段或完整同包数学称为新增 peer 准入。

仅使用本地 metadata、字节复制、AST 和源比较。没有调用任何候选、时钟 fixture、独立 checker、项目 helper、H、Git 或科学函数。完整读本40件、416941 B；本包报告和控制由本代理编写，未来独立同行及 root admission 仍待。
