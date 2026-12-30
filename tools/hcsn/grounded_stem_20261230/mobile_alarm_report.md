# 离线 Android 14 闹钟器官

**在模拟应用内，36 次策略行投递仅创建了 4 个不同的闹钟。应用所在 JVM 退出后，另一 JVM 能读取原日志，但它的模拟调度队列为空。经独立授权检查，显式恢复两项，再逐一撤回。最终两个调度读口均为空。** 本轮没有在手机、真实操作系统或用户日历上设置闹钟，没有发出响铃、通知或广播。

## 做了什么

[应用](mobile_alarm_ui.java)在 Robolectric 4.12.2 的 Android 14 API 34 框架内调用 AlarmManager.setAlarmClock 和 cancel。用于模拟的 PendingIntent 不可变，目标限定在试验应用。程序关闭了影子调度器的自动执行，未注册响铃接收器。时分被换算到固定的合成时间轴，零点为 4,102,444,800,000 毫秒。不读取当地日期、时区或真实日历。控制端的整数时钟只用于判断授权有效期，与合成闹钟时间轴分开。

每个应用操作都创建一个 Activity，读取 AtomicFile 日志并在完成后销毁。每次排入、恢复或撤回后，再创建新 Activity 重开核验。共有 69 个控制步骤和 91 个 Activity 实例，两个 JVM 依次运行并通过 JUnit。

| 校验对象 | 实际读取 | 用途 |
|---|---|---|
| Android 公开接口 | getNextAlarmClock 的触发时间与展示意图 | 核验下一个闹钟，空队列时必须为空 |
| Robolectric 影子队列 | getScheduledAlarms 全量条目、触发时间、操作及展示意图 | 检查条目身份、一次性和重复排程 |
| 应用持久记录 | AtomicFile 重新打开后的活动或已撤回状态 | 保持事务、授权代和时刻的绑定 |
| 宿主读者 | Python 独立读取临时文件字节并重建规范日志 | 检查应用重开读数，排除中间文件残留 |

公开接口和影子队列共享模拟实现，不能当作两个独立 Android 系统。两个 JVM 也不是共享的 Android 系统服务。第一次 JVM 退出后，宿主授权控制器继续持有已接受事务。第二次 JVM 只有日志，没有旧影子队列。程序先核验空队列，再逐项显式重建仍获批准的状态。未覆盖宿主授权服务重启、崩溃中断、写入断电、Android 系统重启、真实精确闹钟权限或后台执行限制。磁盘与调度器之间没有跨系统原子事务，出现不一致会终止试验。

## turn_policy 的接入边界

本次用手写的合成策略行测试消费接口，未载入上游模型、对话数据或外部账户。不能据此推断上游正确理解了确认语句。集成时，可信宿主把事务号 tx 和授权代 epoch 绑定到已获得的五个策略字段，序列化到独立的 UTF-8 JSONL 策略通道。不能把非策略控制字段混入该通道。下面是一条合成记录。

```json
{"tx":"A","epoch":1,"intent":"set","time":"06:30","reply":"accept","correct":false,"commit":true}
```

- tx 为大写英文字母开头、总长 1 至 16 的大写字母或数字串。epoch 是 1 到 999,999,999 的整数。intent 取 set、query、other 或 null，reply 取 accept、reject 或 null。time 为严格的 24 小时 HH:MM 或 null，非 set 时必须为 null。correct 和 commit 必须为布尔类型。
- [授权器](mobile_alarm_gate.py)的 submit 只接收 7 个字段，拒绝重复键、额外字段、非整数代号、非法时分和用整数代替布尔值。策略不能发出授权、改时钟或改授权期限的命令。
- 独立控制端先提供 scope 为 confirm_set 的许可，明确绑定事务号、授权代、时刻与半开区间 [start, stop)。仅允许 intent=set、reply=accept、correct=false、commit=true 且时刻匹配的有效提交。客套的兴趣表达、查询和缺少确认不会触发创建。错把兴趣表达解析成正式确认的上游错误仍须由独立授权来源阻止。
- 纠正时间或否决会关闭相应的未提交许可。修正值需新的更高授权代并再次批准。不能用新代号直接覆盖活动闹钟。已提交事务重复投递不重复创建。受信控制端可独立撤回，或在明确推进授权时钟到截止时间后收回活动条目。过期许可不能复活。未到起始时刻的尝试不会自动重放，示例里授权开始后由控制端另行投递同一行。
- [独立控制文件](mobile_alarm_authority.jsonl)用 grant、advance、present、withdraw、restart、restore 和 reopen 驱动试验。present 的 line 是从零开始的策略行位置。expect 只在执行后对照状态。这里用两个分开的输入通道测试授权规则，没有建立真实身份认证或权限系统。假定控制文件可信，不能让模型生成或修改它。模拟器只支持本地合成输入，试验结束前须关闭所有许可和活动闹钟。

## 实测与负控

- [策略文件](mobile_alarm_policy.jsonl)共 30 行，含故意非法的时分和字段类型。控制端共投递 36 次。4 次唯一创建，32 次未创建。覆盖未授权、过早、过期、越权字段、时间不匹配、纠正、拒绝、重复及撤回后重放。
- 4 次撤回中，2 次由独立命令发起，2 次由已提交授权到期触发。另有 1 次未提交许可到期，不产生调度器动作。试验覆盖 00:00 及 23:59。两个事务跨 JVM 显式恢复，分别使用旧事务号与有效代号，不计入新建。
- [复核器](mobile_alarm_verify.py)按固定场景独立重建期望事件、最早时间、完整排程、已撤回日志、两 JVM 操作次数和重开结果。故意改动分母、公开时间、影子队列、日志、重复效果、授权代、过期状态和撤回目标，8 种都被拒绝。
- 纯控制器另测 8 种授权条件、4 个意图、3 种时间、3 种回复、2 个纠正状态和 2 个提交状态，共 1,152 个组合。只有完整有效的那一个状态创建了闹钟，另 15 种非法输入全部拒绝。这些是控制器测试，不能计为 1,152 次 Android 操作。

## 复现

使用 Linux x86-64、Python 3.12、OpenJDK 21 的 /usr/bin/java 和 /usr/bin/javac 及 libseccomp.so.2。依赖清单包含 35 份带大小与 SHA-256 的 Maven 或 Google 公开制品，总计 174,646,854 字节。只有 fetch 需要下载。保留所有 mobile_alarm 文件在同一目录内，DEPS 指向独立的本机缓存。运行时在权限为 0700 的新目录内创建样例，子进程只收到临时 HOME、TMPDIR 和基础路径。加载框架前限制新建非 Unix 域套接字，结束自动清理私有样例。未要求 root、ADB、SDK 模拟器、系统安装或用户账号。

```sh
sha256sum -c mobile_alarm.sha256
python3 -B mobile_alarm_runtime.py fetch "$DEPS"
python3 -B mobile_alarm_verify.py mobile_alarm_results.json
python3 -B mobile_alarm.py "$DEPS" mobile_alarm_policy.jsonl mobile_alarm_authority.jsonl > alarm_replay.json
python3 -B mobile_alarm_verify.py alarm_replay.json
cmp mobile_alarm_results.json alarm_replay.json
```

[原始转录](mobile_alarm_results.json)和[复核汇总](mobile_alarm_checks.json)仅记录合成操作与验证数据。复核器绑定随包的固定用例。接入另一组策略输出时需要为其单独定义许可、顺序和期望结果。
