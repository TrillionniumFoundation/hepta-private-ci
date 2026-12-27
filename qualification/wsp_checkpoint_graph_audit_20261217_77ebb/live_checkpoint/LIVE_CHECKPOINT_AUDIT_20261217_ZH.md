# pocket4 实时 Laya 训练与 Checkpoint 只读审计

审计日期：2026-12-17，America/New_York。现场观测区间约 08:31–08:42 EST。本文追加到已冻结的 neuron_act_audit 十文件之后，不修改那些文件。

## 结论

训练服务确实存活，但现场没有观察到其梯度训练 worker。调度记录两次显示 COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0，当前状态 HOLD_NEW_TRAINING_FORWARD_WINDOW。服务 PID 从睡眠变为 CPU 运行不等于模型正在训练：两次都没有子进程、没有映射 libtorch/ROCm HIP，GPU busy 瞬时为 0。

最新完成候选的 adapter 仍是历史 source94a8，configured parent 仍是52adec，大型基础模型也仍是9d628。最新候选的内部ID与candidate.json文件SHA不同，不能把两者差异误判为模型更新。新的逐字节对照已经闭合历史四态诊断与当前最新完成候选的参数身份，但没有产生新的输入、episode、forward或质量分数。

## 1. 真实现场路径与身份

- 运行release：/home/alex/.local/share/heptatrader/laya-resident/releases/08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223
- 运行Python：/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python
- state root：/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533
- trainer original_config SHA：ffde1187e1fc0d28c893328920ae0f6a6a70615adad51fadcdfc85287bd54527
- evaluator original_config SHA：eba10ebcc1abdfa047144bc9cf252c7a9720c9fc4b2f44d99b9d1787fdf59bb1

配置都通过现场原文件SHA校验，只导出白名单或明确脱敏字段，没有输出凭证。

| 角色 | 实际身份 |
|---|---|
| configured parent candidate_id | 76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6 |
| parent adapter SHA | 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 最新job目录 | c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286 |
| 最新candidate内部ID | 8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a |
| 最新candidate.json SHA | 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9 |
| 最新adapter SHA | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| 前一已完成adapter SHA | f8f71a43303e13208411ecfe340ee1f5e4b87c4fef33545b6deb5b530c452032 |

最新模型文件位于：

/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact/adapter.safetensors

该文件9988 B、6个F32 tensor、2379参数；candidate.json为219353 B。创建时间为2026-11-04 17:17:07.075 EST，距本次读取约42.64天。候选状态仍是REQUIRES_INDEPENDENT_FUTURE_EVALUATION。当前检查的记录没有证明它已经得到生产采用；本审计没有检查所有外部部署路径。

parent文件：

/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3/adapter.safetensors

9572 B、4个F32 tensor、2313参数。磁盘parent没有ACT因子；历史运行时捕获增加ACT A与零B，才构成训练中的六因子初态。因此不能写成“parent磁盘有六个tensor”。

## 2. 参数与计算图

| Tensor | 最新shape |
|---|---|
| model.scorer.1.A | 2×768 |
| model.scorer.1.B | 4×2 |
| model.scorer.3.A | 1×768 |
| model.scorer.3.B | 1×1 |
| model.act_head.2.A | 1×64 |
| model.act_head.2.B | 2×1 |

现场profile明确ACT rows=[0,1]、columns=0…63、rank1，128个有效ACT坐标；总体3968有效坐标。每层relative limit=.005、global=.0025，effective merged weight范数为准，不是因子范数。

基础文件：

/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67/model.safetensors

本次只用分块读取做SHA和解析header，没有加载模型。实测643835514 B、170 tensor、321908998参数；完整SHA 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204；header SHA 22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984。来源convaiinnovations/laya-multilingual revision e4e9ddf21a7b1903b7acffd8814ad4307bf63a67；encoder jhu-clsp/mmBERT-base，ModernBERT 22层、宽768、12 attention heads。它是Laya PRICE+ACT图，不能与Current100k769美元头、HCSN166或fit534324F64混用。

## 3. 新的现场字节验证

已将最新、前一候选、configured parent三个小型adapter下载到独立私有/tmp目录，逐份完整SHA校验。compare_live_adapters.py手工解析safetensors的dtype、shape、offset、数据覆盖与finite，不导入Torch。

验证结果：

- 最新六个tensor的每一个F32 word，都与此前source_act_snapshot_4.npz中的source_factor完全相同。
- configured parent四个tensor的每一个word，都与此前捕获的parent_factor相同。
- 最新候选相对运行时六因子parent改变2251个数值参数，与原candidate记录相符。
- 最新与前一个完成候选之间：ACT A改变19个坐标、ACT B改变0；scorer.1 A/B改变1536/8；scorer.3 A/B改变669/1。
- 这些因子差异只用于身份/变化描述，不替代有效矩阵norm或质量结论。

最终本地验证结果：LIVE_ADAPTER_COMPARISON_v2.json，SHA 403e2f0329ac98aaa2875da21346695d6286c4308dd39dec603fa614d7ab38f2。它在临时目录重置后从保留的原tool字节重新计算，逐参数数值结论完全复现；采用promotion_not_demonstrated_in_inspected_records字段，明确没有穷尽所有外部部署路径。初版结果和范围修正的身份保留在私有证据包中。

历史四态仍然是旧PRICE训练输入。新的身份连接使既有联合可达性结果绑定到当前最新完成候选的同一参数字节；并不使旧输入变成fresh，也不声称当前所有新输入都满足相同边界。

## 4. 真正的等待原因

08:35 EST时control/status.json：

- state=HOLD_NEW_TRAINING_FORWARD_WINDOW。
- reason=TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。
- waiting_stage=NEW_TRAINING_FORWARD_WINDOW_PREFLIGHT。
- RUNNING=0，COMPLETED=114，FAILED=2。
- training_data_refresh_performed=false。
- 下一日历资格时刻为2026-12-17 17:15 EST；status明确日历资格不是worker准入，未来数据可用性没有证明。
- 之前最新候选NO_FORWARD_TRIAL，原因NO_CONTINUOUS_OPEN_WINDOW_FITS。该状态不是模型性能拒绝。
- completed_jobs_are_cumulative_updates=false，每个episode从同一configured parent重新开始，optimizer每job重置。114次完成不是连续累计114轮参数训练。

08:42 EST再次读取时，主要状态和计数未变，但current_blockers又出现HOST_FULL_MEMORY_PSI_PRESSURE。08:35时资源门没有这个blocker；应保留时间差，不把动态资源压力写成恒定原因。

数据就绪状态是另一个独立问题：source-readiness为HOLD_NEW_FUSION_WINDOW，24项INPUT_UNAVAILABLE，usable0/unusable24，原因是完整历史跨度不足、最后authoritative quote过期、endpoint与path coverage不足。最后quote时间2026-11-03 23:59:12.990 EST，读取时约43.36天旧。当前训练status自己标明没有执行source check，所以不把这个独立source hold错误写成当前calendar preflight的直接原因。

manual-hold.json不存在；两份旧error记录active=false，是已解决历史错误，不应当作今天仍活跃的阻碍。

## 5. 当前原生NDU连接再次实证

现场重hash以下六个运行源码，全部匹配当前config pins与旧审计身份：

| 源码 | SHA-256 |
|---|---|
| model.py | 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d |
| resident_model.py | 5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb |
| resident_train.py | cfea96538a918048fa76e6e117f08e932968aca9cf0ef93f4139031bd2bb745d |
| resident_training_v2.py | 4fe1f0131d75fea5b566e5a38971d785d0e3dd1dd05d99ae594e83fe86b06085 |
| resident_action_v2_research.py | 57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674 |
| native.py | 3d9457539ae4023e4c6d3bb76094277d981be220bdc6207a6a4da3aef53a58a4 |

native.py实际代码仍然把instant=-loss/n、discount=exp(-dt/3600000)送入native utility，并检查Brier单位。实际源candidate的native_function是codex_hepta_ndu::evaluate_recursive_utility；receipt digest 3b21e72d8fca24e8d630862f6b855d3340a2f0c8e3024879ce87833363cf4fa9，value=-.24927276745438576。它已经连接原生NDU，但目标仍是PRICE预测评分。没有新计算该NDU，也没有将ACT/CallPut/FirstPassage的金融效用自动接入。

最新旧训练episode记录为32条PRICE行、64个PRICE更新，40条closed ACT行、80个ACT更新，总wall约100.904秒。它不是二十小时长训练。PRICE候选/parent Brier=.9829791057854891/.9836789630353451；CE=2.3504293709993362/2.352705989032984。均是训练内记录，不能作为新heldout收益。

## 6. 所闭合与未闭合

此次闭合：实时服务角色、当前调度状态、configured parent、最新完成候选和基础模型的原件身份；实际参数与历史四态捕获的逐字节关联；当前关键源码与NDU效用语义。

仍需真实证据：恢复/取得满足原合同的新数据与路径覆盖；原完整前向窗口和计算资源准入；候选冻结后的独立episode质量与同预算训练对比。不能通过取消源门、改阈值、把旧行重复算fresh或把服务存活算成持续训练来闭合它们。

本轮所有pocket4操作只读，没有重启服务、修改配置、更新权重、模型forward、optimizer或发送订单。Mac仅有审计job日志及私有取证副本写入。

## 7. 原工具回执与环境中断

五个Mac桥job均succeeded/exit0、output_complete和output_durable：

1. 1a28432ecf6-774e-21ca：inventory，2026-12-17 13:31:02 UTC。
2. 1a28434870e-774e-21de：progress/config，13:32:46 UTC。
3. 1a28436a430-774e-21f5：status/base hash/header，13:35:04 UTC。
4. 1a284387c03-774e-2206：小adapter完整传输，13:37:07 UTC。
5. 1a2843d753c-774e-2230：运行源码/第二进程状态，13:42:30 UTC。

使用唯一stable idempotency keys，无超时后换key重发。全部通过已配置Mac到pocket4的BatchMode+StrictHostKeyChecking SSH路径。前四组原tool receipt、原stdout、只读remote脚本、私有adapter和本地验证已落/tmp/wsp77ebb_live。第一组JSON时间戳应使用payload_stdout.json或原read_receipt恢复精确整数；display decoded.json曾经过JS Number，不作为精确ns原件。

本地executor在第五组完成后offline，最后本地文件写入失败；因此第五组原回执与本报告额外保存在Mac私有审计目录，未丢弃任何远端结果。该中断不改变已成功完成的现场读取。

## 8. 恢复与复现

随后executor恢复，确认/workspace保留而/tmp已重置。原日志内容仍保存在functions执行态及Mac durable job；全部五组原receipt、精确stdout、只读脚本与三个adapter已恢复，并再次校验SHA。重新运行逐tensor比较得到最终v2结果，科学数值与第一次一致。已冻结并推Git的前一批neuron_act_audit文件没有修改。

工作区仅保存本报告、比较源码、最终结果及小型manifest；较大原始证据包保存在Library私有文件，原模型/激活不进入公共Git。Mac独立备份仍位于/tmp/wsp77ebb_live_77ebb15844ef_20261217，备份job为1a284418209-774e-225c，succeeded/exit0。

复现比较程序：python compare_live_adapters.py <evidence_root> <historical_source_npz> <new_output_json>。它拒绝SHA不匹配与已有输出文件；不会调用模型、优化器或网络。
