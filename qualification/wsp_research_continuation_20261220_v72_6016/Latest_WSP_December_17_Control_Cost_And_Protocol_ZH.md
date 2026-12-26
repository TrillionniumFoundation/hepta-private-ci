# 12 月 17 日新增 WSP 研究：控制、成本与复现协议

检索基准为用户日期 2026-12-20。以下三篇均按 arXiv v1 预印本处理。论文结果属于作者报告；本节只进行原文和固定源码审查，没有新增外部模型调用、机器人运行或模型训练。

## 新文献对方法选择的影响

| 论文 | 核到的关键内容 | 本项目应采用的判断 |
| --- | --- | --- |
| [Beyond Training in Human Activity Recognition，2612.29121v1，12/17](https://arxiv.org/html/2612.29121v1) | 固定零初始化CNN，逐步增加反馈及少量样本；其四数据集上常规训练仍领先。论文的39–62分钟和17.7–24.3M tokens是模型跨任务汇总均值范围，不能当作每次运行的最小/最大值。能耗来自假设换算，未测远端设施。 | 小网络的参数写入很快，不等于完整生成过程便宜。必须保留全部探索费用，也不能把从零构造实验直接视为修复已训练checkpoint。 |
| [WISP，2612.29333v1，12/17](https://arxiv.org/html/2612.29333v1) | VLM在rollout之间修改架构、历史窗口和权重，小网络在rollout内运行；反馈含图像/传感器。仿真每session最多32 rollouts；PPO按同一16个评估初态选匹配成功率的最早checkpoint。真实机器人计时排除最终30次评估。 | 历史窗口/状态记忆是独立编辑自由度；“只改权重”与允许换架构不应放入同容量臂。交互次数和总推理、验证费用分别比较。 |
| [WorldEdit，2612.21440v1，12/14](https://arxiv.org/html/2612.21440v1) | 结构编辑、学习的世界模型和梯度循环混合；程序可指定grad_step。接口假设用日志预测误差筛查，并同步重标记policy/model/critic；模型内筛查不消耗模拟器步数，但仍有计算成本。 | 将接口一致性与任务收益分层验证很有价值；这个完整方法属于混合优化，不能列作纯无梯度对照。 |

上述事实分别来自各论文的方法、实验协议和成本段。它们没有证明 WSP 普遍优于训练，也没有否定某个具备解析结构的具体编辑族。Hepta 的选择应由同一目标、表示容量和可验证数据决定。

## HAR 固定代码提供的额外核对

作者仓库固定为 [`IoTUniurb/weight_space_programming@14e79b942f668d49f4bbe9724df6ed26dc71220c`](https://github.com/IoTUniurb/weight_space_programming/tree/14e79b942f668d49f4bbe9724df6ed26dc71220c)。完整树读取未截断，共22个blob；本次实际读了以下四个文件，未运行它们，也未读取任何本地Claude会话。

[`claude_usage.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/claude_usage.py) 将普通输入、缓存创建输入、缓存读取输入三类相加得到total_in，按message id去除重复usage记录。[`collect_claude_usage.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/collect_claude_usage.py) 对每个实验目录只选择最大的顶层session JSONL，再累加该文件中的prompt记录。因而原token口径包含缓存读取；完整旁支/其他session是否已含在原主记录中，需要原始日志证明。本次树没有保存这些实际会话，不能据源码补造总费用，也不能直接把所有token视为相同能耗。

[`model.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/model.py) 确认三层Conv1D、ReLU、Dropout、全局均值池化、1024维Dense和softmax；没有在通用build函数中把全部权重清零。[`train_model_supervised.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/train_model_supervised.py) 单独构造网络、用Adam训练、按验证loss保存best weights，最后在测试集评分；这不是从WSP最终权重继续训练。

同一监督源码的split_data文档写了按类分层，但实际三个train_test_split调用都没有传stratify；它还丢弃make_windows返回的subject字段，按窗口随机切分。这个固定文件不能支持“被试独立留出”或“实际执行了分层抽样”的说法。它也不足以断定论文实际运行是否额外使用过其他入口；本节不把静态发现升级为重算结果。

仓库树没有论文各次生成后的权重或完整实验输出，且没有LICENSE文件。故这次以固定链接和源码事实保留审查，不把仓库框架误报为已经逐字复播的完整实验包，也不复制整段代码到本项目。

## 对 Hepta 下一轮的具体决策

首先固定被修复的对象。Pocket4采集端的socket缺失属于输入通道问题；改变权重不能恢复行情。Hepta Neuron的终点风险语义、共享特征表达能力和实际浮点动作，则属于可以进入离线编辑合同的对象。

状态表示与历史记忆的改变应有独立实验臂。若新增First-Passage状态、Reset历史或新语义feature，就同时报告新增维度、参数、构造费用与推理费用。不能把这些新增容量归入“相同2379参数LoRA的单次无训练修复”。

结构修复必须沿完整依赖链传播。交换Call/Put或改状态排列时，合法动作、风险支付、归一化、Continuation和缓存身份都可能变化。当前412例HIA依赖闭包核可传播已声明图上的验证失效；它不能替代这张图本身的正确构造。

质量判定继续使用真实动作和固定效用。局部读出拟合、接口预测误差、风险目标与生产采用是不同判定。一个接口修复可以先在隔离候选上接受为结构假设，再继续完成风险与收益验收；不能因为它解释了机制就直接替换生产参数。

成本账本分别记录普通输入、缓存读取、输出、工具、模型forward、真实环境调用及最终验收。缺失的远端模型能耗或token为未知，不填写为0。最终对照同时给出质量和达到该质量所花的全部已观测成本，保留无法归属的部分。

本节补充的工作是文献/源码审查。已有标准库两例和公开ICL回放各有自己的实际执行身份；它们不能替代这三篇论文的完整复现，也不能由作者结果替 Hepta 产生新收益。
