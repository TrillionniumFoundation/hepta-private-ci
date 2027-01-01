# Gaussian 原生接入：实际源码与分层验证

本次将 24 个正式源码/夹具文件放入活动树，接入 packed Gaussian 完整状态的 Rust codec、单入口 HIA、显式 native feature、构建与链接验证。保留原 Phase 接入、并发 Cell 类型、当前依赖锁和 PR8940 的构建错误传播修复。

| 原资格范围 | 实际结果 | 原始报告 |
| --- | --- | --- |
| 固定 3b7267c6 加 24 源 | 578 执行、578 通过；另 1 原夹具项跳过 | [R4](COMBINATION_R4_RESULT_ZH.md) |
| 固定 ead9ea96 加 24 源 | 604 执行、604 通过；另 1 原夹具项跳过 | [当前组合](CURRENT_EAD9_RESULT_ZH.md) |
| ff52f085 上游构建修复加 getter 文档 | 4 指定用例执行、4 通过；其余未选中 | [后续范围](FF52_FOLLOWUP_RESULT_ZH.md) |

三项是不同源码范围的实际运行，计数不相加成一个全仓通过总数。最终 24 文件中 22 件与 604 门逐字相同，2 件是完整保留上游错误传播与解释 offset128 的文档。最终实际源码胶囊 SHA256 为 `fb12bda4c876b8dbef4b4e85256b3e78f5c7428292506d464b489a6b8e8b2404`；[逐文件清单](PUBLIC_FF52_FINAL_SOURCE_MANIFEST.json)可对照活动源码。

主审已读取新增 Rust codec、原生调用、ELF 准入、allocator 构建 helper、完整父文件差异与测试。68,108 字节 HIA 图复用此前已审阅并实际执行的相同 SHA。三份完整原 ZIP 的 CRC、每个 payload 的字节/SHA、实际源码胶囊与 JUnit 由主审另行只读核对；这些核对没有重新执行模型或测试。

## 实现与当前边界

`GaussianPairwiseFrameV1` 保留 17,584 字节完整帧和 2,178 个 F64 质量，不把状态压成小 Q24 信号。输入捕获绑定完整前帧摘要；返回核对模型、generation、sequence、历史与原前帧身份。`execute_local_native` 记录本次实际本地调用成本，确定性重放另计成本。

原生特性 `gaussian-pairwise-native` 明确 opt-in，allocator profile 当前仅支持 Linux x86-64 GNU。独立 `libc-calloc-free-v1` profile 检查七节 ELF、唯一模块入口及限定 calloc/free 重定位，旧六节 profile 保持原合同。HIA 图由原编译器直接产生机器码；这条 profile 仍使用 GNU 工具作符号/归档/链接后处理，不能声称整条发布工具链已全部 HIA 自举。

正式 HIA 构建已完成 191 模块、2 平台组件和三代固定点。后续 Rust 组合按相同源绑定与 383 产物摘要复用该构建，没有重复编译。当前 604 门观察到 Gaussian 68 次成功返回与 4 种正常输入拒绝；ff52 后续门另有 3 次 Gaussian 成功调用，包含一次独立重放。正常拒绝与重放都不证明 OOM 恢复。

offset128 的 `evidence_bits` 是最近一次观察的条件概率因子，seed 为 1；累计证据需要外部沿同一真实帧链累乘。offset136 是最近一次消耗观察前的预测；T64 后仍保留耗尽拒绝。代码文档明确该区别。

calloc 返回 NULL 后仍可能触发 trap，正在补独立进程恢复。此处格式解析和本地数值执行均不提供业务 owner、checkpoint 当前态或采用许可。下一阶段要接回原 Agentd/Cell owner，并保持原 deadline、真实成本、UNKNOWN 对账和冷启动撤销前沿。旧失败、E64 私密整包夹具缺项与告警均按原身份保留。
