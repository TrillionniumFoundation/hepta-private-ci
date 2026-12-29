# Initial-state media bridge

已完成一次固定、合成机制资格：9 cases / 122 checks，2 次原 composite forward、1 次同图 backward、19 个参数块有梯度。结果及完整边界见 [实际报告](../../../data_audit/qualification/ndu_initial_state_media_282018_r333/README_ZH.md)。

源模型由 exact main 的 InitialStatePortfolio 和 historical NeuralMedia 组成；10 件完整 Python 源由 SOURCE_FREEZE.json 固定。两个原 affine 依赖与研究分支已有版本完全相同。CONTRACT_ZH.md、VALIDATION_PLAN_ZH.md 和 SOURCE_FREEZE.json 保留运行前身份，不以事后改文方式覆盖原计划。

canonical_media.py 只转换已产生的 wire；model_bridge.py 连接原 encode/refine 与原四媒体头；qualify.py 是冻结的单次验证入口。文本原空 EOS 已实际保留为拒绝，另外三种容器 READY；READY 不构成 native owner 准入。

这是一条固定路径的连续梯度接缝。动态 actor 训练、自然任务改进和完整原生资源合同需由各自后继实验验证。
