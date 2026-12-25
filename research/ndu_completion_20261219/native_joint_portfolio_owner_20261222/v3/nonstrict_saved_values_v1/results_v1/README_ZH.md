# 保存真值区间的非严格最优准入：实际结果

H 1a2a5598146-d253-16c5f 实际退出0，输出完整持久并确认终态，stdout/stderr双EOF。六个固定图与十一项边界控制均完成；原v1未决记录及完整原文件保持。

|案例|节点|动作|准入动作|新增解决的点平局节点|选定根动作|
|---|---:|---:|---:|---:|---|
|v3_adaptive_original|26|50|49|6|mp1.emit|
|v3_clean_original|1|1|1|0|mp1.emit|
|v3_committed_text_original|3|3|3|0|mp1.refine-text|
|v3_fee_variant|26|50|26|0|mp1.emit|
|deterministic_gain|21|41|21|0|mp1.refine-text|
|tiny_positive_gap|26|50|46|5|mp1.refine-text|

合计103个节点、195个动作、146个准入动作和11个新增解决的点平局节点。每个动作的完整160-bit区间、原v1状态和新门结果都在六份原始case JSON中；一般区间重叠控制仍未决。

准入条件是所选下界不小于所有竞争动作上界；多个动作同时通过时，其最优区间须退化为同一精确点。所得全状态政策结论继承原参考求解器的真Q*包含性与有限图可拼接政策假设。没有重算exp/log、Bellman或模型，也没有验证Native selector或一般递归NDU。

Budget统计窗口CPU12,021,656ns、wall53,197,653ns，截止最后RESULT写入前；它只描述此次整数准入程序，不代表模型推理速度。完整九件原始输出共216,576字节，见ORIGINAL_MANIFEST.json；ACTUAL_EXECUTION.json保留外部终态和固定source身份。
