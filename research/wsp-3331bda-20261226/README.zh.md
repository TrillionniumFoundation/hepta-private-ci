# E6 权重编辑与增量推理实测

**优先采用可核验的计算优化，保留原始权重。** 在固定截止、外生标签和非负费用的 E6 模拟系统里，增量计算同一概率质量可以减少重复计算。若原策略在下一次观测到达前已经确定最终动作，还能直接提交。这个结论适用于给定结算语义，未覆盖市场行为反馈、执行风险、网络延迟或实时交易。

## 可以复核的结果

| 问题 | 证据 | 本轮结论 |
|---|---|---|
| GPT 能否直接读写权重 | [文献核查](literature.md)与[公开实验复核](reproduction/README.md) | 已复算 8,000 项公开判分与 130,188 个被修改的 BF16 槽位，未重新生成 Qwen 输出。数据与前向预算至关重要 |
| 解析结构如何传到动作 | [六接口与同目标训练消融](neuron.md) | 先核对缓存表、后验、合法掩码与动作分数。原始重置参数改变后若不重建表，推理保持不变。对齐的 147 参数直接解在独立环境假设下的 J 低于同目标 Adam 0.03465 |
| 已知表示损伤可否修复 | [保护性线性更新](reproduction/e6_projection.json) | 在注入的增益故障中恢复了大部分隐层输出，但两个环境给出的全局目标改变方向相反。无法据此认定真实模型存在该故障 |
| 可否把提前终止写入静态权重 | [公共及单独偏置](native_e6/README.zh.md)与[共享隐藏向量及整数证书](static_e6/README.md) | 不满足保护约束。共享向量在 4,096 个确认世界里产生 73 个实际可达违规。限定拟合样本和编辑族下，同一补丁最多同时触发 805 个合格节点中的 120 个 |
| HIA 能做哪些工作 | [区间求解器与风险检查](https://github.com/TrillionniumFoundation/hepta-runtime/tree/1c5cf68a1ee55aecb0d4b41a5985336589b62b39/experiments/weight/wsp-3331bda-20261226/native)及[偏置字级回退](native_e6_extra/README.zh.md) | 原生 HIA 求交、生成并恢复受约束的 F64 偏置字。拒绝后恢复原始 172,222 字节 E6。Python 仍负责序列化、模型推理和统计 |
| 能否减少重复计算并改善 J | [独立验证](neuron_evidence/fresh_confirmation.md) | 1,024 对同分布和观测压力世界，独立评价律 ΔJ 分别 +0.007350、+0.030683，尾损下降。缓存减少 CPU，提前提交降低任务内费用 |

J 采用本仓 E6 有限任务定义，等于平均净回报减去 0.25 倍混合损失 CVaR95，再减去 0.01 倍平均合同调用数。原始回报已经计入模拟路径收费。全分支守卫会增加前向成本，预算敏感时应计入实际 CPU、延迟和验证时间。这里没有把 J 解释为完整 NDU 全局最优或资产收益率。

## 新增因果推理接口

[streaming.py](neuron_evidence/streaming.py) 的生成器只接受公开计划。在需要新信息时发出直到该次观测的动作序列，等收到正确时点的真实完成事件后再继续。返回的动作序列必须按顺序执行。观察前不得将失败自行填补为成功。终端输出不再接收事件。

```python
from streaming import stream

it = stream(public, early=True)
actions, due = next(it)
while due is not None:
    completion = execute_until_observation(actions, due)
    actions, due = it.send(completion)
settle_at_original_deadline(actions)
```

示例中的两个外部函数由模拟任务所有者提供。只允许在可删步骤没有额外副作用、结算截止日固定、可用公开输入在当时已经确定的条件下使用 early。提前提交的充分条件更严格地要求从当前状态直到父策略终止都不需要再读未知观测。若到期前有新信息，则提交此前暂存的动作并等待相应事件。没有向后端请求未来标签。early=False 仅打开缓存，仍保留全部动作。需逐步向外部世界提交动作或计划在中途会变化的系统，应另行实现逐步接口。

### 跨机器核验

[device.py](neuron_evidence/device.py) 固定新种子，在 512 个合成世界枚举所有可能的观测、失败和不需要观测的路径。逐步复核质量、公开特征、预测概率组、动作分数的 F64 字节。1,498 条路径的终局一致，其中 280 条可省去部分步骤。这里的路径数包括零概率的结构分支。历史不可见的模拟完成事件由调用者在生成器要求时送入。耗时测试按均匀压力事件取样，不能替代上面的双评价律质量试验。

| 环境 | 原始策略 CPU µs | 增量缓存 | 缓存并提前提交 | 后者更快的配对块 |
|---|---:|---:|---:|---:|
| [研究环境](neuron_evidence/device_host.json) | 563.62 | 371.26 | 373.28 | 158/160 |
| [第二台 Linux 设备](neuron_evidence/device_linux.json) | 361.77 | 233.60 | 227.04 | 160/160 |

每组为单次请求进程 CPU 微秒，取 5 个交错轮次的均值中位数。两个环境的模型与响应摘要均相同。在第二台设备测得的降幅为 37.24%。该指标不含实际 IO 和排队时间。只有 512 个世界，循环计时未扩充样本量。执行接口和旧基准的输入复制、校验与生成器成本不同，各自在同轮内比较。

## 重放与使用边界

本目录位于包含原始 E6 的 hepta-private-ci 树内。可在本目录执行以下检查，避免 Python 优化选项关闭断言。完整实验命令见各目录说明。

```sh
python3 -B -m unittest discover -s reproduction
python3 -B -m unittest discover -s static_e6
python3 -B neuron_evidence/experiment.py --smoke
python3 -B neuron_evidence/guard.py --smoke
python3 -B neuron_evidence/device.py
```

所有增益均按任务和证据层分开。落盘后字节可逆，不能保证任何新环境上的收益。现有静态编辑均未通过采用标准。新推理接口为实验原型。没有部署到驻留决策服务，没有修改训练或执行权限。
