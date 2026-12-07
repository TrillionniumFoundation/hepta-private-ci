# 普通 affine 双轨响应可精确降为单轨

## 已完成结果

普通 linear 的实际−匹配零载荷状态差，可以用零初态的一条响应轨迹推进。
这不是新拟合、新任务得分或新鲜资格，而是对已封双轨 ordinary 强对照的
数学等价实现。HCSN 与 tanh 的非线性状态更新不能直接套用该恒等式。

源码冻结 `8e6ddbed4c2c2d4ee24de5e8b017568f221d4408`。
HeptaRuntime ROG job `1a251582119-e37d-18ece`，真实退出 0，墙钟 2.618383 秒。
此前 fresh 阶段的全部失败结论保持不变，旧 UNKNOWN 未重算。

## 等价推导与验证范围

原线性步进由两个仿射松弛阶段组成。两个轨迹共用相同初态、bias、threshold、
marker/timing 与网格；相减后常数项消失，只剩载荷差和线性反馈差。
因此保留同一个 linear_step、固定 recurrent normalization、theta=1、
gain/features，令初态、bias、threshold 为零即可推进状态差。

输入必须先按原 marker 门控 payload，再清除 marker 的加性驱动。
反序操作会把有效 payload 一并清空。本实现明确保留此顺序。
slow 响应是两个实际 held values，两个 age 差为零；头不再加截距或 TRAIN
中心，沿用原冻结 scale/output_scale 与权重。没有重新学习参数。

验证覆盖原 fresh 两种事件条件、两个 hidden seeds、六时间、两网格、两个旧头。
先前 real/matched 特征在新进程逐位重放；单轨两次重复也逐位相同。

| 数值检查 | 实测最大绝对误差 | 预先门槛 |
|---|---:|---:|
| 单轨特征与两轨特征差 | 2.04697e-15 | 1e-10 |
| 同一冻结头预测 | 6.78152e-13 | 1e-10 |
| MSE 改变 | 4.60718e-16 | 仅描述 |

预测误差相对 feature 误差被较大的旧 C 头权重放大，但仍远低于固定容限。
该结果保持原 ordinary 的数学预测函数与原 fresh 分数，未引入任务能力提升。

## 实际成本和状态

每个 seed/regime 以 dual、single、single、dual 的 ABBA 顺序执行。
dual 各调用两次原 encoder，single 各调用一次新 operator；
合计 16 次原 checkpoint 编码加 8 次单轨编码，全部成本保留。

| 配对重复 | dual 秒 | single 秒 | single / dual |
|---|---:|---:|---:|
| 1 | .824416 | .374169 | .453859 |
| 2 | .750391 | .368960 | .491690 |

两个重复只是实际配对测量，不提供置信区间。统计和同维零 eligibility 运算
均保留，不能把收益冒称为只给普通对照去掉 eligibility 的结果。
独立在线 fast 状态从 448 降为 224 floats；实现仍有 224 tangent workspace。
公共 slow 状态契约不变。双轨 HCSN 不能继续要求 ordinary 支付不必要的两轨成本。

头与指标 .005283 秒、缓存 .031885 秒、主体 2.377911 秒；
保存数组未压缩 1,769,472 字节，原压缩 NPZ 1,582,713 字节。
既有训练/头选择、前序开发及此次全部等价检查成本均另保留，未清零。

## 原始证据

metadata 原件 2,927 字节、7 成员、5 source pins，原 manifest 与固定版本传输均核：
SHA256 `232ab1e031ca3d7a63815800aec5fbc0cdbd82a2650dbac158109060b1e1d6d2`。
ROG 原 NPZ SHA256：
`13ffa05ede9899d6f5bab67afd86f024191fc5edb86e216a8382bca0c6501153`。
具体 owned 路径与回执见 `REMOTE_RAW.json`、`TRANSFER.json`。

后续头目标对齐实验必须将这一已证明单轨 ordinary 当作真实成本对照；
本轮没有证明 HCSN 的动力状态已能学习出更好的预测模态。
