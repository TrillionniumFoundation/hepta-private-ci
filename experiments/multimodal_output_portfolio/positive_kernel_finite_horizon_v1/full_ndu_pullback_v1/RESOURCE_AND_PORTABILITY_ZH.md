# 纯资格资源与可移植性

这是源码约束说明，没有运行候选或量测速度。根代理唯一启动；本机空间不足不降低原门。

## 1. 唯一入口

完整原字目录可位于任意绝对路径 ROOT。命令为 `python -I -B ROOT/source/run_once.py ROOT`。外层仅标准库；child显式加入同一source。纯资格不导入两份MM4向量端口、NumPy、Torch或旧科学源，无checkout、网络、模型、native、目标或嵌入依赖。

|限制|固定上限|口径|
|---|---:|---|
|child wall|120秒|Popen后等待|
|outer wall|150秒|包括前后源及归档的alarm|
|child CPU|soft100 / hard110秒|每进程|
|outer CPU|soft20 / hard25秒|每进程，非合计CPU|
|地址空间|各512MiB|RLIMIT_AS，非已测RSS|
|CPU affinity|1个允许CPU|Linux affinity|
|全部返回JSON|128MiB|逐文件及累计硬门|
|science返回|120MiB|另8MiB预留控制，仍在128MiB内|
|单个child文件|16MiB|返回门及RLIMIT_FSIZE；两流各受此限|
|science capture数|20000|控制文件另列|
|启动可用磁盘|512MiB|现场f_bavail，失败不重试|

资源是上限，不是完成保证。归档若超剩余资源，只保留真实失败和已持久前缀。

## 2. CPU继承

未运行原稿先把父hard降25，再让child升110，普通进程会被拒绝；它已保存在pre_freeze_resource_r0。新稿fork前父soft20/hard110，child自行设100/110，fork后仅父降20/25；异常finally也降回。没有增加原每进程预算或依赖特权。上游若已继承更低hard，入口会失败，不自行提权。

## 3. 磁盘与归档上界

全部返回JSON硬门128MiB，两流各16MiB，三项合计硬上界160MiB。SOURCE_ORIGINALS另保全13件128389字节；协议、清单、before/after、START/STATUS、归档索引为额外控制原件。capture数不等于全文件数。

归档使用标准库ZIP_DEFLATED level6，完整逐成员SHA/CRC/EOF核验，展开与ZIP同时保留。源码没有独立ZIP字节硬门，也未锁定zlib版本，因此不能把经验压缩率说成归档的严格字节上界。512MiB是现场余量门，不是占用配额。若平台单artifact仅128MiB，当前协议不能保证交付；须先具备合法完整运输/存储合同，不能删返回、静默分档或放宽资格。

ACTUAL_RECEIPT只有child通过、源前后一致及完整归档通过才为true。primary错误与归档错误分列，无自动重启。硬杀可只留此前持久前缀，外层normal两流仍需保留。

## 4. 换环境条件

需要Python3.10或以上、标准库Fraction/dataclasses、Linux resource/affinity、ZIP deflate、fsync和create-only普通文件。仅复制13源、PROTOCOL、SOURCE_MANIFEST；不能复制已有actual_v1或ACTUAL.original.zip。

HeptaRuntime私有CPU profile仍须实际核明至少150秒normal、上述CPU/AS门、单CPU、512MiB空闲和足够完整归档运输。profile名称本身不是准入，本文件不启动云端。源可搬位置但字节、89/80/9、步长、bit/宽度门均不变。向量训练所需NumPy/真实owner/tapes/native另属未来profile。

根拟采用的 `/dev/shm/ndu_full_ndu_pullback_29c21622_v1` 也是合法可变ROOT，前提为完整原字安装并由同一入口现场核盘。tmpfs的fsync不产生跨主机重启的持久性保证；完成后根须立即将ZIP和全部小控制原件回存持久workspace/已核远端，并核全SHA。这里不把先前丢失/tmp原件的历史当作可省略长期保全的理由。
