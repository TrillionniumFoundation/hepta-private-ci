# 同结构细胞学习的正则化与更新顺序：固定消融

日期：2026-12-20。状态：实施前数学与协议；尚未生成本协议的正式数据。

## 1. 本轮只回答一个尚未区分的原因

前轮共同信息、共同任务权重的实验中，302 参数 MEM/GRU 的训练 BCE 很低，保留数据概率质量却差于 26 参数的普通线性方法。两者同时改变容量、参数化、正则化和优化器，故不能把失败归因于耦合或 GRU 本身。本轮保持神经结构、初始化、优化器、数据量和固定步数，做 L2 强度与更新顺序的 2×2 消融。所有先前失败不变，不重用先前确认来选最佳正则化强度。

这项设计在看过旧实验后制定，属于后续研究。新的确认数据必须在所有候选及校准封存后才产生。它检验一个固定强度 0.1 的可复现效果，不是最佳超参数搜索，也不能排除其他强度无效或有效。

## 2. 精确目标及梯度

令同一神经结构的两个 logits 为 `M_phi(x)+Q_psi(x)`，参数分别为 24 和 278 个实数，所有权重和 bias 均纳入正则化。训练目标为

`F_gamma(phi,psi)=sum_i a_i CE(M_phi(x_i)+Q_psi(x_i),y_i)
                    +gamma/2 (||phi||²+||psi||²)`。

旧任务暖启动的 a_i=1/64；新阶段 replay 中，64 个旧样本各为 1/128，24 个新样本各为 1/48，两任务总质量各为 1/2。gamma 只取预先固定的 0 与 0.1，不做搜索。

MEM 使用原 SGD lr=0.1，实际梯度改为原 CE 梯度加 gamma*phi。GRU 使用原 Adam lr=0.01，**先将 gamma*psi 加入梯度，再计算原全 GRU 梯度范数与 clip=5，最后进入 Adam**。这不是 decoupled weight decay。gamma=0 分支跳过所有正则化运算，应与原无正则算子逐字节一致。

Jacobi 的两块梯度使用同一轮起点的对方；Gauss–Seidel 先更新 MEM，GRU 梯度使用本轮真实新 MEM。正则化不改变这项依赖。

对于固定另一块，省略其恒定正则项不改变当前梯度。逐步 trace 因此分别记录 MEM 的 CE+MEM penalty 和 GRU 的 CE+GRU penalty；最终完整 F 必须加入两块 penalty。不同 block trace 值不直接当作整个 F 的单调轨迹。原 Adam 和非凸 GRU没有在此获得收敛或单调下降保证。

### 2.1 训练目标的有界性和适用范围

gamma>0 时 F 连续且 coercive，故有限维空间内至少存在全局极小点。与任一有限比较点 theta_ref 比较，全局极小点满足

`||theta_*||² <= 2 F_gamma(theta_ref)/gamma`，

因为 CE 非负。这只约束真正全局最优点，不能把固定 Adam 终点自动写成满足该界的极小点。实际终点另保存完整损失、参数范数、优化器和梯度工作量。

二 logits 的 L2 与单 margin 的同数值 L2 并不等价：令 w1−w0=beta，最小化 ||w0||²+||w1||² 的解为 w0=−beta/2、w1=beta/2，最小值为 ||beta||²/2。相同 gamma 因而对应 margin 上 gamma/4||beta||²，而普通模型使用 0.1/2||beta||²；GRU 与冗余特征还有额外参数几何。因此本轮的因果比较限于同结构神经四臂；ordinary26 继续作为强质量/成本对照，不能宣称已经与其容量或函数先验完全匹配。

正则化改变有效目标和实际算术成本；共同信息与梯度行访问不等于共同实际 MAC。所有 penalty norm、梯度缩放/相加、完整模型复制、预测与校准均保留真实计数，不填充廉价方法的成本。

## 3. 固定实验

- 新 seed：2026122201 至 2026122208，共 8 个。相关性为 −0.6、0、0.6，共 24 个案例。统计单位为 seed，先在 seed 内等权聚合相关性和规定 family。
- 复用原公开 6 帧、2 数值通道、3 维公开 context 的同一生成规则。普通 26 维族包含该 teacher 结构。没有改造任务使神经方法更占优。
- 共享训练信息：64 条旧任务、24 条新任务。每个 gamma 独立暖启动 64 个 Jacobi 循环，从同一初始参数开始；其两个顺序分支复制同一暖启动参数和 Adam 全状态，再各做 128 个循环。
- ordinary26 固定 L2=0.1，暖启动 128 梯度步、新阶段 256 梯度步。所有学习臂分别具有 8,192 和 22,528 次梯度损失行访问。各 gamma 的共同暖启动在实际总账只计算一次。
- 固定终点，无 early stopping，无 best checkpoint，无确认后修改强度。完整四臂、ordinary、两个 frozen warm source、ordinary warm source与 uniform 均保留。
- 先封存全部 24 案例的训练输入、完整模型和 Adam、trace、成本及源 pin；由根执行者另行固定 fit seal。此时没有校准或确认标签。
- 之后每案例按原生成规则释放两任务各 64 个 Gaussian 校准样本，固定 batch=7、clock=9。每个预测臂独立执行原单 alpha∈[0,1] 的确定校准，最多 64 次二分。再封存全部 profile 和原始预测，由根执行者另行固定 calibration seal。
- 最后每案例一次释放 task0/task1×Gaussian/shifted-Laplace 各 64 个确认样本。全部方法共享这些样本，raw 和 calibrated NLL/Brier/accuracy 按任务、family、相关性和 seed 完整报告。

### 3.1 预声明比较

主要比较为新任务 calibrated NLL 的正则化主效应：

`0.5 * [(L_reg_J - L_zero_J) + (L_reg_GS - L_zero_GS)]`。

同样报告顺序主效应及交互项：

`0.5 * [(L_reg_GS-L_reg_J)+(L_zero_GS-L_zero_J)]`；
`(L_reg_GS-L_reg_J) - (L_zero_GS-L_zero_J)`。

主要比较不按结果挑顺序。另固定每个四臂相对 ordinary 和 uniform 的差、旧任务与各自 frozen warm source 的变化，以及原始分数、Brier 和实际成本。所有负差/正差、失败和零 alpha 均保存。8 个 seed 的描述性结果不能替代跨真实任务总体优势或自动采纳；不进行未声明的 p 值搜索。

## 4. 执行与验收范围

先发布源码，再冻结独立源闭包。用明确标记的代数/有限差分功能夹具检验：gamma=0 与旧实现一致；加入 penalty 后全部 302 个坐标梯度与独立差分一致；Jacobi/GS 的 peer 身份保持；完整 final F 正确；失败成本不丢；源模型不变。夹具不调用正式生成器，不增加正式样本。

正式实验至多一次执行每个完整案例。失败保留实际前缀和所有工件，不自动重启，不按确认结果删除候选或重跑。分阶段写入实际 process wall/CPU，native calls=0（此处是 NumPy 学习算法因素消融，不能被 HIA 数值资格替代）。本轮不产生 owner admission、参数部署或 RSI 结论。

计算资源优先顺序承接已实际查验的 hepta-runtime Colab/Kaggle；此前正常 collection/reconciliation 受阻、身份边界不能越过时，记录资源不可用证据后可使用现有 CPU 环境。不得为绕开已知阻塞而分配重复正式任务。
