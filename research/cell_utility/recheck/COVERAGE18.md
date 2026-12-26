# 第十八次固定快照回归

[快照 47856944](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47856944b3c1577444ae9a559d1b1a27e06f5254/research/cell_utility) 仓库树 7b76b70a5efb7c598d4b9dc2174b5601b85a71c1，研究子树 9aa1d2a208a55db55d57ad6dfea8f98ac42e7e65。8,284 个文件，1,348 个测试模块，4,228 个不同测试名。[逐名核对](coverage18.json)未覆盖为零。仅包含锁定版本的研究子树，未包括后续成果。

|环境|运行数|跳过|补齐原组|成功批次秒数|
|---|---:|---:|---:|---:|
|主清单 33 组，含第 24 和 25 组重跑|4228|33|—|4110.158|
|SDK|116|0|32|50.116|
|原生固定表|2|0|1|1.975|
|HIA|8|0|0|4.272|
|Torch|128|0|0|4.690|

按最后成功的组计时，未包含失败与准备。第 24 组的两个干跑测试和第 25 组的组装夹具因缺少 TAU_REPO 未正常运行。保留原日志，确认 [tau2-bench 固定版本](https://github.com/sierra-research/tau2-bench/tree/9daa383b5fe51615248e320759c86a9e100ba5fa) 后，将 TAU_REPO 显式指向该版本的根目录。两组从头执行通过，未更改断言或测试代码。重跑和主清单的其他组有时间重叠，合计秒数不是整个验证的墙钟时长。

沿用[上一轮](COVERAGE17.md)的分组、依赖和补测，并为所有包含 SDK corrections 或 journal 的分组设置相同 SDK 虚拟环境，显式配置 HEPTA_JOURNAL_BIN、HEPTA_AGENTD_PROBE、HEPTA_MEMORY_HEAD。SWITCH_SYNTHETIC_TEST=1 与 OPENAI_AGENTS_DISABLE_TRACING=1。补测与主清单取测试名并集，耗时不当作独立样本。清单摘要 c570a90332082f3c6de151ae5706179a76c74050c6b0c841dcf89523324b5df2。
