# Native Workflow 与持久计算预算的两项组合门

本目录是待审源码，尚未执行。它把已发布的原生 Session/Workflow 输入与最终 compute consumer 组合起来，覆盖过去两组资格之间的一个具体交点。旧原生九项、计算预算七项及 Session 十一项均不在本门运行。

## 两项固定合同

| 新检查                                | 持久预约               | 实际原生入口的预期数                               | 结果边界                                                                                           |
| ------------------------------------- | ---------------------- | -------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| 两阶段正常交接                        | 1+3+2+3+2=11，五次操作 | Program 6，Point 轴 4                              | 两个真实 Session 顺次完成，第二阶段使用固定 child 模型与独立 Session 身份                          |
| 已完成 verified 之后的未来 start 故障 | 1+3+2=6，三次操作      | Program 3，Point 轴 2；另一次进入 FFI 前的故障注入 | 原公开 pending 保留、completed 仍为空，consumer 闭锁；再次 feedback/observe 各被拒绝，零新原生入口 |

每案初始额度为 20，操作上限也为 20。失败案尚余 14 额度，所以后续拒绝检验的是闭锁，而不是额度耗尽。预约是方法调用的上界，不等于实际执行成本；所有未使用和失败预约均不退款。两案总预约 17、八次操作，预期真实原生 Program 9 + Point 6=15 次返回，另有一次显式 FFI 前故障和两次闭锁拒绝。

## 接线与证据

生产代码没有新增第二套 ledger。继续使用原 `DurableOwner`、`WorkflowComputeBudget`、`Workflow`、`Session`、`NativeIntegerCell` 与 `NativePointHead`。测试只在实例的两个 ctypes 入口外加记录包装：每次实际调用原函数指针之前，另开 SQLite 连接读取原 owner，核对额度已扣、对应操作仍 pending、ticket/操作名/成本均一致。Program 的 packed 返回和 Point 的输入、输出字节进入完整 trace。

正常交接保留原 proposal 身份；故障案先让第一个 Program 的 verified 实际返回，再在第二个 start 调用原函数指针之前抛出专用异常。注入不会算作原生调用。后续合法反馈与观察不能刷新预算或恢复该任务。原始 SQLite 文件、操作和事件表快照、每项 CASE.json、完整 TRACE、stderr/stdout、PROCESS、源码与输入前后身份都会保留。

这仍是单进程 Workflow 的封闭性验证。SQLite payload 是计算收据，不是完整 Workflow/Session 恢复格式。输入和反馈为预声明宿主 fixture，不是设备观测真值；proposal 不授予设备执行权限。本门不执行设备、不构建 HIA、不编辑权重、不运行 GPU。

## 固定来源与执行

原生输入来自 `7611b894a564bd1c969460907e9b769b29ec61fc` 下的原 23 件输入与 22 件 Point 归档。原物化器只解出并校验这些字节。最终 compute 三文件来自 `65494c1cde3f7cdcb6403f80277c732627088b55`，四个既有 ledger 文件同样按精确身份冻结。运行镜像为 17 个文件；其中旧 compute 测试文件和 Point 构建 recipe 仅保存或读取源码，不执行旧测试或编译。

`SOURCE_LOCK.json` 冻结实际组合应有的每个文件身份。其自身由实际 Git head 与 clean checkout 绑定，不自造循环自哈希。仅把本目录加到旧原生提交还不能执行：整合者必须先放入锁定的最终 compute 三文件。源码来源和已经执行的旧资格分开记录，旧绿色结果不会自动授予本组合。

托管工作流只接受 PR 8951 在 before=`f4b0be763390e7db7b066b75e85a13afbf5b29df` 的一次正常 synchronize 事件，且 run_attempt 必须为 1。它 checkout 实际 head，使用 Python 3.12 和 NumPy 2.3.5，执行 create-only 的输出目录；没有 dispatch、定时或自动重试。required CI 的事件与规则不改。

在已物化原件和精确组合 checkout 上，唯一新执行入口为：

```sh
python -B research/hcsn/stem_weight_programming_20270101/native_compute_v1/run.py \
  --repo "$SOURCE_CHECKOUT" --expected-head "$REVIEWED_HEAD" \
  --prepared "$ORIGINAL_INPUTS" --output "$NEW_ATTEMPT_DIRECTORY"
```

runner 只复用旧 run_workflow.py 的字节校验、快照与限时子进程辅助函数，不调用它的旧 main。只在审阅通过后由根代理推进现有分支触发；本候选没有移动引用或运行新门。
