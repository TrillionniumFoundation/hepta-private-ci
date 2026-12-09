# 动态 actor 信息集与冻结生成器：独立源码复核

本次只读复核 `/workspace/scratch/b388dab2e1a1/ndu-dynamic-actor-learning` 的 actor_objective、policy_features、information_contract、policy_path、actor_experiment、qualification、plan 与协议；没有启动新的神经路径或训练。此记录在候选封包之外，不改变待执行源。

## 结论与已修正的实质问题

当前所审数学与核心接线未见阻断。最初 input_history 只有步数、内容次数、verify位置和预算等摘要，没有完整历史行动标签；live 连续状态可能只因保存这些被对照遗忘的标签而获益。已向 root 与作者报告，并在采样前修订：原三维反馈槽用动作 ID(1..6)/8、0 padding 编码完整至多三步行动顺序；没有输入真实 verify 连续反馈。history_codes 从这些标签重新计算内容次数、core次数、verify revision/step/freshness 和190初始服务预算，与实际状态逐项核对。相同成本的 image→audio 与 audio→image 不再被错误合并。

live profile 仍使用原完整 model.features，保留与已资格动态路径的逐位对照；两个 profile 都执行初态/live 特征计算，只有声明的选择张量进入 actor。receipt 的 feedback 替换声明也已按 profile 区分。

## Score identity

只优化 actor ψ，完整生成器核与 encoder 参数/缓冲固定；离散行动和随机STOP的分布随 ψ 变化。于是完整 stopped path score 为沿可适应决策的 Σ∇ψlogπψ。proper-risk PP 的两端均按原四粒子 influence c_i 计入，actor 目标 Σ(c_i−b_{−i})score_i 正确。b_{−i} 仅使用其余完整独立粒子，给定同一输入有 E[b_{−i}score_i]=0。原媒体 Gaussian CV 不应被声称给冻结生成器的 actor 提供额外梯度；当前代码已这样区分。

生成器保留 requires_grad=True 是为了保持原59块 score-retaining 前向与 VERIFY 图，并不等于实际更新它们。参数接口只返回原4个actor块；每次任务/更新与恢复要求所有非actor参数及全部缓冲和共同祖先逐位一致。硬行动路径没有未经定义的 pathwise 微分，支持 mask 只取决于离散历史、预算和有限时域。

## 新资格与范围

新资格注册18条完整路径、6个actor梯度向量、0更新：三组live原路径/新路径逐位parity，三组新input_history四粒子，并对同图上新actor-only梯度与已资格full dynamic CV的actor偏导逐块相等。还加入新四参数Adam的实际零更新checkpoint→restore门；它验证新的优化器成员接口，不冒称已有训练更新结果。

科学主分母为247固定行动词×30共同FIT输入×4粒子=29640路径；四个actor端点×120更新×4粒子=1920路径；7端点×120新确认case×4粒子=3360路径，总34920路径、480更新。输入重复四轮但创新重新取种，确认来自原有限总体的新抽样，不是未知配置或自然数据泛化。两训练seed与普通分层bootstrap只用于已声明描述性比较，不能替代familywise新确认。

本审查不把尚未执行的108分片、恢复与完整终态报告当作通过；执行还必须通过新资格、完整FIT selector/冻结barrier及失败分母核验。全域数值总定义、理想PRNG/IID和既有Hepta混合一阶身份的限制保持原声明。
