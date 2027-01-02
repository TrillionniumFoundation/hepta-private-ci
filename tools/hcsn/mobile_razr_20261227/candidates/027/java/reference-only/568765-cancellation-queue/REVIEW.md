# 旧 568765 取消队列原源码定位与审阅

## 结论与适用范围

从稳定原归档中找到并全文读取了真实的 `TaskCancellationQueue.java`。本目录的 `source/TaskCancellationQueue.java` 是该归档 member 的逐字节副本，保持原 8,063 B 与 SHA256。它是 **旧 568765 的历史原源码**，不是已核验的 026 源码，也不应作为当前 Android 构建的默认源输入。

当前 027 owner 候选的七个相关 engine 源码块，与该旧归档中的 engine 逐字节相同。该结果证明这些调用点的接口和源码延续；无法证明 026 APK/JAR 中的 Queue 实现身份。当前 026 Queue source/class 身份及真实 classes JAR 的原方法保持性仍开放。没有编译、运行 SDK、执行测试或操作手机。

## 原始归档与 member

| 项目 | 实际身份 |
|---|---|
| 稳定归档 | `release027/original-library-inputs/Hepta_Razr_568765_Source_Evidence_20261226.tar.xz` |
| 归档大小 | 3,122,744 B |
| 归档 SHA256 | `a1b749824cf1055ec2e52498cd3549332f7d670ef8e76c3b76b2c17ab27cbeac` |
| tar 列表 | 923 项 |
| 原 member | `source/src/org/trillionnium/hepta/local/TaskCancellationQueue.java` |
| member 类型与大小 | 普通文件，8,063 B |
| member SHA256 | `fe9b0717a548735d0e576dfad675deb9b91b41f0c17b3adfd310ed453a664c7b` |

先读取完整归档字节并核对大小/SHA，再列 member，仅定点读取相关 Java 源码。没有全量展开归档。本目录只持久保存队列原文和小型审阅记录，其余相关旧源码仍从原归档定位。

## 原队列的确定语义

- `Ticket.awaitDrain`（44–48 行）拒绝负预算；在 Ticket monitor 内读取 Work 引用，释放该锁后调用 `CountDownLatch.await(millis, MILLISECONDS)`。零毫秒是非阻塞完成检查；无 Work 时返回 true。
- `request`（81–128 行）在共享 admission monitor 内保留一次 Ticket/Work 和进程级 active slot。Ticket 的 requested 标志不被复位，也不会自动重新排队。
- 实际 `signal.run()`（107 行）在 Ticket/Work monitor 之外执行。生产队列使用独立 `newSingleThreadExecutor()`，不使用 caller-runs 策略。
- worker 的 finally（110–114 行）先标记 drained，再以同一 Work 做 CAS 清除 active，最后 countDown。取消回调尚未返回时不会先伪造 drain。
- slot busy 或明确 `RejectedExecutionException` 会将本次 Work 标为拒绝并排空，不调用取消回调。
- 其他提交 RuntimeException 记录 submissionUnknown，保留 active slot 等待真实 worker finally；不会推断已提交或未提交。
- nativeCleanupKnown 是独立的单调观察。signal 返回、worker drain 或本记录本身均不证明 native 资源已退出。

这些是该旧原源的源码结论；没有把它们写作实际 026 运行结果。

## 与当前 engine 的逐字节比较

旧 engine member 为 `source/src/org/trillionnium/hepta/local/LocalModelEngine.java`，152,203 B / `262442c3af187c800bbb89ef3422da442861caea0bbdcd034a8ef25e9dd805ed`。

对照的当前 engine 为 Git blob `89fb6735b6f8b586d5a761a50991b50694e24992`，156,180 B / `d83c70bc8e730636c1ccbee61633e08ee347b218b5fd4022f2885b5fd71408c9`。比较完整源码块，保留内部匿名类、空白和注释，以下七项全部 exact-equal：

1. `RunHandle`
2. `claimProcess`
3. `cancelActive(boolean, Runnable)`
4. `queueRetainedReconciliation`
5. `RetainedTaskReconciliation`
6. 原 child 路径的 `retainedReconciliationCurrent`
7. engine `close`

每块的原/当前行位置、字节数和 SHA256 均保存在 `AUDIT.json`。整个 engine 文件大小与 SHA 不同，未声称整个文件相同。

## 与已取得 parent Session 的比较和实际差异

旧 Session member 为 `source/src/org/trillionnium/hepta/local/GeneralAppSession.java`，213,642 B / `67ead5cf8042f24cf7cf0785c5240618b511b5490376e79c6e0af521eebdccd6`。

对照对象是 published parent Session blob `7236eaab47067780f0d64cd17dce0877753b88a3`，232,697 B / `3b808282b10a5b0750a2413bb452808671dc8a4519616b78d11b39823289ef37`。该 published 文件增加原末尾一个 LF 后，才与先前记录的 parent018 232,698 B / `b5a53def220bf041dc600169787bb28b9635bed9f1d6bc521c3c6f813445412f` 相符。两者都不冒称 frozen026 Session。

`startWorker`、Session `stop`、`require(Operation)`、`Run.modelCall`、`Run.cancelled`、`Operation.stop`、`Operation.awaitCancellationDrain`、`Operation.cancelWorkerDrained` 的所比完整块相同。

`Operation.sealCancellation` 有明确差异：parent 在原 `terminalizing=true; dispatchGate.stop();` 后增加了：

```java
dispatchGate.retireUninvokedOnOwnerThread();
```

旧 archive MainActivity 的 Stop listener 与已取得 published MainActivity 的对应 listener 也逐字节相同。完整源 pin 与比较范围留在 JSON，不据局部相同推断整个 Session/MainActivity 身份相同。

## 尚未关闭的条件

当前 026 Queue 实现的来源身份、真实 026 classes JAR、原 Run 类保持性、完整 Android 编译和手机行为资格仍须各自验证。该目录仅补充原始输入与可复核的源码关系，不替代这些条件；尤其不赋予 native cleanup、App UID/NPU、业务完成或模型采用资格。

本审阅没有修改原归档或原生产源，没有执行测试、SDK 或手机操作，也没有更新 Git 分支引用。
