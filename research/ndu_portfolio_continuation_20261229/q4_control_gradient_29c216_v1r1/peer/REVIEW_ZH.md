# Q4 v1r1 完整负例优化与失败观测：独立源码差分审阅

## 结论与唯一身份

结论为 **ADMIT_CONDITIONAL_DELTA_SOURCE_ONLY**。在下述完整差分及相关调用闭包内，没有发现新的确定必须修复项。此结论不填写 root 批准，不代表新 producer 或 saved reader 已运行，不保证优化后能在原预算内完成。原 687d 的真实失败保持失败。

唯一受审源码是 `four_coordinate_control_gradient_v1r1/source`：SOURCE_MANIFEST 7,264 B，SHA256 `b6ba37f08d554553628e75f5891822a171c7938b3ca1d504176773fd7af5676e`；完整源 ZIP 2,863,795 B，SHA256 `f041a744d656ea0b699ffb9a68ec4f46d9d9dc63c30bf50ebb115820626bca19`，50 payload 加 manifest 共 51 成员。

本审阅承接已经封存的 687d 生命周期 peer，独立全文读了六件活动差分、优化证明、最终执行/资源/normal 合同，并专门全文核对被复用对象的保存验算调用链。没有再运行原科学图、构造负例、求根、验算函数或任何项目模块；也没有 H 或 Git 调用。

## 1. 变更范围

与完整 687d 父源逐字比较：34 payload 不变，12 payload 改变，新增 4 payload，无删除。23 个 Python 中仅六个改变，另外 17 个保持原字。两份注册输入 `FIXED_INPUTS.json`、`MUTATIONS.json` 保持原字。

| 文件 | 本次实际变化 | 审阅定位 |
|---|---|---|
| q4_negatives.py | 两条 raw/parsed 缓存、递归 path-copy、一次完整变异编码、完整记录拼接、阶段名 | copy_path 26；complete_record 41；retained 62 |
| q4_read_negatives.py | 独立逆序父栈重建、两条 raw/wire/decoded 缓存、完整 canonical 原字核、原数值 verifier | rebuild_path 19；original 100；verify 85 |
| q4_bounded_runtime.py | 已 arm close 后记录实际信号、阶段、elapsed/CPU/rusage 及失败写入前账本 | Clock 73；work_alarm 111；diagnostic 118；fail 278 |
| q4_local_origin.py | 唯一 KEY 从 v1 到 v1r1 | KEY 12 |
| RUN_Q4.py | input/math/negative 阶段名 | body 6 |
| READ_Q4.py | saved-origin/math/negative/final-revalidation 阶段名和 phase 回调 | body 10 |

独立重新生成的六文件 unified diff 与包内 `ACTIVE_OPTIMIZATION.patch` 全字相同。identity-only 文件逆替换新 KEY 后，完整内容与父源相同。源、父 ZIP 和 delivery 均按完整 namespace、每成员 SHA/CRC/EOF 核验；具体关系与读本在本 peer 中保存。

## 2. 完整变异没有被缩减

producer 每次使用 base 或 donor 时仍执行完整 `read_file`，核实际 pin 与已保存结果，并在缓存命中时要求新读取的全部字节等于缓存原字。缓存不复用旧 stat 作为当前准入，不跳过后续原件读取。

对固定非空路径 r，递归 `copy_path` 只新建沿途 dict/list，其余枝条只读共享。对路径长度归纳，结果等于旧整树 deepcopy 后的单槽替换，且原 base 不变。替换子树自身仍按各注册操作独立复制或构造；目标 prior 与 replacement 的 canonical 原字必须不同。完整 answer 编码仍与 base 原字不同。

`complete_record` 对固定顶层键排序，逐键使用原 `encoded`，仅把已完整编码的 mutated 值去掉末尾 LF 后插入。JSON 对象语法直接给出它等于 `encoded({metadata, mutated: answer})` 的每个字节；没有省略子树、数字位、字段或记录。16 个 Nxx 文件仍全部写入、fsync、读回并进入 NEGATIVE_INDEX。

reader 以另一顺序实现：先保留完整父容器栈，再由叶向根重建。它不导入 producer 的 copy_path 或 complete_record；自己构造完整 expected 记录，使用标准整体 canonical 编码，再要求实际 Nxx 原字逐字相等。这个门同时固定字段、JSON 类型和完整变异正文，比只比较解析结果更严格。合法父 producer 本来使用相同 canonical 格式，故没有改变其合法表示。

## 3. 缓存可变对象的别名条件

本优化成立还需要验算器不原地修改共享分支。为此全文审阅 `q4_read_graph.py`、`q4_read_control.py`、`q4_read_directions.py`、`q4_read_exact.py`，以及 `verify_gplus.py`、`asr_support.py`、`asr_exact.py`。

其中下标赋值、append/update/extend 均作用于新建的 expected_actions、values、selected、computed、omega、totals、trail 或平方/前缀检查输出。`q4_read_control` 把原 row.risk 作为只读引用放进 expected；其 verifier 也只读取它。没有对 graph、own、changed 或缓存 wire/decoded 子树的原地写入。故这份固定调用闭包满足共享分支只读条件。该结论不外推到任意未来 Python verifier。

`R.unpack` 仅将恰含一键 q 的 dict 折叠为 Fraction，其他 dict/list 保持索引结构。16 个固定路径均不进入 q 标记内部，且 reader 重建显式拒绝穿越这种标记。于是对本登记路径，解码与替换可交换：先完整解码 base 再替换解码后的子树，与完整解码变异树在类型和值上相同。无需重新解码 unchanged 子树，并不等于跳过其原完整来源准入。

缓存上限是两条 entry，不是整个进程仅有两份对象。graph/own 上下文及当前 changed/expected 仍可持有其他引用。作者没有把 LRU 条数写成 RSS 上界；本 peer 也不由此保证 768 MiB 必够或性能提升幅度。

## 4. 数学拒绝的准确范围

全部 16 原注册例、替换顺序和对应四个 verifier 保持。发生 `asr_exact.Rejected` 才计数学拒绝；来源、重建、编码异常或意外通过都使运行失败。完整拒绝 code/path 逐例保存。

本版没有登记逐例允许的 code/path 集合。因而“16 例实际被拒绝”和“自动证明每例按预期具体理由拒绝”是不同陈述。作者证明 §7 与 ROOT_EXECUTION §4 已明确这个边界，root 必须依据保留的实际 code/path 再核预定变异对应关系。本 peer 不把该已声明范围变成新的无条件保证。

## 5. 失败观测与原截止

工作信号 `work_alarm` 先沿原 Clock.begin_close 发布不可延长的截止并安装硬关闭，然后尽力保存 signum、monotonic_ns 与当前阶段，再抛出 TimeoutError。没有为了诊断重置 work、增加 work 循环或放宽 close/absolute。

`fail` 同样先 arm 原 close，先尝试写 ERROR，再独立尝试诊断与 FAILURE_PROCESS。诊断采样异常写 available=false；rusage 的秒数用实际 binary64.hex 字符串保存，maxrss 明确 Linux KiB。`accounting_before_this_record` 确为写该诊断记录前的预留和成功账本；其后这个文件仍按原 emit 收费。

原写前 reservation、O_EXCL、单件/总字节/名称门和成功集合闭合未变化。部分写入、fsync/readback 失败仍不退款；最坏硬关闭仍可能只留下已 fsync 前缀，不能保证最后 receipt。`first_work_alarm` 是被保留的回调记录；协作 deadline 检查可能没有回调，旧 687d 更没有 signum，不得反推旧失败究竟是 CPU、wall 或 FSIZE 信号。

上述新增观测没有关闭任意异步内核/不可捕获外因的普遍故障定理，也不是实际故障注入测试。它仅在本受审单进程 Clock/信号路径和原有限关闭窗口内成立。

## 6. 资源、来源和 normal

两角色仍分别采用 work 120 s、close 至多 60 s、内部 absolute 180 s；CPU 90/120 s，AS 768 MiB，FSIZE 40 MiB，artifact 32 MiB，总输出 512 MiB/256 名称，NOFILE 64、一个 CPU、nice 至少 15。外部 timeout 210 s 后 TERM，5 s 后 KILL。没有声称工具另提供 512 MiB 内存隔离。

这些是明确拒绝/失败上限，不是 source-only 的完成性证明。源包含的父 ZIP 和所有新 source_originals 也计入实际输出；成功 producer exact namespace 为 51 个 source 原件加原 70 个结果位置，共 121 件。若完整科学产物触帽，必须保留失败，不得减图、删负例或自动提高额度。

新 KEY 与两个输出目录独立于父失败。source 模板、formal normal 与 MF 的 actual 均为空、审批为 false。FORMAL_NORMAL_TEMPLATES 的 cmd=null，必须先填实际 argv/review SHA，再通过 shlex.join/quote 生成准确 shell，不能对带引号占位串做替换。此处已经解决前版模板到 canonical 命令的明确范围差异。

本 peer 核了最终 source MF/ZIP 与两 normal 的绑定、资源对象相等、独立角色键/路径和 argv-first 原则；没有代 root 写批准 review，也没有调用 expected_shell 或来源核验函数。producer 的外部完整 exec/poll、真实 exit/full logs 和 fresh reader 的外部生命周期仍由 root 实际准入。

## 7. 历史失败与后续证据

包内 FAILED_PARENT_EVIDENCE 只声称保存 101 件原文件的完整元数据索引及 27 个小原件，不声称包含 87,514,966 B 完整失败正文。新 source 保留完整父 687d ZIP、失败范围和旧实际路径，没有重写旧 FAILED。

如本版将来成功，可另作零数学的原字对照：40 个新数学文件与旧已完成同名正文相等，N01–N05 与旧完整负例相等；N06–N16 必须本次完整产生，并由新 independent reader 核验。该对照不代替 fresh reader，也不把旧失败追认为完整成功。

最终的性能、数学结果、完整 16 例实际拒绝及 producer/reader 成功均等待真实运行。本次只封存源码审阅与标准库元数据检查。没有执行构图、求值、求根、负例、原保存核验、模型、native、H 或 Git。

## 8. 本次元数据检查的更正原件

独立 metadata 检查首次把“不进入单键 q 有理标记内部”错误简化为“路径不能含任何 q 字符串键”，在 N13 停止。N13 的终端字段是完整 seeds.q 概率数组；其父 seeds 同时含 p、net_boxes、q_raw、psi 等字段，并不是会折叠的单键标记。已保留首次检查脚本和失败原返回，改为核中间路径不继续穿过 q，并明确唯一终端 q 的完整路径，再结合全文读取的 verify_seeds 多键结构确认。此处只修正本 peer 的元数据断言，没有改作者源码、输入、负例或执行任何候选。
