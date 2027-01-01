# Phase 后验迁移的精确有限核对

数学条件、证明、反例与实现接合见 [PHASE_POSTERIOR_MIGRATION_ZH.md](../../PHASE_POSTERIOR_MIGRATION_ZH.md)。执行程序使用 Python 标准库 `fractions.Fraction`，全部模型算术和断言采用精确有理数。

本轮最终源码实际执行成功，结果见 [RESULT.json](RESULT.json)。

| 核对项 | 实际结果 |
| --- | --- |
| 2→4 状态的生成元、概率映射与可交换关系 | 通过 |
| 精确过滤前缀 | 1,554；深度四完整历史 1,296 条 |
| generator／likelihood 受扰后的逐步误差界 | 258 个前缀通过 |
| 扰动实例的最大实际 L1 误差 | `641738/16930425` |
| 最大递推上界 | 2；该界没有证明长期收缩 |
| 旧后验丢失新模型所需历史、像空间与强聚合的区别 | 反例成立 |
| 归一化系数二不可直接删除、稀有证据放大误差 | 反例成立 |
| 零 evidence | 明确拒绝 |
| 新独立任务 episode／owner 调用／native 调用 | 0／0／0 |

执行命令：

```bash
python research/cell_system_review_20270101/evidence/phase_migration/verify_phase_migration.py --out research/cell_system_review_20270101/evidence/phase_migration/RESULT.json
```

最终源码 SHA-256：`9c7fdd35e9447bdf4558a6812060a9f69916c05c8e9f0ec8a959dcdb68737a2e`。实际 Python 为 3.12.16；Ruff 0.15.13 格式化前后 AST 相同，格式检查通过，随后运行上述最终源码。首次结果与独立数学审阅原件另外保留，未用新的程序身份重贴旧结果。

离散均匀化矩阵的有限递推核对与文中连续时间证明有明确区别。事件到达／存活信息的联合算子扩展在本文中推导，但不属于本程序已经执行的生产资格。
