# 有界 Uniform 联合矩观察器

本增量接续 c7828c2 的八步 Fraction 精确参考，提供固定 float64 数组和最长 512 步的因果候选。完整递推、条件误差推导及独立源码审查见 `INDEPENDENT_REVIEW.md`；每次资格变化见 `QUALIFICATION_HISTORY.md`。

## 状态和算法

八个假设覆盖正常／漂移、IID／shared nuisance、mixed／HOLD-suffix。每个假设的每个固定 bin 保留七个联合质量：密度质量，以及 first/latest 两槽各自的有效概率、一阶矩、二阶矩；另存 log 假设权重和步数。

每步先合并所有事件／坐标的 Uniform 似然 kink，分段对完整坐标似然乘积做三点 Gauss 积分。d≤4 的多项式在实数算术下可精确积分；float64 仍有舍入误差。IID 每步重铺 nuisance，同时保留该假设目标边际；shared 保留各 bin 的目标关联；HOLD-suffix 首步使用 mixed 先验，第二步起仅 HOLD。外层按各假设的 evidence 更新权重。word 坐标得到的共同 Q^d 缩放在后验中约去，返回 log evidence 减去 d log Q。

| bins | 八假设数组 bytes | 加八字节步数 |
|---|---:|---:|
| 2 | 960 | 968 |
| 16 | 7,232 | 7,240 |
| 64 | 28,736 | 28,744 |
| 128 | 57,408 | 57,416 |

开发报告计数组 bytes；候选 `state_bytes` 另加步数。二者均排除 Python 对象、模型常数、临时工作区与实验轨迹，不能视为总峰值内存。

## 准入和近似范围

State 绑定 version、bin 数、最大步数和完整假设配置。入口检查 float64、形状、finite、有效 log 权重、归一化质量、两槽有效概率相等及矩锥：`0<=v<=p`、`0<=s<=v`、`|m|<=v`、`m²<=vs`。绝对容差为 3e-12，不静默裁剪。错误、无可表示 evidence 和预算耗尽均拒绝，旧不可变状态不变。这不是持久 codec 或合法前驱证明。

七量精确闭合有限 bin 代理模型及当前可分离二次风险；对原 shared 连续模型，它会丢掉 bin 内 nuisance 与历史目标的相关性。两步的 E[L1 L2] 通常不等于 E[L1]E[L2]。精确积分不能恢复已被投影删除的信息。log 权重只保护假设层，bin 内质量仍可能下溢。

若真实与近似 evidence 均有已证下界 zeta，条件 TV 传播可使用 `delta_t <= min(1, 2L_t/zeta_t * delta_(t-1) + eta_t + epsilon_t)`。本实现未在线给出这些可用误差界；Uniform 支持有零值，不能据八步参考声称所有 512 步后验精确。

当前风险的二阶矩为各动作共同项。若每槽有效概率和一阶矩误差有界 d_v、d_m，排序误差可取 `sum(d_v+2d_m)/10`；近似最佳与次佳 gap 大于两倍此界可保证当前动作。不同策略的 own-state 会分叉，因此这不是有限时域总 regret 结论。

## 短资格与云端开发

当前 source `76ac65c...` 的最终本地资格为 128 次 prefix 对照、12 项拒绝全部通过。对照包含 log evidence、profile、事件概率与六矩。第一步及全 IID 情形采用 2e-9 阈值；shared 后续误差逐项报告。原 `259ef...` 源及四份旧／新资格产物均保留。

指定一维八步 shared 例子中，最大矩误差为 B=2 的 0.1244633、B=64 的 0.000179079、B=128 的 0.0000447760；这是有限例子的实测，不是普适单调性或统一界。

`PROTOCOL.json` 在首轮执行前固定长开发 D：两个种子、六家庭、每流 512 步、B=2/16/64；每观察器共用给 MAP、0.100 HOLD-margin、myopic own-state risk，另保留冻结 Gaussian 同三策略。所有动作固定后才评分真值。Uniform 使用声明生成常数，Gaussian 使用已拟合参数；模型和实际成本不同，不能推出同预算架构或训练优势。

云端结果、完整轨迹、日志和独立重放另存；即使任务损失较好，E 仍为零。没有新拟合，native calls 为零，MEM calls 仅为投影。HIA 仍需独立固定数值格式、状态 codec、log/normalization、异常语义及实际 owner 接入。

## 复现

保留仓库相对目录及 NumPy/SciPy，从本目录运行，使用新的输出路径：

```bash
python3 -B qualify.py --output /tmp/hepta-bounded-new-qualification.json
python3 -B development.py --output /tmp/hepta-bounded-new-development
```

runner 核对固定协议与源文件身份，失败时保留错误和部分轨迹。重复开发运行不构成独立未来 E。
