# HCSN coalesced V2 实际运行独立审阅

## 结论与审计历史

本次已保存的 coalesced V2 科学实际可以按固定七维目标范围接纳：一次正常 Colab 科学执行、26 次坐标提交、29 次逻辑观测请求，对应 **5 次真实完整图观测、24 次缓存命中**。最终后验根距离上界约为 **2.2562517192767865×10⁻¹⁵**，通过原定 10⁻¹⁰ 门。完整科学子进程 CPU **2.466895 s**、wall **2.569048127999963 s**，正常 exit 0，已收集并释放资源。

独立审计的失败历史保留。第一轮唯一完整只读审计为 **749/766，failed**；17 个 false 来自审计器把包含 source_path 的三字段 manifest 整行与两字段内容身份比较。之后经 root 独立审阅准入的一次小范围元数据补核为 **62/62，通过**：其中 17 项内容身份、17 项 source_path 三方绑定均通过。第一轮源码、结果与成本没有修改或重跑，其已通过的 749 项、旧 baseline 618 项、原六组资格及任何图均未重跑。

这次实际支持“共同快照调度与完整点缓存合并后的工作减少”。它没有隔离缓存单项的因果收益，也没有测物理网络、多主机效率。外部已经存在同步两点和结构化一点的本地结果，旧 29 点异步基线不是全部已知最强对照。

**English scope.** This review replays saved rational evidence and provenance for one fixed seven-parameter HCSN target. It performs no graph, model, numerical-library, old-suite, or cloud rerun. The initial full audit remains failed at 749/766; a separately admitted metadata-only addendum closes the 17 manifest identity/path checks. Scientific, nested, preparation, provider, and audit costs remain separate.

## 1. 固定来源与实际原件

实际请求为 pft971240-hcsn-coalesced-colab-v2。科学 SOURCE_FREEZE_V2.json 为 6258 B，SHA-256：

`4ddc1df6abf4fe689d85c2d97f2f4eee4f13e53ca4b9502f6dda490c1d1eab29`

冻结名册 36 项，实际内嵌源 ZIP 41 成员、187628 B、展开 964925 B；额外成员是原 freeze 与五项 admission。source_before / source_after 均与名册一致。授权、原六组资格、root 审阅、实际入口之间的身份链通过。baseline core 到 V2 core 只改变 stamps 调度及其 profile 字符串，固定图、完整 A 和原 clean_d2 没有替换。

实际外层源为 261298 B，SHA-256：

`ae1be020b0cac80aa31b03e25e40ff0ab1651a766e657b0edc553693cf7fd02d`

审计以原模板和内嵌 ZIP 重建未压缩入口，比较原始、删注释空行版和缩排版的完整 AST、非布局 token、归档与绑定常量。最终入口在正常 262144 B 上限内，余量 846 B；数学源、归档和资源门未因格式变化而改变。

实际 **11 文件 / 540627 B**，16 个原传输 chunk 的 offset、版本、chunk SHA、完整拼接 SHA、provider manifest 和本地字节一致：

|原件|字节|SHA-256|
|---|---:|---|
|CORE_TRAJECTORY.json|349378|1d98613a370173ea0d85fa39d6d3465461d5e3b626be7adf54b559caacac6ec2|
|CACHE_TRACE.json|26357|f913e28b2c73a758735bca5444669acd8521266091a24762a6fd0427f8bc1422|
|OBSERVER_TRACE.json|16414|efcfa780ba1628c2078d291b8fc191a81e154339065d37ddd6a203632174161a|
|HCSN_PUBLIC_RESULTS.json|49814|d3478bbe07522a896b69abefb2f10770502ddff4e908e7b9dea348fd7308f33c|
|HCSN_COST.json|847|569c2e11e83c4a7a3365af628183f83c185ff4a4e35cff6580313b4f641b343b|
|BUNDLE_EXECUTION.json|28729|439ee7ecfac33d4661c64b944f7d1d69fd6d6236589953a7d93ddf1f5dd6d64b|

新审计输入为 **84 个绑定名称、80 个不同原路径**；四个归档逻辑名称对应已存在的同一原文件。84 项在完整审计前后均保持原 SHA，补核又核六份前置材料及 17 个目标文件的前后身份。语义阅读覆盖精确核心、缓存、runner、合同、绑定、端点转换、观察器和外层包装；其余所需材料核身份和来源关系，不把名册枚举等同于全仓语义审计。

## 2. 七维几何与 26 步更新

|条件|固定值|
|---|---|
|目标|原 TARGETS_ORIGINAL 中唯一 clean_d2|
|矩阵|原 7×7 预条件矩阵，49 个非零有限十进制项全部保留|
|坐标域|每个归一化坐标绝对值≤10⁻⁵|
|收缩 / 误差 / 终态门|q=3/10；ε=10⁻¹⁴；根距离≤10⁻¹⁰|
|保存值|2⁻⁴⁸ 格点，最近值、平局取偶数|
|owner / stamps|owner=k mod 7；七个 stamps 都等于 7 floor(k/7)|
|延迟与诊断|B=7，τ=6；每 13 次提交诊断|
|单次上限|130 事件、141 逻辑请求、28 真实点|

原 DESIGN 与 target 十进制字符串转为 exact Fraction。审计逐事件重建完整查询输入、带符号残差区间、加回输入 owner 坐标的 T 区间、中点、舍入值、最大端点误差、仅 owner 提交、前后状态 digest，以及全部 canonical query/reply/commit 字节。

同一七事件轮次使用同一快照。该轮当前 owner 尚未更新，所以查询快照的 owner 值恰等于最新 owner 值；审计同时核这个实例恒等式和源码确实使用查询输入的 owner 坐标。不能将此等式推广到任意陈旧分片调度。

26 次提交造成 **20 次数值变化**；零基事件 16、21、22、23、24、25 没有改变保存状态。owner 0–4 各四次，owner 5–6 各三次。182 个坐标读取的年龄为 0–4 各 28 次、5 与 6 各 21 次，最大 6。每个完整连续七提交窗口覆盖全部 owner。

所有 26 个区间、量化值和误差门按保存端点重算：总误差≤10⁻¹⁴，中点到保存值距离≤2⁻⁴⁹，坐标仍在原盒内。显式核心计数为 **2166 项算术、7600 次 number check、26 次量化、最大 748 bit Fraction**；它们不是底层机器指令数。

|诊断|后验根距离上界（显示近似）|原门|
|---|---:|---|
|13 次提交后|1.4179254020043757×10⁻⁹|未通过|
|26 次提交后|2.2562517192767865×10⁻¹⁵|通过并停止|

两次诊断的七条原始 observation residual interval、转换残差 interval、后验、先验递推、物理坐标尺度界均精确核对；先验包络与后验属于不同量，停止由后验门承担。85 条 journal 次序和完整字节一致。

原实际使用 4ddc 冻结材料里的 q 显示值 guard。审计核显示上端点加 10⁻⁷⁰ 后仍严格小于 3/10，保留其显示格式假设。外部 raw-binary q 可以按同图、A、域补强，但它是后续证明来源，不是原实际已读取的输入。

## 3. 缓存与观察覆盖

实际 key 比较完整 context/profile/graph/arithmetic/precision 的 canonical identity 字节，以及七个 exact Fraction 坐标字节。图、目标、数值库版本、80 位十进制精度 / 269 bit 内部精度、端点转换、观察器、缓存源码均在 identity 内。审计重建完整字节和长度前缀，不只按 digest 判同。

每次 miss 保存完整不可变七区间；hit 必须引用此前同完整 key 的成功 miss，payload 逐字节相同。每条逻辑请求仍生成绑定当前 observation_index 的新回复。

|miss 序号|逻辑请求序号|用途|引用该条目的 hit 数|
|---:|---:|---|---:|
|0|0|center_admission|7|
|1|8|coordinate_7|6|
|2|14|epoch_diagnostic_1|0|
|3|16|coordinate_14|6|
|4|23|coordinate_21|5|

共 29 次 lookup、5 成功 miss/插入、24 hit，零失败、回滚、驱逐或失败重试。最后诊断复用第 21 状态对应 miss：完整历史 state 21 到 state 26 每个坐标不变，诊断输入、当前状态和 payload 精确相同。仅“以前算过”或“owner 值一样”不足以接受完整诊断。

计量为 29 次 identity 序列化、29 次 input 序列化、5 次 payload 序列化、121 次显式 SHA；累计 key wire **341064 B**，新 payload **12001 B**；保留 5 entry、**70863 B canonical key/payload wire**。后者不是 Python 堆大小或网络字节。

真实观察器覆盖为 5 点、5 constructor、20 equity、20 first_hit、20 完整资产对、35 区间 / 70 端点解码。每点按 80、90、100、150 顺序，一次完整方法对；输入的精确有限十进制、来源 miss、用途、返回和 class restore 均核对。观察到 CDF 请求 600、点内新条目 150，按源码推得点内 hit 450。真实观察器自身 whole_point_cache_hits=0 与 wrapper hits=24 是不同层，未混名相加。

轨迹保存 exact dyadic Fraction 端点和转换计数，未保存本实际每个原始 _mpi_ tuple 的完整原件。本轮核保存值、派生运算和转换源码，不重跑图，也不声称重新证明 mpmath 区间实现。

## 4. 成本、逻辑字节和正常终态

科学实际限制为一 CPU affinity、512 MiB AS、CPU 210/211 s、8 MiB FSIZE、240 s child wall、180 s 内部 wall。成功 child 由 wait4 收齐，exit 0、normal_wait、无 timeout、kill 或 scientific retry。

|成本层|CPU (s)|wall (s)|范围|
|---|---:|---:|---|
|完整科学 child|2.466895|2.569048127999963|导入到最终序列化；RSS 27464 KiB|
|最后产物前 child prefix|2.345564283|2.420549264999977|完整 child 的子范围|
|core body|1.968431945|1.9735407219999388|含 oracle / journal|
|cache body|1.9246075789999988|1.9295662720002156|含真实 miss oracle|
|cache 内 oracle CPU 合计|1.9026433499999997|逐条记录另列|包含于上述嵌套成本|
|数值库导入|0.329323822|0.3739934769999991|属于 child|
|独立 outer parent prefix|0.06296043600000001|2.6204866720000837|父 wall 含等待；RSS 114576 KiB|

core、cache、oracle、child 的嵌套时间不能相加。独立父 prefix CPU 加完整 child CPU 的已测和为 **2.529855436 s**，仍不含全部 provider/controller 工作；父子 RSS 峰值不相加。

|逻辑消息|字节|
|---|---:|
|初始 context/profile 七副本|66059|
|26 query|16033|
|29 reply|81835|
|26 commit|8899|
|合计|172826|

这是单进程定义的逻辑 wire，未测物理网络。显式 child 读取 82 次、1929850 B，outer 读取 90 次、2417405 B；合计 4347255 B。归档传输、解释器内部读取、缓存页和全操作系统 I/O 不由该量覆盖。

provider 链为同一 request/digest/source 的 PLANNED→REMOTE_TERMINAL→COLLECTED，资源 released。科学 run submit 一次，runtime、kernel、release submit 各一次。已保存 controller effect elapsed 为 allocate 14.128542 s、bind 13.722904 s、submit_local 1.215941 s、run 37.6533 s、release 8.510643 s。它们包含控制与等待，不能作图 CPU 或账单；child 2.569 s 也不是完整云流程 wall。provider 总 CPU、账单及完整物理 I/O 保持未知。

## 5. 准备失败、plan 和恢复来源

|阶段|保存结果|已记录 CPU / wall (s)|
|---|---|---|
|V2 原六组资格|一次 6/6，一条 affine stub trajectory，无真实图|完整 child 0.225043 / 0.25477961000069627|
|原 builder|262933 B，超出 262144 B；未提交科学|prefix 0.076430654 / 0.07643455499965057|
|删注释空行|262840 B，仍超 696 B；未执行目标|metadata 0.043242443 / 0.044000836001941934|
|缩排压缩|261298 B，AST/token/归档一致，准备通过|metadata 0.320646019 / 0.32943362099831575|
|首次 plan|NO_READY_ACCOUNT，三个候选 ACCOUNT_OR_REQUEST_BUSY，exit 2|整 plan CPU/wall 未记录；account evaluation elapsed 0.002 s|
|新 readiness 依据后的第二次 plan|成功，随后同科学请求一次执行|完整成本未另计|

原资格 parent prefix CPU 0.057484303 s 单列。准备、资格、控制面与科学 child 范围不同，不隐藏失败，也不据这些片段宣称完整研究总成本。readiness 在本输入集只有已保存依据摘要，不冒称重新核过完整 readiness 原回执。

审计准备期间执行器重置，tmpfs 丢失。root 从保存的原 chunk 响应恢复 11 文件，SHA 不变，未重跑云/图。原 execute 完整原 stdout 字节未恢复，原 parsed result 保留；原 job 终态由正常只读再次观察到 succeeded / exit 0 / 输出完整。collect 原完整 16965 B stdout 与首 16384 B 原读取保留，同一原 job 新读取的 581 B 尾页逐字节等于原完整文本后缀。恢复后两次只读观察明确标为新读取，没有冒充丢失的旧响应。

新输入 manifest 的首次准备有一次 FileNotFoundError：把归档逻辑名 immutable_inputs 当成物理目录。此时没有写出输入 manifest、没有执行审计；随后四个逻辑名绑定到原已知文件。该准备失误保存在 AUDIT_LINEAGE_V2.json。

## 6. 两次独立只读核验，原 failed 不改写

完整审计 freeze：

`ee9b6ac003d0df7a88fc191f8e8ccc4504de1d837ee0b64cac2eecbd399a663f`

原 PEER_AUDIT_RESULTS_V2.json 为 106689 B，SHA：

`a223cac8b865908c11d6787c16489c48b8f81ea15af4350727a7ac77c5b14098`

新小补核不是把 source_path 丢掉。它硬编码 17 名称，要求行恰含 bytes、sha256、source_path；路径须同时等于显式 expected_paths 与原执行前已冻结 locator，且为原绝对、解析后、非 symlink 文件。路径门通过后才读取，再把实际内容身份同时对照 manifest 和原 input pin。六份前置文件、原失败集合、输入内部身份链和全部前后 SHA 也核验，不允许掩盖任何其他失败。

metadata freeze：

`465864c957bcaccd41b21bd85aae8d63ffeb81a6648919fcbc145e50f919aca6`

METADATA_ADDENDUM_RESULTS_V1.json 为 8014 B，SHA：

`50792f4cd6ad219e74f166bc84cccdaa21701a643a294155a581fddc98e9248d`

|独立执行|结果|完整 child CPU (s)|完整 child wall (s)|峰值 RSS (KiB)|
|---|---|---:|---:|---:|
|完整 readonly audit|749/766 failed；84/84 输入前后身份相同|0.359963|0.369218820000242|26848|
|17 条 metadata-only|62/62；17 内容身份与17路径绑定通过|0.077801|0.11459234900030424|12460|

两子进程 CPU 合计 **0.437764 s**，wall 算术和 **0.4838111690005462 s**。这不含源码编写、静态审阅、工具、恢复、归档和上传的全部成本。两次 parent prefix CPU 分别为 0.010178266 s、0.009707485 s，单列。两次正常终态，零 timeout / kill；没有新增科学图、模型、云、旧 suite 调用。

对实际的接纳依赖第一轮已通过的数学、缓存、观察、来源和成本检查，加上新补核对原 17 条内容/路径关系的闭合。原 749/766 failed 及其成本永久保留，不能写成第一轮全过。

## 7. 对照与当前研究前沿

原 Colab baseline 的 618 项审计结果只读取并绑定完整 SHA b677c8cce427c8557ad6f9637d8dde5705333a238c0fbd6b07f77faa5ba3f1a1，没有重执行：

|已记录 Colab 实际|提交|真实点|完整 child CPU (s)|完整 child wall (s)|逻辑字节|最终后验|
|---|---:|---:|---:|---:|---:|---:|
|原异步 baseline|26|29|12.715542|12.90551070500004|171103|2.2009087678650662×10⁻¹⁴|
|coalesced V2|26|5|2.466895|2.569048127999963|172826|2.2562517192767865×10⁻¹⁵|

记录的 CPU 比为 0.19400627987387406，wall 比为 0.19906597938852783；真实点少 24，逻辑字节多 1723。调度与缓存同时改变，负载未作统计控制，因此这些是两次记录的比值，不是缓存单项因果收益、统计速度估计或物理分布式扩展结果。

另有已全文阅读的独立外部静态审阅 EXTERNAL_HCSN_COMMIT_AUDIT_V1_ZH.md，20180 B、SHA 2d8b1c2a48a136afe77dc6acdcbbfb355b6495b2dff0011bbcd3e845f3d45747，覆盖四个固定提交至 e029ba61a8de688f6f6818db37c917d352f2cf4b。其本地已保存结果应列入：

|外部已有工作|新图工作|完整 child CPU (s)|完整 child wall (s)|
|---|---|---:|---:|
|raw-binary q setup|两个完整导数图，非普通点计数|5.378357|5.777305095|
|外部本地异步|29 完整严格点|21.556816|26.447008529|
|同步固定 A|2 新完整严格点|0.905547|0.918913223|
|结构化 proposal + 原门|1 新完整严格点，另有标量解析工作|1.102200|1.131408780|

同步与结构化复用已有 q/中心，setup 不是免费。它们属于外部本地环境，与本线程 Colab 不构成同硬件比较。也须保留“本次结构化新严格点更少，但完整 child CPU 高于同步”的负面记录，不能以观测点数代替整体成本。上述外部实验不计为本线程新执行或归功本线程。

外部 raw-binary q 可有条件补强同图、同 A、同域，但还依赖本次自身输入在盒内、完整缓存 key/payload、中心准入、量化与后验门。本轮核实实际侧条件；对外部 witness 只读独立报告，没有重跑其 Fraction 审计或原数值图。root 的后续接纳需单列新证明来源，保留原 freeze 和历史 display-guard 材料。

## 8. 已闭合范围与开放事项

本次把固定七维已知图上的调度、缓存、精确存储更新、观察来源、端点门、正常执行和成本相互对应起来；当前还存在更简单的同步方法这一实质对照。

此结果不从 initial input / final output 唯一识别任意大模型历史权重，没有 LLM forward、LLM 权重编辑或训练。七 owner 是单个物理进程中的逻辑角色；多主机一致性、消息故障、网络字节、吞吐与真实去中心化收益未测。本审计也没有推进或重放其他 HIA/Pythia UNKNOWN 作业。

公共交付采用 PUBLIC_DELIVERY_MANIFEST_V2.json 明确白名单；私有 locator、原 provider/恢复响应不公开。完整私包保存全部 84 绑定输入原字节、恢复来源、首轮 failed、补核、源码和 Library 记录。原件不修改，Git 由 root 统一发布。

