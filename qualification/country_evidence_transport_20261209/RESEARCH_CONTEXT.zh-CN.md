# 研究依据与可检验的区别

Zhao 等在 ICML 2021 研究了少样本语言模型对提示及上下文的敏感性，并用无内容输入估计答案偏好。本研究为每一对真实国家保留名称、比较方向和顺序，仅移除数值后测条件似然。冻结指标是完整候选续文本的平均对数似然差，包含结束 token。它有独立定义的成本和代数性质，不能将论文在其他模型上的改善当成本研究结果。[Zhao et al., *Calibrate Before Use*](https://proceedings.mlr.press/v139/zhao21c.html)

ICLR 2024 的多选研究在实测模型与任务中发现，有些模型对选项标识 token 存在先验偏好。NAACL 2024 的顺序研究直接调换选项，测量语义不变时选择是否稳定。Hepta #8262 的 A 始终处在首位，单份实验无法归因。新的病例改用真实国家名，在两个已知显示顺序上成对测量；顺序敏感性的单位始终是原来的 24 个保留病例。[ICLR 2024](https://proceedings.iclr.cc/paper_files/paper/2024/hash/54dd9e0cff6d9214e20d97eb2a3bae49-Abstract-Conference.html) · [NAACL 2024](https://aclanthology.org/2024.findings-naacl.130/)

McCaughey 等在 2026 年发表五项人类信息搜索实验，区分事前计划与根据反馈逐步调整。参与者的采样量随成本/收益结构改变，后几项实验中的调整并未因反馈类型而出现系统性差异。对本项目有可操作的启示，只有同时报告“先按区间决定是否查”和“依模型分数决定”，并单算取得这些分数的成本，才有机会区分调度、监控与后续学习。人类行为数据没有验证 Hepta 的神经实现。[*Adapting to information search costs in sample-based decisions*](https://doi.org/10.1017/jdm.2026.10043)

2021 年的主动取样研究同时改变经济与时间约束，并在多个实验中建模采样本身的认知努力。这里相应记录了两类真实成本：SQL 操作及其延迟，以及仅为了估计再读价值所消耗的模型前向。两类成本可以分别进入效用函数；即使工具调用次数相同，更多校准和两序集成也增加计算。[*The computational cost of active information sampling before decision-making under uncertainty*](https://doi.org/10.1038/s41562-021-01116-6)
