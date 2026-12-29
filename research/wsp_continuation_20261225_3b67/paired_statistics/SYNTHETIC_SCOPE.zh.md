# 合成组件资格与原数据阻断

本目录的 qualify_synthetic.py 是新的 deterministic_synthetic_component_v1 资格，不是原 512 世界重放。build_synthetic_fixture.py 只写 8 对、16 条固定数学记录，共 128 个二点有限测度描述；未生成物理 world，未执行策略、模型、teacher、训练或 PMF 程序。字段形式借用原 numerical interface，但不声称每条记录对应真实费用路径；fees=0 等辅助值只覆盖该组件的范围校验。

每个 raw UTF-8 记录在进入 JSON/Fraction 前先验证 262144 B 上限、冻结 SHA/字节、pair_id、cohort 和原 index/name 映射。全部 16 记录和冻结 mapping 先取得并核对，再累计。每对重新按同一冻结映射解码。拒绝 oversized、changed bytes、wrong pair、swapped cohort、invalid mass、source identity、incomplete、duplicate、poisoned replay，并验证 detached metadata。组件不能从这些检查推得随机独立性；本合成协议明确 independence_claim=false。

独立 Fraction oracle 对每对全部 15150 坐标比较，合计 121200 次 functional 包围、121200 次平方包围；Python 整数另核全部 15150 个 Q32/u128 moments、15150 个标量均值/方差及 30 个输出行。必须保存 D-A 的 risk/mean/calls 三类实际配对平方与“错误平均两个平方”不同的见证。它们是数值机制见证，不是 D/A 实际效果。

冻结包含 27 个运行输入：协议、qualifier、pair_gate、7 个原数值/设计文件、fixture manifest 和 16 个 raw record；完成前逐文件重新核身份。请求 1 CPU、512 MiB MemoryMax、nice19；源内 CPU soft60/hard65、AS2GiB、FSIZE16MiB、alarm90s，outer120s。一个全新输出目录、一次资格、失败保留，不自动改断言/预算重跑。实际运行前仍须独立审阅与明确授权；当前只有源码/fixture准备。

PROOF.zh.md 原 11751 B / ba89efebd750765e25d728dbaace9627547a3cc70cbe7cf096bc0876c784be02 保留；PROOF.v2.zh.md 纠正单侧 LCB 的措辞并补 Maurer–Pontil Theorem 4/§1.2 来源，数值公式不变。PROOF_v1_to_v2.diff 保存确切差分。pair_gate 的 source-only 历史版本也保留；新 scope 字符串与 input_records 元数据不改变统计数值。

真实 422639 B 旧 stream 和 D/A 各1272 B 原参数仍缺失。合成资格即使通过，也不测真实 PMF 的序列化/计算容量，不补齐这些工件，不取得未来 fresh-world 资格。原 512 流的重放与尺寸观测须另在取得原 SHA 原件后按独立冻结协议执行。新抽样 contract、记录完整性、参数身份和成本/环境合同仍是外部门。完整统计报告始终 production_adoption=false。
