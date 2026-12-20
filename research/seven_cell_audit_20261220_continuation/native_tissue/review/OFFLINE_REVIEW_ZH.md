# 七节点原生回路：封存转录独立复核通过

对 publication `5cdbfedbeba55f6c60e84c6c16e2898bc121ab3e`、外部 source pin `631ea1f9d18211d969660bc3dfd006cdcaefd3ff418b1cb24b85dde4bb98f8a7` 的一次 warm/cold 记录，完成从两组初态到末态的独立 Fraction 重建。

**128 次实际原生 batch 调用、896 次细胞更新、1,792 个输出坐标全部逐字节相等。**复核没有导入生产 tissue、生产 reference 或 native runtime，没有新增原生调用或科学样本。它重新计算既有记录的数学预期，不能计为第二次独立实验。

## 核对内容

- 所有 13 个冻结源、原生 build receipt、实际库与生成 HIA 源逐一验哈希；原输入、两个进程结果、snapshot/final state 均核 root 提供的外部 pin。
- 驱动使用物理 Fraction 重算，再 Q12 half-up；局部 BE 用直接二维逆矩阵推导，区别于生产 reference 的行消元实现。
- 每次实际提交的 source、workspace、预填 output、返回的完整 output，以及未改 source/workspace 都逐字节核对。原调用器仅保留 canary 检查布尔值，没有原始 guard 字节，不能扩张为独立重验全部 canary 字节。
- 全 64 步的半径 2 状态球和全有理 pair bound 通过；旧状态 Jacobi、前 32 步 hop=1、后 32 步 hop=2、两轨迹同外驱/时钟都成立。
- 冷阶段从独立重建的 warm 末态继续，snapshot 状态、累计 Q8 时钟、cursor、拓扑 epoch 和版本一致。末时钟为 19,964 ticks。

warm 与 cold 的数字 PID 都是 5，但 PID namespace inode 分别为 4026532654、4026532591，starttime ticks 分别为 2144562、2147720；完整保留的 kernel lifetime 身份不同。因此独立冷进程证据成立，并未依赖单独 PID 必须不同的错误条件。

## 计账和边界

| 阶段 | 实际 native calls | cell updates | output coordinates | native ns |
|---|---:|---:|---:|---:|
| warm | 64 | 448 | 896 | 1,963,528 |
| cold | 64 | 448 | 896 | 1,089,636 |
| 合计 | 128 | 896 | 1,792 | 3,053,164 |

末尾 pair 平方差为 0，是这一个固定夹具的观察；不能将一般量化误差球结论升级为任意轨迹严格收敛到零，更不能升级为七种功能细胞训练或 RSI 证据。

复核外层执行耗时 2.013851710 秒、子进程 user CPU 1.562762 秒、system CPU 0.367193 秒；原生调用成本与复核 CPU 分开保存。复核前后 27 个实际读取源/输入/输出文件哈希相同，两个复核源也保持不变。没有修改原执行证据。

结果 `offline-v1/INDEPENDENT_REVIEW.json` SHA256：`a9e62a12e585fc8ca936b982d0fcbe43b5baaa0f184156c53c67cc18e91100ee`。复核源在收到 root 的原执行概要之后编写，真实执行以前固定自身哈希；不声称它属于提前登记的科学研究。源码和完整原始执行回执保留在本目录。
