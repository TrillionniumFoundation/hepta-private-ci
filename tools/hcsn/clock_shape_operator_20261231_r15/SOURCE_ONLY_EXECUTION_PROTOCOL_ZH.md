# R15 source-only 单次执行外合同

科学对象仍为37790bbac788bcc52818ddb2e709b445831faaac的三件Python，未改任何目标、分支、误差门或科学预算。源全文独审见2718501f。新增外包装只做来源验证、单次启动、监督、回收及归档。

## 源、程序和产物根

透明单文件 `CLOCK_SHAPE_R15_SOURCE.py` 为66852字节，SHA256 `43b1ec41e59a06bac77bb48f836b94aa2f8a00955cf24190e58208c996f65676`。它含三件原科学源和一件监督源，原文本总60550字节，无压缩、数据附件、下载或依赖安装。监督源SHA `7b42d14fe6f346dc6575144912580ffa778d777df52df09d70814fd2e28d86b7`；manifest SHA `21cb11c5ffc41be3c82f0d04e3fab434bf36a2f90577b12889080cbf0520bc52`。

正式执行CWD须为规范化真实目录，位于/content、/kaggle/working或Path.home()/work/hcsn-audit-3c210f35677b之内。拒绝/tmp、/dev/shm、/run、/proc、/sys及RAM/pseudo文件系统。只排他创建CWD/hcsn_clock_shape_r15_37790bba_v1，内含source四件源加manifest；科学程序输出固定于outputs/hcsn-clock-shape-r15-20261231-v1。最终CWD/CLOCK_SHAPE_R15_RESULTS.zip须事先不存在；禁止覆盖已有请求或用换根重派补考。

所有源落盘fsync/逐字读回，四源和manifest在启动前后核对。科学源的输入没有来自先前观测的数值数据。科学进程只启动一次，-I/-B隔离并关闭pycache，库由固定绝对文件路径导入。

## 预算和独立监督

从透明payload的BOOT_STARTED（os/resource/signal/time预导入之后）计时：默认、解阻塞SIGALRM70秒，整个payload不延长。原科学程序保留自身60秒默认SIGALRM与20秒科学预算。监督父进程AS128MiB、CPU65/68秒、FSIZE8MiB；唯一科学子进程AS128MiB、CPU55/59秒、FSIZE1MiB。两进程固定同一个实际允许集合的最小CPU；父+唯一子进程的AS上界之和为256MiB，不是整个Colab/Kaggle内核或平台的聚合内存保证。

子进程PDEATHSIG=SIGKILL，读回父PID、自己PID/PGID/start_ticks、AS/CPU/FSIZE与亲和性。Popen尝试前将实际启动计数写为null；返回后先保留1次启动事实，再读取PID属性。未明确返回不能说0次执行。WNOWAIT保留未回收的组首PID，所有组信号在wait之前发出，回收后只读观察组缺席，绝不向已回收PGID发信号。每个FD关闭独立处理，异常仍继续回收。64秒主动监督截止后只做同组回收/保存，70秒默认硬限仍独立有效。

最多128个普通、无链接归档成员；每件≤1MiB，总原始字节与ZIP均≤8MiB，70秒包含归档和COLLECTION落盘。原科学部分没有子进程；外包装实际有且仅有一个科学worker，这两个计数不可混同。COLLECTION在ZIP之后写出并由最终stdout附原件身份和包含落盘的耗时；ZIP包含源、日志、已存科学结果/字段及监督收据。强制终止只能保存已落盘前缀。

## 正式资源顺序和身份

逻辑科学ID固定hcsn-clock-shape-r15-20261231-v1。先fresh HeptaRuntime evaluate/plan，优先Colab的普通CPU。旧tomas UNKNOWN资源继续隔离，不分配其槽。可用sunfo或qiqian须按当时原生状态与根协调选定；账户别名只在私有资源回执中保存。

Colab普通CPU正式plan ID固定 `hcsn-clock-shape-r15-37790bba-20261231-colab-v1`，使用public-ml-600s-work1g-art32m-v1，timeout600，artifact CLOCK_SHAPE_R15_RESULTS.zip。平台600秒与工作/归档资源合同单列，不称只申请20秒。若在任何科学提交前明确拒绝，可对Kaggle CPU作同源正式plan，ID `hcsn-clock-shape-r15-37790bba-20261231-kaggle-v1`，同timeout600；不改变附件/网络规则或借用adoption授权。

两云都正式pre-submit拒绝且云科学提交为0时，才允许一次ROG回退key `hcsn-clock-shape-r15-37790bba-20261231-rog-v1`，固定同源payload、单CPU0、512MiB实际cgroup、80秒运行时外限，原payload70秒及内部全部门保持。该80秒为传输/解释器启动与70秒payload留边界，并不扩大科学时间。实际provider合同由正式回执决定；包装里的600只标明云配置在获准时的条件值，不假写ROG也使用该profile。

一旦任一provider发生科学提交或其状态UNKNOWN，后续仅inspect/collect原身份；不换账号、key或provider重派。同源程序或数值失败均保留，不更换门补考。归档、发布和资源释放均须有真实回执。

## 当前准备事实

两次本地纯源包构造分别0.02671183500206098与0.0861747389935772秒，CPU3/AS128MiB/10秒CPU准备限，0科学源导入。第二次只把provider600用语明确为条件合同，科学三源字节不变。一次apply_patch给临时源多加LF已在任何构造前恢复并逐件SHA核验。相关准备失败/草稿不冒称科学结果。当前尚未正式plan或科学执行；根全文审外包装后才释放唯一资格。
