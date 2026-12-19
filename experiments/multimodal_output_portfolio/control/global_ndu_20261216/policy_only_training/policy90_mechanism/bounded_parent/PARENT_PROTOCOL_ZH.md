# policy90 单次父监督与原件 stage

状态：只做 Git 源审和未引用 blob 交付，未 H、未 AST/语法执行、未 Torch import、未数值运行、未写远端 ref。root 在最终代码和输入冻结、审查完成后发起一次实际操作。

## 固定输入与 fresh task

解释器为 /home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python，直接 -I -B -u -c 加完整父源码。父从 sys.orig_argv 取实际 -c 文本，核外部 --source-sha256 并保存原字节，不预先 stage 启动文件。

stdin JSON 严格六字段：schema=hepta.policy90.stage-bundle.v1；manifest_text、run_text、phase_text 是三份原文件的 UTF-8 文本；sources 是11个 manifest 相对路径到原文件文本的对象；inputs 是20个原 TT 路径到原文件文本的对象。只做正常外层 JSON 转义，不重排或重新序列化内部原文件。root 核最终序列化后的实际 UTF-8 长度 <=1048576，提供 --bundle-sha256，父读到上限+1并复核。不够就报告阻断，不压缩、拆包或下载来绕过 stdin 限制。历史候选长度不替代最终测量。

最终 child=7938f612a3a2308cfc7ab41d6493d0a91aa38ebe；core=d68ea88b6caf37488719c7a23b58ca2c3dc946ad；manifest=435f833cc9dc493b369507be6003b99cbc16b136（8716B，SHA256 1e4050564a4ddfe6abc82af003899da3658a5ba0a4ddcfaaf6664e7466ebd7e3）；RUN=536594a5eb621da79720cc6241fad3dd2ee5cc02（3715B，SHA256 47c5be6b023b905f8e8dc213b8c505235ccb86c0817249a3b5afcdc02c628c51）；phase=b6e6ffa8e1fad77d9f23b217582d38409198567e。11源共98316B，20原数据785629B。父将三件 metadata 的 size/SHA/Git 身份直接固定在源码。

/home/qian-qi/HeptaRuntimeTasks/ndu-policy90-mechanism-20261217-v1 必须完全不存在，不要在 launch 前 mkdir 此 task。父以 umask077 创建独立 canonical task；已有则拒绝，不清理或续用旧输出。31原件进入 sources/ 与 inputs/，父源码/manifest/RUN/phase在两者之外，父仅建run_01，child创建calculation。所有原件逐 bytes/SHA256/Git 核验，exclusive写入，完整文件名单读回，成功后再核31件、三metadata和实际父源码。身份检查依赖可信稳定host，不称持续防御恶意并发修改。

## 预算、一次启动和进程组

外层操作固定建议：host=desktop、timeout_seconds=120、memory_max_bytes=1073741824、cpu_quota_percent=100、nice=15，唯一稳定key由root冻结。无安装、下载、自动重发或自动新key。父不调用任何Git命令。

父读取自身 cgroup v2：memory.max有限且<=1GiB，cpu.max<=一核；将nice设为15、affinity设为原允许CPU中的一核、RLIMIT_CPU=(30,31)、CORE=(0,0)、FSIZE=(2MiB,2MiB)。child继承这些限制，父本身亦受相同per-process CPU上限。RLIMIT_AS不改，实际值记录；cgroup限额与child RSS观察门分别表述。每次发布父记录前，另采样RUSAGE_SELF和已reaped RUSAGE_CHILDREN的user/system CPU、各自CPU和Linux maxrss_bytes，CPU相加为当时aggregate；两份peak RSS不相加、不解释为同时RSS。这是记录发布前采样，不冒充记录自身写入后的无限精确成本。本合同是父与child各自30/31秒per-process限额，没有新增aggregate CPU<=30的判据。七个线程变量在child首次Torch import前全设1。

whole120包含stdin、stage、import、全部固定测试、hash及最终回执。stage alarm 截止START+116；真正launch前取消这个alarm，让原phase独立处理进程组。唯一child使用同一绝对START+116期限，remaining-seconds只是剩余窗口，不另起120秒。原phase清组仅有2秒，余至120用于最终记录。外层H实际终态与源码观测共同决定结果，不把clock检查说成对阻塞内核I/O的独立硬墙。

原phase以独立进程组启动child；timeout、日志超限或leader退出但group仍在时杀组、reap并检查group_absent。每流stdout/stderr上限32KiB为流式上限，超限只能称保留前缀。父保存完整phase JSON，必须complete且group_absent均真。H terminal或leader wait成功不替代组清空证明。外层提前终止而回执不完整时，保留未知/失败，不能推断未执行。

## 文件、输出和通过条件

calculation仍只有states.jsonl与verification.json。最终pending_pair在verification字段中，不新建文件；普通捕获异常可保留半对words，OS强杀只保证已flush前缀与父原件，不声称内存词已持久化。child仍受原JSONL1572864B、报告262144B上限。父每份JSON<=65536B；run_01实际文件加预留512B父stdout合计<=2MiB，原source/input另计。

保留child.stdout、child.stderr、child_phase.json、calculation原输出、parent_receipt.json、artifact_manifest.json。manifest包含此前run_01文件和父receipt，明确排除其自身；父receipt中清单明确是发布父记录前的范围。异常保存既有文件，不删失败前缀、不补齐截断记录。超限是失败，不通过删除原件声称满足输出预算。未知输出、读时变动或清单不完整也按失败记录。

通过需要新的H权威exit0、父passed=true、phase complete/group_absent=true、child complete=true/accepted=false/completed_states=1152，以及固定前后输入身份与输出门。父最后返回码再核总deadline；若最终stdout耗时造成非零退出，不能单靠此前receipt的passed=true报告成功。回执与权威终态必须一同读回。

mechanism complete只证明固定后验机制门，不代表fresh quality、训练、泛化、自然输出质量或全局portfolio提升；accepted始终false。父不会进行第二轮science。root在固定源码测试结束后运行另一个已准备的真实fmt操作，绑定同一source commit与code pins；旧CI fmt不可转移。

## 源审范围

完整读了verifier、RUN、manifest、core、protocol及frozen phase，最终窄更新逐文本delta复核。其余旧actor/桥/kernel/原数据身份按manifest引用，由实际stage/import前逐件读取核验。本源码交付没有宣称已重新计算旧Q、重新获取安装依赖或已逐个H回读全部原件。
