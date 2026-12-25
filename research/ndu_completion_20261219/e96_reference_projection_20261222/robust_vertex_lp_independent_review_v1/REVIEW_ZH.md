# 固定 2048 行 LP 核心：独立只读审阅

## 结论与范围

本次限定审阅未发现确定的代码或数学阻断。
核读 core_review_v1 全部18件、69,801字节，以及固定 margin_simplex.py、margin_certificate.py、vertex_rows.py 三依赖；共21件、92,440字节，首末完整字节及身份核对见 READ_IDENTITIES.json。
这是源码和符号审阅。没有 import、AST、LP、Fraction程序求值、资格、gzip/NPZ解码、模型、AD、H过程派发或Git操作。
原三份 SPARSE_CHECK 只作已保存的 norm_inf/Bz 来源证据，没有重算其中有理式；旧 mixed96 CHOICE 也不作为新LP实际结果。
本结论不覆盖尚未冻结的压缩输入、输出、进程owner、完整运行时或有限资格入口，更不声称真实矩阵已经求得可行/最优结果。

主清单：SOURCE_MANIFEST.json，3053字节，SHA256 d1234f3dc781596b5b6200f2c5f6f02826651a2d3ac7e5f1e23b01de107bc9b7。
原源没有修改；本独立报告不更新其 STATIC_REVIEW.json 或任何旧结果。

## 1. 完整输入与∞盒

vertex_lp_fields.admit 固定读取2049条记录：一条原uniform_root目标g，1536条H和512条R。
它核全部96列、512个唯一整数ID及顺序、固定seed、epsilon=[1,512]、eta=5、96坐标块顺序、行号/类型/指标/符号与完整字段集合；最后以sentinel拒绝额外行。
短输入会抛出异常，由公开API保留unresolved_incomplete；不会静默减少约束数。
真实文件SHA、原ID来源、输入不可变性及压缩边界仍是后继caller责任，不能仅靠维度正确替代来源绑定。

subproblem 采用 z=y−w、0≤y,w≤1。任意这样的点都满足||z||∞≤1；反向可取y=max(z,0)、w=max(−z,0)，所以是精确等价。
均匀模式192个非负变量，严格模式再加κ共193个；没有引入L1方向预算或Bz=0/均值零等式。
硬行为(H,−H)且rhs0；根行为(−R,R)，严格模式再加κ系数1。目标(g,−g)或单独κ的符号正确。
K=||R0||1来自固定第0根行。κ≤K不缩小完整严格可行问题；K=0对应真实零根行的单独不可能边界。

## 2. 字典和Bland

字典保持 x_B=b−A x_N、目标v+c x_N，初始b非负，原点可行。
进入变量取正reduced coefficient的最小变量编号；离开按最小精确比值、再最小basic编号，符合Bland规则。
replacement、其余行的subtract_multiple、新rhs和目标常数的符号与该字典约定相符。
精确不变量保留basic互异、rhs非负、目标不降、所有行及目标不含basic变量。
终态要求所有reduced coefficient非正；原不等式对偶读取为原slack列的负reduced coefficient，且全部非负。
最后另核 objective·point=value。所有运算保持Fraction，未转F64。

不同轮重新初始化字典，活动行编号排序固定；全局完成pivot数在Work中累加，不会每轮重置20,000上限。
缺离开变量、位帽、计数帽或回调异常均抛出并形成未完成状态，不被称为原问题不可行。

## 3. 2048行扫描及稀疏支持

每个成功子问题之后，scan逐项计算全部2048个行积；H检查>0，R检查<κ（均匀模式κ=0）。
每组只选前4个违反行作为下一轮cut，但所有违反行都记录，所有行保留在完整矩阵，并在后续每轮以及独立checker中重新检查。
已满足的原行仅退出某次活动子问题，不退出原问题。

任一终态字典恰有n个非基本变量。具有非零原行对偶的原slack必为非基本，所以其支持不超过n≤193。
保留这些正对偶原行并保留全部box行，旧原始点和旧对偶仍可行且同值，故删除零对偶行不抬高或降低该轮最优值。
再加入最多16个cuts可收紧上界，活动原行数≤209，处于256帽内；加box及κ上界后不超过449行。
终轮完整扫描无违反时，点对原全部行可行，子问题对偶向未使用原行补零即成为全问题有效对偶。
独立等式门仍须通过，单凭proposal的complete不能采用最优结论。
活动集合重复、128轮用尽或任何资源失败都保持unresolved_incomplete，没有有限终止保证的冒称。

## 4. 原始／对偶同值与严格分类

均匀目标P=max g·z，H z≤0、R z≥0、||z||∞≤1。
对λ,ν≥0，v=g−Hᵀλ+Rᵀν，则g·z≤v·z≤||v||1。
checker独立重读全部记录和2048个行积，再由保存稀疏对偶构造该完整残差；只有g·z=claimed=||v||1≥0才通过。
对偶非零权必须正、原行索引严格递增且完整合法；所有固定JSON字段按类型和值比较，不把bool视为int。

严格辅助M=max κ的对偶为：
Uκ=||Rᵀν−Hᵀλ||1+K max(1−Σν,0)。
这正是z盒和κ∈[0,K]的两个支持函数。checker独立核κ=claimed=Uκ，不把maxκ称为max根收益。
K>0且Uκ=0强迫残差0、Σν≥1，否定所有R行同时严格正；K=0则由R0=0直接判定。
该结论只针对保存的一阶参考，不针对integer q+、二阶改善或完整模型。

positive_direction_verified 同时要求g·z>0和min R_i·z>0。
均匀闭松弛P>0但某根行为0时保留closed_root_optimum_strict_rows_unresolved。
P=0与严格辅助M=0有不同状态；辅助有严格根但g非正也单独标记，不强迫通用合成输入符合真实moment来源。
正最优要求||z||∞=1也是正确的：均匀问题可齐次放大；严格问题若κ<K可放大，若κ=K>0，则R0的支持界已迫使范数为1。

完整正moment来源的关系也与固定vertex_rows.py一致：
m_i^eps=(511 mbar+m_i)/512，g=Σ[m_i^eps/(512 mbar)]R_i；权重正且和1。
核心仍实际计算g·z，没有用这项来源定理跳过独立目标检查。

## 5. 九个手算有限几何

以下仅符号推导期望，不是运行结果。未执行construct或equations。

| 案例 | P | M | 独立理由 |
|---|---|---|---|
| one_axis | 1 | 1 | z1≤1且z1=1可行 |
| infinity_not_l1 | 2 | 2 | z1+z2≤2，在(1,1)取得，L1=2不构成拒绝 |
| hard_wall | 0 | 0 | z1≤0且z1≥0 |
| zero_root_row | 1 | 0 | 均匀目标可正，但R0=0令κ=0 |
| opposite_roots | 0 | 0 | z1与−z1均须非负，g=0 |
| strict_open_supremum | 3/4 | 1/2 | z1,z2≥0、z1+z2≤z3≤1；严格域不取得均匀上确界 |
| do_not_add_mean_zero | 1 | 1 | z2≥abs(z1)/512，取z2=1；额外均值等式破坏正目标 |
| last_hard_row_matters | 0 | 0 | 第1536个硬行同样强制z1≤0 |
| nondyadic_optimum | 1/3 | 1/3 | 3z1≤z2≤1，且(1/3,1)可行 |

多解情况下不应钉死一组无关坐标或某一对偶；预声明值和分类足够表达这些几何的数学意图。
“均值零后只剩0”的二维正文反例成立。嵌入96维的有限fixture只迫使前两活跃坐标为0，其余94个零系数方向仍自由；准确结论是根收益变0、没有正目标见证，不是整个96维可行集仅含零点。
这是文字解释范围，不影响当前代码或九个期望值。

## 6. 算术与失败边界

Work继承固定Arithmetic.operation的700,000,000次attempt上限，每次计算前递增attempt、每256次检查checkpoint；成功checked后才增returned。
原始矩阵有理记录最多16384位；新派生Fraction帽明确改为32768位，未悄悄沿用旧16384宣称。
新checked把实际最大位数和已检查数量先留下，超限抛Incomplete。read核十六进制规范、正分母、既约表示和有限文本长度，并有500,000条解析帽。
derived dot、norm、residual、point差、K、对偶和κ项都走新Work方法；没有把这些新派生值绕过位帽。
add实际使用两次sub，所以每个96维dot有288次注册运算，完整2048行scan为589,824次。

按字典非基本列数n、行数m逐项计，单pivot注册运算保守不超过：
m + (n+1) + (m−1)(2n+2) + 2n + 3 = 2mn+3m+n+2。
代码预声明2(m+1)(n+2)+2n+m+16更大，覆盖ratio、replacement、各行更新及目标。
但reserve事件的upper仅是对应dictionary阶段上界；它们之和不是整个API费用。subproblem形成、全扫描、终态、输入构造另在Work实际账或声明的构造/check账中。
后继caller须固定整个API及全部seed/mode的总预算，不能只累加pivot预约当作全流程工作。

比较、整数乘法临时值、GCD、内存和所有Python操作并不冒称被注册scalar计数覆盖；RESOURCE_PLAN已明确该范围。
4GiB/900s等仅为后继提案，实际输入/解压/输出/owner尚未冻结；本审不背书其足够性。
所有公开API内部异常都设complete=false和unresolved_incomplete并重新抛出；没有把帽耗尽、输入缺行或回调失败写成P=0/M=0。
需要caller保存完整主异常/cleanup和实际终态，不能将source-only核心审阅替代实际H收尾。

## 7. 采用边界

可以据本限定审阅继续薄I/O与必要有限资格源码；无需为本报告重跑任何旧任务。
仍待实际闭合：新接口有限资格、固定压缩输入/运行时/输出门、真实LP终态和独立证书验证。
即使未来精确LP通过，也还需同原参数形成F64字值、核全部实际偏移、再执行未改变的真实五门；目前没有替代这些步骤的保证。
