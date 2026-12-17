# 直接权重编辑与固定梯度对照：独立复核

## 可写结论

在已暴露的两个有限世界、792 个枚举状态和同一冻结特征表示上，直接 LP
求解与一套事先固定的 FISTA 配置都找到了满足相同 651 条动作可行性约束的
候选。二者从同一个 joint 模型出发，只修改三个 continuation 读出的 147 个
float64 参数位置。LP 实际改变 11 个位置，FISTA 改变 147 个位置；其余所有
模型字段精确保持不变。两个 native response 的 792 个动作、状态记录及
cohort_quality 完全相同，只有 candidate scores 不同。

这证明本例的固定特征动作修复可通过直接约束求解实现，不需要该任务上的
梯度迭代。它没有证明全网络 BP 可被替代，也没有证明独立用户、未知环境或
foundation model 训练能按同一比例加速。

## 独立核验了什么

复核输入根目录为
`/workspace/scratch/764c601b28c4/analysis/ndu-retention-edit/`。
原始文件未修改。独立算术结果：
`/tmp/hepta-ndu-direct-gradient-independent-review.json`。

- 主 PLAN SHA、梯度 PLAN 引用的主 PLAN SHA、约束 gzip SHA、原 compiler
  SHA 及梯度算法 SHA 全部匹配。
- 实际 NPZ 中的起始 head 与 joint 原模型逐元素相同；651 × 147 个 A 系数、
  向负无穷舍入的 internal RHS、精确 final RHS 均与 LP 约束逐项匹配。
- 对最终落盘的 JSON 权重重新构造精确有理数 delta，独立计算所有 651 条
  约束、L1/Linf、改变参数位置及非 head 参数不变性。
- 对两份实际 native response 重新按约束中的竞争动作比较 score 字词的
  精确有理数差值，并核对原生策略、状态身份和完整质量对象。
- 两份 response 的 source_identity 相等，original baseline SHA 相同；
  与各自最终候选文件的 SHA 也一致。

| 指标 | 直接 LP | 固定 FISTA |
| --- | ---: | ---: |
| 可训练参数坐标数 | 147 | 147 |
| 实际改变 float64 参数数 | 11 | 147 |
| L1 delta | 0.08512871924524282 | 0.17736899222412342 |
| Linf delta | 0.02741448866418693 | 0.005492058903349785 |
| 最小精确 affine margin | 1.9073486312779952e-6 | 1.7432432915639913e-6 |
| 最小 native score-word margin | 1.9073486303700093e-6 | 1.7432432915659435e-6 |
| 要求的 final margin | 9.5367431640625e-7 | 9.5367431640625e-7 |
| final margin 违反数 | 0 | 0 |
| 相同的原生动作 | 792 / 792 | 792 / 792 |

LP 候选 SHA：
`78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695`。

FISTA 候选 SHA：
`ee84d4568bb9de642c24e88c59e5f56bcc1e504a2e93759a093dbf41fec707f5`。

初始 joint 模型 SHA：
`1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7`。

## 不能混淆的口径

### 同可行性任务，不同目标函数

`compile_repair.py:135–140` 最小化 L1 delta，并把动作余量和范数预算放进 LP
约束。`gradient/gradient_train.py:100–102,141–156` 最小化平方 hinge loss，
通过投影执行同样的 L1/Linf 预算。FISTA 没有最小化 L1。因此可以比较是否
达到共同可行性验收，不应把二者写成同一优化目标的精确等价算法对照。

11 个改变位置是 LP 的实际结果，不是 L0 全局最优证明。HiGHS 返回 Optimal
也不能自动变成最终序列化权重的精确最小 L1 证书。LP 在双倍 internal margin
上有 19 个极微小正残差，最大约 1.53e-15；最终约定 margin 全部精确通过。
FISTA 双倍 internal margin 上有 2 个正残差，最大约 1.64e-7，最终 margin
也全部通过。这是不同余量的两个可行候选，不是逐参数相同的解。

FISTA 使用固定 Frobenius 上界 L=16、无 restart、每 1000 步检查一次以及
固定 residual <= margin/4 停止条件。50,000 步是这套配置的实际停止位置，
不是所有梯度算法、所有步长或最优预条件方法都至少需要的步数。共同最终
可行性标准比该停止条件更宽松，不能把“50,000 步”写成不可避免的 BP 成本。

### 原始内部时间的分母不同

原 LP 的 0.130233 秒是求解阶段；0.906907 秒的脚本时间还含输入读取与
约束构造、精确检查和部分落盘，但不含 Python/NumPy/SciPy import。
FISTA 的 2.716531 秒是迭代阶段；3.242600 秒的 run 函数时间包含它内部的
准备及精确检查，但不含外层 run_control 的读取、矩阵准备、NPZ 生成以及
最终候选 JSON 生成。两边都没有在这些数字里计算原模型训练、特征采集和
完整 native 资格验证。不能把 0.130 对 2.717 写成端到端或通用 BP 倍速。

原 LP PLAN 要求单线程、脚本确实强制一个 CPU affinity，但原运行没有保留
native threadpool 元数据，不能只依据 PLAN 把原数字称为已审计的单线程
运行。以下单次补证单独保留，未覆盖原记录。

### 信息、质量和推广边界

约束使用两个已暴露世界的状态/特征和已知反例；梯度计划在其自身运行前
固定，但 LP 候选当时已冻结。它不是对隐藏测试集或未知人群的盲法实验。
源码没有在梯度训练中读取 LP 候选权重；共享的是原始模型与构造出的约束。

native cohort_quality 比较的 original SHA 为
`d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c`，
并非这次修复的 joint 初始化本身。相对于 joint 恰好改变两个动作，与相对
原始 baseline 的价值增益，是不同的比较关系。native 质量对象还声明
declared_edit_cost=0、cost_independently_calibrated=false、
external_environment_authenticated=false、market_noninferiority=false。
因此同等有限域策略质量不等于真实学习成本已经回收，也不等于 PoUW 支付
或开放环境 WSP 已成立。

## 一次资源可审计的 paired replay

冻结计划：`/tmp/hepta-ndu-paired-replay-20261204-v1/PAIRED_PLAN.json`。
计划 SHA：`f48fbf85a220439d87e685de2e6c2284de99cfd16d8b7fc13d37415ffb7de73f`。
执行器：`/tmp/hepta-ndu-paired-replay.py`。
结果、全部子进程日志和 runtime metadata 都在同一 replay 目录。

两组原 PLAN 与三个原 Python 脚本逐 byte 复制到独立输出目录；未修改输入
pins、算法或超参数。两子进程在 import 前继承同一 CPU 0 affinity 和
OPENBLAS/OMP/MKL/NUMEXPR/BLIS/VECLIB 线程环境值 1。实际 pre/post OpenBLAS
threadpool 元数据均为 1 线程；两边 NumPy 2.3.5、SciPy 1.17.0。
各 child 设 12 秒 CPU 软限、13 秒硬限；实际总子 CPU 仅 5.790033 秒。

| 本次补证的计时 | LP | 固定 FISTA |
| --- | ---: | ---: |
| 进程启动至退出 outer wall | 1.834572325 s | 4.049515369 s |
| 由 wait 统计的 child CPU | 1.823610 s | 3.966423 s |
| 原脚本内部求解/训练阶段 | 0.136502726 s | 3.070062579 s |
| 原脚本记录的主函数范围 | 0.955814185 s | 3.623670688 s |

共同 outer wall 口径包括进程启动、imports、各自预处理和候选 JSON 落盘。
脚本工作范围仍不同：LP 构造约束，FISTA 读取同一个已构造约束；数学目标
也不同。因此这是两个固定实现解决同一有限可行性任务的一次观测，不能
用一次比值建立一般算法速度承诺。没有新 native 调用。

本次两候选 SHA 与原运行逐 byte 完全一致；共有约束 gzip SHA 也完全一致：
`d0d79ec790fb76fb2abd9d66b16927fbc954014a8f4417f67aff04612bf0bab9`。
因此本次补证可以引用此前相同字节候选的 native 读回，而无需再次运行模型。
所有原输入和原输出 hashes 均未改变。

## v2 参数实现的追加独立复核

v2 输入：`/workspace/scratch/764c601b28c4/analysis/ndu-two-law-edit/`。
独立结果：`/tmp/hepta-ndu-two-law-independent-review.json`。

计划 SHA `0a3a707c6c86f06f5cb4ca7c2d7431b54c9ce7fc24099a81f2a2ec3c0476ba8c`
与源码、冻结 witness、所有 inputs 均吻合。候选
`ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd`
确实仍以同一 joint 模型为父本，只改变 continuation head 的 39 个 float64
位置；非 head 字段精确不变。独立重建了全部 651 条动作约束及每个目标，
不只读取 RESULT 中的布尔声明。

- L1 = 10.37696303866121；Linf = 0.9686640084406043，均在冻结预算内。
- 最小精确 affine margin = 1.9073486313735393e-6。
- 最小 native score-word margin = 1.9073486310916543e-6。
- 原生 792 状态恰好仅改变 world 1 的五处：46/67 从 4 到 3，89/136/167
  从 4 到 1；其余 787 动作保留 joint 策略，完全符合冻结 PLAN。
- 这次独立检查没有求解、梯度训练或新 native 调用，约 0.556 秒。

此处只完成参数实现、约束及已有 supplied-law native 输出复核；两种 law 的
cost-only 全域 DP 结论由独立研究验证负责。冻结时只存在局部 WAIT witness
及全域 CALL 证据，后续全域 WAIT 证据应作为后来验证保留，不能回填为原
计划已知的先验资格。
