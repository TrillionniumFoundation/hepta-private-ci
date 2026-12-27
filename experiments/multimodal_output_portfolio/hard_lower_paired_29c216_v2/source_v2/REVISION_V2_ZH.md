# Paired V2：目录保全与原 normal 表示

V1 MF `04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b`、174成员源档、旧HANDOFF及所有科学来源保留。V1尚未运行本双臂实验，被完整独审标为HOLD。V2有新source身份、profile `ndu.mm4.hard-lower.paired-once.v2`、ROG根 `ndu-hard-lower-paired-29c21622-20261227-v2` 与normal key。输出的v1 schema保持表示兼容，由新profile/source manifest/run binding精确区分。

## B01：成功ACK之前持久化目录项

原 `hl_io.write` 只有file fsync和全字节回读，没有将新文件目录项持久化。V2新增 `durable_directory`：每个新目录同步自身和父目录，缺失祖先递归采用同一语义；已有路径只接受实际目录，拒绝最终symlink。`write`保持create-only和byte cap，在file fsync后、全字节回读／返回前执行父目录fsync。`sync_file_and_parent`在接纳旧helper生成的NPZ/log和完整ZIP时，同步文件及父目录后再核完整身份。

Retention的root/blobs/entries/seals/comparisons均由新目录原语建立。每个blob/part、entry、comparison、payload seal和INDEX仍经过原 `_write`，只有write成功后才登记／返回。因此durable ACK和payload seal ACK蕴含所引用新增文件的数据与目录同步。finish失败后仍closed，不重试。

math/reader/outer输出目录、reader journal初始目录项、子进程日志初始目录项与最终归档也闭合。installer独立采用同一语义，不import候选；源chmod444后再同步文件和父目录。任何mkdir/fsync/readback失败均抛出，没有捕获后仍返回durable/verified的分支。primary/cleanup错误分列不变。硬终止或ENOSPC可能留下不完整前缀，不能判成功。

保证只到操作系统fsync的声明边界，不扩为任意硬件／分布式存储保证。新增同步I/O仍受原1100/700/3700秒及文件上限约束，没有改变科学调用、放宽资源或保证完成。

## B02：按固定来源解析原 normal

Joint、Direct各science+reader共四对STATUS/LOGS是tool.content单text封套。pure8 STATUS/LOGS是平坦parsed JSON；729/903字节原件和pins均不改。

`normal`必须显式提供representation：四历史调用点固定tool-envelope，pure8固定flat-json。flat要求dict/job_id且不含content/structuredContent/isError封套字段。不存在失败后自动猜另一个表示，没有给原件造封套。随后仍使用同一success0、完整/持久化、无重试、两流EOF、bytes_hex/text同字、seen/stored、无截断/错误门。

`metadata/NORMAL_REPRESENTATION_METADATA_CHECK.json`仅标准库读取固定五组既有控制，核格式和原字；未调用本包normal函数或重跑pure8。

## 数学与实验不变

旧base80源、lower15源、shared/direct反向、原目标、checkpoint与费用原件全部原字。`hl_arm.py`、`hl_cache.py`、`hl_reports.py`不变。仍同B2 shared BEFORE、一次1/16、原块归一化／投影；Joint11块，独立Direct8块/mask15，不取Joint AFTER。4732 Recorder、640payload、40provider/200inner、32LINEARIZE/8VJP和167native callback均不变。每臂三份旧export只读一次；N7目标0读取。

新包仅source-only。实际安装、旧环境路径、资源、root publication/run binding及唯一START仍归根。预飞作为后置独立附件绑定V2MF，避免循环身份；预飞不替代科学准入。

## 原件差分

`V1_TO_V2.patch`覆盖旧173件的全部修改；`metadata/V2_DELTA_IDENTITIES.json`列全部旧新SHA和未变件；`provenance/paired_v1/`保留旧MF/HANDOFF/STATIC/sealer与正式同行HOLD。冻结后新问题另版。
