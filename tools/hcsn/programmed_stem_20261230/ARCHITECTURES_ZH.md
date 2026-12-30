# Hepta 事件基座的 HCSN 架构选择

2026 年 12 月 30 日，纽约时间。本文只引用本仓固定提交。表中的历史结果来自已有研究分支，当前目录的新增试验单列。

**当前推荐共享输入条件化的双状态事件核，把 θ 记忆、可寻址事实存储和每个角色的可编辑读出分开。** 这是针对 Hepta 的工程选择。连续状态处理时间与恢复，显式记忆处理精确召回，角色头处理局部更新。一个新任务若用更小的算子即可达到同等质量，应允许绕过大主干。此次历史工作流试验中，仅保留 θ 的混合版本就比两种动态都使用的版本表现更好。

## 取证范围

本轮 GitHub 默认分支检索 HCSN 返回 100 项，达到查询上限。按名称分页枚举到 263 个含 hcsn 的分支，对其中名称含 20261225 至 20261230 的 17 个分支读取头提交及相对主干的比较，再按架构、实验和接入问题挑选源码与报告。部分比较达 300 个文件上限，不能据此声称读完所有历史。主干核查固定点为 [f3fcce7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3fcce7363a40f408711cab88a21170b9c1a1712)，还检查了独立研究分支。分支上的补丁、归档、原生测试及主干默认能力分别判断。

更早的[固定树盘点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20d42f8a5346de730c004e6a47c4237538e76e10/research/hcsn_free_boundary_flow_20261230/REPOSITORY_AUDIT.zh.md)覆盖 8de88fd 的 30,551 个文件、4,682 个目录对象，路径筛出 4,148 个相关文件，复核 53 份来源。这里引用其范围和出处，未重做同一轮全量下载。该盘点的 259 个分支和本次 263 个分支对应不同时间点。两个主干固定点间的 [68 个后续提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8de88fd39f823b7707b6906dbe7892b8855b20dd...f3fcce7363a40f408711cab88a21170b9c1a1712)另计。

## 哪一类算子适合哪类任务

| 候选 | 既有证据 | 选择边界 |
|---|---|---|
| [统一分布 R12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/unified_cell_r12_20261031/REPORT_ZH.md)、[R19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/hcsn/native_kernel_r19_20261101/REPORT_ZH.md)、[QVI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/codex-rs/hepta-neuron/src/hcsn_qvi.rs) | 前两者有离散分布与恢复或重置传播，QVI 有移动边界、年龄队列和有限体积传播 | 适合需要完整分布或首达语义的局部预测器。不能把这些语义借给每坐标两维的均值流 |
| [紧凑 projective 与格点控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/research/hcsn_stem_20261228/ARCHITECTURE_AUDIT_ZH.md) | 已知两态事件模型上 350 轨迹、1,888 事件无预算或动作差异，移除历史信念改变 127 个动作。另一个 1,438 参数控制器在对应规则上快于三档格点 | 已知事件转移、有限期限与费用时优先紧凑算子。未知世界的模型识别仍需外部证据 |
| [输入条件化双状态 HCSNStem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py) | 32 维事件投影，多层 drive、time、gate、out 及多个输出头。层内固定输入时转移可结合 | 适合共享流式基座。原七个四维输出是坐标探针。任务需要另外定义语义、单位和读出 |
| [受保护子空间及三档直接赋权](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/audit/PROTECTED_SUBSPACE_REVIEW.md) | 用固定正交投影保护已知线性关系。若语义行沿 E 而残差落在其正交补，语义读出不受主干影响 | 适合硬约束通道。精确保持与从主干获得增益需要分别验证 |
| [关联记忆及角色读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/research/hcsn_stem_20261228/REPORT_ZH.md) | 既有三档父权重，32 维值、每库 4,096 项，11 条已知角色知识可读出。紧凑检索比稠密路径更精确 | 事实检索优先显式地址，分别测键解析、冲突、撤销、隔离和恢复。给定键与自然语义寻址之间仍有缺口 |
| [20 状态、11 角色原型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/README_ZH.md) | 4 个 boundary、4 个 ready、12 个低通量，26→28 维读出，1,144→1,232 个系数。18 个旧案例保留，新 9 个从 0/9 到 9/9，删除关键 ready 或慢记忆后旧任务各降至 9/18 | 最适合直接接结构化控制任务。旧输入域上新列严格为零的证明强于有限样本保持，不能外推到任意扩维 |
| [类型化程序编译器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/REPORT_ZH.md) | 23 条规则、34 个关系。加入正确方向的桥规则后，44 个未来闭包与关系参考计算相同，其中 13 个正动作目标 | 有限程序可编成权重。输入已有类型、事实和数值信号，执行权限仍由宿主掌握 |

### 选择与 Transformer 的比较依据

对于宽度 D、层数 L、已处理事件数 T，二态流推理保留约 2LD 个状态标量。若每通道再放 M 个 θ 模态，则该部分增加 MD 个标量，逐层各放一份才是 LMD。另计精确事实库、日志和输出头。标准完整因果自注意力的 KV 缓存随 T 增长，逐词新增的注意力读写也随 T 增长；滑窗、压缩和分组查询会改变这个比较。固定宽度 HCSN 有可控的流式状态大小，代价是压缩会丢失旧信息。稠密 HCSN 四个矩阵仍需每步约 O(LD²) 运算，前缀并行只在同层当前系数不依赖旧状态的条件下成立。

[同驱动不变域与收缩证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19f78e17db2763ec43bcc0d2228e46975f583e1c/research/ndu_portfolio_continuation_20261229/hcsn_invariant_ndu_state_v1/HCSN_INVARIANT_AND_NDU_STATE_V1_ZH.md)给出

$$
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b=\tfrac34\big[(3c+9p)/16+ha/4-b\big].
$$

当 c、p、h 落在单位区间且步长非负时，单位方形不变。同一层、同一驱动的初态误差上界为 $e^{-\sum_j\Delta_j/2}$ 乘以初始误差。跨层时驱动也改变，不能直接套用此界。快速遗忘有利于扰动衰减，也解释了精确回忆为何需要额外通道。对恒定输入的 θ 模态低通更新为 $m'_j=e^{-\lambda_j\Delta}m_j+(1-e^{-\lambda_j\Delta})x$。这是单位直流增益端口，无权代替未归一的卷积。[同模态数对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20d42f8a5346de730c004e6a47c4237538e76e10/research/hcsn_free_boundary_flow_20261230/THETA_PFT_REVIEW.zh.md)中，几何网格在 41、71、109 模态的采样误差更小，非均匀 Q4 在 201 模态才胜出。核逼近误差与任务质量分别计分。

[历史 HAR 七臂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e41939f95e1dc09ef2f0cbaf87199262204b8f3/research/hcsn_rollover_theta_20261229/FINAL_REPORT_ZH.md)中，全参数 HCSN 为 87.6485%、112.96 秒，Transformer 为 86.54%、36.8572 秒，GRU 为 87.7616%、39.611 秒，冻结 HCSN 加 ridge 为 84.3909%、6.6309 秒。秒数为整次拟合中位数。该任务支持继续研究直接读出，不能推出同等质量下更快。那里还记录了时长谱扩展后 lag 256 状态差从零恢复为 0.001807，同时字节 NLL 从 2.07901 上升到 2.15035。

## 权重编辑、分裂与任务边界

[参数场的合并读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8de88fd39f823b7707b6906dbe7892b8855b20dd/tools/parameter_field/MERGEABLE_READOUT.md)与[旧锚点保持解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/research/hcsn_rsi_stem_20261227/CONTINUATION_20261227_ZH.md)均依赖坐标和特征定义稳定。对旧特征行 A、待写行 X 和期望输出增量 R，令 $P=I-A^+A$，最小范数候选是 $\Delta W=(XP)^+R$。它精确保持 A，需要 $XP(XP)^+R=R$ 才可满足全部新目标。任何数值实现都应重算实际写入后的两组残差。编码器、时钟或归一化改变时要重放原始事件。合并摘要不能替代端到端表现。

- [生产核分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/continuation/production_v1/REPORT_ZH.md)已区分 20 个状态量与 74 个传输坐标。CellConstructionPortV1 可接无优化器候选，仍保持策略弃权。微秒步长下 Q24 逐步取整存在停滞，[Q38 余数更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/precision_v2/README_ZH.md)需要单独绑定状态和版本。
- [Q61 迹分裂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_trace_genesis_20261229/README_ZH.md)能从受见证父快照提取独立子日志，分区重排后恢复精确值。该结果未包含父继续前进时的追平切换，不能代替全部 HCSN 双状态和各角色生命周期。分化需证明不同读出行为、独立可变状态与撤销后旧请求可恢复。
- [真实图像和语音的末层曲率](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/20d42f8a5346de730c004e6a47c4237538e76e10/research/hcsn_free_boundary_flow_20261230/NDU_DECODER_TARGET_CURVATURE.zh.md)显示，存档语音有效坐标均为正，图像仍有 4.2092% 至 4.9964% 的坐标为负。局部符号不能证明共享参数的全局凸性。实际[视听配对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98f3a4adeec0339c71ad07aa58ef1749e399a6e6/tools/hcsn/renewal_organ_20261229/cross_organ_ZH.md)中 1,200 对真实观测组成的合成样本仅产生 123 次提议，80 次正确，绕过深层主干得到相同提议。
- [概率读出原始记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e53e0e6996546d50b2ba64001b09af72905f1f2/tools/hcsn/integrated_operator_20261229_r2/probability_revision/RESULTS.colab.json)中，外部 Oz 文本上 direct_nll 两个种子的 NLL 为 2.9732、2.9915，原全模型交叉熵反传为 2.7160、2.7237，同池 bigram 为 2.4459，越小越好。Alice 的测试集此前已有观察，Oz 是域外诊断。有限[中英文回复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98f3a4adeec0339c71ad07aa58ef1749e399a6e6/tools/hcsn/renewal_organ_20261229/WOZ_REPLY_ACTUAL_ZH.md)能解回预测字段，4,136 次服务变化中 3,586 次预测与参考完全相同。可逆的模板输出不能证明开放语言生成。
- [桌面实测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/continuation/growth_runtime/REPORT_ZH.md)使用固定表单、宿主时钟和明确预算。另有[手机 GPU 离屏推理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/continuation/growth_runtime/phone/REPORT_ZH.md)及[模拟器内应用回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98f3a4adeec0339c71ad07aa58ef1749e399a6e6/tools/hcsn/renewal_organ_20261229/android_lab/README_ZH.md)。三者测量不同能力。仍需跨应用实际观察、授权、操作结果、失败补偿和独立消费记录。
- [正文上的局部编辑器继承](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_body_20261229/README_ZH.md)在 21 位作者的重取位置上相对重置胜 16 次，平均损失降低约 0.145%，直接计算同一策略时差异接近浮点误差。原位置未通过。对新的作者、任务与独立宿主，仍需验证改进器相较固定强父模型在总成本后的净收益。

[当前主入口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/ndu_portfolio_continuation_20261229/natural_inputs/original_architecture_audit_v1/ARCHITECTURE_AUDIT_ZH.md)把默认产品线路和研究模型分开。此目录新增的[工作流试验和三档权重复现](TRACE804_ZH.md)检验一个具体的预测子任务，保留了未通过的结果。
