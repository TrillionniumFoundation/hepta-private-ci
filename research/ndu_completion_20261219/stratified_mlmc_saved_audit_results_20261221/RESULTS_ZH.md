# 保存状态独立审计：首次实际来源门失败

本次唯一执行的外工具真实退出为 **1**，审计子进程实际 `Popen.wait` 同为 **1**；非超时，最终 ECHILD、无遗留 adopted child。科学阶段停在 `input_identity_and_actual_exit`，没有进入 moments、76,035 个保存状态或 75 行四方法比较的数值复核。此次不能记作这些数值已通过独立审计。

确定原因在本次审计器 `provenance.py`：它将原 outer 的整个 `identity_before` 与 `identity_after` 比较。原执行合同则比较其中的 `frozen` 固定身份；`loaded_runtime` 是运行前后的观测。原保存 `frozen`（包含 819 个运行时文件身份）相同，共有模块路径没有变化；导入 Owner 后观测新增 12 个模块和 4 个已记录的映射扩展，因此整个观测对象不相等。这个误拒是审计器的来源合同错误，不是已发现的 Bellman 或成本计算错误。

原分层执行的真实成功记录与全部结果保持原样。本次失败也保持原样，没有改源、放宽门槛、自动重试或把内部 passed 当作 OS 退出。后继修正需要独立版本审阅和执行授权；当前不把尚未执行的修正当成闭合。

科学源固定 [ceccf3ef](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ceccf3ef5158a19b1f812ae49171f4d4308fd007/research/ndu_completion_20261219/stratified_mlmc_saved_audit_20261221)，执行外层固定 [87546bde](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87546bde92435b1ba07388b946d8af345a50d074/research/ndu_completion_20261219/stratified_mlmc_saved_audit_execution_20261221)。原固定研究结果见 [c051d6ee](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c051d6ee2ef715b163343b3dc00988341c903c8f/research/ndu_completion_20261219/stratified_mlmc_hard_budget_20261221)。

SUMMARY 保留真实退出、来源差异、完整负向结论与原件 SHA；两份 RAW_MANIFEST 为完整原清单的等值紧凑 JSON。原工具回包、请求、详细 traceback、完整双层 streams、源与输入身份均进入私有证据归档。投影仅读取既有 JSON 和字节，不执行原 solver、审计器、模型或新样本。审计作者参与过上游 saved-cost 工作，不称整条研究作者独立复现。
