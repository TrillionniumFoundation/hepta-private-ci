# 容量 TIMEOUT 的最小阶段诊断

**状态：patch-only；未应用主工作树，未编译、未执行测试或远端任务。** 后续 base 固定为 `59395d7289d05f54dd4830a0a5c2d1843af79cd3`，tree `ebb3f3afdb65f217a43c0dbf047c202583f60734`。两个目标文件已与初始准备基线 17949 和原 054cc 核对逐字节相同；overlay 内容不变。原 60.009 s / 60.019 s TIMEOUT 保留，根因仍未知。

[补丁](reservation_metrics_phase_timing.patch)、[完整前后身份](SOURCE_MANIFEST.json)和[静态检查](STATIC_CHECKS.json)共同冻结本次范围。只在两个既有测试函数中插入阶段日志和诊断计数，所有原行按原顺序保留，生产源不变。

## 不变的工作量与执行方式

原循环、输入、64 MiB 上限、receipt 预留、所有 assert / panic、sync_all / sync_data、锁和原 drop 顺序保持。没有新线程、任务、sleep、timeout、signal/panic handler 或新测试断言。保持原 just / launcher / observer 链、capture、60 秒名义 watchdog（30 秒 period、terminate-after 2）、threads 1、retries 0。不缩减数据、不降低 durability、不延长期限、不重试。

后续执行仅选择两个完整名称：

```text
just --set python '<PYTHON> <UNCHANGED_OBSERVER>' test
  -p codex-hepta-infer-core -p codex-hepta-infer-worker-host
  -E 'test(=durable_control::neuron::tests::pending_receipt_budget_is_protected_from_other_appends_and_released_by_result) | test(=neuron_microbatch::tests::full_metrics_wal_rejects_batch_before_backend)'
  --success-output final --test-threads 1 --retries 0
```

`--success-output final` 仅使成功用例的捕获日志在结束时可见；没有 `--no-capture`。此输出设置与协议一起提交 root / HIA 审阅。执行须使用独立 59395 checkout，应用固定 overlay 后核对两个完整 after SHA；若必要格式化改变身份，应重新审阅、冻结，不能静默沿用清单。具体 helper、完整源清单、observer、argv/env 由唯一 remote owner 执行前绑定；本协议不自行认证旧 helper 可复用。

## 阶段与计数

两函数分别使用本地 Instant 和本地 stderr 日志 closure，writeln! 错误被忽略。新增 I/O 只有日志，没有为进度新增文件读取或 sync。

| 用例 | 标记 |
| --- | --- |
| core | fill begin/end；每成功 Begin 128 项 progress；growth_rejection；observation；growth_append；reopen；test_body end |
| host | fill_256 begin/end，每成功 128 个完整组 progress；fill_single begin/end；first_digest；reopen；rejection；final_digest；test_body end |

core 的 created_pending 是成功 Begin 累积数，receipt 完成后不递减；实时未决预留看 pending_receipt_bytes，journal_bytes 是 owner 计数。host 的 sequence 保持原含义，full_groups 只计成功 256-event 组。first_digest 包含原 drop(metrics)、metadata 与整文件摘要；final_digest 包含原 drop(worker) 和原最后两项断言。reopen 包含原重新打开工作，core 还包括此前原 drop(control)。

elapsed_us 在日志写入前取值，表示从函数起点的单调经过时间；阶段差值不是 CPU 时间，不应重复加总。日志锁、格式化和写入有观察开销，可能改变调度。固定循环/容量与 128 的间隔保证进度日志有限，但当前没有实际日志量或耗时。

core 标记参数中的 `pending_receipt_bytes()` 还会只读遍历当前 records，额外计数扫描也属于观察开销；它不新增文件读取或同步落盘，但不能把全部标记成本只归于时钟和 stderr。

## 静态审查和结论限制

已核对两文件只有指定函数改变、原行和 assertion/panic 顺序保留。对 17949 前像执行的非变更 `git apply --check --whitespace=error` 已通过；当前选定 59395 的两个 Git blob 与该前像完全相同。两主工作树文件未改变。没有 rustfmt、编译或测试结果。

日志不会捕获或改写原 panic。watchdog/SIGKILL 不保证输出 end；缺少标记不能证明操作未发生。test_body end 在原自动析构及进程终态之前，不能作为 PASS。后续保留完整日志、真实用例数、原始返回码和前后身份；准备错误与用例结果分别记录。

最后一个阶段只能缩小范围，不能独立证明 fsync、复制、重放、死锁或环境是根因。插桩 PASS 不重分类原 054cc TIMEOUT，也不等于未插桩新源码通过。root / HIA 审阅且预先 Git 发布后，由 repo_audit 在既有原 054cc 工作完成后独立执行一次；本文件不启动任务。
