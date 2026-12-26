# V4 终态收集 V2：容量、流式实现与保留边界

状态：未执行候选；0 collector / 科学模块导入 / Reader / native / case / 正式数据读取。旧 V1 七件原稿完整保留。正式 V4 源码88件、job `1a2a6aec3fa-d253-18d85`、预算和 E 门均未改。

## 1. 一百万目录项确实不够

以下从固定56单元/112代的完整方法名册推导，未读运行中 study 或 E，不预测各代能否按原时间/资源门完整返回。

|类别|固定计算|数量|
|---|---:|---:|
|训练 Reader|5方法×8seed×2代×1024|81920|
|父候选验证 Reader|56×(135+151)|16016|
|新候选验证 Reader|6×8×(135+151)|13728|
|E Reader|56×3原始独立slot×445|74760|
|合法选择后的 next-use Reader|0到6×8×2|0–96|
|完整 Reader 总数|以上互不重复项|186424–186520|
|native|16×(3×1088 +1024 +256)|72704|

bootstrap 的512 Reader已在 frozen 的第一代父 V1 中复用一次，不再加512。reverse_mode训练每批仍先调用16个真实eligibility，所以该方法每代的1024 native也必须计入；BVLS每代256 native、0训练Reader。零Reader的 gen2 owner reload不加到 Reader 数量中。

每次成功 native至少12个不同的普通文件：INPUT.bin、INPUT_PROVENANCE.json、DISPATCH.json、COMMAND.json、PROCESS_BEGIN.json、STDOUT.log、STDERR.log、ACTUAL_PID.json、PROCESS_RESULT.json、F0_BEGIN.json、F0_RETURN.json、OUTPUT.bin。训练Reader至少CALL_BEGIN/RESULT两件；owned Reader至少另有CONSUMER_OBSERVATION。
因此普通文件下界为：
`12×72704 +2×81920 +3×(16016+13728+74760)=1,349,800`。
加72,704个native目录已达1,422,504项，仍未加其余目录、A2 owner、journal、CURRENT、phase费用、参数原件和元数据。原V1的1,000,000上限必须修正，不将超限称为研究失败。

## 2. 合法完整名册的保守工程容量

A2原 `files::directory_bytes` 在 create、每次begin和finish扫描整个unit，目录和文件一并受131072项约束；本次没有改该科学门。合法完整运行每个unit最后一次E的A2 finish成功，因此到该扫描为止每unit≤131072项。扫描后的 RESULT、process结果、phase结算、evaluate/prepare/retain三段固定host写件、E_ORIGINAL_SLOTS及envelope END合计远少于128项；工程估计统一保留128项，不把后缀误当原131072门已经包含。按56*(131072+128)=7,347,200项。

owned chunk上界：父V共336、候选V共288、E共1176、可选next-use最多96，合计1896。每chunk保守留1目录+64socket，即123240项；成功路径实际移除socket，但容量不依赖这一节省。train/owner-readback不会建立owned transport。固定源、formal、runtime及study共享setup/资产/源清单等额外根合计预留16384项，远大于固定88源、16准备件和固定数量资产、头、schedule、curator及终态元数据。

于是合法完整固定名册的保守估计为
`7,347,200+123,240+16,384=7,486,824 <8,500,000`。
V2工程守卫设为8,500,000项；不扩展任何unit、Reader、native、时间或科学存储预算。对失败/取消、不完整或外部写入状态不作“合法完整上界”承诺；已有原件永不删除，异常超出本次工程边界仍保留现场并失败，不自动改限额。32GiB原普通bytes门保留（56×512MiB=28GiB，另留共享元数据/资产空间）。

这不是把源代码计算当作实测产物数量。真实收档前必须对已经终止的五个原根做stat-only census，实际目录数、文件数、逻辑bytes与空间检查原件单独记录。

## 3. 内存与目录前沿

五模块共约1100行，每件<500行，职责拆开：disk index、stream archive、phase crosscheck、固定56/112摘要、单次调度。SQLite主索引使用WITHOUT ROWID，以短member key为主键，stat以80B整数tuple存储；无整个原路径字典、members列表或三份frontier列表。PRAGMA cache_size=-8192、mmap_size=0、temp_store=FILE，128项提交一次。一次目录列表受131200 fanout边界约束，复制/哈希1MiB一块。

只保留一份ORIGINAL_FRONTIER.jsonl。后续两次完整遍历逐条同SQLite精确比对kind、inode、device、mode、uid/gid、nlink、size、mtime_ns、ctime_ns、blocks，并标seen；扫描结束还查无遗漏且ordered JSONL SHA等于原前沿。原数据只读、不跟symlink、不接受hardlink，不跟外部FilePin。目录与socket元数据完整留在JSONL；socket无普通文件payload，不连接/删除/重建。

原V1中tarfile本身也有隐含全量成员缓存。实际只读ROG Python3.14源码确认：写端addfile总是self.members.append，即使stream=True；V2每个成员之后立即clear该缓存。读端使用stream=True，并断言无缓存。所有expected hash/size/seen存在SQLite，逐成员读回归档，不解包为第二份数据。

COST_RECORDS不再整体json.loads：256MiB总门、每对象8MiB门、64KiB增量读取，逐row同磁盘phase索引匹配。缺失/重复/UNKNOWN保持原语义；逐phase区间与全部问题写JSONL，摘要只留固定总数及前128条问题。原指标仍来自原科学report，不重新调用评分或选择。

## 4. 实际磁盘预留

V1“仅1.01×原bytes+64MiB”的检查没有计入大索引/sidecar。V2在创建index前，依据该次已终态原件stat census计算：

- N为实际目录项数，R为普通文件数，S为原普通bytes。
- F为本次逐行canonical frontier的实际byte数；M=所有普通member name长度加192B之和。
- 未压缩tar保守量P=S+4096R+F+M+256MiB（涵盖padding/PAX/header及固定收集报告）。
- 归档cap A=ceil(1.01P)+1MiB，且A≤96GiB；96GiB只是工程硬守卫，不是固定预分配、更不是正式科学上限。
- SQLite主库cap I=64MiB+4096N，由max_page_count限制；另给journal64MiB、私有temp64MiB。
- 实际启动free须≥A+I+F+M+256MiB+128MiB+1GiB。

实际free使用当时shutil.disk_usage，不用旧Unix记录或猜测宿主余量。后续flush继续检查journal/temp和至少1GiB自由空间；归档前再次检查A+256MiB+1GiB。原始数据已占用磁盘，始终不删除；压缩不假定会节省空间。readback不extract，partial→final只是同目录rename。SQLite保留为工程cache，不塞入归档；归档内frontier/memberJSONL足以重建索引。任何索引或archive超界均失败留原件和partial，不改科学计费/重跑研究。

全量原件归档仍按所有regular byte一次读+归档完整hash回读。收集是结束后的工程开销，不把其时间并入原1200s/56分摊。原gross/phase/native成本嵌套关系、末端写出未知、历史null均保留。

## 5. 静态差异和待根派发

原V1两个入口草稿被V2同名新文件替代，并新增collection_index_v2.py / collection_archive_v2.py / phase_observations_v2.py；V1路径、原source88及正式GO未动。SUMMARY要求root COST_RECORDS存在才可写完整门观察；原件本身始终先归档，摘要失败只记OBSERVATION_INCOMPLETE，不能把原科学失败改PASS。

仍需根在原h真实终态后绑定真实H_TERMINAL FilePin与实际request SHA；候选不自行执行。外3600s/内3300s、2GiB、CPU100、nice15保留为未派发的工程计划。SQLite/stdlib的实际运行和收档耗时尚无观测；本文只作源级审查，不声称已收档、已测试或内存峰值已测。

源码推导新增参考：当前generation_optimizer、native_inputs、native_science_child、process_once、feature_native、phase；现A2 unchanged files.rs/ledger.rs/owned.rs。完整SHA在SOURCE_REVIEW_INPUTS_V2.json中逐项列出。未读取正在运行study、E或任何正式调用返回。
