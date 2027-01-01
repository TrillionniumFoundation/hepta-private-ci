# 83 例 NDU 数学组件：正常 Colab PUBLIC_ML 90 秒执行外层

状态：新源码和请求准备，未派发。正常任务身份为 wsp-bd719729-ndu83-public90-tomas-v2，固定账号 tomas。Root 独占真正 materialize、plan、execute、inspect、collect 的派发。不可自动换账号、重试、退休 UNKNOWN 或释放其他任务的 runtime。

## 原数学任务保持

完整复制原 CI tree1276f06f256ffa0d016767cb091199346d45ec97 的24件原字，原12绑定 SOURCE_FREEZE SHA37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614 不改。三个 Python 文件、83病例、全部 Fraction/isqrt/comb/区间/控制中心函数和预定计数不改。沿用 Pocket 的原独审原字 eaf38492fb4664992f7a950520e22e11fb829f0f，14628 B /0e1126134e98db84388109c99f13080b7a89d642d74cbef4b8e1077f9e0668a4。

原内部 execution_id 仍为 wsp-bd719729-ndu-moment-control-finite-v2；它是尚未执行的科学组件身份，不是旧 UNKNOWN 的重放。新外层 normal request、ROG目录和元数据身份独立。外层仅把原文件原字物化到新云 cwd/NDU83_CASE/finite_v2，再用当前 nominal sys.executable -I -B 启动一次原 run_once.py。外层不导入被测三模块，不调用任何83数学函数，不生成 expected，不重复病例。

成功计划仍为83病例、1180记录、73原函数尝试/61返回/12预期拒绝、29区间方法尝试/28返回/1预期拒绝、1024中心、4096 F恒等比较、4096 Bellman动作值、16独立exp/2048项、65comb/65递推。无模型、forward、梯度、RNG、SDK、HIA VM或native。Python标准库C算术会真实执行。

## 真实正常 profile 与资源层次

实际安装 resource_profiles.py 原字定义 PUBLIC_ML：
- name public-ml-600s-work1g-art32m-v1；
- schema hepta-colab-resource-v2；
- max_wall_seconds=600，允许请求 timeout 为1..600，本任务实际请求90；
- max_artifact_bytes=33554432，max_output_bytes=8388608；
- max_work_file_bytes=1073741824；
- 合同SHA ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc。

本包不声称 cloud physical memory=512MiB，也不把1GiB work-file上限称为物理内存。原 NORMAL_ROUTE_REQUEST.template 中的512MiB字段作为未准入历史模板原字保留，不作为本次实际normal合同。

原科学子进程的CPU45/46、AS256MiB、55秒停止新工作、60秒成功检查、65秒CPython alarm直接退出全部不改。云外层准备≤8秒才允许启动；子进程从实际Popen登记起至多67秒，且不超过外层起点75秒。WNOWAIT先观察终态，保留PID至唯一killpg清理，再wait4/reap；2秒清理，全部外层含原字打包和fsync必须在88秒内完成，实际provider90秒是独立最后边界。原来的65秒alarm不是OS硬watchdog。

云外层独立RLIMIT_CPU60/61、AS512MiB、FSIZE32MiB、core0；这些是单进程上限，不宣称父子CPU或物理内存合计限额。子进程继承足够的硬限后按原源降低到45/46及256MiB。记录实际解释器、prefix/base_prefix和子进程wait4用量；原程序仍记录并复核自己的解释器/关键stdlib字节。可移植域保持CPython3.12..3.14、Linux/little-endian，不冒完整runtime/loader闭包。

## 原始失败目录与32MiB收集门

原组件成功ZIP不是唯一收集物。云外层在已知子进程终态后收取整个 NDU83_CASE：
- 24原来源、原review和两实际Root/控制review文件；
- finite_v2/actual_once 的所有真实文件及RECORDS.jsonl末尾前缀；
- 原 NDU_MOMENT_CONTROL_EVIDENCE.zip 和 PACKING_TERMINAL.json（如果实际存在）；
- 完整子stdout/stderr、INTENT/STARTED/真实wait4外层终态。

未产生的 FAILURE/RESULT/TERMINAL 只在清单记missing，绝不补造。包括os._exit(124)导致没有FAILURE但已有RECORDS前缀的情况。没有重算C、矩、病例、记录或成功ZIP。原文件在子进程终止后按原字两遍核；ZIP_STORED避免靠压缩率猜容量。每member长度/SHA、CRC和末次完整case清单必须一致。

收集物只有 NDU83_RAW_CUSTODY.zip（≤31MiB）和 NDU83_TRANSPORT_SUMMARY.json（≤1MiB）；总计≤32MiB。正常collect固定 --max-bytes33554432，同样逐artifact与总量核。原组件原始宽松树/ZIP限额没有被改写为必然≤32MiB的证明：若完整原件实际超出新收集上限，外层拒绝完成，不删除、截断或选择性省略文件，不声称已完全收集。正常provider也不能被改成128MiB。

整个云外层若在收集前被provider杀死、fsync永久阻塞或环境消失，不能保证原目录已成完整artifact；此时 summary/ZIP缺失即无完成资格。不能把这种物理缺口冒称已保全或数学失败已全部归档。对子程序自身的普通异常、65秒退出和已知截止，外层保留收集时间窗口并按上述规则保存完整原件。

## 正常 CLI 紧接链

ROG metadata只做源码/JSON/base64/SHA、AST+compile-only、create-only写入和渲染，不import数学或执行CLI。所有Root/review模板false。Root提供真正独审与两实际admission后，元数据才生成≤262144 B公开cloud_entry.py；它仅嵌入已核纯公开源、病例和无能力凭据的许可。此任务不带private input flags。

链在固定同一个normal request和tomas下依次调用：
plan --provider colab --account tomas --accelerator cpu --timeout90 --colab-resource-profile public-ml-600s-work1g-art32m-v1；
execute；inspect；collect --max-bytes33554432。
plan完整intent、digest、source缓存和单一ready/active0账号均核定，实际plan终态至execute Popen至多5秒。该缩短窗口不保证原子分配；普通owner guard可在竞态时拒绝，必须保留真实REJECTED和0/UNKNOWN提交证据，不能绕过。

每个CLI最多一次，保留原stdout/stderr0600/fsync及Popen/终态/cleanup/reap。Popen到句柄/PID/计数登记期间屏蔽ALRM/TERM/XCPU，子进程exec前恢复原mask，父登记后恢复，关闭已审的fork窗口。WNOWAIT身份保持至唯一PGID清理和reap，末次日志size复核。CLI异常或超时保留UNKNOWN，不把未拿到终态当没执行。

host链成功墙界600秒、硬清理605秒、外部H请求610秒；分步90/300/60/140秒，总界优先。host RLIMIT_CPU60/61、AS512MiB不是云科学预算，H请求100%CPU/1GiB/nice15。所有接口源由当前实际固定wrapper/bootstrap/base/adoption/profile/runtime-files原字绑定。

## 释放与实际接受

真实安装release_after_colab_collection核 receipts.release.key == provision_key 和phase=released，effects.release.status=confirmed，finish_collection才置state=COLLECTED。它不在成功outcome中生成resource_released字段。新chain同时核release ownership两个true；不读取不存在字段作为成功事实。StageA旧控制器exit3历史不改、不重跑。

cloud math exit0、完整raw custody、normal outcome.compute_succeeded=true/provider_terminal_state=succeeded、COLLECTED及上述release证据共同成立，外层才返回0，但仍标pending independent actual review。normal的CLI exit0或state COLLECTED单独不证明83数学通过。Root后续只读实际记录/原文件复核；没有任何生产采用、实际payoff误差、金融NDU、ACT或OMS权限。

## 来源、范围与不可变性

CONTROL_SOURCE_FREEZE绑定原来源和新外层/source/protocol/templates。完整transport请求与payload在另一个delivery manifest绑定，避免将含freeze的payload写进同一个freeze形成循环。Root真正许可与实际metadata是后续独立原件。正式H请求固定原venv nominal invocation path，禁止猜新解释器、账户轮换、修改profile或再次运行同一失败身份。

本次准备允许静态AST/compile-only与逐字差异核；这不是数学执行。所有来源原字、未执行模板、正常profile的证据范围和实际收集失败条件都必须与最终结果一同发布。


## v2 精确运输与实际进程边界增量

r1 的49件树 a902516b2e2c4d15c801234c06213b9a01dac4cc 保留为未派发草稿。原双base64渲染在未加正式许可时已超262144 B，不能用路由全局2MiB入口替代Colab专属256KiB门。v2只改变外层ID/路径、传输编码、启动前单线程检查及实际路由源码绑定，不改原24文件和原review这25件，也不改变科学资源、病例、记录或收集门。

物化器先构造与r1同schema的完整公开payload，要求解压后JSON≤1MiB，再由stdlib zlib level9压缩并全字节往返核对。render仅替换同一个数据槽，最终完整UTF-8源≤262144 B。云入口先限定base64长度，decompressobj最多返回1MiB+1字节，要求长度≤1MiB、eof为真、unused_data和unconsumed_tail均为空，flush无剩余。因此拒绝截断、多成员、尾随或超过解压上限的载荷；每个原文件继续按原长度/SHA逐字验证。压缩不是源代码删改，也没有扩大任一provider上限。最终实际许可加入后必须重新实核渲染长度；模板测量不授执行。

实际已安装current-contract-base-282018-v24-r2的remote_runner.py SHA2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3在PUBLIC_ML路径调用subprocess.Popen([sys.executable,"-u","-c",bootstrap,str(script)])，bootstrap只设FSIZE并runpy.run_path。用户cloud_entry在新CPython子进程主线程执行；不是在ipykernel本体设置signal/RLIMIT。v2在任何signal handler和RLIMIT设置之前再检查Python主线程、active_count()==1以及/proc/self/task唯一当前PID；不符合则拒绝启动科学子进程。其余stdlib导入不创建线程，原Popen子进程exec前恢复信号mask的设计保持。

ROG22个精确read-only路线descriptor在metadata、正常链preflight和postcheck核定。包括实际front、各固定scope委托、retained dispatcher、current runner/adapter/launcher及两个配置文件整体SHA；只读配置散列，不写配置、不发布原配置字节、不读accounts/凭据。最终retained dispatcher对原ledger确认absent的新key保留current release；只有命中专用allowed_provision_keys才切换对应scope。当前专用范围不属于本任务tomas新key，本包不借用它。正常account/profile/ledger/owner检查仍必须由真实plan/execute通过；静态分支证据不是账号或任务授权。源码或配置改变即拒绝，不自动改路线、换号或重试。

Kaggle仅另存源码范围核对：正常batch入口具有targetless新notebook协议，原真实authentication/quota/readiness和新request记录仍是前置。单个registered_completed_target_adoption不是通用池。本v2固定Colab/tomas，不把Kaggle核对变成自动回退；Root若另选provider必须单独冻结该资源与控制合同。
