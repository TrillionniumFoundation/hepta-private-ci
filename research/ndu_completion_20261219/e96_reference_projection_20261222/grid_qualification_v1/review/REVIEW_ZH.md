# NDU 条件线段 20 项资格：独立只读源码审阅

## 结论与范围

本次完整静读四个新 Python、13 个其余业务文件，共 17 件、79,351 B；这 17 件首末完整读取的字节、长度和 SHA256 全部相同。未发现本范围内确定的源码阻断。
10 件旧依赖按准确路径、长度、SHA256 与此前取得并审阅的完整原文复用；不是本轮再读取全部运行环境的证明。158 个 runtime 原件本轮没有执行读取，实际准入仍由正式入口完成。
没有执行或导入候选，没有 AST、资格、H、模型、AD、LP、SMT、Native、exp/log、NPZ、外部数据、F64 候选形成或 Git 操作。以下案例结论是源码和手算预期，不是实际通过记录。

源根：/home/qian-qi/.cache/ndu-reference-actual-grid-qualification-source-282018167c22-v1
SOURCE_MANIFEST.json：2,462 B；97cd7e332ed1e5ec8e2a6a0d81109c1158c7b13beee46268fd024c17926a1cef。
原 grid_repair.py：6,127 B；80d70d8f820c36439476c96cf16a11a5bef2c36be36a93460a9a89b6bc9a4e01。
原 Work：6,869 B；c91e9302715231de5ae3a9bdfacf53a3f59b12ddfd12a682a707c351a5af5fd5。
源码作者和 Root 的实际执行职责不由本报告替代；Root 仍须绑定真实 AUTH、正常 ref 发布身份、最终 H 退出及双 EOF。

## 1. 来源、薄入口与范围收缩

ENTRY_DELTA.patch 已作为纯文本独立应用到此前完整取得的 run_saved_error.py；12 个 hunk、28 行新增、81 行删除精确重建新的 331 行入口，所有上下文逐行相等。
原 run_saved_error.py 的 SHA256 为 5614ed94824891f97d20f7d81f9dbe31447f606643b830078b129c0da224caea；新入口为 8274abb90effc5018cea61a0753db123c95c2939817bc8e0a67fcaadc8cca82d。
改动移除 actual 分支及原科学准入/TRACE 路由，只保留新的 qualification 根、回调、schema 和输出集合，并收紧 IO 帽。没有把旧资格结果改称新源通过。
BINDINGS 的 modules 顺序与入口 MODULES 完全一致：四个原 IO 依赖、原 Work、原 grid、三个新资格模块。10 个显式旧依赖共 100,641 B，全部对应已读完整原件。
依赖只包含父 manifest、grid 和纸面 oracle；不加载父理论的实际科学投影。没有读取原或未来科学 RESULT、输入矩阵、checkpoint、TRACE 或 NPZ 的业务分支。
源码执行使用已验证的完整 bytes 经 compile/exec 装入 module_from_spec 对象，保留 __file__；没有核完后另从路径重载未核代码。
源码闭包是声明业务文件及已加载模块来源；没有宣称目录对象库存，也不读取或删除 .hepta 工具控制侧件。
AUTH 要求当前 source_manifest、source_reviewed 和真实 connector 发布字段；original_H、qualification 必须均为 null。不会伪造 git 子进程 exit_code。

## 2. 固定 20 案例与手算边界

Q = 2^20 = 1,048,576。每个 intersect 夹具有完整 2,049 行：512 quality、512 negative pixel、512 negative MAC、512 strict root，再加 uniform Armijo 行。未改 root 行为 1 > 0，其余为 0 ≥ 0。
下表是预声明结果，尚未执行。

| 案例 | 独立静态核对的结果 |
|---|---|
| positive_weak | m/Q ≥ 1/2，区间 [524288,Q]，正目标选 Q |
| positive_strict | m/Q > 1/2，区间 [524289,Q]，选 Q |
| negative_weak | 1−m/Q ≥ 1/2，区间 [0,524288]，选右端 |
| negative_strict | 1−m/Q > 1/2，区间 [0,524287]，选右端 |
| zero_weak_equal | 恒等弱约束，区间 [0,Q]，选 Q |
| zero_strict_equal | 1 > 1 不可满足，正常返回 [Q+1,−1]、alpha=null |
| conflicting_bounds | m/Q ≥ 3/4 且 m/Q ≤ 1/4，正常返回空域 |
| outside_grid | m/Q ≥ 2，正常返回 [Q+1,Q] |
| negative_threshold | m/Q > −1/2，全部原网格可行 |
| constant_objective | 区间 [Q/2,Q]，目标平局选左端 Q/2 |
| input_4097_rejected | 2^4096 的位数为 4097，原输入位门拒绝，0 行完成 |
| planned_checkpoint | 7 行完成后专用 PlannedStop；保留 7 行费用 |
| numerator_4096_allowed | 2^4096−1 是合法 4096 位分子；负目标选 0 |
| denominator_4096_allowed | D=2^4096−1，1/D→2/D 的弱约束保留 [0,Q] |
| returned_16384_allowed | 原 Work.mul 返回 2^16383，位数 16384 |
| returned_16385_rejected | 原 Work.mul 检查到 2^16384 的 16385 位并拒绝 |
| missing_last_row | 2048 行拒绝为 all_conditional_rows |
| wrong_signed_kind | 拒绝错误 quality 符号标签 |
| boolean_k | type(k) is int 排除 False，不把 bool 当 k=0 |
| late_extra_field | 第 8 行多键，拒绝并保留前 7 行进度 |

18 次 intersect 包括 12 次正常返回和 6 次指定拒绝；2 次直接 Work 调用一返一拒。因此总数为 20 次 API、13 次返回、7 次指定拒绝。
12 个正常 intersect 中 9 个非空、3 个空域；空域不是全 96 维不可行证书，更不等于实际 endpoint 失败。所有物理可行、原 2048 行重算、字值形成和端点评价标志仍为 false。
两个直接 Work 例明确不声称合法 4096 位 grid 输入自然产生 16385 位结果。它们先形成两个合法因子，再走原 mul；拒绝时 Fraction attempted=3、returned=2，最大检查位数 16385 包含被拒值。

## 3. 独立 oracle 与数学覆盖

oracle 不导入 integer_row、clipped_interval 或 kind；它以原 Fraction 计算 P+alpha(C−P)，核区间两端的全部 2,049 行，并核存在的左右相邻格点至少违反一行。
所有行仍是仿射约束，所以两端可行保证其间；左右相邻格点和一维仿射交集的凸性支持整数区间边界。相邻点没有被不必要地枚举为整个 2^20 网格。
三个空域各有独立理由：严格常数相等；所需值高于两仿射端点；两对立弱约束的恒定和小于所需和。没有用被测 clipping helper 反证自己。
目标单独计算精确斜率和目标值；正斜率选右端，其余选左端，覆盖负斜率和平局。保存 alpha 与参考目标均通过原 Work.saved 按规范分数字段重新解析。
原严格 root 与弱 hard/Armijo 的区分保留；本资格不证明 required 的全段来源，不形成 RN-even 字值，不改变原 r=1/16、epsilon=1/512、eta=5 或 k=0..7。

## 4. 首错、指定拒绝与未完成传播

expected_error 限定确切类型；PlannedStop 只匹配固定消息，两个位拒绝限定原 ValueError 前缀，其余合同拒绝限定完整固定消息。
入口全局截止的 ValueError("saved_error_cooperative_deadline") 不匹配任何指定拒绝；inner_checkpoint 在专用回调之前核实际 checkpoint，API 返回后、oracle 前后、保存前后仍再次核它。
API 的任何非指定异常被保留为 fatal；若后续核验也失败，以原非指定 API 错误为首错并加 note。指定负例之后的真实超时、IO、oracle 或保存错误仍是 fatal，不因先前已命中负例而通过。
每例记录 answer、complete/partial observation、API 首错、资格错误和分开的 oracle 前后报告。7 行中断及晚字段拒绝保持 rows_built=7，不伪记完整扫描。
普通 need 和 PlannedStop 不经过 Work.reject；核验因此要求 Work.first_failure=None，同时由 observation.primary_error 保存真实错误。位帽拒绝则另核原 Work.first_failure。
每次 API 报告在后续检查之前汇总 attempted/returned。资格 finally 仍保存 oracle 和 API 账；失败的当前案例保存异常不会替换既有首错。
外层 finish 将 cleanup 与原首错分开；RESULT 已写后再遇 final inventory/deadline 错误，只能由真实非零 H/最终 stdout 判为未完成，不得仅凭 RESULT.complete 采纳。

## 5. 算术与 IO 预算

原每次 grid CAPS 不变：Fraction 16、整数 operation 100000、显式 integer check 160000，返回值位帽 16384，输入分子/分母 4096。
两次直接 Work 各 F8/int32/check128。每 API 预约 cap+1 的总和精确为 F324/int1800084/check2880276，容纳一次拒绝尝试；这不是实际耗用。
oracle 独立 F400000/int100000/check2000000。9 个非空案例每例至多 4 个完整 probe，每行 3 次 Fraction，加解析/夹具/目标后小于 222500；不与被测 API 计数混合。
原合法 grid 每行至多 16 个 integer operation；18×2049×16=590112 是行处理保守数，不把 Python 比较、gcd 内部、编码或 hash 当已登记 Fraction。
原 Work 在检查后增加 returned；16385 位乘法失败只有 attempted 增加。报告最大 checked 位数与 returned 位帽明确分开。
H 请求固定 120s、512MiB、CPU100；协作工作 80s、最终 110s。启动 free≥768MiB，持续 keep≥128MiB。没有新增 owner/子进程或无限重试。
普通读总帽 128MiB/512 次，NPZ/NPY 帽为 0。runtime 158 件共 30,395,828 B，首末 60,791,656 B；10 旧依赖总 100,641 B 与预算吻合。
启动读取检查 canonical path、regular、nlink1、同 fd/path 元数据、完整 EOF 和 SHA；关闭失败保留主错。两次 /proc/self/maps 用有界循环明确 EOF，最多各 1MiB 加 1 字节请求预约，调用/请求/实际返回分列。
新输出成功集合为 20 个 Q 文件、RUNTIME_BEFORE/AFTER、RESULT、MANIFEST，共 24 件；最终≤32 件/16MiB，单 JSON≤2MiB。保存与最终库存均完整回读，成功集合精确比较。
最后 stdout flush 后再次执行 deadline/free 门；真实 H0、完整持久/终态和 stdout/stderr EOF 是采纳条件，源码审阅不替代它。

## 6. 发布与后继范围

PUBLICATION_GROUPS 按实际文本行重新核为 428、358、221，均小于 500；实际 Git diff 行数仍由 Root 在发布时核验。
REMAINDER_NEXT 澄清 Taylor 上界对象是参考 MAC 余项，保留机器/参考配对差、梯度对应及实际 q+ 的未知桥；没有用有限点余项下界冒充全段上界。
pure-interior 是独立后继提案。本资格不自动触发该提案，也不给任何未来诊断、F64 形成、原五门或固定 epsilon 端点结论。
本次限定结论：源码层未发现确定阻断；实际 20 例结果和正式环境身份仍须 Root 的唯一执行完成。
