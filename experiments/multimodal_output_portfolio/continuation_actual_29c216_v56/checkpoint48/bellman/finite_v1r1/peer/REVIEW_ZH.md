# Bellman v1r1：完整源码同行复核与 DRAFT01 HOLD 关闭

## 1. 结论

**结论：在当前固定八个合成有限图和明确的 ROG 生命周期合同内，原 bc81 DRAFT01 的三组必须修正项已经由新源码闭合；本轮全文审阅未发现另一个确定的数学、保存 ABI 或启动阻断。可按本次精确来源进行条件性源码准入，所有数值及 runtime actual 仍为 null。**

被审源码为：

`/workspace/library-files/hepta_private_ci_29c21622_work/ndu_root/bellman_gap_finite_solver_v1r1`

- SOURCE_MANIFEST.json：2,631 B / `fc7c03507a1d90e73af101e2c3e38b1d0aaa11b88f46ebc012cc10ceff6e0fb0`。
- 完整源码 ZIP：103,843 B / `819e84c03688a4743622325b782d61f2491bd09443935f3b17038d1bc17c6837`，17 payload 加 MF 共 18 成员。
- 完整交付 ZIP：486,115 B / `08344eb4a0b11f2763161341f52e1d6d2ed81a234cea9fcc0e197875ad338cd1`，21 成员。
- READ_SAVED.py：22,940 B / `68174e30440a31620c44443d30c4971e455900f38698808547eec3797f6de536`。
- 外部 INSTALL_SOURCE.py：9,875 B / `8f388f2a7d62d0bc2f602fc3b5495067bcecbb40c5f0a0b23b307f13f86be31e`。

作者为 root 和 repo_audit；本报告为 ndu_theory_resume 的独立审阅。未运行任何作者模块、fixture、producer、reader、枚举、求根、测试、H、云、模型、native 或 Git。只做源码阅读、纸面推导、纯字节/JSON/AST/ZIP 元数据核验。本报告的条件源码结论不填入作者的 root review、install、producer、saved reader 或最终 actual 槽。

## 2. 完整读取和来源核验范围

已逐份全文读取 9 个当前 active Python 文件，共 82,104 B：

| 文件 | 本轮重点 |
|---|---|
| source/finite_control.py | own、optimal、whole 三表；完整动作 residual；q-box LP；初始 gap；策略改善；alias |
| source/finite_cases.py | 八个固定图、动作顺序、输入费用、16 原子 law 和置换 |
| source/finite_io.py | Fraction/tuple 的精确 JSON、重复键/浮点拒绝 |
| source/finite_runtime.py | 源完整性、资源、create-only 写、关闭和归档 |
| saved/verify_control.py | 独立原始矩、平方关系、交换最优性、逐字段严格类型 |
| saved/reference_enumeration.py | 另一条 160-bit 二分根及全部策略自己的子值 |
| saved/saved_registry.py | 固定 8/168/18 注册与完整 base→mutation 独立重建 |
| RUN_FINITE.py | 全部原件、旧 16 加新 2 负例、结果和失败关闭 |
| READ_SAVED.py | H 原字、源 ZIP、REQUEST、费用/数学/注册/归档全链 |

另全文读取外部安装器、BUILD_METADATA.py、README、REVISION、RESOURCE_CONTRACT、ROOT_EXECUTION、实际可审 run normal、saved normal/input/root-review 模板及作者来源差分对象。安装 normal 的整段 `-c` 原文与安装器完整相等、stdin 与 INSTALL_PACKET 全文相等；没有执行 metadata builder。完整 patch 以独立生成的字节 diff 核同，未用作者 patch 替代新旧源的比较。

READSET.json 保存全部 41 件源/交付原件的完整副本和逐件 pin。两个历史理论/DS 原文以完整字节继承核验承接上一份 peer；本次未另声称重新全文证明这些来源的所有外部结论。旧 HOLD 原文保持 17,746 B / `0ca14c2aaeb9a55d8c7f07697828e44024b35584cb933032ab1ef7896fb202d3`。

STATIC_METADATA.json 记录真实完成的 155 项元数据关系，包含：

- 原 11 payload 到新 17 payload：6 件不变、5 件变更、6 件新增、无删除；MF 另行精确比较。
- `finite_control`、`finite_cases`、`finite_io`、`reference_enumeration` 四个继承核逐字不变；两个理论来源也逐字不变。
- 旧 12 成员、新 18 成员和完整交付 21 成员 ZIP 的全集、CRC、完整 EOF 字节均与磁盘原件相等。
- 当前 10 个源 Python AST，包括 9 个 active 和 1 个 inert DS provenance；外部安装器 AST 独立检查。
- 当前源码 ZIP 的本地文件头、压缩标志、无 extra/comment、连续偏移及末尾 EOCD 均实际符合 READ_SAVED.source_bundle 的严格读取格式。
- 当前两套 NEGATIVES 常量完整相同，原 16 项原顺序保留，只追加两项 bool/Fraction 类型负例。
- 全差分与 DRAFT01_TO_V1R1.patch、PARENT_DELTA_COMPLETE.json 完全相等；完整 ACTIVE_SOURCE_VIEW 与 9 源和安装器全文相等。
- 安装原 normal 149,274 B、stdin 138,798 B 均在 1 MiB 内；嵌入 source ZIP 全字节与 819e 原档相等。模板只有声明的 pin/长度/数量替换。
- root flags 全 false；实际输入、producer/saved/install/cloud/final admission 均 null。

这些是来源/结构检查数，不是 Bellman 数学运行的关系数。

## 3. 三组旧 HOLD 的逐项关闭

### 3.1 固定注册和完整负例来源

旧版仅按 CASE00…07 读取而没有锁完整案例集合，任意错误结果的拒绝也不足以证明执行了预定变异。新 `saved_registry` 固定顺序：

| 案例 | 完整合法策略数 |
|---|---:|
| equal_stops | 36 |
| all_action_own_children | 36 |
| alias_opposite_reset | 4 |
| shared_reset | 8 |
| unreachable_local_improvement | 8 |
| reset_exact_tie | 4 |
| skew_probability | 36 |
| skew_atom_permutation | 36 |

READ_SAVED 对每一 CASE 的名字、次序、唯一性、枚举数组长度和计数作严格检查，再核总数 168 与完整来源文件集合。unknown case 不再能够通过空 semantic flags 获得该固定实验的验收。

18 个负例逐个绑定四元组 `(kind,case,input_file,base_analysis_file)`，其中 case 只能指向已经完成正例验证的对应 graph/analysis。`recreate` 从该完整 base deepcopy 后，独立写出预定变异；不调用 RUN_FINITE.negative。新 reader 对整个 `mutated_analysis` 递归严格类型比较，且先拒绝没有真实改变任何 typed 原值的假变异。随后再次调用保存验证器，并要求实际 ValueError 原因等于已保存原因。

因此“对一份无关坏结果随意记录 rejected”不能再代替预注册负例。这关闭的是完整构造来源关系，不是仅把 negative_count 从 16 改为 18。

### 3.2 bool/int/Fraction 数值别名

新增 `verify_control.exact` 先比较 type，再递归比较 dict、tuple、list；因此 False 不等于 Fraction(0)，True 不等于 Fraction(1)，普通 int 也不能冒充 Fraction。

根点的 mean、variance、radical、h/beta、law、child、square endpoints、结果值在返回前作完整 exact 对象比较。子值区间、action child/费用结果、whole/own/optimal 节点值、root prefix、q-box 的输入/目标、残差、E、初始 gap、改善策略、alias 表也使用严格比较。即使某个旧 `==` 关系先接受了 0/False 的数值相等，后续完整 exact 门仍拒绝该原件。

新增的 `bool_variance_alias` 和 `bool_radical_alias` 固定指向 equal_stops 的 own.b0.flow:U.low_point。该例原方差为 Fraction(0)、radical 为 Fraction(1)，正好覆盖旧错误条件，而不是构造一个本来就因数值不相等被拒绝的弱负例。两条来源重建与 producer 对应变异相同。

精确数学 JSON 仍拒绝所有 float/nonfinite、重复键和非规范 Fraction。H 的测量 float 只留在 LIFECYCLE/原 PROCESS/receipt，数学 RESULT 保存其 byte pin，不把元数据浮点偷带入数学等式。

### 3.3 源 ZIP、REQUEST 和实际生命周期

新 `source_bundle` 不再只信 SOURCE_ORIGINALS.zip 这个文件的 inventory pin。它完整读取该档，检查有界全集、路径、普通成员、连续本地记录、无尾随内容、CRC/EOF，核 archived MF 与 source-before 的完整 pin/files 相等，再与当前安装树逐件全文相等，并接 ROOT/SOURCE_ORIGINALS.zip 原字。其源码格式门已对当前实际冻结源档做静态逐件核对。

`SOURCE_BEFORE`、`SOURCE_AFTER` 与本次 current source_check 完整 typed 相等；source_check 自身把 MF 也纳入单链接/owner/完整字节检查，且禁止源树中的 symlink/special/额外文件。新 producer 保存的 REQUEST 必须精确为实际 normal 的 `args[3:]`、源 manifest、host=rog、provider=host、cloud=false、automatic_retry=false。

实际 H stdout 的 receipt 与磁盘 RECEIPT 分别保存原字、语义严格相等；archive 与 source manifest 均比较完整 `{bytes,sha256}`，不再只比 SHA。actual normal/start/status/全部 stream page 的原 JSON 文本保留完整 u64；退出码、fingerprint、offset/size/seen/stored、协议计数均严格 int，布尔完成门严格 bool，非有限 metadata float 拒绝。

这些关闭仍以 root 提供真实 H 原封套并核其来源为前提：本地 JSON 数学检查器不能自行证明文本来自真实服务。源码明确把 global first-run 断言留空，并允许同 key 的官方 reconciliation 对应 launched/launch_unknown→真实完整成功；没有把 replay 或未知 effect 当新运行。root 的最终原件准入仍不可省略。

## 4. 数学核心和三张子值表

当前输入是有限无环图，插入顺序规定父在前、子在后；每个 flow 完整保留 16 个不同 atom 子节点与正归一概率。所有节点含 Stop，reset 为一个后继；这些合成图没有把 400 维物理状态或真实 fuel ABI 假装为已执行输入。

固定值盒 \(K=[-1/16,1]\)，跨度 \(D=17/16\)。flow 的 h=1/4、β=1/2 给

\[
q_i=p_i\left(1-\frac{\beta(v_i-m)}{\sqrt{1+\operatorname{Var}/h}}\right),
\qquad\frac{15}{32}p_i\le q_i\le\frac{49}{32}p_i,
\qquad\sum_iq_i=1.
\]

因此在盒内可按坐标单调传播两端点。初始固定 μ=(1/2,1/2)、h0=1/2、β0=1/4 对应 \(47/128\le q_i\le81/128\)。这些盒结论不依赖某个个别名义概率较小，也不被 skew 的 1/1024 atom 破坏。

源中的三表必须区分：

1. `whole_policy_domain` 取所有合法动作 lower 的 min、upper 的 max，以逆拓扑覆盖所有策略和所有 action continuation；它是保守域证明，不是可实现策略值。
2. `own` 的所有备选动作都使用该 own-policy 表的孩子值；selected value 再按旧策略选择。
3. `optimal` 对同一最优子值表的完整动作 lower/upper 分别取 max；最大 lower 的动作没有被称为精确 argmax。

所有备份、聚合、root 扣 prefix 后的区间都要求在 K，域不满足则拒绝。whole 表可能因保守区间比真实值更宽而拒绝；这不是错误地接受一个不满足单调域的模型。共享 child 的多条入边引用同一逆拓扑表，没有用某条路径覆盖另一条。

费用顺序逐式一致：

\[
Q_{stop}=hard-emit-decision,
\]
\[
Q_{reset}=V(child)-P-decision,
\]
\[
Q_{flow}=\tfrac45\{G_{1/4,1/2}(p,V(children))-fee\}-entry-decision.
\]

根最后仅扣一次 prefix，再做固定初始 G。reset 没有额外 entry 或 4/5。八个 fixture 的 flow fee 为 4P，是合成输入合同；它们没有执行真实 DS 的 refine 费用/codec/physical records，不能借这里的数值结果宣称那些接口已准入。

保存核用原始二阶矩减均值平方，producer 用中心平方；reference 另用自己的 raw moment 与 160-bit 二分根。保存根只验 128-bit grid、两端点平方和顺序；因为 grid 和宽度 ≤2^-128，不能以一对任意粗区间替代精度要求。值盒下所有本例 reference 根的 radicand 小于4，符合独立根实现的声明域。

## 5. 全动作 residual、q-box LP 与全局 gap

对固定 own 表，各节点保存

\[
r_s^- =\max\{0,\max_aQ_a^- -V_\pi^+\},\qquad
r_s^+ =\max_aQ_a^+ -V_\pi^-.
\]

每个合法动作都存在于 `own.actions` 和 `continuation_bounds`，没有只沿 selected path 检查。上残差非负由源码明确验证，不能默默把错误负数裁到零。

flow 误差 LP 在

\[
15p_i/32\le w_i\le\min(1,49p_i/32),\qquad\sum_iw_i=1
\]

上最大化 \(\sum_iw_iE_i\)。producer 从 lower 出发按 E 递减填质量；reader 不重做这段排序贪心，而是验证完整可行向量及所有有序坐标对的交换条件：不允许同时 \(E_i>E_j,w_i<upper_i,w_j>lower_j\)。对线性目标和带上下界单纯形，若某可行向量仍能改善，改善方向可分解为从负方向坐标到正方向坐标的质量转移，必有一个此类改善交换；故检查充分。等收益坐标允许多种解，不误判为非唯一最优失败。

递推为

\[
E_s=r_s^++\max\{0,E_{resetchild},\max_{flow}\tfrac45 LP_p(E_{children})\}.
\]

Reset 系数 1，flow 系数4/5。共享子节点被各引用边正确使用，而不是误加成一个重复源变量；这里计算的是每个候选动作的最坏误差上界，控制 max 不等于所有互斥动作之和。

两个根的误差传至固定初态为

\[
B_0=\frac{81\max(E_0,E_1)+47\min(E_0,E_1)}{128}.
\]

它来自合法初始导数概率集合，不能替换成均值误差或把 μ 重新训练。最终上界取 \(\min\{B_0,\max(0,U_*^+-U_\pi^-)\}\)，下界取 \(\max(0,U_*^--U_\pi^+)\)，并显式要求区间非空。full optimum 与 own 值在整个流程中未混用。

这是固定有限图的 conditional gap。它不构成真实 encoder 信息充分性、连续 α 全局最优、shared actor 线性可实现性或真实模型 hard quality 改善的证明。

## 6. 策略改善、表示冲突和完整策略枚举

策略只在同 own-child 的新动作 lower 严格大于当前 own upper 时切换。最大 lower 的 tie 次序与 producer/reader一致；没有严格分离就保留旧动作。更新后的完整策略用自己的 children 重新求值。盒内单调性和有限 DAG 逆拓扑给该保守切换的真实非劣性；`improved.upper≥own.lower` 只是保存区间的必要一致性门，不能单独作为非劣性定理。

同 feature/mask 的节点组计算每个共同动作的最大局部 regret，再取动作 min。η 下界>0说明不能在这些节点上用一个共同动作都实现局部最优；反向结论不成立。该局部冲突也不能单独推出从指定根开始必有同样大小的损失，因为相关状态可能不可达。

`reference_enumeration` 完整枚举所有 168 张合法策略表及其每节点值、根值、初始值。feature-measurable 子类按完整 features+mask 分组，不假设是任意 5×9 线性 head。八图的策略数可直接从原动作数得到，且新 reader 固定逐案例数量，不再只看总数。

关键例子：

- alias_opposite_reset 的两个根同 features/mask，但 r0 偏好高 Stop、r1 偏好其高值 reset 子节点；完整 feature 子类枚举给全局表示损失检查。
- shared_reset 两个根都选向 b0 的 reset，误差关系明确为 `E_r0=E_r1=E_b0>0`，没有 4/5 缩小。
- unreachable_local_improvement 的局部 b0 可以严格改善，而根高 Stop 的 own/optimal 初始值完全不变；不会把“局部有严格变化”偷换成“根目标严格改善”。
- reset_exact_tie 的 Stop 与 reset 真值相等且原策略为 reset，必须保留 reset。
- skew_probability 与 skew_atom_permutation 同时置换 16 个 child 和对应概率，值及全局误差区间保持；不能只置换概率或漏第16项。

这三条数值途径的独立性是明确有限的：producer 与保存 verifier 分别实现矩/平方关系，另有 reference bisection+穷举；新进程再次运行同一保存 verifier/reference 不算第四种或第三次独立算法。

## 7. 18 个负例的语义对应

| 负例 | 改变的真实保存关系 |
|---|---|
| optimal_children_substituted | own 的 root flow 被换成 optimal-child 备份 |
| unselected_action_omitted | 删除未选 reset，破坏完整动作域 |
| residual_forged_zero | 将 root 的完整 own residual 改成零 |
| error_bound_forged_zero | 将 root E 改成零 |
| reset_discounted | 把 reset continuation 乘4/5 |
| lp_physical_law_substituted | 用名义 p 替代 q-box 最坏权重 |
| sixteenth_atom_omitted | 只保存15个 action children |
| reset_charged_entry | reset 值多扣一次 P |
| flow_tariff_moved | flow 值增加1/1000，破坏费用式 |
| invalid_square_root_lower | 根 lower 增加1/64，违反精确平方/宽度 |
| root_prefix_omitted | root value 未扣 prefix |
| request_weights_changed | 初始 low law 改成3/4、1/4 |
| encoder_conflict_erased | 清除 alias 的正 η 和冲突标志 |
| continuous_optimum_overclaimed | 将离散图结论标成连续参数最优 |
| tie_changed_old_action | 将应保留的旧 reset 改成 Stop |
| whole_policy_domain_missing | 删除 l15 的完整域记录 |
| bool_variance_alias | False 冒充 Fraction(0) |
| bool_radical_alias | True 冒充 Fraction(1) |

前16项保留原位置/案例，后2项为本次针对旧实际类型漏洞的新增源测试计划。所有负例仍尚未运行；将来的成功结论必须同时有正例验证、每份完整错误副本、对应真实拒绝记录和最终完整原件。

## 8. 源码安装、运行、保存和时限

安装器仅解包、字节核、AST、O_EXCL/fsync/完整读回，不 import 数学模块。全部源在 ROOT 创建成功后逐件 0400 保存，源目录最终 0500，已有任务根拒绝。当前源码展开总量和单件在4MiB内；安装包/normal 的真实大小已核。`-I -B -u -c` 执行安装器；两个 script 入口在 -I 下自己仅插入已固定的 source/saved 目录，未出现脚本目录不可 import 的遗漏。

root 仍为 `/home/qian-qi/HeptaRuntimeTasks/ndu-bellman-gap-finite-29c21622-v1`。文稿明确原 draft key 从未运行，故当前沿用该未执行 root 不冒充失败重试；若根后续发现已存在目录或未知 effect，当前 create-only 源会拒绝，不能通过本 peer 自动清理或换 key。

| 项目 | 安装 | producer / saved 各自 |
|---|---:|---:|
| work | 90秒 | 120秒 |
| close 上限 | 30秒 | 60秒 |
| absolute | 120秒 | 180秒 |
| CPU soft/hard | 30/45秒 | 90/120秒 |
| AS | 256MiB | 256MiB |
| H timeout | 150秒 | 210秒 |
| H memory | 512MiB | 512MiB / 1GiB |
| affinity/nice | 1 CPU / ≥15 | 1 CPU / ≥15 |

关闭期 alarm 使用 os._exit(124)，不会因捕获 TimeoutError 而失去最后硬时限；work 期异常可进入 bounded close。CPU soft 到达后仍受 hard CPU 控制。Writer 的字节预留不可退款、文件 O_EXCL、文件 fsync、目录 fsync、全文读回，archive 再逐原件核 pin；失败 prefix 取决于已经形成的耐久字节。

单件4MiB、累计32MiB、ZIP4MiB，saved producer archive 最多96成员/展开32MiB。成功 producer 精确58成员：8个控制/来源原件、32个案例原件、18个负例；FILE_INDEX 不自哈希，最后 ZIP 与 receipt 不在自身 ZIP 内。源码/参数预检、目录已存在、资源信号或 I/O 失败可能发生在内部完整原件形成前；此时只能使用真实外 H 日志，不能据缺少 FAILURE.json 宣称成功。

尤其 receipt 的写回若失败，进程会非零退出；不因内存中的 passed 旧值而满足独立 reader 的 exit0、complete/durable、stdout/磁盘receipt三方门。严格有限帽是拒绝和关闭边界，不是尚未实测的速度、峰值内存或压缩率保证。

## 9. 实际来源输入与仍须由 root 关闭的条件

saved input 的 `normal/start/status/read_pages` 必须保存原 H body 的完整 JSON 文本字符串；完整 MCP wrapper 在外部另外保全。不能把 wrapper 直接当 body，也不能经 JS Number 重新编码 u64。当前 reader 对主 normal 作完整 typed 比较并保存每个原文本 pin，完整 stdout/stderr offset/EOF 接 terminal log byte counts、sync/truncation/error 门。

saved 模板的 archive SHA、stdin、start/status/pages 均仍为空。root 必须从本次真实 producer 取得这些内容后填入，不应对占位模板直接发起执行。本报告没有填 ROOT_REVIEW flags；source/install/actual 的审定和运行由 root 单独完成。

本轮没有新增未关闭的 must-fix。旧 bc81 三组问题被当前 fc7c 源具体实现关闭，但旧源及旧 HOLD 的历史状态不改。最终结论仅为：

**ADMIT_CONDITIONAL_SOURCE_ONLY_V1R1_WITH_DRAFT01_FINDINGS_CLOSED**

尚未完成的事实包括：真实安装、有限算术 producer、完整归档收回、独立新进程保存核、任何正负例/资源耗用 actual，以及真实 DS 适配。后续 actual 若失败应保全原结果；不得由源码审阅预写数学 PASS，或把八个合成图冒作完整 DS/encoder/actor 训练实验。
