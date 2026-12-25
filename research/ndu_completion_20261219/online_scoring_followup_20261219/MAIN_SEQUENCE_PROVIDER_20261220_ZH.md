# 主线跟进：实际 SequenceReader provider 的进展与 NDU 接口

## 固定快照与阅读范围

本次从 GitHub 读取主线固定快照 **2ac92f4bc93dca813b7954177371a08df951ebb1**。相对前次核对的 e793edc221216de8916d17c0db8ed7bd7458cb2d，前进 3 个提交，修改 9 个文件，新增 1,414 行、删除 0 行，其中 7 个文件新增。比较结果、每个 Git blob 身份、实际读取状态与观察时间保留在 [MAIN_SEQUENCE_PROVIDER_20261220.json](MAIN_SEQUENCE_PROVIDER_20261220.json)。

完整读取了三份新增实现和四份测试源码，并检查 lib.rs 导出与 BUILD.bazel 数据依赖。本次是源码跟进，没有在这个主线快照重新运行 Rust 测试。另一个候选封存实现的真实测试基于 aa7 研究基线，不能算作此主线快照的测试通过证据。

## 实际新增的能力

| 对象 | 源码中的具体行为 | 对 NDU 系统的作用 |
|---|---|---|
| LoadedSequenceHeadV1 | 从 host 已打开的普通文件读取最多 64 KiB 的实际字节；核对独立选定摘要；解析同一份字节并建立不可变数值 head | 将选择的参数原件与实际计算对象绑定，避免以后重读可变路径 |
| SequenceReaderRuntimeV1 | Linux 上读取实际 /proc/self/exe，核对 host 选择的程序摘要；绑定相关源码、平台和标量 Q24 执行 profile | 区分源码身份、实际程序身份与运行 profile；其他平台明确不支持 |
| SequenceReaderProviderV1 | 持有不可变序列、head、runtime 和工作量配置；将完整值、mask、坐标、过期时间及参数绑定到计划 | 允许 Neuron 消费有身份和期限的序列特征，而不只接收一个未绑定的分数 |
| run_authorized | 从持有材料重建 V2 plan，进入既有 inference.control、FinalUse 与 worker 路径 | 保留既有 owner、授权及耐久回读语义 |
| 数值 backend | 调用真实 evaluate_sequence_heads_v3，返回一个 score_q24，并读取进程 RSS 与局部耗时 | 有真实数值核调用；资源字段仍必须按其实际测量范围解释 |

provider 保留 V1 wire 最多 512 个 Q24 值的限制；超出就拒绝，没有为了适应大序列而静默池化、截断或扩宽协议。attention pairs 的配置上限为 2,000,000，同时对本次实际活动行数检查预算。过期材料可以重建历史计划，但新的物理计算前要读取真实时钟核对过期时间。

head 文件摘要、语义参数摘要、程序摘要、源指纹、模型 manifest 和 source binding 各自有不同含义。runtime 的 device profile 是软件/目标平台身份，不是唯一物理 CPU 身份或远程硬件证明。内容完整性也不替代来源准入、Cell/Circuit lease 或执行授权。

## 测试源码实际覆盖什么

新增集成用例定义了完整的 host artifact loader → provider → 既有 FinalUse worker → 两份真实 WAL 的路径。两个两行 Q24 特征 fixture 的预期分数为 10,485,760 与 5,592,405。测试源码还检查加载后的路径变化不影响不可变对象、冷重开后计划一致、耐久回执一致、重复运行进入只读协调路径，以及 scope/NDU 变化不能复用原选择。

这些是有实质行为断言的测试定义。本次没有取得这 3 个新提交在当前执行环境的测试终态，因此不将“源码含测试”表述为“本轮已全部通过”。测试签发者和 lease 上下文是 verifier fixture，也不能解释为已部署的真实 Cell/Circuit 准入。

实际资源记录的范围同样明确：RSS 是一次进程级采样；scratch bytes 是核中四个每行 Vec 的逻辑 payload；二者都不是模型独占显存、分配器总开销或峰值内存。同步 provider 没有内部等待队列，queue age 为零表达这一实现事实，不代表端到端请求没有排队。

## 距离全模态 output portfolio 还差什么

这次变化推进了“真实序列数值特征进入受控 Neuron 计算”的接口。它没有生成 encoder 特征，代码明确是 no-encoder、no-gpu、score-only。现有序列输入仍需由有来源、权限、版本和归一化契约的实际 encoder 提供。

一个 scalar Reader score 也尚未成为经独立验证的联合输出效用。要用于 NDU 的 continuation value，仍需绑定任务、当前候选、联合模态状态、预算、时间和实际生成转移，并标定预测误差。文本、声音、图像和视频只是输入类型标签时，不能推出已经训练了这些模态的生成能力。

本次 9 文件增量没有修改普通 CLI 或 Agentd 启动入口，没有新增多模态 decoder 或全局 NDU 参数更新。研究分支上的生成接口与主线 provider 是两条需要明确整合的路径。

候选封存补丁依然按 aa7 研究基线实现和测试。若后续整合到 main，需统一 feature、capture 与 local candidate completion 的 journal 预留规则，并接上真正使用的原生 source record；不能将旧研究版 durable append 辅助函数直接覆盖主线的新逻辑。

## 复核入口

- [固定主线提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2ac92f4bc93dca813b7954177371a08df951ebb1)
- [相对上次快照的差异](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/e793edc221216de8916d17c0db8ed7bd7458cb2d...2ac92f4bc93dca813b7954177371a08df951ebb1)
- [provider 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ac92f4bc93dca813b7954177371a08df951ebb1/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs)
- [真实参数加载器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ac92f4bc93dca813b7954177371a08df951ebb1/codex-rs/hepta-infer-worker-host/src/sequence_reader_artifact_v1.rs)
- [数值路径与耐久恢复测试定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ac92f4bc93dca813b7954177371a08df951ebb1/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_integration_tests.rs)
