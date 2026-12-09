# 共同前向 sampler 的两次真实 Kaggle 资格

两次首次封存执行均已完成，原始产物均已通过 HeptaRuntime 官方 collect 取回，
下载传输重试没有重新执行科学程序、重抽输入或改变封存代码。v1 与 v2 分别
保存，不能用 v2 的修复回填 v1 的覆盖范围。

| 固定范围 | v1 | v2 |
| --- | --- | --- |
| Kaggle kernel | 150798168 | 150800598 |
| 固定 case 行 | 11 | 16 |
| 实际 primal 调用/原 NPZ | 19 | 25 |
| 独立读回数组 | 244 | 332 |
| 独立核对相同 primal 组 | 7 | 7 |
| scalar 原六参数导数 | 云程序逐 bit 对照通过 | 云程序逐 bit 对照通过 |
| 两步 core 全状态、四种模式 | 通过 | 通过 |
| 两步 core 全参数梯度 | 未覆盖 | 17 块、8,608 标量，云程序逐 bit 通过 |
| core 真实 None 参数 | 未覆盖 | 空列表，没有补零 |
| 末步权重与中途配置改变 | 未覆盖 | 拒绝，未执行改变后的 primal/更新 |
| scalar 身份与非有限目标 | 未覆盖 | 拒绝，Adam 未变 |
| optimizer 更新 | 0 | 0 |
| 全局 RNG 改变 | 无 | 无 |
| 媒体生成或 NDU 效果评价 | 无 | 无 |

实际环境是 Python 3.13.18、Torch 2.11.0+cpu、NumPy 2.1.3，CPU float64，
单线程。程序内记录耗时分别为 7.013630746 秒与 7.454273963 秒；这些是资格
程序耗时，不能换算为真实训练吞吐、网络提交延迟或 GPU 加速收益。

两个旧数值域差异在这次真实后端上重现：固定 `Z=-40` 的存活样本返回电压
`-24.56396134799764`，但旧梯度分枝拒绝 direct-CDF 域；固定 `mu=100` 返回
hit 和 reset 电压 `0.0`，旧梯度分枝拒绝 log-complement 域。新 profile 保留
原始合法 primal，并在完整路径门拒绝更新，不重抽样。未知来源的同消息异常
没有被吞掉，原样传播；改变梯度表示值的负控也被拒绝。

v2 的 core 对照采用原始两步函数、同一初值与创新，并比较所有实际可导参数。
`actually_unused_parameters=[]` 仅表示该固定 smooth probe 下 17 个块均返回
Tensor；这不声称每个坐标非零，也不保证另一个目标下所有参数都参与图。
通过了已注册观察的完整路径门，不等于证明最终递归 NDU 目标包含所有条件
score、控制 score 或正确基线。

## 原始文件身份

- v1 原结果：`compute/law-profile-v1/original-output/RESULT.json`，SHA256
  `ce250ffcf589db6025dd1785f0125b83ed5aa581ac5fe4c9afb5f13199725f62`。
- v2 原结果：`compute/law-profile-v2/original-output/RESULT.json`，SHA256
  `53dcaea7b8fb0df57068f230d69d795762ece7d39516a756db6258e27824e832`。
- v1 source manifest SHA256：
  `473de10f8b1aa589aece08322784b198eca4f7f4b4c4fe43b363e96a7a3c891f`。
- v2 source manifest SHA256：
  `14509e58e6161fbccfc4f4cfc8b3fd25f2da0f86989fbdd494ff6cc2cd998180`。

每个目录内的 `INDEPENDENT_READBACK.json` 记录独立核查边界：源码和原输出
逐文件 hash、无 pickle 的 NPZ 读取、保存的 primal 逐字节相等。v1 检查 36 个
execution manifest 成员及 22 个归档输出文件；v2 分别为 42 与 28。

**导数数组未在这两次归档中单独保存。** 导数相等是冻结云程序确已执行的
断言，下载后未凭这些归档重新独立计算。后续真实完整 JointGenerator 集成
资格保存 direct、owner 和最终门返回的原始梯度 NPZ、参数名及 None 模式，
避免扩大本次记录的证据强度。

这两次实验闭合的是固定数值范围内的共同前向与显式梯度资格实现/回归。
它们不证明 primitive 全定义性，不证明数值拒绝后的梯度仍无偏，也没有测试
自然任务质量、训练收敛、完整多模态 NDU 优化或大规模硬件表现。
