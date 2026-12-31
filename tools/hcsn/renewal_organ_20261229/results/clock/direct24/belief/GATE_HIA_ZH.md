# 两假设条件选择器的 HIA 数值实现

此次把 [冻结的门](GATE_PLAN_ZH.md) 与原先的 HCSN 时间状态放进同一 [HIA 程序](gate.hepta)。比对目标为 [已封存实验](GATE_RESULT_ZH.md) 的两个二元判决与新头调用总数。没有重新拟合权重或调整门限。

## 正比例变换

保留原来的四条正负镜像状态。另对 (观测正确率 p, 翻转率 h) 分别为 (0.6,0) 与 (0.75,0.1) 的假设累积联合质量。每个假设的正负分量 P 和 N 均从 1 开始。每一观测先同时混合成 ((1−h)P+hN, hP+(1−h)N)，再各乘该状态下的观测似然。末尾查询只更新四条 HCSN 状态。记 Dᵢ=Pᵢ−Nᵢ，Z=Σᵢ(Pᵢ+Nᵢ)。实数计算下每项质量严格为正。镜像只改变符号，两个假设共用一个 Z。

旧头为 o，新头前 24 项的差分为 b，新增两列的类间权重差记作 u、v。令 q′=Zb+uD₀+vD₁。则新分数 q=q′/Z，与 q′ 同号。将冻结判断式中含分母的项乘以 Z，得到以下放行条件。

- |D₀+D₁| > 53Z/64
- 或同时满足 |D₀| > 39Z/64+8|q′| 和 |o| > 1/8

因此原生核不用除法。选新头时输出 q′，否则返回 o。两种量只用于判定正负，不能直接比较置信度。舍入会破坏实数等价。运行时逐行检查 Z 有限且严格为正，并复核输出符号。对更长的流仍需重新定标以防下溢。

## 边界与复算

[生成器](gate_native.py) 内嵌 F32 权重所对应的 binary64 常数，运算由 HIA 软件浮点实现。[C 循环](gate_driver.c) 负责镜像、进度、状态搬运和函数调用。两向轨迹分别执行。开发烟测每种法则抽 256 对，种子 881304541，逐条对齐先验、最终判定及门，3,072 条均一致。完整 [回放](gate_replay.py) 独立重建样本摘要，按块比较两个命中流摘要与计数，另比对门控总数。原记录未存逐项路由，完整回放不能从总数推出逐项门相同。它复用原实验样本，不构成新的泛化结果。

按 [原生依赖](../NATIVE_ZH.md) 与 [信念读出依赖](BELIEF_ZH.md) 设置搜索路径。工作目录为本目录，hia 为编译器所在的源码目录。目标目录必须新建，以免误用旧的动态库。严格复现时使用相同版本和单线程环境。

~~~python
from pathlib import Path
import shutil
from gate_native import build
from gate_replay import replay
d=Path('native_check')
d.mkdir()
shutil.copyfile('gate_driver.c',d/'gate_driver.c')
fn,info=build(hia,Path('..'),Path('subset_train.json'),d)
assert (d/'gate.hepta').read_bytes()==Path('gate.hepta').read_bytes()
replay(d,fn,info,Path('gate_eval.json'))
~~~
