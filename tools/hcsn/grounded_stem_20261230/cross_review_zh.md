# 开发审查拒绝跨窗校正

[已冻结训练](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1818b95b991d13fbdf4795a6262606a691214a5c)后取得验证卷，500 段、8,458 次发言。两块各 250 段，对应 2,118 和 2,111 个位置，均没有整段重复。[全量与去重](cross_dev.json)属于同一组观测。

首块近端 NLL 总和从 93.5480 降到 93.3745，但十箱 ECE 总和从 10.7270 增至 10.8282，远端 NLL 总和从 969.9648 升至 970.2887。相对累加，远端 ECE 总和从 37.9019 升至 41.6886。仅端点就足以拒绝候选，不需依赖混合内部条件。[审查结果](cross_review.json)包含全部端点、混合权重、失分与预测。按已冻结规则 U 退回 fixed8，后续测试不能推翻拒绝。没有试换收缩量、调整词表或去掉不利窗口。

尚未打开测试压缩卷。已封存的审查结果 SHA-256 为 `e6e80e8fbd0414bfe628cf4871a69480d632d92a8b3821f122be665d45e9fe63`，包括结尾 LF。下一阶段使用 `node cross_gate.cjs score cross_review.json e6e80e8fbd0414bfe628cf4871a69480d632d92a8b3821f122be665d45e9fe63 cross_test.json`。
