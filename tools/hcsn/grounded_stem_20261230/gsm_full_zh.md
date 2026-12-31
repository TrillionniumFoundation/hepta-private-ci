# 英文反馈、双语控制器与 HIA 算术的实际执行

在同一台 Linux x86 CPU 上用 Node 和 Python 分别重复旧题流水线和模型执行。没有为此修改任何评分阈值。题面、答案和中间输出只存在隔离目录。来源与命令见 [预先登记的实验](gsm_protocol_zh.md)、[双语成绩](gsm_results_zh.md)、[可达性](gsm_ceiling_zh.md)。用 Node 重算出的六项标准输出摘要见 [gsm_full_node.json](gsm_full_node.json)，包括已修正输入缺项后重新跑的两种上界。

## 权重与结果的对应

以 [ReDial 子体](redial_install_zh.md) 为起点，按 [compose_physical.py](compose_physical.py) 占用八列并填入初始化表。对 39 笔编辑，每次核对前值和新值，执行一次单坐标写，记录新表的物理字节。最终 31 个 F32 与父本不同，整模型与一次性写入一致。独立通过 24 层读出，初表和末表的最大取整误差约 0.000051。2,382 个旧输入的单步隐状态按位相同。逆序恢复后，整个模型与初始化表所在父体摘要相同。起点、父体、子体是三个不同检查点。

按封存的 250 对中英文预测执行 1,647 次控制器，接着在 HIA V9 执行 5,600 个候选算式。19,483 次算术调用中，17,138 次返回，2,345 次按定义拒绝。拒绝的算式无法进入最终候选。与主机的独立整数实现逐项相符。另对 7 个操作码与四个各有 8 种取值的参数做笛卡尔积，共 28,672 次边界对照，1,453 次返回，27,219 次拒绝。该网格没有穷举整个整数域。

本次重放使用了已记录的写入序列。前端依然负责词法和候选生成，HIA 执行控制与算术。与平表逐项等价，不能据此声称超越平表、独立习得知识或双语泛化。中英同对答对 4/250，和联合拟合持平。

```sh
python3 -IB gsm_exec.py --exhaustive
python3 -IB gsm_full_physical.py "$REDIAL" "$PRIVATE/trial"
```

所需 NumPy 和只读的 26 份 HIA 源码与 [ReDial 执行环境](redial_stage_zh.md) 相同。先核对 [清单](gsm_full.sha256) 与上游发布清单。两条命令的标准输出分别见 [gsm_full_bounds.json](gsm_full_bounds.json) 与 [gsm_full_cpu.json](gsm_full_cpu.json)。实际 V9 验算的摘要只表明所给有限轨迹一致。这个实验没有发出设备动作。
