# 解析连续控制基准

本目录交付受限 gate × allocation 族的全域解析解、定量偏离界及严格求值候选。四个 rate 的最优值均为 7/8，allocation 为 1/2，latent 混合权重为平坦方向。若同成本 FixedMask11 可选，它严格优于该随机门控族；STOP 尚未指定。

`analytic_budget2.py` 已获两方静态审阅，使用原 source-coefficient H 与二进制浮点系数的精确实数提升。候选预定两次整数平方根、四次严格点逆；物理 owner 尚待冻结，尚未执行。原 v1 与 v2 仅报告字段的差异由相邻物理接口审阅包保留。

`STRICT_H_DEPENDENCIES.json` 保存两件依赖的完整原文及身份；未来只在独立运行目录还原并核对这些原文，不依赖环境中同名模块。`ROOT_DESIGN_IDENTITIES.json` 的 32 项检查已经使用保存的 BigInt 有理数程序核实，但没有运行 Python 候选、平方根、H 或模型。

所有严格根带、执行资源、stdout/stderr 与真实模型收益仍须由各自的实际运行验证。本证明不能替代真实物理控制端口、自然联合任务数据或共享策略训练。
