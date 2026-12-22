# 多代 source-aware readout：源码审计与最小实现规格

日期：2026-12-21（America/New_York）。本目录是已经复核的静态审计及下一项实现规格，没有安装或执行多代训练。

[完整报告](MULTIGENERATION_SOURCE_AUDIT_AND_MINIMAL_SPEC_20261221.md)固定 hepta-private-ci@02b56ee24047cbe905e05cf71282b2d5822f4233，逐项说明已发布父模型、已选择候选和实际安装状态的区别。底层 native learner 支持真实 prior 的 g→g+1；Agentd 的首跳限制保护尚未实现的来源闭包，不能直接删除。

最小数值路线是明确的 moving-prior：实际当前父 head 作为本轮 prior，仅拟合新唯一行，并保留完整继承来源。固定原始 anchor 的 cumulative ridge 是另一目标，需要分离运行 parent、numerical anchor 与累计统计状态。已发布 RLS 的2/3、3/4、5/6反例直接说明两者不能混称。

下一项可实施的切片是实际 published-parent 读取、历史来源闭包和新行去重编译器。其结果必须明确命名为 CurrentPublishedRidgeParent；真实 installed-parent 的运行 owner 读回、CAS/fence和三代实际采用仍需接线。规范中的9A、9B和验收表均是后续工作，没有用虚拟 installed 布尔字段替代运行证据。

[固定源码原字](FIXED_SOURCE_BUNDLE.json)包括27份生产/边界文件，[RLS参考](RLS_SOURCE_REFERENCES.json)包括3份已发布文件。原审阅者和root分别实际重算30份Git blob，全部一致。root阅读全文，并抽查真实 regularized-bias 目标和 CellPartitionOwner 语义；未把身份复核说成第二次逐行审完全部27个源码文件。

[原审阅清单](REVIEW_MANIFEST.json)保留原字节与历史路径。[根复核](ROOT_PUBLICATION_CHECK.json)记录发布前身份检查。没有重跑RLS、生成新策略、编译或启用新的训练入口。
