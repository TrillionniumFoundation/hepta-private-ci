# 固定主报告之后的连续编辑补充

本文件承接已发布的[总报告](HCSN_Stem_Architecture_Audit_20261227_ZH.md)、[18份实际模型索引](MODEL_ARTIFACT_INDEX.json)与[角色分化设计](STEM_GROWTH_AND_ROLE_EDITING_ZH.md)。本补充没有新增真实大模型权重更新，也不改变主报告中的质量与未完成状态。

## 有限锚点编辑已从公式落实为代码

新增独立[anchored_edit_candidate](../../tools/hcsn/rsi_stem_20261227/anchored_edit_candidate/README_ZH.md)，使用 NumPy FP64，在特征映射固定时提供：

- 硬保持旧锚点、满足新目标的最小 Frobenius 范数编辑；不可行时明确拒绝。
- 硬保持旧锚点、对新目标采用 ridge 平方损失的候选；正则、bias、单位和数值秩均显式。
- 对原始 FP64 锚点重算实际变化，防止丢弃小奇异方向后误称保持。拒绝结果不暴露可应用的 delta。

作者实际运行11组解析资格。独立审阅另以整体约束最小二乘和9×9 KKT系统检查5个具体例子，参数最大差分别为2.3314683517128287e−15和4.996003610813204e−16。极小ridge导致的巨大内部候选被原锚点保持门正确拒绝；该例说明只看一阶残差不足以宣称参数解可靠。[独立回执](../../tools/hcsn/rsi_stem_20261227/anchored_edit_candidate_peer_review/independent_review.json)。

这些资格属于代码和合成数值验证，没有读取真实模型或TEST，没有给三档foundation新增实证样本，也尚未接入原训练器。更新共享主体、量化写回、锚点之外的任务保持和真实质量均需另行验证。

## 最后格式入口 R7

候选源码去除一字节冗余EOF后，其AST、数学、阈值与案例均保持；同一11组和5例分别重跑，未增加案例。最新源码落定后，仅执行一次原 `just fmt --base 9f1ae4287ce04762858634d5551618aa94c6cfb4 --check`。返回1，原因仍为归档原始 `jobs.rs` 的样式差异；93份Python源与Rust原件字节保持，原formatter规则未修改，也不声称它覆盖这些研究Python路径。完整来源、命令和diff在[FORMAT_ENTRY_R7.json](FORMAT_ENTRY_R7.json)。较早R4/R5/R6及格式修订回执均留作原始过程证据。

## 远端状态仍需恢复核对

纽约时间09:32:55的实际 `h.host_health(pocket4)` 再次返回 `NOT_FOUND / tunnel_client_not_seen`，消息为客户端300秒未出现。这个连接错误不能推断原作业终态。1B初始化第二采集段、证据快照及未确认CPU请求仍保留原身份；没有重新投递模型作业。[原作业状态](remote_execution_pending/TRANSPORT_AND_JOB_SNAPSHOT_V1.json)；[最新连接回执](remote_execution_pending/TRANSPORT_RECHECK_V2.json)。

## 连续时间信用的新文献核对

NeurIPS 2026 Sydney Spotlight的Prospective Coding论文已核查官方条目与26页v2全文。其完整BPTT或spatial-only BP仍传播梯度，数万至约19万参数的任务不能代替本轮三档foundation实证。对当前HCSN固定入射state的一步敏感度，还须区分同层条件时间敏感度与跨层全局credit。[完整范围与来源](continuous_time_credit_source_review/REVIEW_ZH.md)。本补充没有据此修改冻结训练器或追加新模型训练。
