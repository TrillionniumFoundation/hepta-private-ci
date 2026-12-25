# 最小修订与离线回归协议（SOURCE ONLY）
V3 保持 V2 已审核心逐字不变；只收紧隔离物化/全树核验的 symlink 解析，并使用独立新根。V1/V2 源与 negative_u64 错误原件保留。
## 生产语义
固定父为 TrillionniumFoundation/Hepta@17a779bd834e64f50acdef296e2813e9d23daea1。新增 hepta/hia_agent_process_output.py；两个 patch 修改原 hia_agent_service.py、hia_agent_runner.py。没有 opcode、ABI 类型、Native 授权、slot/adopt、硬件 CAS 或跨字原子性变化。
evaluate 对 baseline/candidate 的实际冻结 signatures 分别调用原 validate_cases；invoke_lease 保留原 clone+validate_arguments。同样的 negative_u64、above_u64_max、integral float、boolean-as-integer 均应在任何 reference/native 子进程前按 E_HIA_ARGUMENTS/admission 拒绝。
这是对未来隔离候选的合同，原 negative_u64 的 completed/incorrect/reference fault 记录不改。12 个合法字值这里只验证 ABI 入参；NaN/Inf 的 u64 编码仍是合法机器整数，其程序层 sentinel 语义不在本回归执行。
## 输出身份和限额
普通 evaluate 一个 journal 跨 baseline/candidate、reference/native 共享保留预算；普通 invoke 每次一个 journal。stdout 累计 2 MiB，stderr 累计 65536 B，沿用原 runner 的字节界作为保留界，不增加原执行时间、内存或子进程数预算。
每次 capture 对实际收到的完整流或已知前缀保存 observed_bytes/SHA、retained_bytes/SHA、完整标志、原因和不可变 AgentStore artifact。完整原字节不转码；空流也保存可读身份。新 issued refs 可沿原 hia_read 的 UTF-8/base64 分页读回。
超出剩余额度只存精确前缀并明确 operation_stream_cap/complete=false；无确认 EOF 标成 captured_prefix/unconfirmed_pipe_eof。未知、没有可用 bytes 的流标 null，不能用空 SHA 冒充完整空流。
每个 capture 的 stdout/stderr 和 receipt 沿原 store 的 fsync/DB 提交；写失败不退款，仍尝试另一路，记录次级保存错误。主执行异常若已存在则保持原异常对象/code，并附 details_artifact 或次级保存错误；不能用日志异常覆盖首错。
如果 child 正常返回但完整输出保存失败或超限，不能保持 returned 成功；原完整 report 标志与新 process_output.complete 是两个不同字段。测量的 report_complete 不代表流完整，必须另看新字段。
普通成功、fault、trap、timeout/drain、group 未确认、postprocessing 异常均保存已取得的流；timeout 第二次 bounded drain 失败只保留最新已有 prefix，不拼接可能重复的 TimeoutExpired.output。原清理/5 s drain 次数不增加。
capture 的存储时间位于原 runner deadline / wall cost 内；尾部到期返回 budget_exceeded。新增代码不承诺同步 fsync 可被抢占；原外层 owner/timeout 仍承担终止与 UNKNOWN 处理。
原 communicate() 仍先收集管道再按字节界判定；本修订只保证归档保留量，不能称为实时管道内存硬上界。没有 child 的启动前失败没有 child stream，也不能伪造退出/EOF。
固定 workload 最大 512 cases；顺序 evaluate 最多 1026 个 capture，调用数仍由原 workload/owner 限制，未添加重试。正文保留总量有界；receipt/元数据另占空间，不能把它们说成包含在 2 MiB/64 KiB 字节额度。
selected selfhost/scalar-call execution 沿用自己的原 owner/output 合同；新 callback 不能进入或授权那些 mode。测量清楚声明新 journal 只覆盖其 reference，普通配置则覆盖全部已启动 reference/native。
## 未运行回归候选
计划 31 个 unittest 方法：admission 7，journal/store 12，runner 12；方法内固定边界表另见 TEST_PLAN。当前 0 方法执行，不能称已通过。
admission 消费原 12+4 冻结输入；实际 service 方法和原 validators 运行在 fixture context/artifact lookup 上，所有 runner 为禁止调用 spy 或 literal replacement。验证双签名顺序、candidate guard 故障注入、ABI mismatch、invoke canonical clone。
journal 包括真实 AgentStore 临时目录的 binary/empty roundtrip；其余故障用明确 MemoryStore 注入。runner 用 FakePopen 和假 killpg，任何字节都不作为 Native 图像执行，整套不得连接现用 worker-state。
V3 资格科学/前后字节核验共用 120 s；清理最多另 5 s，H 外层 150 s / 512 MiB / CPU100。外层对子进程各流最多保留 4 MiB，共 8 MiB，超限即失败并终止自有进程组。此 owner 的管道消费与 production communicate 的保留界是两个不同范围。只用标准库和完整固定 Hepta 树，由根发布后派发。
新 isolated Python 进程不继承 HEPTA_* implementation selectors、HIA_* 请求变量或 PYTHONPATH；不修改原安装/全局环境。cwd 为新的完整固定+patched checkout，tests 路径为本包 tests_v1。
V3 外层为 preparation_v1/qualify_owned.py；它绑定自身、run_isolated.py、其余全部候选/测试/fixture/patch/准备模块，并逐件核完整 patched tree 的真实首末字节。原 69 行 run_isolated.py 保留 13 局部 PINS，仅改 helper SHA；完整树证明由外层承担。物化 RESULT 实际 SHA 是独立资格请求中唯一待填值，不能以 Git HEAD 替代文件核验。-I -S -B 的 child 使用新 TMPDIR 和显式空 selector 环境，不修改现装环境。
结果应完整保存 stdout/stderr、退出、每个方法/子例、源码/fixture首末身份；失败不自动换 key/retry，不触旧 UNKNOWN 或原负例。资格若通过仍不是 live upgrade、实际 12 wordcases/Native/HIA 通过。
