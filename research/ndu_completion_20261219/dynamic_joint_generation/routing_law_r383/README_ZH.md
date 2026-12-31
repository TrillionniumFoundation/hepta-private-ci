# 路由概率的有限线性可行域接口

两份实现分别完成 n≤4 的完整有理活动基顶点枚举，以及保留 action/outcome/child/cost 相关性的概率展开和外部严格区间选择。它们不是 R381 神经参数域的全局优化器。

状态：SOURCE_ONLY_UNRUN；固定 14 项接口资格正在独立冻结，当前没有新的 risk/H、模型或 provider 执行结果。完整数学前件、R381 原代码映射和源冻结在 COMPLETE_SOURCE_PACKET.json、ROUTING_LAW_AND_PORTFOLIO_ZH.md 与 IMPLEMENTATION_CONTRACT_ZH.md 中。Source map 原件保留在完整包内。

预算/位宽/执行拒绝与可行域为空分开记录。只有全部活动基完成或等式出现精确矛盾，才可返回 COMPLETE_EMPTY。Stage 输入的严格值区间及可拼接子策略见证须由外部证明；输入点估计本身不产生该证明。

当前原 joint 完整条件日志未到达严格后处理，维持 WAIT_INPUT。未来资格只核参考算法，不替代原模型或补造配对数据。
