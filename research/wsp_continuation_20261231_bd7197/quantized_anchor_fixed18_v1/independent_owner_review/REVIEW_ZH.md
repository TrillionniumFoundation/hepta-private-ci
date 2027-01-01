# Quantized-anchor 固定 18 例最小 owner 独立源审

## 结论与资格边界

结论为 **PASS，限源码与元数据准备资格**。没有发现需要修改本轮新 worker 或 metadata 源的阻断项。原 18 个手写病例及其数学代码不变；本审查没有运行其中任何函数，也没有产生实际环境、数值结果或新执行许可。

正式机器可读审查为同目录 INDEPENDENT_SOURCE_REVIEW.json，schema 为 hepta.quantized-anchor.fixed18-owner-source-review.v1。review_pass、owner_source_eligible、metadata_source_eligible 为 true；scientific_execution_admitted、production_adoption_admitted 为 false。Root 仍须绑定真实元数据终态、ENVIRONMENT、10 秒外层及一次性 ROOT_ADMISSION。

来源为 TrillionniumFoundation/hepta-private-ci 的 tree 6f661def0a103c8b80a1f90ede623f685425a658。SOURCE_FREEZE.json 为 5188 字节，SHA256 1aaf668fc05eaf18fb23e62dd470ca139a61ff63013ad0d9a6bad1b71bf1a0d4，绑定 24 件、130969 字节。完整交付 27 件、153088 字节已逐件从 Git 原字读回并独立核长与 SHA。原 upstream 14 件与之前已审来源逐字相等。

## 1. 审查实际做了什么

完整阅读新增 run_once.py 29353 字节、prepare_environment.py 8902 字节、协议、模板、绑定表、派生说明及作者静态物化记录。另做 21 个继承函数的源文本段比较：worker 14 个、metadata 7 个，均与原 finite24 控制源文本相同。这是文本比较，不冒称本审查运行了 AST 等价测试。

本地只读 metadata 检查 tool chunk 330ecf、exit0，确认冻结 24 项均为 regular file、长度和 SHA 一致。此次进程只做文件库存与哈希。作者交付的两次控制 AST/compile-only 记录作为来源观察保留，本审查没有重复解析、编译、导入或调用目标 Python 源。

本审查的模型、原 fixture 构造器、RN32、decoder、path、SDK、VM、HIA native、H、科学 CLI 调用均为 0。Git 只创建不可变对象，不更新 refs。

## 2. 原数学函数的真实消费边界

新 owner 只接受一个固定 SHA 参数。ROOT_ADMISSION 的字段、scope、execution_id、source_root 与四项独审身份必须匹配；不能通过 argv 换病例、传数组、选算法或改预算。

所有冻结文件先校验，原 fixture freeze 也核其闭包。三个原定义模块的实际消费字节在 compile/exec 前再次核验：

1. exact_affine_planner；
2. quantized_anchor_path；
3. fixed_anchor_cases。

它们按原名创建 ModuleType 并注册 sys.modules，绑定原绝对 __file__。同名模块预先存在即拒绝；不插入 sys.path。运行前后还核 sys.modules、__file__ 和 anchor 导入的 affine 函数对象身份。原 execute_fixed_cases 只调用一次，内部 fixed_cases 也只构造一次；没有为了预检查再调用一遍病例生成器。

这闭合了本次固定源的正常消费身份，但不是敌对文件系统的原子防护。源前后哈希不证明任意并发写者不存在；Root 应保持新 task 独占、无并发修改。

## 3. 单进程期限与资源

入口早期安装 SIGALRM→os._exit(124)、SIGXCPU→os._exit(152)，并设 CPU soft5/hard6、AS256MiB、FSIZE1MiB、CORE0；明确解除继承的 deadline 信号屏蔽，再启动 8 秒 trigger。直接退出不会被顶层异常处理吞掉后继续无界 fsync。目标进程不创建子进程，不涉及 PGID 或 SDK lease 回收。

独立外层 10 秒必须覆盖进程创建到退出，包括解释器启动至模块首个 monotonic 的间隔。源码中的数值和模板不是实测限额。若实际选择 timeout，须识别其真实实现和字节，不能将 exec 的 yield 时间当作终止期限。

成功路径在最后文件库存、目录 fsync 后检查 elapsed<8 与 CPU<5。CPU 的起点是进程创建，wall 的起点是模块首个 monotonic；两项是不同起点的前缀，不能相加。最后检查之后仍有输出和进程退出，因此该 CPU 前缀不能单独证明 whole-process CPU<5；OS hard6 与真实外层负责终止边界。AS256MiB 也不等于已观察物理 MemoryMax。

metadata 与 component 各是独立新进程，分别受同样的内部与外部限额。当前实际外层、环境和 CPU 绑定尚未产生。

## 4. 解释器与运行库

metadata 只读取并哈希冻结源、解释器和 19 个标准库模块，观察可用 CPU。它不导入三个目标模块、不构建 18 例。名义 sys.executable 与用于 O_NOFOLLOW 字节核验的 resolved regular interpreter 分开，避免将名义 symlink 错当 regular 文件。

执行前后逐项复核所列运行库。运行库最多 64 件、单件最多 32MiB、总量最多 64MiB，显式读取 helper 总量有 144MiB 界；源码最多 40 件、单件 256KiB、总量 1MiB。该列表是有限的关键运行库身份，不冒称完整 OS、libc、动态加载器闭包。

有限 audit 阻止模型/RNG/network/process 路径及输出目录外写入。它不是 OS sandbox。实际 ENVIRONMENT 即使已经写出，也不能脱离 metadata 的真实外部 exit0 被视为成功。

## 5. 计数与可观察性

成功必须满足 18 条原 case 记录、13 CHECKED_RETURN、5 EXPECTED_REJECTION；返回分为 7 个直接 RN32 与 6 个 path。返回对象可直接加总的 path 记录为 10、RN32 为 96、decoded_checks 为 22，二分比较计数之和上限 3193。

原源码可推导的 104 RN32 尝试、103 返回与包括拒绝路径的 25 decoded_checks 另列为静态推导，不伪装成新增动态插桩。全部 decoder 内部调用、Fraction 内部操作和真实中间位宽峰值未计量。原数学病例没有因为新控制源而重新选取。

定义 compile/exec 各 3 次，均区分 started/completed；入口及标准库装载不混入该数。fixture entry 也单列 attempt/completed。原 emit 行里的 case_records_persisted 尚未包含正在回调的当前行，而 owner JOURNAL_ROWS 是该行 fsync 后的数量；二者口径保留，不倒填。

异常时 fixture 未返回，完整 COUNTS 可以是 null。此时只能使用已开始计数、已保存原行及最近原 counters 作为前缀/下界，不能推断所有调用完成或未发生。

## 6. 输出与失败保全

actual_once 和普通输出均 create-only。INTENT 在原模块加载前写入。RECORDS.jsonl 使用 O_EXCL、0600，单行最多 64KiB、总计最多 1MiB，每条 fsync。其余文件各最多 64KiB，RLIMIT_FSIZE 为 1MiB。

成功固定 5 件：INTENT、RECORDS、RESULT、ARTIFACT_MANIFEST、TERMINAL；正常失败最多另加 FAILURE，因而 1MiB+5×64KiB 低于 2MiB 总界。最终 bounded inventory 在 TERMINAL 写入之后执行，再进行目录 fsync 与期限/CPU检查，覆盖了末端文档增长。

ARTIFACT_MANIFEST 明确只绑定先前文件，不自称包含自身与随后 TERMINAL。完整最终 bytes 与退出状态由实际外层再次保全。RESULT、TERMINAL 的 pending external exit 字段必须保留：后续 fsync、stdout、超时或外部非零退出都可使总执行失败。

直退信号、OS 资源终止可能来不及生成 FAILURE 或完整 manifest；这不能解释为零目标调用。Root 必须无条件收集 metadata_once、ENVIRONMENT、整个 actual_once，包括最后半条 JSONL、stdout/stderr 前缀。不得依赖 ZIP 或 RESULT 存在才收集，不得自动重试或补跑漏例。

## 7. 最终 Root 门与通过的含义

Root 可据本审查继续做真实、受限的 metadata。只有实际 metadata 终态通过，且独立 10 秒外层的实现、原字身份与原始输出收集方式得到绑定，才可创建新的 ROOT_ADMISSION 并派一次固定组件。

若未来实际通过，它证明的仍只是 18 个手写例与原预期一致：不等于全部 4096bit 域穷尽、机器 refinement、真实 F64 consumer 验证、完整 adapter 原字回滚、受保护神经策略可达或金融 NDU 改善。无生产采用权限。当前本审查没有实际数值结果。
