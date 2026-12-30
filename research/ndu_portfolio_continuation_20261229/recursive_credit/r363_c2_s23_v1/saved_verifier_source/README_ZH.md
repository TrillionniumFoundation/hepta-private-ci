# R363 独立 saved-only 核验器：SOURCE_PREPARED_NOT_RUN

此源码针对不变固定 R363 候选 7d807577e72cfb283319cb3e5f7617b2d9b450ab（51847 B / SHA256 72f19c0c9ef17617f29dc90ec639630328ee80d1351a7837e3aaa14ef822317e）。当前尚未收到真实科学产物，因此本目录没有 SAVED_REVIEW_RESULT，也没有执行 verifier 或生成科学 PASS。

运行前必须由 Root 提供完整11件实际科学文件（9件文件加stdout/stderr）、独立收集的 ORIGINAL_OUTPUT_PINS.json、原 R362 C2 18183字节原件、以及一个新审计输出路径。不能用候选自己报的 pins 冒充独立收集身份。使用形式：

    python VERIFY_SAVED_R363.py ACTUAL_DIR ORIGINAL_OUTPUT_PINS.json PARENT_C2_JSON NEW_AUDIT_OUTPUT.json

本核验器不 import 候选，不调用模型/AD、训练、采样、sqrt、root/Bellman inverse 或 provider。它在保存字段上核对 rational identities：8件已保存 backup、两输入总体 residual 的非循环传播、完整 encoder/physical theta chain、两条独立 theta0→1/16 更新、全部14负例。P192/40项多项式只包围保存的 inverse/slope endpoints，来源为已独立审阅的 R362 saved-only verifier；不搜索新端点。工作计数区分原候选报告的8 inverse/768 iterations/8 sqrt，与本核验器没有新 solver 的保存数据算术。

全段 LJ=25/512 和 STOP margin 来自已经独立审阅的固定 rectangle 解析证明；源码检查其完整常数，不以有限网格推全域。当前点 Etheta 只在 theta0 有效，不把它延伸为路径误差。B 的目标是 fixed weighted mean of conditional NDU，不是混合输入/output law 后的 single NDU。

核验器严格检查 external scientific pins、candidate source、parent frozen weights、proposal/trace/actual d、完整输入、worker/receipt/source菜单计数，以及before/after目标区间。实际normal provider状态不由本地算术判断：若有已保存 NORMAL_COLLECTION.public.json，仅记录其pin，由Root独立接合正常收集与释放观察；不会读private control。

STATIC_SOURCE_RESULT.json 仅为文本/AST检查，不是运行输出。未实际收到产物不运行、不合成替代数据、不让toy轨迹填空；原请求保持由Root处理。
