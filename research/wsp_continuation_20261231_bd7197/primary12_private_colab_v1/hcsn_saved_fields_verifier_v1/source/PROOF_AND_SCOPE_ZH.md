# 两个已保存 HCSN 字段的独立验收与固定目标读数

本稿是新验收器的源级证明，不是执行回执。旧 r2 路径任务的总状态保持 FAILED。新任务只读取已经固定身份的两个 384 B 字段，核验它们的结构、原完整 379 行及保存 slack，另读出三个固定对象的原目标值。不重新舍入、不搜索路径、不求解最优点，不调用消费者。

## 1. 原件与结论的层次

旧 r2 的失败是 ValueError/RUNTIME_AFTER_UNCHANGED。两份字段、各自 PHYSICAL_CHECK 和局部 RESULT 在该失败前已保存；局部成功不覆盖任务整体失败。新任务明确绑定旧 failure、worker terminal、outer observation、25 条原 journal 和旧源码 freeze。旧 tau=1 的两条 TRIAL_RETURN 逐字复制，保留原失败行索引、原预算 slack 与 slack 序列摘要。原记录没有保存 tau=1 的全部逐行 slack，因此新任务不声称恢复这些缺失值。

新的成功只表示：在这次独立任务自己的输入、源码、环境前后身份及外层真实退出均通过的前提下，两份既有 payload 满足下列已保存域的条件。它既不改变旧 run，也不把同一旧字段视为新候选。

17 个输入在 INPUT_REQUIREMENTS 中逐字节绑定。其中六个是既有保存域审计的原输入，另十一件是旧 r2 的字段、检查、选择记录、失败与终态。原 TRAIN 压缩字节可作为档案成员进行 CRC/SHA 核验；不重新解码其数值、标签或重建 domain。新验收依赖已认证原 journal 第 53 条 HCSN_DOMAIN 的完整系数及历史来源审计。

## 2. 二进制与有效系数

一个字段是 C-order 两行、每行 48 个小端 F32 字。新 decoder 独立按 sign/exponent/mantissa 建立精确 Fraction；拒绝 exponent=255。它接受有限正规数、次正规数与两种零，算术值可合并零，原字检查仍保留零符号。

新任务分别解码原 parent/current 与两个固定字段，共 4×96=384 字。先核两原件逐列中心对称，parent 后 24 列的两行数学值均为零。原 current 的前 24 列两行，共 48 原字，须与保存域的 original_old24_words 完全相等。

对每个 j∈{0,…,11}，后部四个位置依次为：

(24+2j,25+2j,72+2j,73+2j)。

其值必须为 (−t_j,t_j,t_j,−t_j)，t_j≥0。有效差分系数 a_j=2t_j。原 current 的 a 必须等于保存域 a0。每份候选的前 48 个受保护原字与 current 字节相等。若 halfword 的非负幅值字未变化，则对应四字必须逐字保留，包括正负零；若幅值字变化，则四字必须是原路径声明的 canonical 符号布局。除此以外不允许其他位置变化。

因此完整 96 字检查落实了原 affine 域所需的结构前提，而不是只检查 12 个抽象系数。它不会重新生成候选 bytes，也不会将保存的 tau=1/2 重新应用一次。

## 3. 完整原约束与独立 slack

保存域严格包含 379 行：

- 12 行 a_j≥0；
- 1 行原 parent 的完整加权 L1 预算；
- 354 行原 TRAIN 保护；
- 12 行原有限 halfword hull。

每行是 r_i(a)=c_i+Σ_j g_ij a_j。保存 loader 保留每行原名称、顺序、row_id、原索引、role、sign 和两条 wrong-sign 保护行；没有替换 μ、删除活跃行或改变原母锚。

对原 current anchor 重算 379 个 exact slack，并逐项与既有独立保存域审计的 ANCHOR 值核同。对两个候选分别从其实际 384 B 解码得到 a，再以前向累加顺序重算各 379 行，逐项与各原 PHYSICAL_CHECK 中的 exact hex Fraction 核同，并要求 ≥0。旧 physical checker 是反向累加；本次不调用它的函数或读取其布尔值代替计算。

比较同时核原选择记录的点、halfwords、改字索引/数量、payload SHA、预算 slack 和完整序列 SHA。任一不符先尝试保存实际/原记录，然后失败；不存在将不符解释为可接受容差的路径。总计 3×379=1137 行，不对两个旧连续最优点重新做 KKT 或 slack 算术。

保护条件的意义仍由原完整 domain 的来源决定。本次不独立重建 354 行的原训练乘积，也不宣称重新验证 RMS、真实环境 law 或 F64 消费者。

## 4. 两个目标的单位

原冻结构造文件 history/original_primary12_algebra.py 对每个后部成对列给出：

cost_j = S_(24+2j)+S_(25+2j)，

H_j = [S_(24+2j)^2+S_(25+2j)^2]/2。

这里 S 是原 RMS，严格为正。parent 的 posterior 为零；原 current/候选均使用上一节的中心对称四字布局。相对原 parent 的 posterior 差分是 (a_j,−a_j)，所以原差分口径 posterior L1 为

L(a)=Σ_j cost_j a_j。

完整原母锚预算是 old_cost+L(a)≤4。old_cost 是原前 24 列相对 parent 的固定成本，不能从 current 重置为零。新的目标 readout 用同一 old_cost 核回第 13 行 slack：4−old_cost−L(a)。

两行实际 posterior 矩阵四字的加权平方范数为

P(a)=Σ_j [2 S_even²(a_j/2)²+2 S_odd²(a_j/2)²]
    =Σ_j H_j a_j²。

原 QP 的 objective_value 是

Q(a)=½Σ_j H_j a_j²。

故 P(a)=2Q(a)。新任务的 half_aT_H_a 保持原 QP 单位；physical_posterior_squared 明确为其两倍，不把二者混写。它不添加旧前部的平方成本，也不把此 posterior 目标当作全模型范数或完整 NDU。

只对 ORIGINAL_CURRENT_ANCHOR、HCSN_L1、HCSN_L2 三个固定对象各计算一次 L 和 Q，记录 12 项 cost_j a_j、a_j²、H_j a_j² 及三个总量。两候选各对 anchor 记录 exact 差与 LOWER/EQUAL/HIGHER。下降不是新验收的隐含条件：如果原目标更高，照实报告，不重新选择候选或搜索更小的 τ。

这些是保存域权重下的读数。新 owner 不读取原 RMS 向量或从 TRAIN 重算它；因此来源足以说明原定义和保存权重的身份，不构成新的实际 RMS 重建资格。

## 5. 精确数域与有限位数

域输入只接受约分后的十进制 Fraction，分子/分母均≤4096 位。成功路径读取 37 个向量/old_cost 分量和 379×13 个行分量，共 4964 个。旧连续目标的 24 个分量不再导入算术。

有限 F32 t 的绝对值<2^128，分母至多 2^149；a=2t 的绝对值<2^129，约分分子<2^129、分母≤2^148。这些不是从经验样本推测的范围，而由 F32 格式给出。对原 anchor，还须完成其实际 F32 值与保存 a0 的相等检查后才使用此范围。

取保守整数指数：每个 g_ij a_j 的分子/分母绝对上界均可置为 2^4250。13 项以普通乘分母相加，未约分分母<2^55250，分子绝对值<13·2^55250<2^55254。中间前缀更小，因此一整行在 55300 位内；Fraction 的约分不会放大这一界。

a_j² 分子/分母可保守置于 300 位以内；H_j a_j² 可置于 4400 位以内。12 项 quadratic sum 在 52804 位以内，除以 2 最多增加一位；线性 sum 在 51004 位以内。原 old_cost 加线性总和与预算相减也在 56000 位以内。两个固定目标总量相减的交叉乘在 110000 位以内；P=2Q 只增加常数位。因此该具体表达式图的保守界严格小于 131072 位 working cap。

此界只覆盖当前有限表达式和已列前提，不证明所有任意 Fraction 代码、gcd 成本或整个 4096-bit 输入域必在给定秒数内完成。每次显式操作前后均检查期限/位数，CPU/AS/输出上限和真正外层终态仍是独立硬门。大小、时间或收尾失败只返回未完成，不推论字段数学不可行。

显式成功账：13644 个行乘、14781 个行加；36 个有效系数乘；3 个 readout 内共108乘、72加、3除；物理平方单位缩放3乘；6个目标差；3个预算加与3个预算减。计数不是对 Fraction 内部整数/gcd、解释器或 stdlib 初始化的全操作枚举。中断时 completed 只表示已经返回的前缀。

## 6. 环境修订与保管

旧 ZIP 中未置 UTF-8 标志的成员名会使 Python zipfile 使用 cp437。旧 source 的 preload 未显式加载此 codec；新源码在 metadata 和实际验收的 before-snapshot 前加载并逐 bytes/SHA 固定 encodings.cp437，另预加载 UTF-8。旧运行没有 after-runtime 原件，因此只称可复现遗漏，不能把全部历史失败原因签定为 cp437。

新 before-runtime 仍绑定解释器、已加载 module origins 和 /proc/self/maps 中的实际文件，task sources 单列；它不是完整操作系统或任意动态加载器镜像证明。验收后先持久保存 RUNTIME_AFTER.private.json，再保存 RUNTIME_DIFF.private.json，最后才比较 before==after。受控失败且已有 baseline 时，在原收尾期限内最多尝试一次同样 capture；若 capture 本身失败，保留可写出的 capture failure/prefix，不重试，不延长时间。

继续使用原 r2 的 parent/child owner、WNOWAIT 保留 PGID 身份至 killpg 后 reap、退出后日志上限、create-only 命名空间、3 MiB 原件与 archive 合并账。Root 必须先独立审新源码、完成 fresh metadata 与真实外部 exit0，再签新任务实际 admission。源码静审、内部 RESULT 或更早的局部成功均不替代此组合门。
