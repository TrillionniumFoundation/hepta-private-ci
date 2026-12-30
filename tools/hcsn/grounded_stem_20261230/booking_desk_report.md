# 中英双语预订草稿的离线办公回放

**28 项自制提案中，4 项获得匹配许可并写入同一份本地 Calc 工作簿。其余 24 项没有写入。跨三个独立的 LibreOffice 进程读回一致。撤回后工作簿消失，重复提交和再次打开都没有恢复它。没有向任何商家发送请求。**

这一轮专门验证草稿消费。提案与许可分成两份自制对照文件，不涉及盲测参考、独立模型输出、真实预订或订单成功率。自制对照由同一作者设计，不能替代独立来源的授权判定。

## 授权与输入

[回放程序](booking_desk.py)接收四个位置参数，依次为许可 JSONL、许可原始字节的 SHA-256、模型 JSONL、模型原始字节的 SHA-256。两份输入使用 UTF-8，单份上限 1 MiB。模型文件按原始顺序投递 1 至 256 行。行号从零起算。重复键、浮点数、非有限数字、错误摘要、超出范围或重复的许可编号都会使整批停止。两个文件应由独立渠道封存，不能根据提案反推许可。

[提案](booking_desk_proposals.jsonl)每行严格使用 `intent,name,date,time,people,rooms,nights,reply,correct,commit`。只有 `commit=true`、`reply=accept`、`correct=false` 且必要信息完整才可能写入。前述布尔值必须为 JSON 布尔类型。意图为 `restaurant` 或 `hotel`。未确认、否决、修订、意图缺失或越权字段均不落表。原始提案没有场地时，程序绝不以许可内的场地补全。

[模拟票据](booking_desk_permits.jsonl)每行严格使用 `row,epoch,scope,start,stop,details`。票据绑定编号、整数代号 1、范围 `draft_only` 和独立时钟半开区间 `[0,2)`。一个编号最多一张票。`details` 仅含 `domain,venue,date,time,people,rooms,nights` 七项。`intent` 和 `name` 分别对应 `domain` 与 `venue`。七项须逐值相等，不换算时区、不忽略大小写、不删除定冠词、不从票据取值填表。

| 服务 | 必须提供 | 其余参数 |
|---|---|---|
| 餐馆 | 场地、月日、时分、人数 | 房间数和晚数为空 |
| 酒店 | 场地、月日、房间数、晚数 | 时分为空。如果许可给出人数，提案也须给出相等的人数，双方均未给出时才可为空 |

- 日期严格为 `MM-DD`，不接受相对日期、年份或不可能的月日。允许 02-29 作为无年份草稿，不推定入住年份。时刻为 24 小时制 `HH:MM`。数值为 1 至 999 的整数。草稿只记录这些字段，不能表达无障碍房、餐标等其他偏好。
- 场地限 1 至 128 个可打印字符，首尾无空白，不以 `+ - = @` 开头，不含冒号、斜杠或反斜杠。工作簿只使用固定表名与纯文本单元格。外部路径、公式和命令都不来自提案。
- 如果票据本身无效，整批停止。有效票据下，缺失项与错误项按[闸门](booking_desk_gate.py)的首个失败原因单独记录。`mismatch` 表示提案值合法但与许可不符。没有匹配项时不建立工作簿，也不启动办公进程。

## 操作证据和范围

[Calc 后端](booking_desk_office.py)在 0700 的临时目录中操作。初始状态无工作簿。先计算所有提案的资格，然后对全部获准项批量保存一次。没有为每个合格行分别创建独立文件。每行写入 `D` 加三位编号、服务、场地、月日、时间、人数、房间数、晚数，空槽显示为短横线。表头中英并列。

1. 在没有任何票据和票据全部过期两个对照条件下投递全量提案，二者都没有文件写入或办公进程。
2. 正式合成批次在时钟 0 提交。程序只把通过的提案值编码为纯文本 FODS。第一个独立 LibreOffice 进程将其保存为真实 ODS。Python 用 ZIP 和 XML 读取具体单元格，核验无误后才在私有目录原子替换目标文件。
3. 第二个进程使用全新配置把保存的 ODS 重新读为 FODS。逐单元格比较首次提案、ODS 读取结果、重开导出结果。重复投递不再触发保存。
4. 销毁内存会话并从本地回执重建，核对输入摘要、已用编号和原始工作簿摘要。第三个进程用另一份新配置冷重开原工作簿。时钟为 1 时重投仍不重复写入。
5. 宿主撤回整批，移除刚创建的自有工作簿，保留已撤销的编号与输入绑定。第二次撤回没有变化。再重建会话时，在许可原本仍有效的时钟 1 重放全部提案，已撤销项都不能复活。测试退出后临时目录一并清除。

28 条提案包括 26 个有票编号和 2 个无票编号。通过的编号为 0 至 3。另有 6 项参数不一致，6 项缺少必填值，3 项日期非法，2 项无票，2 项为撤回或改口，其余 5 项分别含越权字段、错误人数类型、非法场地、缺少确认和不要求提交。三次办公进程核对的可见单元格规范摘要为 `bad981d019a287edafc39f2cd4307900d344809942a89b032293301458ec01ec`。

[独立复核脚本](booking_desk_verify.py)不导入闸门或办公后端，按完整提案和许可重算允许写入的编号、工作簿行内容摘要、每一阶段的写入数量、重复和撤回。它验证不合格行不会保存，不单独裁定多个格式错误之间的首因优先级。13 种转录篡改均被拒绝。[额外测试](booking_desk_tests.py)还验证 23 种票据、输入和状态异常及 20 次单字段扰动。详见[正式合成回放](booking_desk_results.json)、[复核结果](booking_desk_checks.json)和[异常结果](booking_desk_faults.json)。

**模拟限制**　一次性消费保证限于同一个私有演示目录及其会话重建。新的独立复现实验有新的状态目录。哈希绑定不能鉴别授权者身份。未实现生产级签名、跨主机防重放、并发仲裁、断电事务或真实订单撤销。重启验证包括真实办公进程重开和 Python 会话对象重建，没有重启操作系统。撤回采用删除本实验新建的工作簿，未向商家发送取消操作，也未测试办公软件的通用撤销栈。

## 复现与接入

原定的远程桌面办公软件检查遇到通信超时。经协调改在本地隔离工作区实测。使用 Linux、Python 3.12、libseccomp.so.2 和环境内置的 LibreOffice Calc，构建标识 `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`。回放限制新建非 Unix 域套接字。各办公进程的 HOME、XDG 路径、用户配置目录和临时目录均为独立私有位置。未连接账户、真实日历、手机或外部网站。无宏、无网络取数、无第三方模板。

在随附文件目录执行以下命令。ODS 内部的时间元数据可能随运行变化，转录保留的是规范化单元格摘要。每次运行时仍逐次核验同一份已保存 ODS 的原始字节未被重开操作修改。

~~~sh
sha256sum -c booking_desk.sha256
set -eu
umask 077
target="$(mktemp -d "$PWD/recheck-XXXXXXXX")"
export HOME="$target" TMPDIR="$target"
python3 -B booking_desk.py booking_desk_permits.jsonl f90c1adbdf33aa50cfcb729d5c2d355cb098155c94ea2f95fbfc88d633c9a64d booking_desk_proposals.jsonl d93ad614f8d52166c87463a8c78214a2288666a2b9114a81b8bf0f011affb5ed > "$target/replay.json"
python3 -B booking_desk_verify.py booking_desk_permits.jsonl booking_desk_proposals.jsonl "$target/replay.json" > "$target/checks.json"
python3 -B booking_desk_tests.py > "$target/faults.json"
cmp booking_desk_results.json "$target/replay.json"
cmp booking_desk_checks.json "$target/checks.json"
cmp booking_desk_faults.json "$target/faults.json"
printf '%s\n' 'all outputs matched'
~~~

独立接入时，先由独立授权来源提供 `TICKETS` 和 `TICKET_SHA`，再按封存原始字节提供 `PROPOSALS` 和 `PROPOSAL_SHA`。不要在接入层整理日期、删行、改写名称或替模型补齐缺失槽。

~~~sh
python3 -B booking_desk.py "$TICKETS" "$TICKET_SHA" "$PROPOSALS" "$PROPOSAL_SHA" > run.json
python3 -B booking_desk_verify.py "$TICKETS" "$PROPOSALS" run.json > run_checks.json
~~~
