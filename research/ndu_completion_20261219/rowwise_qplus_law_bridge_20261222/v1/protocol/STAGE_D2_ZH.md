# D2：固定 30 见证后完整 row-wise 审计（SOURCE ONLY）

本组 `attempt_bridge.py` + `run_bridge.py` 仅源码/AST，未 import/解包数组/调用模型。PLAN 是既定 WORK_PLAN 的原值 literal，不追加输入、路线、种子或重试；各 seed c 仍从已绑定原 V3 PROPOSAL 的精确 binary64 读取。PLAN 中 V3_proposed 对应代码 arm 名 edited。

先读取原 x/id（512 行），完整逐字核三个 STEP600 的参数和 buffer。30 见证固定顺序为 seed 7103/8207/9301 × baseline/edited × STOP/T/TI/I/IT，全部 input_index=0、id=原 ids[0]。驱动明确核整份顺序和组合、完整返回、observer/参数恢复及 x/id 首末身份，才调用 target_rows；仅 len30/allcomplete 不足以打开 target 门。全部路径只消费当前实际返回状态，不传 target/label/旧树/critic/全叶回报。

随后每 seed 原 512 行、每卷 32 行完整审计。同一物理状态供两端 actor，全部 counterfactual 前向计入 audit_spent；每叶 path_spent 仍是对应真实单路径的注册费用，不把累计审计消耗喂给 actor 或当作同一叶回报。每 seed 的第 0 行与此前 10 个已保存见证逐字段比较，不重新执行见证。

attempt 级计时从调用 A/B、输入/模型检查和 trace 安装前开始，finally 独立观察绑定和全参数/buffer。异常绑定即使被恢复仍失败；prepared/operation/恢复身份与原异常均保留，不无条件写 observer restored。Arms 的返回严格在完整身份验证之后。写日志失败不能掩盖原科学异常；所有失败继续使整体失败。

每 seed 的 SUMMARY 分别保留旧严格 LB 向下 floor、精确两端扣减、新 lower、新实际区间、旧保存均值区间转移、全部 512 行的负项索引。执行完整性 passed 与 strict_bridge_positive 分开：非正收益/更差质量/更高成本仍是完整结果，不筛 seed，不以 pooled 改善代替任何 seed 门；下界/区间逻辑矛盾则真实失败。

48 卷逐卷关闭，最多保留一个 32 行数组卷；普通失败保留前缀及 PARTIAL 行。所有三模型在全局 finally 再恢复原始身份，随后封辅助证据、RESULT；关闭和最终 RESULT 写入失败由科学入口/实际 child 退出继续拦截。记录窗口包括校验、转换、费用统计、参数恢复和完整日志开销，不是无记录部署延迟。
