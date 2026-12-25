# Worker v9 六路径隔离 r2：已知任务范围与只读权限修订

## 当前事实与边界

这是尚未执行的 source-only r2。v1 源码与计划保留，未执行；本批不生成实际 AUTH 或可派发 REQUEST。r2 使用 source_v2、repair_v2、AUTH_v2.json 和独立 v2 key，不复用 v1 输出。原 v9 RESULT 固定为2428670 B / 5a546c3c9525bb6e3ce3cea269d83b2dd853f9a1784389e91157127fe8dcdd82；其失败和全部原件不改。
Root后续六次file_info给出同一当前version 66306:57965134:30241817:1798190243121268628:1798206266651111468：普通文件0600、uid/gid1000、nlink17，30241817 B / e99fa02d528f1a44d1e371af92cd63c149ead8952a7146ab6bd539c6e8cf2dab，xattr为空、ACL摘要为空表摘要。
这些值是后续当前观察，绝不倒填v9失败瞬间。

只处理PLAN中A/B/C三个任务缓存根的六个固定primary/alias。
成功时三组新inode两两不同；组内两名同inode、nlink恰2；原payload、0600、uid/gid1000保持。新payload的mtime也设为固定原值，ctime/inode必然改变。
不寻址、不打开、不写未知另11个名字。解除六已知名会使旧inode nlink17→11并改变ctime，未知11名的共享inode元数据自然反映该变化；Root已明确认可。
旧fd只以O_RDONLY|O_NOATIME打开，代码不对它write/chmod/chown/utime，首末全SHA独立核对。

## 普通只读权限修正

v1 的 file_read 无条件请求 O_NOATIME。Root 已核系统解释器属于 uid/gid0，任务 uid/gid1000，合同没有 CAP_FOWNER 前提；该打开会被权限拒绝。
r2 对 AUTH、来源、解释器、旧 RESULT 和输出读回只用 O_RDONLY|O_NONBLOCK；共用 opened 仍加 O_NOFOLLOW|O_CLOEXEC。九字段 stamp 不含 atime，故允许正常读取引发的 atime 变化，无须修改内容/权限或假设能力。
旧 pack 在六份当前完整 stamp 已核 uid/gid1000 后仍只读 O_RDONLY|O_NOATIME|O_NONBLOCK；本项不放宽旧 pack 门。

## 已知任务闭合与竞态边界

POSIX不能原子替换两个名字。本候选也不把lstat后rename称作原子CAS；外部未知writer的排除固定为 null。
Root 只声明本次维护相关的已知任务由其单调度、已知任务清单完整且当前无已知冲突操作；维护期间不另派会修改这六名或三个stage的已知工作。这个声明不包含其他用户/未知进程。
AUTH 的 known_H_statuses 是有限的1至32项实际终态投影，job_id互异，必须含本次 v9 H 1a2ad708b9a-d253-26c75 且其exit_code=1；每项包括 request_digest、整数exit_code、terminal_confirmed/complete/durable/stdout_eof/stderr_eof五个真实true。Root从原实际状态提取，不把缺失字段补成true。
原八个已知unit及其观察直接来自已固定完整v9 RESULT，不要求重跑扫描。其两个快照完整保存到新结果：matches为空，但cwd_permission_denied=7、cwd_coverage_complete=false、proves_no_retained_root_writer=false。八unit当时未匹配不等于全局无writer。
新代码另核v9的两个直属命令恰为six_explicit_profile_tests和compile_real_worker_host、returncode分别0/101、wait_returned/waitpid_ECHILD/process_group_absent全true、两EOF全true且cleanup_error为null。这是命名直属进程的历史闭合证据。
AUTH完整性声明的已知范围由其终态清单与固定v9历史清单共同记录。若Root知道额外相关H/复制器，须先闭合并加入记录；脚本不自行发现所有外部进程，也不把H终态扩大为未知后代不存在。

操作每步检查固定dirfd/目标与fd身份、旧inode内容字段和预期nlink、空xattr；目录逐级O_NOFOLLOW。新链接用os.link的EEXIST拒绝语义，最终重开canonical父路径。任何已观察不符都会拒绝并保留partial。
这些是观测性拒绝机制，不能排除两个检查之间的瞬态变化或同uid对私有stage的干扰。rename到已检查的backup也不是原子CAS；不能声称未覆盖任何并发外部新对象。若要求对任意未知writer的无干扰证明，此源包不提供该保证。
Root可核已知工作静止后评估是否派发；AUTH不要求其把未知外部排除填true。成功只说明记录的检查时点和本次字节/链接门通过，不保证未来Cargo或复制器不会重新加链接；后继原nlink门继续生效。

## 固定算法

1. 核AUTH、自身/PLAN freeze、系统Python和完整原v9失败RESULT；固定来源本轮首末重读，纳秒字段用Python整数。
2. 六目标lstat必须完整匹配当前九字段stamp；三个stage名必须不存在；预留3B+8MiB空间。
3. 打开已知A primary的只读旧fd，核完整SHA、size、空xattr。六名同inode由六份exact stamp相接。
4. 三根各建0700 stage，各O_EXCL建new.payload，分块复制B字节，fsync并完整读回SHA；三个新inode须互异且异于旧inode。
5. 每组把旧primary/alias依次rename到stage的唯一old_primary/old_alias，再用os.link的EEXIST语义把新payload安装到空原名。不会blind overwrite后来出现的目标。
6. 两个目标加stage恰三链接后删new.payload暂存名，本组变成恰2链接。三组均安装后才释放旧backup。
7. 核每个old_*仍是旧inode，移除六个已知backup，逐次旧nlink=17−removed；删除空stage。
8. 三个新fd末次全SHA，重开六路径父目录核canonical inode，核组内完整stamp/nlink2；旧fd末次全SHA和nlink11。
9. 来源首末pin及本次metadata稳定，保存RESULT/清单和输出后的终端IO账。

rename旧名到backup不改变链接数，直到第7步旧inode仍有17名，其中六名只是位置改变。
保留backup减少异常时的对象损失风险，但不构成全局互斥或两名原子替换证明。

## 异常与持久记录

每次缓存namespace变更前写intent，系统调用返回后记syscall_returned、目录fsync状态与旧fd实际stamp，再写done。每个完整journal记录fsync，相关目录也fsync。
内核调用、fsync或H终止仍可留下“操作发生但done未保存”，必须记partial，不推成未执行。
任一失败停止后续目标变更；不自动rollback、重放、换key。副本、backup、已安装名字和部分journal原样保留。
固定路径的有界末次只读metadata观察写入结果；没有完成的payload read不补SHA。
同stage或output已存在就拒绝，避免把旧partial当新运行。
Root之后凭intent/done、syscall_returned及六个实际路径另审恢复；本包不自动决定恢复动作。

若AUTH/source不合格且尚未取得output owner，允许只有stdout/stderr失败，此时目标尚未变更。
末尾RESULT/清单/close失败会令H非零；不得只看先写出的中间passed字段跳过完整H终态门。

## 固定预算

B=30241817。物理新增payload最多3B=90725451字节，backup只是原inode目录项。
按原计量器“每名字收费”的瞬时额外峰值为7B=211692719字节：
先加3个stage名字，每组装入2个目标再删1个stage；最后组删stage前共13个payload名字，比原6名多7名。
成功后仍是6个同长度目标，stage全删；但inode和父目录metadata已合法改变，旧摘要不恢复。

显式原payload读取为11B：旧初核1、复制读取3、副本读回3、新末核3、旧末核1。
双遍来源保守预约加三个输出读回，总正常预约≤355060345 B，低于384MiB。
总帽：512 read、512 write、512 open、4096 metadata、64 namespace、128 fsync。
正常namespace34次（30缓存步骤+4输出名），正常fsync≤108。
每次read/write请求在系统调用前预约，短读/短写也记真实返回及失败部分。

主体帽352MiB读、96MiB写预约，448 read/write/open、3584metadata、48namespace、112fsync。
关闭总帽384MiB读、128MiB写预约及上述总计数，预留32MiB读和有限调用用于首末/失败收尾。
journal≤1MiB、RESULT≤1MiB、manifest≤64KiB；正常输出3件。
固定H120s/256MiB/CPU100%，主体90s、关闭110s。合作deadline不能抢占阻塞系统调用，H终止后的partial如实保存。
上述仅脚本显式IO；不声称解释器启动和stdlib内部导入经过同一账本或完整158模块认证。
系统Python7477160B/52e0a13e…和两个运行源实际首末核验；没有Torch、NumPy、Cargo、网络、模型、AD。

## 既有方法与新epoch

借用原prepare_cache/worker_cache_reuse的“exclusive新文件→分块复制→fsync→全SHA读回”方法，以及byte_inputs九字段stamp顺序；不导入绑定其它root/完整2268缓存的整套helper，也不重新物化完整缓存。
这是新单文件维护实现，旧资格不覆盖它，没有新H通过预填。

RESULT明确new_retained_epoch_established=false。Root须先核完整H、journal、六新路径、3互异inode/每组2链接/原SHA、旧fd末pin及旧失败/source首末。
新构建候选再显式绑定repair RESULT/清单和旧v9失败，运行原1278 owned、2268 cache、完整source/tree/配置等内容门，字节pin与nlink2不放宽。
WorkerDisk在新epoch首遍建立新自然metadata基线，并在同epoch末比较；旧v9的before/after摘要保持原值。
六inode/ctime和相关目录metadata由本次操作改变；旧报告无逐路径inventory，不能声称已证明除此之外全部旧metadata逐字相同。
新epoch是独立基线，不把旧retained失败改成成功，也不以净bytes/entries零差替代身份。

本批冻结源码、计划、合同、差分及审阅清单，并给最小AUTH字段schema；不创建实际AUTH或运行请求。未来AUTH必须使用r2字段，不沿用v1的全局互斥声明。
repair_H、实际after、retained新基线和后继Cargo结果均保持未发生。v10后继仍须固定既定v9树+已存在MODULES+单行macro补丁，不纳入新encoder8源码。
