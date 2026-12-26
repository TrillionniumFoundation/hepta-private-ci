# 固定有限联合递归 NDU：实际结果

本次在 functions 的 V8 计算环境中调用固定入口一次。来源是已预先保存并全文回读的 PREEXECUTION_INDEX 7d435ed184f1260f0c09a1ed071cb21f98d05897 和 SOURCE_FREEZE 07a043109a53d6bebc9c77c49dd6d82f60f0c79b。执行前即固定 19 个完整输入和 110 条期望；没有根据运行结果修改源码、输入、阈值或案例。

完整 RESULT.json：
- blob 49f6017234178b15f3116857d58bc1b1b446cb46
- 124688 B
- SHA256 1f3d1adb10ff3934a3dc4a215fcaee9b6a87398e180e9b38d9c59989b5b88c1d

## 实际闭合

19 次 API started/returned；110/110 检查通过；15 次 complete 和 4 次精确指定拒绝。四拒绝均是预先规定的边界：
- F15：零概率但结构可能的分支超预留门，action_reserve；
- F16：第二输出风险资本不足，terminal_risk_capital；
- F17：拆分同一可观察历史，duplicate_observable_history；
- F18：critic 超共同盒，common_value_box。该次已完成的两张策略表前缀保留，没有误报 complete。

累计实计为 integer 74581、rational 11839、gcd 11839、comparisons 4380、guards 24270、atoms 76、policy_tables 30、node_backups 244、forward_steps 117、error_nodes 32、最大 checked bits 32。它们是源码定义的逻辑计数，不是每条机器指令或物理费用，也没有硬墙钟保证。

## 对理论关键点的实际数值

1. 联合相关性：两侧边际错误率相同，correlated 与 anticorrelated 的 toy 目标价值分别 3/8 和 1/2。该 toy 因子为 1/2，不是 exp(−5/2) 的数值近似。
2. 信息 coupling：P/Q 的最优表分别 serial1/serial2。P 的最优可观察策略在 Q 下价值 0，常量子目录最佳只有 1/2。
3. 两条合成 66 路线都达到 cursors=(6,6)、clock=1、used=(4,0,0)，但先揭示/后 flow 价值 1/2，反向顺序 3/8。该例不取代真实 native LR/RL 原件。
4. 非矩形根 law：正确同根目录值 511/1024，逐节点换最坏 μ 的另一个问题为 511/1026。
5. 付费失败顺序：两个程序期望值都为 1/2，失败时 paid mask 却分别为 1 与 3，原 Emit 消费分别为 1 与 2；失败 law 不等价。
6. 负增益：actual=−1；正确 signed lower=−3/2；错误地对负项使用下导数会报 −1/2。
7. 正增益：actual=1，signed lower=1/2，直接双 critic lower=1；非零 critic 残差例 lower=15/32。
8. 统一模型缺陷保留：driver-defect 例 actual=1，但保守双 critic lower=−1/2。负下界没有被删去或“修好”。
9. 有限 μ 不是无限凸 U：两个端点的值都是 1/2；加入二者中点后最坏值降为 3/8。
10. 条件风险资本不是逐点风险筛选：+1/−1 的两子资本在根抵消为 0，两个根输出风险均通过。

J22 单列分支仅验证供应有理 moments 5/8→1/2 时的条件结论 1/40；本次没有生成 exp/log 或取得任何经验 moment 证书。

## 范围

已执行的是固定外部有理模型上的完整历史策略表枚举。每个 μ 使用同一策略；资本、paid/completed、游标、时钟和全部结构分支先准入，再选表。最优只相对于当前资本标记的有限完整菜单。restricted_serials 不是 ridge 参数训练，也不证明其参数空间全局最优。

算子为 F_tau(y)=y+tau(y²−y)/2 或 identity；它是盒内保序的非线性 y-only 离散递归 profile，不是一般连续 BSDE/z/jump solver。没有声称 HIA 已实现这些 BigInt 算术。

完整输入是冻结的普通 JSON；本交付没有认证任意恶意对象、getter/proxy 或无限附加字段的安全边界。逻辑计数与 fixed input 上界不等于生产防御性解析器或进程级 MemoryMax。

本次 0 模型、0 宿主/H、0 PEN/UJI/cal/test 数据访问、0 随机抽样、0 exp/log，未重放旧试验，未更新普通 Git ref。源、原始结果和此说明仅保存为 immutable blobs。Root/独立同行最终审阅尚不由本作者执行结果代替。
