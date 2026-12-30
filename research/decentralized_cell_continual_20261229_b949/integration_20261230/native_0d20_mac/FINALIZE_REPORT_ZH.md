# 本批原生验证与收尾封存

本提交将0d20的生产源码/fixture修复、证据分支69bfa的完整历史，以及实际Clippy/rustfmt结果合并保存。主线没有被修改。0d20与e992的research子树原本相同；导入69bfa的research树保留全部已有内容及逐阶段原始证据。

实际语义测试仍按原源码计：48a30的Neuron418/418及四个CellHead集成12/12；0d20的terminal owner/Decision Replay9/9（1个既有ignored性能profile未运行），定向runtime26/26（261项因filter未运行）。UNCHANGED_48A30_RESULTS.json明确未变源码的tree/blob对应，未把结果混写成全Agentd通过。

在全部这些语义测试之后，按AGENTS执行：
- just fix -p codex-hepta-neuron：exit0，31.376385208秒；
- just fix -p codex-hepta-agentd：exit0，489.544991333秒；
- just fmt --base 56d6dd015981a7cd8b6dc2c55d5ddce32e25646d：exit0，3.704053125秒；
- git diff --check：exit0。

Clippy仅在3份本批文件中自动替换3处等价方法引用，并删除2处测试中的冗余clone；完整累计差异在04/05 patch。Agentd阶段没有额外自动改动。最终排版后共11份Rust文件与0d20不同，全部在43份审定范围内。06-fmt.json记录每一份修改前Git blob、修改后Git blob/SHA256/字节数；无scope外修改，Cargo.lock保持原SHA。完整最终差异在06-fmt.patch。

本提交的格式化代码没有被冒称为之前测试的精确源码。依据AGENTS，fix/fmt后没有重跑本批测试。所有命令起止UTC、argv、退出码、源基线、diff摘要均按阶段保存。长日志与patch按固定文件版本分块回读，并在Mac与原文件逐字节核对，见FINALIZE_CONTENT_IDENTITY.json。

有限Cell更新、严格回执、真实artifact owner发布/冷载/撤回回归已在上述范围验证。普通CLI/MCP自动接入、真实用户来源许可、独立质量收益、通用foundation model与扩展性没有据此宣称闭合。V2正文持久化、完整前驱依赖图及后续canonical material/selected evaluator是独立后继工作，不混入此批结果。
