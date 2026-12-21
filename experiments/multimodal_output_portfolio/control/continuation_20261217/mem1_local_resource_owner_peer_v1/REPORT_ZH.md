# F55 MEM-1 局部资源所有权修复：独立静态 peer

## 结论

对作者冻结交付 b9d563963adec25367e5e70e23c998fdabe6c89d 的三个候选文件、完整三文件差分和普通回归，未发现需要阻止 ROOT 进入原正常门的新增功能问题。此结论仅覆盖局部客户端/Trial 生命周期、原错误保留和已声明的正常测试范围；不是测试通过、真实进程终态、科学资格或生产接通结论。

作者为 /root/torch_finalize_v3；本独立审阅者为 /root/promise_finalize_v3。作者原包、生产候选、测试和 GATE 未修改。Python import、AST、compile、项目测试、worker、模型、科学、H、工作树和 refs 操作均为零。

## 精确审阅对象

| 对象 | 完整 Git blob | 本次范围 |
|---|---|---|
| proposed native.py | 9b38804e3b80485a7a32ab759e61ec7a3e0928a4 | 全 208 行 |
| proposed run.py | 26262fa5bcb9e883b41180b6eb84029990445e88 | 全 593 行 |
| 新 test_lifecycle.py | 6e191ae9521811f6c2dc5d04cb4c4419377e3cdc | 全 328 行，13 个定义 |
| PATCH.diff | d0ffe5eadf183347a358ea0e92dd9cebb5d291b1 | 全 609 行，三个目标 |
| 原 native.py | fe58e9d8ffb27ead999e2555ed2e684ef19acf27 | 全 148 行 |
| 原 run.py | 5496ac8c66cf75673417e0c32d4db1e60262856a | 新鲜读 1–105、420–475；完整原文作独立正反 patch 核验 |
| unchanged environment.py | 411a7f5cece0d9b58b9d19fcd788a0de61d8dc40 | 全 169 行 |
| scripts/pyproject.toml | 4340b6b78e83971e0032a7c90852f02791d3acbf | 全 9 行，Python >=3.10 |

作者 REVIEW/TARGETS/GATE/READSET/SCOPE/STATIC_RELATION 已读。14 payload 的实际完整字节均正常 fetch，再由本侧普通文件身份核验；作者的 59 个文本谓词不被当作独立结论。固定 catalog 直接核两个原目标 blob、大小及新 test 路径缺席。旧 run 全文已在既有审计范围，但本 peer 的新阅读范围按表如实限定；没有伪造新的旧文件全文显示记录，没有新增全仓覆盖信用。

## 1. 初始化与局部交付责任

native.py 先将 stderr/process/reader 设为空，再进入取得资源与原 new 命令的 try。Popen 取得前的普通错误只会清理已经拥有的 stderr；reader 未启动时 ident 为空，不会 join 未启动线程。各阶段使用 BaseException 捕获只为了完成已取得资源的清理；随后保留原控制异常类别。

clone 在当前客户端成功 checkpoint 后才创建新客户端。新客户端的 restore 在局部 try 内；失败时只尝试新客户端 close，不关闭仍由调用者持有的原客户端；成功后才 return。restart 保留原来的持久 state.bin 与 owner-witness、旧客户端关闭、新实例、读回、restore、PID/digest 条件顺序。新实例在读回/restore/原校验全部成功后才交付。这修复的是成功交付以前的局部责任，不承诺恢复整个 Python owner 进程，也不把旧实例关闭当成新实例已终止的证据。

Trial 构造先设置 raw/memory/anchor 为空；打开 raw、创建 owner/pool/native、设置原计数和时钟都在 try 中。构造普通失败时只清理已成功赋值的对象。output.mkdir 和 binary 路径准备之前尚未取得本方案负责的句柄，未发现对应的新增资源空洞。Trial.run 的 finally 调用同一 close；当前 main 的执行与错误汇报路径保持。

## 2. 主错误、清理错误和控制异常

cleanup_owned 对已知资源动作逐项尝试，普通清理错误全部保存。若清理本身成功，调用者的原异常继续传播；若有额外错误，CleanupError 保存 primary 与 errors，消息含原始 repr，普通主错误也作为 cause。因而当前 main 仅记录 repr(error) 时仍能看到主错误和多个清理错误。

KeyboardInterrupt/SystemExit 等不属于 Exception 的控制异常，在所有动作尝试之后仍以原异常对象传播，不会被包装成 main 的普通失败分支。新测试对受控 KeyboardInterrupt 与一项清理失败进行了对应断言。重复 close 遇到同一个已保存关闭错误时，cleanup_owned 不把它重复列成新的原因；该原失败仍传播。

NativeMemory 的成功 close 可重复调用；失败 close 记录同一个错误对象，后续 close 重新抛出该失败，不自动追加新的 quit/terminate/kill 尝试。这个选择保持失败可观察，也避免 finally 隐式重发不确定的关闭动作。它不是“调用一次就必终止”的声明。

## 3. 保留的运行边界

原 quit → wait(2) → 必要时 terminate → wait(2) → 必要时 kill → wait(2) 和 reader.join(1) 数值、普通协议等待 10 秒仍在。新增代码使正常可调用资源的清理在其它清理报错后继续被尝试。异常仍会被报告。

reader.join 返回不等于 is_alive=false；原文件 close 没有新增 OS 级硬墙钟证明；stdio write/flush、异常终止或解释器被杀的行为也没有被这三个 Python 文件完全控制。本审阅同意作者限制，不把局部 finally 扩成任意指令边界的全退出保证。局部 restore 失败且 close 也失败时，调用者得到可观察失败；不能把它描述为 worker 已被证实回收。

## 4. 原科学语义与普通回归

独立文本核验确认 native 的 command/read_replies/predict/update/checkpoint/restore/reset/argmax、Trial 的 log/check_budget/retire/features/answer/evaluate/learn/sleep/change_owner/recover、顶层 dump/child_cpu_ns/main、ARMS/SLEEP_ARMS/CAPS，以及 Trial.run 的 finally 以前正文逐字不变。全 patch 正反重建均精确相等。

正常 run 在读取 child CPU 前关闭 memory/anchor 的位置保留；最后 raw 和剩余 cleanup 在 finally。由于异常清理和重复 close 语义确实改变，不能据文本相同推断所有墙钟、CPU 或现实异常测量也相同。原 HOLD/NoUpdate、Replay 资格、scope/generation、参数、种子和 checkpoint 身份核对没有被放松。环境模块仍明确 synthetic owner，不是 live CognitiveStore 或 LLM 集成。

13 个测试分为 9 个 NativeOwnershipTests 和 4 个 TrialOwnershipTests。它们检查成功交付、restore/校验/读取错误、Popen/reader 建立失败、原升级菜单、失败 sticky 语义、Trial 部分构造、主错误与多个清理错误、控制异常，以及成功构造后的责任交接。Popen 与 Thread 都是受控替身；替身 reader 同步执行真实 read_replies，协议记录有限。restart 使用临时目录和真实生产读写/checkpoint 验证路径，但不会启动 native worker。Trial.run 两个异常测试都在 schedule 入口退出，未运行训练循环。

这些回归有意义地覆盖本修复的归属与错误分支，但并不等价于实际 OS 泄漏检查或新的数值实验。不存在新增公共测试 API、外部网络调用或模型加载。

## 5. 独立 metadata 与 ROOT 门

本侧独立普通文本核验实际完成 2067 项，NORMAL：14 payload 共 178864 字节、三个完整正反 patch、固定树前像/新路径缺席、关键不变方法与全部 13 测试名。verify_metadata.js 和冻结输入/实际结果独立封存。该数字只说明文本接收/关系核验，不能写成 2067 项项目测试通过。

最近 scripts/pyproject.toml 实读要求 Python >=3.10；候选未新增 __future__、ExceptionGroup 或 add_note，不增加依赖/锁变更。本 peer 读取了作者完整 GATE，但未调度它。ROOT 仍按原 just fmt 和 python3 -B -m unittest discover -s scripts/memory_cell_mem1 -p test_lifecycle.py -v 取得真实退出、全日志和格式化后像；具体运行身份由 ROOT 另行绑定，不由本报告补造。

本包不要求修改已冻结候选或增跑研究任务。它可以作为 ROOT 审阅三目标与实际门的有限独立依据。
