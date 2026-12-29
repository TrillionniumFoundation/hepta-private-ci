# 公开上游三项结果的独立数值复核

固定 [hepta-private-ci 的 9198f5af 快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a)。[输入清单](INPUTS.json) 覆盖 18 条公开路径、17 个不同 Git blob。只读取记录和数值数组，未执行上游脚本、调用外部模型、重训或修改任何源文件。

## 哪些东西可以用于编辑

| 模块 | 实际保存 | 能支持的判断 |
|---|---|---|
| [memory_utility_bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/research/cell_system_review_20261229/memory_utility_bridge) | 分布误差到效用界的条件推导、均值和方差总变差引理检查 | 可以给已校准的预测分布设计误差预算。这里没有给出该分布的实测校准误差，也没有 NDU 执行或新模型权重。 |
| [residual_hcsn_replay](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/experiments/multimodal_output_portfolio/residual_hcsn_replay_20261229) | 已有策略在指定流上的归一化早期和终期输出、根值、七维创新系数、有限梯度样本 | 可以复核固定服务响应与策略求值。上游使用固定驱动 0.825、初态 1/4 和 4/9，回放训练步与 actor 更新数均为 0。没有保存可恢复完整 Cell 的运行检查点或通用主干编辑结果。 |
| [conditional_replay_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/research/cell_system_review_20261229/conditional_replay_v1) | 已知上下文、5×4 决策矩阵、价值、七维 Z、晚期效用和整数分数 | 决策矩阵可以直接复放，也可作为有限控制对照。条件策略用闭式响应求值，未逐条再跑 Torch。没有新任务留出或模型写入证据。 |

四份可以重新读取的旧策略权重属于 [residual_controller](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/experiments/multimodal_output_portfolio/residual_controller_20261229) 训练结果。每个 3→16→2 的 tanh 与 sigmoid 小网络只有 98 个参数，输出对称的早期份额和晚期剩余份额。四组权重在全部 61 个上下文重构的动作最大差为 2.23×10⁻¹⁶ 以内。原始策略预存的间隙超过 0.005 的开发上下文数为 31、28、28、26，四个门都失败。这里按已保存的间隙重新计数，未重新认证间隙上界。没有理由把这些权重视作新增的 0.1B、0.5B 或 1B HCSN 参数。

条件回放的 CONTINUOUS_SOLUTIONS、CONTINUOUS_SEAL 和 GRID_SCORES 与 [另一个存档目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_comparison_rog_v1/results) 的 Git 标识分别相同。其 ALL_CONTINUOUS_OR_PARTIAL 也与 CONTINUOUS_SOLUTIONS 同一对象。不能按文件名或副本数累加独立实验。

## 独立解与对照

[重算程序](audit.py) 自行计算服务响应、七个创新方向、条件方差与未知效用。先在 24 个旧训练、36 个已观察开发、1 个已知回归上下文核对顺序，以下均值只取 36 个开发上下文。为与历史表格对齐，确定性结果在四个种子上重复。比较有 144 对，不能视为 144 个独立环境。

1. 以整数分子和二阶原点矩穷举分母为 12 的全部三点概率律。91 个分布、3 种取值、24,843 个有序比较，含 273 个零距离比较。49,961 项检查和两份历史 V2 结果一致。均值与方差界最大比为 1 和 11/12，两点取值极限比为 1−2⁻⁵⁴，不能把统一方差系数缩成四分之一。
2. 对每个服务比例 x 和总预算 B，手算 g(x)=(1−exp(−ax))/(1−exp(−a))，a=51B/160。用八原子的显式正负对比求七维 Z，同时独立用 Var 验证 ‖Z‖²=2 Var。两期隐式方程用 u←(rhs−0.075 log cosh(u))/1.2 做 16 次固定点迭代，收缩系数至多 1/16。296 条旧回放相对于已保存的实际流，最大输出差 2.11×10⁻¹⁵，根值差 4.58×10⁻¹⁴，Z 差 1.26×10⁻¹⁴ 以内。没有独立执行 Torch 或自动微分。
3. 另从头解 61 个连续对称问题，无需读已保存的策略作初值。若各早期份额均为 x，晚期只需服务已知目标。令 e=exp(−a)，C 为每单位价格乘 B。终期损失的一阶条件给出服务总量 z=−log((e+√(e²+2C(1−e)²/a))/2)/a。将 z−x 限制在 [0,1−4x]。剩余一维在 [0,1/4] 做 80 次区间三分并检查端点。重算值与条件冷解存档最大差 5.10×10⁻¹⁴。这是对称族数值复算，未给出通用最优性或机器误差证明。
4. 每个整数预算 K 从头枚举四项早期整数分配，K=12 有 1,820 个，K=24 有 20,475 个。非目标追加服务只会增加误差且价格非负，故对每个晚期目标仅需尝试 0 至剩余预算的整数追加量。逐上下文检查有限事件单调性余量为正，先求晚期最大值，再算八原子风险效用。37 个上下文乘两档预算共 74 个独立重算的最优值，与旧表最大差 4.70×10⁻¹⁴ 以内。另用稳定最大余数法重新取整六类策略，重算全部值和遗憾。

## 效用变化及负例

连续效用越高越好。原 actor 为 −0.48499013，原触发后修正为 −0.46751300，条件冷解为 −0.46748136，等待策略为 −0.49903261。冷解相对原修正平均提高 0.00003164065。只改晚期的方案在全部 244 个已记录情形中相对原 actor 严格提高，但其平均开发效用仍低于完整条件解。

整数遗憾等于最优效用减策略效用，越小越好。并列阈值为效用绝对差不超过 10⁻¹¹。

| K | 原 actor | 原触发后修正 | 冷解、热启动、强制 SLSQP | 仅改晚期 | 冷解比原修正的效用变化 | 胜／负／平 |
|---:|---:|---:|---:|---:|---:|---:|
| 12 | 0.01929920 | 0.00055128 | 0.00060345 | 0.00281962 | −0.00005217 | 1／2／141 |
| 24 | 0.01773035 | 0.00021171 | 0.00018330 | 0.00228569 | +0.00002841 | 3／3／138 |

冷解、热启动及强制 SLSQP 在这两档预算取整后全部同分。改善绝大部分来自对原 actor 的控制求解和修正。连续小幅改进在 K=12 反转。缺少独立任务、相同控制器下可替换的无 HCSN 对照、可恢复的真实状态与动作写入链，无法把差值归因为 HCSN 主干收益或证明真正在线记忆有用。

## 复算

使用 Python 3 和 NumPy。根据不可变提交，从已完整保存其 Git 对象的本地仓库读取。缓存模式接受按 Git blob 标识命名的文件。程序逐项核对 18 条路径的字节数和 Git 标识，复核 7 项旧 actor 回放输入及 8 项条件封存输入，未取另一个 ASSESSMENT.json。数值对比以 10⁻¹⁰ 为一致性阈值，末位可能随数学库变化。完整实测值见 [REPORT.json](REPORT.json)。

```bash
sha256sum -c SHA256SUMS
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B audit.py --repository "$LOCAL_REPO"
```
