# 在线收据的批量复核与缓存对照

[固定方案](MASSIVE_LIVE_PLAN.md) · [批量复核](mass_live_check.py) · [八项拒绝测试](test_mass_live.py) · [对照结果](mass_live_cached_check.json) · [上游缓存记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24425038a3e0ca91a102786860d12a482c99f80a/research/cell_routing_20261226/massive_cached.json)

固定上游三名来源的**缓存动作**仅作阳性对照。每轮取四端各一条，在该轮任何更新以前，对领域和叶子分别按当前全部有效支持重拟合。初值 W₀、设计矩阵 X、独热目标 Y、岭惩罚 λ>0，对偶解

$$W=W_0+X^T(XX^T+λI)^{-1}(Y-XW_0).$$

把式子乘以 XᵀX+λI 即恢复正规方程，正定性给出唯一解。由此检查原在线递推，无需采信原逆矩阵。每一轮允许四个事件任意先后，轮间不允许提前观察。由提议和已验收结果重建每个样本支持位及唯一标签，按真实次序核对丢弃、前缀、完整示范、编辑和预测摘要。每次撤回都按余下支持重新求解。缓存组 534 轮 2136 项观察，三个模型前向均为 0。

|观察后|新领域 / 叶子|在用领域 / 叶子|共享 / 分层预判正确|
|---|---:|---:|---:|
|S|45 / 20|45 / 20|364 / 145|
|Q|135 / 68|180 / 88|371 / 290|
|M|46 / 26|226 / 114|380 / 333|

按 Q、S、M 顺序撤回后剩余 108 / 55、72 / 39、0 / 0。最后叶子回到先验，第二批 2200 个决定摘要恢复。相同请求反复出现，前后差不能当成新任务增益。

八项破坏性输入测试只改内存副本。拒绝缓存误标、去除缓存标志却无前向、跨轮重复、同轮次序与摘要不符、编辑计数错误、支持摘要对调、撤回计数错误及并发数不符。这里核对的是记录与归档是否一致。仅改报前向次数并伪造整份一致记录仍可能通过，不能由此证明算力消耗、用户授权、数据删除或用于结算。时钟与浮点残差只做范围检查。

在研究目录提供归档目录 MASS 及上游目录 UPSTREAM，先运行

```bash
python -B -m recheck.mass_live_check "$MASS" "$UPSTREAM/massive_cached.json" --cached | cmp - recheck/mass_live_cached_check.json
python -B -m recheck.test_mass_live "$MASS" "$UPSTREAM/massive_cached.json"
```
