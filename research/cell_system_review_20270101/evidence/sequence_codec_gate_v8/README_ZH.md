# 默认 Phase A 恢复案例拆分资格

固定产品基线为 `888694faf9757320134dd456e501762b01d1dd91`，实际 Git index 基底仍为 `079a89e8b0dc18b7b3ac67614453c6badc859322`。本轮为 28 个候选路径、144 个覆盖条目；后继 ff52 的 context、native UpdateCandidates 和 publication 候选均未进入此轮源。

原单个测试在一个循环中依次构造 Observer key、Objective authority、Replay grant、runtime cancellation 四套环境。现在将原完整场景体抽为一个 helper，四种输入各由独立测试调用；原断言、两秒请求窗口、四线程及 nextest 每个测试 60 秒的配置保留。**四场景合用的旧 60 秒总预算没有保留。** 原组两次实际超时仍保存在 v7，不以拆分结果改写旧结果。

作业 `1a2d2451d47-5600-1636` 已确认 exit 0、日志完整。初始 `just fmt` 为 1.631 秒，匹配 CLI 构建为 6.207 秒，包含编译的聚焦 `just test --locked` 为 144.771 秒。四个案例均通过，无重试、跳过或失败：

| 原场景输入 | 实际测试时间 |
| --- | ---: |
| Observer key | 19.635 秒 |
| Replay grant | 19.823 秒 |
| Runtime cancellation | 19.960 秒 |
| Objective authority | 20.277 秒 |

四项测试时间合计 79.695 秒；它是各个完整 setup、调用、检查和 stop 的时间之和，不是并行总 wall time，也不是历史恢复时间。逐项名称及原 JUnit 摘要见 [ROOT_JUNIT_REVIEW.json](ROOT_JUNIT_REVIEW.json)。

当前原常量 `PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1=false`，888 与 ff52 的常量文件逐字一致。四条实际阶段轨迹都到达 `provider_completed`，再走 `phase_a_finished`；没有到达 `historical_pending_joined`。因此本轮实际覆盖真实 provider output 下 capture 拒绝、`Recovery::MissingIntent` 和 Ledger 不追加 Outcome。测试名称中的历史故障输入没有进入对应历史分支。本轮也没有改变默认开关。

实际测试源 manifest SHA256 为 `10e1cd6acb76cc4a4db1b8aa97301546c652bfa9be0e340c7a9e7cb6d5b9dc01`。JUnit 为 1,848 字节，SHA256 `719621f8d4c7fe3aa9a1018cd27e8ddc5e9547d5e905974f2707af3bf59ae6e3`；完整 stderr 为 70,768 字节，SHA256 `29d6bfb441192fe7af77e2f284b55783f3cad4df9903cd9ca773ee0a7ea8c592`。源码与 index 在测试期间未改变。原件保留在完整私有证据包。

这次聚焦资格解决了默认 Phase A 的组合测试组织问题；完整四 crate 重新组合以及真正的 retained-history 故障资格各有独立验证义务。此轮未运行 scoped fix 或最终格式化。
