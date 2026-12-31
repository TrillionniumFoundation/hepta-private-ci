# 完整输入、候选记录与根准入合同

## 1. 唯一执行面

本版是 root_local_process 的一次独立纯保存算术任务，operation key 为 `ndu-q4-candidate-enclosure-improvement-local-29c21622-v1r1`。它不标作 GitHub Actions、H、Colab 或旧父实际。唯一数学入口是 `RUN_CANDIDATE_RECORD.py`；没有可切换的证书启用选项，没有 graph builder，没有候选选择后的再次 forward。

新源码目录为平面命名空间；SOURCE_MANIFEST 使用独立 `ndu.q4.candidate-source.v1r1` schema，精确登记每件 payload，`actual=null`、`author_approved=false`。实际进程只接受 root 另行保存的精确 MF SHA。入口调用顺序：单一绝对时钟和资源设置 → 只读 input binding/schema/路径隔离 → 只读 root review 及其 source/input/admission/binding-pin 连接 → 只读完整 source-before 与本机身份/资源 → 建立新的 out → 保存完整初始化原件 → 父实际准入与全部选中原件 → 新保存算术 → 关闭期原件复读和 source-after → 完整 RESULT/PROCESS/OUTPUT_MANIFEST/RECEIPT。

上述只读门完成前，`write_admitted=false`，不得调用输出 mkdir/emit；构造失败只保留外部日志，不调用 Runtime.fail 写 out。创建 out 成功后才设置 `write_admitted=true`；emit/fail 和 dispatch 的失败分派都明确检查这个状态。时钟始终是 dispatch 最初创建的同一实例，错误路径不新建时钟、不刷新截止。

## 2. 父来源固定，不接受“兼容的另一个结果”

输入绑定只含 schema、q4_root、oracle_root 三字段。两个根必须为不同的 canonical 目录，原字符串必须等于 canonical 绝对路径，并与新 source/output 双向隔离；两个父目录之间也不允许相等或互为祖先。这个路径门在第一处输出 mkdir 前执行，并在 Originals 构造时再次核对。根目录下的 ROOT_COMPLETE_ACTUAL 必须分别等于源码固定的 3,434 B / 13a8d22e… 和 21,410 B / c2846257…；不能只看 JSON 的 passed 或 status。

每个父的 producer/reader 两角色都核完整 OUTPUT_MANIFEST、RECEIPT、PROCESS 和 RESULT 或 SUMMARY：固定 MF/owner、外部 exit0、实际 root 保存的完整 process 字典、manifest→receipt、manifest→process/result、独立 reader→producer 的原 pin 逐项严格相等。所有 JSON 比较都区分 bool 与 int。Q4 reader 的零新根／零模型导入，以及 Q128 reader 的完整 symbolic operation graph、平方见证和中心差分余项资格都显式核对。

本包不自行再验父全部日志和每一个未消费档案；它依赖固定 root admission 已完成的这项工作。新消费者的检查不会把来源不明的 producer RESULT 自报通过升级为实际准入。

## 3. 实际读取的 82 份完整原件

| 分类 | 数量 | 用途 |
| --- | ---: | --- |
| 两份 root actual admission | 2 | 固定历史实际资格 |
| 四角色的 manifest/receipt/process/result-or-summary | 16 | 完整生命周期和数值资格连接 |
| 两份完整固定输入、Q4 MATH_INDEX | 3 | 同目标、完整注册和数学成员连接 |
| Q4 P00..P12.OWN | 13 | 同一完整 own policy 的各点根值 |
| Q4.MOMENT、Q4.REVERSE | 2 | 基点三个共享方向 |
| Q128 math/RESULT | 1 | 45 件完整 case 和 6 条 FD 汇总 |
| Q128 39 点方向 + 6 整段完整 case | 45 | value/jet/段界及全 ledger 原字 |
| 合计 | 82 | 不截断、不摘要替代 |

每件先依据固定 admission 或已核 manifest 的精确 bytes/SHA 预留输入读取额度，再以该 bytes 为读帽完整读至 EOF。失败、部分读取不退款。每个完整原件独立保存至 originals/，保留原相对路径、真实读取路径、pin 和 file token。关闭前对所有 82 件再次全文读取、对 SHA 与 token；没有把“目录仍存在”当作内容不变。

已进行的纯字节 metadata 观察：这些固定 82 件合计 46,740,602 B，一次完整收尾复读后 93,481,204 B；最大单件 2,191,825 B。该观察没有调用任何数学、父 verifier 或候选程序。

## 4. 图／策略／目标连接

Q4 MATH_INDEX 必须完整登记 40 件原数学文件及原 13 点顺序，所有 pin 与 producer manifest 相同。新消费者只读取 13 OWN 表和两份导数表；不借 OPTIMAL children，不把展示的 chosen hint 充作实际策略。

每份 OWN 表须有 564 choices、564 rows、814 action slots、OWN_POLICY、own_children_only=true 和固定 mu。13 份 choices 字典原字相同。完整字段及原 source pin 保留，实际行递推的数学资格来自旧独立 reader。

Q128 的每个 specification 都从共同输入的 theta_registry 按固定方向顺序重新构造。点为 13×3；段为 direction 0,1,2 各 epsilon 1/64、1/128。case 字段、input/theory/positivity pins、scale_bits=128、factorial jet 约定、answer/counts 与 RESULT 的同项 summary 完整相等。所有原 FD 字段重新算术构造并严格相等后，才允许利用本次值交叉包围收紧它。

## 5. 完整启用集合与输出

启用集合固定为 `[VALUE,SEGMENT_D1,TAYLOR_J2_J3,CENTERED_FD]`。CENTERED_FD 是基点导数的证书；另外三项直接包围每个候选增益。没有针对结果动态开关证书的接口。

输出至少包括完整 ADMITTED_EVIDENCE、CANDIDATE_ENCLOSURES、12 个 CANDIDATE_nn、SELECTION_RECORD、FORWARD_HANDOFF、INPUT_STABILITY、全部父原件副本与本 source 原字。每个候选保留原方向、正负号、步长、theta 前后、三份增益区间、交集、Taylor 余项和充分条件真假。负或未分离的候选仍完整保留。

主结果的 passed=true 表示所有来源与保存算术关系检查完成。selection_status 可为 CERTIFIED_SAVED_CANDIDATE 或 HOLD_NO_CERTIFIED_STEP。actual_root_admission 必须仍为 null，实际外部资格由 root 另立对象，不得写回本 SOURCE_MANIFEST。

## 6. 一次性本地 normal 和外部回执

外部 shell 固定为 pipefail + GNU timeout 210 秒（TERM，5 秒后 KILL）+ Python `-E -s -S -B -u` + 外置 stderr + tee 完整 stdout。actual normal 必须先填真实 argv 和路径，再用 shell quoting 构造命令；不能对带引号的模板字符串作字符替换。cwd 为 `/`，shell `/bin/bash`，login=false。source/output、review/input binding 与外部 logs 使用互不覆盖的位置。

root 必须保存最初 exec request、每段 exec/poll 原封套及 terminal exit；工具所有 stdout 块拼接应与 tee 文件逐字一致，stderr 另外全文读回。进程 stdout 单条成功 receipt 必须与保存 RECEIPT 全字段相等，receipt 又连接 PROCESS、RESULT 和 OUTPUT_MANIFEST。任何非零 exit、缺尾日志、来源不符、failure process、未申报 preservation error 都不能被 receipt 单独覆盖。

hostname/PID/boot_id/starttime 只为 self observation，必须由这条外部实际回执链绑定。不存在工具级 memory512MiB 的观测时不能声称它已实施；实际资源是 Python 设置并读取的 768 MiB RLIMIT_AS 和其他明确上限。

## 7. 关闭、失败与未完成

工作截止 120 秒；进入关闭时发布单一完整 deadline 状态并无条件安装 hard-close handlers，截止为首次关闭后最多 60 秒且不晚于 Clock 启动后 180 秒。重复调用只缩短。SIGALRM/SIGXCPU/SIGXFSZ 的实际 callback signum 仅在发生时记录；不能用异常文字推测是哪一个旧信号。

关闭期只做已产生原件的复读、source-after、日志和结果封存，不开始新候选算术。所有新输出先预留不可退款字节和文件名，再 O_EXCL 写入、fsync、完整读回。输出已经准入并由本任务建立后的失败，保留已写原字、ERROR.original.txt、FAILURE_PROCESS 和 stderr；输出准入前的拒绝仅有外部 stderr/退出回执，不在 out 或父目录补写失败文件。hard-close 可能使最终 result/index 来不及生成，此时只能称失败前缀，不得补写成功。

180 秒从 Clock 初始化起计，不把 Python 启动/import 前阶段也声称为该内部时钟覆盖；外部 timeout 210 秒保护完整调用。CPU hard120 或地址空间上限可能更早终止，因此资源帽不是对成功完成的测量保证。

## 8. 未闭合的资格

当前新消费者没有 actual，也没有另一独立实现重复计算新候选记录。父 Q4/Q128 的独立性及实际资格不被冒充为本次新进程的独立准入。root 的源码复核、必要的独立 peer 和一次新的真实外部执行仍待进行。

本任务不证明 whole-box 最优、不保证跨坐标同时更新、不把有限候选选择叫优化器收敛、不证明 hard codec 局部稳定、不证明真实多模态模型训练提升。
