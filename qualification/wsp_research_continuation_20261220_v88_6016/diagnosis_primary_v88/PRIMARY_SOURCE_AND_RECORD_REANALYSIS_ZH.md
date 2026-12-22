# 新论文核查：内部表示修复与输出层补偿

本轮新增读取 [From Diagnosis to Repair，arXiv:2612.14947v1](https://arxiv.org/html/2612.14947v1)，并把[作者源码固定到76a4b005](https://github.com/FabSchmeiss/FromDiagnosisToRepair/tree/76a4b00513e4d1abb55794efd6617ce3dbd22168)。该提交日期为12月8日，早于12月9日预印本；README仍写稿件准备中。这一版本关系保留，不把仓库日期和论文日期改成相同。八个源码文件与三件原记录已按Git blob和SHA逐字核验；范围见SOURCE_READBACK.json与RECORD_INPUT_PINS.json。

## 新取得的实际结果

标准库独立重算作者CSV，得到629个唯一会话、147个验证接受修复、133个作者标记的测试成功。581条发生参数变化的已评价候选中571条只改输出层；147个最终接受修复中146个只改输出层。全部候选记录与原会话的source SHA对应。结果为records_actual_v2/RESULT.json，5342 B，SHA256 `ddcfd3a9015e212964d7e2807a135566d9aea1c3bca1b93630362900d213b3b0`。

这是保存记录的重新统计，没有加载或哈希作者checkpoint、执行模型前向、调用编辑器，亦没有运行完整作者reproduce.py。作者“heldout”标签仍是作者研究的标签，不能把这些数据称作本项目新盲测。论文还报告：禁止bias编辑后，针对性微调获得相近的平均改善；此项是论文结果，本轮没有重跑训练。[原文摘要与方法](https://arxiv.org/abs/2612.14947v1)

首次审计因把测试结果标签强制视为二值而停止，原源码和失败回执保留。实际CSV有220项标签缺失，来自协议违规、上下文耗尽、预算耗尽、无效提交或执行失败。修订只增加缺失状态，不把它们填成False，不改计数公式、输入或运行预算；第二次实际退出0。两次均是短CPU记录分析，零模型调用。修订差异和两次原执行回执随包提供。

## 对 Hepta 的方法选择

“能恢复一个输出分数”应拆成可检验的干预假设。对固定表示h和线性读出W，修改一行就能改变一个动作的分数。这能补偿偏置或读出比例，但无法一般地拆开相同h映射下互相矛盾的决策需求。当前Q147约束、真实F32存储和状态别名检查因此仍是前置条件；不能因新论文有成功修复便跳过。

作者数值实现提供了值得核对的控制：先固定方向再进行候选选择，针对实际写回的数值重新检查保护条件，并把学习轨迹和评价候选数分开记账。读取的固定源码入口为[methods.py](https://github.com/FabSchmeiss/FromDiagnosisToRepair/blob/76a4b00513e4d1abb55794efd6617ce3dbd22168/review_followup/methods.py)和[numerics.py](https://github.com/FabSchmeiss/FromDiagnosisToRepair/blob/76a4b00513e4d1abb55794efd6617ce3dbd22168/submission_analysis/numerics.py)。这不等于本项目已经复现其分类器质量。

迁移到Hepta时，至少需要三层不同检查。第一层是可表示性：共同状态下需要的分数差是否落在允许编辑的响应空间。第二层是实际算子：dtype、舍入、合法动作掩码和argmax后的真实行为是否符合要求。第三层是价值：改变行为后候选占用、Reset费用和全局NDU尾部风险是否改善。前两层通过只能使第三层值得计算。

相同输出层支持上的无梯度拟合与Adam比较是有用对照，但相同支持不代表相同范数、候选数或发现成本。本轮E3与Adam32已经给出一个具体例子：原模板E3较强，Arrow明显较弱，E3固定综合门失败。后续八组消融以相同E3原字为唯一对象，作用是定位交互，不从八组里挑一组替换失败候选。

对于“理解内部电路”，还需要能被干预否证的预测。例如，修改一项状态tap后，模型在哪些根可达状态改变Call/Put选择，改变了多少驻留时间，是否与推导的NDU差一致。仅用自然语言给权重命名、降低局部损失或校正输出bias，都不足以独立回答这些问题。新的联合核和尾项推导为这种干预验证提供了明确量化对象。

## 与已有最新文献的关系

此前已核对的WISP、ALTER、AgentMimic、WeightCode、CoreWSP和WeightBench继续保留各自来源与执行范围，见上一版[LATEST_CONTROL_PRIMARY_SOURCES_ZH.md](../../wsp_research_continuation_20261220_v87_6016/LATEST_CONTROL_PRIMARY_SOURCES_ZH.md)。结构化小控制器、已训练adapter后的编辑、通用语言模型修补和训练过的神经编译器分别有不同成本和先验。新论文强化的是实验区分与对照要求，不能据此声称任意权重缺陷均可由GPT直接定位并最优修复。
