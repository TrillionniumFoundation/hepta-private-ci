# Raw96：F 组唯一总体资格、发布门与 ROG 执行边界

本协议与 outer 候选先审后发布。当前仅 source／AST／身份读取，没有执行任何 fixture/reference/Core、编译、dlopen／native、模型、训练或完整 collect。全部 A/B/C2/D/E/F 18 份源码与协议必须先完成静态审阅；随后仅获授权的身份冻结在 C2 ROG 环境创建 SOURCE_FREEZE，发布精确字节后才可授权唯一正式资格。旧源、旧失败、旧机器码／标量／整数profile资格原件一律保留。

## 身份与隔离计划

新任务计划根为 `/home/qian-qi/hepta-raw96-282018167c22`；只读预检时不存在。迁移必须另行先保存 source→target 清单、每成员字节数/SHA、目标不存在证明；复制后逐项回读一致才可使用，若已有目录则核对归属并停止覆盖。只使用本任务目录，不修改 ROG 系统、其它项目／worktree、MCP设置或用户缓存。当前无新云分配、任务重试或借本机空闲磁盘估值启动科学执行。

新研究源保持原 repo 相对目录，使固定 helper/Owner 可原路径解析。新的 Git 对象库必须能只读取得最终 publication commit 中18源+freeze+2helper的21个 blob；outer 在启动 child 之前逐字节对照全部21项，不能用只比较 commit 字符串替代。固定 Hepta checkout 必须完整可读、HEAD=a2bc7dd6d479ca667098b83bc4c9fcce87e92580、tree=483bd62aa58ceab2330a82b7c8ecf1a1ebfb511c、全工作树 clean；每构建重新核实，不能通过修改 compiler 或只造8源目录冒称原 checkout。

C2 RUNTIME 精确固定 ROG `/usr/bin/python3.12` 的3.12.3、GNU ld2.46及原预检字节/平台；旧 C1 的3.12.16/2.44明确不适用本次。这是新环境资格，不继承旧 .so 兼容或旧性能结论。动态库／系统全依赖并非完整逐字节封闭，报告继续保留实际 runtime/libc/uname和这项范围。旧 helper原字节只检查历史回执及固定compiler来源，不改其旧LINKER_SHA，不执行旧案例/native。

闭包包括18原profile、prepared MANIFEST/STARTED、两个helper、两个实际工具、8固定compiler文件，以及8个已有原件bundle（v2 ABI；scalar raw/execution/audit；integer raw/execution/audit；ROG环境预检）。完整身份集合由本次获准 freeze 的实际 collect产生并前后相同，不能预先把估计身份数量写成实测。没有开发／验证／test／external数据、目标、NumPy模型或新联合训练权重。

## 一次运行与真实退出

固定 outer 命令由 C2 Python以 `-B` 运行 `outer_vectors.py`，所有 source/dependency 路径、最终freeze SHA、publication完整40位commit和全新输出目录显式传入。输出在 repo/compiler/profile/前置原件目录之外。需实际可用至少512MiB；阶段与每64调用仍查128MiB余量和256MiB产物检查点。ROG预检184GB是过去观察，开始时必须重查。直接gzip日志，不创建数百MiB展开副本；任何空间或写失败保留并停止。

outer在全部 preflight/Git调用完成后建立 fresh Owner，启动一个串行 driver；driver执行24个target的48个build/worker owned stages。所有子阶段依E/D合同先真正退出才消费。outer 以固定3600s等待自己的 driver leader；之后只清理自身有身份根据的group、真实reap并drain到最后ECHILD/observed=[]。任何 timeout、未知退出、额外adopted child、未完成cleanup或字段缺失均失败；不把None当空，不自动换key或重新运行。

最后 ECHILD 后不再创建任何子进程，outer仅以当前进程字节哈希复核先前检查过的 Git blobs和完整身份，并读取保存的48阶段结果。它独立重新相加所有已保存 target计数／状态／MAC／FFI窗口，与driver和固定PLAN比较；不再运行数学reference、case生成、native或模型。最后写自排除的MANIFEST；不能把MANIFEST写入自身列表。

总体成功还必须有父 collector对这个 outer 的真实 Popen.wait=0，以及实际执行工具的权威最终回包。在ROG应保存唯一 HeptaRuntime job 的原始 start/status/read JSON、完整 stdout/stderr原字节、succeeded/exit0、output_complete/output_durable/terminal_publication_confirmed，另保存collector实际 outer PID、命令、wait、前后身份及原件manifest。未取得真实工具终态，或outer RESULT虽passed但真实退出非0，均不得宣称整体通过。不得凭聊天重建或伪造工具回包。collector／工具观察属于独立 execution 原件目录，不追加修改已封存raw run。

## 预声明验收与结论范围

计划固定32236次，8496成功／23740声明拒绝；8050 diagnostic、24186 actor；每次完整u64 status与完整owned before/after，合计64472 trace行。成功actor6372×288=1835136已核Linear MAC；所有非Linear validation/RNE/FFI/receipt/JSON/gzip/hash工作保留真实wall/CPU，不能从Linear计数推断速度。上游helper内部readbuf调用是本轮实际新增接线，静态审阅不代替其运行资格。

fixture覆盖96字段域／±0／非有限／被消融非零／used/onehot结构／r±1024边界及超域／混合优先级和自有布局；未穷举所有binary64组合。全部通过可报告固定18profile、两尺度、三个arm与新环境上的有限组件资格，不可报告全输入证明、全模型旧F64 softmax动作等价、概率等价、质量或速度优势。原严格动作条件、576预留/6368 admission和真实fallback/STOP整路径合同留给后继资格；本轮不执行任何真实生成路径。

首个真实失败必须保存已有源码、完整日志、原始结果和未知／不完整字段，先分析再提出单独预声明修订；未经新的审核/发布/授权不得重试。以后独立原件审计也只读保存结果，可自行Fraction重算，但不能把重跑本候选充当独立审计。
