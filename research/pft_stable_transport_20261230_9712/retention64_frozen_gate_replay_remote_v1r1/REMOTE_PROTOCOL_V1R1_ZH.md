# 远端 R1：冻结 Gate 新64字节重放环境适配

状态：准备完成，未派发。原local V1的重放调用数仍0；本地离线发生在任何重放开始之前。此R1是Root明确授权的新环境适配，不能标为原本地CPython3.12.16的成功运行。

## 不变的科学部分

原tree f60be1ba97e2c21e998d11ee3e8702b00bb29dcc的10件原始字节全部保留。包括29051B driver（99802de01766663d4a128ff2dea9d2cbb83be435d9789a91f9dd788fbf28e3fd）、12894B整数core、7812B纯字节replay、固定V8构造body、规则、capsule、原OP和1644B source freeze（aa5092f17a4381181a834623fafbb6d3bc6bc2c899f2cf9e6f4c7af3d6774c4d）。不改任何量化、radius、teacher/开发点、W1、源绑定或门槛，不重建Gate。

仍仅一次原 replay_raw_pairs、最多64新query、4固定NPZ/12NPY、完整201216字节行选择。0旧76query、0模型/分词、0优化/取整。旧teacher12/12选W1与开发64/64选W0是先前已完成独立原件，不计成本为本次执行，也不重新评价。

## 三处环境变更

1. 解释器从未派发的本地primary CPython3.12.16改为正常H配置host rog的 /usr/bin/python3。接受范围明确为Linux x86_64、小端、64bit、isolated与-B、CPython3.10至3.14；这些版本具有本包使用的sys.orig_argv及标准库整数/bytes接口。不是预言ROG具体版本，不运行兼容性suite。准入前记录实际sys.version、real executable；该regular可执行文件≤32MiB并执行前后完整SHA一致。若不满足范围，0query拒绝；不安装/替换解释器。
2. 原输入直接读取ROG已经完整收齐的immutable ZIP：
/home/qian-qi/.local/state/hepta-compute/jobs/8b2b7cc1cc9f99e738ed2a7dcee856e11199616c367c04746ff625070bdca0e9/outputs/artifacts/pft971240_joint76_retention64_v1/RESULTS_ARCHIVE.zip
固定26850365B/1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8。仍由原driver前后完整SHA核验；不读local .part，不重新下载原ZIP，不更换数据。
3. source与输出目的地改到create-only /dev/shm/pft971240-retention64-frozen-gate-remote-v1r1/。固定10件通过正常H stdin一次传入，检查stdin完整SHA、各件原freeze，再create-only写入/fsync；原driver仍按其自身__file__确定ROOT、创建actual_v1。只改变绝对位置。不存在目录复用、续写、删除别人文件或自动重试。remote /dev/shm 在开始时须至少20MiB可用；完整source与科学输出合计上界小于此值。

本地已fsync的原ZIP .part不参与这一实际任务；runtime仍可完成其最后46141字节与整件SHA，但不得据此再执行local V1。

## 同进程及资源

通过正常 h.process_start：host rog，executable /usr/bin/python3，args为-I -B -c加已冻结remote_once.py原文字节、sourceSHA、stdinSHA与stdin字节数；stdin是SOURCE_PAYLOAD_V1R1.json，393882B，小于工具1MiB上限。单个-c源12533B，低于argv单项常见128KiB限制。稳定idempotency key：pft971240-retention64-frozen-gate-byte-replay-remote-v1r1。只有这一个进程；remote wrapper没有Popen/fork/execv、网络下载或模型调用。

正常H CPUQuota100、MemoryMax512MiB、nice15、timeout40s；进程内CPU soft15/hard20、AS512MiB、FSIZE8MiB、单CPU affinity、nice≥15。没有扩大原15/20/512/40合同。原driver重新设置的CPU是同一进程累计CPU限制，不清零。其alarm相对driver入口重设，但H监督超时覆盖整个进程，不由此获得额外wall；remote wrapper正常返回还检查自入口elapsed<40。必须同时验正常H权威终态，不能只看原driver中途stdout。

原driver产生5件完整输出，上界13434880B，总cap13697088B不变；本R1不复制ZIP或打包另一份大输出。原stdout≤262144B完全保留，外层receipt单独写stderr≤65536B，不截掉原driver的失败fallback。H的durable stdout/stderr/终态需完整回收。源root和所有部分输出保留；后续只读收取不改变重放次数。

outer stderr receipt记录解释器身份、源写入量、一次driver进入/返回、原RUN_RECEIPT完整SHA、selected输出pins、路由/保持计数、旧teacher证据和自身cost。它与driver的cost为同一PID不同截止点，不能相加；其中wall起点在outer标准库import后，CPU是进程累计，最终stderr写及exit不包含。whole-process字段保持null，完整终态/时间由正常H监督单列；没有凭内部时间伪称完整CPU/RSS。

## 准入与保留

Root需完整审 remote_once.py、此R1协议、SOURCE_PAYLOAD和REQUEST_PLAN，再唯一调用。源码/规则在本方案中不变化，但远端环境和stdin materialization是明确的新运输层，不能隐去其成本。任何解释器、目录、stdin、源SHA、原ZIP/row SHA、限额或原driver错误均失败，不换key重试。若start响应不确定，仅正常查询同一durable job/idempotency记录，不能重新派发科学。

若offline replay得到保持成功，其含义仍限于从已保存原parent/candidate完整行选择。它不等于真实native gated forward，不是总体泛化证明；旧negative64保留。旧12teacher候选路由与新64保持须并列报告，避免将门全关闭单独称为成功编辑。
