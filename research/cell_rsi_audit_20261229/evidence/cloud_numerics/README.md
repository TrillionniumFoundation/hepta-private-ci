# Colab CPU 数值回归：原始输出与公开生命周期摘要

**本轮实际运行 39 项测试，全部通过，0 failures、0 errors、0 skips。** 这是一次源身份固定、有限时长的 CPU 回归；不宣称 HIA native profile 的重新资格验证、长期自主改进或 RSI 已完成。

| 项目 | 实际观察 |
|---|---|
| Provider / account alias | Colab / tomas |
| Request ID | `cell-rsi-0cac303a-20261229-v1` |
| Adapter job | `33d980fa-4fdd-447c-b237-56a04a64951e` |
| 资源 | CPU，provider actual accelerator 为 `NONE` |
| 既有 profile | `public-ml-600s-work1g-art32m-v1` |
| 本任务 wall bound | 300 秒 |
| Unittest 时间 | 8.306 秒 |
| 包含预检的脚本时间 | 12.347 秒 |
| 实际执行时间 | 2026-12-29 21:52:07.564 至 21:52:19.911（America/New_York） |
| Python | 3.13.18 |
| NumPy / SciPy | 2.4.6 / 1.16.3 |
| Torch | 2.14.1+cpu，实际 CPU tensor、单线程 |
| 最终状态 | `COLLECTED`；owned runtime 的 `release.phase=released` |
| Run / release submit attempts | 各 1 次 |

## 实际执行范围

| 测试模块 | 数量 |
|---|---:|
| `tools.parameter_field.test_observable_readout` | 10 |
| `tools.parameter_field.test_mergeable_readout` | 12 |
| `tools.hcsn.direct_stem_20261227.test_program` | 4 |
| `tools.hcsn.direct_stem_20261227.test_qualification` | 9 |
| `tools.hcsn.direct_stem_20261227.test_long_duration` | 4 |

其中实际执行了当前模型源码载入、旧源码 checkpoint 拒绝、物理 checkpoint round-trip、独立 RK4 对照、protected-head 候选保存与精确安装/回滚、矩阵指数独立对照、一阶/二阶导数和 long-interval gradcheck / gradgradcheck。Torch import 是强制预检，跳过测试、数量不足或 expected failure 均不能满足本次通过条件。

81 个冻结源码文件共 753,852 bytes，封包时、云端执行前和执行后逐文件 SHA 校验一致。本证据绑定 [source_manifest.json](source_manifest.json) 中的准确文件集合，**不把一次 81 文件测试写成整个仓库某一 commit 的完整资格验证**。本目录不复制这 81 份源码，也不发布内嵌源码 archive 的 standalone payload。

## 原始测试输出

以下四个文件保持云端收集字节不变，已与 provider artifact manifest 的字节数和 SHA 校验：

| 文件 | bytes | SHA-256 |
|---|---:|---|
| [result.json](result.json) | 27,235 | `3ffbed84069db6446d908eebe83b4f8251dcc3458f8b5678249fbe0721a7cf86` |
| [test_log.txt](test_log.txt) | 6,656 | `94a656689f735a88a60b6040f5ccbc9b34c0995289289fd52326ed86c0cefd14` |
| [stdout.log](stdout.log) | 668 | `73ae40e9f34eeb2ea4d5c6eeeab5816615ebd2ae4ae60813faab783731a3440d` |
| [stderr.log](stderr.log) | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

`result.json` 同时保留完整测试日志、逐项状态、运行版本、源哈希、预检和末尾源校验结果。

## 计划、执行、收集与释放

[lifecycle_summary.json](lifecycle_summary.json) 用字段白名单保留计划、实际运行、产物收集、资源释放、原请求 ID、源摘要、时间顺序和各阶段提交次数。原始 plan、execute、collect、router receipt 与 transfer receipt 保留在本地，其准确文件名、字节数和 SHA 位于摘要的 `local_original_receipts`。

原始回执带有账户身份摘要、内部 endpoint、kernel/session 身份和主机路径等非必要字段，公开版本予以省略。白名单摘要不是原始回执字节；不能拿摘要文件的 SHA 替代其引用的原始回执 SHA。公开的测试输出未被重新格式化或删改。

[initial_plan_refusal.json](initial_plan_refusal.json) 保留首次 qiqian plan 的 `NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY` 和随后同请求 ID inspect 的 `REQUEST_NOT_FOUND`。该次 probe 在锁检查处拒绝，未完成身份认证观察，不能将初始默认 `authenticated=false` 误解为认证失败。在确认没有本请求任务记录后，主任务明确授权选择 tomas；之后保持同一冻结意图和账户绑定直至释放。没有删除锁或干预其他任务运行时。

[publication_manifest.json](publication_manifest.json) 记录公开文件的哈希、原字节保留范围和发布前检查。检查包括结构化字段白名单，以及 credential header、凭据字段、已知凭据前缀、JWT、私钥和签名 URL 模式；匹配数为 0。这是实际执行的检查范围，不是对任意秘密检测的普遍保证。

新源码、新机制或新参数实验必须另建冻结意图和请求 ID。本次已完成请求不能替代后续 joint readiness/lowpass 或 HIA refinement 的新证据。HIA 执行边界见 [RUNTIME_HIA_AUDIT.md](../../RUNTIME_HIA_AUDIT.md)。
