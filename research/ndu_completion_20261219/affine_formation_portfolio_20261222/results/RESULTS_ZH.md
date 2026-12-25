# Affine NDU 偏好形成：有限资格实际结果

固定科学源码先发布于 `d66676eb5f533825e0225a8fcf4ea39f3bf45d77`，执行封套先发布于 `6f78c5cc65cdf082d7be2ae9149b9a808f8bdf85`，随后唯一一次资格实际完成。外部H终态 succeeded、exit 0、输出完整且持久并已确认；内层真实 Popen.wait 为0，Owner最终 ECHILD、无遗留观察。没有优化或训练更新。[实际退出投影](ACTUAL_EXECUTION.json)

## 完整记录与误差

- 876项中心差分比较全部通过：822个参数/输入/u0坐标比较，加54个物理状态方向比较。
- 3个固定输入，每例覆盖131个参数、5维输入和u0；步长固定为1e-5与3e-6。固定门为3e-6 + 3e-4×幅值，未按结果修改。
- 已保存差分的最大绝对误差为 **5.0265834285642924e-11**。这是固定有限案例的实际误差，不能推广为任意输入的导数误差上界。
- 3个结构检查案例及3个旧β=0退化面对照完成。完整日志2193行，其中2192条有passed字段且全部true，最后一行是科学终态。
- 1761次forward尝试全部完成，9次reverse全部完成，实际body步骤5283；初末参数JSON及NPZ分别逐字节相同。
- 科学26个payload、外层34个payload及两份manifest均完整回收。35文件归档全成员SHA及gzip CRC已核，原目录未修改。

[DIFFERENCE_SUMMARY.json](DIFFERENCE_SUMMARY.json)保留各kind/步长的最大误差和完整最差记录；[COORDINATE_SUMMARY.csv](COORDINATE_SUMMARY.csv)含全部78个case×步长×参数组。[18行状态摘要](STATE_DIRECTION_SUMMARY_18.json)按case×步长×field分组，每行3个cell比较；[27行状态摘要](STATE_CELL_SUMMARY_27.json)按case×cell×field分组，每行2个步长比较。两表都是同一54条状态方向检查的不同汇总，不是新增45个检查。

[CHECKS.jsonl.gz](CHECKS.jsonl.gz)解压后严格等于原1,487,754字节，包含全部差分及结构/退化面对照记录；未筛除任何梯度符号或记录。[RESULT.json](RESULT.json)和[EXECUTION_RESULT.json](EXECUTION_RESULT.json)保持原始结果字节。

## 内部效用与固定外部质量

以下仅是固定资格参数下的三个观察，未训练，也不是相对基线的改善结论。完整各路线费用、内部及外部回报在原RESULT中。

| case | u0 | 内部J | 固定0.5外部G | 同费用外部回报 |
|---|---:|---:|---:|---:|
| 0 | 0.25 | 0.684040748241086 | 0.9752136668370313 | 0.6847184846152721 |
| 1 | -0.35 | 0.6856452271327429 | 0.9751798286797848 | 0.6846977347214702 |
| 2 | 0 | 0.6847294552800303 | 0.975227384580585 | 0.684732783936873 |

## 数学与实现范围

本次131参数实现是在旧107参数上增加3×8形成权重。actor仍仅直接读取6维特征，不能称为对全部偏好状态完备的策略或全局最优。共同任务时钟T=2；joint在第一段commit后显式吸收，seq包含u1对下一物理输入的反馈。完整VJP包含形成费用、ν1经after特征和u1的链、物理反馈、共享初始状态及u0。

关闭形成时，非零u0仍按既定动态衰减。只有同时关闭形成、u0=0、δ=0，才是已检查的旧β=0、固定0.5偏好退化面；不能将任意关闭ν的情形称为旧目标。boundary/active/refractory的方向检查只覆盖冻结方向，不能扩成全部分布状态或归一化约束的证明。

科学main计时20.53091187705286秒，包括门禁导入和资格，不含进程启动/顶层标准库导入；外层至RESULT计时20.848806136054918秒。两者重叠，不能相加，也不是推理延迟或实际硬件费用。HCSN内部dt=0.025、外层声明任务时钟及实测wall分别保留。模型费用是声明效用率。

Python3.14.4、NumPy2.3.5、SciPy1.16.3、mpmath1.3.0及解释器/三个包入口字节已实际观察并由科学门复核。这不声称整个安装或ABI已得到证明。此前元数据脚本语法失败、上游拷贝末尾换行修正及执行收据字段映射均保留，发生在本次科学运行前；未因此重跑科学。

资格证明的是固定有限前向/反向与差分一致性，不是连续SDE/HJB一般解、真实模态质量、参数训练提升或生产完整费用账本。后继真实模型/学习、全状态策略和生产接线仍需各自证据。固定源码及冻结位于本项目的[source](../source/)、[qualification](../qualification/)、[execution](../execution/)；精确版本见上述两提交和结果内source_publication字段。

## HIA选择器独立状态：unknown

另一路三动作整数价值选择器原source/objective/cost-policy artifact已按原key恢复completed。两批360/360的原序720例及固定字节已核；**尚未取得批0 workload数据操作的确认终态**：原返回job `1a2a158bdfb-d253-1009c`，同key恢复为 `HIA_OPERATION_UNKNOWN`，原host的status/read报该job目录不存在。同host的旧source job仍能读到succeeded/0；未知原因未归因。

没有为该未知操作换key或猜host，没有发起新context、candidate、verify、emit、evaluate或adopt。故不能称720例已通过HIA机器资格，且不能把该data-artifact观察故障归为native程序失败。此状态与已实际通过的Affine资格分开记录。[HIA_STATUS.json](HIA_STATUS.json)

## 原件闭合与投影

[原外层清单](ORIGINAL_RUN_MANIFEST.json)、[原科学清单](ORIGINAL_SCIENCE_MANIFEST.json)为原字节；[归档核验](ARCHIVE_INTEGRITY.json)记录完整35成员和gzip校验。[PUBLIC_MANIFEST.json](PUBLIC_MANIFEST.json)仅列本目录payload，不把自身伪记为零字节。公开投影只读保存结果，没有导入模型、重新差分、更新参数或启动科学作业。

