# 一次性 Tk 闹钟与日历表单

此目录的目标是核对受限草稿能否经桌面键盘输入，在**自建的临时应用**中得到预期记录，再精确撤销。所有模型输出和试验收据均保持 `authority="DENY_ALL"`、`executed=False`。试验实际更改的是隔离显示中的测试表单和临时 SQLite 数据库。它没有访问系统日历、真实闹钟、手机界面、通讯录或外部服务的功能。

## 两组输入必须区分

* 本目录的 [FIXTURE.json](FIXTURE.json) 是专为接口和故障测试编写的 **12 项** 人工输入。[CHECK.json](CHECK.json) 对应不启动 GUI 的本地测试替身，包含 `desktop_measured=false`。本地工作区没有 xdotool 和 Xvfb，未据此声称发生过图形输入。
* [LAB_INPUT.json](../calendar_eval/LAB_INPUT.json) 是另一组 **11 项** 输入，供独立的双端 Linux 图形实验使用。真实运行经过和证据见[独立实验目录](../calendar_eval/)。两组数据中的请求内容、成功写入数和撤销数不能互换。即使核对次数相同，也不能当成相同试验或更多独立语义样本。

## 运行

保留 `calendar_form` 目录名。从研究目录运行，使用 Python 3.10 或更高版本的标准库、Tk、SQLite、系统时区数据库，以及 Linux 上的 Xvfb、xvfb-run、xauth 和 xdotool。

```sh
python3 -B calendar_form/run.py calendar_form/FIXTURE.json
```

[入口](run.py)先验证全部输入。它清除继承的显示、Wayland 和会话总线地址，在临时 HOME 中通过 `xvfb-run -a` 创建独立 X 显示。请从此入口启动，内部工作进程不是面向调用者的接口。若显示依赖不全或输入不合格，入口返回 `aborted` 并以非零状态退出。输入控制器只发送小写十六进制字符和 Return、F5、F6、F7 四种固定按键。模型没有指定程序、窗口、坐标、快捷键或任意命令的入口。窗口和数据库随进程结束而丢弃。

## 接口

[输入验证器](contract.py)只接受以下顶层字段。`requests` 含 1 至 24 条，首条须为新建。输入最多 65536 字节，严格 UTF-8，拒绝重复键、非有限数、额外字段和越权标记。每项只复制上游已通过草稿的 `task`、`status`、`draft`、`authority`、`executed` 五个键。

```json
{
  "schema": "hepta.calendar.form.v1",
  "authority": "DENY_ALL",
  "executed": false,
  "requests": [
    {
      "task": "alarm_set",
      "status": "draft",
      "authority": "DENY_ALL",
      "executed": false,
      "draft": {
        "object": "alarm",
        "action": "set",
        "timezone": "UTC",
        "date": "2027-02-01",
        "time": "07:00",
        "start_utc": "2027-02-01T07:00:00Z"
      }
    }
  ]
}
```

[双语解析器](../bilingual_slots/README_ZH.md)的六个标签均可进入测试。下例只在内存中验证清单，不启动 GUI。

```python
from bilingual_slots import parse
from calendar_form.contract import SCHEMA, canonical, envelope, load

parsed = parse("alarm_set", "明天上午八点设一个闹钟",
               now="2027-01-01T12:00:00Z", timezone="Asia/Shanghai")
assert parsed["status"] == "draft"
item = {k: parsed[k] for k in ("task", "status", "draft", "authority", "executed")}
manifest = envelope(schema=SCHEMA, requests=[item])
assert load(canonical(manifest)) == [item]
```

* 任务名须与草稿的对象和动作一致。标题至多 96 个 UTF-8 字节，不接受空白标题、首尾空白或控制字符。新建时必须有日期、钟点、受支持的时区和与其相符的 UTC 开始时刻。日历项还须有明确标题、1 至 1440 分钟时长以及一致的 UTC 结束时刻。
* 标识符为 A 或 C 加正整数，分别对应闹钟、日历项。编号由测试应用按成功创建顺序统一分配。查询以给出的类别、标识符、精确标题、本地日期及钟点等条件取交集。删除至少需要标识符、标题或完整开始时刻，并且必须只命中一个对象。
* 同一 UTC 时刻的两个闹钟冲突。日历按 UTC 半开区间判重，相邻区间可以共存。日期和时刻筛选按请求时区的开始时刻判断。不能用未通过的诊断槽替代 `draft`。此层不掌握原请求、参考当前时钟或真实意图，不能验证相对延迟是否符合用户原意。

## 谁负责写入，谁负责核验

1. [Tk 窗口](desktop.py)包含输入框、提交操作、三类筛选和列表。每份获准草稿连同递增序号及预期修订号编码成 JSON 的十六进制表示。编码用于避免标点、输入法与非 ASCII 键位差异，不提供保密性。驱动在提交前检查 Entry 读回的全部字符。每次确认从表单状态标签和 Listbox 实际读取反馈。
2. [事务写端](store.py)每次只接受宿主为当前帧发放的一次性匹配摘要。即使提交了错误内容也消耗本次许可。框内内容经校验后才能进入 SQLite 事务。任何成功变更均保留此前完整记录和编号计数，以及变更后的状态摘要。撤销检查修订和现态摘要，遇到无关漂移时拒绝覆盖。
3. [独立验收程序](verify.py)没有导入写端或 GUI。它用独立列表逻辑求出预期效果，另开 `mode=ro` 连接并启用 `PRAGMA query_only=ON`。逐项比对状态、编号计数与修订号，检查当前可见行，再用 F5、F6、F7 核对全部、闹钟和日历筛选。它与写端共用协议定义和系统时区库，独立性限于状态转移及读连接。
4. 故障试验先截断一个字符以验证错误帧不会写入。随后对首个有效提交刻意扣住控制器回执。只有只读探针确认其完整且精确的预期效果，才授权补偿撤销，再核对空状态。重放许可已失效的帧也应拒绝。最后从首项重试一次，正常完成请求序列。这里模拟的是丢失确认，未模拟进程崩溃或不可恢复的外部副作用。
5. 按相反顺序撤销所有成功变更，逐次与先前记录和编号计数比对。数据及编号计数恢复，事务修订号继续递增。控制器对空历史再试一次撤销，并验证三种筛选都为空。收据中 `pre_undo_rows` 是最终逆序撤销之前的虚构记录，`empty_at_end` 表示撤销完成后的结果。

摘要许可是受控试验中的内容一致性检查，不提供身份认证或多用户访问控制。程序只适用于受信任的本地测试环境和虚构输入。它不证明真实服务的权限、跨应用控制或不可逆操作的补偿能力。

## 无显示环境复验

[检查脚本](check.py)通过内存中的输入端口替身调用与图形试验相同的 SQLite 写端、只读探针及参考状态机。它不模拟屏幕截图、焦点或按键送达，不能替代真实 Xvfb 运行。

```sh
python3 -B calendar_form/check.py | cmp - calendar_form/CHECK.json
```

本地 12 项人工清单得到 40 次只读状态检查，正常序列有 5 次成功变更和对应的 5 次逆序撤销，补偿试验另计。另有 38 个无效清单被拒、125 条四步短序列全部复原。故障负例覆盖读端不得创建文件、错误内容和旧许可不得复用、旧修订拒绝，以及无关写入出现时不得撤销覆盖。
