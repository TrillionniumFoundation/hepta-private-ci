# LEARN R1：公开数据准入与精确预处理 V1

状态：源码候选与资格计划。本文及六个Python源在任何UCI记录读取、模型训练或HIA/Reader执行之前冻结。合成资格的实际结果另存，本文不预填通过。原研究设计为 DESIGN_FREEZE_V2.json，SHA256 54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd；六份设计和两轮冻结、数学窄审均保留在protocol/。

## 1. 保持的研究命题

数据集、两类标签、受试者划分、T1/T2容量、两代训练构成、七臂、八seed、采用阈值、全成本预算均沿用原设计。新片实现数据层，不新增优化器、候选或验证机会。官方数据与源码数值资格通过以后，仍要有真实R1消费者、全七臂执行源与资源冻结，才能开始科学训练。

官方资料：UCI Human Activity Recognition Using Smartphones，DOI 10.24432/C54S4K，30位受试者、六种活动、50Hz、128样本窗口及50%重叠，官方按受试者划分train/test，共10299窗口。仅用body_acc和body_gyro的三个轴；官方预计算561维特征表不解压、不解析。数据许可CC BY4.0，原归档、README、标签表和来源身份均保留。来源：
https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones
https://doi.org/10.24432/C54S4K

这些是官方已处理的窗口传感器序列，不能称未经任何处理的连续原始信号。窗口及同一受试者之间仍有关联。

## 2. 本次在0数据读取时固定的实现细节

原“全局偶数行”明确为每个官方split文件内的0-based原始行索引；对应文件物理行号为index+1。索引不在受试者或类别边界重置。偶数抽样不能消除所有相关性，也不是独立样本的证明。

train的21个subject按数值ID升序，rank mod7=5给V1、=6给V2，其余给T，得到15/3/3；test的9人全部给E。必须两边无交集且并集恰为1..30。每类从T受试者的原偶数行队列按subject升序轮询，先128给T1、后128给T2。任一队列总量不足就停止，不补奇数行。V每人每类前32、E前64，各组每人每类至少16。

T1和T2文件内先label2队列、后label3队列。G2固定依次为T1的label2前64、label3前64、T2的label2前64、label3前64；其后训练使用原协议共享的seed/epoch排列。G2是256条既有记录的视图，不产生额外独立样本。V/E输入按subject和原行排序，输入文件不含target/original_label，避免类别分块顺序直接暴露标签。

列顺序固定：
body_acc_x signed_mean, mean_absolute；
body_acc_y signed_mean, mean_absolute；
body_acc_z signed_mean, mean_absolute；
body_gyro_x signed_mean, mean_absolute；
body_gyro_y signed_mean, mean_absolute；
body_gyro_z signed_mean, mean_absolute。
每连续8个采样点形成一行，共16×12；t=i×160000微秒，xy=(0,0)，mask=1，Multimodal/Causal。这是确定性特征，不是已训练的encoder或adapter。

## 3. 无浮点开方的精确数值规则

原协议没有指定RMS内部使用哪种浮点舍入。本版在看数据之前固定对源十进制文本的精确有理数解释，使全部方法共享同一份明确的整数输入。没有改变3×RMS、clip、均值、除48和RNE这些数学步骤。

六个通道分别只用T1的256×128个数计算有理数
M=(1/N)sum(x_i²)。
M>0时scale=3sqrt(M)；M=0时按原规则scale=1，不添加epsilon。normalizer保存M的完整分子分母、拟合记录ID、样本数及零RMS分支，因而不需要把无理scale近似成浮点数。

对于任一样本x：
若M>0且x²>9M，归一化值为sign(x)；
否则归一化值为x/(3sqrt(M))。
因此每个8点块的signed mean和mean absolute都可写为a+b/sqrt(M)，其中a,b为精确有理数。M=0分支只含有理数a，b=0。

计算量化整数时，先将a、b乘Q/48。要比较a+b/sqrt(M)与有理阈值t，令A=a-t：
A和b同号时直接定符号；
异号时比较A²M与b²，再乘sign(A)；
等号就是精确相等，不用容差。
通过有界整数二分找floor，再与半整数比较，正中取偶数，最后执行原±floor(Q/48) clamp。该比较只用整数乘加和次序，连无理边界也有明确判定。

因为每个归一化块值在[-1,1]，整数坐标绝对值≤floor(Q/48)=349525；12坐标L1≤4194300<Q/4=4194304。脚本逐个实际输出再次核对。clip样本数、RNE改变的特征数和clamp改变数分别记录；均为实际计数。这个精确方法的CPU/内存成本归入数据准备，不预称比float快。

十进制输入有显式字长/指数/分子分母位数上界，NaN/Inf等非十进制拒绝。所有原矩阵核对行数、每行128词和有限十进制词法；真正参与拟合或选择的词才转成精确Fraction。源里未使用的561特征表不被数值读取。

## 4. 原归档准入

先保留一次实际官方下载的原字节与完整SHA；当前本文没有捏造数据SHA。curator接收已经固定的本地归档，不含网络下载、账号切换或自动重试。

支持预声明的两种官方容器形态：原dataset ZIP；或者portal ZIP内的固定UCI HAR Dataset.zip。模式由下载原件的目录结构确定，不能根据模型效果选择。外层≤80MiB、内层≤80MiB、最多256项、展开≤512MiB、单项≤128MiB；拒绝重复路径、越界路径、软链接、加密项和未支持的压缩类型。只在内存打开白名单成员，不提取到任意文件系统位置。

原activity_labels必须精确对应六活动，其中2=上楼、3=下楼；labels与subjects逐行对齐，全部原窗口总数10299，每个传感通道的行数相同。任一来源或形状不符合就停止此版。归档SHA、嵌套原件SHA、目录、已完成的成员读数和重复读取次数均入回执；失败中的未确认读取不能伪记为零。

## 5. 数据角色与可见性

train/T1.jsonl、T2.jsonl、G2.jsonl含原输入、训练标签和原记录ID。
validation/V1.inputs.jsonl、V2.inputs.jsonl仅含输入；
evaluator/V1.labels.jsonl、V2.labels.jsonl由独立评价流程读取。
sealed/E.inputs.jsonl、E.labels.jsonl只由curator提前准备，全部56个arm/seed的两轮选择完成或明确失败后才按原协议统一评价。

PUBLIC_MANIFEST仅索引训练及验证输入文件，不索引E或验证标签。完整选择表、每人每类计数、预处理细节在curator目录。normalizer是T1-only共享材料。公开数据本来可公开获取；这里的sealed表示冻结执行代码的访问规则，不声称同一Unix账号目录构成隔离安全边界。后续harness必须实际保存各worker允许读取的输入清单和读取记录，不能只靠目录名称宣称无泄漏。

已有56臂/seed及两代所有失败留在原分母；最终E范围仅theta0、adopted1、adopted2，原被拒候选的V结果保留，不额外运行E。此片不改变这些规则。

## 6. 十二个预注册合成资格

1. 十进制精确解析及NaN/Inf/过长/指数越界拒绝。
2. 正负半整数RNE与整数不变。
3. 无理数舍入由独立整数平方比较核对。
4. 正负clip、signed/absolute、零RMS与3×RMS。
5. 21/9人划分、明确V1/V2身份、轮询原行、T1/T2不交。
6. 一名V1受试者某类只有15个合法偶数行时拒绝，不补样。
7. train/test受试者重叠拒绝。
8. 固定SHA、直接/嵌套容器和读取白名单。
9. 重复ZIP项、路径越界、软链接项拒绝。
10. T1值全1、其余训练行全999的样例仍得到RMS=1；拟合阶段不打开test成员。
11. 固定六通道样例得到明确16×12整数布局、时间坐标和无标签输入。
12. 验证/E标签分离、PUBLIC_MANIFEST不列标签/E、重复写拒绝。

以上是数据流程资格，不是UCI性能实验。资源上限180秒、1CPU、512MiB；第一项非预期失败停止，保留原BEGIN/逐项记录/stderr/部分输出，不自动重跑。一个case内的多个断言不伪装成多个独立实验。

## 7. 分阶段执行与成本

源码及本计划先冻结；随后只运行上述合成资格，不读UCI记录或调用任何模型。数据准入另需实际归档身份和curator GO。curator只有数据权限，模型/HIA/Reader计数为0；它不会启动训练或构造默认provider。

拟定curator上限为600秒、1CPU、2GiB和128MiB输出，具体执行前观测平台和工具身份。正常退出只可称DATA_PREPARED_NO_MODEL_EXECUTION。失败原件保留，模型资格或最终E读取不因此放行。原数据展开、第二遍T1拟合/变换读取、精确算术、写出和日志费用均计入一次性总成本。

最后的学习实验仍依赖R1、HIA资格、真实读取/提交、七臂、依赖版本、采用与next-use。数据准备完成不等于端到端学习完成，更不等于RSI成立。
