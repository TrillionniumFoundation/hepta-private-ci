# 多个 Cell 共用一个误报预算时如何复核有用功

在 71 个模拟账户上，按领域选择教师比全局选择教师的账户平均净效用高 **0.02765437**。按 Chain V2 逐簇入账，检验统计量只有 **1.140775**，门槛为 **40**。在这条固定序列上，即使事后逐步挑选最有利的允许权重，统计量也最多达到 **13.920872**。这批数据不足以触发该规则。反复调整检验权重不会改变这个结论。

## 实际执行的路径

[比较规则](../outcome/design.md)先用 16 个模拟账户初始化两个路由器。其后的 71 个账户依次产生 [成对损失与费用](../outcome/paired.csv)。所有结果都来自已公开的模拟档案。每个账户只占一个簇。损失为一减任务奖励，费用为每次模拟的助手轮次截断至 64 后除以 256，先在任务内平均，再在账户内等权平均。费用衡量交互次数，未计训练、生成、网络和复验的完整物理成本。

[outcome_join.py](outcome_join.py) 核对档案摘要后，直接调用 Chain 分支的原始 `create_mixture_namespace`、`MixtureTerms` 和 `MixtureEvidenceLedger`。每个账户先登记一个成员，再提交有理数测量。只在第 71 簇检验。关闭原始连接后，由 [family_replay.py](family_replay.py) 独立读取 SQLite 快照，重算所有区间、八个分量的资本、分数和、首次越界和剩余状态。第二次复核比对本地快照摘要。相同输入重跑得到相同的 [结果](results.json)。

该路径实际运行了上游 Python 账本。它直接写入开发测量，跳过原生隐藏标签的 `panel-run`。没有调用原生评分器、外部训练服务、结算服务或共识节点。原始 V2 控制器将保留任务失败的候选损失定为一，并对成本缺失保留未决状态。这里没有这些原生测量，不能据此发放奖励或发布模型。

## 为什么这批账户达不到门槛

记第 $i$ 簇净差为 $g_i=L_{p,i}-L_{c,i}+C_{p,i}-C_{c,i}$。这里费用上界 $1/4$，费用权重一，要求净改善的门槛零，因此分数 $s_i=4g_i/5$ 在 $[-1,1]$ 内。31 个净差为正，30 个为负，10 个相同。净差平均值恰为 $24127/872448$。

每个分量从一开始，以 $1+b_i s_i$ 为乘数，七个固定权重为 $2^{-1},\ldots,2^{-7}$，第八个由过去分数均值的一半截断到 $[0,1/2]$ 后按上游网格向下取整。任意 $0\le b_i\le1/2$ 都满足

$$
\prod_{i=1}^t(1+b_i s_i)\le
\prod_{i=1}^{71}\left(1+\frac25\max(g_i,0)\right)
=13.9208717283\ldots <40,\qquad t\le71.
$$

每个因子的上界至少为一，因而该式同时覆盖所有前缀及这些分量的任意凸组合。这个逐路径结论只使用取值范围和原始数列，无需独立性。它限定这条路径及所用的乘法更新。费用、模型或真实任务变化时应重新评估。

## 跨账本的计数和误报控制

原始 Chain 的 `scripts/dev_clustered_usefulness.py` 第 231–280 行在单库内分配风险、拒绝已见成员。原始 `scripts/dev_retained_panel_ledger.py` 第 131–190 行记录各自声明的风险归属。两份本地库可以分别接受同一成员。三个库各声明 $1/40$ 也都满足单库上限，合起来却超过 $1/20$。

独立读回时固定一个归属、所有命名空间及试验族的误报上限 $A$，拒绝重用分配编号、跨库重复簇或成员、遗漏命名空间和超额分配。未决成员同样占用身份。第 $k$ 个库声明 $a_k$，第 $j$ 个试验占用 $a_k/[j(j+1)]$。若各项在查看本次结果前锁定，且在每个真实零假设下，给定全部既往信息的下一簇净差条件期望不为正，那么每个分量的条件期望不增，平均资本也是非负超鞅。对各库固定任意试验数上限 $m_k$，由最大不等式和并集界，至少一次错误越界的概率至多为

$$
\sum_k\sum_{j=1}^{m_k}\frac{a_k}{j(j+1)}
=\sum_k a_k \frac{m_k}{m_k+1}\le\sum_k a_k\le A.
$$

令各上限趋于无穷，可允许试验总数随历史改变。各试验之间无需独立。需要检验规则可预测、测量区间确实覆盖真实值，而且所有尝试被纳入同一预算。此次单库分配 $A=a_1=1/20$，首次消耗 $1/40$。已经公开的历史档案无法证明条件零假设、盲测、独立抽样或真实用户身份。此处的数值用于检查算法。

## 仓库依据

核对 [Chain main](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88) 与 [Revoke 候选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/c8cdaf300e5d690c890e6811e90ad783f03c8763)。后者保有 [V2 工作分支](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/cde53898d0b52b56f30cfdc1af9ce3f90594fb26) 相同的两个账本脚本。前者没有这两个脚本。

- 两处的 [共识状态](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c8cdaf300e5d690c890e6811e90ad783f03c8763/config/consensus-mainline.json#L5-L13) 和 [联合复核程序](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c8cdaf300e5d690c890e6811e90ad783f03c8763/scripts/ci/chain_hepta_qualification.py#L696-L718) 各自字节相同。工作资格、生产、公开测试网和发布均未获准。现有复核程序始终输出 `HOLD_NO_GO`、`DENY_ALL`，七组共 28 项条件。训练至下一任务的八步需要同一次迭代的同源记录。
- [既往 V2 原生记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c8cdaf300e5d690c890e6811e90ad783f03c8763/docs/development/qualification/hepta-retained-panel-v2-20261209/README.md)保留 14 个原生控制，采用合成标签和人为费用区间。这些控制与本轮执行分开计数。
- [撤回测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c8cdaf300e5d690c890e6811e90ad783f03c8763/integrations/hepta-selected-cell-source-v1/tests/durable_revocation.rs#L45-L146)由测试宿主提供撤回状态，验证旧来源关闭、预算留存和重开后相同回执。[对应记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c8cdaf300e5d690c890e6811e90ad783f03c8763/integrations/hepta-selected-cell-source-v1/README.md#L8-L54)固定 Hepta `1bce98a6` 与 Chain `15257e1f`。真实撤回状态分发、断电恢复、签名头过期和消费者最终使用前的权限核对仍需联测。

## 复验

使用 Linux、Python 3.12 和指向上列 Revoke 候选的受信任 Chain 工作树。在本目录运行以下命令。运行上游预检时须位于上游允许的开发分支。上游依赖均取自原文件，本次以逐项核对 Git blob 的部分工作树运行预检、原始 Python 测试和集成复验，未编译 Rust。

```bash
CHAIN=/path/to/Trillionnium-Chain
(cd "$CHAIN" && bash scripts/project-preflight.sh)
python -B -m unittest discover -s "$CHAIN/scripts/ci" -p 'test_*chain_hepta*.py'
python -B -m unittest discover -s "$CHAIN/scripts" -p 'test_dev_clustered_usefulness*.py'
python -B -m unittest discover -s "$CHAIN/scripts" -p 'test_dev_retained_panel_*.py'
python -B verify_chain.py "$CHAIN"
python -B outcome_join.py "$CHAIN" | diff -u results.json -
```

[原始输出](checks.txt)保留 94、27、16 项上游测试和 10 项新测试。新测试含两份独立库重用同一成员、待决成员再次登记、分配总额超限、删库、六种统计记录不一致及 128 簇共 320 个成员的变长回放。

对自有开发库，先在查看任何结果前运行 `python -B family_replay.py ROOT1 ROOT2` 并单独固化拟议范围摘要。随后使用相同参数加 `--family-sha256 DIGEST`。对于相同已封存快照，可再加 `--checkpoint-sha256 CHECKPOINT` 比对字节。输入应为原路径上已停止写入的可信 V2 库，最多 256 个命名空间和合计 64 MiB 数据库。程序对内存副本只读查询，没有分布式原子快照或抗回退见证。替换整组摘要、遗漏外部试验、给同一任务重新命名以及真实主体身份均需要外部治理和独立核验。
