# 固定提交的执行、恢复与轨迹来源审阅

本批全文审阅12个实现文件，共97,870字节、2,765行。固定提交为 `85f378d4738b655294ff3b31647a2817ba87232c`；新增路径均来自上一批明确的remaining表，保持Git blob与原字身份。没有修改运行代码或执行Rust测试。

累计规范源码语义审阅为 **1,343 / 3,898**，剩余 **2,555**；保留的非规范历史条目仍单列。本批不是最新main全仓审计完成，运输得到字节也不自动增加语义覆盖。

## 对NDU生成系统的实际影响

1. process/spawn和command/exec是连接作用域控制，断线终止以及有限输出drain不能替代跨断线恢复的科学owner。生成控制必须另绑定完整模型状态、请求身份和终态产物。
2. executed-tool metadata明确best-effort，参数及待处理记录有界；attempt记录不等于成功、恰好一次或完整真实费用。它不能直接作全局NDU的成本观测。
3. 部分客户端thread/resume响应删除MCP内容与生图项；原rollout及模型恢复历史保留。联合输出条件数据应来自完整原来源，不能用这个展示投影补出缺失模态。
4. resume settings正确分开最近配置与同一最新TurnContext的runtime环境；恢复这些设置仍不等于恢复神经模型缓存、输入队列与随机态。
5. fs handler委托本地文件系统，不提供expected-version或内容digest。稳定训练输入及证据保存仍由当前外层身份合同保证；没有据此声称越权漏洞，也没有改审批、sandbox或策略。

各文件的具体读取范围、测试读取状态及发现见完整SOURCE_PACKET；原源码逐件保留。外置未读tests不计覆盖，inline tests只读不计运行通过。此前MEDIA-01仍保留，original_image_detail两行重导出不构成修复。
