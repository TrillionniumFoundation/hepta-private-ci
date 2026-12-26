# 递归价值的符号影响和 147 参数实验状态

截至 2026-12-26 13:50 UTC 抽查，Hepta 新增三次提交。三次均重建 Git 树，末次包含 20,368 个文件路径。见 [29](main29.json)、[30](main30.json)、[31](main31.json) 和[前一轮](UPDATE28.md)。以下不把预注册预算算作实际结果。

| Hepta 主线 | 已核对 | 能说明的范围 |
|---|---|---|
| [6a14dd1c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6a14dd1c48eea1064694040c68410f7c3b6fe433) | NDU 递归价值比较，独立得到根部下降 1/2 的反例 | 局部改进需要递归算子保持序，或另证加权总影响 |
| [bae2d866](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bae2d866c53472d1b113917fad95735e4e46caa6) | 49 文件逐项字节、Git 对象和摘要，协议内 27 个科学源，12 个人工风险区间 | 同一 147 个输出参数、相同目标与球半径。Direct、Adam、APG 各四见证，Direct 另有两种消融。均在固定表征上，无法比较完整网络 BP |
| [f36123c1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f36123c1ea558187fd893dab88b332d9dec0e718) | 三个主机文件逐项对照，静态收据科学执行数为零 | 训练 32、选择 16、封存后测试至多 1,024 个世界。若实际选中内容全同，协议允许提前结束 |

[计算结果](wsp31_review.json)采用旧 32 个世界的普查收据。16,100 个增广状态分成 8,969 类，4,354 类含别名，1,327 类有安全替代动作。完整约束 5,626 行，旧正占用限制仅 111 行。旧收据新增候选为零。对风险人工例独立枚举损失原子做凸优化，含最差 5% 只取原子一部分的情形，重算均值、CVaR、调用、总值及阈值损失，逐项落在原包围内。

Chain 主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。[并行源清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/545fcd8d03cd06427c07953c6264bea97d0ed084/qualification/trajectory-useful-learning/public_fit_next.md)报告 432 个引用有 305,100 个路径与对象对，独立位置上界仍为 31/60。此处引用其统计，未按新增 80 个对象重复计奖。

## 允许负权时能否仍证明有限图改进

令拓扑有序的已定策略有局部残差向量 $a$，后继的价值变化到本节点的影响矩阵 $W$ 严格上三角，允许负值。在固定仿射递推下，变化满足 $d=a+Wd$。若只知每个残差在区间 $[l_i,u_i]$，则根部最小可能变化为

$$
\sum_i \min(m_i l_i,m_i u_i),\qquad
m^T=e_0^T(I+W+\cdots+W^{n-1}).
$$

因 $W^n=0$，代回即得线性式。按坐标取端点实现盒上极值。实现只需根节点放 1，沿拓扑序累加每条边的影响。所有先驱的影响在共同后继合并，避免同一个残差在不同路径被取成相反端点。若残差受同一权重约束，此式仍为下界，独立端点未必可达。非线性裁剪、依策略变化的概率和未知 Jacobian 也不能直接按固定矩阵处理。负系数并非概率或代币份额。

[有理数枚举](wsp31_review.py)用 343 个四节点图，根到两子边为 $t,1-t$，两子到共享叶的边为 $r,s$，三数分别取 −1 到 2 的半格。子残差各在 [0,1]，共享叶在 [0,2]，根为 0。检查 2,744 个顶点，所有端点相等。234 图允许局部非负但根部下降。比起逐层传播独立区间，96 图界更紧，14 图额外证成根部不降。这些是有限反例与算法测试，无法估算生产失败率。

复算时从上表三个提交分别取得 `research/wsp_continuation_20261226_e044` 子树。W29 指向第一棵的 root_theory，W30 和 W31 各指向对应的 safe_action_margin_v6，保留 W31 的同级 evidence。

```sh
python3 wsp31_review.py "$W29" "$W30" "$W31" | cmp - wsp31_review.json
python3 -m unittest test_wsp31
```
