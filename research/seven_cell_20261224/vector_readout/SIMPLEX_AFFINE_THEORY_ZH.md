# 仿射 simplex 输出：全盒约束、联合 Q24 量化与原子拒绝

版本 R1，2026-12-25。新增独立数学切片；没有修改既有 readout、R3/R4 或其冻结结果。**全盒数学推导、Python 精确参考、实际 HIA 编译和 11 项原生测试均已完成。** 第 1–7 节保留 R0 的数学与参考检查，第 8 节记录后来实现的输出缓冲区复用算法及独立审阅。本切片保证指定仿射输出层的概率合法性，不解决完整 HCSN 状态空间、约束训练或跨任务质量问题。

## 1. 先核对现有 probability_write 的五文件

固定 HCSN head：c5bc758296329b443fce90f6ecb058b0830dc2d6，目录 tools/hcsn/probability_write_20261225。五文件均已只读核对。

| 文件 | 实际内容 | 固定 Git blob |
|---|---|---|
| PROOF_ZH.md | 配对概率目标集合、投影/线性 oracle、minimax、输出不合法反例及未实现的 QP 后续问题 | 27d1e30641380507c630f3400fde7c59edd622c0 |
| polytope.py | RowWedge 几何核心；1–32 pair；CPU FP64 | 77cfeed379309f8ed54429f28acfd2e160cc6c77 |
| check_geometry.py | 独立活动面枚举、HiGHS LP 与投影变分条件核对 | 28f8a4cdf8f72dc67dbacd0a10c25d3e1310c1ff |
| GEOMETRY_MAIN.json | 较早源版本的历史检查，4 项拒绝 | dded29086320ee9cec6066aeab999b85dc4cfb9a |
| GEOMETRY_MAIN_v6.json | 当前几何源版本的历史检查，5 项拒绝 | c528885392eb94d67d1687a4ba7dd804e31f4b21 |

当前 polytope.py 的 SHA-256 为 dcb4e8b1f7df9e06b0b2af5c01364d33c33fc5b669c943ac7cfc50b42b3ef9b7，check_geometry.py 为 303f1a3a9a90bc32cdee5476d6dc0117eec80aa0f2048b1c6ead3ad4e5ef1163；本轮按下载文本的精确 UTF-8 字节计算，均匹配 v6 记录。历史 v6 是 54 个两-pair 投影例、16 个十-pair 变分核对；本轮没有重跑这些 SciPy 实验。

RowWedge 在绝对目标的配对坐标中要求 $a_j\ge |d_j|$、$\sum a_j=1/\sqrt2$。它没有直接约束所有未来输入下的已更新仿射输出。原证明中的 $s=1/\sqrt2$、base=$(s,2)$、$\lambda=1/4$ 反例经闭式更新仍产生 $.1-\sqrt2/5<0$ 的最小预测概率。五文件没有实现严格输出约束 QP，也没有 HIA 核。

本切片改用直接概率坐标 $p_j$，不用含无理缩放的 $(a,d)$ 编码；不会自动继承原目标多面体的训练最优性或 minimax 下界。[固定原证明][old-proof] [几何核心][old-core]

## 2. 全输入盒的充要条件

令 $x\in[-1,1]^d$，$p_j(x)=b_j+\sum_k w_{jk}x_k$，有 $H$ 个输出。对这个完整盒，以下条件**充要**地保证每个输入的输出都在概率 simplex：

$$
b_j\ge\sum_k|w_{jk}|\quad(\forall j),\qquad
\sum_j b_j=1,\qquad
\sum_jw_{jk}=0\quad(\forall k).
$$

证明：第 $j$ 行在盒上的最小值是 $b_j-\|w_j\|_1$，故首项与全盒非负等价。仿射函数 $\sum_jp_j(x)$ 恒等于 1，当且仅当其常数项为 1、每个线性系数为 0；取 $x=0$ 与正负坐标方向即可得必要性。所有分量非负且和为 1，自然各自不超过 1。

这是对**完整声明盒、固定仿射模型**的结论。若实际特征只在某个较小流形上，约束可能过强；若输入越出盒、内部状态改变权重、输出非仿射，不能直接套用。合法概率也不意味着统计校准、正确分类或更小损失。H=1 时只能为常数概率 1。

## 3. 整数模型和无溢出的 accumulator

取 $Q=2^{24}$。输入 $X_k$、系数 $W_{jk}$、偏置 $B_j$ 都是整数，分别代表 $X_k/Q$、$W_{jk}/Q$、$B_j/Q$。**量化后的整数**必须满足：

$$
|X_k|\le Q,\quad B_j\ge L_j:=\sum_k|W_{jk}|,\quad
\sum_jB_j=Q,\quad\sum_jW_{jk}=0.
$$

不得仅在原浮点参数上检查这些条件，再分别舍入后假定仍成立。原始 accumulator 为

$$
A_j=QB_j+\sum_kW_{jk}X_k.
$$

直接得 $A_j\ge Q(B_j-L_j)\ge0$，且

$$
\sum_jA_j=Q^2.
$$

因此 $A_j\le Q^2$。还可对**每个中间部分和**证明同一个范围：列平衡给出
$L_j\le\sum_{\ell\ne j}L_\ell\le Q-B_j$，故从 $QB_j$ 开始加入任意项子集时，结果均在 $[Q(B_j-L_j),Q(B_j+L_j)]\subseteq[0,Q^2]$。$Q^2=2^{48}$，足够放入 signed i64。

H≤16、d≤64 的原 profile 中，即使预检暂时只知道旧编码的每系数绝对值≤8Q，一行绝对值和也至多 $512Q=2^{33}$，列和及偏置和的扫描不会溢出 i64。原始 u64 编码必须先做范围检查再减 offset/解释符号，不能对未经检验的任意字节直接取 signed absolute value。

## 4. 最大余数联合舍入

定义 $f_j=\lfloor A_j/Q\rfloor$、$r_j=A_j-Qf_j$，$0\le r_j<Q$。由于总 accumulator 为 $Q^2$，

$$
T=Q-\sum_jf_j=\frac{\sum_jr_j}{Q}
$$

是整数，$0\le T\le H-1$。按余数降序排列，相同余数按固定 head ID 升序，令 S 为前 T 个 head：

$$
Y_j=f_j+\mathbf1_{\{j\in S\}}.
$$

于是 $Y_j$ 是非负整数，$\sum_jY_j=Q$，每个 $Y_j\le Q$。当 T=0 时所有余数为 0；当 T>0 时正余数的个数严格大于 T，所以不会给零余数坐标无谓加 1。输出直接为 $Y_j/Q$，无需逐头 clip、除以观测行和或 softmax。

这不是逐头 ties-to-even；它是一个必须声明 head 顺序的联合输出协议。相同余数的确定性 tie 可能产生固定 head 偏好，不应称为无偏随机舍入。

### 4.1 逐坐标与总变差误差

相对于同一整数参数、同一整数输入的精确概率 $A_j/Q^2$，

$$
\frac{Y_j}{Q}-\frac{A_j}{Q^2}=
\begin{cases}
(Q-r_j)/Q^2,&j\in S,\\
-r_j/Q^2,&j\notin S.
\end{cases}
$$

因此每坐标绝对误差严格小于 $1/Q$。更精确地，

$$
\|Y/Q-A/Q^2\|_\infty\le\frac{H-1}{HQ},
$$

H=1 时为 0。证明令 $\alpha_j=r_j/Q$、$\sum\alpha_j=T$。未被选中的最大 $\alpha$ 至多 $T/(T+1)$。被选中的最小 $\alpha$ 至少 $1/(H-T+1)$：其前 T−1 项各至多 1，其余各不大于此值。两边均推出上述 H 相关界。

因为前 T 大余数的均值至少为全体均值，$\sum_{j\in S}\alpha_j\ge T^2/H$，从而

$$
\|Y/Q-A/Q^2\|_1
=\frac{2}{Q}\left(T-\sum_{j\in S}\alpha_j\right)
\le\frac{2T(H-T)}{HQ}
\le\frac{H}{2Q}.
$$

Q24、H=16 时，L∞ 上界为 $15/(16Q)$，L1 上界为 $8/Q=4.76837158203125\times10^{-7}$；总变差距离为 L1 的一半。两界有可达到的整数例，不只是浮点测量。

固定 floor/ceil 选择中，增加一个坐标的 L1/L2 代价都随余数增大而降低，故取最大余数最优。任何超出相邻 floor/ceil 的整数分配可通过守恒的两坐标交换改进到该集合；因此这是固定总量整数向量中的 L1/L2 最优舍入，但不等于逐头最小最大误差的独立舍入。

### 4.2 与原浮点模型的误差要另外核算

若原模型为 $(b,w)$，则同一网格输入 $x=X/Q$ 上还要加上
$e_{bj}=|B_j/Q-b_j|$ 和 $e_{wj}=\sum_k|W_{jk}/Q-w_{jk}|$。若原输入 x 本身又做 nearest 量化，额外误差最多 $L_j/(2Q^2)$。因此可用保守界

$$
|Y_j/Q-p_j(x)|<1/Q+e_{bj}+e_{wj}+L_j/(2Q^2).
$$

若 x 已在网格上，最后一项删除。不能把原模型参数投影、特征裁剪或未知归一化漂移都包含进“输出舍入误差”。

## 5. 逐参数舍入反例与可行联合构造

**丢失总概率。** 常数模型偏置
$(2/(5Q),2/(5Q),1-4/(5Q))$ 合法；分别 nearest 到 Q24 得 $(0,0,Q-1)$，总和少 1。

**保留列平衡仍可产生负概率。** 对 Q≥3，取两头两特征，
$b_1=149/(100Q)$、$b_2=1-b_1$；
第一行两个权重均 $149/(200Q)$，第二行取相反数。原实数模型满足全部条件。独立 nearest 后第一行偏置 B=1、权重 W=(1,1)；第二行仍使列和为零、偏置和为 Q，但在 X=(-Q,-Q) 时 $A_1=-Q$。只修 bias 总和不足以修复行非负。

一种有界、可复现的联合构造如下；它只说明可行量化存在，不是新训练优化器。

1. 对每列把正权重质量与负权重质量按固定 head 顺序配成非负流 $t_{abk}$，从正 head a 到负 head b。列总和为零保证配流完成；每列至多 H−1 条非零流。
2. 每条流取整数 $F_{abk}=\lfloor Qt_{abk}\rfloor$，给两端分别加减同一个 F。于是整数列和精确为零。
3. 每头属于该列的正端或负端，流下舍入只会减小该头权重绝对值和，故整数 $L_j\le Q\|w_j\|_1\le Qb_j$。
4. 对偏置 $Qb$ 另做最大余数分配，得总和 Q 的 B。由于 $B_j\ge\lfloor Qb_j\rfloor\ge L_j$，三个整数条件同时成立。

若某头某列涉及 n 条流，其该权重误差小于 n/Q（n=0 时为 0）；偏置误差小于 1/Q。原有浮点候选若未满足全盒条件，应明确拒绝或另行定义受约束拟合，不能把此构造用于悄悄改变训练目标。模型参数固定为整数时，直接精确验收即可，无需反复量化。

## 6. R0 设计分析：HIA 缓冲区与原子拒绝

只读核对的既有 UnitInterval 源固定为提交 2eed2b33ae4db3b39ca4582d0290bdaddfc18572 的 readout.hepta，blob f05e968d2138eb5f5de955f4b3a792dd24a9e590；adapter.py blob 2296e2fa09114671f1c54eeafa94c95ccd66f1df。它已经先检查全部长度、全部权重和全部输入，再进入输出循环。[旧原生源][old-readout]

新 profile 可保留这种顺序，并把全行 L1、全局 bias 和每列平衡全部放在首次写输出之前；随后扫描所有行输入，不能边读下一行边验证。形状/容量/整数约束失败时整批 outputs 不变，成功时不改超出 rows×heads 的尾部。即使 rows=0，仍可按模型协议检查参数。

无需新 scratch buffer 的最小实现：每行先求 T；输出每头 j 时重算其余各头 remainder，统计“大于 r_j，或相等且 head ID 更小”的数量 rank，rank<T 则加 1。代价为 O(RH²d)，输出之前的全 buffer 预检仍为 O(Hd+Rd)。这是可靠但有明确重算代价的方案。

若增加独立 scratch 保存每行各头 accumulator，则可以做到 O(RHd+RH²) 的计算；需要新 ABI 的容量、有效生命周期及别名约束。不能把 scratch/排序/打包的成本当零，也不必为这个小切片先改变旧冻结内核。

上述保证是**输入拒绝的原子性**：在真实有效分配、合法借用、调用期间只读数据不被并发改写、编译器实现正确的前提下，所有可能拒绝都在首次写入前完成；合法算术的范围由第 3 节排除了后续 checked overflow。它不保证进程被杀、硬件故障、非法指针或违反借用的并发写入时整块输出事务回滚。Python 参考的 sentinel 检查也不能替代原生 ABI 核对。

## 7. 实际运行的独立参考检查

新增 [simplex_reference_check.py](simplex_reference_check.py)，输出 [results/simplex_reference_check.json](results/simplex_reference_check.json)。仅 Python 标准库与 Fraction 精确有理数；没有真实数据、随机拟合或原生加载。

- 一个 q=4、H=3 的完整小整数格：153 组非负 accumulator 总和 16；每组与全部 15 个总和 4 的整数输出比较，验证质量守恒、范围、L∞/L1 界及 L1/L2 全局最优。它是有限算术核对，不是 153 个独立科研实验。
- Q24、H=16 的 L1 等号例和 L∞ 等号例，确认固定 head tie；另核对单头、one-hot 和零补量情形。
- 上述两个独立 nearest 反例真实产生总和 Q−1 和 accumulator −Q，并被严格模型条件拒绝。
- 非网格有理数三头模型经流量化后，4 个盒角加 2 个内部输入满足联合输出与显式参数误差界。
- 参考函数在最后一个输入非法或最后一个模型偏置非法时不改 sentinel，成功时保留输出尾部。没有把它标成 native atomicity 已通过。

运行命令：

    python3 simplex_reference_check.py results/simplex_reference_check.json

参考源码 SHA-256：9dff0129d61484f9eca599b09cd3b42270ef4de212cdd9462817342c70a1bae0。所有断言实际通过；证明与检查没有关闭原 HCSN 的约束训练 QP、一般状态重置或跨任务效用问题。

[old-proof]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/probability_write_20261225/PROOF_ZH.md
[old-core]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/probability_write_20261225/polytope.py
[old-readout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2eed2b33ae4db3b39ca4582d0290bdaddfc18572/research/seven_cell_20261224/vector_readout/readout.hepta

## 8. R1：输出缓冲区复用算法的独立源码审阅

本节新增具体实现审阅及对已保存原生记录的核对，不改变 R0 的参考程序和输出。本次只读源码、测试及记录，没有再次编译、重跑原生或参考测试，也没有使用真实数据。被审阅 readout_simplex.hepta 为 357 行、15,620 bytes，SHA-256：8f8ca725fb61630321c1e7d27837c18d0742bad48138e7ba31d28fff97186522。

### 8.1 联合量化与标记不变量

实际实现在全批预检后，把所有原始 $A_j$ 写入活动输出区；每行先求 $T=Q-\sum\lfloor A_j/Q\rfloor$，再反复扫描未标记项、选择最大余数，并加 $F=2^{62}$。相同余数只选择首次遇到的 head，后续使用严格 greater；升序扫描因此实现小 head ID 优先。它没有增加 scratch 参数，也没有重复矩阵前向。

因为 $0\le A_j\le Q^2=2^{48}<F$，未标记值恰小于 F，已标记值为 $F+A_j<2^{63}=2F$。最终 remainder(value,F) 精确恢复 A，division(value,F) 恰为 0 或 1，再输出 floor(A/Q)+标记。算法等价于第 4 节的最大余数法，成本为 $O(RHd+RH^2)$，复用已有 $O(RH)$ 输出空间。

outputs 在调用过程中包含 Q48 accumulator 和标记值，只在成功返回时承诺为 Q24 概率。这要求合法独占可写借用，不允许并发观察中间输出。

### 8.2 checked 运算及整批拒绝原子性

| 阶段 | 已核对的不变量 |
|---|---|
| shape / offsets | rows≤1024、1≤d≤64、1≤H≤16；weights≤8,320 bytes、inputs≤524,288 bytes、活动 outputs≤131,072 bytes；索引乘加有界 |
| valid_words / decode | 原始 weights≤16Q、inputs≤2Q；减 offset 后分别为 ±8Q、±Q，checked cast/取负安全 |
| head_nonnegative | 即使候选非法，扣除绝对值后的 margin 不低于 −520Q，远在 i64 范围内 |
| column_sum | 每列及 bias 扫描的绝对部分和≤128Q；全部行非负、bias 总 Q、列总 0 后才通过 |
| accumulate | 每个 signed 累加部分和在 [0,Q²]；最终转 u64 不会因负值失败 |
| quantize_row | 当前行尚未标记时求 floor 和≤Q，unsigned 的 Q−sum 不下溢；T≤H−1 |
| mark_largest | 已标记 m<T 项时仍有未标记项；best=heads 哨兵必被替换，实际访问 best<H；每项只标记一次 |
| finish | value<2F，取模/除法恢复 A/标记，输出加法安全；仅触及活动输出，不改容量尾部 |

全部形状、buffer 长度、原始字值、所有输入与 simplex 全局约束均在首次 store 前检查。之后没有新的数据拒绝分支，各 helper 的 checked 运算由上述不变量排除失败。因而在有效借用、输入不被并发修改及正确后端语义前提下，输入拒绝时整批输出不变。结论只针对受支持的 readout_simplex 入口，helper 不是拥有独立预检的外部接口；也不承诺进程被杀、硬件故障等情况下的事务回滚。

没有发现源码级数学、循环终止、tie、边界索引或标记重叠错误；这不代替整个编译后端的语义保持证明。

### 8.3 紧界可以直接检验真实原生入口

[实际 test_simplex.py](test_simplex.py) 使用的两个 d=1、H=16 模型都满足全部全盒条件。以下每行权重格式为 [W,B]，X 是整数 Q24。

**L1 等号例：** 全部 $B_j=Q/16$，前 8 个 $W_j=+1$，后 8 个 $W_j=-1$，取 X=Q/2。accumulator 分别为 $Q^2/16+Q/2$ 与 $Q^2/16-Q/2$；所有余数 Q/2，T=8。预期前 8 项 Y=Q/16+1，后 8 项 Y=Q/16−1。精确断言 $\sum|Y_jQ-A_j|=8Q$，即 L1=8/Q=H/(2Q)。

**L∞ 等号例：** 前 15 个 head 取 B=1、W=−1，末 head 取 B=Q−15、W=15，X=15Q/16。bias 总 Q、列总 0、每行 B≥|W|。前 15 个 accumulator 为 Q/16，末项为 $(Q-1)Q+Q/16$；所有余数 Q/16，T=1。预期 head 0 为 1、head 1–14 为 0、head 15 为 Q−1。精确断言 $\max|Y_jQ-A_j|=15Q/16$，即 L∞=15/(16Q)。

另两种等价构造也合法：L1 可取 W=±Q/16、X=8；L∞ 可取前 15 个 B=W=Q/32，末项 B=17Q/32、W=−15Q/32，X=−Q+2。它们产生相同 accumulator；本节只把前述实际测试里的模型计入已执行证据。

### 8.4 已保存执行记录的独立核对

已核对 [build receipt](results/simplex_build_v1.json)、[build execution](results/simplex_build_v1_execution.json)、[tests receipt](results/simplex_tests_v1.json) 和 [test log](results/simplex_tests_v1.stderr.txt)：首次 build exit 0，11 项 native 测试全部通过；unittest 内部为 0.855 秒，外层测试进程为 0.952524 秒，二者计时范围不同。镜像为 31,816 bytes，SHA-256 2c30b1acf9b4bb37366ecad98bd3d11e1ee50a687f25a717c548ec855c56d1c0；测试源 SHA-256 188933059885a8abc247f5455b3e81f065297736579e01df67c71e45d6c0403b。

测试源码实际覆盖 96 个合法随机模型的整数排序与 Fraction 排名双 oracle、完整 1024×64×16 形状、上述两个紧界、独立 nearest 丢质量、三个全局约束、最后输入非法的整批原子拒绝，以及真实 ABI 的 alias/null/过长分配与输出尾部。完整最大形状使用整数 oracle；没有把它误写成另一次 Fraction 全规模核对。测试没有重新训练或评分真实数据。

原参考源码 SHA-256 9dff0129…、输出 SHA-256 4e19b031… 保持原字节。此处原生合法输出的闭合不等于原 HCSN 的约束训练 QP、全状态动力学或跨任务质量已经闭合。
