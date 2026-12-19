# 固定网格的持久化续算：源码与执行观察

本目录的 cursor、runner 和协议已先发布至 `764dce2d039e41249d0b403cb08f64d840a6a2de`，随后仅提交了一次科学请求。**当前执行结果未知**：H 返回 durable job identity 和 `launch_unknown`，首次后续状态与日志读取均超时，尚无可核对的数值结果。当前状态及证据摘要见 [PUBLICATION_AND_BLOCKER.json](PUBLICATION_AND_BLOCKER.json)。

第二次有界对账在 2026-12-18 07:55:12 UTC 结束，仅对原 job 各调用一次 status/read。两次均收到远端 helper 的 FileNotFoundError，指向原 private job directory；没有创建替代 job 或修改连接路线。自请求创建已过 722.121 秒，超过请求的 660 秒时间窗，但这不是远端执行状态，也不足以证明执行失败或未发生。此次还逐字节核对了发布提交 `93e1c9e2f34b40cc4a6044fd46f8976c2cf5f2ed` 的全部 12 份回执与说明文件，全部一致。新增观察原文与算术记录保存在 `runtime_attempt_20261218/SCIENCE_RECONCILIATION_02*`。

## 已完成的接口实现

`PrefixCursor` 封装已冻结 MUNI `FlowSampler.step`，持有当前 float32 张量、固定 25 步主网格、上下文、原始噪声身份、配置和剩余 forward 预算。构造及推进检查模型模式、张量身份、时钟和预算；保存采用新文件语义，恢复校验调用方保留的外部文件摘要，并在有界 NPZ 中核对元数据与状态。失败的 cursor 禁止重试。index 25 的空推进应不产生 forward，index 小于 25 不提供已注册终点输出。

runner 使用原保存 context/noise，按 `1+6+18` 推进同一个 25 步网格，在 index 1、7 保存后删除旧 cursor 对象，再建立新对象从文件恢复。每一步调用沿用原始模型与 sampler；冻结要求检查全部 600 个调用 trace 字段与 12 个终点数组的字节一致性。原 1/7/25 各自完成的不同网格终点，没有被用作本轮 prefix 或 STOP 标签。

| 冻结项目 | 数值 |
| --- | ---: |
| 原 seed / posterior / context 组合 | 12 |
| 每组合固定目标数 | 8 |
| 主网格步数 | 25 |
| 科学 checkpoint 数 | 36 |
| decoder batch calls | 600 |
| decoder sample calls | 4,800 |
| 原 LinearMeter 约定下的线性层 MAC | 329,357,721,600 |
| runner 时间上限 | 600 秒 |
| 外层请求 timeout | 660 秒 |
| 请求 MemoryMax / CPUQuota | 4 GiB / 100% |

这些数值是冻结验收条件，当前没有将它们登记为已测量结果。模型加载、验证、checkpoint I/O 和进程 wall/CPU 纳入记录；本轮复用已保存特征，encoder 与 CLIP forward 不重跑。运行不连接学习策略，也不测提前终止质量、崩溃恢复或四模态训练收益。

## 唯一科学请求与下一步

科学 job 为 `1a2881ad637-774e-49db`，稳定 key 为 `ndu81f0-shared-prefix-science-764dce2d-v1`，request digest 为 `101510306751efb84cbb43bdb0c1433cdac6eac1432e8cce2fc9a792fb952477`。精确请求、launcher 和原返回文本保存在 [runtime_attempt_20261218](runtime_attempt_20261218/)。原返回文本保留大整数 fingerprint，没有经过 JavaScript Number 重写。

source-only staging 的 job `1a28812579b-774e-4968` 同样曾返回未知结果；该请求没有模型执行语句，也未被重放。科学 launcher 使用不同的新目录，先核验完整归档、发布源码、原 admission、25 份依赖源码、11 件科学原文件、包版本和 checkpoint 身份，全部通过后才执行未修改的 runner。

正常运行时访问恢复后，下一步应对科学原 identity 调用 `process_status` 与 `process_read`，取得退出状态和完整结果后按原 manifest 验证。此次观察不触发反复轮询。缺少目录或读取超时不足以证明历史上没有执行。结果未知期间保持原请求、源码和输出身份，不创建替代科学 job、不更换 seed、不放宽误差或减少验收组合。

原 11 件 Natural36 科学文件、源码与权重未由本轮准备工具修改。本地工作区曾丢失；未执行的草稿重新建立后进行了新的源码冻结，该事实已写入协议。AST、源码 hash 与 Git diff 检查通过，模型数值验收仍等待上述原请求的结果。
