# 固定训练输出空间的精确最优性间隙

## 实际结果

V2 原始分析完成全部 8 个预定点：4 个 cue 的 MM64 保存输出和 4 个实际模型输出。采用保存浮点字的精确二进制有理数值计算训练损失、梯度范数和曲率下界，最终平均间隙上界向上舍入为：

| 输出 | 平均训练最优性间隙上界 |
| --- | --- |
| 实际模型输出 | 1.888 × 10^-30 |
| 保存的 MM64 输出 | 6.238 × 10^-32 |

这些是固定训练目标在输出空间的数学界。四个 cue 的实际输出须共同来自同一个可行参数快照，才能将平均输出空间界转为该共享模型族的非负训练间隙；不要求模型参数空间凸。保存的 MM64 向量首先具有输出空间界，族内转移仍需共同参数可行性。比较目标是保存二进制字对应的精确实值 F，不是舍入后的原生浮点损失程序。独立测试集表现、原始媒体理解和一般动态生成策略仍有各自的实验入口。

完整证明见 [PROOF_ZH.md](PROOF_ZH.md)，原始执行摘要见 [RUN_SUMMARY.json](RUN_SUMMARY.json)。[source/ANALYZER.original.py](source/ANALYZER.original.py) 是实际执行的 595 行原件；按根 AGENTS.md 的机械变更例外逐字发布，未为入库拆写或改变执行逻辑。

## 原始失败与修复

V1 在第一个点的几何检查终止，完成点数为 0，错误为 enlarged-hull diameter_squared is not strictly below 1。追溯原始数据入口发现 F32 目标的模态顺序为 text,image,audio,video，而模型保存输出为 text,audio,image,video。V2 只在八个原始 F32 目标入口使用固定块置换 (0,2,1,3)，共复制 24576 个标量字；MM64 和实际输出均未再次置换。34 个数学函数、18 个输入和资源边界保持不变。失败原件完整保留。

## 实际工作与原件

V2 分析共 2980052 个计数操作，最大整数 17841 位，18 个输入执行前后完整身份核验共 36 次；8 个点、4 个几何对象全部完成。未重新调用模型、训练、优化器或求解器。1.210833118 秒是该次实际分析计时，不是跨系统性能基准。

本地随后仅检查保存有理数之间的 306 个恒等式，全部通过：N/Q、公共分母、梯度范数、曲率、间隙、距离、向上十进制舍入和八点聚合。该检查不重新从目标向量计算梯度的 J；代码与结果分别见 [source/VERIFY_SAVED_RATIONAL_IDENTITIES.original.py](source/VERIFY_SAVED_RATIONAL_IDENTITIES.original.py) 和 [SAVED_RATIONAL_IDENTITIES.json](SAVED_RATIONAL_IDENTITIES.json)。原件中的绝对路径为实际核验现场路径。

| 完整归档 | 字节数 | SHA-256 |
| --- | ---: | --- |
| V2 成功原件，16 文件 | 132488 | b9e0c9fe73dab80f847b20c8a965f304d958f49f1af613bf5bb8396967a43e99 |
| V1 失败原件，5 文件 | 17255 | 74465f2bca8f3b0a45bc1b9e2a7204e2848ad9726dd39d69019a33666d419e6b |

- [Hepta_NDU_MM_Exact_Gap_V2_Evidence_R342.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-1ec0c24a080481919891f18ea005fbb4_8da960a3c0b48191a74898256d846263&account_id=personal)
- [Hepta_NDU_MM_Exact_Gap_V1_Failed_R342.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-a7436e2b57248191b01c50266f9a15c3_8da960a3c0b48191a74898256d846263&account_id=personal)

两个归档均从原执行目录按固定允许列表回收，逐页版本绑定、全文件 SHA-256、ZIP 成员字节/CRC/尺寸及远端最终身份已核验。新归档没有重跑科学工作。运行记录中的宿主时间保留原始值，目录 R342 不作用户日历日期声明。
