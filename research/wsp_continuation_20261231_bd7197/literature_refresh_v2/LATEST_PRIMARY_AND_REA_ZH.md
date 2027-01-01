# WSP 文献与 REA 接口追加核对

检索日期：纽约 2026-12-31。以下是作者论文和官方项目结果，本轮未重跑其全量实验。本项目实际复现及 checkpoint 对照见主报告。

[A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)，12月30日：特定 CNN 可由权重恢复十个类别身份；强视觉/语言方案大量依赖数据拟合，仍落后于 backprop。权重解释能力不能替代真实数据上的质量评价。

[From Diagnosis to Repair](https://arxiv.org/abs/2612.14947)，12月9日：146/147 被接受修复只改输出层；禁改 bias 后，局部 fine-tuning 与编辑改善接近。作者提供伪逆/ridge、限定参数 Adam、随机修改和受保护样本约束等对照。[官方代码](https://github.com/FabSchmeiss/FromDiagnosisToRepair)。

[Steering Out of the Loop](https://arxiv.org/abs/2611.38097)，11月26日：特定模型关闭 thinking 可恢复作者复现增益的93%。可借鉴的是 consumer/解码对照，这个比例不移用于 HeptaTrader。

[WEBench](https://arxiv.org/abs/2611.37841) 作者摘要报告小网络任务1218/1461通过，不同数据依赖条件差别明显。[官方项目](https://github.com/StanfordBioinformatics/WEBench)。本轮没有复现该全集。

## 对当前实现的具体约束

本轮 HCSN direct 改善中，bias-only 已解释99.9026%；Pocket4 raw 的小幅优势在固定 consumer 下没有保留。两者提示必须分别检验表示、共享参数位置、输出映射和实际任务目标，不能只把训练 loss 或一个解析算子正确当作能力提升。这是本项目数据给出的判断，并非引用上述作者实验替本项目背书。

本轮 actual scorer 是所有选项共享的 768→1 scalar，不能照搬拥有七个独立输出行的修复算法。受保护样本上的约束也只保证该组样本；新增候选仍需独立未来质量门。方法带有 analytic gradients 的 QP、闭式拟合和无数据解析编译必须按实际计算分别记账。

## REA 对应关系

用户提到的 REA 按 [morluto/rea 官方项目](https://github.com/morluto/rea/) 理解为 Reverse Engineer Anything。它让 Agent 通过 MCP/CLI 选择本地分析工具，围绕具体问题收集函数、模块和运行观察，并保留证据与已检查范围。该能力不是神经权重最优编辑算法。

Hepta 的对应实现应连接：checkpoint/源身份 → 参数消费图 → 目标和可行域分析 → 候选参数事务 → 固定目标评价 → 原字恢复。原生核心承担实际 F32 读取、约束检查、修改与回滚；Agent 利用显式语义提出编辑。当前 HIA Q29 有固定域实际执行，consumer planner 有纯参数实际检查，新增 moment projection 仍需其独立编译/执行资格。不能把这些不同进展合成一个已部署通用系统。
