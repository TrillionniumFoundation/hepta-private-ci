# R19 确定时刻完整状态传播：数值参考与验收

2027-01-01，America/New_York。本实现承接 [原解析核](EXACT_TRANSIENT_KERNEL_ZH.md)，理论固定来源为 `7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。新增的是可执行的有限 Gaussian 求和与独立数值资格；不另建同目标模块。原 `SOURCE_STATE.json` 和 `EXACT_READOUT_STATE.json` 保留各自理论稿、半分离扫描与严格总误差方案的历史状态。

## 模型与接口

活动过程为 dX=−(β/s)dt+√(2D/s)dW，D,s,a,h>0，β 可正、零、负。触零产生事件，经历确定物理不应期 h，再返回活动距离 a。β<0 时可能永不触零，该概率保留为活动质量。

`transient_reference.py` 提供 `ConstantClockModel` 和 `TransientLaw`。输出同时包含活动密度、年龄密度以及 `atoms`；确定性年龄平移、恰好退出不应期与 t=0 初态不能只读取普通密度。接口还提供活动概率、年龄区间概率、事件数尾概率、一阶和二阶事件矩。

```python
from transient_reference import ConstantClockModel, TransientLaw
model = ConstantClockModel(beta=1, diffusion=.5, scale=1.5, reset=.5, refractory=.25)
law = TransientLaw(model, 'refractory', .0625, .1875)
assert law.atoms == [{'kind': 'active', 'coordinate': .5, 'mass': 1.0}]
assert law.count_moments()['mean'] == 0
```

初始活动距离须严格正。已在触界的状态用 refractory age 0 表示，时间零事件不再计入未来窗口。输入已有年龄时，只等待 h−z；恰好退出采用 reset 后活动原子的约定。每个有限和包含全部允许事件项；`max_terms` 是准入预算，超过预算明确拒绝，不截掉事件尾部再归一化。

## 稳定求值

活动密度使用原理论第 3 节的无增长指数表达，近零差 `1−exp(−z)` 用 `−expm1(−z)`。首达 CDF 的第二项通常写成 exp(md/ν)Φ(−(mt+d)/√(2νt))；直接计算会溢出。m≥0 时改写为

\[
\frac12\exp\!\left[-\frac{(d-mt)^2}{4\nu t}\right]
\operatorname{erfcx}\!\left(\frac{d+mt}{\sqrt{4\nu t}}\right),
\quad m=\beta/s,\quad\nu=D/s.
\]

m<0 时指数 md/ν 已非正。`erfcx` 的定义见 [SciPy 官方文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.erfcx.html)。Gaussian 和首达密度都避免先乘巨大正指数。全状态质量直接相加，不做事后归一化。

二进制浮点、特殊函数和求积仍有误差。本次有限面板没有给出全参数向外误差界，也没有覆盖任意奇异读出。每次目标密度的工作量随 t/h 增加；一般初始测度仍须积分，不能将本实现解释为 R19 半分离 O(N) 网格扫描已经完成。

## 固定协议与独立依据

[TRANSIENT_PROTOCOL.json](TRANSIENT_PROTOCOL.json)在首次执行前固定三个不同漂移符号、非单位物理时钟模型、三个源点、四个时刻、五个目标位置和极端 CDF 案例。验收使用：

- 100 位 mpmath 直接原式，与候选的稳定分支表达相比较；高精度参考独立从 β,D,s 求物理系数。
- 原始时间上的首达密度与吸收 Gaussian 核卷积，不复用候选的有限和公式。
- 活动/年龄密度积分、独立质量恒等式、吸收通量与 reset 导数跳跃。
- 完整中间活动/年龄分布的两段传播，与直接传播同一终端读出比较。
- 对时间传播做折现积分，与已发布 R18 正 resolvent 独立比较；截掉时间尾部的显式上界为 exp(−28)/q。
- 大距离 x=100000 的平移坐标积分、已有年龄原子、非法输入和完整和项预算拒绝。

本地 v3：[完整结果](transient_results/local_review_v3.json)，724 项通过，墙钟约 2.278 秒，CPU 约 2.274 秒，均不含导入。Python 3.12.16，SciPy 1.17.0；所有五个输入摘要前后相同。

| 检查 | 数量 | 最大观测误差 |
|---|---:|---:|
| 原式高精度活动密度 | 540 | 2.12e−16，按 1+\|参考\| 缩放 |
| 普通与极端首达 CDF | 36+4 | 2.23e−16 / 2.78e−17 |
| 完整质量恒等式 | 36 | 1.12e−16 |
| 活动/年龄密度积分 | 36 | 3.45e−15 |
| 独立原始时间卷积 | 27 | 6.88e−13 |
| 两种终端读出的半群核对 | 2 | 3.31e−15 |
| R18 resolvent 对照 | 1 | 6.49e−13 |
| 大距离质量 | 1 | 8.35e−13 |
| 吸收通量 / reset 导数跳跃 | 9+9 | 8.98e−11 / 2.84e−10，按 1+\|参考\| 缩放 |

## 对方法选择有直接影响的负控

相同固定模型中，完整年龄传播下的终端活动概率为 0.7231019347151728。若在中间时刻将不应期质量立即 reset，偏差为 −0.004289274432518475。两点初态 0.4/0.8 各半与均值初态 0.6 的期望事件数之差为 −0.023139584396564383。漏掉物理时钟 scale 的活动概率偏差为 −0.06948348690325745。

因此，解析化或 FBSDE 改写时仍须保留分布、年龄与物理费用；只保留均值或把 backward field 当作完整状态的替代，会改变原问题。这些是固定负控，不是实际任务收益的训练比较。

## 开发历史与执行命令

v1 失败保留在 `transient_results/local_development_v1.json`：资格积分器在距 h 数个 ulp 的冗余切点上产生舍入到 h 的节点，被候选的年龄状态约束拒绝。v2 仅合并端点 8 ulp 内的冗余分段，积分区间、参数和验收阈值不变；724 项通过。v3 将高精度参考的物理系数改为独立的 100 位 β/s、D/s，724 项继续通过。两版旧源码各有归档，未改写失败记录。

```bash
python3 -B tools/hcsn/stateful_linear_operator_20261231_r19/qualify_transient.py --output /tmp/r19-new-result.json
```

输出必须不存在。Colab 执行、独立审阅及后续改动分别保存实际原件；不能用本地退出码替代云端回收。

本轮关闭的能力是固定常数时钟下完整确定时刻核的可执行参考与该面板资格。非恒定 θ、参数切换时的年龄合同、严格特殊函数/投影误差、半分离扫描、HIA 数值实现与实际消费者仍按各自目标验收。

## 独立审阅后的 v4 修复

[原独审](independent_review/R19_REVIEW_ZH.md)在 v3 固定面板之外发现两个实际缺陷：h=1、age=nextafter(1,0)、t=0.75(1−age) 时年龄加法舍入到 h，导致非法原子和质量丢失；D=5e−324 等输入使 CDF 的乘法先下溢，误差约 0.0916。原发现记录和复验脚本均保留。

v4 对不能表示的临界年龄明确报错，保留尚未退出的物理语义；数值模型准入要求 D/s 不低于最小正规 binary64 数，拒绝当前实现尚未支持的 subnormal 系数。没有把它们截成合法状态，也未把原解析模型改成随机不应期。概率 CDF 在 1 附近仍有 8e−16 的范围容差及 min(1,result) 修正，不能将“未做整分布归一化”误读成完全没有局部浮点范围修正。

原参数与精度阈值保持不变，新增两条拒绝回归；[v4 完整结果](transient_results/local_review_v4.json)726 项通过。当前固定面板实测仍不构成全域误差界。v3 与 v4 的跨环境资格分别保存，原版本的执行身份和失败发现保持可追溯。

[v4 独立复验](independent_review/fix_v4/REVIEW_ZH.md)的 20 项检查全部通过：两条原失败被拒绝，可表示的相邻年龄仍保质量并能正确续接至释放；最小正规扩散系数附近 10 项 CDF 与 100 位参照的最大差为 7.33e−17。它不扩大为整个正规数参数域的误差保证。

## HeptaRuntime Colab 实际回收

两个冻结版本各通过一次 Colab CPU 执行。v3 的 [724 项结果](transient_results/colab_v3/results.json)及[执行回执](transient_results/colab_v3/RECEIPT.json)保留原候选；v4 的 [726 项结果](transient_results/colab_v4/results.json)及[执行回执](transient_results/colab_v4/RECEIPT.json)对应归档的 v4 源码，不自动赋予后续核心源相同资格。

v4 使用 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，科学墙钟为 1.489033230 秒，CPU 为 1.469087732 秒。原 724 项检查记录与 v3 云端逐项相等，新增两条拒绝回归通过；18 个检查组的最大误差与本地 v4 一致。五份输入执行前后哈希不变，全部六份原始输出均完成整文件核对，两个 stderr 为空。这些时间是本次执行记录，不是实现间性能比较。

两次请求均到达 `COLLECTED`，provider 为 `succeeded`，各自原 provision key 所属的 runtime/kernel 释放确认为 `confirmed`。每个目录保存实际 capsule 的五份冻结输入，供该次执行独立复验；相同 Git blob 由 Git 共用存储。它们不改变任意先验旧云请求的独立 reconciliation 状态。

确定不应期的有限相位近似另见 [误差定理与反例](refractory_phase_reference/THEORY_ZH.md)：平滑读出的弱误差界与释放时刻的指示读出必须分别验收。该相位参考未替换本模块的确定不应期实现。

## 已归档的精确初始释放分类修复

旧 v4 的 `h−age` 先舍入再比较，会将 `h=1, age=2^-54, time=1` 的严格正活动窗口误判成 reset 原子。`c163eab3` 阶段用已存 F64 的 Fraction 精确差分类，但仍保留旧有效时间相减；正窗口被吞时拒绝，另一些窗口仍有明显时间误差。该阶段的 [341 项有限资格](core_release_boundary_20270101/README_ZH.md)与原像、失败发现保持不变，不自动属于后继源码。

## 精确有效时间与逐层余时

当前核心保存精确有效时间 E：活动初态为 T，已有年龄释放后为 T−h+age；`law.time` 仅是 E 的一次 F64 最近舍入。活动密度、年龄密度／区间、活动质量及计数尾统一先精确计算 E−n·h−z，再转换一次，避免初始窗口或后续事件余时被连续相减吞掉。完整层数与 `max_terms` 依据精确 E/h，保留整数比末层零时间约定；年龄输入仍限于 [0,h)，before 年龄舍至 h 的拒绝不变。

[本次固定资格](exact_elapsed_20270101/README_ZH.md)覆盖 16 配置、34 次顶层调用，实际 30 返回／4 指定拒绝，820 项检查通过，其中 526 项实际数值对照；最大规定尺度误差 `1.065e-15`，冻结门限 `3e-12`。两个首达反例还核了完整活动／年龄质量、密度和 entropy 消费，三个普通精确路径的 6 次读出逐 bit 保持。普通 `.1` 可修正末位，不承诺所有普通小数逐 bit 不变。

精确正余时在给定有限 F64 输入域内不会被此次转换舍为零；最小正时间仍可能对应不可表示的密度，既有范围保护保留。该有限门不提供特殊函数、系数或全参数传播误差外包界。旧 341／726／3265、Scheduled 299 与冻结 `FixedQuadrature` 各保留原身份，其他消费者须独立核绑定；不得从本次修复继承资格。
