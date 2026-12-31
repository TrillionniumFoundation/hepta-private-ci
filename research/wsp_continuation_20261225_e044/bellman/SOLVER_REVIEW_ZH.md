# LS159 独立源码与数学审计

日期：2026-12-25。审计者工作线：`wsp_literature`。本审计不重复训练，也没有修改被审源码。

被审目录：LS159 v1 源目录。求解器 `source/fit_core.py` 为项目固定源，SHA256 `53057a876fc994a90ab1199dd47e87458ec5f57f78728028a3620e4b0356f773`；其余 `context.py`、`worlds.py`、`run.py` 为同日初稿快照，最终冻结身份以执行协议的 source pins 为准。

## 1. 结论与适用范围

未发现阻断当前新实验的 P0 数学或信息流错误。谱解使用了正确的特征基投影；三个 53 维动作块共享一个乘子，符合总计 159 维的单一球约束；精确 LDL 与残差证书能证明**冻结 binary64 Gram/RHS 所定义的实数二次问题**的下界。新协议也将独立 CTMC 的实际载入延迟到候选封存后的 evaluate 阶段。

有四个需要在报告中明确的边界：

1. 该方法仍然根据 teacher 数据拟合读出；它没有模型参数梯度步骤，但有特征/目标构造、谱分解和标量二分。它不是 CoreTab/CoreWSP 的“禁止闭式拟合”范式。
2. 最终浮点候选被轻微向球内缩。证书可以给出其距离最优值的精确上界，因此应称“有证书的近最优解”，不能把最终保存参数称作精确实数最优解。
3. restricted teacher 只固定终端选择，continuation 决策仍可逐状态任意选择。它不一定能由 159 个共享参数表示。二次拟合最优不等于 teacher 策略可实现，也不等于 NDU 最优。
4. 同一编译目标上 direct 与 4,096 步 head-Adam 可比；这不是完整网络 BP。求解器 CPU 比率也不能直接解释为包含 teacher DP、Gram 编译、选择、证书与测试的端到端节省。

## 2. 共享球谱求解推导

将三个动作块堆叠为 $x\in\mathbb R^{159}$，令 $G$ 为三个 $53\times53$ Gram 的块对角矩阵，$b$ 为堆叠 RHS，目标为

$$f(x)=x^\top Gx-2b^\top x+c,\qquad \|x\|_2\le R.$$

源码的精确 LDL 证明每个冻结块满足 $G_a-mI\succ0$，其中 $m=\mathrm{ridge}/2>0$。因此问题严格凸，解唯一，且因 $R>0$ 满足 Slater 条件。对整个向量使用一个拉格朗日乘子 $\mu\ge0$：

$$x(\mu)=(G+\mu I)^{-1}b,\quad
\mu(\|x\|^2-R^2)=0.$$

若 $\|G^{-1}b\|\le R$，取 $\mu=0$；否则求唯一使 $\|x(\mu)\|=R$ 的非负乘子。若 $G_a=Q_a\Lambda_aQ_a^\top$，则

$$x_a(\mu)=Q_a(\Lambda_a+\mu I)^{-1}Q_a^\top b_a.$$

代码 `einsum('aij,ai->aj', basis, rhs)` 正是 $Q_a^\top b_a$；反向的 `einsum('aij,aj->ai', ...)` 正是 $Q_a$ 乘回。球范数来自完整 `(3,53)` 数组，因此不是误做成三个独立半径。各谱系数给出

$$\|x(\mu)\|^2=\sum_{a,j}\frac{(Q_a^\top b_a)_j^2}{(\lambda_{a,j}+\mu)^2},$$

它连续且在非零 RHS 情况下严格下降，支持扩大括区间后再二分。96 次是实现的迭代计数，不代表获得 96 位数值精度；浮点中点可能在相邻浮点数间停止变化。最后的精确可行性与残差证书承担最终验收。

## 3. 精确残差下界证明

令保存候选为 $\hat x$，$H=G+\mu I$，$r=H\hat x-b$。拉格朗日函数为

$$L_\mu(x)=f(x)+\mu(\|x\|^2-R^2).$$

完成平方得

$$\inf_xL_\mu(x)=L_\mu(\hat x)-r^\top H^{-1}r.$$

由于 $H\succeq(m+\mu)I$，

$$f^*\ge L_\mu(\hat x)-\frac{\|r\|^2}{m+\mu}=:\ell.$$

只要 $\hat x$ 可行，就有 $\ell\le f^*\le f(\hat x)$。源码把每一个 binary64 值经 `Fraction(float(...))` 提升为精确有理数，并以精确半径检查可行性。最终 gap 可写成

$$f(\hat x)-\ell=\mu(R^2-\|\hat x\|^2)+\frac{\|r\|^2}{m+\mu}\ge0.$$

因此它同时覆盖不精确的谱分解、有限二分、F64 乘加和最后内缩投影。Adam 自己的 $\mu=0$ 下界可以比较粗，但两个候选都另外对 direct 产生的同一证书下界求 gap，避免把两个不同下界误当成目标差。

证明对象的准确表述是“已保存浮点 Gram/RHS 对应的实数二次问题”。它不是原始无限精度样本平方和的完整舍入误差证明，也不是对真实市场、独立 CTMC 或部署 argmax 的最优性证明。$m$ 是 $G$ 的下界，目标 Hessian 为 $2G$，对应强凸参数为至少 $2m$。

### 如确有必要，可进一步收紧证书而不改候选

现有 gap 已足够小则无需追加计算。若粗界因 $m$ 小而影响结论，可在候选冻结后选任意近似向量 $z\approx H^{-1}r$，将其浮点值提升为精确有理数，并记 $e=r-Hz$。恒等式给出

$$r^\top H^{-1}r=2r^\top z-z^\top Hz+e^\top H^{-1}e
\le2r^\top z-z^\top Hz+\frac{\|e\|^2}{m+\mu}.$$

把此上界与原来的 $\|r\|^2/(m+\mu)$ 取较小值即可得到更紧下界。这是对同一个固定候选的验证，不产生新训练候选；无需直接构造完整有理数逆矩阵。本审计未为此另跑求解器。

## 4. 投影、数值边界与基线公平性

`project` 使用 $R(1-2^{-40})$ 作为内部目标。边界解因此会被径向略微缩小，除极端下溢等情况外这提供很小的可行余量；真正的保证来自之后精确计算的 $\sum_i\hat x_i^2\le R^2$，不是对浮点范数的信任。

direct 与 Adam 共用同一内缩函数，优化域与惩罚项一致。Adam 从零增量开始，使用固定学习率、固定 4,096 步及同一个 Gram/RHS；没有从 test 调节这些参数。单一预注册 Adam 配置是可重复的预算对照，但不能据此断言所有梯度法或所有训练预算都不如直接法。

`direct49_raw` 的名字表示每动作使用前 49 个特征；它实际保留 $3\times49=147$ 个可编辑权重，把 12 个新增特征权重设零。新的完整头是 $3\times53=159$ 个权重。对照是在相同总球半径内消融费用、剩余时间、risk shift 和 scale 四类特征；应报告维度与参数总数，避免误称“49 参数模型”。

同时应区分当前候选是对原 E6 输出增加残差头，和“修复 E6 原参数”的说法。若原 encoder、tables、已有 head 没有写回，则结果支持这个新增参数子空间内的修复，并不证明已经定位原模型某个缺陷权重。

## 5. restricted teacher 与部署终端一致性

`worlds.restricted_teacher` 从 `(0,4,5)` 中按 `[0,-d-shift,d-shift]` 的 F64 argmax 固定终端动作。其中 $d=\mathrm{float}(2p-1)$，shift 为 `phi[51]`。部署 `policy.action` 对采用解析 belief 的策略使用相同计算和索引顺序；当前 `legal` 对所有非终止状态始终允许这三个终端动作。因此这部分没有终端 mask 或同分优先序偏差。

teacher 再与合法 WAIT/READ/REPAIR 的精确期望值比较，并在完全同分时选更小动作索引，符合整体 argmax 的优先规则。它没有允许线性头覆盖终端 decoder。在旧的无约束 teacher 上出现的终端能力不匹配因此被实际修正。

但应继续分别报告三个差距：

- 无限制 teacher 与终端受限 teacher 的差距，是固定 terminal decoder 的能力损失。
- 受限 teacher 与固定 159 参数类的差距，是表示/参数共享和代理拟合问题。
- 新参数类在 learned law 与 independent law 下的差距，是模型失配问题。

teacher 的输出使用有理数 Bellman 值，回归目标再转换为 F64；接近同分边界时，精确值的排序不保证被浮点读出逐状态保留。因此最终 action bytes、PMF 和完整收益是必要的验收对象。仅报告平方误差仍不足。

## 6. 新协议的信息流审查

已审 `run.py` 的 freeze/train/evaluate 三阶段：

- freeze 固定源文件摘要、真实 checkpoint 摘要、域、样本数、ridge、radius、alpha 菜单和 Adam 步数，并把 `nominal_raw` 从训练模型移入单独 evaluation 文件。
- train 使用 checkpoint 自身 tables 的 `OwnTableLaw` 构造训练目标；训练与选择各有独立种子。alpha 只按 selection worlds 的 learned-law pooled 指标选择，原 E6 是统一 fallback。
- `CANDIDATES_SEALED.json` 包含所有候选参数摘要与选择结果。
- evaluate 先检查 seal 摘要和每个参数文件身份，随后才导入 IndependentLaw、生成测试种子和测试世界。
- 测试动作统一由 learned-law world 构造；独立 law 只改变评估中的转移概率和终端后验，未回流到动作构造。

这是有明确代码路径和分阶段工件的信息隔离。它不是操作系统强制的访问控制证明；同目录文件仍由同一用户可读。也不能因为本次种子后生成就宣称模型从未见过这个离散域中的任何相同世界。协议已明确“独立乘积分布抽样，重复保留”，这一表述合理。

训练使用结构上枚举的全状态而非当前策略占用频率。failure_probability=0 的世界仍可能有结构上可达但概率为零的 failure 分支；这些样本参与代理拟合是已选的加权目标，需要与部署占用质量区分。它不会破坏同目标 direct/Adam 比较，但会造成“拟合更好、实际收益未改善”的可能解释。

## 7. PMF、风险与成本口径

`worlds.pool` 先将每个 world 的完整 payoff PMF 以 $1/n$ 混合，再调用 `risk_summary.metrics` 计算 loss 的最坏 5% 尾均值。该过程不同于平均各 world 的条件 CVaR，符合声明的 pooled CVaR95。

`risk_graph.policy_pmf` 从根状态传播精确有理概率，统计当前与未来的全部调用；终止动作也计入一次调用。费用使用 F64 边费用提升后的精确累加，并用 fee-augmented state 保留非结合舍入所导致的不同费用路径。独立 law 重绑的是相同物理状态和费用图，动作数组相同。

目标 $J=E[r]-\mathrm{CVaR}_{.95}(-r)/4-E[\mathrm{calls}]/100$ 中的 $r$ 已含环境 read/repair/latency 费用；额外的离线计算、硬件能耗和实测服务延时没有定价。协议中的 “physical prices unpriced” 容易被误读成环境费用未计，应在报告中明确这是运行资源的价格边界。

exact rational interval 是这组有限世界计算值的外包区间，不是泛化置信区间。本次 64 个新测试世界支持预注册有限样本比较；若据此声称在乘积分布总体上获益，需要另有预先规定的配对不确定性分析，并对 pooled CVaR 重算整个重采样混合 PMF。不能把逐 world CVaR 差的平均或条件方差替代它。

## 8. 验收建议

本轮可按已冻结协议完成，不需为本审计增加长训练或改动科学目标。验收报告应保留：原 E6、belief-only、zero159、direct raw、Adam raw、147 参数表示消融、两条独立选择后的候选；并分别展示 learned/independent law 的 mean、pooled risk、calls、完整 J、候选是否回退。

若 direct 在二次目标上的证书优势没有转为完整 J 改善，应记录为代理目标或表示/模型失配证据，不能把求解器“正确”当作 blocker 关闭。若 selection 选择 E6，必须报告拒绝编辑；自动回滚属于有效控制行为，但不属于新模型质量提升。

## 9. 后续只读归因已执行

按照 root 的后续授权，独立实现了 `bellman/bellman_gap.py`。它验证 $V^*(s_0)-V^\pi(s_0)=\sum_s d_\pi(s)[V^*(s)-Q^*(s,\pi(s))]$，并在完整 J 差中保留 teacher 与候选的 eta_gap 差。小 DAG fixture、第一个保存的 E6 world 与全部 32 个原训练 world 的精确恒等式均通过。

结果揭示两层问题：teacher 平均调用 3.695516 已高于 E6 的 1.915260，故 teacher 的软调用价格没有满足验收硬门；direct 又留下 0.118978919 的访问支持值 gap，其中 READ/WAIT 占 73.7375%，且调用 4.640506 进一步高于 teacher。该归因未读取测试记录、未新采 world、未训练或改权重，不能用于宣称生产权重的因果定位。

完整证明、原始结果、执行成本和下一轮设计约束见 `bellman/README.md` 与 `bellman/TRAINING_BELLMAN_ATTRIBUTION.json`。此新增证据不改变前述求解器正确性结论，而是说明正确求解二次代理仍不足以关闭模型质量 blocker。
