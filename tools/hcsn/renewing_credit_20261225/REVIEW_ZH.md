# Renewing pressure：独立源码审阅

审阅对象：renewal.py SHA256 d95c89011222f1c905a056a72edfffa3e0803fabbb36bb0ec8920b63c9151575；fit.py cb2474dc05bbeaec6d71c25d328b4eb6a0c53f386830d0a7823e829b67ff6e23；torch_check.py b06e92c03b15af00c1d615c9cef3ec70f1962399b5a01e1645d309fd02d1e0b3。此次是独立数学及源码复核，尚未将作者给出的数值验收冒认为审阅者重跑。

## 结论

在正权有限 Gauss–Hermite 离散模型及当前终点标签契约内，未发现阻碍实际验收的数学错误。可进入预先声明的 48-fit CPU 面板。原 correlated 128-fit payload 不变。

## 关键恒等式

对每个神经时间步和“当前符号是否等于最终标签”的二值状态，前向压力转移为 T(l,k)=alpha*1(l=k)+(1-alpha)*weight[k]。实现先转移压力，再按 p 写入当前输入符号或按 q 保留状态，故 post 的确是未归一化联合概率。末步 matching-state 质量求和给观测似然。

反向 before=q*future+p*future_at_written_symbol，incoming*before/evidence 是该时刻压力与写前状态的后验；代码的归一化复核与此一致。tau*phi(t) 乘“强制写入”和“强制不写”的未来似然差得到 E[epsilon|observation]，乘节点得到 E[z*epsilon|observation]。这产生对 w 和 kappa 的 Fisher 梯度。

hold 的后验为 alpha*sum(post*before)/evidence。refresh 的后验包含所有前驱压力和所有新节点，包括刷新后恰好返回原节点的情形。因此同节点不被错误等同于 hold；hold 与 refresh 两个潜在机制分别计数。alpha_score=same-refresh 是对 alpha 的完整混合转移导数，在 0 与 1 处仍是有限的单侧导数表达式。

固定 kappa 时，完整数据二次目标中的 kappa*E[z] 在新旧条件均值之间相消，得到 X^T(mu_old+b)。联合 kappa 时，代码的 cross、rw、rk 正是完整数据正规方程；对共享 X^T X 正定块作 Cholesky，并用 Schur 补解 kappa>=0 的约束二次最小化，截到零后重新计算 w 正确。alpha 更新为所有转移 hold 后验的平均值，是 Bernoulli 完整数据极大化。各项可共同构成有限 GH 模型的精确 EM 步。

## 数值与比较边界

- alpha=0 或 1 的 EM 会保留该端点；这是潜在混合机制的 EM 吸收边界，不是全局寻优保证。预设可学习方法从 alpha=.5、kappa=.25 开始，避免人为将其锁死。
- kappa=0 时 alpha 不可识别，压力符号对称也意味着将 kappa 限制非负是必要的识别约定之一。
- 正权 GH 模型的单调性不等于连续高斯积分目标的单调性。128→256 节点的最终点 NLL/梯度复核仅提供所测点、所测64样本的分辨率证据。
- forward-only objective/metrics 正确去掉后验计算，但仍分配全前向轨迹；当前面板计时明确包括建模、更新和 train/validation 监控，不可表述为纯核吞吐或所有 BP 算法的下界。
- 同 SciPy L-BFGS-B 配置对比解析梯度与 Torch eager autograd 有清楚比较意义；它不证明新的有限状态模型能直接替代任意 Transformer 或多模态深网络。
- 二值“末次写入是否匹配标签”状态之所以充分，依赖当前 last-write 标签契约；不能直接推广到任意多状态神经网络而沿用本次 O(NKQ) 递推。
