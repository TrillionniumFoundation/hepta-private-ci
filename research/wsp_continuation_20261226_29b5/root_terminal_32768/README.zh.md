# E6 初始终端保护：冻结实现与32k结果

主要阅读顺序：`ROOT_TERMINAL_RESULTS.zh.md`、`AUXILIARY_COST.zh.md`、`ROOT_SCOPE_FIXED_DESIGN.zh.md`。三个通过项是新保护图的条件模型结果，B17失败完整保留；公开包不替换此前216个质量门，也不包含生产准入。

`root_scope_core.py`实现公开范围、精确根差分及固定向下舍入混合统计；`root_scope_actor.py`调用绑定的原完整Actor与独立评估接口；`root_scope_run.py`冻结、一次抽样和记录；`run_frozen_process.py`提供外层CPU/墙钟限制及完整进程收据。三份资格源与已完成的旧数据/合成资格报告保留原字节。原actor机械脚本曾仅累计word差异；最终runner的`verify_request`强制该批差异为零，integration又独立重读1600保存字，未把旧脚本静默换成新版。

`PUBLIC_REQUEST_DISPLAY.json`是移除本地路径后的可读控制表，明确不是原冻结可执行请求。完整请求、五个checkpoint、原解析/评估源和端点表在采样前私有Library包；全部新观察在另一个完整输出包，两包身份见`PRIVATE_EVIDENCE_INDEX.public.json`。复算应先核原manifest，不用公开显示表重建出一个伪称原字节的请求。

`summarize_completed.py`只从保存最终分数生成显示与经验CVaR恒等说明；`audit_auxiliary_cost.py`只读原收据及存储模型词检查可共享结构，均不执行新Actor或生成世界。`PREVIOUS_FUSED_REVIEW_EXCERPT.public.json`引用已完成旧三头资格，不把它当成本轮新融合实现。`PRIOR_TERMINAL_RISK_OFFSET_REVIEW.zh.md`是既有同源公式的复核，明确列出先前仓库研究，不声称本轮发现了旧公式。

本目录只包含方法、aggregate结果、模型/源SHA及说明。没有原checkpoint数值、逐世界观察、端点概率或entropy。全部文件身份由`PUBLIC_MANIFEST.json`列明；后续独立root/统计审查与图表由根任务单独整合，避免重复复制原始数据。
