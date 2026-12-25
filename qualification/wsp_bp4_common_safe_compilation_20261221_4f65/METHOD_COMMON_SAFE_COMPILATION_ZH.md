# BP4 共同安全动作集与旧保护交集：执行前方法

唯一问题：基于已经独立验证的BP4参考优势，编译双法则非负优势动作、原required_allowed保护及BP4完整决策输入分组，确定联合权重编辑的有限目标。不是求解或生成权重。

## 固定输入与数据桥

复用177已曝光世界、76,984状态、同次BP4 H48、原baseline动作，以及factorial保存的两法则Q/A表。数值阶段只解码A；不重新生成Q、执行旧DP或计算新head。每行基线动作在两法则的保存优势都必须精确为零。

原required_allowed来自先前完整组档案TARGET_ROWS.private.json.gz。只复用每行case_id/ordinal/state、legal_mask和required_allowed。原R3 H、固定terminal、old/e6分组与模型均不用于新的BP4头。逐行核世界、次序和legal后再交保护集合；不静默删掉冲突保护。

以H48完整384字节加六个bool mask字节组成390字节组键。固定首次出现次序编号；同组保存基线动作必须一致。保存每世界group-id、plain/protected两套行mask、全部组键、成员、两律各动作最小优势及最小点见证。

## 两个动作族

plain为同一行双法则优势≥0且合法的动作。protected再交原required_allowed。分别对完整组求交，报告两套集合的大小、空集、基线见证和被排除动作原因。plain组必包含一致的基线动作；protected组可以为空，必须完整保留冲突见证，不将其转成计算失败或放宽保护。

对177个根的每个合法动作，保留两条原优势、其完整组plain/protected资格，以及是否双法则严格正。只列举已定义候选目标，不产生策略或选择参数。随后是否构造内域及选择哪些根，需要单独固定方案。

## 计数与预算

177世界解析，76,984 H行、3,695,232有限F64检查、29,561,856 H原字节；177个保存动作文件、76,984动作字；354保存A表JSON、153,968表行；923,808 mask/None对应检查；578,332合法A Fraction解码与符号分类；153,968基线零优势检查；76,984旧保护行桥与新组归属。按实际组数和合法根动作数报告其余有界计数。

0新模型/Actor/head/DP/参考Q/solver/参数候选/训练/native。Q字段随原JSON解析，但不做Fraction数值解码。安装环境身份绑定，纯标准库读取；不导入NumPy、Torch或solver。

唯一scientific key：wsp4f65-bp4-common-safe-protected-groups177-20261221-v1。单child；CPU软/硬60/61秒，worker主动56秒；worker wall360秒，父400秒，TERM2秒、KILL回收5秒另列；AS1GiB、文件4MiB、FD64、CPU8、nice15。输出上限128MiB，原父在CLAIM前要求另32MiB控制预留。

本次新输出明确放在/tmp的任务专有目录，因/workspace共享分区由其他任务占用且持续波动；原输入与源仍在工作区。/tmp不是另一计算实验环境，进程/解释器/算术语义不变。完成立即打包进Library；原始科学输出不覆盖已有任何key。

部分消费、失败和未知终态保留，禁止自动重试。只新增小型合成helper/schema资格，复用已验证且不变的父超时/回收控制；不重复旧科学或旧控制资格。独立源/输入审查后才启动实际数据阶段。
