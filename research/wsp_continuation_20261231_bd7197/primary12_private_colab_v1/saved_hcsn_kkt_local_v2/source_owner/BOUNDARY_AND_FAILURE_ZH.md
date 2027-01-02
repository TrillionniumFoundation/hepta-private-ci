# 本地 HCSN 保存 KKT 审计：执行边界与失败保全

本包只准备一个新的独立审计身份。原 PRIMARY12 作业在第 223 条原记录处失败，原因是原持久日志上限；这项事实不会被新的局部审计覆盖。这里只核对原来已经保存的 HCSN 两个连续点及其对偶乘子，不恢复 EWMA，不重新调用原 solver、原 checker、域构造器、目标模型或任何 HIA/SDK。

## 可验证的命题

两个新定义模块与已交付 source-plan 的原字完全相同。先由 saved_custody 核查原外包与内包的 CRC、清单 SHA、12 项原冻结源和 223 条原日志链，再由 saved_kkt_core 使用 Fraction 核验同一已保存的 379 行域。它检查原锚点、两个保存点的可行性、23 项互补性、24 个站立性坐标和两组原始/对偶目标相等。

若全部完成，L1 点在这个保存域上具有连续全局最优性；本审计不证明 L1 唯一。L2 的严格正对角 Hessian 给出同一保存域上的唯一连续最优点。原 TRAIN 到域的构造没有重算，F32 候选没有物化，实际 F64 消费和质量指标没有检查。原反向闭包的原件在 basis/source_plan 下仅作来源，没有导入路径。

## 进程与时间

Root 使用固定名义 Python 3.12.16，保持 -I -B。名义 python 是叶符号链接；用于字节验证的是固定 regular python3.12，绝不对 O_NOFOLLOW 放宽。现有 314 个关键文件和 78 个既有 pyc 绑定由实际元数据读取获得，完整原观察保留。它们不是整个操作系统或原子防替换证明。

正式审计只有一个 Python 进程，不创建子进程。开始时设置 20/21 秒 CPU、256 MiB AS、4 MiB 单文件、单 CPU affinity，随后才处理输入。工作期限 25 秒；成功收尾必须在起点后 29.5 秒内。SIGALRM、SIGXCPU、SIGTERM 的 handler 用 finally 执行 os._exit；顶层 except 不能吞掉该退出。30 秒计时从源文件第一次 monotonic 采样算起。Root 外层必须用已绑定 GNU timeout --signal=KILL 35s，覆盖解释器启动和收尾；入口实际核对父 PID 的 cmdline 与 executable SHA。

以上是正常 Linux 进程/信号语义下的界限；不将不可中断内核停滞描述成严格实时系统。CPU 从进程诞生累计，wall 从第一次 monotonic 采样累计，二者不能相加。成功还要求外层实际退出码 0；输出中的 intended_exit_code=0 不是单独的成功依据。

## 文件写入与部分失败

所有正式输出通过 os.open 的 O_EXCL|O_NOFOLLOW 建立，权限 0600，再用 os.write 循环与 fsync。不使用 os.fdopen(int,...)，不新增放行整数 fd 的 audit 规则。这个已冻结的可信源码工作流没有伪装成对恶意 Python 的通用 OS 沙箱。

1186 条数学记录逐行 fsync；只有 fsync 返回后才推进 durable_records、链摘要和事件计数。每条不超过 2 MiB，每文件不超过 4 MiB，整个 flat 输出目录不超过 8 MiB / 64 文件。最终目录库存包括后来写入的 manifest 和 terminal。失败时计数为已完成下界；未返回的 Fraction 运算计数为 UNKNOWN，不能补猜零次。写入过程中终止可能留下部分尾行；闭合 part 的摘要若不是完整文件身份，会明确只指已经成功 fsync 的前缀。

常规异常尽力写 FAILURE、manifest、terminal；直接退出时这些文件可能不存在。Root 必须保存完整原 actual_once，包括所有 KKT_RECORDS.*.private.jsonl、零长度文件、部分尾行、stdout/stderr、精确外层工具返回，不能只取 FAILURE，也不能要求 ZIP 已生成。晚到的非零 exit 会否定前面已写的 intended_exit_code=0。相同身份禁止重入或自动重试。

## 资源和读取范围

两次 runtime 哈希合计约 63.4 MiB；固定源、两次原 1.592 MB ZIP、结果库存读取另计，统一 read-byte 上限 128 MiB。读取原 ZIP 是必要的保存证据消费；其中 TRAIN 内层压缩包仅哈希，不解码数组。core 的 5017 个有理输入限 4096 位，成功返回的算术分量保守界为 84×4096+25=344089 位，源码硬门 524288 位。观测峰值只包括检查返回的 Fraction 分子/分母，不冒充解释器瞬时大整数内存峰值。实际运行若超出预算，应失败并保存前缀，不放宽门。

当前 source-plan 元数据和 runtime 观察都不是本次正式 metadata_once 或 actual_once。新的 metadata 入口只 opaque-hash 原 ZIP、核对来源与运行库、对四个审计执行源做 AST/compile-only，不导入它们，不计算 KKT。

## 两阶段门

1. Root 使用 METADATA_REQUEST.json 的确定命令执行一次 prepare_local_once.py；保全真实输出、退出码与 METADATA_RESULT。
2. 独立源码审通过后，Root 新建真实 ROOT_ADMISSION.json，绑定该源码审、真实 metadata 及其外层观察；模板所有授权为 false。
3. Root 以实际 admission 的 SHA 替换唯一模板占位，再执行一次 SCIENCE_REQUEST.template.json 命令。本包不会自动执行或重试。
4. 若成功，只公开 RESULT.public.json 固定白名单及公开审阅摘要；具体域行、点、乘子、有理目标和失败 traceback 留私有。完整私包应附加到 Library 保存范围，原失败 ZIP 不改。

这条审计的收益是独立确认已保存连续优化结论的数学一致性，不是新的候选搜索、原科学恢复或金融 NDU 接受授权。

## v2 source-install history

The first local source-only installation exhausted /workspace disk space. Its three successful batches and failing fourth batch, exact partial inventory and unchanged authored v1 source are retained under history/v1 and immutable tree 32a30aa56a66c85ca7805e97e53535fdb6531f04. No metadata_once or actual_once existed. This v2 uses a new task-specific tmpfs root; the original persistent private archive, mathematical modules and budgets are unchanged. No files from the failed namespace are overwritten or deleted.
