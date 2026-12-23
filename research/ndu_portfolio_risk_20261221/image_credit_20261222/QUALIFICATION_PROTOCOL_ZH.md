# 原目标不变的条件信用资格：固定协议

本资格验证已冻结的 `proposal_masses.py`、`conditional_credit.py` 及 A2 正向 surrogate 视图；不优化参数、不选择 checkpoint、不读取新的验证或测试数据。目标仍为同一原联合质量减完整路径费用，critic 仍采用原 OCE 的独立参数部分梯度。

## 1. 两个不同的参照对象

- `ideal_p`：在理想分类 law 下，条件估计均值对照旧 `JointLowCost.tree` 的完整 320 叶目标梯度，模型与 critic 参数分开停止梯度。旧 softmax 与新 exp(log_softmax) 只按下述数值容差比较，不称逐位同一 law。
- `midpoint_q_integrand`：对实际 F64 归一化 CDF 的 Q=2^52 中点格点逐区间计算 q；用 q 加权旧的 direct + p-score 积分项。q 全部 detach，故不是 q 目标的解析导数，也不消除原积分项相对理想 P 的格点偏差。
- 同核条件期望的精确均值恒等式是数学结论；反事实 batch/GEMM 可能改变 F64 舍入。本次两个 profile 均只由固定参数/输入与下述固定容差资格支持，不宣称程序任意 batch 的字面 F64 精确均值保持。
- 资格分别保存两种均值与全部 22 参数张量。不能以两者接近把它们合并为一个无偏结论。训练注册接口仅接受 `iid_grid + midpoint_q_integrand`；其他四种组合拒绝。
- 生成仍是 target-blind 的旧 selected path。正确标签只在原路径完成后用于条件信用计算；没有用标签改抽样概率、路线或已付路径费用。

## 2. 固定输入与模型

复用旧 512 行训练数据、原 generator/actor NPZ，以及 8207_lhs_zero 的 initial 和 step600 参数快照；所有五文件按 bytes/SHA 冻结，绝不读旧 optimizer 数组来更新参数。两个输入固定为原诊断实际见证行 357/8，label 为 7/9；这是事后诊断样本，不是新 holdout。每个快照包含模型 18 张量/14,471 坐标和独立 critic 4 张量/4,161 坐标。

每个对照重新构建独立实例、加载相同参数；constructor 置于 fork_rng 中恢复全局状态，不共享可微中间图。reference 采用冻结旧 model/tree，候选只在资格中用旧 forced API 展开 320 条完整历史。正式条件信用入口从不调用完整树。

## 3. 预声明范围

| 部分 | 固定数量 |
| --- | ---: |
| Fraction 记录 / 命名检查 | 52 / 147 |
| 数值格点案例 / 明确拒绝 | 20 / 8 |
| 训练 profile/scheme 拒绝 | 4 |
| 快照 × 输入 × beta | 2 × 2 × 3 = 12 |
| 两种参照 profile | 24 |
| 全参数张量比较 | 24 × 22 = 528 |
| 完整梯度调用 / 额外图像块 VJP | 48 / 24 |
| 旧完整树前向 / forced histories | 12 / 11,520 |
| 真随机回放案例 / 新旧实际路径 | 4 / 64 |
| optimizer updates | 0 |

Fraction 使用直接中点枚举与端点计数两个算法；共享 theta 的有限核用 Dual 直接微分完整联合 law，对照条件残差公式。保存稀有图像事件、错误地替换 indicator、格点 p-score 偏差等负例。这个小核不代替真实 Torch 梯度资格。

## 4. 全梯度与资源核对

每个 full-law 对照先保存 candidate/reference 全 22 梯度 NPZ，再逐张量逐坐标检查 `abs(error) <= 2e-9 + 2e-7*abs(reference)`。容差预先覆盖旧 softmax/new log_softmax、不同批次矩阵运算及 exp/expm1 的舍入；不在结果出来后放宽，也不称这些容差已通过。

旧 P 的 mass/payoff 使用 atol=2e-13、rtol=2e-11；T-first 图像分量的事件概率一致允许 3e-13。该分量的条件方差非负及不超过原方差允许 2e-10*(1+abs(original_variance)) 的舍入余量，保留实际有符号值。完整模型/critic 的降方差没有断言。

每个 forced 候选实际 4,029,760 sampled MAC，200 个 T 前缀各追加 5,216 MAC，共 5,072,960；不得把额外演员/图像计算写成免费。全部均值资格 generator+actor 前向为 177,865,344 MAC，critic 前向为 47,604,096 MAC。每个新/旧随机回放另外实数登记 Work.calls，严格分开部署 ledger、训练共享 draft 和条件信用开销。

图像分量的 variance×cost 只作 IID 单 draw 的 MAC 诊断，费用包含 critic 与条件后缀，既不替代实际 wall/backward，也不外推全模型或四 draw 的吞吐。反向 MAC 未知；分别记录前向、完整反向、额外 VJP 实际时间。

## 5. 原路径与随机状态

随机回放用两个已声明快照、iid_grid/lhs_grid、每例两个固定输入 × K=4。新旧 sampler 从相同独立 Generator 初态开始；旧模块仅在资格内临时包裹 rollout 来保存返回值，finally 精确恢复原函数对象，不改其参数或执行语义。比较整个 path 的每个字段/行映射以及 leaf、route、return、完整 logp、MAC、格点 cell 和 RNG；保存四个 tensor/RNG NPZ。实际调用数量中同时计入新旧各八条路径。

条件后缀构造后再次检查原 payload、费用、logp 和局部/全局 RNG 未变。LHS 只用于回放兼容检查；本轮不从相关 lanes 使用 LOO，也不因此宣称 variance 降低。

## 6. 产物、失败与身份

成功内层保存 FRACTION.json、BOUNDARIES.json、MEANS.json、SAMPLING.json、gradient_checks.jsonl、24 梯度 NPZ、4 随机回放 NPZ、RESULT.json、MANIFEST.json（34 payload，manifest 排除自身）。每个梯度比较先保存原数组；发生首失败停止、不调容差补跑；保留 traceback、当前 case/已有 Fraction 记录/最后矩、可取得的 partial Work，以及已落盘原件。若 forward 在返回 Work 前失败，不虚构缺失的部分轨迹。

科学目录是普通非链接文件的精确闭包：15 Python、四文稿、五 NPZ 和 SOURCE_FREEZE.json。入口在导入任何候选/数组之前验证源、输入及 PLAN，首末再次核对。固定 Python3.14.4 / Torch2.14.0+cpu / NumPy2.3.5，单线程、确定性算法；旧科学文件不改。

本协议仅限定科学合同。独立 owned 外层须在导入前核实际 runtime/执行源与科学 freeze，取得真实 child wait、ECHILD 和上游终态/完整流，才可称这次资格完成。实际部署 NDU、learned uniform 风险覆盖、自然多模态效果和新 fit 结果均不由本资格推出。
