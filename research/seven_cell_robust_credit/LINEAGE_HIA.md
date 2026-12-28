# HIA 重放四代概率更新

[原始分数](LINEAGE_RESULTS.md) · [比例](linratio.hepta) · [损失](linloss.hepta) · [构建](lineage_seed.py) · [产物清单](lineage_native.json) · [调用与检查](lineage_hia.py) · [输出](lineage_hia.json)

在每台主机上，两个 V8 函数分别重建两次。第一次在固定编译器树上取得目标和共享对象，第二次核对直接机器码证明、核心验证、导出和字节摘要。两机清单相同。调用端将完整清单绑定到事先核对的摘要，再对固定目标进行只读加载与代码段核验。

- linratio 在 a≤n≤336 下把阳性数、总数与父比例映射到 Q10。1025 是无父比例的标记，使用 (1024a+512)/(n+1)。否则使用 (1024a+4p)/(n+4)。向下取整。对每对计数试验 7 个边界先验，共 398671 项，再拒绝 5 项非法输入。
- linloss 接收展开后的加权总量、分歧收益与权重距离平方。要求 0≤分歧收益≤加权总量≤76101451776，距离平方至多 72。先减后加，不会发生无符号回绕。32768 项直接核对，另 5 项越界输入均返回拒绝值。
- 每次完整重放另有 50112 次比例和 14284 次损失调用。核对 828 个外部区块分数、12 组权重和采用路径、可见历史输出表、首代回测的权重选择、6039 项预测及所有方法总损失。重复输入和机器复算不增加独立样本量。

HIA 只计算两个局部整数函数。历史可见性、矩阵系数、候选可用性和同分规则由宿主处理。本次没有改动已冻结方案。性能另按[分臂计划](LINEAGE_COST_PLAN.md)计量。

~~~bash
set -eo pipefail
python3 -B lineage_seed.py "$COMPILER" | cmp - lineage_native.json
python3 -B lineage_hia.py "$AB" "$C" lineage_lock.json lineage_score.json native | cmp - lineage_hia.json
~~~

在本目录的干净副本中执行。first 和 native 是首次创建的输出目录。COMPILER 指向与本目录 artifact_set 核对规则相符的 Hepta 源码。
