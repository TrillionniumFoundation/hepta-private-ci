# P15 保守 SSE 区间候选 V1

当前交付是**未执行的源码与冻结合同**。它准备对既有 16 个浮点 QR 面的实际系数做便宜的保守 SSE 检查，保留原精确资格与原 96 次前向结果；没有新的编译、求解、目标、训练或模型调用。

## 审阅入口

- [THEORY_INTERVAL_SSE_20261221_ZH.md](THEORY_INTERVAL_SSE_20261221_ZH.md)：物理坐标/整数矩关系、逐基本操作外包络、零/次正规/溢出和严格 IEEE 前提。
- [PROTOCOL_INTERVAL_SSE_V1.md](PROTOCOL_INTERVAL_SSE_V1.md)：固定输入、16 面/四选中门槛、失败保全和独立成本口径。
- [EXECUTION_PLAN_V1.json](EXECUTION_PLAN_V1.json)：拟定的一次编译与一次资格资源；具体 runtime/launcher 仍须另行冻结。
- [interval_sse_v1.rs](source-v1/interval_sse_v1.rs)：原始行的保守残差平方和；不读精确 oracle。
- [check_interval_sse_v1.py](source-v1/check_interval_sse_v1.py)：新端点与已有精确值逐面比较、输入与实际覆盖复验。
- [FREEZE.json](FREEZE.json)：本次源/输入固定身份与 0 执行边界。

固定输入位于同任务父目录的 [input-bundle-v1](../input-bundle-v1/INPUT_MANIFEST.json)，47 文件；manifest SHA256 `6a218c38a1be149398d186f943992faa04e762c9cae02fd8af9e5c6c9d553eb5`。复制事件 `1a29f00c05f-d253-c12f` 实际 exit 0，仅原字复制/身份验证。

新输出必须包住此前精确算出的每面实际物理 SSE；四个预定面 3/3/2/3 的上界须严格低于原 8D 下界。旧下界是原字复用，本片不重新计算或选择它。原正态方程残差、rank 和活动面最优性仍属已完成的独立精确资格。

任何性能结论都等实际有界事件完成后再给。core、字节/IEEE 资格、与既存 exact 的对照、总成本分开记录，不能把核心时间写成全训练时间。当前没有跨平台、盲测、当前部署、付款或 foundation-model 能力结论。
