# 有限计数与容量，非完成保证

本表是执行器实际强制的上界。它不由历史成功大小外推，也不保证给定 600 秒内达到四例 epsilon。达到中途字节/时间帽应保留 FAIL 前缀。

## 数学计数

完成 S 次 split：point/root≤5+2S、cell≤1+2S、prune≤S+1；split_start/finish 各 S。连 input/final 在内完整记录≤9+7S。每例 S≤2048，故 point/root≤4101、cell≤4097、record≤14345。四例最多 16404 个根、16388 cells、57380 records；只是上界，actual 由原记录返回。计算复杂度为精确 Fraction 算术，不把一次操作当常数 bit 成本。

最宽 point 行≤24 个有理数字段；cell 行≤23 个，其他行更少。每个分子/分母≤8192 bit，规范有理字符串保守≤4937字符。加有限键名/标点/有界 id 后<128 KiB，新增1 MiB行帽不会缩掉满足本固定形状和原 bit 帽的单行。总迹并无如此小的普适上界，仍显式受下面资源帽约束；不隐去这一区别。

producer 仅四次 solve，另五次无根的原始输入 qualify 负例。reader 四次完整 positive verify、一次 cap-zero positive、16次预注册 negative verify，共21次。负例失败即记录实际拒绝；没有第17个可选有利负例，也没有第三次 producer。cap-zero 的五个旧根只验证端点，不重构。

## 写入容量

|类别|工作写入|关闭预留|文件数帽|
|---|---:|---:|---:|
|producer 原件|30 MiB|2 MiB|64|
|reader 原件|2 MiB|2 MiB|64|
|owner raw：source、inputs、四流、gate 等|3 MiB|1 MiB|128|
|合计 raw|35 MiB|5 MiB|256|

每次写在 open/write 前发布完整 byte/name reservation。失败和 partial write 不退款；成功大小另取实际 EOF。每文件≤3 MiB，故满足正式4 MiB工作文件上限。四条捕获流各≤256 KiB，超过即失败，不称完整日志。单例迹最多30 MiB/10片，四例合计受 producer 工作30 MiB共享帽约束；完整四迹的分片总数≤13。没有强制各例平均分配额度。

raw 总量≤40 MiB。所有归档名 UTF8≤512字节、最多256成员；普通 ZIP_STORED、非 seekable 流每项 local30 + central46 + 两次文件名1024 + descriptor16，保守≤1116 bytes/member，EOCD22。因为数量<65535，offset/size<2^31且 allowZip64=False，不需要 ZIP64 extra/EOCD。因此：

`logical_zip ≤ 40*2^20 + 256*1116 + 22 = 42,228,758 B < 42 MiB`。

固定14×3 MiB提供42 MiB硬帽。所有 ZIP 写入，包括异常 context close，都经过同一个 sink；每片硬帽和逻辑帽在写前核。manifest≤256 KiB、STATE≤256 KiB，加平台两件各≤128 KiB仍<43 MiB收件，远低于96 MiB。caller artifacts16件＋平台2件=18<32。源归档≤1 MiB、展开≤1 MiB、review≤256 KiB；正式两件私有输入总≤1.25 MiB<8 MiB，且2<16，单件<4 MiB。平台私有传输 ZIP 也小于4 MiB，不靠压缩满足门槛。

本任务自己的 raw+ZIP+terminal 内容帽≤82.5 MiB，另平台文件/源码 staging/私有输入属于已单列小量，仍低于96 MiB量级；此句不是任何文件系统物理峰值、块分配、free-space 或 cgroup 定理。inode、extent、外部日志和 root 既有 source/delivery 不冒称已纳全局物理余量。

## 时间、内存和信号

owner：480 work +60 close / absolute540秒；CPU500/540，AS1 GiB，FSIZE4 MiB，NOFILE64，CORE0，单 affinity CPU，nice≥15。两 child 各180+30/210，CPU180/195、AS1 GiB，其余同；顺序总 child absolute≤420秒，余60秒 work 供准入/保存，关闭60秒独立；这只是配额，非一定完成的性能承诺。

父进程 hard CPU540 在 fork 两子时均足以继承子 hard195，不先不可逆降低到更小值。Popen 与 owned PID 发布期间暂时屏蔽注册信号；child 装好自己的原绝对时钟后解除屏蔽。关闭前先发布一次不可延长截止并装 hard handler，再格式化错误/做 I/O。后续 close 只能缩短；没有重新创建 Clock 或加新一分钟。外层本地 normal 额外 timeout550秒、TERM 后5秒 KILL；云正式 wall600/CPU550-560/AS16GiB 是更外层上限，本程序不扩大它。

每角色保留最多四条 bounded trace，reader Python对象与 Fraction 的精确 resident 大小没有资格化；AS1GiB是可执行硬帽，达帽保全失败，不声称已证明最坏实例能驻内存。所有程序尚未运行。
