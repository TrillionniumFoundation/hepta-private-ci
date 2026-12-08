# 原生整合门禁的原始失败与当前执行

截至2026-12-08 11:40纽约时间，v5已观察running；没有把编译成功或旧测试结果当成该快照的测试通过。

| 版本 | 固定源 | 原始结果 | 实际测试数 | 后继处理 |
| --- | --- | --- | --- | --- |
| v1 | ea3f67e | 远端原native profile不含experiments；copy前拒绝。先前一次非绝对Python executable被工具参数校验拒绝。 | 0 | 显式分离原native profile与外部Python profile，保留原请求。 |
| v2 | ea3f67e | compile101，700.902415317s，Memory lease wrapper两处字段访问错误。 | 0 | 仅经实际AuthorityLeaseReadV1.lease读取原字段。 |
| v3 | addfa331 | compile101，602.250907412s，三处测试Box error自动trait转换错误。 | 0 | 明确把原错误coerce到旧TestResult，不转字符串、不改生产门。 |
| v4 | 1f84a19d | compile101，65.647537662s，四个普通Tool owner转换缺口及一个managed Ref表达式错误。 | 0 | 既有Enrolled variant的同址转换及显式保留借用guard。 |
| v5 | 1f24adc3 | job1a25684cc8b-e37d-1d223已launched/running。 | 尚未观察 | 等待本次完整返回及显式CLI覆盖。 |

v2/v3/v4完整TEST.stderr分别85,612/154,865/66,614B，已由原固定版本分块回收并核完整SHA；对应stdout为空。原wrapper的executed_tests字段为null，因为未出现test summary；这里的0来自原明确编译失败而未启动tests，不改写原字段。

v4第一次start连接失败为UNKNOWN。仅按工具原稳定幂等key和完全相同请求核对，随后返回reused=false的可观察job；不能解释为已找回第一次请求或其效果已确定。所有版本的源码profile先逐文件核验；create-only输出和前驱SOURCE-AFTER hash不符便拒绝。仅在明确前驱终态失败后修改同一已预热隔离目录。更旧6cb源码目录及所有失败输出保持原件。

源码、完整请求、工具原返回、原始日志和原SHA均留在各版本目录。工具MCP响应按原文本存储，64位fingerprint不会经过浮点JSON转换。RESULT-DERIVED-FROM-ORIGINAL-STDOUT只解析原完整stdout，不重跑测试。训练样例中的计数不作为真实任务/独立科学样本。

本轮仍在test阶段，未执行just fix或just fmt；后置阶段会单独记录。生产权限窗口、数值预算和测试自动重试数未放宽。普通Tool opt-in与后续真实normal命令不由此gate自动派发。
