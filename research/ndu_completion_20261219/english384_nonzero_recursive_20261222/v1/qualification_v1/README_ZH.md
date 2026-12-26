# 单次 stdlib Python 资格请求

本包只执行已正常发表 `0b9a46a2ce36d960d500c8e3a8d6fd1ab1cff93e` 中已冻结的 `run_fixed_checks()` 一次。三个候选源码（math/core/tests）36127 B 完全原字；不增加案例、不调用第二个 oracle、不运行旧 Python384、PEN、UJI、模型或训练。此前原参考运行的新 H0 不被当作本资格的运行结果。

## 唯一请求

REQUEST.json 是当前真实 `mcp__codex_apps__h_process_start` schema 的完整参数，不是 shell 字符串：rog，`/usr/bin/python3.14 -I -S -B -c <RUNNER.py> 39092 <stdin_sha>`，cwd=/。STDIN.json 包含三份完整源码和正常 publication；stdin SHA 是 `1ef86466fe4123203c981672cb21d8ac7925b47a0168ffa1c947e6434c63da5b`。Root 审阅后唯一派发；本作者没有启动。

H 申请60秒、MemoryMax256MiB、CPUQuota100%。脚本检查 Python3.14.4，另降低 AS 到192MiB、CPU soft15/hard20秒，工作 timer20秒，收尾 timer15秒。外层 H 是进程组终止边界；不能把 Python signal 或整个工具往返称作硬实时上界。更低继承资源不会被提高。

## 加载与调用

先完整读取至 stdin EOF，核长度/整包SHA、7个顶层字段、3件固定成员名/bytes/SHA/blob；任何不符都在 candidate compile/entry 前拒绝。然后三件先 compile，成功后才在独立 ModuleType namespaces 执行定义。它们不进入全局 sys.modules；__import__ 只返回固定预载 stdlib 或先前私有模块。无本地模型目录、NumPy、Torch、network、子进程、文件布置或 pyc。

私有 builtin 屏蔽 open/input/print/exec/eval/compile/breakpoint；这不是防恶意代码的通用安全沙箱，可信基础仍是完整冻结源。module/tests/math 字节、原函数对象和函数体没有替换。3件源码结束后再次全字节SHA核同。

只调用一次 `test_english_pair_recursive.run_fixed_checks()`。原函数已经按固定顺序遇到第一个非预期失败就保留前缀并返回，不使用 unittest 聚合，不需要改它的停止行为。

## 观察而不重新计算

stdlib settrace 仅对四个原函数 code identity 收集 call/return/exception。所有记录在发生后立即 JSONL 写 stdout，write 请求字节先计入固定总帽。期望值仍只由原37检查判断；薄入口只核结构和真实调用数量：

- 1次固定 entry；
- 7次 catalogue/7次返回，原4 complete+3指定reject；
- 3次 compare/3次返回，原1 complete+2指定reject；
- 14次孤立 Phi，12返回+2指定域异常；
- 加原4个完整 catalogue 内32次 Phi，总观察46次；并未另调32次。

14次孤立 Phi 的参数、分子/分母、原返回或异常均保存。catalogue 每次完整输入和完整原返回保存；compare 保存实际比较字段及完整返回。entry 的原返回完整保存，并另给其 canonical JSON 字节数/SHA。handled exception 事件不等于整套失败；是否成功由原返回、37检查和最终结构核收共同决定。

## stdout 与收尾

没有新宿主目录或普通文件。stdio 是唯一显式输出，H 持有原始 durable logs。stdout requested-byte hard cap1MiB，每record最多512KiB，普通阶段预留64KiB给尾部，每os.write最多16KiB，共最多1024次。requested bytes 在 write 前计数；部分/未知write不会使费用变成0。每条完整 JSONL 有递增seq；半条末记录也作为原始失败前缀保留。

可捕获失败会保存首错、阶段、计数、原 raw result 和仍活跃原函数的 out 前缀。硬kill、内存耗尽或未完成write不能保证尚在RAM的内容落地；没有完整最终footer时绝不通过。footer是pre-close报告，随后显式close stdout；晚close失败必须退出非0，必要时向stderr写有界错误。即使原37检查返回passed，也不能以此掩盖H1或未闭合输出。

## Root 核收

仅核收原请求的host/job_id/digest，不发新key、不重启。先保存原process_start原件，再用原process_status/wait/read按两个独立offset读至terminal、complete、durable和双EOF。stdout总帽1MiB、stderr核收帽64KiB、每流工具块16KiB，最多68次read；最多8 status/8 wait，每wait≤30秒。超界或未闭合就保留原件并记未接受，不生成替代结果。

成功同时要求：H exit0且terminal/complete/durable，双EOF，stderr空；JSONL全部可解析、seq连续、最后是final；原始entry对象8/37全完成；原调用计数闭合；三个源码首末完整SHA相同；最终first_error为空、source_checks_after=3、compile/load均3件。把 original_result.raw 单独无损保存并按其 canonical bytes/SHA独立核同。最终实际索引/Root review由Root正常发布。

本交付仅做源码静读/字节核对；没有在宿主或损坏CaaS执行 Python/资格。这里未测墙时、RSS、trace开销或通过结果，也不做模型/质量外推。
