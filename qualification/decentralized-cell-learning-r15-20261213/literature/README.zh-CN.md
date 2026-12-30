# 在用户运行 Agent 时学习，现有论文支持到哪一步

截至 2026 年 12 月 13 日，下面选取 10 篇正式主会论文。ICML 2026 三篇按 PMLR 正式摘要核对方法和适用范围，其余按会议论文集与正文核对。文中给出的对照试验是建议，尚未在 R15 中按这些论文完整复现。

**最值得先验证的是共享冻结底座、来源独立专家和可撤回的路由。** 这条路线已有语言模型实证。让每位用户训练自己的新底座、靠增加连接自动获得跨模型能力，还缺少对齐机制和独立任务证据。局部解析写入与完整训练的成本也要分开计算。

## 一、哪部分训练可以不用反向传播

**1. 给连续写入限定子空间。** Siyuan Li 等，[Modality-Decoupled Online Recursive Editing](https://proceedings.mlr.press/v306/li26ji.html)，ICML 2026。M-ORE 对文字网络与视觉投影分别维护局部性统计，在固定正交低秩子空间作 Sherman–Morrison 递推。固定维度时每次更新的开销不随既往编辑次数增长。可写方向受子空间约束，且论文任务已给出纠正信号。用户动作是否正确仍需评价。[edit](../edit/README.zh-CN.md) 每次可重选交互特征，已有撤回和传输对照。可加固定基底递推臂，对同一事件流报告旧任务漂移、撤回重建误差与收发总时间。换基底时不能直接沿用旧坐标中的逆矩阵。

**2. 把外部记忆当成强对照。** Yue Che 等，[Mitigating Memory Interference in Lifelong Model Editing through Multi-Head Hopfield Retrieval](https://aclanthology.org/2026.emnlp-main.1699/)，EMNLP 2026。MH-HoReN 用多个子空间的关联检索分数选择记忆。作者在[限制节](https://aclanthology.org/2026.emnlp-main.1699.pdf#page=10)说明各模型适用的头数不同，在 WikiBigEdit 的语义近邻上仍会误匹配，压缩同簇记忆也会引入干扰。[refit](../refit/README.zh-CN.md) 排除相同输入和前缀，这能防重复，不能测出近邻串扰。应把同意图改写、同实体不同要求、无关请求分别成组，对比同字节预算下检索和参数写入的正确率。

**3. 解析更新的核心耗时只占训练的一部分。** Momeni 等，[AnaCP](https://proceedings.neurips.cc/paper_files/paper/2025/hash/699b19e638a086ed3a6d1710c5aea504-Abstract-Conference.html)，NeurIPS 2025。用解析对比投影适配预训练特征，后续增量不需要梯度。作者的 [CIFAR100 与 DINO-v2 示例](https://proceedings.neurips.cc/paper_files/paper/2025/file/699b19e638a086ed3a6d1710c5aea504-Paper-Conference.pdf#page=10)共 558 秒，首次适配 365 秒、抽特征 188 秒、解析部分 5 秒。换成较弱的 MoCo-v3 就未追平联合微调。R15 同宽网络的解析门控首选命中 67.83%，温启动再做 4 轮 BP 为 68.44%，随机 16 轮为 68.27%。这些数字从 61 位特征开始算，不能推出从原始对话训练底座也省时。应同时报告首次表征构建、后来每户更新，以及达到预定终局质量的总耗时。

**4. 并发快权重需要明确读写归属。** Jian Yang 等，[RW-TTT](https://aclanthology.org/2026.emnlp-main.232/)，EMNLP 2026。每次解码带请求归属、版本和读写标记，合批兼容阶段，写回所属请求。其[限制节](https://aclanthology.org/2026.emnlp-main.232.pdf#page=9)限定为已有更新规则、单卡八流的吞吐实验，未测跨节点并行。[adapter](../adapter/README.zh-CN.md) 已分离停止授权和等待旧读结束，[bridge](../bridge/README.zh-CN.md) 接收获准事件。下一步可让多条会话交错读写，逐项比对独立串行结果，再测撤回期间的排队时间。会话私有写入不得直接成为共享权重。

## 二、Cell 之间怎样建立可检验的连接

**5. 独立专家首先要有共同坐标。** Shi 等，[FlexOLMo](https://proceedings.neurips.cc/paper_files/paper/2025/hash/f2621bfa8b39cd3c5a361273aa7ec4db-Abstract-Conference.html)，NeurIPS 2025。各方以同一冻结公共模型为参照，独立训练前馈专家和路由向量，推理时可增删专家。[第 3.3 节](https://proceedings.neurips.cc/paper_files/paper/2025/file/f2621bfa8b39cd3c5a361273aa7ec4db-Paper-Conference.pdf#page=5)要求结构对齐。该结果不能推出任意厂商的异构隐藏层可拼接，停用专家也无法证明所有历史副本已删除。[circuit](../circuit/README.zh-CN.md) 对齐的是输出接口。可比较共同底座上的独立专家、同预算单一专家和仅在动作层选源三种方案，按来源退出前后分别评分。

**6. 让弱设备参与时要测未被选中的专家。** Tran 等，[UB-SMoE](https://proceedings.mlr.press/v306/tran26f.html)，ICML 2026。联邦微调中，专家使用失衡和离散 Top-K 选择会削弱学习信号。其动态路由重分配使用量，伪梯度给未激活专家补充更新。该方法依赖可训练的专家参数。只读取外部 Agent 的可见动作无法直接获得这些梯度。[joint](../joint/README.zh-CN.md) 在已知合法菜单下匹配四路动作，测了逻辑轮数。仍需按设备预算分别报告专家激活率、连续未更新轮数、最弱设备终局收益与通信量，并用相同样本量的均匀路由对照。

**7. 选中谁与如何组合是两个实验。** Feng 等，[DAG-MoE](https://proceedings.mlr.press/v306/feng26v.html)，ICML 2026。该工作让轻量模块学习已选专家间的聚合结构，以有向无环图扩展普通加权和。论文验证语言模型的预训练和微调，未由此确定跨设备链式调用的延迟。[edges](../edges/README.zh-CN.md) 已从正前提和效果编译事实订阅图，[native](../native/README.zh-CN.md) 已用 HIA 执行 14 个有界动作。这里的规则和共享词表使依赖可直接求出。若要证明神经连接自行形成，应固定选中的专家、激活预算与数据，比较加权和、学习图和保留入出度的随机重连图，同时记录关键路径与真实终局。

## 三、怎样判断模仿学到了能力

**8. 先排除相同教师习惯的重复计数。** Chenghao Yang 等，[When Agents Look the Same](https://aclanthology.org/2026.acl-long.478/)，ACL 2026。动作图相似度与回复模式相似度诊断非必需的行为趋同。[限制节](https://aclanthology.org/2026.acl-long.478.pdf#page=9)说明 18 个模型主要对同一参照比较，任务限英语客服。相似性不能单独证明训练来源或任务能力。[complement](../complement/README.zh-CN.md) 已把同题事后选择与跨题选源分开。还可在许可轨迹上排除任务强制步骤，结合失败重叠和逐个移除教师后的终局变化，判断新增来源是否补足独有能力。

**9. 静态日志没有记录学生偏离后会发生什么。** Gengsheng Li 等，[Guided-OPD](https://aclanthology.org/2026.emnlp-main.1424/)，EMNLP 2026。在同一回合序列中混合师生动作，逐渐把教师干预概率降到零。[三个环境](https://aclanthology.org/2026.emnlp-main.1424.pdf#page=9)均为文本观察、离散动作，师生同属 Qwen3，跨词表和开放 API 迁移尚待验证。[local](../local/README.zh-CN.md) 已在可操作的模拟器中改变训练轨迹，[retail](../retail/README.zh-CN.md) 只从历史提议学撤单。可在同一隔离模拟器比较只读日志、逐步撤去指导、学生独立探索。最终评价关闭教师，并计入训练时的教师调用。

**10. 教师拦截错误会改变学生见到的状态。** Park 等，[Persistent Teacher Anchoring for Tool-Using Agents](https://aclanthology.org/2026.emnlp-main.2702/)，EMNLP 2026。学生先提案，教师核完一整轮才允许工具执行，再接后续强化学习。作者[明确指出](https://aclanthology.org/2026.emnlp-main.2702.pdf#page=9)强化学习前的蒸馏阶段看不到被拦截调用本会造成的错误状态，仍支付教师推理成本，实验也未覆盖数据库操作。R15 零售四源均值在 114 题中终态正确 93 题，始终不动已达 96 题。应在可回滚副本中另测误动作后的恢复率。教师纠正、用户确认、学生独立成功分别记账。

## 建议的验收顺序

先用保留的账户和新任务比较全空、强单源、复制同源与独立专家，在不接教师的执行阶段同时报终局、误动作和总成本。接着固定数据量扩大节点数，再固定节点数增加独立数据，分开估计并发和数据多样性的贡献。最后冻结规则、预算及任务抽样方式，在未用于改进方法的样本上评价。以上论文没有把训练量、路由活动或行为相似度验证为可直接结算的有用功。
