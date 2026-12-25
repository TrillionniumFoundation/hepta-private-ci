# Worker command receipt 的精确字节回读修订

## 已确认的实际失败与源码原因

Root 报告 v4 H 1a2ac7d69b3-d253-25131 的完整退出为1；它不是17项全通过。
请求摘要00b58dd820a9a647639ff4b19d739b27572cd4be2dab3adab4908be160ae12b1。
实际 RESULT 为3969682 B，SHA256 2f0fe412d6b4dbdf1f514a155cebb79870a2a79b6ef849326aaa72169dd271ec。
首错 returned_and_persisted_command_same；framework cases=0。
同次六个 explicit_profile_ 原生测试已由Root读取确认全部PASS；原command return0、wait/ECHILD/group-absent/双EOF均成立。
这是原生子命令结果与外层收尾结果的分列，不把整个v4失败改写成成功。
本包源码审计读取的是既有固定v4 source；上述实际原件状态来自Root的已核报告，本包尚未自行取得完整新RESULT。

owned_command.run 最后调用原 byte_inputs.write_json(report)，然后将原Python report对象作为返回值。
write_json 使用 json.dumps(value,sort_keys=True,separators=(",",":"))加换行和UTF-8。
WorkerDisk.license_link 把 stamp(st) 的原生9元tuple存入license_identities；report递归引用它。
JSON线把tuple编码成array，json.loads得到list。
因此只要该身份已生成，原返回tuple与已保存list的Python对象比较就会为false；字段内容并未因此不同。

## 唯一生产改动

worker_checks.py 仅1 hunk，4增/1删。
所有已解析receipt的argv、整数退出码、流字节/SHA、wait、ECHILD、进程组、EOF、first_error/cleanup门均不变。
stdout仍与原保存的stdout逐字节相等。
成功分支现在按原write_json的全部格式选项重新编码整个returned receipt，并与原receipt_raw整字节相等。
没有挑字段、删字段、转换后只比摘要或忽略未知字段；任何JSON线上字段变化或多余空格都会被拒。
新增allow_nan=False使NaN/±Inf在重新编码前失败；对有限JSON值它与原writer生成完全相同字节。
返回线仍受1 MiB帽，原读取门和原32 MiB writer未改。
原owner、writer、磁盘计量、Rust源码、8命令/17项、所有既有资源帽都不在此patch范围。

这是一项wire等价修复，不声称原生tuple/list类型一致。
Source producer只生成原已审字典与JSON可编码字段；自定义对象/不可排序key等仍失败。
原stdout与源身份门不因receipt的JSON归一化而变宽。

## 八项真实文件/子进程反例

每项调用一次原owned_command.run，真实启动固定/usr/bin/python3.14短脚本，保留其完整日志、receipt、wait/ECHILD及进程组观察。
没有模拟Popen、wait、EOF或physical MAC，也不调用Cargo/模型/AD。
FixtureDisk只量新owned fixture目录，用实际symlink/target的stat构造嵌套tuple；不冒称覆盖生产五根磁盘的全部分支。
控制注入只发生在真实owner已经返回/关闭之后：返回字段变化或当前fixture-owned receipt追加空格。
原receipt先完整另存original.receipt.json；原历史目录完全不写。

|项|预期|
|---|---|
|R01 原Python tuple比较|真实owner成功，旧wrapper指定拒绝|
|R02 新完整字节比较|同样实际tuple，完整通过|
|R03 返回嵌套字段+1|完整字节比较指定拒绝|
|R04 保存文件追加空格|JSON语义相同，整字节仍指定拒绝|
|R05/06/07 NaN/+Inf/−Inf|ValueError；不允许非有限值成为合法receipt|
|R08 原expected-nonzero分支|真实child退出1、原owner失败receipt保留，原指定负例分支通过|

原native闭合异常与capture/close次错分开保留；全部八项没有新physical-模型意义。
成功计划owned调用8次，其中7次run正常返回、1次按原非零子进程分支抛错。
Wrapper正常返回2次，其余6次为本计划要求的拒绝；不得写成8个实际子程序均exit0。

## 固定有限合同与后继

单独fixture H为60s/512 MiB/CPU100；工作45s，最后盘点/stdout后55s；不睡眠等待。
每child最多3s，原owner有自己的最多5s清理；任何总期限触发保持失败，不加时。
流各64 KiB，8条命令；最终≤64个文件/8 MiB。source与Python首末整读/hash；显式bootstrap读≤64 MiB/256次。
原IO只在fixture进程内收紧为读64 MiB、写4 MiB、单metadata32 KiB；所有production源字节未改。
fixture两件最终metadata各≤1 MiB；原owner流写另有总1 MiB上限，所有实际输出还受完整8 MiB盘点门。
H完整0、首末身份和全部原件是Root后续实际验收条件；当前全部actual字段null。
v5将另作独立根并纳入v4历史失败与第六根磁盘；本fixture不代表v5构建已成功，不重复proc6/finish5/copy3。
