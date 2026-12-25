# 同预算 generic 冻结特征的解析读出诊断

## 结论与实验身份

固定原始隐藏权重，只拟合相同的 25 参数仿射读出后，两个 generic 架构也在指定新合成群体上达到低 FP64 误差。`generic_force` 在六个配对群体上的误差均低于同样选择读出的冻结 HCSN；`generic_rewards` 的结果有高有低。因此本实验不支持把此任务的低误差归因于金融解析特征独有的能力。它也没有证明两种 generic 方法在部署精度、其他任务或更大网络上占优。

该实验在 primary 及 HCSN 读出控制的结果已被观察后提出，针对固定 lambda=.01 压抑小幅特征信息的具体问题。它是后续诊断，不是原 primary 独立预注册的新增臂。完整规则在 `PROTOCOL.md`，封存模型及结果在 `generic_run_completed/`；原资源失败在 `generic_run/` 保留。

## 相同条件

只使用原 `task_run` 保存的 128 训练、64 验证样本及六份 `initial_*` 权重。`model.py` 和 `experiment.py` 未修改。每个模型固定 240 个隐藏参数，保留 8 个单元共 224 个状态标量（216 个 simplex 自由度），仅拟合 24 个读出系数及一个截距。

`generic_rewards` 保留金融力场，将活动奖励改为 x/M 与 (x/M)^2；`generic_force` 同时将力场改为 H=x。没有额外标准化、中心化、白化、读出交互项或隐藏优化。

对固定 lambda 网格 `[0,1e-5,1e-3,.01,1]`，目标均为 sumSSE 加 lambda 倍非截距权重平方范数。求解器是相同的增广 `numpy.linalg.lstsq(rcond=None)`。验证 half-MSE 的首个严格最小值决定唯一候选。**六个候选均选择 lambda=0**，不是从新群体分数选得。

六个选中头和六份完整网格诊断 archive 在任何本实验 fresh 数据生成之前共同封存，candidate-seal SHA256 为 `edd8a04e59384978f6014433847fd78fdbaa158764491e36bf649fda1a42c0fd`。另一个 precision 实验也在此封存完成后才生成这些群体。没有二次拟合候选。

## 固定新群体的 FP64 结果

模型种子 65201/65203/65209 分别对应 ID RNG 65321/65323/65329，OOD 对应 75321/75323/75329，每群体 1024 episodes。OOD 只把 a、b 两个消息通道及目标乘以 1.5，其他调度与 query 不变。两组架构和 HCSN 使用完全相同的六个群体。

| 模型种子 | 群体 | HCSN 金融特征 | generic_rewards | generic_force |
|---|---|---:|---:|---:|
| 65201 | ID | 8.41708107e-06 | 1.53112508e-05 | 5.71440429e-06 |
| 65201 | OOD | 0.000316499569 | 0.000239975114 | 0.000232131193 |
| 65203 | ID | 3.09108667e-05 | 2.7807103e-05 | 4.57135597e-06 |
| 65203 | OOD | 0.000525992127 | 0.000804900064 | 0.00028473278 |
| 65209 | ID | 1.64937613e-06 | 8.47602535e-06 | 9.9047486e-07 |
| 65209 | OOD | 2.46763581e-05 | 3.59299056e-05 | 1.12223222e-05 |

表中 HCSN 列取自独立 precision 制品中 `origin=head, method=frozen_ridge_selected, precision=float64` 的固定候选。没有把其等价的 query-origin linear 条目再次计为独立证据。六个群体的 x/target 已在两个实验间逐数组 `array_equal`、dtype、shape 和原始字节 SHA256 复核，全部一致；它们是同六个群体，不是两批独立 holdout。全部 18 个表中误差均从保留预测重新计算核对。

`generic_force` 的六项 FP64 误差均较低，说明在这个有限任务、特定冻结初始化与同一仿射头合同内，金融力场/奖励不是取得低误差的必要条件。`generic_rewards` 六项中两项低于、四项高于 HCSN，不能给出一致排序。该比较没有配套更广任务、多模态表示、能耗或现代序列模型的证据。

## 数值条件必须随结果保留

| 种子 | 架构 | design 数值 rank | design 条件数 | 最大头系数绝对值 |
|---|---|---:|---:|---:|
| 65201 | generic_rewards | 25/25 | 4.90903e+08 | 1.58153e+06 |
| 65201 | generic_force | 22/25 | 3.97282e+14 | 1.59476e+10 |
| 65203 | generic_rewards | 25/25 | 6.44326e+08 | 428622 |
| 65203 | generic_force | 23/25 | 9.40442e+14 | 2.57371e+10 |
| 65209 | generic_rewards | 25/25 | 2.61541e+08 | 226327 |
| 65209 | generic_force | 23/25 | 1.64417e+14 | 5.64051e+09 |

条件数来自未正则训练 design 的完整奇异谱；rank 使用与默认最小二乘截止尺度相符的 epsilon×max(shape)×最大奇异值。各 lambda 的增广谱和求解器返回 rank 另外保存，不能把它们与原 design rank 混为一谈。

尤其 `generic_force` 依赖约 10^10 量级的系数和约 10^14–10^15 的条件数。小 FP64 MSE 没有消除该数值条件。此次没有运行 generic 的 FP32 条件，因此既不能宣布其低精度稳定，也不能把未测量的 generic 结果写成已观测部署失败。冻结 HCSN 的实际 FP32 结果应由其独立 precision 报告陈述。

六个 generic 的 lambda=.01 验证 MSE 约为 0.254–0.300，而被验证选择的 lambda=0 验证 MSE 约为 1.44e-6–2.02e-5。完整网格权重、训练和验证预测均保留，支持核查正则化解释；没有用原 test 或新群体选择 lambda。

## 运行、资源失败与恢复

fit 阶段成功，随后第一次 evaluate 在保存首份 `fresh_id_65321.npz` 时遇到 `OSError: [Errno 28] No space left on device`。原 access marker、零字节 partial 和 `EVALUATION_RESOURCE_FAILURE.json` 保留。代码顺序及失败位置表明该尝试已生成首个 ID RNG 数组，但尚未执行任何候选的 fresh inference、未计算任何 fresh 分数。

依据明确的 `HOST_PATH_AMENDMENT.json`，只把原六候选、网格 archive、FIT 与 seals 原字节复制到 `/tmp/hepta-hcsn-20261205/generic_run_completed`，使用未改源代码完成评价。没有重拟合、换 seed 或选新候选。首个 ID 群体的同 seed 再生成是资源恢复，**不是新增独立 holdout**。输出路径改用 tmpfs，序列化计时也相应属于 tmpfs 条件。原失败未覆盖。

成功 fit 为 3.793984531 秒，恢复完成的 evaluate 为 46.089047421 秒，合计 49.883031952 秒，均为程序 imports 之后的实际墙钟范围。它们包括各阶段记录的操作，但不包含方法开发、最初失败进程的未保存墙钟、恢复复制或发布操作；不能称整个研究生命周期成本。该轮 CPU 与其他工作共享，不使用这些数值作架构速度排名。

12 次 fresh FP64 forward 的最大质量守恒误差为 1.5543122344752192e-15，最小状态为 0，没有 clipping 或重新归一化。六候选隐藏参数均与原初始化逐字节相同，隐藏 optimizer steps=0。

## 制品和复核

- `generic_run_completed/FIT.json`：全部 30 个 lambda 解的指标、rank/谱/条件、系数尺度和分项时间。
- `*_fit_arrays.npz`：每个 lambda 的全部 25 个权重、训练/验证预测、24 维特征及选中索引。
- `*_frozen_ridge_selected.npz`：六个固定模型完整参数。
- `EVALUATION.json`、`fresh_*.npz`、`*_prediction.npz`：六个数据群体及 12 个预测、最终特征和状态样本。
- `INTEGRITY_CHECKS.json`：候选身份、全部网格预测和验证选择、12 个 fresh MSE、六群体跨实验同一性均通过；该复核没有新拟合、数据生成或模型 forward。
- `HOST_PATH_AMENDMENT.json`、原失败 receipt：完整资源恢复边界。

`verify_artifacts.py` 可以只读取这些已保存数组复核。若重新运行模型研究，须使用新的输出目录；不得覆盖原失败或当前唯一候选来伪装一次原始成功运行。
