# 冻结32例的精确 wire 与容量界

状态：SOURCE_ONLY。以下是所钉 fixtures 的纸面上界，不是执行结果。
本稿在 degree5 参考已经独立冻结后读取候选 core，专用于资格接线；没有回改独立参考。
范围仅原10正例/22拒绝。不得将此4096位输出门推广到一般合法输入。

## 1. 共同分母和幅值

除 feasible_radius 外，十正例的 b、db、K、dK、C、dC 所有分母均整除
\[
D=3\cdot2^{63}<2^{65}.
\]
P09引入因子3，P06引入2^63。P10的dC是整数2^64-1；其radius=1/(2^64-1)
只用于候选准入，不进入返回的质量/critic计算或参考多项式。
ENTERED保存的所有输入分子/分母最多65位，包含预定R18的65位分母。

本表还直接给出 |b|,|db|,|K|,|dK|≤1，|C|≤4，|dC|<2^64。
N,Y≤4。m(t)三系数的绝对值≤8，q(t)三系数绝对值≤32，分母均整除D²。
A(t)=m(t)^T(C+t dC)m(t)的六个系数分母整除D^5，绝对值<2^77。
最后一个幅值来自每个系数至多96个项、每项质量乘积≤64、critic系数<2^64；
它是故意宽松的共同上界，未计算任何fixture。

每个真正参与除法的正q0或首阶q1写成最简t_y/s_y。则
s_y整除D²，正值≥1/D²，t_y≤32D²<2^135。
每个分支只取一个这样的t_y，最多四个。零一阶质量分支不增分母。

## 2. 独立参考所有返回字段

参考只做原输入卷积和A/q、A²/q³商式，不读取候选的后验或伴随。
逐分支分母可取以下整除上界；fixed_critic_mass_polynomial同A列。

| 字段 | 分母整除 |
|---|---|
| mass_polynomials，probability_polynomial | D² |
| critic_mass_polynomial，fixed_critic_mass_polynomial | D^5 |
| first | D^5 t_y |
| second | D^10 t_y³ |
| first_direction | D^7 t_y² |
| second_direction | D^12 t_y⁴ |

这些界也覆盖首阶新生的A2/q1、A2²/q1³；零一阶分支四个量均0。
跨所有分支的两矩、两方向、variance及variance_direction都被
\[
D^{12}\prod_y t_y^4 < 2^{2940}
\]
覆盖。原因是mean分母只需D^5Πt，mean_direction只需D^7Πt²，
所以它们在variance方向中的乘积只需D^12Πt³，不能误将整个共同分母平方。

由|A_k|<2^77、|q_k|≤32、1/q≤D²<2^130直接界定各商式：
二阶矩方向的未除分子<2^162，四次逆q给<2^520；再加四分支汇总仍<2^684。
全部参考中间和返回幅值统一取<2^700，故规范分子、分母位长均≤3640。
这比一般输入的459736位上界窄，原因是本节使用固定fixture的共同分母。

## 3. 候选每个返回字段

令每分支S_y=D²t_y。普通后验或首阶新生后验的分母整除S_y。
候选用原C的真实二次式；不从调用者 supplied gradient 推论。

| 返回字段 | 分母整除 | 幅值依据 |
|---|---|---|
| mass、mass_direction、probability、probability_direction | D² | 质量系数界 |
| posterior、birth_posterior | D²t_y | 概率单纯形 |
| belief_gradient | D³t_y | 每坐标在[-8,0] |
| critic_value、birth_critic_value、critic_explicit_direction | D^5t_y² | |v|≤4，|r|<2^64 |
| mass_adjoint_first | D^5t_y² | g-v，由Euler恒等式 |
| mass_adjoint_second | D^10t_y⁴ | 2vg-3v² |
| first、first_direction、first_mass_direction、first_critic_direction | D^7t_y² | qv及方向分解 |
| second、second_direction、second_mass_direction、second_critic_direction | D^12t_y⁴ | qv²及方向分解 |

全局mean及mean_direction的分母可取D^7Πt²；将它们相乘后，variance与其方向
连同所有其他返回Fraction均被
\[
D^{14}\prod_y t_y^4 <2^{3070}
\]
覆盖。用|dm_j|≤8、|g|≤8、|v|≤4、|r|<2^64，所有返回幅值统一取<2^80：
例如|psi1|≤12，|psi2|≤128，四项质量方向和及q r、2v q r均满足该宽界。
因此所有候选返回的规范Fraction位长≤3150。None、字符串和Work不属于Fraction。

Work的八类计数、attempt、branch数和时钟整数使用单独256位metadata门；
结果scope/authority固定，未知physical_calibration与full_host_cost为null。
异常不含部分SensitivityResult；预定拒绝的原输入最多65位，Work依原对象保留。

## 4. wire门为何是4096

取4096，大于候选3150与参考3640，以及65位拒绝输入。
原候选/reference内部524288位算术门完全不改。wire门只约束固定资格证据；
若返回越界，该资格失败并保留原错误，不截断Fraction、不缩放值、不放宽门重跑。
每个Fraction编码为带符号十六进制分子和正十六进制分母，避免十进制整数转换限制。
4096位每项最多1024个十六进制字符；连同字典标记、引号、符号、分隔符，每Fraction保守取2112 B。

结构上：一次名义输入最多265个Fraction；候选结果最多150个；参考结果最多130个。
输入实际≤65位，按每个80 B取21,200 B，含tuple/字段/身份后ENTERED取32 KiB。
候选返回按150×2112 B，参考按130×2112 B，再计检查/Work/原件身份，得到下表。
普通metadata字符串/时钟/路径沿冻结源及Linux/CPython资源合同；source/output根长度≤512，
结果相对文件名≤128，检查名仅ASCII且≤96。每条check JSON保守取128 B。

## 5. 检查记录和文件上界

逐源手数：一个成功候选至多55条检查，预定拒绝15条，单正例参考比较至多98条。
代码另设保守帽128/64/192；每条先append真实判定再断言。
因路径固定，本容量证明可用更宽的56/16/100，得到候选全表至多912条、参考全表至多1000条。
数据超过任一帽即失败，不通过截掉旧记录让下一例继续。

正常文件集合恰134件；加独立FAILURE.json总帽135。具体正常字节上界：

| 类别 | 数量 | 单件保守界 |
|---|---:|---:|
| candidate/reference ENTERED |42|32 KiB|
| 成功candidate OBSERVED |10|512 KiB|
| 预定拒绝candidate OBSERVED |22|64 KiB|
| reference OBSERVED |10|384 KiB|
| candidate递增PARTIAL |32|192 KiB|
| reference递增PARTIAL |10|192 KiB|
| SOURCE_BEFORE / SOURCE_AFTER |2|128 KiB|
| CASE_SEAL / REFERENCE_SEAL |2|64 KiB|
| REFERENCE_MODULE |1|128 KiB|
| HOST_TIMING |1|64 KiB|
| QUALIFICATION |1|512 KiB|
| TERMINAL_GATE |1|64 KiB|

总计20928 KiB，低于32 MiB写入总帽；单件均低于2 MiB的FILE/FSIZE帽。
数据/类型结构计数也低于wire的25000节点、32深度门。
这证明固定正常路径有空间，并不承诺任意OS故障产生的全部诊断都必可写完。
失败时primary/traceback优先保存，secondary逐项记录；若保留本身遇到容量或I/O错误，
仍失败并保留已写部分，外层应如实报告不完整，不能把缺失回执补成成功。
原2 MiB单件和32 MiB总量包括实际已写partial；没有重写/覆盖旧原件。

## 6. 时间和费用

42个既定调用各最多5秒，单次帽之和210秒；整个科学phase固定240秒，
其额外30秒覆盖准入、fixture构造、精确比较、哈希、序列化、fsync、读回和最终stdout等宿主工作。
这个安排是硬失败门，不是证明所有机器都能完成；不够就保留失败，不加预算或换例重试。
后继外层supervisor须另外冻结启动/清理/交付时间，科学程序本身不创建子进程或改变外层资源。

candidate Work、reference arithmetic_steps和比较宿主开销分开。
参考总计必须10970；P01/P07候选必须2934；R21必须2101次attempt且1个完整branch；
R22只覆盖第1次attempt的preexpired，不能叫作late deadline故障资格。
比较中的额外Fraction运算由host wall/CPU覆盖，primitive总数未计时保持null，不填0。
本包仍不构成实际训练、物理law传输、NDU根或自然校准。
