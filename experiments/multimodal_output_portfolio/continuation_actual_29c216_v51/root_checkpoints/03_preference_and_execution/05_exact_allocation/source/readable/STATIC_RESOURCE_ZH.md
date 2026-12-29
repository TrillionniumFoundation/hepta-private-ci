# 有限复杂度、整数与保全上限

这里是源码计数/手工界，不是运行测量。作者未执行任何rational/helper/solver/verifier。

## 1. 有限分支和有理运算

`solver.solve`确有4层三态笛卡尔积，再枚举两种预算状态；每案162次，六案972次。
自由变量最多4，预算活动时系统维数最多5。Gauss–Jordan一次pivot至多6次除法、4×6次乘法、
4×6次减法，因此5个pivot至多270个已计数有理运算。一个face的RHS、目标、spent、梯度、
乘子和符号检查所需有理运算加上消元小于512；模型装配在Gram最多8行时小于280。
故单solve的静态粗界162×512+280=83224，小于执行门100000。

其它三个正调用每案各自cap10000，两负核验也各cap10000；聚合门为
6×(100000+3×10000)+2×10000=800000。比较、JSON及Fraction内部gcd不是这一个计数的“CPU操作”；
它们各自受固定维数、文件字节、时间和地址空间门约束。不得报告800000是实际用量。

## 2. 位长边界

每次四则运算先检查两个操作数为真正Fraction且规范分子/分母≤4096bit，返回再检查。
乘/除的原始交叉乘积≤8192bit；加减至多再多1bit。Fraction约分不允许无界对象从外部混入。
若任何返回越界，立即失败，不截断或把近似值称精确值。

对这六个固定案可用更小的解析界：系数矩阵条目仅0、1、2，维数≤5；RHS分母整除20，
幅值≤11。系数minor绝对值≤5!·2⁵=3840；将唯一RHS列乘20后，相关augmented minor
≤5!·2⁴·220=422400。精确消元tableau的条目为这些minor之比（连同该固定20因子）；
一次乘、减、除至多组合有限四个这样的因子。粗略保留20个额外bit仍远低于256bit。
求出的坐标共享一个20det分母，后续二次目标、乘子和互补乘积也在此粗界内。
这是针对本六个固定矩阵的手工界；不为任意256bit问题保证低于此更小界。

## 3. 全记录与磁盘

每个face至多25矩阵+5RHS、30增广返回+5解+5pivot值、以及allocation/gradient/duals/目标等；
用110个Fraction字段/face作保守计数。256bit规范分子/分母的每个compact JSON rational对象
≤180字节；固定键、tuple标签、状态、索引等再给每face4096字节余量。
162×(110×180+4096)+8192 < 4MiB，覆盖一次完整SOLVER_RETURN（不使用indent扩张）。
代码仍逐个实测记录字节并拒绝超4MiB；没有预填通过或根据实际放宽。

六份完整face返回小于24MiB；六个case原请求、全部对照/KKT/比较、两负例、最终summary、
source original ZIP和before/after及index在累计32MiB门内保全。每文件创建后fsync并全文读回，
六案之间无drop/裁剪。内部face只在每case返回时统一保全；异常时尝试保全当前部分记录。
不把尚在内存的face叫durable ACK，也不声称硬杀前的未写部分可恢复。

成功输出有34条原记录，另REQUEST/SOURCE_BEFORE/ENVIRONMENT/SOURCE_ORIGINALS、RESULT、
SOURCE_AFTER/PROCESS/RECORD_INDEX共8件，因此ZIP42成员；64文件门留有限失败余量。
归档用STORED且≤34MiB。其完整成员SHA/CRC/EOF与原件逐一比较后才生成外部ARCHIVE_REPORT和RECEIPT。
二者各≤4MiB；run+ZIP+这两件的粗上限74MiB，启动要求96MiB空闲。完整程序源已安装空间另计。

## 4. 活跃内存和绝对关闭

同时保有一个case的≤162个face、少量六案summary/见证、≤2MiB源原件、一个≤4MiB当前序列化记录，
归档核验最大≤34MiB整ZIP及一个member。没有Numpy/Torch/模型图或多个候选并行。
这给出了有限对象数和字节域；Python对象开销/解释器版本不以估计冒作严格RSS等式，AS256MiB是实际硬拒绝门。

源码entry开始计时，工作45秒、关闭15秒、总60秒。工作异常handler先设置D=min(entry+60, now+15)，
其后不可再延长。关闭timer直接_exit124，不进入ZipFile.__exit__继续重I/O；stdout flush同在D内。
CPU45/55与normal90是各自独立上限，不得把工作+关闭余量转移给其它步骤。
安装只需小source ZIP，另有60/15/75及90秒normal，不执行资格；安装时间不算成数学运行测量。
