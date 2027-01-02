# 032 只读任务首错保留与最终输出旁证

## 交付边界

本候选只修复 `ExplicitReadOnlySession` 的错误记录和输出观测。真实旧版在启动或首页观察先失败、关闭再次失败时，`closeAndPublish` 会把终态 `error` 覆盖为关闭错误；原输出快照也不能说明之后是否还有 Broker 输出。候选保留首错与关闭错各自的原始异常链，另存晚到输出，维持原严格终态字段和原清理判断。

本候选没有执行手机操作，没有证明 Calculator 已清理，没有恢复任务权限，也不代表 HCSN 业务或其他 App 已通过。现场旧 Calculator 失败、唯一 cleanup 失败及 ADB 断连记录保持原样。

## 精确合并

基线是真实完整 031 JAR：`product031-current-history-r1/build-r2/hepta-031-classes.jar`，8,345,783 字节，SHA-256 `0adea4181c11ad099144d8d89c34f19576ffd38dccacfb2d7f1b690067cf4ab7`。较早的完整 Java 源只用于核对受影响方法，不作为整个现有类的替代品。

`ApplyReadOnlyErrorOverlay.java` 先比较实际基线与参考源编译所得的三个受影响方法，匹配后才合并候选。结果只改动三个旧方法、新增四个诊断方法及六个诊断字段；保留两个目标类中另外 41 个旧方法以及其余 2,828 个 JAR 条目。Main 的 028 文案、029 异步读作用域、030 RPC 结束标记和 031 当前历史读取修复均保持原字节。

合包只能取以下三个类，不应以完整诊断候选 JAR 覆盖其他 032 Broker 修复：

| 条目 | 字节 | SHA-256 |
| --- | ---: | --- |
| `org/trillionnium/hepta/local/ExplicitReadOnlySession.class` | 15752 | `c67f0800253743b25e9f7d613d3bda8511104d8fd07d8dacb240e2659d0849ac` |
| `org/trillionnium/hepta/local/ExplicitReadOnlySession$Run.class` | 23846 | `9b57e80b55c2d45f9233e67ba796d28e31f2748fa3bb4174df230b65b096b99d` |
| `org/trillionnium/hepta/local/ExplicitReadOnlyErrorEvidence.class` | 5485 | `b4db171bd0db5ff1b7b68558568c78666cbfc1c116f98774efd3dbb3cb00bcc2` |

## 行为变化

1. 启动 worker 捕获首个异常时记录原异常链。后续关闭失败不会覆盖该终态首错；若没有首错，关闭错误仍作为终态错误。
2. `error-evidence.v1.json` 独立记录首错、关闭错、观测时间、原 task / generation / target / scope / boot / 原始到期时间以及当时已知状态。记录明确不提供清理证明、不授予操作权限、不延长期限、不退休 journal、不自动重试、不进行模型推理。
3. 原终态写入或后续 finalizer 失败时，`finalizer-error-evidence.v1.json` 保留原首错、关闭错及 publication 错误。原终态写失败后的不释放行为保持；诊断写入或日志失败不会替换原业务错误。
4. 输出读取线程结束后额外写入 `broker-output-final.txt` 和 `broker-output-final.v1.json`。原 `RESULT.json` 与 `broker-output.txt` 快照不重写。最终流旁证只有在 EOF 且没有截断和读取失败时标为完整，始终不把流结束等同于进程退出或资源清理。

所有文件名固定，使用原 `MobiMindPrivateFiles.writeNew` 语义；异常文本、栈、cause、suppressed 和输出有界。跨线程诊断身份仅使用已构造完成的不可变身份字段，没有把可变 `last` 响应供输出线程解释为权限。

## 实际 HOST 验证

`compile-r1/RESULT.json`：7,789 字节，SHA-256 `62c66df4ce1761be997e10f9a59baf4982a71dc5896a011090332cff96ba8305`。实际 javac 与方法合并成功。

`compile-r1/OVERLAY-PROOF.json`：1,407 字节，SHA-256 `b022178005c5ddbe6e132f3892b84baf67bbbab42120f461be107e16197afc02`。

`test-r1/HOST-REGRESSION-RESULT.json`：14,873 字节，SHA-256 `585bb399f7785a570c5a1d5c4a1f416cf3da65ab941f58750a1fb774fcd634b1`。旧生产方法复现 7 项检查通过，修复后的生产方法 79 项通过。用实际旧、新 JAR 的 worker、close、drain 三个方法执行 `-Xverify:all`；只有列明的 Android、RPC、文件等 HOST 边界使用夹具，夹具类不进入手机产物。

覆盖首错与关闭错同时失败、无首错的关闭错误、终态写入失败的 finalizer 旁证、诊断写入和日志失败不覆盖首错、晚到 EOF、流读取失败、2 MiB 截断、最终流写入失败、异常环和有界文本、固定文件名及原严格 18 字段集合。原方法的清理判断、未知状态、租约与释放语义在这些用例中保持。

此已完成的回归使用既有真实 `json-20240303.jar`，SHA-256 `3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed`。另一个 AOSP Android 16 JSON 补充检查的 r2 在夹具编译阶段失败，原因是测试 helper 未声明 Android 的 checked `JSONException`。仅测试源已修正；生产源与 donor 未改。

r3 原作业 `1a2d3e0837b-5600-311c` 的 launch 仍未知。随后原 job 查询返回远端作业目录缺失，结果文件也未能读出。交付不把它补写为成功，不换 key 重跑，不把未验证的 AOSP 测试源冒充上述 79 项通过的源。相关请求与失败状态单独保存。

## 合包与后续验证

032 合包应同时保留另一独立 Broker 未 launch custody 修复的目标类。重新封包、签名、实际 payload 核验及设备安装由根代理安排。新版本需要新产品绑定，不能复用 030/031 session 状态。

手机恢复 USB 后，先按原 Calculator task / once / generation 的独立只读观察流程确认遗留进程和显示。新诊断代码不能追溯补造旧 task 首错，也不能替代原 cleanup 的正向证明。之后的新任务才可验证真实首错旁证、晚到输出和实际清理；原失败证据继续保留。
