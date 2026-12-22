# 同feature精确批量更新：独立源候选

原V1保持原字。THEORY给完整证明；source-v2/identical_feature_batch_v2.py为实际新实现；QUALIFICATION_PLAN与EXPECTATIONS是待实现driver/launcher的固定资格矩阵，不是执行结果。所有源码只做AST语法解析，未导入/调用数学内核，0求解/0模型。

新API严格保留所有原成员及q−m²/W的组内常数；W=0只增加成员，不改数值状态。不同原feature直接拒绝，不静默近似或fallback。无部署/owner/Chain权限声明。

首轮原8行Woodbury较慢的完整历史记录不改。本次预计4087算术attempts仅是逐源码推算，必须由后续唯一资格实际验证，尚无实测CPU优势。
