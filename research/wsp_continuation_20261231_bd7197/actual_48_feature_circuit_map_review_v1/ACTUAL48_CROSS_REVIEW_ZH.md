# 实际 48 维电路图与双行头几何交叉审查

## 可采取的结论

两份不可变资料一致：Pocket 的最终电路图 tree `678d7f881d7ba9f11bd01ce220f8e0a182b3d0b7` 与头部几何 tree `1434693e63dfbc1980d40442b24bf1340056245b` 均对应原研究 pin `6b10376f5497738146388dbca5a7d4df130cf185`。本次独立读完并核对 9 份映射源码、4 份预算/历史资格绑定，逐个检查 48 个坐标、96 个参数字地址和 12 个假设索引；没有新权重数组读取、head、Core、原生调用、优化、训练或 ref 更新。原字身份和检查清单见 CROSS_REVIEW.v1.json。

当前可以可靠规划的是一个受严格子空间限制的**终端分类头**。它已有联合 belief，不是缺少整块 posterior；现有两行也不是已证明独立的金融 Call/Put 或 Continuation Q。下一项有意义的权重研究应先判明“所需动作函数能否由当前输入和合法系数表示”，再决定只改头或扩状态/接口。

## 源码确定了什么

输入前24维来自四个 primitive 的4个一次项和20个三次单项式。四个 primitive 是 fast/slow 第一层 boundary/ready 各自的符号差分，不能把24个特征称为24个独立状态。后24维是12个静态模型假设×两个当前符号的联合后验。每个假设的质量可由 q_plus+q_minus 恢复，条件符号概率也可恢复；假设 H 自身没有额外切换核，hazard 作用于隐藏符号 Z。依据为 task_model.features/primitive、clock_model.UnknownBayesBank、contract.joint 和 run.predict。

六个字段均为2×48、384B的 little-endian F32，实际 consumer 是 contract.score 的两行 F64 dot 后取 row1−row0；不是旧2×24 helper，也不是上游 Stem.readout。所有字段中心对称，parent 的 q 列为0；只有 primary 还要求每个 q 对列反号且有效 a>=0。因此 primary 实数族至多24+12=36个语义自由度，不能把96个存储字当作96个独立可编辑维度。

真实成本是原 RMS 尺度加权的**实际差分 L1≤4**，还要求等于真实两行绝对编辑成本。原354行资格和固定字段 SHA 仍有效限制候选。Frobenius 最小编辑是一个辅助几何结论，不能替代该预算。parent/candidate 已居中，没有额外共同模可供免费改善。依据为 posterior_guard.certify 与 frozen_stored_ops.additional_stored_check。

F32→F64 是精确提升，后续两行点积与相减仍会舍入。实数等价的单 dot 或共同模重参数化不是逐位等价。几何稿中的原 gamma99 包络只绑定已存特征及算术模型；它不是 feature-generation、真 belief 或真实收益 law 的误差界。

## 对用户六类目标的工程判断

| 目标 | 当前结构 / 可直接编辑 | 需要新增或另证的部分 | 当前证据边界 |
|---|---|---|---|
| 状态表示 | old24和q的加法读出；可改合法差分系数 | 若任务依赖状态×belief交互、未编码历史或收益关联，证明充分性或补输入 | 未找到真实history碰撞；不能只凭低收益宣布编码缺陷 |
| First-Passage / Reset | 可定位 input_projection、第一层 drive/time 与 boundary/ready 路径 | age、phase、hit/reset若影响许可或收益须有Markov记忆；改变core会失效缓存 | erase和uniform-q消融不是新first-passage重置策略；解析边际化可能已足够 |
| Call / Put | 解析内核局部量已融合steady；外层只消费分类差 | 明确payoff、单位、期限、成本与独立价值输出，必要时新moment接口 | 当前raw两行未被建立为金融价格，中心对称不是已发现错误 |
| Belief | 完整joint24已存在；非负a可重权假设符号对比 | 动态假设切换、真实law校准要新核/证据；质量方向需要适当读出 | pure-q重权有代数解释，整头含old24时不能自动解释成Bayes；数值正确不等于校准正确 |
| Continuation Q | 原头是最后隐符号分类；合法改头仅改变分类决策 | 停止/继续语义、动作成本、时域、许可及转移；变化且未输入的成本无法靠同一head恢复 | 无真实Bellman残差或continuation收益证书 |
| NDU全局控制 | 可另行编译解析mean/second-moment头 | 隐累计收益一般需要p,s及必要t或等价统计；还要终值law与风险profile | 新有限H3内存结果不把旧2×48头升级为全局价值控制，也不证明真实checkpoint改善 |

两项时间/干预细节必须保留。HCSN 的终端零输入查询是可带 forcing 的仿射步；EWMA额外衰减；Bayes不作额外预测而仍对应最后真实观测。这是原冻结任务的定义，不能自动称为 off-by-one。reset_belief 消融只把供读出的 q 换成1/24，没有重新运行滤波；erase清boundary/ready/memory再执行原查询，没有新增hit/reset事件循环。依据为 task_model.ObservationBank.terminal 和 run.predict。

## 能落到接口上的下一步

建议用独立命名空间管理 outer_f32_head、first_layer_core、filter_model_constants、dynamic_filter_state 和 new_action_moment_interface。每个编辑句柄必须携带 source/consumer、字段role、384B解压数组身份、原RMS、输入缓存与查询时间语义。详细字段和判断顺序见 ENGINEERING_INTERFACE_PROPOSAL.v1.json；这是设计稿，不是已经实现或执行的 API。

现有 primary 的 q 第k组可精确定位到解压 payload 偏移96+8k、100+8k、288+8k、292+8k，四个实际F32值须为(−t,+t,+t,−t)，t>=0；它不是NPZ容器内的偏移。old24每列两行必须耦合更新，并从材料化后的F32字重新取得实际有效改变量。原solver delta 与有效分类改变量的符号相反，不能混用。

纯head修改可复用完全同源的缓存特征，但必须重核实际读取分数、原354约束、原RMS成本、数值包络、全部任务/价值门和隔离事务恢复。改core/filter/query/reset则按依赖关系失效相应状态与缓存。改成本、payoff或动作许可可能不改变特征字节，却改变价值问题，也必须重新资格。

## 已证明但尚未实证的限制

CONDITIONAL_COUNTEREXAMPLES_ZH.md 给出五类精确结论：纯q的固定prior重权；q已含模型质量但反号子空间会消去它；隐藏累计收益关联导致p-only控制不足；old24与q相加不能表示一般XOR交互；共同模/金融raw通道的条件性误差界。每一项均明确可达性、信息集和任务语义前提，不能替代真实checkpoint缺陷定位。

特别地，新V8 H3实际结果的两个相关收益law都选择树213；H0相反最优停止动作是单独反例，不能在报告中混称。当前最直接的结构线索是“先查合法读出是否丢掉已经存在的q质量或必要交互，再查缺失的成本/累计收益信息”，不是泛泛要求重新训练，也不是宣称这些缺陷已在真实网络得到证实。
