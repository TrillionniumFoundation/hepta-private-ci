# MEM/PRED 共同损失：推导与新种子确认结果

协议在正式运行前已提交为 `bc3950357477a3af5ec51362eec58513a5a2205b`。
这是一次采纳的有限合成机制研究，使用实际研究 owner；并非七种学习能力、
长期持续学习或 RSI 的结果。训练和确认分别运行于两个进程。

## 1. 为什么独立训练再相加可能出错

令 MEM 和 PRED 的二分类 margin 分别为 $m_\theta(x)$ 与
$q_\phi(x_{1:T})$，最终概率为 $\sigma(m_\theta+q_\phi)$。
共同交叉熵的信用信号是 $\delta=\sigma(m_\theta+q_\phi)-y$，
两个参数块应分别收到 $\delta\nabla_\theta m_\theta$ 与
$\delta\nabla_\phi q_\phi$。分别优化两份独立交叉熵产生的信号则为
$\sigma(m)-y$ 和 $\sigma(q)-y$，一般不等于共同目标的梯度。
这不是说独立训练总是失败，而是它优化了不同目标。

精确反例：没有特征、$P(y=1)=3/4$ 时，两份独立最优 margin 都为
$\log3$；相加后的概率为 $9/10$。相对正确概率 $3/4$，额外交叉熵为
$\frac14\log(625/432)>0$。误差来自重复证据，不来自表示容量不足。

本次候选执行 Gauss–Seidel 顺序：固定实际 $Q_0$ 更新 MEM，得到 $M_1$；
随后使用实际完成更新的 $M_1$ logits 作为固定 offset 更新 PRED。它不是
两个同时读取旧 peer 的 Jacobi 更新。候选保存实际 peer identity、offset
摘要、训练数据身份、父参数和完整 Adam 状态；父组件保持不变。

## 2. 可以证明的下降性质

对固定训练 features 和固定 $Q_0$，MEM 是带 bias 的双 logits affine head。
记 $A=[X,\mathbf1]$。完整双 logits 参数的 softmax 交叉熵满足

$$L\le \frac{\|A\|_2^2}{2n}.$$

证明：每行 softmax Hessian 为 $p(1-p)\begin{pmatrix}1&-1\\-1&1\end{pmatrix}$，
其最大特征值不超过 $1/2$；由 $A$ 的线性复合及样本平均得到上述界。
精确梯度步在 $0<\eta\le1/L$ 时满足

$$F(W-\eta\nabla F(W))\le F(W)-\frac\eta2\|\nabla F(W)\|_F^2.$$

这里使用完整两个 logits 的参数化，不能误套单 margin 的 $1/4$ 常数。
对本次 24 个已冻结训练面板进行事后解释性核验：全部满足 $\eta L\le1$，
最大值为 **0.1833402420885265**；记录的 MEM 块训练损失降幅最小为
**0.014162267719910249**。数字来自训练输入和训练 receipt，没有使用
确认标签选择步长。它们不是新增确认假设，也不是 GRU/Adam 的下降证明。

PRED 是非凸 GRU，使用 Adam、梯度裁剪及真实 BPTT。当前没有证明其每步
共同损失单调下降，也没有从训练下降推出未见数据收益。

## 3. 正式协议与比较公平性

- 8 个全新种子 `2026122071..2026122078`，每个包含相关条件 -0.6、0、0.6。
- 从新种子生成初始参数、warmup、训练和选择面板，不复用旧确认 checkpoint。
- 三方法共享每 case 的相同起点、数据和普通四组合选择。旧任务门容忍
  NLL 增加 0.02；改善阈值 `1e-12`。HOLD 和候选失败均保留。
- 主要比较预先固定为 `coupled8 - independent36`；`independent8` 是次要
  同步数对照，`frozen` 是不适应参考。
- 全部 24 case 的候选、selected 模型、Adam 和 fit manifest 封存后，
  另起进程核验外部保存的 seal pin，再生成确认标签。每 case 恢复 7 组模型。
- 确认覆盖旧/新任务、Gaussian/shifted-Laplace 输入面板，每面板 64 行。
  先在 seed 内对条件和面板等权，再对 8 个 seed 等权；不是 24 个独立样本。

| 方法 | 每候选已完成训练 dense MAC | 确认平均 NLL |
|---|---:|---:|
| Frozen | 0 次适应；共同 warmup 另计 | 1.2594602271 |
| Independent 8 | 621,408 | 1.1449451840 |
| Independent 36 | 650,976 | 1.1368896909 |
| Coupled 8 | 651,216 | 1.1011124185 |

主要比较相差 **240 MAC，约 0.0369%**，属于近等计算量而非精确相等。
MAC 是实际调用中的 dense products，排除 scalar/optimizer arithmetic 和 I/O，
不是总 FLOP、能耗或总系统成本。协议没有空算来补齐预算。失败的预留上界
与成功完成成本分开；部分执行失败的实际工作量不会被伪称已精确测量。

全局 fit wall time 为 **105.886726469 s**，进程 CPU 为 **66.752481745 s**。
确认标签生成与评分 wall time **0.544128267 s**，计时开始于 checkpoint
校验/模型恢复之后，因此不能当作整个冷进程恢复的端到端延迟。两线程下
arm 的 process-time span 有重叠，不能相加冒充总 CPU。

## 4. 结果及反例保留

主要平均 NLL 差为 **-0.03577727240652433**；8 个 seed 中 6 个改善、2 个变差。
次要比较差为 **-0.043832765560990236**。仅作描述性报告，不宣称统计显著。

**关键质量诊断：二分类恒定概率 0.5 的 NLL 恰为 ln(2)=0.6931471806，
低于本次所有方法的平均 NLL。** 这是事后加入的基本参照，不改变原预声明
主要比较，也不能省略。共同目标的相对改善尚未形成超过该简单基线的预测
质量。后续必须用新 seed、新确认面板加入概率校准及普通线性强基线，而不能
使用已经揭示的确认数据重选温度、更新次数或任务。

| Seed 后两位 | Coupled − Independent36 |
|---|---:|
| 71 | -0.0174091404 |
| 72 | -0.0300792506 |
| 73 | -0.0127865140 |
| 74 | -0.1555969712 |
| 75 | -0.0311887239 |
| 76 | +0.0035986831 |
| 77 | -0.0470909199 |
| 78 | +0.0043346577 |

| 确认任务 | Frozen | Independent8 | Independent36 | Coupled8 |
|---|---:|---:|---:|---:|
| 旧任务 | 1.0008755305 | 0.9993156460 | 0.9977579037 | 0.9769160935 |
| 新任务 | 1.5180449238 | 1.2905747220 | 1.2760214780 | 1.2253087434 |

独立 GRU 前向复算全部 384 个确认 panel×arm 分数和 576 个 gate 组合分数，
最大 NLL 差为 8.88e−16；全部 24 case、72 个实际 owner 数据库保留。
Coupled8 的采纳为 HOLD 8、单组件 6、双组件 10；同一普通 selector 没有
因方法不同而给予额外选择权限。独立完整账本见 INDEPENDENT_REVIEW.json。

平均改善不意味着每个 seed 或每个条件都改善；总损失下降也不构成任意旧
任务都保留的保证。本实验支持将共同信用信号作为下一阶段候选，不能据此
删除近等成本普通学习基线或宣布全部学习 blocker 闭合。

## 5. 重现与证据

固定协议：`../coupled_fresh_protocol.json`；实现：
`scripts/hepta_cells/coupled_proposal.py` 与 `coupled_study.py`。

```bash
PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1 python3 -m hepta_cells.coupled_study fit \
  --protocol research/seven_cell_audit_20261219/coupled_fresh_protocol.json \
  --output /absolute/path/to/new-fit-directory --workers 2
PYTHONPATH=scripts OPENBLAS_NUM_THREADS=1 python3 -m hepta_cells.coupled_study confirm \
  --output /absolute/path/to/new-fit-directory --seal-sha256 THE_FRESHLY_PRINTED_SEAL
```

本轮外部 pin 为 `587917d0c96020134aec511b768acd6cfe172304c8e1a0f8a04d00c7aba66104`。
新运行会有不同计时/receipt 内容，须使用其自身打印的新 pin。
完整交付保留 24 case 的 SQLite owner、全部模型、fit/确认面板、source/fit
manifest、冻结源及独立复核，不只保存平均分。后续试验应使用另一个预先
固定的协议和新确认数据，不能把本次确认面板重新当作未见测试。
