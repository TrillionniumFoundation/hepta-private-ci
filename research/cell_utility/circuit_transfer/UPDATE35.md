# 风险阈值上界与实际可达能力

截至 2026-12-26 14:39 UTC，继[上次复核](UPDATE33.md)后重建 [34](main34.json)、[35](main35.json) 两棵增量树，根与 GitHub 一致，全部变化在 research，最新共 20,419 个路径。

[94019531](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9401953172233b11358783d826fc36e927664786)提供配对 NDU 样本误差和静态 CVaR 规划的阈值上界。[3f5116a5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3f5116a5208b63a2a667ed5c6d0dd9f3820d0ab7)追加五组审查。对固定同宽、不可约浅层 tanh 网络，在实数开集上精确保住指定读出会限制内部变化。实际可达的离散状态、F64 运算和加宽模型仍需另证。对新列做局部 Jacobian 控制还需要余项、读出补偿和机器误差的界。未看到这两项提交带来新的模型训练或真实使用结果。

[复算程序](wsp35_review.py)先核定四份 Python 源的摘要，再隔离重跑两组资格计算。除时间和内存外与原收据逐字段一致。[输出](wsp35_review.json)含 70 个策略分布、192 个上包络样例、15,552 个逐点不等式、151 个网格界分布、729 个矩阵例、256 个方差例、6 个无效输入。这里重跑的是原程序，不能充当独立算法。W34 取 94019531 的 research/wsp_continuation_20261226_e044/root_theory。

~~~sh
python3 -B wsp35_review.py "$W34" | cmp - wsp35_review.json
~~~

## 用于分配计算

损失 L，尾质量 $\alpha=1/20$，权重 $\beta=1/4$。给定可行表 x，惩罚为 $\beta t+5E[(L-t)_+]$。每个表的得分随 t 增大的斜率在 $[-1/4,19/4]$ 之间。所有表可选范围与阈值无关，故取最大值后的 $\Phi$ 仍满足相同单侧差分界。对 $l<t<r$ 且两端已有上界时

$$\Phi(t)\le \min\{U_l+19(t-l)/4,\ U_r+(r-t)/4\}.$$

这个包络可用于非凹目标，等间距 h 的最坏网格损失至多 $19h/80$。先算最可能突破当前最好已知值的点，再缩小需要求解的区间。下一个[容量实验](CAPACITY_PLAN.md)会以整数运输问题求每个点的值，并用原始流和对偶价格给出证书。公开数据重复使用且一次任务对应多个初始配置，配对界中的独立条件没有得到验证，不报告对未来用户的置信度。

## 两条并行研究线

Chain 主干仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。[代际发布](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/aa28b7679883d2b2cb51038ab2c6f2c9999098fc)在合作者只读完整代的条件下测试本地提交和快照导出之间的进程退出。[分段方案](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/b93eda4fe5bf8561bb104e45e8386ba36fb368bd)拟按段保留后缀，另计重放读取和临时字节。丢失完整末代或设备整体回滚仍缺少外部新鲜度证明。

Hepta 并行的[截止试验](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/84239e52dee0f5fc4a51f2a2fec879c44cd0bbf6)计划让同机三个进程共用打开的文件锁，超时拒绝新任务再查已提交的命令。[通信上限](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/08bd0a0306f0ba9559987f2900accfc9e8ac0ed8)在限定账目内每端 511 字节，原组保住 11/11 次额外检查，角色互换保住 8/13。会话、重传等另计。这些为原作者的本地记录或计划，未独立重演相关进程，也没有真实报酬证据。
