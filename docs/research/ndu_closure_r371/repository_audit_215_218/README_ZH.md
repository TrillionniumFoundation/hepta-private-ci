# R371：canonical 审计 215–218 的原件接合

固定基线为 85f378d4738b655294ff3b31647a2817ba87232c；3898 是原始 canonical 实现范围。本文不把元数据扫描或字节校验算作全文阅读。

新增 21 个 canonical 源文件的全文语义阅读由仓库审计同行完成。Root 全文阅读其新语义记录，独立验证完整五个 packet、成员内容、Git blob 身份、原始工具返回、累计行保留、精确补集和四段链。

本批 173 项保存数据核对为零失败，canonical 已读 1172、剩余 2726。累计记录 1386，其中 214 在 canonical 范围外。此前 59 条未知 SHA256 原样保留，未补造；selected hepta/src 的 917 文件口径仍独立。

VERIFY_SAVED.js 是实际复核函数。输入是 ROOT_JOIN.json 中五个不可变 packet 的完整 UTF-8 内容、packet 列表和批次 NEW_PATHS_21 的行；行的 checkpoint 来自原有 credit_origin。h 只提供 UTF-8、SHA256 和 GitHub 返回解码。文件内附 Git SHA1 实现用于对象身份核对。

先前一次批次连接假设每行已有 checkpoint，失败记录保留在 FIRST_JOIN_ATTEMPT.json。后续只从明确的 credit_origin 导出该字段，没有改源文件或原始行。重打包验证器时修正了沿用的旧报告元数据；173 项的结果和顺序与原保存复核完全相同。

完整 packet 及原始返回由 ROOT_JOIN.json 的 blob/bytes/SHA256 指向。SOURCE_OR_TEST_EXECUTION=0；保存数据验证不是候选程序执行。

发现的实际代码路径包括：QueueService 同一存储实例的持锁/认领接合、重排输入复制排序前缺少已读基数比较、派发失败后的清理错误可能替换原错误。两项最小修复另行保存为 SOURCE_ONLY，编译和测试门槛尚待真实执行。
