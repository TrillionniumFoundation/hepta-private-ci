# 真实参数安装舍入与前向路径归因

## 结果与边界

预先固定的六点比较完成：外层退出 0，owned process group 已停止，原父状态保持，12 次 clone 安装后的恢复记录一致。**这是有限点的数值路径归因，没有新增训练或逆问题成功求解。**本文件是新编写的发布入口，科学源和原结果不变。

六点分别是固定 J 实验三个 epsilon 的首点和第 12 点，没有选择最好点。O 为历史 F32 输出，A 为同一 promoted 路径对原 F32 安装字精确提升后的输出，B 为该路径对原父加同一 F64 方向的输出，t 为旧目标。独立审阅验证 \(O-t=(B-t)+(A-B)+(O-A)\)，以及去除对应父控制的另一组恒等式。48 个向量重算差为 0，范数最大差为 5.421010862427522e−20。向量可能相互抵消，范数比值不是贡献百分比。

同路径安装变化的 L2 为 **8.23574e−6 至 6.61282e−5**；promoted 父控制相对原 F32 父控制的偏移为 **5.43826e−4**。B 的目标残差并非一致改善，六点均仍大于旧 1e−6 门限。

![固定六点的路径比较](figures/forward_rounding_attribution.png)

图由实验作者后处理得到；[作者图注/复算](figures/README_ZH.md)与[独立审阅](analysis/INDEPENDENT_ATTRIBUTION_ACTUAL_REVIEW.md)分别保留。精确数据为 [CSV](figures/ATTRIBUTION_VALUES.csv) 和[作者复算 JSON](figures/AUTHOR_RECOMPUTATION.json)。图表不把不同参照的范数相加。

## 精度、恢复与成本

clone 参数、注册浮点 buffer 与 logits 为 F64，但实际 attention softmax 和 RoPE 明确经过 F32，另有已审计的 F32 plain tensor 属性。因此称参数/logits 提升路径，不能称 all-F64 前向。旧 J 未在该路径重算，B 的父中心化余项不能称纯曲率、Hessian 界或统一 Taylor 误差。

12 份安装记录每次覆盖 76 个参数、14,067,712 个参数元素和 1 个 buffer，共 912 条参数记录。独立组合完整状态 SHA，逐项核对历史 F32 状态及分支字摘要，全部匹配；12 份 finally 恢复记录与父状态一致。原 F32 父的候选安装和恢复写入为 0。AFTER metadata 内的初始化词值审计缓存不能算成额外的新鲜快照；恢复依据是 12 份新生成的 restoration 审计、最终检查和控制状态记录。

普通 canonical forward **16 次**：12 次 clone 候选、2 次 clone 父、2 次原 F32 父；32 prompt visits、4,096 token visits。loader 另有 2 次 backbone probe、32 token visits。新 AD、JVP、section solve 均为 0。

core wall/CPU 为 43.0743497070/49.958874285 秒；主结果装配前为 51.0018669390/57.323208806 秒；外层 wall 为 **52.3197564860 秒**。wait4 子进程 CPU 为 58.445901 秒，峰值 RSS 为 1,250,009,088 字节；采样组峰值为 1,266,405,376 字节。时间相互包含，不能相加；这些数值不是相对 BP 的训练加速证据。

## 固定材料

| 材料 | 字节数 | SHA256 |
|---|---:|---|
| [主结果](FORWARD_ROUNDING_ATTRIBUTION_RESULT.json) | 109,457 | 5d27a9f9d7bd2388f01e9385232f74fdc9002b9ec7e6b498b32ec966207092b0 |
| [外层回执](FORWARD_ROUNDING_ATTRIBUTION_OUTER_RESULT.json) | 17,398 | 7c24e3c85b713d2aff18b2060cda9d506a2db78eaa7e5d235491360381d709f1 |
| [完整 core](ATTRIBUTION_CORE_RESULT.json) | 650,624 | 11c9ee27a035417d9439b5d6f59e4e9739e435c0a25293a79ae9d87af52ef7d8 |
| [46 成员归档](evidence/Hepta_PFT_Forward_Rounding_JSON_Evidence_20261219.zip) | 411,205 | bf3d63338605e447c265cd872d33856069f1633b84eb4455186e335d4b723d1b |

归档排除仍保留原主机的 16 个 NPZ。独立审阅没有重读原 J、参数、buffer 或 NPZ 数组，没有重新运行模型。[核验源](analysis/review_attribution_actual.py)、[机器结果](analysis/INDEPENDENT_ATTRIBUTION_ACTUAL_REVIEW.json)和[执行记录](analysis/INDEPENDENT_ATTRIBUTION_REVIEW_EXECUTION.json)均保留原版本；工作区布局见[分析说明](analysis/REPRODUCTION_LAYOUT.md)。
