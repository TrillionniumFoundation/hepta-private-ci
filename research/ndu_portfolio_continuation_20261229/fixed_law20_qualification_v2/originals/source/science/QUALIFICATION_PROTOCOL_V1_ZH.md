# 固定法则概率组合优化器：一次资格入口 V1

状态：SOURCE_ONLY，新增具体入口；原 23 件核心包及其 ROOT 独立接受记录保持原字节。作者没有执行 AST、导入、fixture、候选、参考、模型、训练、provider 或 Git ref。当前包供 ROOT 独立源码审阅；具体解释器、RUN 和唯一实际启动由 Runtime 绑定。

## 1. 交付与调用

原包 e86a7466198bfed633d531ffb33bb2b2ad15bc46 的 23 件全文放在 parent_source/，包括原方法、20 案方案、fixtures、独立 Decimal 参考与历史。新增 science_repo/fixed_law_probability_qualification_v1 是单次资格入口，不是另一套优化器。原 12 个 Python 文件均未改写。ROOT 核心接受 a101856865f347ba0f023107aa0fcc7d6a2d5590 仅表示核心源码通过，不是本入口独审或实际执行。

未来命令形状：
```text
python -B <bundle>/RUN_QUALIFICATION.py --bundle <bundle> --output <new-empty-output>
```
输出目录必须是 bundle 外的新目录。入口设置 dont_write_bytecode，源码按完整新 freeze 在前后逐件校验；不依赖当前 cwd，不读取自然数据、checkpoint、媒体或 private state。source-root 和输出-root 的实际绑定由 Runtime 明确指定。

Linux Python 至少 3.11；入口收紧到一个当前允许的 CPU 亲和核、AS 512 MiB、单文件 4 MiB。该版本门不是当前宿主版本已验证的声明。外层监督/解释器身份/完整原件收取仍由 Runtime 负责，本包没有 provider 启动功能。

## 2. 原 20 案及实际次数

fixtures.cases 只构造一次完整原 20 元组，原顺序、输入、异常类型、预算、tolerance 均不变。17 次 optimize、3 次 evaluate_at（P10、R08、R09）。除 P08 的 operation_limit=4096，其他均为 80000000；tolerance=1/2^40。R10 仅把其原 public deadline 置 0；其余候选共用本轮绝对 science deadline。

| 原案例 | 完成点上限 | 固定性质 |
|---|---:|---|
| P01_interior | 1 | uniform 内部最优；要求 GAP_REACHED |
| P02_boundary | 8 | 最优在边界；当前下界仍严格低于解析锚，上界覆盖锚 |
| P03_degenerate_tie | 1 | 重复报告，并列稳定；要求 GAP_REACHED |
| P04_paid_support | 3 | 三个已付费 face，全目录选择最便宜 face1；要求 GAP_REACHED |
| P05_unvisited_upper | 1 | 两个未访问 face 仍保留上界 0；开放 gap |
| P06_no_evaluation | 0 | selected/lower/gap 为 null，全目录 upper=0 |
| P07_shared_zero_history | 2 | 每点两个真实 backup，共享 DAG、零质量历史与共同权重 |
| P08_reservation_stop | 0 | 拒绝首次 inverse 预留；先前 log 和直接 sqrt 必须计数 |
| P09_context_and_risk | 3 | 三模型、两上下文、两个标签、三个情景叶；完整风险梯度 |
| P10_boundary_point | 1 | face3 权重 (1,0)，仍计完整已付费 face 的 1/32 节点费 |

R01–R09 保留原准入首拒，R10 匹配原 OptimizationDeadline 类型和完整消息。所有拒绝不得新增原库数值计数；R08 可已经记录 evaluation_attempt，但不得开始叶值计算。完整类型与消息在 q_contract.ERRORS 和 FIXED_CALL_LEDGER_V1.json 中。全任务 QualificationDeadline 与 R10 的 OptimizationDeadline 不同；不能把外层过期当作预期拒绝。

正常顺利完成时，candidate_attempts=20、candidate_returns=10、expected_refusals=10，factory_attempts=factory_returns=1。attempt 是调用前持久 entered 后、Python call 前的计数；在该窄窗口发生异步中断时，它不单独证明被调函数已经进入。失败原记录不据此补造返回。

## 3. Typed 原件和不可变边界

每个案例先写 INPUT.json 与 ENTERED.json，再调用原 fixtures.invoke。INPUT 用显式 Case/Problem/LogLeaf/ChanceNode/PaidSupport 字段捕获，严格区分 tuple、list、dict、int、Fraction、bool、None 和原 f64 位。无效 fees=None、非法 float、坏概率均可保存；捕获层从不调用 Problem.record。R06 的 0.5 以大端原 F64 字保存。

RETURNED.json 保存原返回、原异常及 traceback、原 optimizer_work/optimizer_partial/returned_evaluation、前后库计数和时间。所有后续保存/读取/计数观察及 phase 检查由首错保护器收集 secondary；只有完整预期拒绝且没有 secondary 才可继续。首个异常及原 traceback 优先，写诊断失败不会改为成功。当前只有正常异常路径源码，没有新增故障注入案例。

CHECK.json 验证原预算/绝对 deadline、reserved 与 by_kind 相等、attempted 不小于 reserved、原 library_observed 与真实外层差量一致。库计数不清零。候选输入前后 typed 字节相同。所有 20 个 INPUT/ENTERED/RETURNED/CHECK 加 FIXTURES、IMPORTS_CANDIDATE、SOURCE_BEFORE、RESOURCE_BEFORE 共 84 件，逐件 identity 复核后创建 CANDIDATE_SEAL.json。

seal 的 candidate_count=20、reference_imported=false。只有这一完整边界之后，q_reference 才动态导入 parent_source/reference/independent_decimal.py，并核其 __file__/spec.origin。记录 reference_load_started、reference_import_completed 和实际 oracle attempts/returns，三者不混同。参考后再核 seal 与全部 84 个成员不变。

## 4. 独立关系与数值参考

读取 sealed typed 正例时，结构恢复为标准 SimpleNamespace，不调用候选 Problem、验证器、优化器或任何数值内核。候选声明输入由独立 reader 按原字段重建核对。每个 point 都联结完整任务/law/fee ID、face、同一 weights、全部节点值和梯度；零质量历史不能省略。

q_points 用一般方向 d=e_i-w，逐坐标取 max(d*g_lower,d*g_upper) 后求和，再在 face 顶点取 max，独立核有符号切平面。随后重算每 face 的最大 lower/最小 upper、未访问的 0 upper、全目录 max 与同一个完整所选 point。它没有重新调用候选 _point_bound，也没有混用不同点的值和梯度。

每个真实完成点恰做一次原 independent_decimal.evaluate；最多 20 次。另对 P01–P05 固定各一次 analytic_optimum；最多总 25 个 oracle 调用、27 个 root、7560 次 h。每次 reference/anchor 都先 ENTERED、保留原 RETURNED、再写 CHECK。不为补满上界另求值，不添加候选点、有限差分或新的优化过程。

参考逐点比较全部节点值与全部根梯度；完整内部梯度原件保留并检查盒/轴，未声称另做了每个内部梯度的独立数值参考。Decimal110、FloatOperation trap、280 步独立二分及原 F64 参数字保持不变。1e-65 是诊断容差，不是向外舍入证明；正式界来自已审原 P256 方法。

五个解析锚及原推导保持：P01/P03/P05 为 h逆(log(1/2))；P02 为 h逆(log(3/4))；P04 为 h逆(log(1/2)-1/128)。P02 的严格下界差及 P05 的未访问 upper=0 都明确核验。P07/P09 不宣称已有独立精确全局最优。

参考抛异常时，原参考没有返回的内部 work 保留 null；reference_checkpoints 仅为实际回调计数，不冒充未返回的 h 次数。候选库计数在参考前后应完全相同，防止引用候选算术成为“独立”参考。

## 5. 累计预算和持久期限

Science 240 秒，从 Clock 创建计时；该 deadline 覆盖身份读取、全部候选、封存、参考和关系核查。候选不能各取 300 秒新期限。正常结束或者发生首错之后只进入 cleanup，cleanup 最多 30 秒且不得越过本轮 270 秒绝对界；外层 tree 为 300 秒。旧原子 helper 的中途停止仍依赖外层硬监督，不宣称合作式检查等于瞬时中断。

signal handler 持久设置 expired/cleanup_expired；开始下一科学调用前和参考迭代内检查。清理读取有单独 cleanup_check，因此旧科学超时不妨碍尽力保留原件；最终成功同时要求科学未过期、cleanup 未过期。stdout flush 后、disarm 后及最终返回前都直接比较持久状态和 cleanup 绝对时刻。R10 只覆盖预先过期，不声称已实际验证 late partial 或信号故障。

原每 public Work 仍独立。跨 20 次的真实库计数由外层前后差量累计；reserved/attempted/metered/by_kind 另求和，不把不同单位当同一种操作。规划的 20/22/27 上界与 observed 分列，不能把上界报成实际次数。具体整数总账见容量文档。

## 6. 原件范围、失败与接受

所有科学输出都是明确 JSON 白名单；科学输出总帽 8 MiB，单件系统帽 4 MiB，复用 JSON writer 更严格为 2 MiB。最大完整成功文件数 167，含唯一 FAILURE 名的白名单 168，硬计数帽 192。实际点数减少时相应参考文件不生成。所有部分写入仍计容；完整外层收取不能只保留 passed 文件。

原 actions_io.py 逐字复用，但只调用它的 bounded_read、exact_path、raw_json、put、error_record；它的旧 belief28 inventory/manifest/128 文件/32 MiB 接口未调用。q_store 独立核本轮白名单和 8 MiB/192/inclusive manifest；严禁 Runtime 沿旧 belief28 数量门直接套用。

任一调用、来源、数量、关系、deadline、保存或最终 flush/close 失败即失败；原件不重写，不重试，不扩大预算。若后期错误发生于不可变 ARTIFACT_MANIFEST 之后，FAILURE 或外层 stderr 仍保留；旧 manifest 仅代表写成时刻，最后必须以外层 exit0 和完整最终目录读回核实。首错未变，late secondary 的阶段会附于原异常；任何未能保存的诊断标记为记录失败。

资格通过不等于每个搜索收敛：P05/P06/P08 有意开放，every_search_gap_closed=false。任务只覆盖小标签、固定离线矩阵、声明 paid catalog；自然校准、取得预测矩阵的真实费用、线上 host 规划费保持 null，execution_permission=DENY_ALL。不能扩为 HCSN 256 类 log 叶、未知条件核、共享权重以外任意策略或自然质量改进。

## 7. 审查分组

G1：q_clock/q_failure/q_store/actions_io（436 行）；G2：q_candidate/q_admission/q_run/q_entry（428 行）；G3：q_capture/q_points/q_bounds/q_numeric/q_reference（457 行）；G4：q_contract/init/RUN（66 行）。每组小于 500 行，旧依赖的原逻辑分组继续保持；没有通过包名或压缩隐去人工审查范围。

交付的 AUTHOR_METADATA_READBACK 只核 UTF-8 原文、SHA/不可变对象和闭包元数据；不是 Python AST、独立 peer 或科学结果。完整包审阅后，Runtime 可以据此绑定一次具体有限 RUN。
