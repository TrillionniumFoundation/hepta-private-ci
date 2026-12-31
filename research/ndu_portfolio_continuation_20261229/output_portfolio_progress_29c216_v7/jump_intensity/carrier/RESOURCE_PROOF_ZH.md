# 固定jump图与原有限owner的资源闭合

本文区分可执行硬帽、固定形状单项上界和未证明的完成/驻内存资格。没有由历史实际耗时或压缩率推导本轮保证。

## 注册计数

四个split cap分别2048、128、512、128，总2816。原数学骨架对每S有point/root≤5+2S、cell≤1+2S、trace行≤9+7S。因此四例至多5652 point/root、5636 cells、19748行。六个诊断额外6行、仅3个Q96根，总producer构根上界5655。reader逐个平方/栅格核保存根，零构根。

直接登记的入口：producer四solve、一次六项diagnostics、八次无根qualify负例；reader四case正例、一diagnostic collection正例、一cap-zero正例、18case负例、2diagnostic负例。即case verifier共23次、diagnostic verifier共3次，不把这些数说成全部helper/Fraction调用数或常数bit成本。

完整success producer至多38个文件：common8＋fixed/domain2＋diagnostic6/index1＋四组CLOCK/TRACE8＋共享30MiB最多13个trace片。reader固定35个：common8＋父全索引/cap2＋diagnostic verified1＋case verified4＋20negative。失败可追加FAILURE_PREFIX；仍受各角色64-name硬帽。source全部受64-member/1MiB展开门，实际冻包计数另见manifest。

固定schema每个数学输入有理数≤64bit、输出≤8192bit。core已给单record保守836608B上界；原1MiB trace行门保留。每个变异包含两条完整原/替换record与完整input，3MiB单项门执行前实际检查。故意无效float放完整JSON字符串中，转义所需余量已留在core的128KiB结构项；每项仍以真实编码长度核，不仅依赖纸面估计。

## 不退款写入与保存

|类别|work|close|name cap|
|---|---:|---:|---:|
|producer|30MiB|2MiB|64|
|fresh reader|2MiB|2MiB|64|
|owner raw|3MiB|1MiB|128|

每次写在open/write前保留完整byte/name额度，失败partial不退款。单文件≤3MiB；四完整child流各≤256KiB。source、review、所有原始输出、失败前缀、指数和终末都在相应账户内。达到帽失败，不删除字段或筛选负例。诊断每写一件即fsync并全字回读；只有六件全到位才写complete index。

固定输入的最大总数学输出没有被证明必落30MiB/2MiB工作帽，reader最坏Python/Fraction对象也没有被证明必驻AS1GiB。hard cap是明确失败边界，不是性能承诺。

## 普通单盘ZIP分片

raw合计≤40MiB、≤256成员，UTF8路径≤512字节。沿父同一个非seekable ZIP_STORED sink，allowZip64=False；local30＋central46＋两次名字1024＋descriptor16，至多1116B/member，尾EOCD22。因此：
logical ZIP ≤40×2^20＋256×1116＋22＝42228758B＜42MiB。

固定14×3MiB（含零长尾片）承载同一个普通ZIP流，不是multi-disk ZIP，不产生第三份整档文件。所有正常及异常close写入均经同sink写前高水位帽。manifest/STATE各≤256KiB，caller16件＋平台2件＝18＜32；caller加两128KiB平台件＜43MiB＜正式96MiB收件帽。每工作文件＜4MiB。

SOURCE.zip及展开各≤1MiB，root review≤256KiB，私有输入固定2件≤1.25MiB；公开profile承载条件不靠压缩。raw＋archive＋terminal自有内容帽82.5MiB；source staging、private input、平台文件另列小量。此为逻辑内容表，不是free-space、inode、ext4物理峰值或aggregate cgroup定理。

## 原时间合同不变

owner480work＋60close／absolute540，CPU500/540，AS1GiB；两role各180＋30／210，CPU180/195，AS1GiB；均单affinity CPU、nice≥15、FSIZE4MiB、NOFILE64、CORE0。四case各35s软边界，并受role work_end−5s限制；诊断也受同一work origin约束。

两个210s是各child内部Clock绝对帽，不含父Popen、模块启动、轮询和完整保存，不能据420s声称必有60s工作余量。owner真实540s绝对门独立生效，任何关闭重入只可缩短原截止。parent hard CPU在spawn时足以让child继承195s。Popen/owned PID发布期屏蔽注册信号；child装好原Clock后解屏蔽。

本地normal外层timeout550s/TERM再5sKILL；正式云profile外层600s/CPU550-560/AS16GiB。没有放大官方profile，也没有保证任一资源在执行时ready。实际wall/CPU/信号归因由原PROCESS和外部终态共同给出。
