# 固定主干语义审计：进行中检查点

固定提交为 `85f378d4738b655294ff3b31647a2817ba87232c`，根树为 `eee74624a5298d89daeb1000a3ded54535275ee8`。当前主干后续漂移单独记录，不改变这次读域。此包是完整身份清单和已读源码的检查点，不是全仓语义通过声明。

完整树含 29,670 个文件路径、26,801 个唯一 blob、4,488 个非根目录。已对全部 4,489 棵目录树按原 Git tree 字节格式重建并核 SHA，包括根树。根递归与 research 整块读取曾发生 Transport closed；随后按已知目录分解的所有成功读取完整、不截断，保留原错误，不把失败请求当完整树。

旧完整 28cb 清单到固定 85f 的差分为 3,378 新增、4 修改、0 删除。四修改已全文读取，完整父本和差分附后。Bellman lib 仅增加 progress-tail 导出；loaded_tests 仅改 stdout marker 换行和失败诊断；run_cpu 改善失败前缀和汇总保存；状态文档补收原 CI 终态。旧 0b3 可明确承接的 progress-tail 条目逐路径列出；table 三实现/probe 及其测试本轮补读，不借旧总数宣称已读。

覆盖分三个层次：本轮完整正文语义阅读、先前明确完整阅读且 path/blob 相同的继承、只有文件身份/未读。`CURRENT_FULL_TEXT_READ` 是本轮正文及结论；`PRIOR_FULL_TEXT_JOIN` 保留每个继承的原 ledger 行；`CANONICAL_REMAINING` 和 `CHAIN_UNREAD` 是未读路径。研究、数据、图、ELF 和状态 JSON 不因枚举或 hash 就进入源码语义覆盖。已复制的 6,221 个匹配本地 Rust 文件也只是可用正文，不自动成为已读。

当前重点链路结论：canonical NDU evaluator/owner/planner 确实接合有界多轴贡献与确定性 Pareto/注册权重选择，但所消费值与费用来自上游输入；其身份绑定不证明物理条件联合律。HCSN Pen/QVI/shadow readout 是不同的已实现数值接口，没有由名称直接建立四模态字节到共同全局目标训练的生产链。R354 的真实内容初态资格与本固定主干生产调用关系仍分开；不会拿研究资格替代 registry/runtime/adoption。

新增可执行修复候选位于 `hepta-ndu/src/evaluator.rs`：若干 public policy/digest 准入先克隆、排序或构造任意长度向量，再核有限轴域。实际 `NduAuthenticatedOwnerV1::open`、planner digest 和 Agentd evaluate_utility 调用已定位；Agentd 时限检查在 evaluator 返回后。该项不同于已修 learned_strict。建议下一独立补丁在借用输入上先核各向量固定上限，再执行原规范化，保持合法输入序列和 digest；需真实边界回归与正常 gate，当前没有执行或修改生产源。

本轮只有只读 Git、本地保存数据身份运算和源文本审阅。没有 H process、候选导入、模型前向/反向、数值参考、求解、测试、编译或普通 Git ref 写入。密码分析相关研究不在审阅范围。完整前置错误和旧负结果不改写。
