# 最新主线的真实模型读取入口

冻结主线 a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4。实际 HEPTTB01 表模型完成发布、重试、durable owner 关闭重开、重新载入，以及首次预测（value ONE，DENY_ALL）。同样的生产模块收到本研究已在独立 Rust 进程恢复过的 590 字节 HCSN 时，在 publication preparation 返回 `terminal publication binding: payload`。在已固定合法表候选的 owner 冷重开后，以 590 字节替换 payload 返回 `PinnedCandidateStorage::PayloadMismatch`，未获 handle。

本轮隔离重建实际模块，27 个 Bellman 及 4 个 owner 对照、7 个旧 BP 合同用例，共 38/38 通过。直接用当前主线默认 decoder 喂同一模型另得 Encoding，零次调用。未获得整个 Agentd actor 工程在该实验机重编的结果。锁定的 GNU CI run 46546970098 / job 142306831361 对相关 4 个靶目标显示 cached PASSED，工作流整体 failure。旧路径 23 份源码中有 19 份与该主线逐字相同，旧测试本身不能代替当前运行。

现有主线可以给合格的表模型做受治理的决策、持久化、冷加载及首次使用，也有另一套面向 task-BP 的身份合同。此次从 ridge 得到的模型保持原训练与评估身份。上述拒绝发生在监督表格上线入口，在 PR 内已实现的独立 HCSN 读取器上则有相同字节与 48 项冷预测逐值对照。