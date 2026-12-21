# B47：从已存在消费者到 NDU 多输出模型的接口边界

## 本批实际能证明的路径

| 层 | 原件与实际消费者 | 已有行为 | 尚未由本批证明的连接 |
| --- | --- | --- | --- |
| 用户界面 | apps/hepta-ui-shared/chat_transport.rs 05bd5e8f1ed33ba98d1c0eaddea0157e72a8fc6a；chat.rs 55ab3845bbf572f7e2a80fda24254ba15802b010 | 七种 chat command、文本输入、同 session/generation 校验、展示 timeline | 四模态 payload→当前数值模型输入、联合输出的数值数据合同 |
| 主任务 | core/src/tasks/regular.rs a9c7225095f4109d6d8af01279475fe840ae816e；tasks/mod.rs 49522d88b0b2e1592768835a07fffb6acf8d65f9 | 真正 provider turn、精确 owner/start/finish/recovery、原 history 持久化 | 本地827123参数模型/当前共享头、全局递归NDU或adjoint被调用 |
| 输出消费 | core/src/stream_events_utils.rs 53afbf1d7eab67b01b97762e6fcfe9ab8568e780 | ResponseItem→工具调用/可见TurnItem/history，贡献者处理后决定mailbox | Python四输出codec、joint quality到typed runtime结果和训练batch的消费 |
| 治理入口 | ext/hepta-governance/src/install.rs 0da31484b586464a9718b74c27b5aad46be9e779；provider_policy.rs 2dec0253ccff32c16a9c0c2cb36f1795ec8ba795 | 真实 thread/tool/provider contributors，durable intent、owner及终态 | 可微utility、NDU最优化或物理计算预算控制器；NotEvaluated不等于已评价 |
| 终态观察 | terminal_observation.rs 9f24bbaadc3a5e0510c7b0ab24a136d730543b8a | 单槽、memory-only、16KiB bounded projection metadata、DenyAll | raw模态内容、训练授权、样本落库、encoder gradient；不能直接提升权限拼接 |
| 证据读取 | app-server/src/hepta_evidence_processor.rs ae67d73220708f454a0ecb7d4a7a0071ce73bfe3 | summary/historical只读DTO | 数值forward、参数checkpoint；F47-01修复也只恢复读取可用性 |
| UI恢复 | UI controller/recovery/ledger/scheduler 本批原件 | 原operation查询身份、bounded轮询、terminal观察后收尾 | 模型参数加载；UNKNOWN或metadata可恢复不意味着模型或云端job成功 |

本表是本批完整50文件和明确五段上下文的静态结论，不是全仓所有consumer不存在的证明。研究树既有 Python 数值路径和产品 Rust/UI 路径应逐接口绑定，而不是以同名 Hepta、Encoder、recovery 或 policy 推断同一语义。

## 与既有四输出研究的准确关系

延续已封 B46 GOAL_INPUT_FORWARD_BOUNDARY_ZH.md（Git908cc1e650455014fc32cbc57f62566a6f98a181）的边界：此前研究模型消费 bank 中已经编码的 embedding/mask，adapter训练不能直接表述为基础encoder联合训练。实际研究生成树每叶已经有四模态完整输出，joint=sum(q)/8+min(q)/2，最多两次refine。这些能力不能因为UI现为text字段而被否认；也不能因研究里有四输出就推断上述产品consumer已加载同一checkpoint、执行同一utility或支持同样梯度。

下一步需要可执行、可测试的桥，而非改名：明确原始模态内容与bank/encoder版本；初值memory与mask/预算/状态充分性合同；以原数值模型/权重pin为准的forward接口；四输出及codec、joint quality与实际资源成本字段；递归utility与共享参数梯度的typed接口；训练样本来源/授权及数值checkpoint保存和冷加载。必须保留现有owner、feature、lease、UNKNOWN和错误合同。

HIA后端能力继续以既有正常契约及实际执行回执为准。本批没有读到这些consumer调用当前HIA NDU kernel，不能把工具治理或JSON canonical Encoder当作F32/整数NDU模型后端。研究中的固定law upper和fullθ优化也保持各自域，不能跨域宣布最优性闭合。

## 验收应落在真实调用点

最低的集成验收应明确实际输入内容、数值参数与输出身份，并在产品consumer上验证一次真实forward和一次同源checkpoint冷加载；若还声称训练，应有正常梯度/更新/保存/恢复证据。普通schema roundtrip、mock provider文本、会话rollout lineage、UI operation恢复只能验收它们自己的合同，不能替代这些数值验收。本批不运行该集成，也不提前宣称上述缺口已关闭。
