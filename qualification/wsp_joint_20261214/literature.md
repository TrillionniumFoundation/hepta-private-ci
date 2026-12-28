# GPT 直接编辑权重的证据与 Hepta 实验设计

检索截至 2026 年 12 月 14 日。下表中的成绩均来自各自作者。本轮独立的模 3 修复和盲测另附逐例记录。三个问题要分开计分。第一，能否找出改变了行为的参数。第二，能否让冻结后的模型在独立输入上改正行为。第三，能否在执行成本、剩余权利和策略反馈全部生效后提高样本外效用。

## 近期直接证据

以下工作包含技术博客和预印本，适合复现实验和生成假设。表中数字沿用各自任务和指标，不宜横向排序。

| 原始材料 | 设计与发现 | 应用于 Hepta 的检验 |
|---|---|---|
| Raza 等，[Sim-to-Real Policy Repair using Weight-Space Programming](https://arxiv.org/html/2612.17806v1)，12 月 11 日 | 编辑器读取 100 条训练环境轨迹和 20 条部署轨迹。在 16 个机器人仿真偏移场景中，表 II 每行最好的 WSP 点估计均优于 20 回合 PPO 微调。四种编辑器各做一次修复，单一固定编辑器存在退化。 | 固定代理和选优组合分开报告，同时计入历史上下文和验证资源。延迟、状态回馈和执行裁剪应在同一条轨迹中核对。 |
| Takehi 等，[Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) 与[原始日志](https://github.com/RikiyaT/lm_understand-logs)，11 月 2 日，技术博客 | 实验 8 允许 GPT-6 Astra 用 Python 和最多 50 批前向。在 Qwen3.5-0.8B 第 15、19 层各 64 个 MLP 输出列中消去循环方向，改 131,072 个值。MATH-500 从 7.9% 到 48.1%，同时触及长度上限的比例从 93% 到 33.1%。少循环的 Gemma 3 270M 对照未显示同类收益。 | 先确认动作可达，再讨论分数。单列“策略恢复可执行”和“单位风险下的决策质量”。按前向样本数、候选数和批次数分别记账。 |
| Srivastava 与 Nandwani，[Extinguishing the Sparks of Weight-Space Programming](https://arxiv.org/html/2612.07194v1) | 在保留首层几何、改换训练目标的策略上，编辑者会沿用错误语义。1,123 参数模 3 实验中，Astra 只看权重修复 3/12，加 64 个标签后为 9/12。 | 强制引入保持网络函数不变的隐单元置换、错报日志、无故障及字典以外的故障。分别比较参数集命中、数值还原和功能通过。 |
| Schmeisser 等，[From Diagnosis to Repair](https://arxiv.org/html/2612.14947v1)，12 月 9 日 | MNIST 与 Fashion-MNIST 故障和欠采样实验中，147 次被接受的修复有 146 次涉及输出层。在禁止偏置修改的九个严重欠采样分类器上，定向微调和直接编辑平均均提升约 3.6 个平衡准确率百分点。 | 至少分开偏置、只改末层、只改表示和联合干预。另加外部校准、费用和阈值对照。 |
| Koterov 等，[Patch, Don’t Retrain](https://arxiv.org/html/2612.10458v1)，12 月 7 日 | 由 Claude 编辑 SmolVLA，独立检查者重新验证补丁链。模拟抓取从 15/60 到 49/60。修复数值和标定问题有效，超出已训练动作范围的任务失败。晋升过程会反复使用部分留出位置。 | 使用不可变父件、并发候选和独立验算器。将多轮筛选集和最终一次性时间窗分离。恢复上一个通过验算的版本，避免沿用失败候选的缓存。 |
| Li 等，[Where Does Weight-Space Programming Help in Repairing Vision Models?](https://arxiv.org/abs/2611.28781v2)，12 月 6 日修订 | 对已知缺陷，固定脚本已能完成多数修复。若输入退化导致完好网络失分，代理在 10 次中有 9 次误改。 | 先查缺失行情、错位时间戳、重复报价、归一化和路由。对独立干净样本测误改率，允许返回空补丁。 |
| Yao，[Forward Weight-Space Programming](https://arxiv.org/html/2611.34612v4)，12 月 7 日修订 | 第 3 节将保护方向、矩对齐和带保留约束的解析最小二乘统一为前向统计驱动的编译步骤。 | 代理只给出作用层、目标和需保留的特征。确定性求解器报告可行秩、目标残差与保护误差。增加“固定求解器无代理”对照。 |
| Li 等，[WeightCode](https://arxiv.org/abs/2611.25476v2) 与[代码](https://github.com/Gen-Verse/WeightCode) | 在五个独立训练的 ViT 上，重新执行十个权重程序平均保留来源收益的 83% 至 110%，直接搬运固定差值几乎无效。 | 跨适配器迁移应重算局部方向，并比较原坐标直拷、显式对齐后搬运和重执行。不要跨训练版本默认神经元编号相同。 |
| Faro 等，[Bench the Weights](https://arxiv.org/abs/2611.37936) | 42 个多故障模型，每题限 25 分钟和 50 次 CPU 前向。若只在单步收益为正时才接受，可能放弃正确的部分修复。 | 允许在隔离副本上联合比较输出与状态干预。记录路径和每一步的反向消融，最终仍需整体验收。 |
| Yang 等，[Writing Weights or Training Them?](https://arxiv.org/abs/2611.27089) | 空间推理上秩一 LoRA 在已监督目标上可胜出，邻近距离任务准确率同时显著下降。 | 在目标日期与保护日期同时比较，保护已有可用的 Put、等待、重置后稳定性及风险限额。 |
| Gross，[Weight-Space Programming of Policies and Their Verification via Model Checking](https://arxiv.org/abs/2611.11604) | 在有限 MDP 上做精确性质验证。有一项动作准确率达 98.4% 的修复违反原有时序要求。 | 对固定四槽两权的离散部分可逐状态枚举；重新计算触发、重置和延续值，避免以逐点准确率代替全程价值。 |

## 可以独立复核的数学步骤

正式发表的 [ROME，NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html) 将因果干预与低秩写入结合。[AlphaEdit，ICLR 2025](https://openreview.net/pdf/603d5074d070d2a044477e975703809626e3557e.pdf) 在已保留键的零空间中约束更新。[LEACE，NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/d066d21c619d0a78c5b557fa3291a8f4-Abstract-Conference.html) 给出线性概念去除的闭式方法。这里借用因果定位、受保护更新和线性对照三个构件，具体求解过程是否用过梯度要逐步记账。

**固定表示的可编辑性。** 用列向量组成目标特征矩阵 $X$、要保留的特征矩阵 $K$、目标残差 $R$。取 $U$ 为 $K^T$ 零空间的一组标准正交基。设 $Z=U^T X$。目标是

$$
\min_{D K=0}\|D X-R\|_F^2+\lambda\|D\|_F^2 .
$$

由于每一行更新都正交于 $K$ 的列空间，可写 $D=BU^T$。正交性给出 $\|D\|_F=\|B\|_F$。展开平方并配方得

$$
D_* = RZ^T(ZZ^T+\lambda I)^{-1} U^T,\quad \lambda>0.
$$

数值实现应解线性方程。若 $U$ 为空，唯一可行更新是零。若 $\lambda=0$，最小可能残差为 $\|R(I-Z^\dagger Z)\|_F$，其中 $Z^\dagger Z$ 是 $Z$ 行空间的投影。若这个量非零，同一表示和保护集合下增加训练步数也无法精确达到目标。若只能更改给定低秩因子的一个因子，还需把输出投到允许的列空间并计算新增残差。

**六类干预。** 对状态表示，找出相同特征对应互斥动作的冲突。对 First-Passage/Reset，固定初始状态和外部路径，逐次记录首次越界、重置时间以及重置后状态。对 Call/Put，先求各动作相对等待的优势上下界。对 Belief，单独比较先验、似然更新和校准收缩。对 Continuation Q，按剩余权利数和时间槽切开即时回报与等待项。对 NDU，按原程序的裁剪、成本和折现顺序逐步回放。解析解保证的是给定特征下局部二次损失最小。只有将完整轨迹输入相同的决策与结算程序，才能评价 $D_*$ 对最终目标的影响。

**判别规则。** 若某动作在全部允许输入上都严格劣于等待，任何只改上游表示的补丁都无法打开该动作。若动作可以切换但目标仍不变，应检查裁剪饱和、后续价值抵消和权利消耗。若拟合或选择集提升但新时间窗失效，保留失败记录并撤回改动。重复查看同一后段样本后，它只适合开发复核。
