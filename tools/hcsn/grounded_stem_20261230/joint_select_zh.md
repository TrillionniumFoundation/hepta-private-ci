# 同一联合检查点上的两条回写路径

[前序五域选择](progress_select_results_zh.md)以整数状态评分。这里用冻结的[计数](progress_select_counts.json)和[每域决定](progress_select_first.json)对同一份 [0.1B 联合模型](joint_physical_zh.md)实行物理更新。每轮五域共用同一个检查点。两条分支的祖先相同，保留在各自隔离的子体。

## 验证结果

|路径|提议窗口|通过窗口|实际提议数位变动|留在该分支的数位变动|
|---|---:|---:|---:|---:|
|不达门槛就回滚|13/15|4/15|709|222|
|仅凭内部筛选保留|12/15|3/15|643|643|

这里计每次变化，同一位置可以多次变化。两路的后续输入状态并不相同。每条分支均有退化，均不晋级。额外的[重合权重边界](progress_repeat_zh.md)说明，去重方式不能把原来的两条路径修复为持续通过。

- [Python 实体重放](joint_select.py)先验证共同祖先的全权重摘要。每轮在 24 层完整前向中读回 1,017 × 1,015 个整数，从实测位值提取共同供体和五域计数之后喂给原版 HIA。六个提议版共 1,536 次有效图调用、66 个错误拒绝。全部取消再写以核对提议和父体，之后逐域执行冻结的策略，回读分支和动作探针。
- [独立 JS 核验](joint_select_check.cjs)从训练与内部选择段重新枚举候选，逐项核对选择、祖先、1,920 个真实 HIA 输出，以及后续和去重窗口的损失、校准和门槛。两路的最大取整残差均为 0.001477 以下。固定行 [2,29) 与 [34,1024) 的最终隐藏值逐位不变。这里不要求物理行 [29,34) 内其他地址逐位不变。
- 实验将五域按轮次并排执行，窗口来自同一公共数据集。真实流之间没有同步保证。公开的判定用于重放，不视为新任务首测，不对在线用户生效，也没有训练或自动更改筛选准则。

文件为[每轮全模型摘要和输出](joint_select.json)与[逐路核验摘要](joint_select_summary.json)。依赖、工作目录和变量同 [联合模型](joint_physical_zh.md)。命令如下。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 joint_select.py "$WEIGHTS" "$OUT/field" "$VM" > "$OUT/replay"
cmp "$OUT/replay" joint_select.json
node joint_select_check.cjs > "$OUT/check"
cmp "$OUT/check" joint_select_summary.json
```
