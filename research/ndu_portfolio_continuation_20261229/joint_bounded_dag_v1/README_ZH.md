# 固定联合律的有号 DAG 源码

source_v1 保留原 32 件已审源文件及完整 packet/map；independent_peer_v1 和 ROOT_SOURCE_ACCEPTANCE_V1.json 保存后续独立审阅。原 SOURCE_ONLY/NOT_EXECUTED 状态不改。

新递推复用原 leaf/P256 运算和调用者同一 Work，对同一完整固定律、同一费用、报告轴与目标计算值和有号梯度包络，并保留共享、零质量及不同深度的 DAG。原异常、部分节点/梯度、原语结果和最终失败时的 provisional 结果均保留。

8 个 ordinary tests 尚未执行，计划 10 个公共调用、4 返回/6 拒绝或失败；这些是静态计划，不是测量值。本次发布执行数为 0。自然 producer、校准、物理费用、robust 下界、TV104、MP1/Q32、Gap22 及全策略最优性没有因源码审阅而闭合。
