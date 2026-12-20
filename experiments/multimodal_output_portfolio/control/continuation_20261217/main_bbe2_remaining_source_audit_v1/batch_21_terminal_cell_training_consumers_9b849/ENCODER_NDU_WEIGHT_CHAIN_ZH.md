# 实际 encoder → forward → NDU → 参数 → 恢复消费链

本页是固定 9b849 的静态接线核对，包含本批 50 个全文文件，以及 6 个旧已接受 production 源的 17 个零新增信用范围。不是本轮运行结果。源原身份、范围分别见 SOURCE_IDENTITIES、CROSS_REFERENCE_SOURCE_IDENTITIES、CROSS_CHAIN_REFERENCES。

## 1. 当前可直接定位的运算与接口

| 环节 | 已读实现及原 blob | 实际行为与边界 |
|---|---|---|
| 共享 encoder owner | shared_encoder.rs，de693d7e60bbee25ce132f63c6c93d643e65f5a7，14–33、146–227 | request 已是 input_features_q24；driver.encode 是具体 host/model 的执行接口。owner 每次请求调用一次并验证输出，然后 Arc 共享给 cell。接口本身没有文字/声波/像素/视频解码器。 |
| Cell 原始 observation 编码 | cell.rs，2ed26e46ec0628a227982d1a57d6879074138361，58–150 | 检查 scope、clock、candidate mask、frontier 和 checkpoint 后调用 CellInputEncoderV1::encode，核维度、范围、consumed+truncated 字节，再构造绑定 encoder/head/weights digest 的 NeuronModelRequest。具体数值 encoder 仍由调用方提供。 |
| Q24 affine head | cell_head.rs，43e2259fd71a000c953cad69b85f024e506de1e3，45–91、143–212 | 构造时保存真实 weights_q24/bias_q24 并核参数身份；evaluate 用 i128 累加 feature×weight，产生 action logits、value、uncertainty。它有真实矩阵运算，不只是摘要。此处未训练或载入多模态 encoder。 |
| cell 决策与 NDU 位置 | cell.rs，73–74、171–299 | ndu_snapshot_digest 只检查非零并传入 SparseTick 的 ndu_digest。稀疏动态、校准及预算判定之后，选择合法 mask 中正 activation 最大者；policy 为唯一动作 1,000,000 ppm，其余 0。此函数未求解递归 NDU、HJB 或多输出组合优化。 |
| 下一代更新接口 | cell_update.rs，98450a43ac2306f79dfe309628be23108f020094，全文 1–148 | learner.propose 接收 admitted dataset 的身份和预算，返回 NoUpdate 或 Candidate；框架复核 generation、参数白名单、步骤/耗时/内存及 DENY_ALL。不包含 optimizer，也不变更 live weights；这是该接口明确的设计边界。 |
| 固定非线性 task head 数值 loader | task_head_native.rs，de86c6716dc495f257f16b3f17fea66d13f7b232，1–29、98–292 | from_artifact 消费外部 manifest 和 LE f32 参数字节，核 pin/shape/有限值，得到真实 Vec<f32>。predict 对外部 features 做 gate/down/GELU/up/task/temperature-softmax。state 固定为零，required_present_mask 严格为 text+image，SHADOW_ONLY/DENY_ALL。常量列出 audio/video 位不代表已经支持其具体 encoder 或任务布局。 |
| Tabular 数值训练 → 发布 → 文件重载 | shared_terminal_cell.rs，cf41ee70b14473f8c590e3b593b0021642268709，203–258、259–428、431–499 | train 读取当前共享经验权限，冻结并读取原 ledger dataset，检查单一 support 后调用真实 fit。publish 用现有 owner 和独立签发 head 发布参数；load_published 读实际 snapshot/payload，预测前重新检查 ledger/current_registry_view。旧 payload-load 路也逐字核实际编码再建立 LoadedTabularOperator。 |

“原文件有某个 trait”与“已有具体部署后端”不同。“存在数值 head loader”与“encoder 经新数据训练”也不同。当前两个 head 数值域（Q24 affine 与冻结 f32 nonlinear task）和 tabular terminal baseline 都是真实实现，但没有在本批证据里汇成同一个全模态端到端训练产品。

## 2. 新读测试把每个边界落实到什么程度

cell_test_support.rs（c80938fd9c5d3cef972cb1d44ed56b8da99b3926）123–141 的 NDU 是 d("ndu")，159–173 的 Encoder 固定返回 [Q,Q/2]，175–219 的 Model 固定返回 drive 和零 prediction。cell_tests.rs（d37d24f5ea99b60cf07cd32aca91870665fc26f1）401–494 的 Learner 只构造候选 digest、changed_parameters 和用量字段。它们确实调用产品 prepare/infer/decide/update 验证器，但没有真实可训练 encoder 或优化出的 tensor。

plasticity_tests.rs（5c9a3d33895e647b3666b12f27c0239ad150d6fe）41–125 调用实际 accumulate_plasticity，计算并投影数值 group_deltas；输出不具有安装权限，测试不把增量写入 CellHeadV1 或任何参数文件。这补强 F20-03 的“候选数值更新存在、安装闭环未证明”，不能写成所有 plasticity 都只有字符串。

terminal_cell_owner.rs（4fd8855f1b4fec0f9c2343b0cc1872ba01f2ef28）27–265 是正面数值链：合成独立 observer 的 Q32 terminal reward → frozen dataset → fit → payload → registry/load_pinned_candidate → LoadedTabularOperator → read/abstain 数值预测。旧冻结 dataset 不因后续 ledger append 改变，新 dataset 才改变参数。570–765 又覆盖真实 owner 发布、drop/reopen、文件加载与 current registry 失效后关闭 handle。测试定义中确有冷加载路径；本批没有执行这些测试，也不把它扩写成多模态模型训练成功。

cross_owner_terminal_test_evaluation.rs（4bb79f12679da5230dd21a6d86f639b62615ca47）213–275 的评估概率是手工 7/8 与 1/8，不能当为真实候选预测。cross_owner_terminal_test_fixture.rs（b9b3b375519ee01869a9759e9d893fef7901d0de）291–347 则确实 fit/publish，并拒绝把 A-only candidate 直接挪到 B；cross_owner_terminal_tests.rs（cb71b0ebef5ee549278d071257bc0ef39b4054a4）35–116、385–405 从实际发布文件 load_preview/predict，错误 payload 不回退到内存候选。这些正面和限制必须同时保留。

## 3. 四种恢复对象要分开

1. **模型参数 artifact**：task head 的外部 LE f32 数值参数、tabular 的实际参数 payload；需精确 identity/shape/current eligibility 后重载。
2. **SparseCheckpoint / journal**：激活、eligibility、时序、成本、决策与 receipt；可冷恢复动态状态，但不自动恢复或训练 encoder 参数。
3. **Runtime binding sidecar**：模型/encoder/head/weights/校准/资源的身份元数据；绑定保证不能重标历史，不代替对应参数字节。
4. **已提交 representation/readback**：恢复原 drive/prediction 或模型结果；它有意不执行新的 encoder/forward。cell.rs 153–168 明确精确 replay 在 encoder 之前返回。

本批 runtime_binding_tests、runtime_bound_tests、runtime_export_tests、cell_journal_* 和 cell_representation_journal_tests 将这些对象分别保持。state journal 中保留 ndu_digest 只表示 provenance，不能据此判断保存过 utility 函数、策略梯度或投资组合状态。

## 4. 对原目标的具体剩余接线

若推进 encoder 初值 + 多输出 forward process + 动态 NDU 控制，下一实现必须显式给出：模态原始输入到充分状态的具体 encoder；每个输出通道的状态转移、时间和资源成本；与 mask/STOP/UNKNOWN 兼容的策略 law；可重放的 NDU 数值求值和训练梯度；数值参数更新后的候选 artifact、独立验证、受控发布与冷加载。现有 deny-authority proposal/owner/journal 可承接这些接口，但不能跳过独立准入，或只替换 ndu_snapshot_digest 名称就声称已训练。

最小验收应在一个已授权的小任务上，将 raw input、encoded state、同一 checkpoint 的数值 forward、objective/梯度、参数前后字节、冷加载复算和独立结果分别绑定。该验收只是后续设计要求；本批没有增加科学菜单或启动实验。HIA 的后端能力与独立研究结果由原冻结研究报告处理，本次没有新 HIA 运行或“全模型已支持”的结论。
