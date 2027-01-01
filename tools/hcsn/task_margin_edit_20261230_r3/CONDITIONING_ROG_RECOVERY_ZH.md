# 原 ROG 条件性运行恢复归档

此前因连接断开而标为 pending 的原任务，现已按原身份取回完整结果。科学进程没有重启、重派或重新执行；本次只读取保留的 47,302 bytes stdout、核对原 RESULTS.json 并打包。

| 运行 | 原 ROG | 后来的本地交叉核验 |
| --- | --- | --- |
| execution_id | 1cd9bdb9-aaa7-41ee-bb64-94d9dbffd1b7 | c731872b-1f4b-48fb-ae12-f90c6eba6bf2 |
| 源码/计划固定提交 | e915f6d6b2dba68735120bdb46ef7637a980df3e | 同一代码，另有 6d655c59 事前说明 |
| Python | 3.14.4 | 3.12.16 |
| NumPy | 2.3.5 | 2.3.5 |
| SciPy | 1.16.3 | 1.17.0 |
| 原科学进程用时 | 0.100674 秒 | 0.327275 秒 |
| 分解次数 | 14 SVD、6 QR | 14 SVD、6 QR |
| 新 LP / 核心 / 种子 | 0 / 0 / 0 | 0 / 0 / 0 |

两份结果的输入摘要和源码 SHA256 完全相同。本次恢复归档增加的 LP、核心调用、矩阵分解均为 0。两个科学运行身份继续分开；这些短任务用时来自不同环境，不能用来宣称一般性性能优势。

## 跨环境比较

完整 representations 对象中有 981 个浮点诊断数值的低位差异，没有字符串/布尔差异，也没有整数计数、列主元索引或秩的差异。所有数字的最大相对差约 3.772e-9。最大的绝对差为 HCSN 动态子矩阵原始条件数的 23.40，而该条件数约 2.70e10，相对差约 8.66e-10。

以下关键内容逐项一致：

- 两份旧精确对偶下界的 Fraction 字符串。
- 新增 belief 列的精确对偶约束比例。
- 共同缩放后有效对偶下界的精确 Fraction 字符串。
- belief 在 TRAIN 各族的全部正确数、旧预测变化和修复/损失计数。
- belief-alone 违反 16 条固定约束的结果。
- 数值秩、镜像行数、零镜像反对称残差，以及没有新增分类字段的范围。

这里没有追加事后“通过阈值”并称其为新的资格门；完整差异清单保存在包内，作为两环境同一存储数据分析的可复核记录。此前 [CONDITIONING_RESULTS_ZH.md](CONDITIONING_RESULTS_ZH.md) 的结论继续成立：条件性病态存在，但最弱三个方向不是大更新的主要解释；新增 belief 列打破旧见证，不等于已完成受保护编辑。

## 原样产物

- [results/CONDITIONING_ROG_V1.json](results/CONDITIONING_ROG_V1.json)：取自原科学 stdout 的完整紧凑 JSON。
- [results/CONDITIONING_ROG_RECOVERY_IDENTITY.json](results/CONDITIONING_ROG_RECOVERY_IDENTITY.json)：原身份、输入/源码及字节摘要。
- [results/CONDITIONING_ROG_RECOVERED_V1.zip](results/CONDITIONING_ROG_RECOVERED_V1.zip)：原始 RESULTS.json、完整逐数差异、实际源码/计划和恢复身份。
- ZIP 为 72,533 bytes，SHA256 **19e47a5b0811b4291befb384d5b2cbfd37ea219230eb155633b9ee60ba164777**。
- 原始 RESULTS.json 为 83,583 bytes，SHA256 **a403bd5ca9ea57a30a78b4071b3c2f5157176d58afd102f63338fa6904863183**。

原 [CONDITIONING_COLLECTION_STATUS.json](results/CONDITIONING_COLLECTION_STATUS.json) 是断连期间发布的历史收集状态，保持原字节以保留过程；本文件与新的恢复身份记录取代其 pending 状态。原本地 ZIP、独立检查、八个开发失败和两次预算拒绝均未修改。

新 25 维可达性任务是另一项事前冻结工作，本次恢复没有运行其 LP，也不预示它会成功。

