# Hepta WSP：真实权重编辑与原生 HIA，2026-12-30

本增量接续 `wsp_checkpoint_bridge_20261229_c072`。Stage C 将 speech TRAIN 一维解析解实际写入四个 CURRENT checkpoint，与同族 PG512、未编辑和零输出进行完整 Predictor 对照。12 次编辑及恢复通过，66 个原输入身份前后相同。

- [Stage C 方法、实测表和执行范围](speech_stage_c/README_ZH.md)
- [Stage C 完整原结果](speech_stage_c/RESULT.original.json)
- [独立精确区间审查](speech_stage_c/RESULT_REVIEW.public.json)
- [此前 Stage B 的求解定理](prior_stage_b/SOLVER_THEOREMS_ZH.md)
- [Stage B 完整原结果压缩文件](prior_stage_b/RESULT.original.json.gz)
- [原生 HIA 缩放核与实际 ABI 证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/80909731a26c873fa1901f46b049a2687466c43e/research/wsp_hia_f64_scale_20261230_9b72)

Stage B 是此前已完成的实验。原结果解压为 2,027,556 字节，SHA256 `25bbdd27de41beb132ce30649b8781344989e53a499634dbc5535893dd9b0424`。旧文件中的未测状态按当时原文保留；Stage C 提供后续独立执行证据。

直接编辑与 PG512 的目标值几乎相同，本例 PG512 用时更少。零输出解释超过 99% 的改善，支持解码器尺度修复，尚不足以证明新增内容能力。

公开源码、方法、数值结果和输入摘要。原 checkpoint、训练样本、激活及候选权重保留在授权私有环境。公开协议投影明确标注路径删减，不作为原始执行字节。后续数据验证与原生工件桥按实际完成结果追加。

## 后续已完成增量

- [Pocket4 实际模型、训练和输入链路审计](checkpoint/README_ZH.md)：当前是 Laya + RowLoRA，114 completed、0 running，最新候选没有 forward trial。
- [解析事件核与全局 NDU 的精确行编辑](event_kernel_editor/DERIVATION_ZH.md)：128 个合成精确对照、两个独立闭式例；真实权重到事件核的绑定仍待实现。
- 原生 HIA 已生成12份完整候选权重文件，3,194,880次缩放与Stage C工件逐字节相同，原检查点保持不变。

这份事件核参考是数学与实现验证，未产生新的神经模型性能结果。第三组语音数据的项目级暴露审计已发现整个FSDD池被早期研究读取，因此后续组不能称为全项目独立新测试。


## Stage D：已完成三组输入验证

[实际原生候选完整回放](speech_stage_d/README_ZH.md)已经完成4个CURRENT、672次完整Predictor前向、12次编辑与恢复；原文件和张量全部保持不变。直接编辑与PG512在12个checkpoint×split组合全部严格劣于零输出，zero解释100.012926995%–100.321477531%的直接法改善。停止调这个一维族，转向输入表示和目标可恢复性。

[12行质量表](speech_stage_d/D_QUALITY_12_ROWS.csv)与[48个精确经验NDU区间复核](speech_stage_d/INDEPENDENT_REVIEW.public.json)公开保留全部负结果。第三组仍准确标注为当前lineage未见、项目既往已暴露，不称独立盲测。本文中的Stage C训练内结果和Stage D跨组验证按各自实际证据解释。
