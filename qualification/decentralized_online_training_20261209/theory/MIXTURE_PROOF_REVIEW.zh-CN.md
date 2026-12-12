# 对 clustered-usefulness v2 的独立数学审阅

审阅对象：`chain_audit/candidate/scripts/dev_clustered_usefulness_v2.py` 的 `predictable_bet`、`advance_capital`、`complete_cluster`。审阅日期：2026-12-09。

## 结论

在下面明确的条件下，提出的混合资本过程具有 anytime 的一类错误控制；在未截断、观测得分独立同分布且正均值时，具有一致的检测功效。代码中的 4,096 cluster 等有限预算不具备“必定检测出所有正增益”的保证。

## 一类错误控制

令 \(X_t\in[-1,1]\)，并假设在无效候选下
\(\mathbb E[X_t\mid\mathcal F_{t-1}]\le0\)。任意可预测 \(\lambda_t\in[0,1/2]\) 定义

\[
K_t=\prod_{s=1}^t(1+\lambda_sX_s).
\]

每个因子至少为 1/2，资本非负。条件期望为
\(K_{t-1}[1+\lambda_t\mathbb E(X_t\mid\mathcal F_{t-1})]\le K_{t-1}\)，因此它是起点为 1 的非负 supermartingale。七个固定 bet 与一个可预测 bet 的预声明等权均值仍然如此。按阈值 \(1/\alpha_j\) 的首次越界，一类错误概率至多 \(\alpha_j\)。这使用的是均值混合，不能换成最大资本再保留同一阈值。

第 \(j\) 个候选分配 \(\alpha/[j(j+1)]\)，只要分配具有真实的全局唯一性且不可回滚重领，对任意候选序列的错误越界概率之和不超过 \(\alpha\)。代码实现的是本地 SQLite 账本，代码本身不提供跨机器全局唯一性。

## 无行政截断时的一致性

假设观测的 \(X_t\) 独立同分布且 \(\mu=\mathbb EX_t>0\)。代码的目标 bet 为

\[
q_t=\operatorname{clip}\left(\frac{\sum_{s<t}X_s}{2(t-1)},0,1/2\right),
\]

首步为 0；后续以分母 \(d_t=2^{\operatorname{bitlength}(t)}\) 向下取整。强大数律给出 \(q_t\to\mu/2\)，取整误差小于 \(1/d_t\to0\)，因此 \(\lambda_t\to\mu/2\) 几乎处处成立。

对 \(|x|\le1\)、\(0\le\lambda\le1/2\)，

\[
\left|\frac{\partial}{\partial\lambda}\log(1+\lambda x)\right|
=\left|\frac{x}{1+\lambda x}\right|\le2.
\]

Cesàro 平均于是给出

\[
\frac1t\sum_{s=1}^t\left[\log(1+\lambda_sX_s)-\log(1+\mu X_s/2)\right]\to0.
\]

再对固定 bet 的有界 log 变量用强大数律，得到

\[
\frac{\log K_t}{t}\to\mathbb E\log(1+\mu X/2)
\ge\frac{\mu^2}{2}-\frac{\mu^2\mathbb E[X^2]}4
\ge\frac{\mu^2}4>0.
\]

这里使用 \(\log(1+y)\ge y-y^2\)，其在 \([-1/2,1/2]\) 上成立。总混合资本至少为该适应性资本的 1/8，因此也最终超过任意固定有限阈值。

## 必须保留的适用条件

1. 一致性针对代码实际观测的保守 lower-score 的正均值。真实净效用为正，但误差区间过宽使 lower-score 均值非正时，此定理不保证检出。
2. 一类错误控制使用每一步条件均值非正。只有全体历史平均或总体边际均值非正，而任务选择依赖过去时，不能直接套用。
3. 同一 cluster 内相关性可通过完整 cluster 聚合处理；跨 cluster 是否满足条件均值假设要由真实抽样和任务定义保证。
4. 固定的候选、父版本、效用单位、正则强基线和新鲜任务绑定是外部前提。数学门不会识别复制 Cell 导致的正则稀释，更不会自动判定收益来源。
5. 这不是链上奖励授权、共识安全或部署许可。当前代码明确保持本地研究范围，此区分应保留。

代码层面观察：`predictable_bet` 只使用已完成 cluster 的 count 和精确 Fraction sum，未见未来观测泄漏；`advance_capital` 固定混合权重，不择优取最大；`complete_cluster` 对集群顺序与完成后冲突做检查。该审阅未覆盖所有账本并发、崩溃恢复或恶意主机行为。
