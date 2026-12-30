# 从权重编程文献到本次试验

2026 年 12 月 30 日核对各文献摘要及记录。沿用本仓实现时区分以下来源。作者指定的笔画、算式、时钟与控制规则可以直接编成系数。对无标签样本的归属、均值与图求解是数据适应。已知标注下的拟合与事后反馈是另两种额外信息。它们都可以避开梯度反传，却具有完全不同的证据价值。

|文献|可检验的启发|在本目录中的落实|
|---|---|---|
|[Goworek 等，Replicating and Extending Weight-Space Programming](https://arxiv.org/abs/2611.21449)，预印本|网络可承载一个人能明确描述的程序。自然输入的感知能力必须单独测量|[手写笔画](pen_cell.py)直接写 810 组原型和偏置，保留未编辑父权重以及三次无标签编辑。另测真实笔迹、不同角色、配对感知和错误提议|
|[Li 等，WeightCode](https://arxiv.org/abs/2611.25476)，预印本|读旧权重再编译新能力，同时核查已有行为。原论文在已有网络中安装能力|[流式校验](stream_edit/README_ZH.md)由既有加法读出组合两个子代，另将[笔迹读出变成图像原型](optical/PROTOCOL_ZH.md)。不假定同样方法能提供通用知识|
|[OpenWSP](https://arxiv.org/abs/2611.36676)，预印本|152 任务基准测试现有 360M–1.7B 语言模型上的无梯度读写。初始化、编辑与测试预算必须分列|[三档权重](TRACE804_ZH.md)在 CPU 写入并回读，和绕过大主干、固定偏移及线性变换比较。这里并未重跑 OpenWSP|
|[Physics2Weight](https://arxiv.org/abs/2611.12954)，预印本|从明确的机制构造算子和系数|[就绪度乘法](history_audit/READY_PRODUCT_ZH.md)与[连续时钟](clock_organ/README.md)独立推导。既检查有限时间误差，又保留更便宜的整数或直接公式|
|[AlphaEdit](https://arxiv.org/abs/2410.02355)|使用已知保留特征的零空间限制更新|[受保护的参数场读出](FIELD_ZH.md)在固定观测的可见坐标求解，同步检查拟合和漂移。采用了零空间思想，非原论文完整实现|
|[Zhang 等，REVIVE，ACL 2026](https://aclanthology.org/2026.acl-long.1384/)|保护主奇异方向可能缓解多次编辑导致的退化|[谱对照](PEN_SPECTRAL_ZH.md)用等幅缩小更新作对照。三代读出上强制保护前八方向未通过，不把编辑幅度变小误归因为方向选择|

## 这次的推导给出了哪些适用条件

1. **状态表示。** 外部驱动相同时，双态流收缩。保留输入条件、增加显式可寻址状态或记录实际时钟，可以让原先不可区分的任务分开。只有收缩不能保证信息一直可取。可复查[初态与持续条件的仓内理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adb081b28a1daa46552f022510e37db7a520270b/research/ndu_portfolio_continuation_20261229/encoder_state_sufficiency_v1/README_ZH.md)及本轮[固定点消融](centered_flow/README.md)。
2. **写入容量。** 对固定特征，受保护子空间的正交补决定哪些残差能被无损写入。操作数、任务选择位与读出类型是条件的一部分。原始数据变换改变后，应重新检查旧语义和未约束方向。
3. **收益归因。** 付出更多计算后，若常数偏移、缩放或更小的投影能产生相同决策，不能据此证明深层主干贡献。若由独立校验位补充信息，则要同时报告不提供该位的结果。已知目标复制的严格对照可见[仓内更正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adb081b28a1daa46552f022510e37db7a520270b/research/ndu_portfolio_continuation_20261229/known_target_copy_dominance_v1/README_ZH.md)。
4. **反馈来源。** 状态切分后继续计算可以逐字节恢复。它不推出分裂后的收益增加。在已知目标和实际可见时刻下，必须同时与强固定公式、重置改进器和无切换改进器比较。对跨任务自动写入还需要独立环境验收。
5. **效用与边界。** [混合生成元与 NDU 一致性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adb081b28a1daa46552f022510e37db7a520270b/research/ndu_portfolio_continuation_20261229/hybrid_generator_ndu_v1/README_ZH.md)的有限活动、局部矩展开和闭域条件不能省略。零耗时极限下的连续风险罚项，不能直接充当一次命中边界后的风险成本。新的 [52 例 critic 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adb081b28a1daa46552f022510e37db7a520270b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_critic_contract_qualification_v1/README_ZH.md)验证的是元数据接纳与拒绝。真实外部反馈和消费仍然单列。

## 新增的自然语言读出和证书对照

12 月 30 日补查的预印本和本次如何使用。它们没有验证 Hepta 本身。

- Ok 与 Lee 的 [Weight-Space Programming Doesn't Need Transformers](https://arxiv.org/abs/2611.22055) 在给出少量示例和编写环境的条件下比较固定架构与自行设计。作者报告检索稀疏表在相应问题上可以胜过同一编写者给出的 Transformer，同时保留预训练模型更准确这一限制。这里让[七类英文路由](intent/README_ZH.md)使用同一词证据，单独比较池化、时序和完整注意力。词表知识、检索算子、持续状态和额外设备成本分开评价。
- [WeightBench](https://arxiv.org/abs/2611.18553) 把写入、阅读、修复、判断不可行以及无数据压缩分开衡量。对应本次的可行性核查为同一观测能否对应不同任务。[旧输入](intent/RESULTS.json)上相同矩阵含不同意图，给出确定性下游读出的经验上界。换表征才可能消除相应冲突。
- Krüger 等的 [Tool Use and Reasoning are Key to Weight Space Programming with Open-Weight LLMs](https://arxiv.org/abs/2612.27474) 比较了 14 个开权重模型。其结果支持记录外部计算和复核的成本。这里按规则赋权、事后改写、开发集候选筛选、无标签图求解分列，不能把借助外部数据选择的候选当作单次无反馈写入。
- Bhattacharjee 等的 [Spec2Weights](https://arxiv.org/abs/2611.34711) 区分可证明覆盖的输入域、舍入顺序以及越过适用边界后的失效。[连续时钟界](clock_organ/README.md)、[整数就绪电路](ready_circuit/README_ZH.md)与[作用域扩展](intent_field/PROTOCOL_ZH.md)也逐项规定了输入域。图像、音频或指令样本覆盖率不是全域正确性证明。

## 循环、候选选择和实际损益

下列四项为新增预印本。方法导向均来自论文摘要，未复现作者基准。结论与这里的实验分别记录。

- Ling 等 [Self-WSP](https://arxiv.org/abs/2611.28833) 让已有语言模型提出编辑并用修改后的自身继续解题与编辑。部分随机搜索结果接近。这里的生成者仅遍历固定词场组合，不能声称它获得了修改自身编辑器的能力。[全部子集对照](pair_edit/SEARCH_ZH.md)既计算单组均匀抽样的期望，也计算指定误收代价下的排序。
- Li 等 [WeightLoop](https://arxiv.org/abs/2611.07319) 在相同观测和可编辑参数条件下考察已训练的科学预测器。Hepta 应分别记下反馈预算、目标量是否可观测、候选改动坐标和下游消费代价。重复提交同一反馈要按同一次计。预训练预测器的校正不能证明从零写成通用基座可行。
- Hennara 等 [Edits Without Abilities](https://arxiv.org/abs/2611.39858) 在视觉语言任务中区分输出格式校正与读出本领，并记录了代理目标和留出表现异向的情况。这里将[跨语言一致性](pair_edit/README_ZH.md)、真实标签、日期时间位置、可下发的草稿、消费后可回读的状态分开记分。一个层次通过并不保证后面通过。
- Elsayed 等 [Looped Weight-Space Programming](https://arxiv.org/abs/2612.41432) 将解算法题的一步写进共享块，循环次数依输入调整。Hepta 可将可定义的一步与迭代终止条件分别交给明确权重和宿主。验证时需要单步等价、初始条件、状态不变量、舍入及越界限制。迷宫等有确定算法的结果没有回答自然语言如何取得缺失证据。

## 在动作闭环中把校准与新增能力分开

- Koterov 等的 [Patch, Don't Retrain](https://arxiv.org/abs/2612.10458) 直接改已有 SmolVLA 权重来修正校准，报告模拟抓取留出有改善，在超出工作区和特定新抓取要求上失败。对应到本项目，观察到一个新图形和数字标签的绑定足以写一行，却没提供保存内容是否真实的信息。[像素纠错与权重干预](pixel_robust/README_ZH.md)只证明行交换改变了受影响动作，以及给定观测模型内可以纠错。[两端复核](pixel_pair/README_ZH.md)分别保存按钮、观察与业务计数，避免把完成标志视为成功。
- Li 等的 [Learn, Then Edit](https://arxiv.org/abs/2612.16706) 将 LoRA 学新任务与事后编辑激活条件分开，前一阶段要用梯度。这里不采用该训练阶段。对已经手写的角色列，分别比较引入关系词形、改变方向、禁止关系触发和恢复旧读头。仅有路由表现不能证明自己发现了新知识，更不能倒推已构造通用视觉语言动作模型。
