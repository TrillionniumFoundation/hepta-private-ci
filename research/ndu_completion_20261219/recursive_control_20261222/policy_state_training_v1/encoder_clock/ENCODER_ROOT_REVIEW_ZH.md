## Root 全文复核与适用范围

Root 完整审阅了本稿的 276 行原稿，并独立核对精确商状态归纳、Riccati 对 log E 的导数界、entropic 的对数 TV 模数、原概率风险递推、预算收紧/放宽夹界与局部 regret 传播。风险边界例已显式区分确定策略和允许任意随机化的情形，并补入 b=0 的随机策略反例；风险指标现统一对应任意有限的所需输出集合。原作者已从缓存确认这些修订的代数。

当前已核的 main 快照为 66837aac10f5fd6a76637a49de41470673195461，joint_entropic.rs blob 为 95c1739f70cd8a1baeb2be15a8c8cd9574be668c。Root 已读该一步算子的完整源码及其接线、范围和 blocker 文档；它采用固定正 eta 的 entropic profile。本稿的充分性条件与实际 epsilon、Delta、rho 仍须在生成数据和合法执行轨迹上验证，不能因为定理成立就把这些误差填为零。

本次只修订条件推导和验收接口，未执行新的模型、H 或 solver。源稿已持久保存，GitHub API 限流解除前仍待推送。

