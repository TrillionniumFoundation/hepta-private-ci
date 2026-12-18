# Encoder 加载报告修复：ROOT 复核

本次修复对应首次真实十二项 encoder 作业的原始失败：完成一次文本 forward 后，加载报告中的 Python set 不能直接 JSON 序列化。原失败原件与唯一向量已保全；没有把该次作业计为十二项通过。

ROOT 完整读取原/新科学主体、九处精确替换及独立审阅，并运行自写的纯数据接收脚本：63 项原字、SHA256、Git blob、双向替换与五文件闭包检查通过。没有在接收环境执行候选 worker、AST、模型或随机数。首次自写接收脚本误把已有 predecessor 两字段视为新增，断言失败；核对原 manifest 后修正为实际四字段变化，保留最初脚本 Git 4eba9b4c49e1d981da9e6d0489d45903e8df325c。此接收器修正没有修改候选科学代码。

两份 worker 已在 41fd69e102faeb684091e7a1cd71c364af5fd3c7 提交，共 729 行。新报告只为 exact built-in set 建立严格 JSON 可写副本，保留原始 loading 四项拒绝条件，独立保存有界 primary/publication error。receiver 只更新 worker 身份。新自然编码闭包的五文件总计 72182 B；P、support、media 和 codec 原字均保留。尚未执行新的十二项验证，也没有执行自然 64 forward。

正常 hepta-runtime 对新 v2 目录的两次 create-only 写入均返回 SSH 255；第一次后 file_info 观察到目录不存在，第二次后的后续 file_info 也返回 SSH 255，因此新文件当前是否写入仍待正常只读核实。没有将传输错误当作无副作用或模型失败，也没有启动 v2 作业。
