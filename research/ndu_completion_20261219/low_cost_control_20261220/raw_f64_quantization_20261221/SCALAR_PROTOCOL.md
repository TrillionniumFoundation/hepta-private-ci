# 原始 binary64 → RNE 定点：独立标量资格协议 v1

## 1. 阶段、来源与限制

本批新增 `scalar_codegen.py`、`scalar_reference.py`、`scalar_cases.py` 和本协议。仅静态写源、AST 和字节身份核对；不得在审阅／发布／完整冻结前 import 候选、生成 Core、编译、枚举案例或调用 native。本批不修改原量化五源、真实整数 actor 核或原始失败记录。数学依据为已发布 `THEORY_ZH.md`，SHA `cb05535f7fe5b672ad6ece7cd87529b8ccc23e192f4b3cbd566327db31e5e33a`；既有审核 `INDEPENDENT_STATIC_REVIEW_ZH.md` 的 SHA 为 `392f68c9e5e93259bd0bf3163c20c5d9c395777cc91eb99d5cd60ed9b049afaf`，`REVIEW_BINDING.json` 保留其原审核身份。

当前是独立标量内核，不包含 96 字段域、one-hot/used 关系、arm 消融、feature/r 账本、点积、动作判据或 F64 回退。不能以此声称已将真实 actor 全部移入 HIA、获得加速或证明生成质量。这里实际生成五个固定尺度导出；18 个原 profile 实际只选 s=20/24，其余三个导出也属于本标量资格的独立范围。

## 2. 固定 Core 与 ABI

尺度严格为 s∈{12,16,20,24,28}，导出名 `ndu_f64_to_fixed_s12/s16/s20/s24/s28`。每个 Core 函数 `(readbuf,mutbuf)->u32`，外部为 `(void*,u64,void*,u64)->u64`；高 32 位 ABI 状态、低 32 位 Core 状态，完整 0 才是成功。每个 borrowed extent 固定为 8 字节，输入与输出必须恰为 8 字节小端。输出为 signed i64 二补码；所有浮点输入来自原始 u64 bits，含 signaling NaN，不先作浮点装载或运算。

ABI 层先判 extent/null/地址 wrap/交叠；Core 层按 input 长度 10、output 长度 11、非有限 12、有限但 |x|>1024 的状态 13 顺序拒绝。长度 9 超过 extent，属于高位 ABI 状态 1，不是 Core 长度错误。0 长度 null 可通过 ABI 的空范围检查，但必须再被 Core 长度检查拒绝。

只有长度正确后才读取 input；非有限和幅值界在无号指数相减前处理，E=0 直接写整数 0。正规域下 r=1075−s−E≥14；r≥54 的 CFG 分支直接转零，其他分支只允许 14≤r≤53 的移位。最近偶数条件用真分支执行加一，随后 checked u64→i64、必要的 signed neg、最后 wrap 成存储字。不存在先执行非法 shift／无号下溢再 select 的路径。所有拒绝都在任何输出 store 前发生。

构建采用固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`、已核验 Linux x86_64 little-endian CPython 3.12.16 和 GNU ld 2.44。经 `build_core(...,backend='native',kind='object'/'shared',foreign_buffer_exports=五个(name,8))` 生成两产物，原 receipt、Core、ELF、linker／compiler 源身份与实际外层终态全部保存。禁止 HEPTA_HIA_* helper 选择，不修改安装／MCP／slot。此路径为 hosted direct codegen，不是自举编译。

## 3. 独立参照和不变性

`scalar_reference.reference` 先对 u64 原始字段分类，将有限值构造成完整 Fraction，再判断 |x|≤1024、调用 Fraction 的精确最近偶数舍入；不复用 Core 的 r 分界、余数 mask 或幅值位阈值。每个成功域案例另与 `round(math.ldexp(struct.unpack('<d',raw),s))` 比较；只有原始位已确认有效有限之后才进入这条 Python 浮点参照。NaN/inf／域外案例只用位和 Fraction 分类，不经过该入口。

全部调用使用 worker 自己创建并保持存活的分配。普通数学案例为两个独立 8B 区域，四周有 guards；每次记录原始 input、output、完整分配的前后字节、完整 u64 返回及参照。成功只允许改变指定 8B output；拒绝要求所有分配完全不变。不得传猜测地址、释放后的指针或他人内存。相邻和交叠 fixture 也只在自己的同一分配内形成受控切片。

## 4. 固定全部案例与数量

| 组 | 确定的构造 | 调用数 |
|---|---|---:|
| 全指数分类 | 2048 指数×F∈{0,1,2^51,2^52−1}×两符号×五尺度 | 81,920 |
| 中点及邻位 | 各 s 的 r∈[42−s,53]、正规有效数中可达的前两种 k、半整数原始幅值位±1和本身、两符号 | 1,860 |
| r=54 | 最小／最大正规有效数，两符号×五尺度 | 20 |
| 命名端点 | ±0、次正规首尾、最小正规、±1及幅值邻位、±1024及幅值邻位、±inf／sNaN／两种 qNaN | 140 |
| owned-buffer | 每尺度两种相邻成功及17个拒绝 | 95 |
| **总计** | 重复位模式保留各自案例身份，不去重 | **84,035** |

中点组逐尺度为 276/324/372/420/468。r≤51 有可达偶、奇 k；r=52 只有 k=1，r=53 只有 k=0，不虚称不可达的另一奇偶。r=53 中点下一幅值位跨入 r=54，原始位邻接仍正确。r=42−s 位于 E=1033，其半整数中点都在 1024 之外，60 个对应邻位案例应拒绝；它们不算有效域内的 RNE 验证。所有有效域内的中点案例均进入精确参照。r=54 组预期全部为 0。

数学组共 83,940 次：按定义应有 43,240 成功、80 非有限拒绝、40,620 有限域外拒绝。buffer 组 10 成功、85 拒绝：高位 extent 10、null 10、alias 15，低位 input 长度 25、output 长度 25。因此全组预期 43,250 成功、40,785 个预声明拒绝；拒绝本身不等于资格失败。这些是执行前按构造推得的计数，尚非实测。

19 个每尺度 buffer fixture 固定在 `buffer_cases()`：两种相邻、同址／两个方向一字节交叠、两个 nonempty null、两个 empty null、input/output 各0/1/7长度、两种9长度、两边同时0、sNaN input 配 output0。后两项核验长度优先级；sNaN 原始位不会因该 fixture 被浮点求值。

## 5. 后续执行门与保存要求

下一批仍须实现并独立审阅 build/worker/外层 driver；只有全部输入源和执行协议预先发布、最终 SOURCE_FREEZE 明确列出其 bytes/SHA 后，root 才能授权唯一正式执行。不得以本批 AST 或既有 437 调用替代新核资格，也不得把旧 v2 wrapper 的固定 driver 绑定静默换成此任务。独立外层必须绑定实际启动文件、全输入 freeze、真实进程 exit 和生命周期结果。

候选正式计划采用一个 worker 顺序流式记录全部 84,035 调用、CPU 60s／地址空间512MiB／禁 core dump；外层主执行180s、独立有界清理并记录 ECHILD／cleanup_incomplete，细节须在下一批源码中核对。180s 不冒称所有文件 I/O 的绝对上限。worker 每次调用前先 flush before_call，完成后保存全字节与原返回；异常 abort／timeout 不补造完成记录。

首个非预声明错误停止，保留原件，不改源补跑。保存两次构建、全部案例、计数、stdout/stderr、真实 outer/inner 终态、执行命令、UTC、耗时以及所有冻结输入前后身份。即使内部数学核已过，outer 失败或 cleanup 未闭合也不得报告整体通过。有限案例是实现资格；一般数学依据仍为原已审理论，性能与整模型集成另立合同。
