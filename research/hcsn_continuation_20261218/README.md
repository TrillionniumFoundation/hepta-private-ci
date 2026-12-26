# HCSN 后续推进：可恢复状态、因果反馈与可识别学习

接续分支 `research/hcsn-moving-boundary-20261218`，基线
`665bc25d58735ef0386a850aac973df9d71dc903`。该分支已经包含
`moment_risk` 的 q=0/极小 q 资格和 `coupled_boundary_bp` 的离线两层 BP，
其结果文件比旧 SYNTHESIS/PR 汇总更新。本轮保留这些历史记录，直接处理新增缺口。

## 已完成的推导与实际运行

| 模块 | 本轮结果 | 可核验入口 |
|---|---|---|
| 流式完整状态 | 78 项资格通过；密度、不应期队列、计数和边界一起保存/恢复并反传 | [streaming_renewal](streaming_renewal/RESULTS_ZH.md) |
| 因果边界网络 | 旧时刻消息同步控制下一段边界；192 个坐标差分最大差 4.412e-10 | [causal_network](causal_network/RESULTS_ZH.md) |
| 实际 T4 | 44 项 CPU/CUDA/独立伴随对照和 6 项配对计时；原始文件已收集，运行资源已释放 | [native](native/README.md) |
| 可微共享核 | 第二次 T4 冻结作业 133/133 项通过；N=16、batch=32 新增分配峰值从 683,128,832 降至 19,198,464 字节，绝对峰值从 750,249,984 降至 86,319,616 字节 | [独立原始复核](causal_network/FACTORIZED_RAW_REVIEW_ZH.md) |
| 仿射完整再生闭式解 | 计数、强度、方差、完整密度及质量有限和；连续不应期梯度；33 条原始记录全部完成 | [affine_renewal](affine_renewal/RESULTS_ZH.md) |
| 连续时间误差 | 常系数精确空间下，原延迟递推的全时间值/物理灵敏度界；66 条固定资格通过，1024 步强度最大差 1.222e-15 | [continuum_time](continuum_time/RESULTS_ZH.md) |
| HAR 解析层 T4 资格 | 203 个参数点、四种分类器；独立复算 2,436 个值与 9,744 个梯度分量，80 项审查通过 | [资格结果](task_benchmark/QUALIFICATION_RESULT_ZH.md) |
| 当前控制器直接辨识 | 14 个未知参数，无噪声最大误差 7.736e-14；有噪声面板和全部九组 32 步 Adam 保留 | [controller_learning](controller_learning/RESULTS_ZH.md) |
| 原始四通道物理校准 | 两次事件子域唯一逆解；80 点恢复最大误差2.754e-14，256个逆导数分量通过；400个噪声观测及稀有事件拒绝保留 | [affine_identification](affine_identification/RESULTS_ZH.md) |
| 旧 ODE 的边界观测学习 | 14 个面板、噪声/可识别性/新初态外推；21 个参数的条件恢复 | [boundary_learning](boundary_learning/README.md) |
| HIA 实际原生 primitive | Q31 质量传输与实数影子状态 VJP，330/330 原生返回/受控 abort 符合预期 | [native](native/README.md) |

仿射解析模型与一般因果有限网格有不同接受域。前者现在能对连续不应期求导，
后者仍采用固定整数延迟。直接识别的监督是完整内部边界，语义标签本身没有提供
这些中间目标。已经有条件闭合的项与全模态目标之间的差距见 [BLOCKERS_ZH.md](BLOCKERS_ZH.md)。

## 当前推进

`task_benchmark` 已冻结 subject-disjoint UCI HAR 原始惯性信号实验：标签监督，
同一输入划分和预算，比较仿射解析 encoder、GELU、明确配置的 LIF、Transformer
及冻结特征直接 readout。源与协议已发布于 `f4dc8da7`，T4 无数据资格和独立
复算已完成；三个种子的执行包发布于 `3e03a4b5`。首个种子在下载官方大文件时
触发运行时单文件大小限制，尚未进入科学训练，失败产物保留且运行时已释放。
当前正在接入正式支持的数据输入路径，保持数据身份和科学协议。最新权重编程文献、直接解和成本含义见
[权重编辑更新](WEIGHT_EDITING_UPDATE_ZH.md)。

因果传输的零漂移核分解已经保留扩散参数的完整梯度并通过原始 oracle、暖态、
分块组合和 42 对成本检查。增量图存储由 batch/time 重复空间矩阵改为共享空间核；
实测六个时间比中位数为 0.9663–1.0558，当前主要收益是内存。接受域、逐项记录
和[结果图](causal_network/factorized_resources.png)一起保留，未外推为任务质量或普遍速度优势。

全仓清单和原研究前沿见[原综合报告](../hcsn_moving_boundary_20261218/SYNTHESIS_ZH.md)。
本轮 main 增量核对至 `14454b96147fb56f24b9ac83fc61c0b08a2cc6d7`，见
[主线增量](audit/MAIN_DELTA_ZH.md)。研究分支发布与 main/生产采用分别记录。
