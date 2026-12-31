# 第 34 层第四个读出

在本目录执行本地 CPU 重建，W 为独立输出目录。复用[符号版](README_ZH.md)、[时间版](TEMPORAL_ZH.md)和[视觉系数](../joint_coeff/README_ZH.md)。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB vision.py "$W/binding" > visual.local.json
```

此版本在第 50,336 位起写入 5,960 位，末端余 15,384 位。新图像相对时间版变动 2,048 位。置位跨越了全部 128 个问题通道，所以本次需要替换整层矩阵。[核验](VISUAL.json)覆盖 F32 匹配层全部字。最低位值绝对值为 0.94414，旧区分数最大变化 0.07814 以内。旧的 89 程序、符号数学和双票时序的解码字节保持一致。由父本物理矩阵回退核对成功。复验视觉预测只用 visual34.u8 读取系数，在装载旧模型前已封存结果，见[物理读出](../joint_coeff/PHYSICAL.json)。同一层容纳四种载荷不能推出四项能力可在同一任务协调，组合需要另测。
