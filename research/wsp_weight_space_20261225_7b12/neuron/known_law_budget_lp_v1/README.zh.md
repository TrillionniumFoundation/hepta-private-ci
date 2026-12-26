# 原396图的已知law硬预算上界

主结果见 `RESULTS.zh.md` 和 `RESULT_PUBLIC.json`。本轮8个LP提议、8份有理数证书覆盖全部276个η，known-law上界0.004137242377052498，预定safe下界0.003611831075246217，间距未闭合。没有新模型前向、梯度、DP或控制器采用。

`SOURCE_FREEZE.json` 保留执行前23文件身份，`PROTOCOL.json` 为原唯一有界合同。`lp_core.py` 是稀疏精确系数/残差核；`proposal.py` 只提供浮点建议；`driver.py` 保留全阈值账本；`evidence.py` 保存有限分片和原始dual字。`SOURCE.py` 是同一云/本地入口。源码冻结中的 NOT_EXECUTED 描述冻结时点，实际完成状态由独立EXECUTION_RECEIPT和RESULT绑定。

完整私有包 `Hepta_Known_Law_Budget_Upper_v1_Complete_20261225_7b12.private.zip` 保存原输入、原始输出、旧资格来源和新独立审计。Git不再上传旧world、模型、策略表、PMF或raw dual。通过Library恢复私有工件后可核验所有SHA；新的独立复现须另登记身份，不能自动重提本次已完成请求。

相邻目录 `known_law_budget_lp_saved_audit_v1` 用直接状态/动作公式独立核对8份保存证书和全部276行，不导入LP核或调用solver。`COST_LEDGER.json` 区分主child、证据复核与复用历史工作，不能据局部时间宣称训练速度优势。

原occupation定理和69,450系统资格来自 private-ci@8b2b2a48fad0ce399cd261038342a8252f70050e 的 `research/wsp_weight_space_20261225_7b12/ndu_constrained_global_v1`。本轮是实际已保存图的有限应用，未把原定理重命名为新成果。
