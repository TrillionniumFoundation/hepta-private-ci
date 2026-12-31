# 完整资源与失败保全

## 数学范围和调用上界

固定 13 个 theta 原点/坐标候选不改变；每点完整 564 节点，合计 7332 节点、10582 动作槽。各点 OPTIMAL 与重新评估的 SELECTED_OWN 各一表，基点另保原固定策略表，总 27 表、15228 值行。27×104×2=5616 个值端点调用。每点至多 52 个选中 Flow，每 Flow 的方向路径另需 4 个根；方向根总量不超过 13×52×4=2704，总显式根构造不超过 8320。实际数须由原数学记录和独立 reader 的平方对闭合，不能预写为上界数。

原数学注册给出 101 个正逻辑文件加 MATH_INDEX，再加 16 个完整变异和 NEGATIVE_INDEX，共 119 件。原单逻辑 32 MiB、总 raw 512 MiB 不缩减；任何失败不退还逻辑字节/名字预留。原输入和负例均未为了时间或压缩率改变。

## 物理输出

每个逻辑原件按连续 2 MiB raw chunk 处理。每块独立 zlib level1，编码块必须不超过 3 MiB；逐块 raw 和 encoded pin 均保存，整 raw SHA 独立于 encoded SHA。编码数学总量硬帽 48 MiB，任一超帽即失败；不假设数学 JSON 必然达到某压缩率。

raw 总量限制推出最多 ceil(total/2 MiB)+119−1≤374 个非空逻辑片。producer 的十个元数据、逻辑 index、完整 INDEX/RECEIPT 使成功文件不超过 387；reader 成功 16 件。owner 最多 192 件（含四个日志，每件 512 KiB），连错误前缀也在完整 640 文件归档门内。每角色 meta 512 KiB，owner 源/输入/日志/meta 16 MiB，编码数学 48 MiB，合计不超过 65 MiB；完整归档目录门额外明确为 66 MiB。

ZIP_STORED 最多 640 成员，每个 UTF-8 名不超过 256 字节，local header+central header+descriptor+双份名字≤604 字节/成员。总 ZIP≤66 MiB+640×604+22<67 MiB，落入 24×3 MiB=72 MiB 连续片硬帽。所有成员全 SHA/CRC/EOF，所有空尾片也保留。26 自有产物加 2 官方文件共 28；含两份至多256 KiB的声明元数据和官方小原件，保守≤73 MiB<96 MiB。若实际前缀超出任何结构门，则不得称完整成功。

OS FSIZE=4 MiB，而本任务所有普通工作文件≤3 MiB（source/input 单成员≤1 MiB，entry≤256 KiB）；原逻辑文件可以大于4 MiB但不会作为一个工作文件落盘。临时工作目录和内存不是96 MiB artifact quota，不能混为一谈。

## 时钟与 CPU

| 进程 | work | close | absolute | CPU soft/hard | AS |
|---|---:|---:|---:|---:|---:|
| producer |180s|60s|240s|150/180s|768 MiB|
| independent reader |240s|60s|300s|210/240s|768 MiB|
| owner（继承bootstrap起点）|550s|20s|570s|90/240s|768 MiB|
| collect reader |120s|30s|150s|90/120s|768 MiB|

全部单 CPU、nice≥15、NOFILE64。owner 90s soft 是它自身 CPU，hard240 允许子进程继承后再收紧；各角色的最大墙钟相加不等于实测时长，也不保证在总 work 内完成。正式平台另施600s、CPU550/560、AS16GiB、FSIZE4MiB；bootstrap590s仅是后备，owner使用同一个 started_ns，不增加新一轮时间。

所有 close 状态先完整发布，信号屏蔽期间装 hard handler；重复 close 只缩短截止。work 过期后禁止新数学，只有已有原件和错误保全。entry 的失败通道同样先 arm 不延长的 close。无法在硬截止前完成的归档只称失败前缀，不升格为完整结果。
