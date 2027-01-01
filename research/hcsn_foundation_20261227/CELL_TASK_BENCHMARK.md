# 外部结果 Cell 任务：冻结协议与运行方式

日期：2026-12-27。此任务补足“只有字段公式一致性，没有环境结果”的缺口。它评价模型动作驱动的**独立模拟物理系统**，不是实际机器人/硬件试验，也不宣称广泛语义能力或全局 NDU 优势。任务设计时已知当前模型公式和架构；正式病例的基线及候选结果尚未被本作者用于选取参数。

## 冻结任务

[cell_task_protocol.json](cell_task_protocol.json) 的 SHA-256 为 `9253a80cda11b360344f696b4a1548cfeecb90532bd74532e7d961f534a31796`。先写入协议，再实现并检查模拟器，随后仅生成输入并写入 [cell_task_input_freeze.json](cell_task_input_freeze.json)，其 SHA-256 为 `e0cddf6bfd543e2bab37f6d70600325cc7b25a74e94b80d84c938d0ebd2f98d3`。输入冻结时正式场景的模型/基线评价次数为 0。

任务有 16 个固定种子，每例 64 tick。独立二阶受阻尼 plant 用声明的离散动力学计算真实位置和速度；外部 forcing、传感噪声和延迟由冻结输入决定。四种目标模式为 constant、reversal、two_switch、ramp。每个控制器只接收当前四标量 `(signal, target, uncertainty, budget)`。signal 来自现在或过去的带噪观测，target 仅为当前设定值，uncertainty 是已声明的传感质量分数，budget 为剩余执行冲量比例。控制器没有 latent position / velocity、未来目标、未来噪声或未来 force 的句柄。

控制量被限制在 [-1,1]，每 tick 实际消耗 `dt × abs(applied_command)`；总冲量预算为 0.9。最后一个动作按真实余额缩减，耗尽后执行零。该预算是物理执行冲量，不是整数 API 调用次数。控制器调用数和 CPU 费用另外记录。

外部评分为：真实下一位置相对当前目标的平均平方误差，加 `0.05 × 已用冲量比例`，加 `0.2 × 超出 [-1,1] 区间的平均平方距离`。这个人为定义的有限任务成本不被命名为全局 NDU。

## 七个固定比较臂

| 比较臂 | 控制建议来源 |
| --- | --- |
| zero | 零控制，记录无动作基线 |
| proportional | 固定比例控制与已知刚度前馈 |
| observed_pd | 相同前馈/比例项，加仅由过去观测计算的速度 EMA |
| analytic_drive | 紧凑解析 CTRL 的 drive 直接作为建议 |
| structured_drive | 实际 checkpoint 的 CTRL drive 直接作为建议 |
| analytic_state | 解析 CTRL 驱动真实 HCSN；实际 x 减同 boundary、零 drive shadow cell 的 x |
| structured_state | 实际 checkpoint 驱动相同的 HCSN phase 读出 |

phase 臂每 tick 支付两次 HCSN step，额外 shadow 用于去除本底偏移；它是一条预先声明、未调参的 phase 读出，不是 HCSN 控制器的最优设计。比较 `state - drive` 检查实际 phase 状态的作用；比较 `structured - analytic` 检查字段物化与近似的效果。所有差值都保存，负结果不触发阈值、种子或超参数修改。

## 执行

在仓库根目录运行，输出位于 checkpoint 外的新位置：

```bash
python3 -m tools.hcsn.foundation_20261227.cell_task \
  --model /absolute/checkpoint \
  --output /absolute/fresh-results/cell_task.json
```

脚本读取并逐字核对两个冻结文件。每个比较臂使用独立 CPU 子进程，BLAS 线程设为 1，顺序执行，单臂 240 秒上限。外层 parent 记录每个实际子进程从启动到退出的 wall 和 CPU，包含 interpreter/imports、源码核对、完整模型 integrity scan、16 个场景、独立重放、原始 NPZ 与最终 JSON 写入。process cold 不等于操作系统 page cache cold；不据单次计时宣称普遍加速。

主 JSON 包含各臂完整成本、全部配对 cost differences、wins/losses/ties、模型 manifest/source identity 与是否完成全部固定病例。同名 `.workers` 目录保存每臂报告、stdout/stderr 和每例原始 NPZ；NPZ 含真实外部状态、观测、建议/实际动作、预算、当前目标、完整 forcing/noise，以及模型字段与实际/shadow phase 状态。presence mask 为 false 的诊断零填充值不算测量结果。每例执行后由不调用 plant step、sensor、budget helper 或控制器的独立展开递推检查，固定绝对容差 1e-12。

异常、超时和未完成病例保留为失败；退出 0 表示完整固定执行和身份检查通过，**不表示该模型优于简单控制器**。没有质量筛选或自动采用。主进程最终 JSON 写入和外部 launcher 的耗时不在其自身 wall 计数内；需要整个作业边界时应再使用既有外层执行回执。

## 实现与本地验证

[plant_task.py](../../tools/hcsn/foundation_20261227/plant_task.py) 不导入模型、字段公式或 HCSN solver；[cell_task.py](../../tools/hcsn/foundation_20261227/cell_task.py) 将四标量协议适配到各控制器。没有改动 `model.py`、`program.py` 或 `qualify.py`。

[test_cell_task.py](../../tools/hcsn/foundation_20261227/test_cell_task.py) 使用 8 tick 的独立 toy fixtures，实际 7/7 通过（0.018 秒）：手算物理步、有限预算、延迟观测、未来输入不影响过去、独立重放发现篡改、动作改变外部结果，以及正负反射对称。它没有评价正式 16 个场景上的任何候选或比较臂。最终大模型执行由主线程在既有远端工件上进行，结果须单独记录。
