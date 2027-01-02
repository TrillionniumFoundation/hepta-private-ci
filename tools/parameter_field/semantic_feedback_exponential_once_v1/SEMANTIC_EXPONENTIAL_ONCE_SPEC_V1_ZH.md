# 指数语义反馈 v1：单次首跑与证据规格

## 1. 本次冻结的任务

本 runner 只执行已经冻结的7组手写功能检查，每组至多进入一次。
没有加入优化器、模型质量数据、参数搜索、encoder训练或额外指数试验。

科学源码来自 hepta-private-ci：
research/pft-shared-field-20270102-05110 @5d3909835183d3df271ad209c88fe82950eb1208，
目录 tools/parameter_field/semantic_feedback_exponential_v1/。
科学 SOURCE_FREEZE SHA256 固定为
564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740。
该科学冻结不被本 runner 改写。

新源文件：semantic_once_audit.py、run_semantic_exponential_once.py、
check_semantic_once_metadata.py。
本次作者仅写文本、恢复原字节、AST parse、计算文件身份和保全Git blob；
没有导入或执行这些模块，也没有调用科学、bytes或fixture接口。

## 2. 启动前的身份检查

EXECUTION_FREEZE.json 固定本 runner 的6个文件、全部资源常数及科学freeze身份。
启动命令必须另外提供该 execution freeze 的实际SHA256。
controller和worker分别在导入科学模块前核对全部字节，并在工作后再次核对。

加载只使用已核验的原bytes，在私有 ModuleType 中compile/exec。
模块别名统一为 _pft_semantic_once_ 前缀；
该前缀与 StorageBudget 的lossless encoder相符。
同名科学import绑定到此私有已核验图，不使用环境中碰巧同名的模块。
参考Budget为dataclass；本任务不观察未初始化的__init__，也不逐charge加hook。

所有实际使用的科学源、runner源和两份freeze都复制进最终证据包。
原文中外链的理论稿与仓库提交是背景身份，不是运行时动态下载依赖。

## 3. 一次性与失败规则

controller要求全新output目录，并用xb原子创建显式指定的外部once-lock。
该lock永不自动删除；worker另用xb创建WORKER_STARTED.json。
worker还检查RUN_START中的controller pid、freeze及lock身份。
这些是合作执行流程的一次性守卫，不是恶意运营者环境中的执行认证或全球防重放证明。

controller不自动重试；超时后终止同一worker进程组，必要时升级到SIGKILL。
失败、不完整证据、预算拒绝或未知后缀不能报告为通过。
已有文件不覆盖；即使运行失败，也尽力保存原始日志、已完成检查点、结果和归档。
若启动参数或已存在output导致新目录尚未建立，bootstrap失败只写stderr，
外层启动器必须保存该stderr；不得把它描述成存在完整内部归档。

## 4. 固定7组与入口

顺序是：

1. test_01_exact_semantic_feedback
2. test_02_time_and_shared_gradient
3. test_03_accepted_saved_candidate
4. test_04_merit_and_retention_rejections
5. test_05_zero_weight_noop
6. test_06_profile_and_budget_refusals
7. test_07_strict_storage_roundtrip_and_refusals

suite用同一个已核验TestCase类按该顺序构造。
普通断言失败可继续预设后续组；若观察器发生证据故障，则停止suite。
不存在失败后改变fixture、精度、预算或阈值的分支。
前置预期是静态审阅结果；只有首跑ledger能够提供实际调用数与结果。

## 5. 观察的全部public API

| API | 静态预计原调用 | 原return | 原raise |
|---|---:|---:|---:|
| profile.field_row | 12 | 3 | 9 |
| profile.parent_statistics | 10 | 7 | 3 |
| profile.retention_bound | 1 | 1 | 0 |
| profile.verify_candidate | 8 | 8 | 0 |
| storage.write_field_bytes | 4 | 2 | 2 |
| storage.read_field_bytes | 11 | 2 | 9 |
| reference.exp_negative_bounds | 32 | 30 | 2 |
| 合计 | 78 | 53 | 25 |

这些预计值不会初始化实际计数器。
每次真实调用独立记录attempt、original_invocation、original_return/raise、
wrapper_return/原异常透传、blocked_before_original和evidence_failure。

原函数完成后先更新内存原完成计数，再编码原返回/原异常或执行磁盘hook。
即使后续编码/证据写入失败，原完成不会从已知内存计数中消失。
硬中断会丢失最后检查点之后的内存后缀，必须明示unknown。

## 6. 原值与预算的无损记录

CAPTURES.jsonl保存完整arguments、arguments_after、原return或原exception。
reader另保存effective_arguments；匹配磁盘读回时保存实际读回的全部bytes。
Fraction保存n/d；int保存十进制字符串；tuple/list保留类型；
dataclass保存类型名称及字段；StorageBudget保存明确类型和属性。
bytes用base64并附长度及SHA；float保存64位原字节base64及hex。
原异常含类型、module、args、属性、message及完整traceback。
不只保存hash，也不只保存异常摘要。

显式budget支持keyword，以及exp接口的第2个位置实参。
预算快照为null只表示没有该显式对象，不能解释为预算0。
此时仍可从完整参数、原return、异常receipt核对实际预算。
参考Budget和StorageBudget自己的工作计数语义保持原样；
预算单位不是Python指令数，更不是模型效用或经济credit。
共享Budget会跨嵌套API累积，不能直接相加各层的累计used作为总工作量。

所有调用使用完整模式；不采样或略去嵌套exp。
原调用计时包含其内部嵌套观察器开销，不能跨嵌套层相加。

## 7. 真实保存和读取的外层hook

write_field_bytes原函数成功返回后：

1. 先保存原返回的完整lossless capture并记原return。
2. 将返回data原bytes写到candidate_bytes/writer_<call_id>.json，flush/fsync。
3. 不改动返回dict，也不把原函数的disk_readback_performed字段改为true。

read_field_bytes被调用前：

1. 原始实参先完整捕获。
2. 若它与某次成功writer的原bytes完全相等，读取该已保存文件。
3. 捕获真实读取bytes，并严格比较三者相等后，用同值磁盘bytes作为原reader实参。
4. 没有匹配的故意非法输入原样交给原reader，不隐式“修复”。

静态计划是2次真实writer文件写入、3次真实读回：
第3组一次、第7组首次一次、第7组低预算reader拒绝前一次。
最后一次读回不因原reader随后拒绝而虚记为零。
这3次是外层文件读取，不增加原reader API调用数；原reader仍预计11次。
其他8次reader输入故意不匹配有效writer文件，保持原值。
任何磁盘不一致、I/O失败或hook失败均使证据不合格，且不改变科学值后重试。

原科学对象的stored_bytes_authenticated=false继续保留。
外层证明本次受观察文件链的同值读回，不证明作者、训练数据或原生部署来源。

## 8. 有界缓冲与检查点

单次运行所观察的API调用上限4096；单capture最多2MiB；capture总缓冲64MiB；
event总缓冲8MiB；值结构深度32、单capture最多262144个节点。
不对每个API事件fsync。
READY、第三组结束的MIDPOINT、FINAL三处批量写入CAPTURES/EVENTS并fsync，
随后写该检查点的计数/余额/预算与持久记录数。
检查点后的未知后缀不冒充已保存完整原值。

FILES包括：
RUN_START、WORKER_STARTED、三份CHECKPOINT、CALLS、CAPTURES、EVENTS、
AUDIT_SUMMARY、WORKER_RESULT、RUN_RESULT及stdout/stderr。
原返回、原异常与每条引用通过capture index、长度和SHA对应到完整原行。

worker CPU soft/hard为120/125秒，wall上限180秒；
地址空间768MiB，单文件128MiB。
controller要求至少256MiB输出空间；
归档输入总量至多96MiB、最多128个列举文件。
这些是本有限功能profile的上界，不是生产性能承诺。

## 9. 资源口径

保存suite、各组、原函数inclusive时间，以及序列化、candidate I/O hook和flush围栏时间。
I/O phase包含其围栏内的比较、编码与管理开销，不是纯系统调用时间。
controller另读取OS实际child user/system CPU与peak RSS；
WORKER_RESULT给worker总时间、peak RSS、Python/platform/float属性。
归档与metadata checker另计时；DELIVERY记录outer到最终回执前的成本。
计时有嵌套，禁止相加后宣称纯数学耗时、并行加速或全训练成本。

## 10. 只检查metadata的末层

check_semantic_once_metadata不import科学模块，不执行exp/field/gradient或tests。
它核对全部原件身份、两个source freeze、实际计数和调用嵌套、
原return/raise的引用完整性、已保存budget状态、真实writer/reader字节链、
实际被verify/select的Field及已经记录的预固定有理数值。
它还检查β=1/3保存对象和B的有理值/binary64 hex一致。
这不是第二次科学执行，也不是独立数学验证器。

冻结预期gain19223/5242880、Omega1/64、norm²21/262144只作已记录值比对，
不在checker内重算目标或导数。
元数据通过不能替代科学suite通过；两个条件一起满足才qualified。

## 11. 结果、归档和启动

EVIDENCE_MANIFEST覆盖所有实际原件，排除自身、最终metadata回执、ZIP和delivery以免自引用。
EVIDENCE.zip含全部列举原件、manifest与METADATA_CHECK。
DELIVERY_RECEIPT单独绑定ZIP原字节SHA/长度、所有成员身份和资源时间。
包装失败时保留部分文件与失败delivery，qualified=false，禁止自动重新运行科学。

根节点完成独审和执行冻结后，命令形状为：

    python -I -B RUNNER_DIR/run_semantic_exponential_once.py \
      --source-root SCIENCE_DIR --output NEW_OUTPUT_DIR \
      --once-lock PERSISTENT_LOCK_OUTSIDE_OUTPUT \
      --freeze-sha256 ACTUAL_EXECUTION_FREEZE_SHA256

本作者没有执行该命令。
恢复/tmp文件、计算源码哈希或AST parse都不增加科学运行次数。
