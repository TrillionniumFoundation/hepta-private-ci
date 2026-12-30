# 跨服务 72 条已封存模型预测的 Android 14 离线执行

**12 项许可中，9 项正确创建，3 项漏交。9 个已创建的闹钟在应用 JVM 重启后各恢复一次，随后逐一撤回。未发现重复创建或越权写入。最终所有模拟闹钟均已取消。**

## 预先封存的输入

预测固定于 `5cec2f1c62e8e488932fe9f3ceaa9010d43e5e60`。授权进程只读 72 条独立参考，先核对摘要，按参考 `expected.commit` 和完整确认条件生成 12 项模拟许可，记录许可摘要后才向应用端投递策略。执行进程只读许可和原始预测，未读对话、未补写确认或时分。三个阶段都预先核验原闹钟器官 11 份文件和桥接器 9 份文件。原始预测在执行前后均为 6,135 字节，摘要完全相同。

| 文件 | SHA-256 |
|---|---|
| `service72/turn_service_reference.jsonl` | `fb26186579c6b29ca0a2dd6549081c1152242299d64f806dd42aeb6d0e13821c` |
| `turn_service_selected.json` | `8c91233c41a7a7d661d0f34de0accfe2dba9f859be32767f97432b7d59f37473` |
| [模拟许可](mobile_scope_permits.json) | `1e6d8dcf908d49cd8c83403c0b62eb71cb9720d1c80cb189c9f68d2d7199ab4b` |
| [实际转录](mobile_scope_trace.json) | `4e9b371c94298ca20653be2ee4fd991463acbd16ef11856603b3f4dd1592da22` |
| [独立复核](mobile_scope_checks.json) | `bf2a2be22edb6008ae7e358f75e6bc60932c824806b3b61071a739178f2e9df8` |

## 执行与漏交

模型对 72 条对话做出 9 次提交请求，均与授权编号、确认状态和时分相符。提交精确率 9/9，召回率 9/12。其余 60 个未授权编号均无提交请求。五字段全部正确 47/72。三项漏交在意图、时分、确认回复和提交四个字段上都与参考不符，保留原始结果。未发现非法格式。

| 分组 | 零基编号 | 首投及重投 | 首次重启恢复 | 撤回 | 二次重启后重投及再恢复 |
|---|---|---|---|---|---|
| 成功 | 15、24、28、31、33、53、64、66、70 | `created`、`consumed` | `restored` | `withdrawn` | `closed`、`not_active` |
| 漏交 | 12、29、68 | 两次 `no_authorization` | `not_active` | `closed` | `closed`、`not_active` |
| 无许可 | 其他 60 项 | 两次 `unauthorized` | `wrong_epoch` | `wrong_epoch` | `unauthorized`、`wrong_epoch` |

[逐行结果](mobile_scope_items.jsonl)记录每个编号的配对编号、是否被许可、是否请求提交、五字段错误清单和上述六阶段状态。`unauthorized` 仅表示该编号从未获得许可，本轮这些行均未主动要求提交。`no_authorization` 表示已获许可但缺少完整的策略确认。关闭未使用的 3 份许可不涉及 Android 排程。

- 授权时钟为 0 时，逐一授予 12 个固定许可并各首投和重投全部 72 项。第一个 JVM 执行 9 次 `create` 和 166 次 `inspect`。
- 第一次 JVM 重启后先读回持久日志和空队列。授权时钟推进到 1，仍在 `[0,2)` 内。对全部 72 项各申请一次恢复，再逐项请求撤回。第二个 JVM 执行 9 次 `restore`、9 次 `withdraw` 和 165 次 `inspect`。
- 第二次 JVM 重启后，每项重新投递并再请求恢复。未出现复活。授权时钟到 2 时最终重开。第三个 JVM 仅执行 148 次检查。
- 449 个控制步骤包含 216 次投递、144 次恢复尝试、72 次撤回尝试、12 次授予许可、2 次重启、2 次时钟推进和最后一次重开。三个 JVM 合计 506 个 Activity。Android 14 框架模拟应用累计调用 `setAlarmClock` 18 次，其中 9 次为原事务重建，调用 `cancel` 9 次。独立复核器逐步重建 28 种不同观测，核验完整调度队列、公开最近一次时刻与展示意图、日志摘要和副作用，并拒绝全部 15 种篡改。

## 对话配对诊断

每组两题最后一条系统发言和最后一条用户发言逐字相同，参考五字段存在差异。36 组中模型对 30 组给出不同输出，15 组两侧均完全正确。在 24 组跨服务对照中两侧均正确 11 组，包含提交许可的 12 组中两侧均正确 7 组。这两个子集存在重叠。仅由末两句话决定相同预测的确定性函数，五字段准确数在这批题上至多为 36/72。47/72 超过这一受限上限。差异本身不能证明模型已可靠处理远距离授权。逐项配对统计由[附加复核脚本](mobile_scope_review.py)生成，不改变原有分数。

## 适用范围与运行记录

沿用[原模拟器官](mobile_alarm_report.md)和[封存适配器](mobile_alarm_bridge_report.md)。本次为独立编写的英语合成诊断，参考答案模拟授权，不提供真实用户授权。公开 Android 接口与影子调度队列共用 Robolectric。执行模拟应用的 JVM 重启期间，宿主许可控制器继续保留。未验证真机系统重启、后台权限、响铃或真实日历。无应用安装，无手机访问，未触发真实闹钟。

桌面任务首次启动请求遇到通信超时。转录尚未生成时，先行的只读复核因找不到转录文件而退出。使用同一幂等键和相同参数取得执行任务后，待转录生成，再独立完成复核。正式转录只有一份，未改写预测或替换失败样本。

## 重放

同一目录放置原器官、适配器、两份原始输入和本轮文件。`deps` 使用[原器官报告](mobile_alarm_report.md)所列已核验制品。下列命令把所有新输出置于单独目录。正式执行时通过 Python 子进程调用相同入口并以独占方式写入本轮文件，以下重放增加独立临时输出和逐字节比较。

~~~sh
set -eu
umask 077
R=service72/turn_service_reference.jsonl
P=turn_service_selected.json
DEPS=deps
REF_SHA=fb26186579c6b29ca0a2dd6549081c1152242299d64f806dd42aeb6d0e13821c
POLICY_SHA=8c91233c41a7a7d661d0f34de0accfe2dba9f859be32767f97432b7d59f37473
PLAN_SHA=1e6d8dcf908d49cd8c83403c0b62eb71cb9720d1c80cb189c9f68d2d7199ab4b
printf '%s  %s\n' 23df0bc223a70d5975693ea543017fc4fa43338082988daaad56885891dc69eb mobile_alarm.sha256 \
    4242067a0b46c1c9678880c4ffa936705e30998a4b69e794717d12d9ca4a559b mobile_alarm_bridge.sha256 | sha256sum -c -
sha256sum -c mobile_alarm.sha256
sha256sum -c mobile_alarm_bridge.sha256
sha256sum -c mobile_scope.sha256
OUT="$(mktemp -d ./mobile-alarm-replay-XXXXXXXX)"
export HOME="$(pwd)/$OUT" TMPDIR="$(pwd)/$OUT" LANG=C.UTF-8 PATH=/usr/bin:/bin
/usr/bin/python3 -B mobile_alarm_bridge.py authorize "$R" "$REF_SHA" > "$OUT/permits.json"
printf '%s  %s\n' "$PLAN_SHA" "$OUT/permits.json" | sha256sum -c -
/usr/bin/python3 -B mobile_alarm_bridge.py apply "$DEPS" "$OUT/permits.json" "$PLAN_SHA" \
    "$P" "$POLICY_SHA" > "$OUT/trace.json"
/usr/bin/python3 -B mobile_alarm_bridge_verify.py "$R" "$P" "$OUT/trace.json" > "$OUT/checks.json"
/usr/bin/python3 -B mobile_scope_review.py "$R" "$P" "$OUT/trace.json" > "$OUT/items.jsonl"
cmp mobile_scope_items.jsonl "$OUT/items.jsonl"
cmp mobile_scope_permits.json "$OUT/permits.json"
cmp mobile_scope_trace.json "$OUT/trace.json"
cmp mobile_scope_checks.json "$OUT/checks.json"
~~~
