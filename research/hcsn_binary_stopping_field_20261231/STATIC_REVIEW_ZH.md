# 任意先验停止场的 N+1 界独立静审

固定提交：85860ef707d89eec61b70dfad0b8ff2b19b3c572。完整读取 solver、loader、独立 reference、原 field 辅助合同及两份理论说明；未导入模块、未执行新资格、模型、provider 或 HIA。

## 结论

声明域内，最多 N 次非空改进、N+1 次策略价值求值成立。未发现需要修改该生产逻辑的数学边界问题。结论来自停止结构，而不是将 140 个通过用例外推。

N>0 时，连续 N 个正观察的条件概率至少为 (1−p)^N>0；从有限继续区间任一点，沿该路径必到外边界或更早停止。因此每个强制区间外停止的策略均 proper，并有 (I−P)⁻¹=I+P+P²+…≥I。这个可积性论证先于 optional stopping。

令 C_n 为继续集合。初始 C_0 为空、V_0=G。归纳保持 V_n≥G，且在 C_n 上 V_n>G。旧继续行满足 Qobs(V_n)=V_n>G，故下一轮保留。新加入行原来停止，其残差 r=Qobs(V_n)−G>0；其他行残差非负。于是
\[
V_{n+1}-V_n=(I-P_{n+1})^{-1}r\ge r\ge0.
\]
新行严格高于 G，旧行也保持严格不等式。继续集合只能增加，非稳定轮至少加一行，故至多 N 次改进、N+1 次 V 求值。严格 >G 与平局停止避免零价值往返；一般多动作 MDP 不继承此界。

## 实现与边界

solve 的精确 Fraction 比较、包含关系 guard、预算先检及最终 N+1 guard 对应上述归纳；evaluate 在各继续块上解精确三对角方程。N=0 实际为 0 次，满足界。b=0／1、c≥1/2、空区间和外部初态分别处理；外部行的观察 Q 用邻点真实值计算，没有把 1−c 上界当成精确 Q。

N+1 不包含额外停止时间 T 求解、定位、物化和 loader 重建；O(N²) 是策略阶段有理 API 运算数，不是 bit complexity、进程内存或全墙钟界。p→1/2、c→0 或极端先验可超预算，必须拒绝；c=0、p=1/2／1 不在本构造域。

同完整 episode 目标的候选／三步基线比较允许不同观察数，不能改称同三次观察预算收益。CPU 精确构造也不继承旧 HIA、真实任务分布、外部费用、owner 采用或 RSI 资格。

## 固定源码身份

重新从固定 Git 读取的下列四份文本与本地审读字节一致：

| 文件 | SHA-256 | Git blob |
| --- | --- | --- |
| arbitrary_solver.py | 09a0e2f778a750f8af8421f17fbb0f83b389aba116b67a2360eb2e72791c680e | be298233703f1d2ea7a1b5c08f892328a870d6db |
| arbitrary_prior.py | c52a76b0251e5e1d18cf420551f11c5ccfdcd29a66de18801ad31eff8dfecd2d | b0c5f3af17e05585614f34ca7e8e2e72481f05af |
| ARBITRARY_PRIOR_IMPLEMENTATION_ZH.md | 3449b68f69eb62bbf99d11ca863f7d857860453fae1ef18759b0b342ae75c0a2 | 36d1fe61d66a2a8dbf0859e3f9fba414d680ead7 |
| ARBITRARY_PRIOR_THEORY_ZH.md | d38e0aa0b89f60d8039a27476869a471702922de52040bf2011641e4307ce015 | 4565c0200e0148eee4d18faf559a65ea92923e4a |

来源：[原实现与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85860ef707d89eec61b70dfad0b8ff2b19b3c572/research/hcsn_binary_stopping_field_20261231/ARBITRARY_PRIOR_IMPLEMENTATION_ZH.md)。已发表 6,581 项／57 项资格未在本静审重跑。
