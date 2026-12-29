# 全树 canonical 审计：首批完整来源

固定主树为 28cb55193e2fb9373c293635dd464d9910f3790b。完整路径分类包含 26,292 路径、24,410 独立 blobs；分类与全文语义审阅分别记账。

首批封包保存 86 份完整原文及逐项语义 ledger、调用搜索和报告。canonical source 候选为 4,081 独立 bodies，本批完整读 76，可逐字接合的旧覆盖 27，合计 103；其余 3,978 未读或历史覆盖尚未解决。18 个优先核心 crate 中为 101/532。这是本次 checkpoint 的固定数字，不能扩为全仓语义审计完成。

已确认：真实文本 AppServer 调用和 durable outcome 边界存在；七阶段 learner、selection/publication/next-use 接口存在，但普通 daemon 的 NDU 训练→采用→下一请求消费链尚未由当前调用搜索接合。HCSN adapter 明确只接受 TaskLossBackpropagation，并以专门测试拒绝 NduCredit/EligibilityModulation；识别枚举不代表准入。另发现 publication 先失败、recovery probe 再失败时会丢弃首个错误，恢复围栏仍保留；对应最小修复以独立 SOURCE_ONLY 包审阅，不在此报告冒充已测试。

历史 647 语义覆盖的来源曾误标：d16d7f8a… 是 Rust/FIX/FMT reuse 包，不能作为该完整 ledger。此批仅将实际 READ_LOG 的明确原件接入；计划列表和旧报告中的总数均未自动计为已读。

BATCH01_COMPLETE_ORIGINAL.json 是完整封包，含 tar.xz 的原 base64 与 140 个成员的逐件身份：完整树 TSV、原树/大小、86 份原源、ledger 和全部保存的搜索。Root 核对整包与压缩 archive 的 SHA256，并全文阅读首批结论、HCSN 准入边界和双故障报告；没有重跑模型、编译、测试、求根或旧研究。
