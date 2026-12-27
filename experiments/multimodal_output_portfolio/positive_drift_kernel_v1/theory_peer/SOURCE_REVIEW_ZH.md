# 正漂移核原型：独立源码窄审

完整读取 positive_kernel.py、experiment.py、run_once.py 和 PROTOCOL.json，保全首次原字快照，并完整核对最终冻结修订。最终 source manifest 为 b4b865e5172e79af6e57a5aae77fef7b0b23a4541ba74596d003eb7c68b4829c。候选导入、编译、执行、模型、目标、远端调用均为零。

## 数学实现

所审范围没有剩余确定数学阻断。payoff、inner max/outer min、正温度 inner log-sum-exp 和负温度方向的 outer softmin 均与证明相符。soft 梯度是 outer 权重乘 conditional 权重后对 a 求和；再除以 soft root 的 F'，没有误用 hard root。固定后置费用对 q 的梯度为零。

Gaussian 解析式的 sin 衰减 exp(-v/2)、cos(2x) 衰减 exp(-2v)，均值 x+h sigma b、方差 h sigma² 均正确。ux、uxx 和生成元符号相符。bump 期望的 sqrt(1+v) 分母及 2(1+v) 指数分母正确；m∈[-.8,.8] 时最小增量在 -.8。

64 次括区二分返回残差和斜率；返回的梯度是实数隐式根公式在数值求得点的值，不是二分机器程序的处处精确导数。数学全实数 F 逆存在，不能取消实现的 [-4,4] 准入。

标量 sigma 正负案由 a/b 同时反射给出相同 payoff 集，仅验证标量符号范围，不证明高维旋转或 PSD 导数。

## 静态计数

| 部分 | operators | 主期望回调 | payoff |
|---|---:|---:|---:|
| 75 一致性组合 | 75 | 1275 | 64515 |
| 2 bump | 2 | 258 | 66306 |
| 2 sign | 2 | 34 | 1122 |
| 合计 | 79 | 1567 | 131943 |

一致性 payoff 为 15×17×(9+17+33+65+129)；bump 为 2×257×129；sign 为 2×33×17。公式 helper 单列 expected_u=1309、bump_base=258、expected_bump=131，合计1698。最后一种包含129次组合回调内计算及2次辅助界；故不能把1567称为全部 helper 调用。这是源码结构计数，不是本审阅实际执行次数。

## 已关闭的两项原问题

原 experiment 在断言前未落盘完整返回，可能丢已返回前缀。修订的 admit 首先 create-only 写 OPERATOR_nnn.original.json，且各一致性 row、bump/sign 比较在断言前保存。它闭合“完整 operator 返回”的保全，不代表每个尚未返回的内部 libm 临时值都被记录。

原1567命名过宽，修订分列主回调、1698 helper及2辅助计算，协议固定字典。两项修订都不改变数学、费用、矩阵或阈值。positive_kernel.py 和 run_once.py 原字保持；原版快照与精确diff另存。

## 范围及实际状态

PROOF_ZH.md 证明 hard 常数135809899/256000000，soft 常数138369899/256000000，域为全部x、0≤sigma≤1、0<h≤1/4。程序的 .6h/.61h 是预注册浮点观察门，不是机器区间证书。

soft q 梯度固定网格、温度、law、系数和费用；若训练这些量须加显式链式项。F64 权重可下溢为零，应报告非负、容差归一。signed 方向不自动为正。

根在本审阅封口期间报告首次实际通过，但本收据不独立验收该实际结果；同行另行只读。没有重跑原八案，也没有证明有限h旧C0等价、PSD边界微分、全控制或共享网络最优。
