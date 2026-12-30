# 72 项已封存 turn_policy 预测的 Android 14 离线验收

**本轮实际创建 0/12。没有任何闹钟可供恢复或取消。** 3 次 JVM 启动共创建 452 个 Activity，全部用于读取。影子队列、公开下一条闹钟和持久日志均从头到尾为空。不能把零误写或最终空队列计作任务完成。

## 输入及隔离

参考和预测按封存的原始字节传入，保留原顺序。预测固定于 `b22f63177cabf6ee95a7c5208387bdd988ef6686`。每次执行前重新核对原闹钟器官 11 个文件和[适配器](mobile_alarm_bridge_report.md) 9 个文件。主机依赖为预先校验的本地缓存。原始参考对话和预测均不在本包内重复发布。

| 文件 | SHA-256 |
|---|---|
| `turn_late_blind.jsonl` | `4716fc4968c535ba00aa6eaa119e212cd135c4b2f841bd043ee96f5b2d067057` |
| `turn_late_theta.json` | `96b2e037cb0e3265b0c4c17986d90a21ae768a6b0e433dbb627af01343704377` |
| [独立许可](mobile_alarm_run_permits.json) | `9a820bd429372d74cf6f698a1d45b8b7c4555d6f932c0dd58db2617636f934b0` |
| [实际转录](mobile_alarm_run_trace.json) | `a00d8130d5a2ca4ae077a774fddc7a3480999274fbc5cf9e4305d56c03b4c7a5` |

1. 授权进程只读取参考答案，按 `expected.commit=true` 及完整确认条件生成 12 项独立许可，合计 1,072 字节。每项绑定时分、零基行号、第 1 代和授权时钟区间 `[0,2)`。在投递之前单独报出许可摘要。
2. 消费进程只接收许可、原始五字段策略输出、各自固定摘要和本地依赖。未查看对话，未补写预测、校正时分或添加确认。每行各首投一次、重投一次，撤回后的第二次重启再投一次。全程只执行了一次正式 Android 消费。
3. 复核进程单独读取两份原始输入和转录。它重建许可、每行应有的结果、完整队列、最早时间、日志摘要、实际效果和 JVM 指令计数，逐项对照。另见[独立复核汇总](mobile_alarm_run_checks.json)。

## 实际未执行的原因

五字段完全正确 40/72，格式错误 0/72。仅看 `commit` 字段，预测唯一一次要求提交的是未获许可的第 19 号。漏掉全部 12 个已获许可的提交，提交精确率 0/1，召回率 0/12。没有获许可又实际请求提交的样本，故不能估计此类提交的时刻准确率。缺少正确提交先于调度执行，单靠放宽时分比较无法恢复这 12 项。

| 参考及预测情况 | 零基编号或数量 | 实际结果 |
|---|---|---|
| 获准但预测未提交 | 0、2、4、8、10、11、12、14、26、28、31、64 | 全部漏交，均未新建 |
| 获准且预测提交错误 | 0 项 | 没有可检验的提交 |
| 未获准却预测提交 | 19 | 首次、重复及关闭后均被拦截 |
| 未获准且未提交 | 其余 59 项 | 均未新建 |

`no_authorization` 是已给定许可、策略行缺少完整提交条件时的返回值。`unauthorized` 表示未向该编号发放许可。因此 60 条 `unauthorized` 中只有 1 条是预测的越权提交。

| 阶段 | 12 个获准编号 | 60 个未获准编号 |
|---|---|---|
| 首投和重投，每轮各一次 | `no_authorization` | `unauthorized` |
| 第一次重启后逐项请求恢复 | `not_active` | `wrong_epoch` |
| 逐项撤回 | `closed` | `wrong_epoch` |
| 第二次重启后再投 | `closed` | `unauthorized` |
| 关闭后再次逐项请求恢复 | `not_active` | `wrong_epoch` |

449 个控制步骤中包含 216 次策略投递、144 次恢复尝试和 72 次撤回尝试。12 次 `closed` 只关闭未用许可。三个 JVM 分别执行 157、147、148 次检查。没有执行 `AlarmManager.setAlarmClock` 或 `cancel`，没有安排任何响铃。15 种改动转录的负控均被独立复核器拒绝。

本次模拟控制器用封存参考替代用户许可，仅验证预定的离线消费路径。两个队列读口共享 Robolectric Android 14 模拟框架。没有连接真实手机、账号、日历或操作系统闹钟。正向新建、恢复和取消只有自制对照证据，本轮真实预测未覆盖该路径。

## 重放

同一目录放置原器官、适配器、两份原始输入和本轮文件。`deps` 使用[原器官报告](mobile_alarm_report.md)所列已核验制品。下列命令把所有新输出置于单独目录。正式执行时通过 Python 子进程调用相同入口并以独占方式写入本轮文件，以下重放增加独立临时输出和逐字节比较。

~~~sh
set -eu
umask 077
R=sealed72/turn_late_blind.jsonl
P=sealed72/turn_late_theta.json
DEPS=deps
REF_SHA=4716fc4968c535ba00aa6eaa119e212cd135c4b2f841bd043ee96f5b2d067057
POLICY_SHA=96b2e037cb0e3265b0c4c17986d90a21ae768a6b0e433dbb627af01343704377
PLAN_SHA=9a820bd429372d74cf6f698a1d45b8b7c4555d6f932c0dd58db2617636f934b0
printf '%s  %s\n' 23df0bc223a70d5975693ea543017fc4fa43338082988daaad56885891dc69eb mobile_alarm.sha256 \
    4242067a0b46c1c9678880c4ffa936705e30998a4b69e794717d12d9ca4a559b mobile_alarm_bridge.sha256 | sha256sum -c -
sha256sum -c mobile_alarm.sha256
sha256sum -c mobile_alarm_bridge.sha256
sha256sum -c mobile_alarm_run.sha256
OUT="$(mktemp -d ./mobile-alarm-replay-XXXXXXXX)"
export HOME="$(pwd)/$OUT" TMPDIR="$(pwd)/$OUT" LANG=C.UTF-8 PATH=/usr/bin:/bin
/usr/bin/python3 -B mobile_alarm_bridge.py authorize "$R" "$REF_SHA" > "$OUT/permits.json"
printf '%s  %s\n' "$PLAN_SHA" "$OUT/permits.json" | sha256sum -c -
/usr/bin/python3 -B mobile_alarm_bridge.py apply "$DEPS" "$OUT/permits.json" "$PLAN_SHA" \
    "$P" "$POLICY_SHA" > "$OUT/trace.json"
/usr/bin/python3 -B mobile_alarm_bridge_verify.py "$R" "$P" "$OUT/trace.json" > "$OUT/checks.json"
cmp mobile_alarm_run_permits.json "$OUT/permits.json"
cmp mobile_alarm_run_trace.json "$OUT/trace.json"
cmp mobile_alarm_run_checks.json "$OUT/checks.json"
~~~
