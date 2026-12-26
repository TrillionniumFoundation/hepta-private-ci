# 1,011 个 E6 停止位置的精确逆解与实际距离

[整数逆解](PROOF.md)和[主线分数程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/e6_bias_threshold_inverse_v1/threshold.py)在所有 1,011 个位置给出了与相邻机器字二分完全一致的首达字。CPU 时间只有整数版比本机二分快。主线分数版虽然不再二分，仍要执行有理数转换与完整的两层参考舍入。

## 按已存参数字判断

沿用[旧森林](../CERTIFICATE.md)的 256 个训练环境、实际 E6 与半径。重新执行头部得分并复核 1,809 个节点的联合字摘要，1,011 个可继续的节点都有合法终止选项。全部都需严格小于对方才改变行为。程序另外用[5,024 个构造输入](test_lattice.py)覆盖严格与非严格情况。912 个切点合法，489 个能改变可达分支，剪枝后的整个决策树序列摘要相同。含混合方向的新模型和原上游 128 个世界都不在本次复验中。

对每项求精确实差 u+b−z，直接取满足严格条件的最小非负机器字，只有 591 次等于程序的首达字。另 420 次都过早，最多相差 288 个浮点字。省去中间舍入会选错临界值。

## 原生距离核

两次均由 [HIA 原文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/native_bias3_distance_v1/BIAS3_DISTANCE.hia)组装再编译。安装摘要不同，Core 和 34,384 字节机器映像均与上游相同。经本机动态库接口实际执行，32 个微型案例的状态和三个缓冲区逐字相等，包含十次输入拒绝。没有重跑上游服务及其完整归档流程。

对 912 个切点、每个切点的前驱、零和半径两侧相邻字共 1,827 个参数，写入三组新旧偏置。按二进制实差算距离平方，**585 个位置与三倍公共惩罚的平方不同**。逐位置核验 56 字节输入、3,168 字节工作区和 8 字节输出。恰有原上界的后继在球外。含预热，每次进程重建执行 21,924 次真实参数的距离核，核心结果两次逐字相同。[账本](results.json)与[独立分数核对](../../../recheck/milestone20.py)。

## 成本

每个进程对每种方案热身一遍，随后轮换五遍。单位毫秒，取各自中位数。两次分别用 [Hepta f33d8da](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548) 与 [Hepta 4c1b7b8](https://github.com/TrillionniumFoundation/Hepta/tree/4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3)。[第一次](time.json)和[第二次](time_repeat.json)并发负载不同。

| 工序 | CPU 一 / 二 | 墙时一 / 二 |
| --- | --- | --- |
| 1,011 项整数逆解含端点检验 | 11.21 / 8.89 | 12.53 / 9.18 |
| 主线有理数逆解 | 282.54 / 116.15 | 352.27 / 118.51 |
| 两层原生浮点二分 | 67.55 / 41.02 | 80.24 / 41.77 |
| 1,827 个完整分数工作区 | 468.02 / 400.15 | 504.69 / 433.95 |
| HIA 原生含装包及取回 | 312.56 / 253.31 | 348.82 / 346.05 |
| HIA 原生预装包及取回 | 317.46 / 289.94 | 389.48 / 405.47 |
| 单列预装包 | 11.82 / 13.24 | 12.00 / 13.25 |

内核预装包后反而测得更慢，不支持预装包节时。装包计创建 C 缓冲区，不含各方法共同的偏置输入生成。HIA 对照是构造完整工作区的 Python 分数程序。冷编译另花 648 / 1,433 CPU 毫秒，头部重建、剪枝和整树核对含一次整数逆解另为 1,301 / 418 CPU 毫秒。没有对总训练时间、梯度更新或独立收益作加速结论。原[迁移实验](../README.md)四项未通过，本次未放宽。

## 复算

用上述版本源码，沿用[模型输入](../../selection/README.md)。令 M20 指向上游研究目录，TOOLCHAIN 是对应 Hepta 源树。换工具链后在新输出目录复算并比较 results。

~~~bash
export BIAS_SOURCE="$M20/native_bias3_distance_v1"
export INV_SOURCE="$M20/e6_bias_threshold_inverse_v1"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH="$TOOLCHAIN" python -B -m budget159.stopping.inverse.run "$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT" "$OUT"
cmp "$OUT/results.json" budget159/stopping/inverse/results.json
python -B -m unittest discover -s budget159/stopping/inverse -t .
~~~
