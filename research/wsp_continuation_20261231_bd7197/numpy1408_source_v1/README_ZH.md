# 两份已固定 HCSN KKT 字段的原消费者诊断

本包只准备一次评估，不执行目标。两个384字节 payload 已由独立保存件 verifier 检查379条原约束、old48物理词及母锚预算；该事实不能推出质量改善。

唯一新增读出为 **1408次原 C.score**：两字段分别读取384条原 TRAIN，及已暴露64流的五种固定表示。parent/current/mixed 三对照的 **2112个原保存分数**直接复用，不新增 baseline forward；原1920 parity只是此前消费运行的事实。本包的旧分数新 parity 次数明确为0。

## 身份与标签顺序

保护动作锚为 current/nonnegative_residual；预算锚为原 zero-q parent。两者不同。TRAIN中354保护行与其余30行都不是holdout。64暴露流仅32个独立seed-pair，每族16对；一对的两条镜像依赖。

预测阶段仅从原混合JSON投影features/row_id/split。label/latent值只词法跳过，不解码为数字或对象；原数据文件仍完整哈希/CRC读取。旧分数表此时仅投影row身份与design SHA。两份新预测表每行fsync，完成后写并读回PREDICTION_SEAL；之后才解码原标签和旧分数，并保存全部3520个可复算正确性payoff。

## 计算与范围

C.score源是此前原字模块，五个指标辅助函数原函数文本相同。F64双行点积差不校准为概率，不调用C.summarize的bootstrap。结果报告所有原始hex分数/动作、标签、分组正确数、修复/退化/动作改变；TRAIN按354/30及原role分组，暴露流保留五设计/两族/镜像对。守住原错误并不是修复。

不运行encoder/filter、模型训练、求解器、RNE、随机数、新样本或候选选择；不评价ACT/ESCALATE、金融收益或NDU。mixed-sign与另一scorer3头的BP都不冒称同域BP。新字段379域资格不在此重算；这里只新增708个原保护动作观察，实际违例完整保留。

## 正常执行与保管

普通云优先受精确原运行库身份约束。已观察的Colab Python3.13/NumPy2.4.6不能冒充本轮原Python3.12.3/NumPy2.3.5。具体请求准备为已有原venv的正常ROG CPU进程；不改云profile/账号/现有UNKNOWN任务。

source stager、runtime metadata与唯一science owner分开。所有模板许可false。Root须绑定实际元数据、两个既有验证事实和新的独审后才能执行。source/inputs/runtime在前后均核验；AFTER与diff先持久化，再作比较。

失败不重试、不丢弃负结果。普通失败保留四表前缀及控制原件；硬退出可能无内部terminal或ZIP，必须据Root权威外层终态收整个既存目录，明确缺件。另有30秒byte-only collector，完整包括原源/输入/控制/实际前缀与Root外层观察；它不执行任何消费者。公开Git只放源/聚合，私有行/权重/能力原件只能放私有包。

## 准备状态

实际源码仅AST/compile-only。未导入任何目标模块，未读取/解码训练行、payload数组或新标签。准备阶段只对已保存八文件做byte-only ZIP搬运和CRC/SHA，形成192163字节原对照缓存；另保留工作盘ENOSPC写未冻结源失败历史。不得把这些元数据活动记为科学成功。
