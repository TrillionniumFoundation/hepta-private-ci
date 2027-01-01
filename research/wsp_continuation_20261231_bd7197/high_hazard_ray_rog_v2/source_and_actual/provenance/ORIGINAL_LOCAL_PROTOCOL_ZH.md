# 两份实际 joint candidate 的只读射线参数分析

## 范围与原始输入

固定 HCSN/EWMA 两份实际 joint candidate、原 parent、原 RMS、384 行 TRAIN features/q，以及每份354条原保护。唯一数值入口是 analyze_training_rays.py。此前34个参考库测试不重跑。本阶段不生成任何新 F32 candidate，不执行 score/certify/forward/拟合/LP/优化器，不读取1536开发面板，不产生新样本。

只返回原 a0 的数值通过状态、保护半空间与预算4的精确可行区间、F32 half word首末、活跃边界、原加权L1和逐条构造记录。参数字不是已写入的权重；NONEMPTY 包括只含原点的情况。

INPUT_BINDINGS.json 固定九份数值文件的绝对路径、长度、SHA。原七件来自逐字恢复，另外两件是实际 H/E candidate容器。完整容器保持原字，allow_pickle=False；只消费指定数组：
TRAIN_FIELDS、ORIGINAL_FIELDS、POSTERIOR_FIELDS 各取两份prior；HCSN_FIELDS/EWMA_FIELDS各取对应prior与joint_candidate；另取 POSTERIOR_JOINT.npy。共5 NPZ、10选定数组和1 NPY。原容器中的其他合法成员不解码。

另硬核 q 的 (384,24) F64 payload、两 candidate与两 parent的384B payload SHA。前24 parent在三个来源原字相同；完整parent与旧posterior父版本相同，后24为原正零字。原数组只读；不重新归一化q，不更改任何F32/F64输入payload。

TRAIN JSON仅消费split、row_id、features。通用JSON解析器可能载入其他键，但不以训练真值重算保护符号。所有1536面板文件均不在输入消费闭包，不读取其标签或特征。

## 原约束与精确算术

354条 index、row_id、sign、role和原mu必须与 ORIGINAL_CONSTRAINTS、POSTERIOR_FIT_RESULT对应字段相同。保留24220104、24220105两条原错误符号保护及四个原selected seed身份。接受margin使用原mu，不使用LP的1.1mu缓冲。

RMS前24维来自该representation原plan，后24来自原共享q RMS，并与原保存的完整48维F64字节相同。所有尺度有限正数。候选/parent数值centered；全部12 q pairs非负且反对称；signed-zero原字记录并保留。

原F32及q F64直接按整数bits解为Fraction。JSON features沿原source转F64，随后从字节解为Fraction。每条保护：
c = sum(j<46) h_j (w1_j-w0_j)
A = sum(j<46) |h_j| (|w0_j|+|w1_j|)
q_plus=h46，q_minus=h47。
成本核为原两输出、parent-relative RMS加权L1，恰 C_fixed+(rms46+rms47)*a0；另核等效行差表达一致。预算固定4，不是未加权L1或Frobenius。

## 区间与原点恒等核

每representation仅调用一次冻结 protected_interval，expected_row_count固定354。原库直接从SHA匹配的源码加载；不导入原joint_positive或posterior_guard，不调用其科学函数。

独立构造 g_i=s_i(q+−q−)−Gamma(q++q−)，和原 a0 的 slack。
若原点全部通过，非降实数射线必为：
[a0, a0+min{(4−C(a0))/r, a_max−a0, slack_i/(−g_i) 对g_i<0}]
此式必须与generic helper上下界相等，first必须是原half word的规范非负字。严格非平凡空间须last大于原规范字；实数宽度正不自动代表有另一个F32格点。

原点不通过将明确输出为原件/构造复核事项，不覆盖历史qualification。EMPTY只排除此受限方向；NONEMPTY不等于已实现候选或质量改善。原两次F64 dot的观察值包围检查本次不执行，仍是后续单独门。

## 固定资源与唯一性

单进程、一个固定CPU，成功内部绝对wall 25s，CPU最多20s，AS最多512MiB，输出合计8MiB、单文件4MiB。限制在入口安装，覆盖admission、输入hash、NumPy加载、数学、输出与最终fsync。进程不创建子任务。必须由SHA绑定的GNU timeout以30s TERM、额外2s KILL包住Python启动；runner核完整父exe/argv。根执行者唯一派发，actual_once目录排他创建；失败/未知不自动重试。

源、输入、环境所有冻结文件在分析前后重hash。源冻结不是执行授权。另需实际metadata物化收据、绑定该收据的独立源审、根创建的执行admission。原环境metadata只是物化前观察；新host/路径/运行库必须新freeze和新metadata资格，不能沿用旧lease或UNKNOWN作业。

check_materialization_metadata.py 仅做文件/环境metadata读回，不import分析、helper或NumPy，不解码数组；预算CPU5s、AS128MiB、内部8s，根用外部10s+2s包装。其收据必须真实exit0，迟到的pass文件不替代外部终态。

## 构造计账与成功条件

成功全量构造：TRAIN384行；q Fraction 9216；两份features Fraction18432；两候选/两父F32 Fraction384；RMS96；margin708；原保护Row708；c与A各32568个列乘积；helper interval两次；原点独立slack708。若原点均通过，独立区间归约2；输出endpoint显式decode最多4。helper内部二分系数解码没有逐次埋点，不能把这些命名构造计数冒作全部机器指令或硬件流量。

无显式科学RNG调用；运行库导入内部RNG活动未埋点，不宣称其为零。NumPy导入attempt/completed单列，不把目标HIA ELF load为0误写成所有进程动态库为0。

数值阶段仅 completed_parameter_analysis；原a0 pass、实际consumer未评估、新candidate未物化分列。actual外部exit0、完整manifest、25s终门与所有冻结hash不变共同成立，才可接受本次参数分析。结果文件提前写入但最后失败时保留真实失败。所有旧科学失败、UNKNOWN、质量门和原预算不变。

当前源码/冻结由V8与Git原字保存；workspace offline期间没有宣称本地已物化。后续运输程序仅下载/提取原字，并产生新定位绑定，不能解码数值或伪造materialization/admission。
