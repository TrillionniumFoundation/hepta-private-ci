# 固定终点 box LP 独立静态审查

审查者：weight_space_literature。范围只读下列两份源文件；没有导入模块、运行求解器、读取实际 305 图、动作或评价值，没有生成策略。

## 数学结论

在输入合同成立时，a_i = mu_i(2q_i−1) ≥ 0。对固定 eta，所有 d_i<0 的坐标取 1 不降低目标且减少约束用量；d_i=0 且 a_i>0 同样取 1。因此可行的充要条件为 B≥sum_i min(0,d_i)。正 d_i、正 a_i 的剩余坐标按 a_i/d_i 递减填充是正确的单约束 box 最优解；a_i=0、d_i>0 保持 0 是合法最优选择。

有严格分数项时 lambda 等于该项比例；无严格分数项时取尚未填满项的最大比例，或取 0。该选择满足每个坐标的互补条件及 lambda(B−d·x)=0。R0+lambda B+sum_i max(a_i−lambda d_i,0) 是所有可行 box 解的上界；源码从支付定义独立重算 a/d 后核原始/对偶等值，未复用 greedy 排序当作证明。

所有允许策略的损失原子属于列出的有限集合 A。对任一固定策略，hinge 形式的 CVaR 最小值可在 A 中达到，所以 CVaR 可行域恰为固定 eta 可行域的有限并。对每个 eta 的 box 最优取最大给该受限终点族的全局最优，不覆盖全动作 DAG。min_eta [eta+(H0+sum_i min(0,d_i))/tau] 也恰为该控制族最小 CVaR；这里有限 eta、紧 box 上的最小可交换。

own 零质量的原提交坐标预先锁为 STOP；后续 independent 的零质量变化不重新定义权限。额外的零质量损失原子不产生虚假可行，因为任意 eta 的 hinge 值仍上界 CVaR。未完成 eta 搜索只给已找到的可行下界与原 C 均值上界，不能宣布全族不可行。

## 源码核对及边界

当前 verify_eta 已显式要求 len(actual_fractional)≤1，且核完整决策长度、Fraction 类型、可变权限、箱约束、约束用量、hinge 身份及全部互补关系。此前静审提出的“独立验证也应拒绝多分数坐标”这一接口完整性建议已落实；实际 solve_eta 本来就生成最多一个分数坐标。

没有发现上述数学与实现之间的阻断。此审查没有验证实际图中 q≥1/2、质量守恒、费用身份或 27/81 支持规模；它们仍由未来输入验证和合成资格负责。任何 Fraction 位数上限拒绝属于明确失败，不允许截断为近似成功。本文不声明该科学事件已运行、已通过风险门、已满足 all-state 或已获得生产净收益。

## 输入身份

```json
[
  {
    "path": "/workspace/scratch/0b80cd98f64f/fixed_c_terminal_protocol/terminal_box.py",
    "bytes": 10884,
    "sha256": "47cce47010fabd737a2eebdbfe55a18af79d0e530565811a3821ac2a7294277d"
  },
  {
    "path": "/workspace/scratch/0b80cd98f64f/fixed_c_terminal_protocol/MATHEMATICS_AND_SCOPE_ZH.md",
    "bytes": 10710,
    "sha256": "856b50abfeb1addf4cd3f0f0e7ebfdacaccc387be9d01048dca9a0f273ae39e0"
  }
]
```
