# COPY + residual：实际执行完成，验证改进未通过

同一固定菜单实际完成 254 full forward、204 backward、28 separate rollout、2 extra decode 和 2 extra stem，H exit 0，functional 与原件回收均通过。

| arm | validation step 0 | step 50 | step 100 | 原规则选中 |
|---|---:|---:|---:|---|
| HCSN residual | 0.0003829452809911789 | 0.000454828324703828 | 0.0005939383753381954 | step 0 / COPY |
| MLP residual | 0.0003829452809911789 | 0.0005591703794790504 | 0.0005136159452894396 | step 0 / COPY |

两臂均完整执行 100 更新，但训练后的两个固定验证点都未超过 COPY。因此 learned_path_qualified=false，原选中参数仍为零残差初始化。step 100 最终参数也单独保存，未用它覆盖原 selected checkpoint。最后一步梯度非零不能替代验证质量改进；首尾 minibatch 不同，也不能据其两次 loss 比较证明训练单调升降。

两臂选中模型的 normal test MSE=0.0031474688191347367，与 COPY 相同；zero-latent/same-anchor 相同，完整公共 carrier swap 为 0.007763160436448989。该 swap 同时换 anchor，不能当作仅 latent 的效果。test 已用于原诊断，不能称为新外部留出集。

完整 AGGREGATE 与 OUTER 原文保存在两个 original.json 的 text 字段，原 byte/SHA 同时保存。配套 Library 包保留完整 50 成员 archive、49 份已核 index 的原件、selected 与 final 权重。NDU choice=null：尚未把这个 MSE 诊断、真实 law 和物理计算费用接成已验证的 NDU 决策。

下一项诊断将区分残差方向与幅度，使用既有 final 权重，拟合只读 train 数据的混合系数，并单独报告 validation。启用任何正混合系数仍会支付完整模型激活成本。该后继在此发布时尚未执行，当前负结果保持原样。
