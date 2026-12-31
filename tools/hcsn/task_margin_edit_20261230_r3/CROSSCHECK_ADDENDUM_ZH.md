# ROG 断连后的本地交叉核验说明

原诊断源码及范围已先冻结于 e915f6d6b2dba68735120bdb46ef7637a980df3e。原 ROG 进程的启动已获确认，随后 runtime tunnel 断开，结果尚未收集。该进程没有被重新派发或取消；原任务身份继续保留，不能把未收集视作失败或成功。

本地 executor 恢复后，进行一次单独标识的“断连后的本地交叉核验”。此项说明先于该次计算发布：

- conditioning.py 与 CONDITIONING_PLAN_ZH.md 保持原字节与原 SHA256。
- 使用已归档的 R2 ZIP、原两个探针 RESULTS.json 与实际 FIELDS.npz，先核对全部原摘要。
- 固定 TRAIN 矩阵、修复行、完整对偶、RMS 度量、诊断阈值及唯一 belief 列均不更改。
- 没有新 LP、神经核心调用、Bayes 观察器重放、分类字段或种子。
- 环境为本地 Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0；实际版本由程序记录。原 ROG 是另一执行环境，不能合并成同一运行。
- 赋予新的 execution_id，provider 明确标为 local CPU post-disconnection cross-check，保存完整输出和原始源摘要。
- 单个本地进程限时 60 秒。若不能完成则保留新的失败信息，不因失败改变诊断设计。

这是已冻结存储数据分析的可复核执行，不是第二轮新任务面板。以后若收回原 ROG 结果，应按其自己的身份另行归档比较；本地结果不能冒充它。原两个 LP 的成功执行、预算拒绝、F32 构造性结果及八个开发失败均不变。

