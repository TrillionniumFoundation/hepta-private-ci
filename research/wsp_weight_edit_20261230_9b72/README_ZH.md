# Hepta WSP：真实权重编辑与原生 HIA，2026-12-30

本增量接续 `wsp_checkpoint_bridge_20261229_c072`。Stage C 将 speech TRAIN 一维解析解实际写入四个 CURRENT checkpoint，与同族 PG512、未编辑和零输出进行完整 Predictor 对照。12 次编辑及恢复通过，66 个原输入身份前后相同。

- [Stage C 方法、实测表和执行范围](speech_stage_c/README_ZH.md)
- [Stage C 完整原结果](speech_stage_c/RESULT.original.json)
- [独立精确区间审查](speech_stage_c/RESULT_REVIEW.public.json)
- [此前 Stage B 的求解定理](prior_stage_b/SOLVER_THEOREMS_ZH.md)
- [Stage B 完整原结果压缩文件](prior_stage_b/RESULT.original.json.gz)
- [原生 HIA 缩放核与实际 ABI 证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/3264819ef3e8e1fa73ef0e71ebf6bf6c013d3a2f/research/wsp_hia_f64_scale_20261230_9b72)

Stage B 是此前已完成的实验。原结果解压为 2,027,556 字节，SHA256 `25bbdd27de41beb132ce30649b8781344989e53a499634dbc5535893dd9b0424`。旧文件中的未测状态按当时原文保留；Stage C 提供后续独立执行证据。

直接编辑与 PG512 的目标值几乎相同，本例 PG512 用时更少。零输出解释超过 99% 的改善，支持解码器尺度修复，尚不足以证明新增内容能力。

公开源码、方法、数值结果和输入摘要。原 checkpoint、训练样本、激活及候选权重保留在授权私有环境。公开协议投影明确标注路径删减，不作为原始执行字节。后续数据验证与原生工件桥按实际完成结果追加。
