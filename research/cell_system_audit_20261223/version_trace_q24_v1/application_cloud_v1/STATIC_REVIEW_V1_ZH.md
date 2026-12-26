# 八槽版本迹应用云包装：独立静态审阅 V1

## 结论与范围

结论：**GO_STATIC_WITH_LIMITS**。完整读取冻结的 370 行 CLOUD_QUALIFICATION_V1.py、合同、执行计划、来源清单，以及原 run_qualification.py、qualify.py、check_retained.py 和 Native.invoke。未发现本轮包装引入的确定性调用、截止时间、未知计数或身份绑定阻断。此结论是代码静态审阅；不是实际执行许可、云资源可用性证明或 220＋6 已通过的声明。

本次仅读取源码、原始回执索引与此前已独立审过的实际产物身份。新增候选导入、dlopen、编译器 f0、应用 f0、Reader、训练、模型与正式数据读取全部为 0。未修改原 17 科学源、已有产物或 Git refs。

主输入为 application-cloud-v1/CLOUD_QUALIFICATION_V1.py，21,428 B，SHA256 af7a24915627e82420bfe9f241b81624b17b44ee3b28b995fbe9f67cb0d20ebf；应用包装来源清单 SHA256 732db3c9853b08dc2a69525478416e4e73842219c298dd856181923816ab4c7b。所有本轮完整阅读文件的绝对路径、大小和 SHA 单列 REVIEW_INPUTS_V1.json。此前 8,729 B 实际 ELF/ABI 独审保持原样，不在本轮重新执行反汇编或资格。

## 1. 唯一执行链及计数

main 只构造一次原 run_qualification.py 命令，无 retry、warmup、探针、生成器或编译命令；原父 runner 只启动一次 qualify.py。其原始阶段顺序、固定案例和控制源码均由 f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03 绑定，包装未重新实现数值逻辑。

原资格的 220 次应用调用由以下部分组成：152 次真实输出前驱链、8 次人工准入状态算术 read、4 次长输出容量、56 次真实 Core 拒绝；164 次成功与 56 次拒绝分别核对。6 个宿主拒绝在原 native.attempted 前后不变的条件下另计，不混入 56 个原生拒绝。152 次历史从原零 genesis 开始，后一次输入使用前一次真实输出，不借 oracle 输出替代状态。

包装只有原 runner 成功、原 EXECUTION_RESULT 为 PASS、科学目录容量符合约束后，才运行一次原 check_retained.py。该 checker 不导入 numerical oracle，不调用 native；其 220 次逐原件核查不算第二轮数值实验。它核对每次 INTENT/RETURN/CHECK 的顺序、状态、缓冲原字节、长输出尾部、零写拒绝、源绑定、152 条历史实际前驱和最终状态，并核 6 个宿主案例。输出位于被检查目录之外；包装还比较检查前后的整个科学目录清单，不能用 checker 自写产物改变原资格结果。

因此实际成功门要求 220/164/56/152/6 全部相符，不能仅靠包装摘要写“PASS”。这证明的是该固定人工资格名册的执行一致性，不能替代任务学习或效用评估。

## 2. 截止时间的四个层次

原 qualify.py 自起点只设一次 120 秒截止；其调用前后和 RESULT 后均检查。原 run_qualification.py 使用 120 秒 subprocess timeout，并要求真实返回测得的 wall_ns 严格小于 120 秒；这为科学子过程的实际退出另加了外层门。原件 checker 再独立读取同一 COMMAND_RETURN 和 TERMINAL_GATE。

新的 150 秒上限作用于整个原父 runner，包含其准入、原始结果写出等开销；不更改内部 120 秒。只读 checker 的父命令上限是 30 秒。包装的原始 300 秒截止在 main 入口固定，command 在启动前要求完整 cap 加 30 秒余量，余额不足时直接失败，不缩短后续再续期。

RESULT 写出后只采一次 observed，TERMINAL.status 和 observed_monotonic_ns 使用该同一个样本。即使 RESULT 先写了 PASS，样本越过截止也会产生 FAIL terminal，进程返回非零。因此外部收件方必须同时检查 RESULT、TERMINAL、真实 provider 终态；不得只读取 RESULT.status。

300 秒门精确覆盖到已记录的 post-result 样本。之后计算 RESULT SHA、写 TERMINAL、print 和退出是显式尾部，仍须 provider 的权威终态及原 600 秒资源合同。此源码没有证明最后退出瞬间小于 300 秒，合同也已将该边界单列；不能把 600 秒 provider cap 写成给 120 秒科学过程续期。若后续报告需要“整个包装从启动到退出均小于 300 秒”，还需相应原始外层时长证据，不能从较早样本推断。

## 3. 失败、调用下界与未知上界

attempt 在进入 launch helper 之前置真，故预算门或创建命令原件失败也可能得到保守的已尝试标志。这不是实际 f0 已执行的声明。原命令没有启动前、attempt 为假时才允许 [0,0]。

observed_calls 按冻结 native_roster 顺序读取原件，只把 case_id、call_index、原库 SHA、完整 u32 返回和三个 after 缓冲 SHA 匹配的 RETURN 计入下界；INTENT 必须构成连续前缀。未配对意图数与全部可能尚未完成的调用上界分别记录。

非成功且源仍可核对时使用 [confirmed,220]。即使没有 INTENT，也不会用“没有文件”将未知当成 0；若源身份不能再核对，上界为 null。只有原件 checker 成功、整体状态成功且 220 个返回都核对后，才由成功分支收紧为 [220,220]。若已知全部返回但后续封包失败，数值 [220,220] 可作为调用次数区间保留，但整体仍是失败，不能倒写原任务终态。

subprocess timeout 只保证直接受监督进程的处理，不能自行证明其后代已静止。所有子进程继承原 process group，没有主动脱离会话；包装仍明确 abnormal_descendant_quiescence_claimed=false。异常封包只声称读到的稳定 partial 原件，若后代仍写文件而引发目录或字节变化，会失败而不是形成成功留存结论。最终收集需保留真实 timeout/取消/未知，不自动重发 request。

## 4. 科学源码与实际 ELF 来源

输入包固定 120,102 B、SHA256 89aa90e0d1ffaa6385507aad3cdcc0df44279db46520c20953b27f80e287634d。解包前核整个包；解包时限制为 36 个唯一普通成员、展开 499,637 B，拒绝绝对路径和 ..，并以 create-only 写入。内容清单固定 35 个原件加它自身，所有路径、大小、SHA 与实际文件集合完全对应。

17 科学文件的原清单与全部文件在调用前、调用后及 finally 核对；科学成功后还复核全部复制输入、Python 二进制、原私有包和 GO 原字节。库、对象和实际 BUILD_RESULT 分别固定原 SHA。ELF 头要求 64 位小端 Linux x86-64 ET_DYN；原 runner 继续核 build.status、stage、源清单及库完整大小/SHA。

实际 frame receipt 必须是 PASS_READ_ONLY，绑定同一库和对象、object/library .text 相等及 29,232 B 最大生成库增量栈。该值沿用已完成的真实机器字节审阅，绝不等同 Python/ctypes 全栈或整体 RSS，也不是重新运行栈探针。新包装未执行 dlopen 预探针；第一次实际应用加载留给唯一原资格子过程。

GO 文件本身是 root 提供的可信控制输入，并非密码学授权证明。代码检查具体源、build、库、对象、frame 与名册/预算字段。ROOT_SCOPE_FIELDS_V1.json 仍明确 TEMPLATE_ONLY_NOT_AN_APPROVAL、execute_authorized=false；范围模板或纯代码批准不能充当 normal plan 的实际 execute 授权。具体云 request 和 plan digest 的启动权限仍由 root 外部门控制，计划当前也明确 normal_execute_authorized=false。

## 5. 资源：继承，不提高限额

包装记录真实 Python 路径、大小、SHA、版本、平台、限额、affinity、nice 和只含键名的覆盖变量列表；原子命令带 -I/-B。拒绝 Rust/Cargo 或 loader 覆盖键。要求继承 FSIZE 恰为 4 MiB，CORE=0，AS 不超过 16 GiB，CPU 软/硬不超过 550/560 秒，NOFILE 为 32–64，STACK 软 8 MiB 且硬允许，单核 affinity、nice 至少 15。包装没有 setrlimit 提高资源；原 qualify 只把 CORE 降到 0 并禁 core dump。

原子过程与协调者分别统计 CPU 和独立 peak RSS。getrusage(RUSAGE_CHILDREN) 只覆盖已等待子过程，其观测点明确早于最终归档；未知后代不能据此称成本完整。两个 peak 不能相加解释成同时进程树峰值；本 profile 也没有被说成整体 cgroup 的精确内存上限。云的实际 limit/readiness 仍须正式 normal plan 观察，旧构建时可用不代表现在可用。

## 6. 完整原件、封包与最终收件门

科学目录上限为 4,096 文件、每文件 2 MiB、逻辑总量 16 MiB；失败目录也受同样门约束。包装来源、原包、实际工具和父命令证据另计，外层总上限 8,192 文件、32 MiB、每文件 4 MiB，不能把科学 16 MiB 当成全部任务存储。

封包前后核目录清单和每个原件；添加每个 tar 成员前再读取并核其大小/SHA。生成的压缩字节按精确整数边界分成 8 个连续部分，逐片非空且不超过 4 MiB，随后重新拼接比较完整压缩字节。成员清单保存每个路径/大小/SHA。封包结果和最终 RESULT、TERMINAL 在包外，这与 11 个用户 artifact 声明一致；normal planner 另加 2 个保留 attestation，因此实际预计 13 个输出。不能漏收外部三文件或将归档内 BEFORE_ARCHIVE 当作最终状态。

本实现是过程失败留存，不声称整个目录树为掉电原子快照。发生超限、文件漂移、封包失败或真实后代未知，整体必须维持失败并保留可取得的 partial；不会删除原失败或重跑以补齐漂亮分母。

实际执行之后，root 的外部准入至少需要：唯一匹配的 plan/request/execute；provider 权威成功及取消/超时事实；原 120 秒和包装 terminal 门；精确 220＋6 原件与未知为 0；17 源/实际库/frame/工具/输入守卫；8 片及 ARCHIVE/RESULT/TERMINAL 和 2 attestation 完整；收集与释放原回执。现阶段仅有静态候选，不能预先写这些均已通过。

## 7. 科学解释

有限资格可检验规定 Q24 合同、逐槽真实历史、舍入算术、状态结构、完整正常拒绝零写和宿主分账。它不证明整数 trace 几何归零、真实环境 Jacobian 满足收缩、梯度来自实际多 cell 系统、有限容量提高任务效用、一般无 BP 优势或 RSI。八个槽是同一标量参数版本的保留槽，不是七谱系或八个细胞种类。

没有要求改动原科学源码，也没有扩增案例或推迟到另一次数值实验。待 root 完成实际范围 GO、两输入清单、fresh normal plan 与精确启动批准后，可按本冻结包装进行一次原资格。
