# 实际 ACT2 B-only 缓存原生资格

此目录保留公开源、原失败说明和 q2 成功结果。私有模型参数、特征、logits、B 原字及账户路径均不包含。

PUBLIC_RESULT.json 汇总阶段成本与调用数；RESULTS.zh.md 解释证据和边界。source/q1 保留原捕获与原失败的代码，source/q2 保留仅修改 workload wire 的恢复代码。SOURCE_PROVENANCE.json 区分原字节源和明确去敏派生，每件有独立 SHA。准备阶段只对 Python 源做 AST 解析，未因此执行模型或 HIA。

protocol 下的 JSON 是明确标记的去敏文档派生，路径替换为不可反推的占位身份，不能冒充原冻结可执行协议。重现私有模型资格需要授权获得原输入与原协议，不能用占位协议启动同身份实验。

q1 官方 schema 拒绝被完整保留。q2 只删除 444 个输入 kind 字段，旧 222 个 oracle 与 871 个标量轨迹原字复用。三个 profile 是 original、实际 B=0 控制、实际 inverse；original 与 inverse 同字，不是三个独立改进算法。

本切片证明固定 base/A 缓存上的原生 B 乘法与加法逐字等价，没有实现完整 encoder、base/A 原生重新计算、v2 softmax 或任意 B 的正式质量角色。
