# 共享 encoder 的控制误差、梯度误差与上升条件

本目录保存完整推导、实际源码接合和 Root 全文复核。两份顺序正文合并后与原始 30,464 字节正文完全相同；完整不可变源包另存于 ORIGINAL_SOURCE_PACKAGE.json 的 text 字段，并保留原字节数与 SHA256。

- [01_ENVELOPE_ENCODER_ASCENT_ZH.md](01_ENVELOPE_ENCODER_ASCENT_ZH.md)：固定控制域的 envelope、距离与梯度误差、实际更新上升条件、共享网络 Jacobian。
- [02_DOMAIN_CONSTANTS_AND_MOVING_Q_ZH.md](02_DOMAIN_CONSTANTS_AND_MOVING_Q_ZH.md)：同一实验域上的显式常数、共享 context、移动约束乘子、端点比较与实际接合。
- [ROOT_REVIEW.json](ROOT_REVIEW.json)：全文复核与尚未取得的实际误差项。

统一曲率采用 −f_qq ≥ 2μI，μ=97/1225125；同一固定两日期域上可取 M=Lss=136、G=81/8。证明覆盖完整八维 z/α cotangent。原仅 z 的误差量不能替代它。

这是当前模型的数学推导。原四步训练中 wrong arm 高于 joint 的结果保持原样；本稿没有给旧 LR=1/4 或新参数步出具实际正上升下界。真实生成质量、法则和物理成本仍需对应实际生成过程。
