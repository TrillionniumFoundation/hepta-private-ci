# Robust first-feasible 实际保存证据独立核收

## 1. 结论和范围

在本次完整读取的 37 件、7,517,224 B 保存原件范围内，未发现九门判定、首次可行顺序、历史／新增费用分界或闭合状态的确定矛盾。选中端点为 **7103/k4、8207/k6、9301/k4**。三者原五门和固定 ε 四门均通过；本次分别用 BigInt 有理数运算、160-bit 区间端点和完整 24 槽记录独立核算，没有把 producer 的 `passed` 字段直接作为判定依据。

当前实际 H 为 Root 提供的 `1a2ab00e355-d253-224d7`。Root 已报告 integer exit 0、complete/durable/terminal_confirmed 与双 EOF；本审没有另行调用 H collector，未补造未提供的 request digest。保存的外层 RESULT 独立记录 child exit 0、无首错／IO 错误、output_complete、ECHILD 收尾、无 timeout 和 automatic retry；其 `tool_terminal_observed_here=false` 保持原义，不冒充外层已读取 H 终态。

本次只读保存字节，并在会话 JavaScript 中作确定性整数／有理数复算；零新 H、模型、AD、LP、Native、SMT、AST/import、安装或 Git。所有旧失败和旧源均未改。HIA copy-window 20 件继续冻结；本报告不提升其 whole-f0、whole-affine、机器映射、原子发布或公共 lowering_refinement 范围。

## 2. 原件与读回边界

实际根：

`/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/science_run_v1`

外层 `RESULT.json`：1,238,578 B，SHA-256 `b3d1492ffb4c79c3d87537d9291349eb2dee9c0d795c31d029015144ca0d9681`。
子层 `science/RESULT.json`：3,023,720 B，SHA-256 `71b938d46577a19cdd26922e69d8501ae326f8cdf1dbb0291b09364fd50d2183`。

37 件为 27 件本次原件及 10 件搜索明确绑定的历史 diagnostic。包括外／子 RESULT、DRIVER/HISTORY/SEARCH/INPUT_ORDER、三 selected SUMMARY 与 TRIAL_RESULT、全部七个新槽的 DECISION/ROBUST_DECISION、WORK_COMPARISON，以及历史十槽的完整 diagnostic。所有大 JSON 用同一 version 的连续 byte chunks 取得完整 EOF；宽整数解析前保留为十进制字符串，未经过 Number 舍入。末次 file_info 再核，37 件大小、完整 SHA 与 version 全同首读。完整清单在 READ_IDENTITIES.json。

三个 selected SUMMARY 的精确身份：

- `/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/science_run_v1/science/7103/k4/SUMMARY.json`：230411 B，SHA-256 `0c5c002bcc16703f76fad6ffac88cdfb462cd7e33a223b106353163bc5f377ac`。
- `/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/science_run_v1/science/8207/k6/SUMMARY.json`：226271 B，SHA-256 `76c61743e61b44493528a05589e7e81e6b7b851f7319b998d79c41baf8d55baf`。
- `/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/science_run_v1/science/9301/k4/SUMMARY.json`：228489 B，SHA-256 `25b3e60b4f97af330e6b4bc297e1d17a06763d652c12dcbfd8ce6b249a0eb525`。

本审没有重新拉取／解压全部 418 个 child 文件、232 个 trace 记录及其 NPZ。原父进程完整保存值重折叠、21-role／26-array 核验、原始区间形成的记录已在完整外／子 RESULT 中核接；这里的独立数学重算消费这些已保存统计量与 512 个 vertex ratio 区间，不声称重新从全部原始逐行 moment 构造了每个比率区间。

## 3. 原五门独立复算

根始终是共同 joint moment 的 entropic root，η=5；没有用 mean conditional CE 代替根。每个选中 SUMMARY 的 input_ids 与 INPUT_ORDER 完整 512 项相等且唯一；CE 完成 512 行，原 mean-before/after/delta 的五个字段逐有理数核等。

检查 root gain 的 160-bit 下端严格大于 0；reference prediction 为完整 96 维且正，Armijo RHS 精确等于 p/4；root gain 下端不小于 p/4。质量差非负、像素差与路径期望 MAC 差非正。以下十进制仅为显示；判定使用原精确整数／分母。

| 槽 | 均匀 root gain 下界 | p/4 | mean Δquality | mean Δpixel | mean ΔMAC |
|---|---:|---:|---:|---:|---:|
| 7103/k4 | 2.374489164e-10 | 5.970865825e-11 | 4.027254858e-9 | -5.761566732e-9 | -4.742005235e-7 |
| 8207/k6 | 3.633656549e-11 | 9.095197310e-12 | 7.608343373e-10 | -6.899271751e-10 | -1.223974224e-7 |
| 9301/k4 | 2.210336646e-10 | 5.552307162e-11 | 4.319728572e-9 | -4.109078591e-9 | -4.585377154e-7 |

所有七个新增槽的原五门都通过。四个更早新增槽不是被旧五门拒绝，而是被新增鲁棒像素门拒绝；这点与 child DECISION、parent trial_checks、完整 SEARCH 同时相接。

## 4. 固定 ε 四门独立复算

分布集合严格为
`(511/512) * uniform_512 + (1/512) * simplex_512`，ε=1/512，不替换成 TV 球。
对符号已统一为“应非增”的逐 context 差 d，重算
`support = (511/512)*mean(d) + max(d)/512`；
并核保存的 sum=512*mean、maximum、maximizing 索引域与 support 精确相等。质量使用负质量差，MAC／像素使用正向差。

对每个有 CE 的槽，完整读取 512 对正的 ratio lower/upper，核 lower≤upper，再独立求最大值与全部并列索引。两端必须采用同一污染权重；根下界复算 `(1-max_ratio_upper)/5`，上界复算 `(1/max_ratio_lower-1)/5`，均与保存有理数逐字值等价。该步骤没有新 exp/log。ratio 上界严格小于 1，给出根的严格正下界。

| 槽 | 鲁棒 root gain 下界 | support(−Δquality) | support(Δpixel) | support(ΔMAC) | root 最坏索引 |
|---|---:|---:|---:|---:|---:|
| 7103/k4 | 2.098692087e-10 | -3.903802026e-9 | -4.125329741e-10 | -4.297463654e-7 | 296 |
| 8207/k6 | 2.444150387e-11 | -7.008132027e-10 | -3.698526038e-11 | -4.982229185e-8 | 24 |
| 9301/k4 | 2.039070657e-10 | -4.155976756e-9 | -4.921720972e-10 | -4.164932426e-7 | 101 |

硬门最坏索引依次（MAC、负质量、像素）：7103/k4 为 (472,503,153)，8207/k6 为 (73,503,304)，9301/k4 为 (472,38,153)。索引是固定 INPUT_ORDER 中的零基位置；未把它冒充另一个数据集 ID。

数学复算还覆盖全部 7 新槽和 10 历史槽的 hard support；有 CE 的 10 槽各自完整重取 512 比率最大值。历史七个 cheap-rejected 槽的 CE／root 仍为 null，不把未评估项补为 0、false 或通过。

## 5. 24 槽顺序与全部拒绝保持

完整顺序为 k=0,…,7，每个 k 内依次 7103、8207、9301。SEARCH.cursor=24，active/failed=null；每个 seed 只在九门合取首次为 true 时停止。

- 历史 10 槽：k0 三个、k1 三个、k2 三个、8207/k3。均 source_kind=closed_previous_run、physical_attempted=false、actual_physical_work_this_run=false，保存原 decision 与旧五门 SEARCH 完全相等。
- 其中历史 7 个 cheap 拒绝仍由 mean pixel 门拒绝；原 root 与 Armijo 保持未评估。历史 3 个均值接受（7103/k2、8207/k3、9301/k2）仍保留“原五门接受”事实，但已保存的鲁棒像素 support 严格正，故新九门均拒绝。
- 实际新增次序精确为 7103/k3、9301/k3、7103/k4、8207/k4、9301/k4、8207/k5、8207/k6，与 child.trials、reservations、parent role records 同序。
- 新拒绝 4 槽：7103/k3、9301/k3、8207/k4、8207/k5；原五门与其余三个鲁棒门均 true，仅鲁棒像素门 false。
- 新接受 3 槽：7103/k4、9301/k4、8207/k6；对应按 seed 列示为 k4/k6/k4。
- 未运行 7 槽：7103/k5、9301/k5、7103/k6、9301/k6、7103/k7、8207/k7、9301/k7。均在对应 seed 首次接受之后，decision=null、physical_attempted=false。

所以 10 历史 + 7 新增 + 7 未运行 = 原 24 槽；新增 7≤14。没有先跑新槽再回补历史，也没有把旧 first-five 接受当作新 first-feasible 停止条件。

## 6. 实际工作与历史费用分列

从 child.actual_work 三 phase 逐字段求和，并与 parent.folded_work、WORK_COMPARISON 的对应实值相接；没有只看 all_checks_pass。112 个 expected/observed 对逐深比较相同，相关值另与 child 原账逐字段 join。

| 实际本轮项 | 数值 |
|---|---:|
| 新 endpoint 前向评估 | 7×512 = 3,584 |
| 见证前向检查 | 7×10 = 70 |
| 当前 reference 前向重算 | 0 |
| 本轮合计前向评估 | 3,654 |
| endpoint 注册 Linear MAC | 2,316,812,288 |
| witness 注册 Linear MAC | 783,104 |
| 本轮注册 Linear MAC 合计 | 2,317,595,392 |
| generator / actor MAC | 2,193,696,064 / 123,899,328 |
| 新 reverse API | 0 |
| 既存 upstream reverse API | 4,608 + 4,608 = 9,216 |
| 外部已闭 baseline origin | 3 个 / 1,536 行 |
| 当前新 baseline origin | 0 |
| 当前缓存 hit 行 | 3,584 |
| 当前 role 调用 / 两 bias copy | 7,315 / 14,630 |
| copy payload bytes | 5,617,920 |

历史十槽 4,303,770,112 MAC 保留在 HISTORY.original_physical_cost，未计入本轮 total；没有重跑其 CE／forward。reverse_macs 保持 null，不能由 0 新 reverse API 推得全部训练反向费用为零。以上 MAC 是既有注册线性算子成本口径，不是硬件 instruction 或 profiler 计数。

本次 child 鲁棒算术与 parent 独立算术均记录：28,819 Fraction-returning 操作、57,344 integer 操作、86,072 integer checks；分别精确等于 7×(4,117 / 8,192 / 12,296)，attempted=returned、first_failure=null，位宽最大 286／176。这些不包含 Python/GCD、JSON、IO、codec、原科学计算的全部费用。

原14槽上限、4,635,190,784最大forward MAC、7,308最大前向评估等预声明均未扩大。本轮 child science 时间 405.024086307 s、driver 至最终 identity 410.032605941 s；outer 至最终 artifacts 前 465.774845011 s。它们是各自保存的计时范围，不宣称等于 H 总墙钟。2400 child／2640 owner／3000 outer 门保留。

## 7. 恢复、证据闭合和保留限制

七 trial 均 complete/evidence_closed，failure=null、cleanup_errors=[]，restored/gradients_clean/observer_restored=true；三个 seed 清理记录无额外恢复 copy，原完整角色恢复由 parent 的全部 7 条 21-role 记录相接。child input_before/after、array_before/after、driver 与 outer 的 identity_before/after 全等。

历史、array、role 的读取／解压账均在各自 caps 内；没有首错或 cleanup failure。历史第一次 HISTORY_INPUTS 读取的 expected=null 是实际原记录，后续同路径的固定期望／观测身份与其完整 SHA 相接；未隐去该细节。

本审独立检查共 7,382 个确定性断言（selected 精算1,629；所有槽与数字顺序5,583；费用／身份／闭合170），全部满足。此数是审阅计算范围，不是新的科学资格案例数。

结论仅是固定 3 seed、512 个既有 context、96 维原候选槽、η=5、ε=1/512 分布集合的保存端点结果。仍有许多单 context 指标恶化，故不声称逐 context Pareto；没有 USPS／新域总体保证、population_error_bound、全模态训练完成、NN 全局最优或自动 adopt。所有 production_adopted/real_holdout_qualified 均为 false。原 HIA formal 未证项不因本科学结果而改变。
