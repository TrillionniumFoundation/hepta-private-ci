# 系统分析审查处置与声明范围

本次新增两份设计分析：
- WEIGHT_EDITING_AND_DISTRIBUTED_CELL_COMPOSITION.zh-CN.md：权重编辑、固定表示的局部最小二乘、跨 Cell 统计合并、当前信息与数值边界、HIA 和 PoUW 的关系。
- DECENTRALIZED_LEARNING_SYSTEM_REQUIREMENTS.zh-CN.md：从实际 Agent 轨迹接入到模块网络，再到 foundation model 所需的可检验条件。

独立审查文件 Git blob 99c8455dbb9fcdcf32182ee2cebb8bdcee4219b9 针对系统要求的较早草稿，草稿 SHA256 为 840542889e4e8de72fcb44cc38070af83809862a87a4266930f05cd31b6a9a2c。它不是对最终字节完全相同的背书。最终文件与内容摘要由同目录 SOURCE_MANIFEST.json 单独绑定。

已落实的实质修订：
1. MOPD 的策略梯度形式要求教师对学生当前轨迹前缀中的已采样 token 评分；原教师自己轨迹的 logprob 不能替代。TopK 也不需要全部词表。额外任务 reward 与 DAgger 的动作纠正监督各有不同信息。
2. 当前训练器的 64 特征限制属于 validate_plan，256 样本限制属于 validate_samples_for_targets，不能泛化为整个存储历史上限。condition_estimate 被表述为数值估计。
3. 逐样本 FP64 Gram/RHS 与 action-only i128 Q48 统计路径分开陈述；Cholesky/Q24 实际局部更新本来就不依赖迭代 BP。
4. token 级可训练学生和现有 14D 两动作 head 分开建模。正文别名限制只针对该具体特征投影，不把整个共享编码接口说成只能表示 14D。
5. 提议中的图执行上下文绑定图、节点、模型版本、来源和调用/字节预算；时间租约本身不足。撤回、取消、线性化及外部效果前检查仍需实际实现与资格。
6. 每个固定版本分别稳定不能推出任意版本切换稳定；需要共同证书、明确切换合同或有限时域误差控制。

根审查另复核了固定父体 ridge 目标、RLS 更新、贡献统计合并中的单次先验、坐标变换下的正则度量、零空间编辑的不相容条件以及可观测输入别名的不可辨识结论。这些是声明假设下的数学分析，不是新增大模型训练、编辑基准或原生性能结果。

所有实验数据保留其唯一任务数、物理 forward 数、候选选择和数据切分来源。签名 self-certificate 的 96 个均匀 fallback 的失败不被写成全部非均匀证书不存在；本次 LP 的数值不可行返回也不等于严格 Farkas 证明。Native streaming 优化仍处于另行冻结源码/协议阶段，不能从预期 C 速度推定已通过。

本次发布没有实际模型调用、训练、链执行或数值实验，也没有改 Chain 资格字段。x230 的新 build/lifecycle 是独立的已执行资格；实际来源 a29、原两次前置拒绝、第三次独立安装通过和零教师调用分开记录。整体 foundation model、独立 useful work 以及 permissionless consensus 目标仍须由对应证据完成。
