# B-only 已存记录核验器：独立静态复审

审阅对象：VERIFY.v1.py，26829 B，SHA256 a63c5a2f485dbe9472888faac6f8f4f7658351d2333b336304510a96ac2b1078；v2 最小差异 SOURCE.v1_to_v2.diff，2226 B，SHA256 c58a025bde8c422d54aeb1a2a525c6c581d6d4d3a10d9471271b09cd3c531c8d。v2 源身份由协议固定为 VERIFY.v2.py，26924 B，SHA256 e76b5ecc6c6e552c63ada4c0decfb0014fe6ae432d15b086bce7e32e8f5cfcff；协议 PROTOCOL.v2.json，1830 B，SHA256 c7e3b554e99f787c88daed1812ad7b3e8678126eacac07738d58e2b5c7cae0d1。

结论：v1 全文与实际既有字段对照发现的三项阻断已由 v2 最小差异准确修正；该差异未放宽完整向量、完整 v2 逆恢复、原件前后身份或调用计数检查，未见剩余静态阻断。

1. 原 SQLite 文件采用 WAL 模式。把它 deserialize 到内存后查询会出现 unable to open database file。v2 使用索引中已经核验的原路径，以 mode=ro&immutable=1 URI 打开，并保持 query_only 与原字前后门。原 DB 未写入。
2. 固定推理源 57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674 的实际有效推荐枚举是 RESEARCH_ONLY_ACT_CANDIDATE / ESCALATE_RESEARCH_ONLY。v1 写成 RESEARCH_ONLY_ESCALATE；v2 修正枚举和对应精确成本分支。本审计只核三组既有且全部有概率的 profile，不扩展 OOD/no-support 范围。
3. 原 labels.target_class 是 PRICE 多分类标签，不能等同 ACT2 的二分类目标。v2 保留原标签文件身份，仅以 int(not parent_correct) 定义 ACT2 target，并核对保存的 target 与 parent_correct。

已只读核对 original.rows.saved_logits、stage/inverse.rows.actual_logits、action_support_diagnostic.frozen_profile_id、numeric_profile/libm_identity、Core ledger.source_used、native buffer_snapshots 与 costs(tool, request_id, status) 的实际字段。完整 original/inverse v2_observations 相等条件保持。旧 source 与原始科学结果均未修改。

本代理没有执行 VERIFY.v1/v2，没有运行测试，没有重算概率、RN、Core、native、模型或训练。为读取大 JSON 的字段与 SQLite schema，使用了两个受限只读摘录作业：1a2af520765-d253-29fa6 failed1（内存 SQLite 查询失败），1a2af531636-d253-29fba succeeded0（固定原件 immutable URI）。两者都保留原来源及日志；它们是字段检查，不是核验器资格，也不替代根代理后来实际运行的独立审计。
