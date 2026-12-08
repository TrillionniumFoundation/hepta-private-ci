# TRAIN 内监督系数压缩：固定三维共享观测

## 假说与失败条件

已揭晓三域的共同 PCA oracle 显示：确有共同映射残差，但 H 当前
总误差仍主要来自已训练head与该共同投影的差。新假说为：用
TRAIN 标签指导共享观察方向，能改变有限样本下的估计/迁移误差，
优于按状态能量选轴后仅调ridge。它不声称PCA丢失全部目标信息；
也不把已揭晓oracle直接作为候选或监督数据。

新增方法只改变观测basis的学习规则，其阶数仍固定3、每population
输出3量、保留原slow2量，总26维/104读出系数。encoder、原状态
演化与时钟不改。这是参数和读出适应实验，不是split/merge、
结构发育D、自动后代改进算子或RSI。若未见future不能通过原冻结
精度门，就拒绝本机制，不改rank、ridge网格或挑新种子。

## 唯一数据与所有fold内隔离

只读原TRAIN，manifest
95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e。
两个流930823/930827、两个模型种子860201/860203、H/ordinary，
共8配置，每配置frame40..103、4成员、dt0.025/0.0125。

沿用5个fold：4个整成员留出、1个前32帧训练/后32帧验证；
两dt同物理样本始终同fold。每fold的暂存全状态head、共享通道RMS、
监督basis、head特征RMS和目标RMS都只从该fold TRAIN求得。
没有用完整TRAIN提前学习监督basis后再假装fold heldout。
只有最终选择完成，才在全部TRAIN重学basis和最终head一次。
ordinary使用完全同样的数据划分、标签与程序。

所有已揭晓future和共同/分域oracle均不得进入fit程序。旧基、旧head
仅作为冷评对照的固定原件；不据它们的已揭晓成绩筛选配置。

## 精确算法与单位

原aligned特征A有226列：8个population各28个fast坐标，末2列slow。
对每fold训练A计算逐列RMS s（下限1e−12）及4输出目标RMS q；
令X=A/s、Y_norm=Y/q。一次暂存全状态拟合固定
rho=1e−4、mesh=10，目标为

  mean_rows ||XW−Y_norm||²
  +rho ||W||²_F
  +10 mean_physical_rows ||(X_dt0−X_dt1)W||²。

两个dt等权。增广行用sqrt(rho)、sqrt(10/n_physical)，不是系数
本身；np.linalg.lstsq(rcond=None)并要求增广rank226。暂存W为
226×4=904系数，不能当作零成本中间变量丢弃。

还原到原fast单位、仍预测归一化目标的系数T=diag(s)^−1 W；
将前224行切成T_i(28×4)，slow系数T_s保留原样。
共同通道RMS c_j从该fold TRAIN的所有dt/时间/成员/population
的第j个fast坐标求得（下限1e−12）；C=diag(c)，Z_i=A_i C^−1。
于是暂存预测为Σ_i Z_i M_i + A_s T_s，M_i=C T_i。

构造M=[M_1 ... M_8]，形状28×32。只做一次SVD，固定取左3向量Q；
每列最大绝对值所在首坐标为正，确定符号。数值rank<3、非有限数
或正交性失败则阶段失败，不临时换rank/填方向。
存储有效basis B=C^−1 Q。生产候选特征为

  Phi(A)=[reshape(A_fast B), A_s]，共24+2=26维。

因此basis直接作用于原单位fast，slow2维没有经过Q、没有被丢弃。
Q、c、B、完整M、W/s/q与谱均持久保存，不能仅保存digest。
系数压缩的精确范数界见PROOF.md，它不是统计风险或未见泛化界。

该fold basis只拟合一次，并复用于原固定head网格
(1e−6,1e−4,1e−2,1.0)，mesh10。每个候选的26列RMS与目标RMS
仅用fold TRAIN；验证是两dt、两族、每族2输出等权，5fold等权。
完全数值相等选更大ridge。最终按选择的ridge，用全TRAIN重新学
一次暂存W/basis再拟合26维head。原输出ABI的output_scale保持
逐bit相同，head权重乘q/original_output_scale后存储。

## 不靠oracle选择、完整搜索成本

每配置5fold+final共6个全状态provisional fit和6个basis SVD；
8配置共48个226维fit、48个28×32系数SVD。
原head搜索仍160fold fits+8final=168；总216个lstsq调用，
并非只有8次训练。H/ordinary各108个lstsq和24个显式basis SVD。
lstsq自己的因子分解时间已经含在lstsq成本，不能称内部没有SVD。

所有训练标签标量方程319488（原245760+provisional73728）；
验证98304。另记录159744个用于TRAIN目标RMS统计的标量值，
以及319488个训练残差比较的标量项。这些是明确算法阶段的使用
计数，不冒充CPU实际load次数，也不把重复dt标签当新独立监督。
两流原独特物理目标行仍512，含4条相关轨迹，不能说独立大N。

每最终主模型104head系数、84有效basis系数、26headRMS、4目标
RMS；另保存28共同通道RMS、Q、暂存904系数、226暂存RMS、4暂存
目标RMS。有效basis已折入c，不因消费时只需84数就隐去训练统计。
所有fold/候选完整参数、预测、条件数、标签数、耗时均保存。
条件数和谱只报告，不能据future改参数。

额外将最终已有的226维provisional head作为预声明辅助对照，
不新增拟合或用其未来成绩改选主模型；其904系数和完整推理成本
单列。它能区分全状态暂存拟合与rank3压缩造成的限制。
每配置有一个主候选和一个辅助预测函数，不能称只评了8个函数。

## 全部heads封存后的唯一新输入

namespace：hepta.supervised-coefficient-basis-fresh-continuation.v1。
suffix种子：930823→960301，930827→960303。在任何该批输入/标签
生成前冻结。沿用既有生成算法：从原TRAIN-end状态fork，
保留原episode、members和104帧完整前缀；104..167每8帧块抽取
每成员通道与[-1,1]幅度，前三帧写入；各模型/backend/dt共享物理流。

独立冷OS进程核完整head/basis/source manifest后才生成输入；
create-only once+fsync；全部预测/seal/目录fsync后才生成teacher
RK4 10/20标签（原1e−9门）。改前缀/episode/startclock6负例0步拒绝。
这是明确研究fork，不授生产owner重复消费权限；不重放原UNKNOWN。

全部保留：新监督basis、新provisional_full、原CV-PCA、原PCA、
legacy、fixed random、原frozen，共7arms。辅助full不作为主门替身。

主精度门均要求4个H全部通过：
1. 新监督basis相对原CV-PCA，两dt/两族均至少改善10%，mesh≤1e−4。
2. 新H监督basis相对同算法ordinary，两dt/两族均至少改善10%，
   mesh≤1e−4。
另完整报告相对原PCA及全部旧基线，不用弱fixed掩盖失败。
ordinary同样报告4配置相对旧CV的改善门。
原CV来自条件fixed-representation选择，而新监督basis严格fold内
重学；这个区别公开，不能混成同一种CV估计程序。

## 成本与解释门

相同程序、信息、学习/search操作预算不意味着kernel实际wall相同。
逐配置计入读取226维状态、basis投影、全部7arms预测、全source核验、
恢复/保存、teacher、216fit/48显式SVD、验证、RSS及外层wall。
没有分摊测量的共享项如实单列，不按内部小计冒充端到端成本。

系统同总成本净收益还必须达到精度改善且H实际完整成本不高于
对照；若耗时更多，此受限机制实验最多报告精度与成本折中，
不得宣布B已闭合。4成员和时间块不构成独立统计大样本。
原科学失败、未知历史执行成本、5已观察+1UNKNOWN、UNANCHORED、
retention NOT_ASSESSED、adoption HOLD都保留；新native来源、采用
与完整七类Cell生产学习链是独立未闭合项。

