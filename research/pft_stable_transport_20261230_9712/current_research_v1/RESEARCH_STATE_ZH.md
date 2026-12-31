# PFT、共享权重与 Hepta：当前可复核结论

本文件跟踪固定源与已观察结果。原研究目标是从输入/目标行为构造权重，并形成可接受、可组合、有实际收益的 Hepta Cell 编辑过程。目录枚举、源码审阅、有限数值结果与完整系统运行分别计数。

## 已完成的推进

- **论文接线已合入**：hepta-papers 的 journal/jmlr 提交 [2492b603](https://github.com/TrillionniumFoundation/hepta-papers/commit/2492b603c3731dd0de75b9986ae7cf504d490770)。固定基稿 56a5046e 的全部 33 份 TeX 引用闭包（248576 B）由独立审阅者全文阅读。Root 全文复核框架、分析、场几何和新增附录；新增共享静态路径兼容性、固定 body 保护 head 的两项命题及完整证明。标题、已有定理与实验不改。未执行 TeX 编译；catalog CI 不等于 PDF 编译。
- **Cell 逆编译已实际往返**：[fafbdcff](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fafbdcff5d93a502ffffc69b566271328d3b1db3)。已知观测律与可设计 eta/r 的内部解域内，从置信边界与期望时长构造参数；4 正例走原前向求解器、4 拒绝例、328/328 检查通过。最大记录误差 1.5543122344752192e-15，源前后相同；完整结果与外层退出/资源记录已保存。
- **事件梯度已实际有限验收**：[abdafb03](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/abdafb036ed99148a52b5f57a406fba2cbac88c7)。18 组、174/174 检查、12 完整返回与8预期拒绝，涵盖矩形 reset、移动 guard、running/junction cost 与 h/r 梯度。当前给定事件 jet 的实现通过；原 Phase flow 的 hodograph 事件定位、reset、余段 forward/reverse 接线已完成固定源码，等待实际运行。
- **精确联合保护源已发布**：[7dd45d79](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7dd45d79122ae19cdd0793598ee369973e0c912a)。保留原44列固定 D，加入32个已曝光点的精确父分数保护，形成3行共228条等式。未修改旧 solver；六批 GA=E 和一次 Schur 求解，成功须同时直接验等式、共同 dual 与能量；不相容须实际物理零向量。源码/理论已审，实际 rank、能量和候选等待新一次有限执行。

## 从原目标到可解问题

PFT 原稿的初态包含参数、优化器记忆、上下文；采样律、动力学和终端成本也须指定。token prompt 与答案给出的是网络响应约束。FBSDE 的适应过程存在唯一，不能直接用作未知历史权重的可识别性定理。

共享静态参数的构造有明确入口。对已给完整轨迹与参数线性场，令 A z=(B_i z)_i、Gamma=A* A、c=A* v，则共同实现的必要充分条件为 ||v||²−cᵀGamma†c=0。满足时 Gamma†c 是最小范数代表。未知轨迹和一般非线性网络仍要联合求解，切模型仍要控制非线性余项。

固定 untied head 和 body 后，X=[K,H]、B=[0,D]、G=XᵀX；共同可达当且仅当 B=B G†G，可达时 DeltaW*=B G†Xᵀ。这给出一个指定父模型与 metric 下的最小编辑。物理 Cell 必须共享同一 Gram 和 multiplier；把各自完整目标的局部编辑相加通常错误。完整 SPD metric 的跨块项也必须保留。

## 当前阻断状态

| 问题 | 当前证据 | 仍需闭合的部分 |
| --- | --- | --- |
| 历史全权重唯一反演 | 一般命题被线性反例及适用架构的 gauge 对称性排除；可构造编辑已有精确子问题 | 约定参数化、观测、先验和可实现目标，不能把最小代表称历史真值 |
| 原44列精确 head | a70d423 的实际 Colab 解，rank44、264项原/修复等式验证，剩252维仿射自由度 | 扩充真实保护范围与任务收益 |
| 新32点共同保护 | 新76列 Schur 源和证明均已审 | 实际可行/不相容见证、rank、附加代价和完整运行终态 |
| 存储后的权重 | 31f4fe4e 的384词 RNE与旧候选逐字相同；旧132严格等式有非零残差，96项保护仍在盒内 | 新联合候选的228项存储残差、native计算和实际生成检查 |
| 已曝光点保持 | 旧候选新增32点严格联合门0/32，argmax31/32 | 新候选修复；使用过的32点不能当新的留出 |
| Cell stopped belief | 已知法则下4个逆编译目标原前向复核通过 | 一般观测律、共享参数、多 Cell 真实策略收益 |
| HCSN reset | 边界法向梯度已修；给定 jet 的单事件实现174检查通过 | 原flow事件定位、域内轨迹、连续/事件敏感度一致；Brownian hitting另需理论 |
| HIA效率 | 已有原生算术核与限定资格；raw-F64 bank4完整路径仍约为Python rowwise的1.51和1.45倍 | 保持同输入/输出和全成本口径下取得真实加速 |
| 去中心化 | 共同统计量和物理坐标分块公式明确；现有数值块计算是单进程 | 多运营商实际执行、共同父版本、异步冲突、通信/失败成本及跨源保持 |
| 活跃模型闭环 | Runtime有inactive artifact持久化/恢复程序；Chain读取的边界仍有HOLD/DENY | 质量接受、活跃父版本切换、消费、回滚与长期收益的真实闭环 |

## 相关仓库阅读边界

论文阅读针对 journal/jmlr 的实际引用正文，不用 main 目录历史 concept_only 标签代替。hepta-private-ci 的本线程实际结果全部绑定明确源码、输入和提交。Hepta / hepta-runtime / HeptaTorch / heptatrader / Trillionnium-Chain 的跨仓记录见已读 R9 审计与指定源码；其中目录/差异清单不是每份程序全文审计。Runtime 的 weight_artifact.py 已全文读，Chain的模型准备、adoption、consumer、learning scope/completion指定文件已读；这些文件不等于整链实际训练完成。

跨仓原始索引：[R9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d433261df0bea0d0e1925f4f17f812e227e9569/research/pft_inverse_boundary_20261231_debb7f791085/audit_increment_r9/PFT_HEPTA_RESEARCH_AUDIT_R9_ZH.md)。每个提交是固定观察点，后续别的线程可继续修改仓库。

## WSP 方法对照

Root 已打开原作者博客与两个作者预印本。原 WSP 的局部机制修复已有作者报告，跨任务研究的16条轨迹有6条最终保留原权重；WeightCode强调保存可重新构造更新的程序，并对标签求解、有限差分规定单独协议。它们支持继续研究可诊断、可重放、可接受的编辑程序，不能代替本项目的原始运行证据。

- 原作者博客（作者报告，非本线程复现）：https://rikiyat.github.io/blog/weight-space-programming/
- 作者预印本（作者报告，非本线程复现）：https://arxiv.org/html/2611.09382v1
- 作者预印本及其主协议边界：https://arxiv.org/html/2611.25476v2

本线程的固定目标线性求解与 WeightCode 主协议排除的标签驱动求解，需要按不同任务合同解释；此处未向投稿论文新增这些预印本引用。成本需累计编辑器、feature forward、搜索、验证、存储、通信和失败部分；缓存后的增量代价与第一次取得特征的代价分别报告。

## 新的证明与固定接线

[token_observation_identifiability_v1](../token_observation_identifiability_v1/TOKEN_OBSERVATION_IDENTIFIABILITY_V1_ZH.md)证明：有限正间隔 greedy 观测，在明确停止判定稳定的连续参数邻域中具有相同输出；softmax有限样本正支持不等于分布不可识别；显式FBSDE未知drift反例说明正向唯一性不能代替系数反演。独立审阅发现的停止规则量词已经补齐并终审通过。

[hcsn_phase_event_bridge_v1](../hcsn_phase_event_bridge_v1/THEORY_SCOPE_V1_ZH.md)包含原Phase4非线性向量场的hodograph首次事件、reset、余段积分与16参数forward/reverse梯度接线。独立全文阅读14文件109758 B，原8依赖不改；正常执行计划7轨迹/16积分/5既有exact API。当前是源码通过，实际结果尚无。

[joint_schur_actual_v1/stored_f32_bridge_v1](../joint_schur_actual_v1/stored_f32_bridge_v1/STORED_F32_JOINT76_BRIDGE_V1_ZH.md)的五文件条件性RNE/228残差/192保护门已通过独立静态审阅。绝对native分数定义补齐固定bias，数值源不改；仍须先取得compatible Schur实际解才允许新cast。

## 当前执行事实

belief与给定event jet的实际结果已完成并推送。新一次HeptaRuntime主机发现仍返回tunnel_client_not_seen。本地环境随后恢复，已观察Python3.13.5、NumPy2.2.4、SciPy1.15.3，Schur10文件及Phase14文件已物化并逐字匹配；既有2765970 B归档完整SHA匹配。两项新的科学执行尚未派发，等待最小本地外层记录完整终态和资源。GitHub Actions备用入口仅为未引用对象，未推送workflow、未触发科学。

没有把旧UNKNOWN改名重跑，没有小时续研任务。源码准备不等于结果通过；没有证明20小时持续执行或所有blocker闭合。
