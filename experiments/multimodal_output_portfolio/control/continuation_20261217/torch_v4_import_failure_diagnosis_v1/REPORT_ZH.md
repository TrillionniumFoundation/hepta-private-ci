# F32 v4 实际失败与成功 import-only 的静态对照

## 结论和下一步

本次得到的是一项已正常终止并保留原件的失败：carrier 返回 1，科学 service 达到 90 秒运行上限，主进程被 TERM 终止，unit 停止已观测。最后完整阶段为 BEFORE_TORCH_IMPORT；37,590 个输入/目录检查已经通过，策略进入和返回均为 0，科学产物为 0。失败输出中的 self_alarm85_not_outer_watchdog 说明 Python 异常处理确实收到原 85 秒 alarm 对应的 Limited，不能把外层 carrier 的 exit 1 写成科学 Python 正常退出 1。[F1–F4]

成功的 import-only 与 v4 使用相同的固定 Python 二进制、相同 -I -B -u、相同 1 GiB / swap 0 / CPU 100% / CPU 0 / nice 15 主资源配置，但两套执行并非受控的单变量对照。CWD、TMPDIR、源码入口、输入准备、标准库导入顺序、stdin、输出重定向、信号采样以及终止配置均有实际差异。旧成功只能证明那一次独立导入完成；它没有识别 v4 或旧 c1b8 的原因。[I1–I8]

已经确认一个具体的诊断缺口：85 秒 alarm 触发后，原失败处理尝试通过 save() 保存 RESULT.json，而 save() 首先执行 80 秒 whole-process 发布门。该保存必然被拒绝，嵌套 except 又吞掉拒绝。因此 stdout 有失败 JSON 而科学目录没有 RESULT.json，与源码完全一致。这个结论解释证据为什么缺失，没有解释 Torch 为什么没有产生返回阶段。[S1]

下一步候选已经写成完整静态源码：仅在原失败处理的最后一次 print 之前增加有界 Python 异常栈记录；成功路径、所有科学函数、输入、候选、信号和预算逐字保留。该候选没有新 import、没有新函数、没有新计时器。ROOT 完整审阅并冻结新任务身份及全部派生 pins 后，才构成新的可执行包。本包没有发起 H、导入 Torch、运行科学代码、AST/compile 或改 ref。

## 一、原始证据及其边界

| 项目 | v4 实际证据 | 解释 |
|---|---|---|
| H 身份 | job 1a2939d5127-774e-c66d；digest 3b58f34074508ddbda3ff39843fd7e522fb12da01ab641415ede3516c8223c83 | ROOT 通报的唯一真实科学 carrier 请求；本包四件原始产物正常 Git 全文回读 |
| carrier | process_exit_code 1，systemd_run_client_exit 1，scientific_start_attempts 1，retries 0 | launcher 自己报告失败，未重试 |
| lifecycle | unit_stopped_observed true，unknown_lifecycle false | 这次 v4 已知停止；不改变 v2/v3 的历史 unknown 或 future-fence 语义 |
| science service | timeout；主进程 code=killed/status=TERM；runtime 90.173 s | 科学进程的正常 Python exit 1 未被观察到 |
| service 资源 | CPU 2.325 s；Memory peak 193.3M；swap peak 0B | 来自完整 stderr 的 service 摘要；不是完整阻塞期间的资源时间序列 |
| 最后阶段 | sequence 6，BEFORE_TORCH_IMPORT，wall 2.58212898299098 s，CPU 0.396608273 s | 随后没有 AFTER_TORCH_IMPORT 记录 |
| 失败 JSON | Limited；self_alarm85_not_outer_watchdog；checks 37590；policy_entered/returned 0 | 失败 JSON 没有自身时间戳或异常栈 |
| 科学文件 | COLLECTION.files 为 {} | 没有 baseline、候选、质量、NDU 或 manifest 产物 |
| adoption | false | 没有 F32 验证成功、质量提升或部署采纳结论 |

严格说，最后阶段界定的未完成区间是源码第 767 行 import torch 至第 768 行 AFTER_TORCH_IMPORT 写出之前。仅凭缺失后一条日志，仍不能排除 import 已返回、随后 trace_stage 的编码/写出被中断。异常栈正是区分这两种情况的最低增量证据。[S1,F1]

COLLECTION 中 model_imports:0 是 collector 自身的行为声明，不能用作对科学进程是否部分导入 Torch 的独立证明。RECEIPT.unit_observed 是启动初期观察到的 active/running 状态；结束判断来自其后独立 stopped() 路径，不能把初期 MemoryPeak 当最终峰值。[S2,F3,F4]

本包完整读回了 v4 的 stdout、stderr、RECEIPT、COLLECTION，并逐字核对冻结 science/launcher/input/run/budget；ROOT 已通报完整 18 件 carrier 的接收和发布，本包不冒充独立读了尚未交付的全部 18 件。原科学源码的精确 SHA 已由实际 argv 和实际固定文件读取记录绑定。[F3]

## 二、成功 import-only 的确切证据

成功包从固定提交 c25b24cba39e7d931f5129375674229971a2ab15 的正式目录恢复，目录 tree 为 e910328d25af0ef1705b1537ebc68b17eff1fffb。PROCESS 的最后一个 -c 参数逐字等于 profile_import.py；原始 H launch.args 与 PROCESS.args 全等，stdout/stderr 的 text 和 bytes_hex 均与单独保存原件全等。原始大整数 fingerprint 只保留在原 JSON，未使用 JavaScript 舍入后的数值重写原件。[I1–I8]

该次 job 为 1a29334e151-774e-c302，digest 为 30c974aef86fd72ef801e23ec0fc67d8a06a36066fb5ea565c4c98c56a99b7da。正常 status 为 succeeded / exit 0，完整输出已持久化，未 truncation。TORCH_IMPORT_RETURNED 记录 Torch 2.14.1+cpu、CPU 4.89135914 s、whole-process wall 6.562245143111795 s。service 摘要另为 runtime 7.082 s、CPU 5.394 s，两个计时范围不能互换。[I6–I8]

该次 5 秒 native dump 落在 importlib get_data/get_code 至 torch._higher_order_ops、torch._export、torch.export 的导入链；Python callback 在 wall 5.146476094145328 s / CPU 3.593966795 s 被记录。实际 timer_arms 为 2、callback 为 1，随后成功返回。原合同已明确接收 native 信号的线程不冒称主线程。这份旧栈只能说明旧成功运行在采样时的位置，不能移植成 v4 的栈。[I1,I7]

旧成功记录本身还有一个不可合并的测量差异：内部最终 memory.peak 为 267,468,800 B，systemd-run stderr 的 Memory peak 文本却为 3.4M。本包原样保留两者，不挑选较小数字声称 Torch 只需几 MiB，也不在缺乏当时完整统计时解释差异原因。[I7,I8]

## 三、完整启动与源码差异

机器可读逐字段结果位于 COMPARISON.json。表中的“相同”仅限已绑定字段；完整有效环境、当时机器调度、文件缓存、I/O 状态及 Torch 包文件全字身份未被两次共同记录。

| 维度 | 成功 import-only | F32 v4 | 对解释的限制 |
|---|---|---|---|
| Python | 8,014,048 B，SHA665275d9…；3.12.3；-I -B -u | 同一 pin 和版本门 | Python 文件相同；v4 尚未通过 Torch 返回后的版本检查 |
| 入口 | -c 嵌入 8,698 B profile 源码 | 50,621 B 固定脚本文件及 source/input SHA argv | 两种入口不能称完全一致 |
| CWD | /home/qian-qi/HeptaRuntimeTasks | …/ndu-two-stage-index3-torch-observable-20261218-v4 | 实际目录不同 |
| TMPDIR | /tmp | v4 任务目录下 tmp | 已证实的环境差异，原因尚未证实 |
| 其它显式 env | 相同 PATH、PYTHONNOUSERSITE=1、PYTHONDONTWRITEBYTECODE=1 | 相同 | 同一 12 项 UnsetEnvironment；未覆盖 HOME/home/CODEX_HOME |
| 主要 cgroup | 1GiB、swap0、100%、100ms、CPU0、nice15 | 相同 | 硬上限相同，不代表瞬时调度/I/O条件相同 |
| CPU rlimit | systemd LimitCPU=10:11，在解释器启动前设置 | 源码 admit_runtime 降至30:31 | v4 argv 未列 LimitCPU 不等于无 CPU rlimit |
| NOFILE / CORE | systemd 128 / 0 | 源码 128 / 0，保留更低继承值 | 生效阶段不同 |
| FSIZE | PROCESS/source 未显式设定，继承值未打印 | 源码4MiB；carrier另有2MiB | 两个进程和限制范围不同 |
| service wall/stop | 20s；start2s；stop1s；KillSignal=SIGKILL | 90s；start10s；stop5s；默认 TERM 终止路径 | 均 control-group、SendSIGKILL=yes、Restart=no |
| 外层 | H 直接承载 systemd-run client，timeout25s/128MiB | Python carrier 启动 systemd-run，timeout120s/128MiB | 科学 cgroup 与外层分离；不能合计宣称只有1GiB |
| stdin | PROCESS 未提供 stdin，实际 fd 类型未记录 | launcher 打开 INPUT.json 的 rb fd 给 systemd-run --pipe | 旧 stdin 类型不能猜成 /dev/null |
| stdout/stderr | 复制 stdout 专用于日志；普通 fd1/fd2 转 /dev/null | 普通输出仍在两个管道，selector 持续回收，每路2MiB cap | 已知日志行为差异；现有输出没有超 cap 错误 |
| signal | faulthandler native SIGALRM + 不抛错 callback；5s one-shot，最多3次 | Python alarm(85) 抛 Limited，无 native/traceback | 旧成功有采样扰动，不能证明采样导致成功 |
| 导入前工作 | 9条顶层标准库导入；核解释器/systemd-run和实际资源 | 17条顶层导入；完整输入、zip/catalog及37590checks | sys.modules、内存状态、缓存条件不等价 |
| import 后工作 | 核版本/资源后退出 | set_num_threads/interop/deterministic、固定模块、checkpoint、72+72策略 | v4 这些后续动作没有完成阶段证据 |

v4 的四个固定科学模块是在 import torch 返回并设置 Torch 选项后才由 load_module 执行；checkpoint factory 也在其后。导入前读取其源码和 checkpoint 字节不等于调用这些模块或运行模型。政策、encoder/head/advance、优化器、Hamilton 与 NDU 求值计数不能从静态预算自动记成已发生。[S1]

## 四、确定的失败保存行为

现有控制流是：

1. main() 先注册 Python SIGALRM 并 arm 85 秒；
2. budget(publication=True) 使用 whole-process age 的80秒墙钟门及29秒CPU门；
3. except BaseException 中组装 failure；若 OUT 已创建且没有 RESULT.json，调用 save("RESULT.json",failure)；
4. save 第一条即 budget(publication=True)；
5. 保存拒绝由内层 except BaseException: pass 吞掉，最终仍 print 原 failure，再 raise SystemExit(1)。

main 的 alarm 起点在进程出生之后，因此 alarm 对应异常被处理时，whole-process age 已超过80秒；Python callback 若被延迟，只会进一步超出。该分支无法通过正常发布门。实际 OUT 在序列5已创建、WRITTEN 仍为空，结果与 COLLECTION.files={} 一致。[S1,F1,F4]

这个缺口应通过原 stderr/stdout 的有界诊断通道处理。把失败文件写入移到原发布预算之外会改变合同，本候选保持原 save/except/print/SystemExit 全部语句。没有把发布门从80提高到85或90，也没有绕过 gate 写入一个假 complete 文件。

failure JSON 已经写出而 service 最终仍由90秒上限终止，表明正常 Python 退出未被记录。源码使用 SystemExit，缺乏 traceback、线程或退出阶段数据，目前不能区分解释器清理、第三方后台活动、终止调度等原因。将这段差值直接称为确定死锁没有证据。

## 五、最小固定诊断候选

完整候选为 proposal/validate_index3.failure_trace.py，52,776 B；SHA256 0df08f51d8771a50c224045249cdb935894467a1699181dea23b9d9d3d7b2ef9；Git blob 34faa4730e522cd89d53c1b94ced193b1fb7a99f。SOURCE.diff 是唯一39行插入，原源码50,621 B删除该插入后逐字恢复。

插入位置位于原失败分支的最终 print 之前。成功路径完全不经过新代码，原907行全部原序保留；没有在导入前增加标准库，也没有碰28个原科学函数、22阶段、初始/候选、数学菜单或模块加载顺序。

新增 HEPTA_FAILURE_TRACE 只取已捕获 exception 的 Python traceback：

- 最多遍历128个 traceback 节点，只保留最近12帧；超过范围明确标记截断。
- 每帧只有文件名末尾最多256字符、函数名最多128字符和行号；不读取或输出 locals、argv、环境、tensor 或权重。
- 记录最后完整阶段序号、whole-process wall、process CPU、异常类型和实际截断信息；不声称这是 native C 栈。
- 一条新记录至多8192 B，而且与原阶段记录共享16384 B总额；不足时删去旧帧，仍不足则省略该可选记录。原 carrier stdout/stderr 2MiB cap不变。
- 无新 timer、无重置时钟、无采样线程、无 subprocess、无 retry；诊断开销仍处于原 service90秒硬上限和原 carrier预算内。
- 任何采集/输出失败均回到原 failure print 和 SystemExit，不能生成成功结果或提升科学验收等级。

本候选修补的是“异常发生在哪个调用位置”的可观测性。它没有声称已经修复 Torch 导入，也没有提供一个凭猜测更换 TMPDIR/日志/线程配置的同时变更多因素实验。

## 六、ROOT 的具体执行与判定顺序

此包是静态诊断交付，launch_ready=false。ROOT 若接受候选，应按已成功的 v4 upload+固定wire+单stage运输方式冻结一个新 namespace，重新绑定 source SHA、INPUT、launcher、RUN、21 payload、wire和请求 pins；原 v4 namespace/key不复用。由于 v4 已知停止，新的单次执行不依赖对v2/v3历史未知进程作虚假清除声明。

所有科学预算和 backend 保持：CPU work/publication26/29秒、wall75/80秒、alarm85秒、RLIMIT_CPU30/31、service90秒；1GiB/swap0/CPU100%/CPU0/nice15；原72 baseline逐字概率/count门之后才72候选；827008非policy词保持；continuous/fine64/Hamilton16与3NDU profiles不变。

若新记录落在 importlib/module initialization，ROOT 可据具体 module/line 决定下一项只读检查；若落在 trace_stage 写出，则应沿输出carrier链检查；若 import 返回但baseline门失败，保留原 baseline 不相容结论；若取得正常exit0和完整7件产物，才进入既定Phase II质量/NDU审阅。任一结果均保留旧失败，不把导入成功自动升级成真实多模态训练、生成或泛化完成。

在取得帧证据之前，根因状态保持 UNKNOWN。下一步只有一个明确证据目标：定位 v4 已知失败区间内实际引发 Limited 的 Python调用位置及发生时的whole-process时间。

## 七、证据索引与完整性

以下原件均保存于 evidence/，byte identity 见 EVIDENCE_PINS.json；所有 Git blob 均通过正常完整读取，原始 JSON 和日志未重排、删节或替换。

- F1 v4.science.stdout：Git e44511eec08c3fd51022b51b05a148fa658413e8，1931 B。
- F2 v4.science.stderr：Git e5663a38c2bee8c63cb078e809a17f67df988f44，251 B。
- F3 v4.RECEIPT.json：Git b8ec6395ebd47d1f9837401df34b7645242c4aa0，9748 B。
- F4 v4.COLLECTION.json：Git c4e9330b9508b460dc6e87a4ad608f7d726cac24，225 B。
- S1 v4.validate_index3.py：Git249b50503347323d5dc9c4c194ac735fbe55c694，50621 B。
- S2 v4.launch.py：Git0015b5c6af103910abb31611bee9d8d41e518837，22561 B。
- S3 v4.INPUT.json / RUN.json / BUDGET.json：分别Git960a4b4cae1f2ca0b4d8e6981f41a414fbf8494f / e93b527ecb33a49fc2e3cc590ef621bc1c19d7d1 / 96b789ba93a8c0c3b6dfc0c5b96cd508247c9758。
- I1 import_only.profile_import.py：Git616bc10683c7719fed2ad85e38ed76b6b6ea2431，8698 B。
- I2 import_only.PROCESS.json：Git4b65218f8f62bd9d1d75730576793c175c5ad5e0，10800 B。
- I3 import_only.BUDGET.json：Git403670b35fbd9198bc72faf9ff64c93db27f7abe，4512 B。
- I4 import_only.CONTRACT_ZH.md：Gitfadb028f8907b0a8eda799f058fa4eaab0f71fde，4800 B。
- I5 import_only.DELIVERY.json：Gitb2c03073fa874d782e8bee3e05b6a0fad453e528，1867 B。
- I6 import_only.ROOT_ORIGINAL_OBSERVATIONS.json / ROOT_NORMAL.json：Git13607205d248b65a8ae71cba5087dbf9c1e36724 / d365f16fcb33afdc4b78531edb0809a938ff61c1。
- I7 import_only.STDOUT.actual.txt：Gita18f79b1d685f7281f6f0a3b3f734374f823406a，7361 B。
- I8 import_only.STDERR.actual.txt：Git9f1b09e0f5bf50197e92b49a98dd22cb5033f09e，281 B。

本次准备中的两次显示截断均明确撤销全文阅读信用，并以有界重新读取或逐字段完整性绑定修复；发现目录的447项大响应在读取缓存保留原文，交付中记录其身份与完整目标目录条目；不给无关源文件语义覆盖。Batch13的offline失败和其后17件冻结原件恢复校验也记录为后续元数据事件，没有改写已交付Batch13正文。所有这些历史见 HISTORY.json。
