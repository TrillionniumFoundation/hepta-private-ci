# 连续 Hepta 状态与反馈反向传播

本目录提供完整F64物理状态的续接、公开反馈输入、CPU/F64 Torch一阶桥，以及相应的稳定性推导和实际执行证据。

## 当前已完成

- [物理状态与反馈链结果](RESULTS_ZH.md)：首次16项检查、12个方向导数、48个扰动点；完整原始轨迹保留。
- [Torch接线结果](TORCH_RESULTS_ZH.md)：首次3组检查、443个梯度坐标与参考相同；Colab原件收齐并释放所属资源。
- [状态能量与RK4分析](STABILITY_ZH.md)：有界输入下的连续状态能量估计，以及当前离散参数的有界性充分条件。

## 实现入口

| 文件 | 职责 |
|---|---|
| [carry_reference.py](carry_reference.py) | 完整[N,2,4,2]状态、持续输入及28参数的前向/保留轨迹/一阶VJP |
| [public_drive.py](public_drive.py) | 44维公开特征到持续输入的45参数投影 |
| [feedback_step.py](feedback_step.py) | 合并旧状态直接路径及经过公开投影的间接路径 |
| [carry_torch.py](carry_torch.py) | CPU/F64自定义autograd桥，复用实际forward trace |

encoder只在开始时构造初态；后续动作携带全部16个F64坐标。读出可在Torch中转为F32供生成头使用，物理态继续保留F64。STOP由外层结束轨迹，预算与已观察反馈仍由实际生成执行维护。

[DESIGN_ZH.md](DESIGN_ZH.md)、[PROTOCOL.json](PROTOCOL.json)、[TORCH_BRIDGE_ZH.md](TORCH_BRIDGE_ZH.md)及两个SOURCE_MANIFEST记录冻结源码时点；其中的prospective状态不回写。此模块目前使用标量参考物理核，批量加速、GPU实现、实际模型替换及训练收益分别需要对应实现和实验。
