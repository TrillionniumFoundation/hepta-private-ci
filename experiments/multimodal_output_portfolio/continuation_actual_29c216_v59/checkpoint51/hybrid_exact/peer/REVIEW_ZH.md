# hybrid-jump 精确算术包：独立全文源码同行审阅

## 1. 固定对象与结论

本报告由 `runtime_hia` 独立审阅，不是作者自查。固定对象为 `ndu_theory/hybrid_jump_ndu_exact_v1`，manifest 7,628 B / `efb491f2873abac6488a8fe964781f033bf7500ee545b7add302fcfbc5d9464a`；完整源码 ZIP 286,434 B / `425d744e6dbe76f00bed7011ce1ee1998c005affbfbbb98f16c4b9204242dd37`。41 个 payload 加 manifest 共 42 成员，完整展开 1,015,268 B。原包保持不变。

**结论：HOLD，必须先修 HJ-B01 与 HJ-B02。** HJ-B01 是工作转关闭期间的真实信号重入风险；HJ-B02 是独立保存读取的两项来源关系遗漏。两者都是静态源码问题；没有执行本包，因此不是已发生的数学失败、H 失败或实际坏结果。不得将元数据核验成功替代科学或生命周期准入。

15 个活跃 Python 文件共 109,194 B 均已全文读完，包含两个入口、安装器、数学 producer、五个独立 saved 核以及全部 I/O、来源、关闭控制。外部安装器与包内安装器逐字相同。本文对生成元、有限概率支持、Q96 根证书、变换、导数和全部负例未发现另一确定必须修改的数学或字段错误。这个判断不扩大为通用求解器、真实模型或全部 OS 故障保证。

完整 64 件初始读本共 3,175,266 B 保存在 `readset/`。所有被审活跃源码、本文引用的数学文稿、固定输入、模板和 manifest 都有完整原字。历史依赖 ZIP 做完整 byte/CRC/EOF/MF 复核；历史源被保存，不代表本轮重新全文语义审阅所有历史代码。具体范围见 `READ_SCOPE.json`。

## 2. 两项必须修复

### HJ-B01：closing 标志先于有效关闭时限发布

固定文件 `source/hj_runtime.py` 为 12,327 B / `ef04121d79dd5416b271e170e1f0495c03ea85afa3fd5bfd6b1b0b76bf221b8b`。`Clock.begin_close` 第 25–31 行先执行：

```python
if not self.closing:
    self.closing=True;self.close_end=min(self.absolute_end,now+60_000_000_000)
```

两个赋值不是一个不可分割的状态发布。若 SIGALRM 或 SIGXCPU 在 `closing=True` 后、`close_end` 赋值前进入原 `work_alarm`，嵌套 `begin_close` 会跳过初始化，然后在第 30 行比较 `now >= None`。此时 hard-close 的 `setitimer` 尚未安装。外层异常处理及 finally 再次调用同一函数，也会见到这个不完整状态。

因此原文“后续 finally 或嵌套异常不能延长/丢失 first-close+60 与 entry+180”尚未由实现保证。CPU 硬限和 H 210 秒外层是额外终止层，不能把它们当成本包宣称的 180 秒关闭合同已经成立。此问题同时影响 producer 与 saved，因为共用这个控制器；与 145 个根或支持算法无关。

新独立身份应以一个始终有效、只初始化一次的关闭截止状态组织控制，保证任何可重入点都不会观察到“已关闭但截止为 None”，后续调用只能保留或缩短原截止。工作超时须先安装这一关闭保护再 raise；普通异常须在格式化错误与 I/O 前进入同一保护。保持原 120+60/180 合同，不用增加预算掩盖。必要的真实信号控制 stub 需要另获 root 执行准入，本 peer 没有运行故障注入。

### HJ-B02：producer 输入快照和 PROCESS 源身份未独立接回

固定文件 `source/hj_origin.py` 为 10,840 B / `b36e97ae294c932ff118185d5646dca48407a07eaa7996eaa411aa59a07dbf84`。

第 134 行只核 `INPUT_SNAPSHOTS_BEFORE.json` 与 `INPUT_SNAPSHOTS_AFTER.json` 原字相等；两份内容从未解析，也未核完整角色集合。producer 的真实写入形状由 `hj_runtime.py:86–101` 明确给出：恰有 `root_review` 与 `source_archive` 两个角色，每个恰有 `path / cap / pin / token / streaming_archive` 五项。其中 review cap 为 65,536 B，source cap 为 2 MiB，二者 `streaming_archive` 都是严格布尔 false。

当前 saved 路径没有把这两条记录接回原 REQUEST 中的固定路径、已归档 review/完整 source ZIP 原字、各自正确 cap、完整 token 和关闭时身份。因此两份都缺行或都为同一空对象，只要相应外层文件清单已更新，这个独立谓词仍不会指出快照关系错误。这里不是声称能够伪造 root 权威签收；外部 root collection 仍可拒绝错误原件。问题是本 consumer 自己宣称的“全部外部输入 unchanged”没有被独立语义实现。

此外第 124–133 行检查 PROCESS 资源、角色和模块时完全未读取其中 `source_manifest`。别处已经核了 manifest 和 source 原字，不能代替该保存字段本身与唯一 sha 的完整联接。

新后继应严格检查两个角色、五项字段、整数/布尔/token 类型、pin、固定路径及完整 REQUEST/归档/当前原件关系；保留 before/after 全等和现有门。PROCESS 的 source manifest 必须精确等于本包 sha。若为此新增当前 producer review 的原件读取，须显式计入读取预算并作前后关闭，不能隐式增加第三类不受界来源。

两项具体位置、修复要求和未执行的拒绝计划均在 `FINDINGS.json`。旧 efb491 不准入 H 科学，也不原位修补。

## 3. 数学与 producer 的逐层对应

### 3.1 同一固定输入，两个不同最优化问题

完整 `inputs/FIXED_CASES.json` 为 14,567 B / `c7898e7caff7f6fd9e080465306366f6a866bc31705c7f511999a64da531234a`。16 个注册案例，每例四个 h：1/16、1/64、1/256、1/1024；对应 sqrt(h) 的有理值由输入给出并平方核验。数据至多三个 bulk、三个 jump，π 严格正且归一，π·z=0，λ 严格正，hΛ<1。J=0 合法，β=0 有两个独立分支。

极限生成元的支持是正跳跃强度集合，可以为空；有限步 G+ 的支持是完整概率支持，必须非空。代码保留这个区别。C08 明确要求极限两个 jump 强度为零而四个有限步仍全支持；没有把有限/极限支持相等当成验收条件。C06 保存非负概率约束与错误 signed 扩展的严格差。

父理论 `HYBRID_THEORY.original.md` 12,028 B / `ed9a1282…` 和其完整数学 peer 已全文读。有限支持父理论 pin 为 `47d227d4…`；本包引用它不代表父旧实际被重跑。局部一致性仍只在固定有限参数、指定缩放与中心化假设下成立；四个有限 h 不构成全序列极限定理的实验替代。

### 3.2 生成元：完整 tie 前缀与符号安全的 KKT

`hj_solver.generator` 第 26–106 行按完整 r 并列组枚举所有前缀，包括空前缀。令 κ=Σπz²，M=β²−Σ不活跃 λ，A=1+κ+Σ活跃 λr²。只有 M>0 才能进入 τ²=M/A。所有 r≤0 必须活跃；对 r>0，活跃要求 Mr²<A，非活跃要求 Mr²≥A。相等归零强度，不拆并列组。

代入 η=−τz、μ=λ(1−τr) 后，N=β²−τ²，目标等于 β+Σ活跃λr−√(MA)。这条推导使用中心化约束，普通 z 分量协向量必须是 πη，不能漏 π。λ 的包络导数为 `[1−(μ/λ)²]/(2τ)`，不是 μ。源码正确区分了这两者。

saved 的 `hjr_support.gen_prefixes/generator` 独立从完整输入重核排序、并列组、每个拒绝前缀和唯一通过者；κ 用两两差式再接回原矩。它又核 N、线性项、根以及梯度交叉乘法关系，不只相信 producer 标记。

β=0 时唯一 η=0、μ=λ，值为 Σλr；没有代入含 1/τ 的公式。原稿的右 β 导数虽然有单独理论式，本有限包明确没有额外求值：保存 null，不伪称两侧光滑。

### 3.3 有限概率：两个矩实现与概率导数

`hj_solver.finite_support/finite` 第 109–151、185–225 行在每个 h 构造完整 p、v，按值的完整并列前缀计算 P、m、C、M=hβ²−(1−P)/P、H=h+C。producer 采用原一、二阶矩；`hjr_support.finite_prefixes` 独立用 `C=P⁻¹Σ(i<j)p_i p_j(v_i−v_j)²`，再核原始矩的对应。

选中坐标 q_i=p_i/P−τp_i(v_i−m)，未选坐标为零。对选中且 d≤0 的坐标直接确定严格正；d>0 时才平方比较 MP²d²<H。未选要求 d>0 且反向弱不等式。每个候选的全部坐标和拒绝理由均保留，没有用近似根挑支持。值为 m+hβ−√(MH)。

q 区间只有在精确 KKT 已成立后才与 [0,1] 取交；空交集拒绝，不能用 clip 或 renormalize 修坏候选。概率梯度 g 与值梯度 q 不是一个对象：saved 分别核 `2τg_p+(q/p)²=0`、`τ(gβ/h−1)+β=0` 及 `2τgh+(β−τ)²=0`。这里 h 偏导固定 p、v，不宣称等于 p(h)、v(h) 的全导数。

## 4. Q96 与完整概率变换的独立性

producer 的 `hj_words.Budget.root` 采用整数平方根；独立 `hjr_words.Checks.root` 不构根，只检端点整数、Q96 栅格、非负性、相邻性与端点平方。完全平方保存同一端点；非平方保存相邻下上界，平方不等式严格。保存的 radicand 必须等于独立公式，不能只核某个任意区间确实包了一个根。

仿射表示为 a+bτ。producer 用二系数乘法；saved 先做独立多项式卷积，再将 τ²=T 约去。即使 T 恰是有理平方，也核标准系数本身而不只代入一个数。因此支持、系数、根区间三层互相联接。

`hjr_relations.transform` 第 7–63 行从 q 重建 μ=q_jump/h 和 η=(q_bulk/π−1+hΣμ)/√h，独立检 Σq=1、Σπη=0。它同时核两条不同路径：

\[
D_h=\chi^2(q\Vert p^h)/h
=\frac{\sum\pi\eta^2+h(\Lambda-\sum\mu)^2}{1-h\Lambda}
+\sum(\mu-\lambda)^2/\lambda.
\]

两者须等于 β²−T。N 与 D_h 的差保留完整非负平方和表示；没有漏掉主体质量平衡项或分母。均值按完整五项与直接 q·v 比较：ā、Σπηz、Σμr、−hΣμ·ā、√hΣπηa。后两项即使渐近趋零也不能在有限 h 删除。

C06 保存 F=2−√3 与 signed 极限 3−2√2，独立区间证明差的严格下界为正；四个有限差也逐个核严格正。C08 保留有限全支持/极限零强度的正确反例。上述固定精确关系不证明真实 DS ticks、确定性 Reset、逐 token 事件或完整 HIA 浮点适用本缩放。

## 5. 全部负例与精确失败类别

`hj_producer.mutate` 和 `hjr_negative.reconstructed` 是两份独立实现。producer 保存完整原案例、完整变异结果、被改路径及前后值；saved 依据注册序号独立重建应有变异，并核输入确为非 no-op。只有专门 `Rejected` 且拒绝码完全相等才算对应反例验证成功；RuntimeError、超时、预算错误或另一个数学拒绝码不能充数。

| 例 | 完整来源案例与变异 | 必须命中的拒绝码 |
|---|---|---|
| N00 | C08 拆开生成元并列组 | GENERATOR_GROUPS |
| N01 | C06 选中 M 改为 0 | GENERATOR_CONSTANTS |
| N02 | C04 τ 两个 Q96 端点平移一格 | FINITE_TAU_ROOT |
| N03 | C04 τ radicand 增 1/1024 | FINITE_TAU_ROOT |
| N04 | C11 首个 q 仿射常数增 1/16 | FINITE_Q_AFFINE |
| N05 | C06 把精确 D_h 换为 N | EXACT_D_H |
| N06 | C12 主体分母换为 1 | BULK_DENOMINATOR |
| N07 | C11 漏掉均值 η·a 交叉项 | MEAN_CROSS_TERM |
| N08 | C10 首个 η 仿射常数变动 | TRANSFORM_ETA |
| N09 | C00 零风险的 q 作正负配对扰动 | FINITE_Q_AFFINE |
| N10 | C08 将有限 jump q 设为 0 | FINITE_Q_AFFINE |
| N11 | C06 用 signed 值替代概率约束值 | FINITE_VALUE |
| N12 | C15 删除一个原本应拒绝的前缀 | GENERATOR_PREFIXES |
| N13 | C04 将 λ 梯度错用为 μ | GENERATOR_LAMBDA_GRADIENT |
| N14 | C10 的 z 梯度漏掉 π | GENERATOR_Z_GRADIENT |
| N15 | C12 名义 p 作正负配对扰动 | FINITE_NOMINAL_LAW |

这些是纸面路径审阅，不是本 peer 实际执行了 16 个拒绝。尤其 N12 不是删一个最终无关的字段：saved 要求完整前缀记录集合，所以提前在 PREFIXES 拒绝。N10 则专门防止混淆有限与极限支持。

14 个正 β 案例各有 1 个极限点及 4 个有限点，每点 τ 根和值根各一个，共 140；C06 signed 对照另 5 个，共固定 145。两例 β=0 不构根。全部负例在首个有限点或更早的已注册门拒绝，至多另核 16×4=64 个根对，合计不超过 saved 的 290 硬帽。这个计数不宣称任意输入都固定成本。

## 6. 完整 source、正常请求和 H 原文关系

安装器只接完整 JSON/base64 source ZIP，逐成员 CRC/SHA/EOF/MF 和 AST 核查后，O_EXCL 写入新 source 树，文件 0444，目录 0555，并同步文件和父目录。它不导入候选。外部 `INSTALL_SOURCE.original.py` 与包内 6,044 B 原字相同；正式 normal 的完整 `-c` 字符串已逐字核同，不是只看 AST 或脚本名。

source ZIP 286,434 B，小于 512 KiB 安装帽；完整 stdin 382,183 B / `d63711e905e2bbf9006c9262d9a6ad0ff6a22f7e9c5c548ee65b8625c77e4888`，完整 normal 也小于 1 MiB。源码是 41 payload/42 成员而不是 payload+目录重复计数；18 个 .py AST 中包含 3 个历史 provenance 源，当前活跃只有 15 个。

producer/saved 为两个独立 H 进程，都固定 `rog`、绝对 `/usr/bin/python3`、`-I -S -B -u`、同一完整 source manifest、唯一 role key 及原始 stdin。程序不创建子进程、不碰云资源、模型、native 或旧任务输出。所有四项 root review flag 为 false；actual 与最终准入字段为空。未来必须由 root 按实际审阅和原件填写，不由本 peer 代填。

saved 先完整读取 producer archive 的 45 成员、原 report/receipt、normal/start/status/logs 和 root collection，再开始独立算术。生命周期核同一 job、完整 launch 参数和 stdin、succeeded/严格整数 exit0、无 timeout/cancel/automatic retry；两流 offset0、长度/next_offset、EOF、seen/stored 严格类型、无截断/同步错，stdout 原字等于 receipt，stderr 为空。完整 archive 的 local/central header、顺序、CRC、SHA、EOF 与 report 对应；source ZIP 与当前安装源逐成员相同，source before/after/current 相同。

原工具封套先按 `content[].text` 原文交 Python JSON 解析，整数不经 JS Number 重序列化。当前 `request_fingerprint` 被包含在完整 start 原件中，但 `lifecycle()` 没有逐字段判定它；本文只确认原字保留，不宣称该值已作额外语义绑定，也不臆造 fingerprint 算法。资源观测的某些统计字段同样是保留证据而非独立数值重算。HJ-B02 单独指出了合同明确要求但遗漏的输入/PROCESS 身份关系。

root collection 是另一份外部完整来源记录，严格比较全字段和 pins，不能用内部 RESULT.passed 替代。collection_complete、原进程 success、独立 reader success 是不同判定；本轮没有任何一个新 actual。

## 7. 上传旁路文件的准确适用范围

根已报告另一个任务 303d 的 H binary_write 会在目标目录留下 `.hepta-lock-*`。本 peer 未调用 H 或重新观察该事实，仅检查 hybrid 的源码是否有相同路径条件。

| 路径 | 当前访问方式 | 运输约束 |
|---|---|---|
| `ROOT/source_package` | `hj_io.snapshot` 对完整文件/目录作精确清单 | 只让 create-only inline installer 建树；不可把 provider 锁文件上传到这里 |
| `ROOT/inputs/*.json` | `get_original` 逐个固定角色路径完整读 | 当前不扫描目录集合，旁路锁不因名字出现而触发 exact namespace 门；目标本身仍须 owned regular/nlink1/固定 pin/token |
| `ROOT/SOURCE_ORIGINALS.zip` | 固定文件读取、ZIP 逐成员源身份核 | 不能改写源码包；root 目录旁路文件不被混入 source |
| `ROOT/producer_once_v1`、`saved_once_v1` | 自有 Writer 新建目录，按登记 written 清单归档 | 不将 H 上传原件放入运行输出目录，不把旁路锁当科学产物 |

因此，当前 hybrid 输入路线没有复现 303d 的“canonical 输入目录 exact scan 看到 provider lock”条件，不需要通过放宽 source namespace 解决。若后继加入新的精确 canonical 目录扫描，则必须采用独立上传暂存与有界 O_EXCL copy；不能凭本文当前结论默认新路线也安全。

## 8. 资源、关闭及保存范围

每角色：work120s、close最多60s、自入口绝对180s，CPU90/120s，AS256 MiB、FSIZE48 MiB、NOFILE64、CORE0、单 CPU、nice≥15；外部 H timeout210s/memory512 MiB。没有按旧大实验耗时估计本例会成功。HJ-B01 修好前，这个时限语义还不能准入；硬内存/CPU/平台终止只保已耐久前缀，不保证最终 ZIP。

源码给出固定输入的共同分母 D=3·2^16、E=3·2^13，值幅度≤4。P、m、C、T 和值根的分子分母式与 finite_support 的定义相符。512bit 是对本固定 16 例及 16 注册小变异的保守有理界；4096bit 是代码的异常拒绝帽，不是对所有帽内输入的总定义性定理。Q96 的 192bit 缩放仅作用于已界根有理数。本文核了这些代数来源和硬拒绝路径，没有实际测量运行峰值或调用 isqrt。

每个完整案例/变异强制不超过 1 MiB；完整 source ZIP 可到 2 MiB。raw Writer 用写前非退款预留，40 MiB 总帽，不把失败部分字节当退款。archive 48 MiB 单文件硬帽，在成功和异常 close 都由同一受界 fd/FSIZE 承担。归档按逐文件流复制和完整 CRC/SHA/EOF 检查，不 materialize 第二份完整 archive。

成功 producer 恰 45 成员；saved 恰 34 成员，完整读取 producer 各成员但不再嵌入整个 producer 数学 ZIP。saved 保留 parent source/REQUEST/PROCESS/WORK_STATE/输入快照/result 的原文、全 parent member pins、完整 H 原件及独立 16 案例值/16拒绝信息。失败另有 ERROR.original 与 FAILURE_PREFIX；失败清单不混成成功 45/34 清单。

每角色 40 MiB raw 与 48 MiB ZIP 是不同同时占用项，不能合称整任务 48 MiB；两个角色、安装 source 及 root 运输原件也不能被省略。原文没有宣称两角色整任务只有 48 MiB，本文不新增这一不实保证。每个数学/一般文件、整体 raw、ZIP 都有实际拒绝门；达到门必须保留 FAIL，不删案例或截断原件制造通过。

安装器 30s hard wall 的失败可能只留下 H 原日志和部分 O_EXCL 文件；并无“任何安装失败都必有完整 receipt”的保证。后继不得用改 key 盲重放替代原身份调和。正常关闭顺序是 source/input 再核、PROCESS/WORK_STATE、完整 archive/report、最后 receipt/stdout；WORK_STATE.passed=None 是归档前状态，不冒充最终关闭成功。

## 9. 独立元数据复核与读本范围

本 peer 自写 `VERIFY_METADATA_ONLY.py`，只用标准库读完整字节、JSON、ZIP 和 AST，从未导入被审模块。最终完成 1,260 项关系：64 原件与保存读本全字/原 token 未变；主包 42 成员和全 MF；两父包分别 34 与 40 成员；delivery20 成员；18 AST；全安装 inline code/base64；producer/saved normal、source pins、四 false flags；固定案例/网格/负例数量及成功文件集合；saved import 图无 producer 数学模块、无 sqrt/isqrt 调用。

首次元数据自查把安装 packet.source_manifest 错假定成 sha 字符串，实际是完整 `{bytes,sha256}` descriptor。该失败原工具返回单独保存在 `METADATA_ATTEMPT01.original.json`，只修了本 peer 的假设后重新核同完整 descriptor；被审源码未改，项目函数未运行。最终原返回是 `METADATA_FINAL.original.json`，详细关系在 134,159 B 的 `METADATA_VERIFICATION.json` / `7816c1889c0542f3801af7d11a480d50f4686ea7083b7337c694b07c27e57d55`。

这些检查数量是身份和范围证据，不是数学证明数量。数学结论来自上文完整源码/公式审阅；两项 must-fix 仍保留。三个历史 I/O 原文件和两个历史数学源 ZIP 在本轮完整保全并核 byte/AST/MF，不能据此称其全部正文又经过新一轮语义准入。

## 10. 交接与下一合法步骤

作者应保留 efb491 原包，针对 HJ-B01/HJ-B02 新建明确 task/root/key 的最小后继。完整 diff 应隔离关闭状态发布与 saved 关系修复，保持固定 16×4h、全部负例、数学源和原资源不变；新增读取或字段必须明确对应。原 input/review/normal/delivery 的身份替换须全量核对，不能只改入口文件。

后继仍须 root 全文审阅、独立差分核验，再决定是否运行有限真实控制/算术。任何 actual、性能、真实 OS 信号保证、HIA/native、训练或云声明均不由本报告授予。本 peer 的项目调用、数学候选调用、H、cloud、Git 都是 0；完整原件和本地 peer 包交给 root 保全，不操作 refs。
