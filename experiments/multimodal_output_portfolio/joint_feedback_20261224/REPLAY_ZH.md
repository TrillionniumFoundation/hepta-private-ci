# 两台 CPU 上何时能复现相同权重

[原始程序](backend_check.py) · [前向参考](canonical.py) · [迭代参考](stable_fit.py) · [独立核对](verify_join.py)

两台私有主机使用不同的 CPU 数值环境。初始交付权重、首个完整批次的特征、目标和一切价格相同。一台使用 torch 2.9.1、NumPy 1.26.4、SciPy 1.17.0，另一台使用 torch 2.14.1、NumPy 2.4.6、SciPy 1.17.0。均为单线程、确定性 CPU 模式。以下测试使用同一组八人的训练特征，编码器冻结，不含随机数据增强。主机和库一起变化，无法从此设计确定是哪一个库或处理器特性造成差异。

## 定位与修正

1. 同一程序在两端重新做均值、固定风险、预算风险各六步。各自都逐字节重现刚才在该端得到的权重。两端的首个 FP32 线性变换摘要已经不同。前向的初稿、状态、续期输出随之不同。初始 72 个节点的整数动作相同。训练根目标最大差约 $1.732\times10^{-9}$，最终三组权重摘要都不同。[旧端](backend-original.json)与[新端](backend-cache.json)包括逐步值及聚合摘要。
2. [固定二叉加法次序](canonical.py)，点积乘加使用 FP64，在线性层边界回到 FP32，显式计算状态、读回和头。两端 8 个初值、72 个状态、608 次头部张量、所有量化动作的汇总摘要相同。相对各自原版根部读出最大偏差不超过 $1.87\times10^{-8}$，根部文字首选和调度没有翻转。原根部输出的浮点坐标有 308,553 及 291,839 个变化。该数值路径改变了原计算约定。
3. 在相同固定风险、相同初始权重下，重写线性层 VJP，固定反向归约方向，损失和 Adam 状态用双精度。此时第一步更新一致，第二步回读投影的原始梯度已经不同，第六步还涉及物理参数。总共 108 个梯度块中有 102 个逐位一致。
4. 将 FP32 组归一化梯度回到 FP32，对 28 个物理量与 45 个投影量将梯度舍入到间距 $2^{-40}$ 的网格。两端所有六步送进 Adam 的梯度相同，但第四次更新开始投影权重不同。可见优化器实现本身也需要锁定。
5. 保留上一步的约定，把 73 个双精度坐标的 Adam 偏差修正、平方根和参数减法按标量固定次序计算。全部六步、每次 18 个活动参数块及 22 块完整权重的摘要都相同。原始梯度仍有 5 个块的摘要不同。该方法锁定了本次实验中影响更新的差异，不能外推到其他 CPU、GPU 或任意输入。

| 逐步检查 | 原始未舍入梯度块相同 | 已执行更新相同 | 原环境 | 编码器环境 |
|---|---:|---:|---|---|
| 固定归约，双精度优化器 | 102/108 | 1/6 | [A](stable-original.json) | [B](stable-cache.json) |
| 再固定梯度分辨率 | 103/108 | 3/6 | [A](fixedgrid-original.json) | [B](fixedgrid-cache.json) |
| 再固定标量更新次序 | 103/108 | 6/6 | [A](scalar-original.json) | [B](scalar-cache.json) |

每个未饱和双精度坐标的舍入误差不超过 $2^{-41}$，因此该组二范数误差不超过 $\sqrt{73}\,2^{-41}$，最大实测 $2.22\times10^{-12}$ 以内。连同 FP32 组的各步总误差不超过 $2.45\times10^{-9}$。这些是固定梯度输入的一步误差。Adam 非线性、时间递推以及离散输出决策还可能放大误差。Q40 是这一实验的优化器输入约定，与主干 Q24、Q32 的数值协议互相独立。

## 复用

在[复核说明](REPRODUCE.md)准备的旧环境上，使用原始入口生成的 case。调用 `backend_check.original(case, src, out, runner)`。新端调用 `backend_check.cache(store, bank, model, src, out, runner)`。路径均为 Path 类型，src 是每次独占的解包目录。每次在新进程中执行，避免混合物理模型来源。依次用下列五个 runner。

```python
import functools
import backend_check
import canonical
import stable_fit
runners = [
    backend_check.run,
    canonical.run,
    stable_fit.run,
    functools.partial(stable_fit.run, quantized=True),
    functools.partial(stable_fit.run, quantized="scalar"),
]
```
