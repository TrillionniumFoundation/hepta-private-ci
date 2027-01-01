# PoUW HIA 有限整数核：实际本地构建与数值资格结果

## 已完成的能力

本轮新编译的 `hepta_pouw_anytime16` 已完成固定37个数值案例、8个borrowed-buffer边界案例及后置Fraction参考，**750/750比较通过，0失败**。37个VM入口、37个native数值入口、8个native ABI入口均各执行一次；完整主结果封存后才加载参考，按原37案例各调用一次，保留282个前缀、1,410次五分量财富更新。没有重跑旧65,536枚举，没有新增随机观察、模型拟合、BP或生产采用。

精确范围仍是trial1..64、前缀0..16、D∈{-1,+1}、五个固定λ=b/4的等权财富。整数源不改阈值，不重新选择试验序号。此结果增加一个实际原生算术能力，不替代宿主的反馈来源、去重、候选/父版本/epoch、停止状态、授权或链终态。

## 真实来源和构建

原8件源包：Git `39defc6c8cec3551d18db2b5602022af232d0d9b`。固定编译器commit `4959d90065628ef211531e7272e74d4f980d11b3`，真实root tree `fdff72db1a19bb025a975bceb5e6e7366ddf7549`；335文件5,080,659B从原Git逐项恢复，并在本地逐字读回。未使用安装MCP profile。

新build源包 `8fdc942e23549c4aa030872f4be90ffa746f1d65`，实际47件构建原件包 `6301a4d551c54ba2aec85178276f0190166aa636`。权威exec chunk6d55d2 exit0；两条实际GNU ld命令均0。新.so为46,536B，SHA256 `f404e29a8febc9570a5b2396464ca88af25369ebe34201e14f8fbc3c140fa0ca`；object37,712B，SHA256 `71f8809ea4740229e40a39392f69989e9c9c64924ae84b83e4f89425a9992e91`。构建到final receipt前2.122394502s，工具整个执行返回2.165610999s，0VM/native/reference。

x230的只读readiness原job `1a2d069fb3a-17916-cfc` 保留UNKNOWN，没有把查询失败叫作编译失败，也没有换key重派；该请求不执行构建或数值。新的本地编译有独立身份，不借旧EM.so或旧host成绩。

## 数值资格与可直接核对的结果

数值源25件包 `74cdd203d1e6a5080362870a9517ad293d041d19`。计划SHA256 `d4f9ecd43f32931d6f09c83c3bcb7d6658be8ef21d33f367a60d401cab9e8ab7`。新唯一请求 `hepta-pouw-anytime16-local-qualification001-once001-ed6d`，初始exec chunk2e3e83/session33372，沿原session取得终态chunkcdb819 **exit0**。没有第二次派发。

25个有效案例与12个纯核拒绝均符合独立参考。原生拒绝保持整个输出分配不变，所有输入字节、前后canary均复核。8个ABI实际返回分别为：两次core40、两次core41、两次ABI2、一次ABI4、一次ABI1；对应短/长输入、短/长输出、null输入/null输出、真实重叠分配、超过extent。每块分配576B、偏移16，无越界假指针。

代表性实际返回：

| 案例 | 前缀事实 | first_hit | ever | accepted_now |
|---|---|---:|---:|---:|
| P00/P01 | n=0，t=1/64 | 17 | 0 | 0 |
| P05 | t=1，7个正反馈 | 7 | 1 | 1 |
| P11/P12 | t=26，15/16个正反馈 | 17/16 | 0/1 | 0/1 |
| P13/P14 | t=27/64，16个正反馈 | 17 | 0 | 0 |
| P19 | t=1，前7正、随后9负 | 7 | 1 | 0 |
| P20 | 首个负反馈使λ=1分量归零，随后15正 | 13 | 1 | 1 |

P19验证历史通过与当前财富下降分别保留。它不是一个可跨调用持久化的停止owner；宿主仍须保留其自身状态和权限。

## 完整费用与资源范围

主进程到final receipt前wall **11.607394013s**；该时点process CPU **7.920591960s**，peak RSS **35,176KiB**。VM共24,416步，单例最高938，低于冻结4096步门。原记录的逐调用窗合计：37VM wall6.117498115s/CPU5.756946068s；45native wall0.004244753s/CPU0.002771708s；37参考wall0.025899367s/CPU0.012071579s。逐调用窗不含全部源准入、组装和durable I/O，不能替代总成本。这是一组固定host的功能测量，不是稳定加速或网络效益基准。

DirectGuard实际前后均确认CPU20/25s、AS512MiB、CORE0、nondumpable、单线程、16MiB OS单件限、默认SIGALRM；计时器结束时仍余18.51528s。CPU affinity[0]及所需信号未屏蔽的前后读窗保持。应用层输出512KiB/件、4MiB总量。外层为已核GNU timeout45s/5sKILL。本地cgroup memory.max/cpu.max不可读取，因此**没有aggregate512MiB、CPUQuota或整个环境OOM0资格**。首次exec等待10秒的yield时长与最终poll时长不是总外层wall，本报告不把它们相加冒充完整外墙计时。

## 原件验收及边界

run目录294个原始文件、849,249B。RESULT53,577B，SHA256 `51dfcc64d71cdae26140f62d6187ed8673293b8244b021b55d3c975cfdd35848`。另一次纯读取验收核对293个先前ledger文件的全部长度/SHA和精确文件集合；确认209个主序列原件均先于PRIMARY_SEAL，全部VM返回先于对应native intent，全部37参考入口位于主seal之后；直接从原native缓冲区重新解包核对，没有再调用VM/native/reference。

源、335编译器、Python/所选系统库和新.so前后身份相同。原始构建、数值输出、launch/terminal/dispatch、前置AST、完整源、验收与本报告共同保全。有限通过不等于任意HIA程序refinement，不证明自然任务收益或完整PoUW生产闭环。
