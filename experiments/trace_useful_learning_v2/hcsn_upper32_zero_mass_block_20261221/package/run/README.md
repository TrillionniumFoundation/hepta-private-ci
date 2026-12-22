# 零质量块诊断：待执行源码候选

本目录实现已独立复审的固定数学协议；冻结时尚未运行。取得源码复审后，仅以 `python3 run_once_v1.py --run-frozen-once` 启动一次。输出为独立 create-only `execution-v1`，保留全部候选和失败。

原计划目录：`/tmp/hepta-upper32-zero-mass-block-plan-d01ae8c518bc-v1/`。其 freeze SHA `76c36677ab0a84efac886c0c02a93f0488daf7e88b60332a744fa7fd3638bad6`、推导 SHA `d2c1d6225b04691e0fa2cde701edb912e8caa3bc2d1bb16e9540a1ee5c5f7fb6`、协议 SHA `e4d49583ff8b7712789a7e6b1f217ceb436d69ae3c6bd7f90e885136d4763dc0` 保持原字节。

`block_diagnostics_v1.py` 保持 8 候选、32 样本、4 upper、80 步；区间仅为已冻结的 7 个。两份旧 `deposition/transition_action` 函数从已通过的 v2 核心原字提取。相同起点共用前缀，仍逐步保持原反射与释放的加法顺序；没有新 native forward/law。

P 的存储方向是 `[interval,sample,cell,input_basis,output_state]`。每一 basis 行对应数学 P 的一列；dense action 的收缩指标以这个方向计算，不把行随机与列随机混淆。

`OUTPUT_SHAPES.json` 给出全部 NPZ 数组的实际形状、dtype 和未压缩字节。`boundary_valid` 标记每种分块的有效边界；其余预分配位置是填充零，不作为结果统计。`bounds_z` 与 `bounds_e` 的首轴分别为 mixing 与 no-contraction，后者系数为 max(1,delta)。`delta` 首轴为 plain 与 projected。见证列始终保存原 P 的列；projected 列按原冻结协议从其质量构造。

完整 dense 矩阵只在内存中保留当前 reference 或 candidate 的 7 区间，不输出全部矩阵。输出包含矩阵 hash、最大化列对、原始见证列、全部列质量与行极值、必要块向量/质量/范数、三种分块的有序重构和边界界值。

无 feature/CE 判定，无联合反馈收缩声明。所有新系数、g、块 u 和端点质量使用已保存轨迹，只作 posterior binary64 诊断。reference 系数的程序依赖边界仍遵守原推导，不能忽略 prospective 方程的 DeltaT*e。

运行前核所有 pins 和至少 512 MiB 空间；核心单 CPU、180 CPU s、240 s wall、2 GiB 地址空间、总输出预算 64 MiB。外层 265 s 仅用于异常退出收集，核心限制不变；独立保存 stdout/stderr、exit 与子进程成本。没有自动重试。
