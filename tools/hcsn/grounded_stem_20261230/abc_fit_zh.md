# ABCD 第一阶段预测承诺

首次读入前固定[输入分割与主门](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f498fa9d1bb0ac4e0d0878b5002a1a240ad9c10b)。只处理训练与开发组，共 53,272 个训练位置、4,740 和 4,860 个开发审查位置。完整与整段去重计数相同。九窗拟合计数未超 65,536。本次同一压缩文件必须整体校验和扫描 JSON 边界，未解码 test 数组，未取得测试分数。

[预测封存件](abc_fit_plan.json)内含全部 11 套双视距 Q32 输出。开发审查后相对 fixed8 的提议仅移动一个地址，对 carry 的约束未通过。按既定方案 U 回退为 fixed8，主方案不能升级。即便其他候选测试得分较好也不替换主方案。下一步仍需报告独立测试。

* 整个 .gz 文件 SHA256 为 `2bdf53ac359543dcdc38d55bc6513e78df120363f8f44870716e909f4606de15`。
* [训练及开发计数](abc_fit.json) SHA256 为 `de48f07f63e86779585762795913ebfe961074c4c27dbfb2e00075483ce27cee`。
* 预测封存件 SHA256 为 `5a8876fc232a2c647e86605e8d7ce8abd3469b686ba7a78584f2450d3086592c`。

在本目录执行 `node abc_clipped.cjs plan abc_fit.json | cmp - abc_fit_plan.json` 可复核。这里只报告聚合与预先决定的拒绝。
