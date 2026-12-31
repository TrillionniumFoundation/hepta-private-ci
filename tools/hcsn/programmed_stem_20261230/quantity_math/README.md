# 可编辑数学页的测试与来源更正

[完整实测与失败分析](README_ZH.md)保留首次封存的报告。该报告的 TAL-SCQ5K 链接把数据镜像提交接到了 GitHub 项目地址。实际下载并锁定的是 [Hugging Face 版本 dd36394](https://huggingface.co/datasets/math-eval/TAL-SCQ5K/tree/dd36394bb5c6cd27ddf9a7e2f5781e2896493884/TAL-SCQ5K-CN)，核对 [SOURCES.json](../quantity_tal/SOURCES.json)。来源更正不改变任一输入或计分。为保留 [REVIEW.sha256](REVIEW.sha256) 的可复验性，原报告保持冻结。

旧自然题的全体开发门失败，不能采用此版作为自动替换。去重后的合成检验共有 964 个输入，767 个可答均答对，其余均拒绝。[首次盲测](../quantity_tal/RESULTS_ZH.md)与本次扩展使用的评分分母一致，但后者已见过旧数据。
