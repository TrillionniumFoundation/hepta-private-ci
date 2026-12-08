# 原生整合门禁的原始失败与当前执行

v5 已实际终止失败，完整 635,902B stderr 与空 stdout 已回收并逐字节核验原 SHA。该快照不是通过状态。

| 版本 | 固定源 | 原始结果 | 实际测试数 | 后继处理 |
| --- | --- | --- | --- | --- |
| v1 | ea3f67e | 远端原native profile不含experiments；copy前拒绝。先前一次非绝对Python executable被工具参数校验拒绝。 | 0 | 显式分离原native profile与外部Python profile，保留原请求。 |
| v2 | ea3f67e | compile101，700.902415317s，Memory lease wrapper两处字段访问错误。 | 0 | 仅经实际AuthorityLeaseReadV1.lease读取原字段。 |
| v3 | addfa331 | compile101，602.250907412s，三处测试Box error自动trait转换错误。 | 0 | 明确把原错误coerce到旧TestResult，不转字符串、不改生产门。 |
| v4 | 1f84a19d | compile101，65.647537662s，四个普通Tool owner转换缺口及一个managed Ref表达式错误。 | 0 | 既有Enrolled variant的同址转换及显式保留借用guard。 |
| v5 | 1f24adc3 | job1a25684cc8b-e37d-1d223终态失败；core exit100、1142 PASS/5 FAIL、38 skipped。 | 1147 | 3个撤回入口断言、1个trust activation边界断言和1个真实Tool同writer锁重入已定位；修复待新冻结gate。 |

v2/v3/v4完整TEST.stderr分别85,612/154,865/66,614B，已由原固定版本分块回收并核完整SHA；对应stdout为空。原wrapper的executed_tests字段为null，因为未出现test summary；这里的0来自原明确编译失败而未启动tests，不改写原字段。

v4第一次start连接失败为UNKNOWN。仅按工具原稳定幂等key和完全相同请求核对，随后返回reused=false的可观察job；不能解释为已找回第一次请求或其效果已确定。所有版本的源码profile先逐文件核验；create-only输出和前驱SOURCE-AFTER hash不符便拒绝。仅在明确前驱终态失败后修改同一已预热隔离目录。更旧6cb源码目录及所有失败输出保持原件。

源码、完整请求、工具原返回、原始日志和原SHA均留在各版本目录。工具MCP响应按原文本存储，64位fingerprint不会经过浮点JSON转换。RESULT-DERIVED-FROM-ORIGINAL-STDOUT只解析原完整stdout，不重跑测试。训练样例中的计数不作为真实任务/独立科学样本。

本轮仍在test阶段，未执行just fix或just fmt；后置阶段会单独记录。生产权限窗口、数值预算和测试自动重试数未放宽。普通Tool opt-in与后续真实normal命令不由此gate自动派发。

## V5 完整失败原件与后续范围

实际 core wall 1,986.899168286s；nextest summary 967.692s。两者覆盖不同阶段，不能相加。CLI 因 core 失败未执行，尚未运行 fix/fmt。RESULT.json 的原 SHA 为 d5967f77e2b5c83732f90c1d95a14c8d7792761bcff679ce32f55835d14d688a；TEST.stderr 原 SHA 为 29f5ecd240142658cc87adb6d6cfb7b63e5d8c13c919f9e3e2366fe2ab5f4953。源码与更旧隔离目录均原摘要不变。

三项撤回测试现精确区别 rev1 对当前 rev2 的 RevisionMismatch、实际 rev2 tombstone 的 Revoked，并继续检查零数值入口或原返回保留；不泛化成任意错误。Ledger 叶 producer 在91的结构/时间校验仍通过，但 root-signed activation 最后有效点90后的完整 current cut 必须拒绝。Tool 则通过仅在真实 writer 锁内构造、与同 sink 指针绑定的 opaque borrow 保留全部来源/根/floor检查，消除原二次加锁；未绕过永久fence或延长期限。

下一gate针对实际改变的agentd和learning-ledger运行完整crate测试，并显式覆盖CLI；原memory/intelligence-eval在v5的通过只证明其未变化源码，不把该通过改名为下一gate新执行。所有原失败仍保留，工程测试不计科学N。
