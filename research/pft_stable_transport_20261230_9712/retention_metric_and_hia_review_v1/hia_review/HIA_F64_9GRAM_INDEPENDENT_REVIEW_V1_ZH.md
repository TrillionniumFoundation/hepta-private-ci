# HIA F64 9Gram：原生可用范围、性能负结果与 PFT 编辑接入缺口

## 1. 结论与审阅对象

**本版本已经形成一个有真实原生执行记录的、有限输入域上的整数 Gram 组件；本次性能目标没有达到，当前也不是 PFT、KL 或精确仿射编辑的完整原生求解器。** 两份固定输入的消费路径中位耗时分别是较快 Python bigint 基线的 **3.0708288881 倍和 3.1238138636 倍**。该负结果与原 README、30 条成本样本、10 条 FFI 窗口记录和已有独立实际审阅投影一致，不应写成“原生更快”。[S1–S4]

本审阅固定仓库 `TrillionniumFoundation/hepta-private-ci` 的提交：

- commit：`561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7`；
- parent：`403285584b976d637be036025b6874f37d40e05d`；
- tree：`ec1b0cca569729dd19468e1183937facf4ab9fa3`；
- 目录：`research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/`。

取得该目录全部 28 份公开原文件并逐份核对 UTF-8 字节数、SHA256 和 Git blob。完整阅读生成器、消费桥、两个 Python 基线、固定资格用例、冻结器、运行器、观察器、公开结果生成器、实际审阅源码及报告；对原 Core 的 3 个函数、83 个块、1227 个操作与117条边作完整静态阅读。紧凑阅读时专门保留原 JSON 中大于 JavaScript 安全整数范围的十进制字面量 `1152921504606846976 = 2^60`，没有用被浮点显示舍入的数值替代源常量。

另按实际编译版本 `Hepta/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05` 阅读字节 ABI、包装器选择器、ELF 检查器，以及 build API 的相关分支；读取并核对历史依赖 `run_full_gram.py` 的文件身份和准入/终态函数。**没有声称重审全部 55 文件编译器闭包或机器码语义。** 完整逐文件身份与实际阅读范围在 `SOURCE_IDENTITIES_AND_COVERAGE_V1.json`。[S5–S10]

本次只做源码、公开 JSON/CSV 的只读审阅与算术对账：**0 H 调用、0 原生调用、0 编译、0 Gram 求值、0 模型/数组读取、0 资格或基准重放。** 对账中的 542 项是已发表记录的身份和字段一致性检查，不是 542 项新科学资格。

## 2. “F64 9Gram”具体计算什么

设非零输入整数为

\[
Z=(-1)^s o\,2^e,\quad
o\text{ 为奇数},\quad 1\le o<2^{53},\quad
0\le e\le123,\quad \operatorname{bitlen}(o)+e\le124.
\]

零只有一个规范编码。每个输入编码为一个 little-endian u64：低 53 位是奇数尾数，接下来 7 位是移位数，第 60 位是符号，最高 3 位必须为零。实际计算的是

\[
G_{j\ell}=\sum_{r=0}^{m-1}Z_{rj}Z_{r\ell},
\qquad 1\le m\le32,\quad1\le k\le33.
\]

按本协议的实数解释 \(X=2^{-124}Z\)，得到 \(X^\top X=2^{-248}G\)。这是**从限定 dyadic 来源得到的精确整数内核**，并非任意 IEEE754 F64 运算器，也不覆盖所有 \(|Z|<2^{124}\) 的整数。比如奇数 \(2^{124}-1\) 不属于 odd53 域，资格保留了这种拒绝。[S5,S6]

输入最大 8464 B。输出工作区固定 46656 B，其中规范前缀为 44880 B：561 个符号字及每槽 9 个基数 \(2^{31}\) 的幅值 limb。剩余 222 个 u64 字是内部工作区。对实际 32×32 输入，使用 528 个上三角槽，未使用槽仍必须规范为零。导出的唯一符号是 `pft_unit_f64_gram9`；乘积和累加 helper 不对外导出。[S6,S7]

### 2.1 算术范围与正确性

静态检查未发现以下链条的算术错误：

1. 将 odd53 尾数分成 31 位低部和至多 22 位高部。四个部分乘积及进位可在 u64 中精确完成；完整乘积小于 \(2^{106}\)，所以第四个基数 \(2^{31}\) 数位小于 \(2^{13}\)。
2. 合并两个指数后按 31 作商余分解。每个非零数位的实际目标位置均在前 8 个 term limb 内；零数位被跳过，避免把无贡献的高位填充误判为越界。相邻片段的低位与前一片段高位所占 bit 不相交，因此这里的 OR 等于精确拼接。
3. 每个乘积绝对值小于 \(2^{248}\)；任意至多 32 行的带符号部分和绝对值小于 \(2^{253}\)。因此 9 limb 足够，最高 limb 严格小于 32。
4. 同号路径使用逐 limb 进位；异号路径先从高 limb 比较幅值，再用 i64 逐 limb 借位做“大减小”。中间数值范围远小于 i64 上限。幅值相等时清零并把符号置零，零没有负号编码。
5. main 先验证全部输入字，再清空输出和进入累加；配对遍历覆盖 \(j\le\ell\)，每行核对上三角计数。固定偏移及私有 helper 的入口范围由 main 产生，而不是从外部未经验证地接受。[S6,S7]

这是一项**对冻结 Core 算法及其调用前提的人工静态接受**，不是对后端任意机器码的形式化 refinement 证明。内部算术拒绝发生时，工作区可能已部分写入；不能把外部输入拒绝的“输出未改”性质推广成“所有非零状态都不写工作区”。原静态同行报告也保留了这个区别。[S8]

### 2.2 ABI 与可信边界

固定 Hepta 字节 ABI 在进入 Core 前检查 extent、非空范围的 null、地址加法溢出，以及涉及可写借用的重叠。返回 u64 的高 32 位是 ABI 状态，低 32 位是 Core 的 u32 状态；外部拒绝不进入 Core。该 ABI 的数值检查不能验证任意裸指针真的拥有合法存活分配，调用方仍必须提供活着且大小正确的分配。新运行器用两个独立、保留生命周期的 ctypes 分配，并检查整个输入、输出工作区外部和 guard。[S7,S9]

实际构建走 `build_core(..., backend="native", kind="shared")`，由 hosted Python producer 调用直接 x86-64 后端及固定 linker。实际包装器观察要求 selected owner 和 active owner 均为空，并记录正常 reference wrapper 的真实调用。因此本次**不是 HIA 自举编译器实测**。ELF 库公开身份为 71152 B、SHA256：

`93a33778547d0d1b8af9bfe3660e2c0bc4ef0755ebddede83d840f75a645fd55`。

公开库存只有一个导出及未解析导入 `abort`。ELF 检查器明确不把动态符号/段检查等同于执行正确性或全语言内存安全证明；`backend_refinement_proven=false` 保持正确。[S1,S9,S10]

## 3. 实际完成了哪些验证，证据到哪一层

|阶段|原记录的实际工作|本审阅能支持的范围|
|---|---|---|
|prepare|24 个 bigint 合成 oracle；0 native|固定用例与 oracle 生成方法、源码及公开计数|
|build|1 次新 HIA 构建；0 native|正常构建调用、依赖绑定、公开 ELF 身份与库存|
|qualification|24 成功 + 42 精确状态拒绝 = 66 native；另20 host拒绝|全部公开用例状态、拒绝分类和对应实现；不能由有限点推出任意机器码输入定理|
|actual|两输入各1 warmup+4 measured =10 native；20 bigint Gram|同输入精确结果相等、计时顺序、30条三方法样本、10个FFI窗口的公开记录|
|既有只读实际 peer|152份完整分配；2536个资格整数、5280个实际整数|已经发表的独立原字节核验结果及其源码；本轮未再次读取私有分配|

总计原记录 **76 个外部 native 调用、44 次 bigint Gram、1 次新编译**，没有重跑历史 full-Gram 或 trigram R2。76 不等于76个标量算术操作；以实际32×32形状计，每次非稀疏 Gram 最多处理 \(32\times528=16896\) 个乘积对，每个非零对还进入乘积及累加 helper。[S1,S6,S7,S11]

24 个成功用例包括最大尺寸、零、负交叉项、相消、借位/变号、高移位、最大尾数、最高 product bit、最高累加 limb、固定种子和3种未对齐组合。42 个 native 拒绝分别覆盖尺寸、长度、ABI extent/null/alias/address-wrap、保留位、非规范零、偶尾数、过大移位、尾数与移位耦合边界及最后一个字的错误。host20项另检查一般124位奇整数、布尔/浮点、workspace格式、limb、符号和返回状态。[S5,S7,S11]

**证据限制必须保留。** 本轮没有打开私有原始 B、原 native 库字节、原 wait/资源回执或分配包。公开 `RESULTS.json` 的 phase `terminal_confirmed=true` 是发布脚本写入的投影，不能单独当成我读过原 OS 回执；其支撑是已公开的 `verify_saved_phase.py`、实际 peer 源码及绑定原私有结果 SHA 的 public peer。它们检查原 H 终态、同 job、终态与结果摘要、已回收子进程、资源配置和完整输出。这里接受的是**公开来源链的一致性**，不是伪称本轮重新独立完成了那些私有读取。[S11–S13]

原私包公开身份是 899199 B / `3b6cc81969c83bb1f33b04729a9b3b528c550110faaea176abcece3f2b4e28ec`。已有 peer 报告核验299份被清单覆盖的成员、总9932621 B，另加清单本身共300个唯一ZIP成员。不要把这组保存字节量当成网络吞吐或总I/O字节计量。[S11]

## 4. 性能比较公平性与负结果

### 4.1 比较方法

两个 Python bigint 算法的原函数体、globals 和输入验证保持原字节。native路径额外承担 odd53编码、两份活分配、FFI、完整分配 guard、9-limb解码、源值范围和对角检查；这些是本消费合同实际需要的成本。所有方法共同使用同一 decimal JSON wide-output 序列化函数，并同时记录纯路径与包含序列化的时间。不能拿未检查的裸内核与已检查的 Python 输出比较。[S5,S7]

每输入每方法1次warmup，另4次测量。4轮顺序固定交错；每个 Python 对照各有2轮在native前、2轮在native后。warmup不进入median，但其调用和成本保留。两个基线在协议中预先指定，最终与其中较快者比较。两者恰好都是rowwise最优；没有从结果中删掉更强基线。[S5,S7]

### 4.2 包含共同序列化的 wall 时间

单位：毫秒；括号为4条实测样本的最小—最大值。

|固定输入|HIA native消费路径|Python rowwise|Python columnsum|HIA/较快Python中位数|
|---|---:|---:|---:|---:|
|configured_parent|4.244188（4.213141—4.378058）|1.3820985（1.363073—1.428655）|1.425755（1.393860—1.469872）|3.0708288881|
|latest_retained|4.270883（4.201279—4.386944）|1.3672015（1.353836—1.436831）|1.4160265（1.366039—1.457760）|3.1238138636|

对每一轮分别比较，HIA也都比两个对照慢；与rowwise比较的8个配对 wall 差全部为正，约2.805—3.012 ms。已重新从公开CSV/JSON核出这些数值，未进行新的计时执行。[S2–S4]

native的FFI窗口中位数为3.0206945 ms和3.033969 ms，已经分别是较快Python**完整含序列化路径**中位数的2.1856倍和2.2191倍。因此，按这些观测，仅去掉目前已经测出的Python桥接/序列化开销，仍不足以显示优势。FFI窗口包括ctypes边界、生成wrapper和内核；没有对三者单独剖析，不应把全部时间归因给某一项。[S3,S4]

在8条native测量总和中，两输入FFI所占比例约71.22%和70.88%；共同序列化占4.42%和4.40%；剩余host处理占24.35%和24.72%。4样本/输入没有统计显著性、稳定总体均值或跨硬件推广保证。分段CPU样本有零值和接近1 ms的跳变；没有公开独立时钟分辨率实测，不能把零值解释成该段没有成本。主要性能结论使用保留的 wall 记录。[S2–S4]

历史R2较慢结果仍被保留，但旧新版本不是本轮同场配对实验。可以说本次已有比例小于历史报告比例；不能据此声称已证明某项单一优化造成普遍加速。更不能把3倍较慢改写为“接近原生极限”或“已高效”。[S1]

## 5. 端到端成本：包含什么，仍缺什么

|阶段|递归回收子进程CPU秒|observer wall秒|worker峰值RSS字节|
|---|---:|---:|---:|
|prepare|0.411990|0.458515111|51961856|
|build|1.362760|1.393877303|57241600|
|qualification|0.487333|0.845541942|52256768|
|actual|0.433594|0.530778045|52359168|
|四阶段合计|2.695677|3.228712401（阶段wall相加）|不能把四个峰值相加当峰值|

另记录observer自身CPU合计0.002335680 s；后续打包单列CPU0.407228392 s、wall0.446501303 s。已有两项实际peer的CPU约0.182582809 s和0.004889135 s，属于后续审阅，不能塞入或隐去原实验成本。worker的CPU已嵌套在递归子进程CPU内，不重复相加。[S1,S11,S12]

原生中位数表不是冷启动端到端成本：源读取与SHA、ELF装载、日志/保存分配等不在单次路径计时里，但位于相应worker/supervisor的阶段成本内；新编译单列，不能静默摊掉。按本次中位数作固定成本估算，native每次已更慢且构建成本非负，故不存在靠“更多重复调用”摊出优势的正有限次数；这只是这些观测代入成本模型后的结论，不是对未来实现的性能下界。[S5,S7]

成本范围仍有明确边界：

- observer自己的时钟从main中指定位置开始，截止于finally内成本字段构造；不覆盖其启动前段、随后读取日志、写最终回执、fsync及最终stdout打印。它是命名区间成本，不能叫observer全生命周期精确总成本。
- workerCPU在成功结果最终写出前记录；递归回收层才覆盖已正常终结的worker及相关受控子进程。发布记录证明的是本次成功终态，不能凭它给未来no-handle或超时路径填“完整成本”。
- 未报告整个MCP/SSH等待、鉴权、服务端调度、完整传输I/O、物理网络、云账单或跨设备通信。阶段wall之和不是从最早请求到最后交付的一次连续秒表。
- CPU/AS/FSIZE限制是逐进程限制；协议本身不把4阶段CPU上限相加伪称进程树总配额。全工件16 MiB是写后累计与保守预留检查，不是硬文件系统配额。[S5,S7,S14]

因此，“本地计算、构建和资格有较完整的分层成本记录”是可接受描述；“完整分布式训练端到端成本已证明更低”没有证据。

## 6. 对当前 PFT / KL / 精确仿射编辑的可用性

当前精确仿射接口的比较依据是此前已独立审阅并逐字保全的 CORE_API：d≤128、m≤44、输出列≤3，输入有理数2048位、结果32768位上限；不是把本9Gram的两个私有B前缀冒充当前Pythia的H/K。[S15]

|需要的能力|本版本已提供|当前接入缺口|
|---|---|---|
|限定整数Gram|单位权重、odd53、固定缩放、最多32×33；原生消费合同和有限执行记录|新输入必须逐值通过域与来源绑定；不能把普通F64数组直接当合法packed输入|
|128维、44约束的仿射几何|可作为未来分块Gram候选组件|单次尺寸不足；尚无当前H/K/P/Y到该内核的冻结适配、cross项合并及成本记录|
|精确minnorm/repair|无|秩、可达性、线性求解、一般先验、最多6 RHS、全部原等式和F32存储残差仍由另一实现承担|
|KL候选构造|无log/exp/概率投影/最小范数lift闭环|本次0模型forward，不增加任何native margin或保持样本|
|物理先验/加权目标|仅 \(X^\top X\)|不能用单位权重结果替代任意物理度量或丢掉column分片交叉项|
|去中心化编辑|单机ROG上的组件调用|没有多物理owner通信、异步一致性、丢失恢复、合并与真实网络成本测量|
|编译器可信性|固定hosted producer、来源绑定、有限原生资格|未给全输入域后端refinement证明，也未验证whole-language自举|

尺寸不足不意味着数学上不能分块。举例：**若**128×44矩阵的所有元素已在同一exact缩放域内，可把行分成4个32行块，列分成16、16、12。每行块对3个自身组及3个两组并集计算Gram，最多24个符合现有尺寸门的调用，便可取出并求和全部对角块和交叉块。这个推导只说明一种可接线方式；没有执行、没有已冻结适配器，也没有速度收益证据。省掉跨列块项会改变 \(K^\top K\)，不能接受。

更根本的是数值域：固定 \(X=Z/2^{124}\) 要求本协议中 \(|X|<1\) 及可容纳的最小二进制指数。任意F64、很小的subnormal、任意Fraction或当前消元中的多千位有理数都不能自动装入。若采用精确列缩放，必须同时保留并在Gram和下游方程中恢复该缩放；若改行缩放，原单位度量通常会改变，不能把它当无影响预处理。[S5,S6]

这版内核也没有改变逆问题本身：即使Gram计算完全正确，有限输入/输出约束仍可能欠定；唯一最小范数代表依赖所选先验和目标。HIA能改进某个实现环节的审计性或潜在成本，不能单靠语言执行替代可识别性、端点可达性、一般知识保持或统计泛化论证。

## 7. 建议保留的状态与后续准入条件

本次可登记为：

1. **接受：** 冻结odd53/unit Gram算法的静态数学及公开来源链一致性；有限资格与两份实际输入上的相等输出记录。
2. **接受并保留负结果：** 本次完整消费路径比两个Python基线慢；性能阻断未闭合。
3. **未闭合：** 当前Pythia/KL/精确仿射的来源—数值域—分块—下游求解接线；更广位宽、加权物理目标及真实多机成本。
4. **不改旧状态：** 本组件是新的Core、编译版本和实际记录。它不解决本线程其他旧HIA UNKNOWN任务的终态，不能替代旧请求的身份恢复。
5. **未来若推进：** 先冻结同一输出合同下真正需要的新输入适配或内核改动，再评估来源、正确性与完整消费成本；不要重跑旧66/历史资格去制造“新增进度”。若只做裸FFI或不同输出格式测量，必须另列测量范围，不能覆盖本次较慢结论。

本审阅没有修改作者源、原结果、分支或任何运行环境。所有新的结果只来自已发表记录的静态阅读与算术对账。

## 8. 固定来源索引

以下链接均固定到上述commit或其实际编译commit；逐文件完整SHA256在身份清单中。

- [S1：README_ZH.md 与 RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1)
- [S2：COST_SAMPLES.csv](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/COST_SAMPLES.csv)
- [S3：NATIVE_WINDOW_COSTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/NATIVE_WINDOW_COSTS.json)
- S4：本审阅的 `PUBLIC_RECORD_RECONCILIATION_V1.json`；542项原记录身份/字段/算术对账，不调用任何原算法。
- [S5：冻结协议、profile与bigint/bridge源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/candidate)
- [S6：make_f64_unit_gram9.py 与原Core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/candidate/make_f64_unit_gram9.py)
- [S7：run_unit9.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/candidate/run_unit9.py)
- [S8：既有静态算术peer](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/independent_static_peer)
- [S9：固定Hepta字节ABI](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_native_byte_abi.py)；同commit `hia_byte_wrapper_selection.py`全文，`hia_core_api.py` 1–64、258–415行。
- [S10：固定Hepta ELF检查器](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/elf_shared_abi.py)
- [S11：既有实际字节peer及源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/independent_actual_peer)
- [S12：verify_saved_phase.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/verify_saved_phase.py)
- [S13：build_public_result.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/build_public_result.py)
- S15：此前冻结的精确仿射 `CORE_API_V1_ZH.md`，4975 B，SHA256 `7fca63f63670dd93cb2bc4d0e69870388fc38790f17428743141f5d93910be79`；未引用tree `a1e1fb467f9308c0137596bb3cf3685ef8be1d91` 中 `source/CORE_API_V1_ZH.md`，blob `e3ee94329765e483b3c0fac1645e5d278b24f78f`。原阅读和身份保全已完成，本次无仿射执行。
- [S14：observe_unit9.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/candidate/observe_unit9.py)

历史来源函数只读范围：同固定研究commit的 `hia_full_gram_native_v1/run_full_gram.py` 1–43、182–256行，SHA256 `086802974c3c61b1ef1e988de4d11b2bf0d2def19d48a74b9840629d6f57e808`。其原资格/实际均未重放。
