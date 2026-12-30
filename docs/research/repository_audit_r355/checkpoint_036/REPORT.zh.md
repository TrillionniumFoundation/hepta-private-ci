# 固定85f检查点036：cognitive模型、owner观察与只读恢复

3件918行/31641B全文。真实SQL读取在同transaction中形成私有owner observation，保持候选来源/排名和限制；cold recovery以独立CURRENT full-cut和descriptor-copy backend为前件，只暴露历史LaneC，不转写owner。DTO字段/Verified标签/非零digest不独立证明真值或授权。

累计401新读+385精确继承=786；hepta/src353+185=538/917，余379。29670中28884仍身份/未读。引用的后端/调用者按各自ledger保留状态，无间接全文计数。0H/模型/SQLite执行/测试/普通ref。
