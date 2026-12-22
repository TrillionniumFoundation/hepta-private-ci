# HAR Table II：唯一一次精确舍入区间核验结果

## 已完成的范围

原源码 `cdec30ff781144ff2bcc17e269b413edd4e30fe492785b1860e8bb2ca5bdad30` 保持不变，仅协议状态冻结为 `FROZEN_APPROVED_ONCE`，最终协议 SHA256 为 `15cfc44c2ef4948fc05d856e324fd9041d12324d581ab84b09500bb80983af2e`。本地唯一事件 `wsp0b80-har-table-means-consistency-v1` 返回 exit 0，没有续跑或更换输入。

检查只使用已发表 Table II 的 60 个显示均值。12 个总体均值关系中 8 个区间兼容、4 个不兼容；15 个 input+output=total 关系全部区间兼容。全部负结果原样保留在 `result_once/RESULT.json`，没有导入作者代码、构造模型、计算 forward、训练、请求 LLM/provider 或读取 Hepta 数据。

## 四项不兼容均属于 Sonnet

| 指标 | 四个数据集显示均值的平均 | 由显示精度得到的保守平均区间 | 所列 Overall 的保守区间 |
|---|---:|---:|---:|
| wall，分钟 | 63.675 | [63.625, 63.725] | [61.45, 61.55] |
| input，M tokens | 17.200 | [17.195, 17.205] | [17.345, 17.355] |
| output，M tokens | 0.361 | [0.3605, 0.3615] | [0.3545, 0.3555] |
| total，M tokens | 17.560 | [17.555, 17.565] | [17.695, 17.705] |

在每个数据集均为三个已完成 run、Overall 等权汇总的前提下，这四个差异无法由显示小数位的四舍五入解释。闭区间有意放宽舍入 tie，因此“不相交”结论保守。其余区间相交只说明本检查未排除一致性，不能证明底层原记录正确。

这一结果不能区分表格录入、未声明加权或不同实际完成 run 数等原因；没有原 session/CSV 就不能替作者改值、恢复真实总体均值或推断反馈泄漏。它也不改变论文某个模型的准确率，不是权重生成或原始统计的复现。最初主文 `HAR_PRIMARY_AUDIT_ZH.md` 与 DRAFT 表示执行前时点；本文件记录其后唯一获准的表格分析。

## 原执行与证据

原 `EXECUTION_REQUEST.json` 固定命令、完整 `EXECUTION_RECEIPT.json` 保存工具返回、exit 0 与终末 output。该本地工具提供合并 output，不把它虚构成独立 stdout/stderr 两个流。工具 wall 为 0.109716181 s；源码 post-fsync CPU 为 0.0037905089999999975 s、wall 为 0.011574590997042833 s。两类计量分列，不能当 provider 成本或完整进程计费。

两份科学输出合计 8,331 B，文件和输出目录均在终末前 fsync。资源保持 CPU soft 2/hard 3 s、AS 128 MiB、NOFILE 32、每文件 64 KiB、alarm 5 s、外层 timeout 8 s；合计 128 KiB 是写后检查。终末 flush 后仍作预算门。`SAVED_OUTPUT_BYTE_CHECK.json` 独立检查最终输入 pin、START/协议绑定、27 项轴及原 exit 0，没有再次执行核验器。

Library 已知容量不足，本事件不重复尝试上传；原字保存在工作区并提交私有 Git。完整作者源码仍不再分发，仓库只保存本审计原创说明、官方源身份与本次独立 Fraction 检查。
