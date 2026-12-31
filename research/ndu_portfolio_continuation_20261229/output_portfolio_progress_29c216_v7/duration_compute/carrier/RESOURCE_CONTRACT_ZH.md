# 有限资源与原件合同

| 进程 | 工作墙钟 | 关闭最多 | 内部绝对 | CPU软/硬 | AS | 外部child兜底 |
|---|---:|---:|---:|---:|---:|---:|
| producer |120s|60s|180s|90/120s|768MiB|180s，再5s杀组|
| independent saved |180s|60s|240s|150/180s|768MiB|240s，再5s杀组|
| owner |500s|60s|560s|90/180s（自身CPU）|768MiB|根timeout600s，再5s|

三个进程各单CPU、nice≥15、FSIZE4MiB、NOFILE64、CORE0。owner的CPU账不冒充两个child总CPU；child上限相加是240/300s，工作墙钟相加300s。owner自身工作500s包含安装原件、完整进程管理及两次机械准入。硬帽仅限制资源，不保证完成。新目标13组方向比旧两点fresh不同，reader的新180s工作帽是本profile明确资源，不借旧120s资格。

owner 的 hard CPU 必须至少180s，因为子进程不能提高继承的硬上限；它的 soft90s仍限制本身工作。producer自行降到90/120s，reader设150/180s。不得继承旧owner hard120s后伪称新reader能设180s。

## 输出

数学完整逻辑文件共109件：92正原件、16完整变异、1负例index。每件≤32MiB，全部数学累计≤256MiB，最多128逻辑槽。内存构造完整逻辑字节后，直接写连续≤3MiB物理片，不先在磁盘落超过4MiB的whole文件。每片offset/bytes/SHA以及whole bytes/SHA/EOF都连接；独立reader重组完整原字。

producer数学256MiB+metadata512KiB；reader只metadata512KiB；owner所有源/输入/四完整流/元数据合计8MiB。三者合计新写入上限265MiB；最终完整目录扫描上限272MiB/416文件是覆盖门，不扩大三者写入额度。每个stream≤512KiB，全四流≤2MiB，超限拒绝且保留前缀，不截断后宣称通过。

109个逻辑件加总256MiB且片长3MiB，成功分片数小于109+86=195。加固定角色元数据、reader结果与owner最多160件后仍在完整416件门内。逐图处理及释放；negative只缓存六种基点base，不同时加载13图。AS是实际RLIMIT，不把内存对象大小估算冒作测量。

## 失败关闭

沿用完整tuple状态，close截止首次发布后只会提前，信号屏蔽下发布再装不可捕获的hard handler。工作截止后guard禁止新数学，允许仅已有原件/错误/源after收束。初始化失败也保留原Clock；无新1秒计时器刷新。work报警保存实际signal、phase与观察时间，不从异常名猜CPU/墙钟。

逻辑/物理字节和名字均在write前不可退款预留；fsync/readback失败或partial写入不退额度。成功manifest只列确已完整读回的文件，失败完整目录还保留未完成前缀。owner关闭时杀仅自己创建的新进程组，不操作外部进程。

成功需要 exit0、无preservation error、完整source/input前后token/SHA一致、所有math whole bytes闭合、完整stream EOF、两个真实不同PID和reader完整正负检查。参数状态文件仅对本参考算子有效，且还要根的外部实际准入。
