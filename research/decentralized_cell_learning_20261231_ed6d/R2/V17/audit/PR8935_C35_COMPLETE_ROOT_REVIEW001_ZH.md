# c35 完整集成候选：根代理关键接缝审阅 001

固定主干 c35d156a427628d229815809c625285c86841741；PR 8935 原 head 22940bfe6ee9ab914c33a94c11805de6321b708e。被审完整候选 handoff Git 8ba2b266c8054d6ba1c5367ad5ebc3a0e9c0a57b。本文是源码审阅，未执行 Rust 编译或测试。

## 实际读取

已全文读取 SEMANTIC_SEAMS.patch 的 1365 行，intelligence_invocation_budget.rs 全文，intelligence_product_runner.rs 的 prepare_with_run_fence 完整函数，State 的当前调用和最终 admission 接缝，intuition_policy_admission.rs 前 190 行、intuition_policy_serving.rs 前 280 行。此前独立读取 native 组件 8 个完整源/测试、原 HIA capture 状态机 1006 行及 wrapper 78 行，见 native root review。此范围不是 64 个文件的全量语义证明。

## 必须修复：重复方法

candidate/source/codex-rs/hepta-agentd/src/intuition_policy_admission.rs 在同一 impl CanonicalIntuitionAdmissionV2 内有两个同名同签名 ready()。第一个明确匹配 Ready、Abstained、SlowPath；第二个使用 Ready 与通配分支。该重复定义会造成 Rust E0592，候选001不能被称为可编译。

修复要求：保留主干原有第一处，删除合入的第二处重复定义；生成候选002及精确差异，保留候选001原件和这次缺陷记录。不得据此宣称其他集成文件没有编译错误；继续正常依赖解析及要求的实际构建门。

## 已核对的接缝

- optional selected Cells 通过原 build_invocation_from_published 后的第二个 blocking phase 装载，携带同一个 AgentdInvocationBudgetV1/OwnedSemaphorePermit；constrain 只缩短由原 started 计算的截止时间，不重新开始时钟。超时等待结束不提前释放仍被 worker 持有的 permit。
- Legacy、CurrentMemory、CurrentMemoryContext 三种 owner 输入均保留。selected Cells 与 current Memory 在入口及实际 neural port 同时出现时明确拒绝；不能悄悄换掉 current owner、Prompt/NDU 或借用约束。
- 有效 intuition request 在真实 intuition stage 成功形成 receipt 后才保存，State 使用 worker 返回的 Option，而非提前复制旧 request。生产服务没有实际成功评分输入时拒绝；开发兼容路径依旧按原 profile 处理。
- Ready 路径继续核对最终 snapshot、Memory/Prompt/NDU observation，保留原 envelope、原 deadline 和 policy receipt 的失败前缀。新增 Cell 日志属于 advisory owner 事实，不是任务采用或经济结算。
- native 历史包装器显式调用 delegate 的 PublishedObjective/V2 入口，拒绝不兼容 current owner 后再准备历史 Cell。外部调用不在 preparation mutex 下执行；既有一次尝试及 UNKNOWN 语义保留。
- native capture 增加保留的 source/objective/handoff 字节费用，以相同 HIA opaque extents 比较完整保留字节，同时进行 typed 元数据及分段边界比较。取走后是否空用 HIA Statistics 实际 record 数校验，不能把固定容量数组长度当 live records。
- Native002 测试持有者 SettledJournal 的字段顺序使 journal 在 TempDir 前销毁；本轮差异全文可见。1 MiB 原始输出仍走实际 durable settle，序列化后可超过通用 1 MiB frame，保留原大帧回归意图。

## 下一步资格

候选002需要普通 Cargo 依赖解析和项目要求的 Bazel 锁生成，agentd、worker-host、intelligence、neuron、plasticity 默认门，以及 Linux x86_64 的 worker-host hia-native 门。旧 48 源 566 passed、旧 57/59 源资格都不能转授本次 c35 合并。格式化后任何实质源码变化须单独辨明；不得删除失败或解除 --locked 来制造通过。

