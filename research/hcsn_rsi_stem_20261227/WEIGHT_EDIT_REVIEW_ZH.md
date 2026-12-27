# HCSN 干细胞权重编辑器独立审查

本文保留首次设计与对应资格的技术说明；后续三档训练、完整 latent、冻结测试及新增角色的当前状态见 [HCSN_Stem_Architecture_Audit_20261227_ZH.md](HCSN_Stem_Architecture_Audit_20261227_ZH.md)。复现命令以 [源码 README](../../tools/hcsn/rsi_stem_20261227/README.md) 为准。

日期：2026-12-27。精确代码哈希与复核结果见 `weight_edit_independent_review.json`、`guarded_edit_qualification.json`。这里审查实现与数值资格；三档模型的真实训练结果必须引用各自执行回执和 checkpoint。

## 1. 已修复的问题

原覆盖率实现只要 weight 或 bias 中任意一个元素变化，就把整个拟编辑列区间标为已更新。实测零特征反例只有一个 bias 改变、全部 weight 仍为零，原记录却显示 8/8 列已更新。

修复后，`attempted_columns` 记录形成过候选的列，`updated_columns` 只记录至少一个实际 weight 元素改变的列，`updated_bias_indices` 单独记录 bias。比较使用低精度舍入后的真实权重。可选语言 wrapper 的 embedding 独立记录行集合。每步 weight/bias 的不同改变元素数分别列出；跨步 `*_including_repeats` 是重复写累计，不是全程不同元素总数。

`unique_changed_parameter_elements=null` 明确表示 trainer 不维护 1B 规模的 Python 元素索引集合。最终实训应逐 tensor 比较初始和最终 checkpoint，给出**最终净变化的不同元素数**。它也不同于训练期间曾变化、最终又恢复原值的元素数。

trainer 状态版本为 2，旧覆盖率无法精确还原，加载时明确拒绝。状态快照的字典已经复制，后续 step 不会通过共享字典改变旧快照。

原来的全局 `torch.set_grad_enabled(False)` 也已删除，改为局部 `@torch.no_grad()`，避免污染后续 BP 对照。trainer 管理的模型参数仍设置为不求导；BP 对照应使用独立模型并启用其参数求导。

## 2. 方法含义

编辑器不调用 autograd，不进行跨 block 误差反传或 BPTT。它使用显式 CE/MSE **局部导数**构造目标，通过局部读出权重投射到某一 block，再以正则回归求解 dense 矩阵的一组列。drive/time 使用保持入射 renewal 状态不变的一步有限差分，gate 使用局部 sigmoid 导数。

因此它是“局部目标构造与权重空间求解、无全局 BP”，不是整条递归轨迹的精确逆解或全局 NDU 解析最优解。候选通过完整模型重新前向后再决定是否接受。每次使用变化后的特征重新求解 ridge，不宣称固定特征条件下的全批量 RLS 等价性适用于完整训练轨迹。

## 3. 逐角色训练回放保留门

`trainer.step(..., acceptance_guard=guard)` 兼容无 guard API。guard 仅在新训练 objective 改善时执行，拒绝后继续缩步，全部失败则精确恢复；异常同样恢复参数再向上传播。

`ReplayAcceptanceGuard` 对每个 head 绑定角色、kind、units、objective、target schema 和 normalization。不同 head 可有不同宽度、mask、单位和 scale；同一 head 跨 batch 的契约冲突会拒绝。每个 head 有相对**固定参考模型**的 loss 增量容差、可选绝对 loss 上限及可选 teacher drift。MSE drift 使用标准化输出位移平方，CE drift 使用类别概率位移平方。

基准与 teacher 不随每一步重置。训练 anchors 被复制并绑定输入/目标/mask/scale 哈希，原张量后续变化不会改变既建的 gate。它们必须声明为 `training_replay`；dev/validation/test 分区不能作为训练接受门。source_id 是来源声明，不能代替 owner 授权与真实性核验。被撤销或纠正的旧事实应由 owner 更新有效回放集。

使用方法：

```python
contract = HeadContract(role, kind, units, objective_id,
                        target_schema_id, normalization_id)
anchor = ReplayBatch(replay_inputs, {head: masked_target},
                     {head: contract}, source_id)
guard = ReplayAcceptanceGuard(
    reference_model, [anchor], {head: RetentionRule(max_loss_increase=tolerance)},
    reference_id=reference_checkpoint_sha256, scan_mode="parallel")
record = trainer.step(inputs, targets, acceptance_guard=guard)
checkpoint["guard"] = guard.state_dict()
restored_guard = ReplayAcceptanceGuard.from_state_dict(checkpoint["guard"])
```

完整 state 包含训练锚点、目标、mask、scale、契约、固定 reference loss 和 teacher tensor；可由 Torch `weights_only=True` 加载。恢复无需当前模型，避免把当前状态误当新 teacher。`manifest()` 只是审计摘要。保存完整 guard 状态时，应保留训练数据对应的访问控制。

## 4. 数值复核

`review_weight_edit.py` 和 `review_guarded_edit.py` 使用明确的数值反例，在 Torch 2.10.0+cpu 下完成：

| 项目 | 结果 |
|---|---|
| FP32/BF16 只改 bias | 尝试 8 列、真实 weight 0 列、bias 1 项 |
| 单个非零 key | 只记录实际改变的 1 列 |
| 拒绝和恢复 | 所有 tensor 逐位恢复，后续列轮转继续 |
| mask | 缺失分量 NaN 可用；active NaN、非整数 CE 拒绝 |
| 加权多头局部导数 | 有限差分误差 9.37e-5 |
| trainer 恢复 | 下一次更新与不中断路径逐位相同 |
| 新目标改善、旧任务退化 | 四次候选均被 guard 拒绝并恢复 |
| guard 缩步 | 拒绝两次后 alpha=0.25 接受 |
| 单位、分区冲突 | 明确拒绝 |
| guard 异常 | 模型恢复、trainer 不前移、异常传播 |
| guard checkpoint | 固定 teacher/基准往返一致，改过的 anchor 哈希拒绝 |

历史曝光的 TinyShakespeare 另做 25,088 参数、同初始化与同 64 次呈现消融。开发 CE 从 5.684712 降到：全模型 3.371058、head-only 3.606074、body-only 5.310955，均接受 64/64 步。见 `weight_edit_ablation_review.json`。这给出小例中 body 的贡献，不能替代 RSI 或三档能力结果；同呈现次数也不等于同计算预算。

## 5. 实训验收边界

真实监督需绑定 source、episode、scope、时间、objective、单位与修订。Pending/Censored 不记作零 reward；没有标签的角色保留 mask。规范化只 fit 训练切分，独立未来评价不能进入编辑选择。历史曝光数据属于开发证据。

每档应记录实际参数量、tensor 清单、初末哈希/净差分、尝试/接受次数、真实覆盖、dtype 与 checkpoint 字节数。每步一个 block、列宽 c 时，一次 body 全列尝试至少需要 `L * ceil(d/c)` 步；拒绝及低精度零更新意味着实际覆盖可能更少。

逐角色报告能力、retention、OOD、缺失模态、abstain/slow path 和成本。回放门只约束指定 anchors，不能代替独立未来评价或全局 NDU。基线保留 no-change、常数/表格/精确记忆、head-only 和同位置 BP；分别比较同事件预算与同计算预算。GPU 时间需同步，回放门、缩步、ridge 与 checkpoint I/O 都计入成本。

本次关闭覆盖率统计、梯度状态污染、数值 mask、恢复回滚与保留门实现项。多角色真实数据、三档相对基线收益、持续纠错/撤销、canonical owner 接线和 foundation/RSI 能力仍需其真实执行证据。

## 6. 实际 campaign 路径审查

已读 `campaign_data.py`、`train_stem_campaign.py` 与真实数据导出器。训练均值、方差和 Value 尺度仅用训练切分拟合；动作方向与已知标志只在最后位置出现，之前的下一观测预测看不到未来所选动作。数据导出将下一 quote 标签与真实下一条观测逐项绑定，最后位置的预测 mask 为 false。Value 仅为已结算的 IB PAPER 所选行为结果，不是动作策略或反事实监督；冻结来源没有结算 observed_at，属于回顾性研究。

独立扰动 54 行资格数据的全部 development/test 特征和 Value 后，训练 mean/std 与 Value 尺度完全不变。对 batch 1/4/36/40 各跑 200 个 sampler step，全部只取训练索引。结果见 `campaign_data_review.json`。该资格源的 development 中 28 个 spread 输入超出训练标准化后的 ±8 并被截断；runner 保留 clipping 计数与原单位指标，不把截断掩盖为完整恢复。

runner 保留 CPU 初始 tensor 副本，逐 tensor 统计最终净变化，固定 trainer/guard/data/source/normalization 契约后才允许 resume。单纯 body 对照现已冻结输入和 head。更改 guard 策略不能静默沿用旧 resume；应使用显式新阶段或独立实验。evaluation 明确区分 development 与回顾性 test，选择 best checkpoint 使用 development，不把它声称为独立终评。

新 v3 数据使用更大真实历史观察集合，并单独报告重复窗口和独立时间戳。以上数值扰动测试针对 v1 的 54 行资格源；v3 的数据执行结果须引用其自己的 manifest 和 campaign 回执。

## 7. 独立 ridge 优化候选

`ridge_dual_review.py` 没有接入冻结的 trainer。当前常见形状为 48 个回归行、256 个列加 bias；等价 dual 可把 257 维系统缩到 48 维，并保留 bias 为普通 ridge 的 0.01 倍这一惩罚。候选已经对随机、低秩和常数 key 与 FP64 primal 作比较。

FP64 dual 的相对参数/预测误差均低于 1e-10。FP32 dual 在低秩和常数 key 下出现约 0.17%–0.34% 的预测差，不能把它视作无差别替代。完整结果见 `ridge_dual_review.json`。CPU 单次计时只用于诊断；真实 GPU 速度尚需量测。若采用此候选，应固定新的 solver 源与运行契约，并在目标 GPU 重新核查，不能悄悄改变已归档的训练路径。
