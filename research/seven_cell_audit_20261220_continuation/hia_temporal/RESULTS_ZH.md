# PRED 受驱时序块：真实 HIA 原生执行结果

本切片把研究规格中的二维阻尼旋转块推进为实际构建、实际执行的 HIA 时序
算子。HIA 接收原始定点状态、时间间隔、阻尼、旋转与外部驱动，在本机整数
算术中计算完整 backward-Euler 状态转移；host 不提供预计算的转移矩阵或
下一状态。它仍是一个参数固定的 PRED 推理算子，尚未构成一般 PRED 学习、
自动细胞分化、全原生 Agentd 或 RSI。

## 已闭合的功能切片

| 项目 | 结果与证据 |
| --- | --- |
| 实际编译 | 原固定 B3 HIA 编译器首次构建通过；产生 ELF 对象，再由系统 linker 链接 |
| 状态与时间算术 | Q24 状态、Q8 时间/参数、Q12 驱动；全部实际转移由 HIA 执行 |
| 有界性与溢出范围 | 合同给出半径 8 的不变球、正阻尼下界、整数误差递推与逐项 signed64 界 |
| 单步独立数值核对 | 33,032 个成功坐标逐一等于独立 Fraction 二元消元结果 |
| 无效输入 | 44 次拒绝保持所有 buffer 零写，包括第 512 块才非法的情形 |
| 不均匀时间 | 256 步、6 个块、系数分段变化、零时间与最大间隔混合；1,536 个向量误差检查通过 |
| 冷恢复 | 第 97 步导出 checkpoint，新进程执行余下 159 步；每个状态字节、游标和时钟一致 |
| 连续时间的区别 | 80 位控制实验分别记录定点误差与 backward-Euler 离散化误差 |

合计 **1,524 次真实 native 调用、40,058 个成功输出坐标、44 次拒绝**。
其中单步资格化 86 次，轨迹和 ODE 控制父进程 1,279 次，冷子进程 159 次。
这些是功能资格化样本数，不是学习样本、统计独立重复或性能基准。

## 已冻结的模型与 ABI

方程为 `dh/dt = (-lambda*I + omega*J)h + v`，
`J=[[0,-1],[1,0]]`。选择 backward Euler 的有理式，使时间和参数的实际
算术留在 HIA 内。完整公式、证明与 byte ABI 见 [CONTRACT.md](CONTRACT.md)。

`f0(source, output, workspace)` 的 native wrapper 接收三个 pointer/length 对。
source/output 均为 `n` 个小端 `<ii>`；workspace 为 `<QQ T,n>` 加 `n` 个
`<Hhhh L,O,Ux,Uy>`。成功返回 `8*n`，拒绝返回 `0xffffffff`。

- `1 <= n <= 512`；每块状态二范数不超过 8，使用 Q24。
- `dt=T/256`，整数 `T` 范围 `[0,512]`，正时间分辨率为 `1/256`。
- `lambda=L/256` 范围 `[1/4,2]`；`omega=O/256` 范围 `[-3,3]`。
- 外部驱动每坐标为 `U/4096`，范围 `[-1,1]`。
- 所有输入先完整验证，之后才写输出；source 和 workspace 保持不变。
- `dt=0` 继续验证状态与参数，然后逐字节返回原状态。没有 clip 或 projection。

半径 8 来自受驱有界性。每个正时间步的实数输出距离球边界至少 `2/1025`，
而二维 Q24 舍入误差小于 `1/2^24`，因此无需裁剪。证明以同一组已量化输入
为前提，不能扩展为任意未量化时间或驱动的误差保证。

## 数值与冷恢复

轨迹最终时钟为 31,360 ticks，即 `245/2` 个模型时间单位。误差针对相同
量化输入的**未舍入 backward-Euler 轨迹**，逐步用 Fraction 计算平方二范数，
与精确递推界比较。

| 指标 | 结果 |
| --- | ---: |
| 最大实际向量误差 | `1.3457158699082317e-7` |
| 该轨迹中最大的递推上界 | `6.16672312784144e-7` |
| 所有允许正步长的保守统一界 | `1025/16777216` |
| exact squared-error checks | 1,536 |
| 冷恢复后缀 | 159 步 × 6 块 |
| 冷后缀差异 | 0 个状态字节、0 个游标、0 个时钟 |

checkpoint 保存 Q24 状态、游标、累计 ticks、库身份和冻结计划身份。新进程
只从 checkpoint 开始调用原生库，未重算 checkpoint 前的状态。累计时钟与
游标由 host 管理；每个时间间隔参与的状态转移算术由 HIA 执行。

固定 ODE 控制使用 `lambda=1/2, omega=1, v=(1/4,-1/2), h0=(2,-1)`，
总物理时间为 2。每层细化执行其全部真实 native 步骤，逐步用独立有理数
消元核对。80 位复数闭式解仅用于外部验证。

| 步数 | dt | 未舍入 BE 与 ODE 距离 | native 与未舍入 BE 距离 |
| ---: | ---: | ---: | ---: |
| 1 | 2 | `0.7424838246` | `0` |
| 8 | 1/4 | `0.1761725969` | `2.8776993e-8` |
| 64 | 1/32 | `0.02534502854` | `1.1233781e-7` |
| 128 | 1/64 | `0.01281136015` | `1.8914437e-7` |
| 256 | 1/128 | `0.006440952148` | `3.0259945e-7` |
| 512 | 1/256 | `0.003229364912` | `5.2210602e-7` |

最后三个 BE 离散误差比为 `1.9783、1.9890、1.9945`，落在预设一阶细化
控制区间。最细网格仍有约 `0.00323` 的离散误差，明显大于定点误差。
因此不能称本算子为精确连续时间解，也不能声称分割间隔保持同一输出。
该控制只验证固定 ODE 夹具，没有推断下游任务收益。

## 构建、来源和复现

基础研究仓库提交：`8b1b030c3f6e36006630bf2e2491d58f3a5634cc`。
compiler 固定提交：`ef784f65c50bcc3c72ffffbb715caadcf0f96b44`。

| 工件 | SHA-256 |
| --- | --- |
| B3 image | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |
| 生成 HIA 源 | `a9e74e318b19f5c6c8ee0367184856069dc51935781194e6713c212ac009eba2` |
| ELF object | `8fb4db042f4bafea03499b1d4fce24df174ce4c959ab228cc4c97d309af23c6b` |
| `libtemporal_be_q24.so` | `d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3` |

库大小 21,288 bytes；ELF 只有入口 `f0`，没有外部重定位或未定义符号。
数学证明针对合同内整数公式，有限 native 测试核对实际库；二者并不等于
编译器全路径形式化证明。本轮没有重新宣称全编译器资格化。

外部证据根：`/workspace/scratch/1d6dbe589671/continuation_20261220/hia_temporal/`。
其中 `build-v1/`、`one-step-v1/`、`trajectory-v1/` 保留原始构建、预先冻结的
计划、调用前后转录、冷子进程、源码快照与命令。首次构建及两类资格化均
直接通过，没有覆盖失败结果或通过重复运行挑选结果。

三个入口使用本仓库路径，所有输出必须是不存在的新目录：

```bash
python -B research/seven_cell_audit_20261220_continuation/hia_temporal/build.py --compiler-root /workspace/scratch/1d6dbe589671/hepta-compiler --bootstrap /workspace/scratch/1d6dbe589671/hia_review/bootstrap-v2/B3.image.bin --output /fresh/build
python -B research/seven_cell_audit_20261220_continuation/hia_temporal/verify_one_step.py --build /fresh/build --output /fresh/one-step
python -B research/seven_cell_audit_20261220_continuation/hia_temporal/verify_trajectory.py --build /fresh/build --output /fresh/trajectory
```

构建、单步资格化、轨迹资格化约耗时 2.55、5.53、3.49 秒，是本机总耗时
观察，不能解释为 native 性能基准、数小时优化或 GPU 实验。此有界整数小
算子在本机 CPU 资格化，未占用或声称使用 Colab/Kaggle。

## 后续研究边界

正阻尼下界让状态有界，也禁止无衰减记忆；Q8 时间限制最小间隔；backward
Euler 在粗网格改变旋转相位和衰减。下游模型须在这些约束下选择 encoder、
驱动、readout 与训练目标，再通过独立任务和预算对照评价。此内核可作为有
身份绑定的 frozen PRED stateful profile 接入既有 population/sessions。
它本身不学习阻尼、频率或细胞耦合，也不决定何时分化。本文件只报告内核
切片；后续 population 接入须以其自己的资格化为证据。
