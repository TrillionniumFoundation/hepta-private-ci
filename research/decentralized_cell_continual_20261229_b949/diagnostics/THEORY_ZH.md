# 表示充分性诊断：经验冲突、线性残差与历史扩张

日期：2026-12-29，America/New_York。研究代码；没有生产接纳、自动候选选择或 useful-work 奖励。

本模块补充已有 [Schur 扩张推导](../../decentralized_cell_20261229/cached_cell_growth/THEORY_ZH.md) 和 [组合推导](../../decentralized_cell_20261229/COMPOSITION_THEORY.md)。已有理论覆盖块矩阵求解、交叉统计与复制导致的正则变化；这里区分三个问题：输入是否丢失了预测所需信息、固定线性读出是否能表达标签，以及经验拟合改善是否能推广到未参与拟合的数据。

## 1. 完整可观察键的经验 Brier 下界

有 N 条观测，标签 y_i 属于 K 类，z_i 是待诊断预测器的**全部可观察键**。同键组 g 的大小为 n_g，标签频率向量为 p_g。对只能依赖 z 的固定概率预测器 q，有精确恒等式：

\[
\frac1N\sum_i\|q(z_i)-e_{y_i}\|_2^2
=\frac1N\sum_g n_g(1-\|p_g\|_2^2)
 +\frac1N\sum_g n_g\|q(g)-p_g\|_2^2.
\]

证明：在每组中加减 p_g，交叉项为零，因为该组的 one-hot 标签均值正是 p_g。第一项是该**经验分布**上的 Bayes Brier 风险，q(g)=p_g 达到它。经验最优准确率为 \(N^{-1}\sum_g\max_k n_{gk}\)。随机输出也不能降低给定键的期望平方损失，因为其额外条件方差非负。`collision_floor` 使用整数计数和 `Fraction`，输出精确分数及浮点展示值。

适用条件非常重要：若预测还读取其他隐藏状态、位置、任务、cell 身份、路由上下文、更新后的权重版本，键必须包括这些信息，或评估必须固定这些条件。不断更新权重的在线预测器不一定是同一个 z 到 q 的函数。只按当前字节或短历史分组，不能给完整 HCSN 建立该下界。

这不是总体分布的下界，也不是置信下界。所有键唯一时经验下界为零，但它可能只是记忆。浮点特征按提供的精确数值相等分组，不擅自分箱；Q24 输入要求真实整数，拒绝浮点舍入冒充精确碰撞。数据导出方仍须保证特征版本、单位、标签和事件对齐。

## 2. 固定仿射读出的正交残差

令 X 包含所有特征和可选偏置列，Y 为 one-hot 标签矩阵，P_X 为 X 列空间上的正交投影。对任意原始分数读出 W，

\[
\|XW-Y\|_F^2=\|XW-P_XY\|_F^2+\|(I-P_X)Y\|_F^2.
\]

因此最小原始平方损失为

\[
L_{\rm affine}=1-\frac1N\operatorname{tr}(C^\top G^\dagger C),\qquad
G=X^\top X,\;C=X^\top Y.
\]

这是固定数据、固定特征、固定原始平方损失函数类的结论。`exact_linear_floor` 对不超过 4096 行、12 个 Q24 特征，用有理数消元处理奇异 Gram 系统并计算精确残差。所有 Q24 特征统一乘常数不改变列空间，偏置列保持自由。XOR 检查显示：输入键可以完全区分样本、碰撞下界为零，同时仿射平方损失下界为 1/2；加入乘积特征后才降到零。信息充分和线性可读出不是同一件事。

较大的行数据走 SVD；只存统计量时，中心化消去偏置，再标准化协方差并做特征分解。保留的子空间由显式浮点阈值确定。**若截断了真实非零方向，保留子空间残差可能高于完整线性类的最小值，因此数值结果不冒充严格下界或严格秩证明。** 原始矩的有效性仍依赖来源与契约；数值形状/有限性/半正定检查不能证明它们来自真实训练。只有二阶矩通常不能恢复逐行碰撞分组，所以 moments 接口明确返回 `collision_floor_available=false`。

## 3. 非线性概率映射的反例

取 x=(-1,0,1)，二分类标签为 (0,0,1)。所有仿射原始分数的最小 one-hot 平方损失为 1/9。另一方面，仿射分数 (1-x,x) 投影到概率单纯形后，第二类概率是 clip(x,0,1)，三行全部预测正确，Brier 为零。

因此原始仿射残差**不能**当作“仿射分数再作概率投影”的 Brier 下界。原项目 ridge 使用单纯形投影与微量均匀混合；BP 比较使用 softmax。投影后概率矩阵也不能直接沿用原始线性分数矩阵的秩界。该反例作为真实运行的独立负检查保留。

## 4. 历史细化、选择与评估

如果细键 h 能决定粗键 g，则两种经验 oracle 风险之差精确等于

\[
L_g-L_h=\frac1N\sum_h n_h\|p_h-p_{g(h)}\|_2^2\ge0.
\]

所以在同一批样本上扩展键必然不会增加 oracle 误差。加入标签本身、未来信息或唯一事件编号也会得到这种“改善”；恒等式本身不证明因果信息、可学习性或泛化。本实验只使用当前及过去字节，块开始用 -1 填充，绝不把下一字节放入键。

拟合、选择、最终评估是三个角色。`disjoint_partition_ids` 拒绝重复事件/组身份，但不同身份不证明统计独立。候选特征若用选择集反复调整，就已消耗该选择集；原项目已被探索的测试书也不能重新宣称盲测。全量历史统计重放、记忆容量与选择次数都应计入预算。

新增 native statistics window 只对同一固定契约的统计块撤入/撤出生效。基线 generation/prior 或 encoder 变化后，旧特征的矩不能自动视为新表征的矩；固定 epoch 内滚动候选不等于跨 generation 的持续表征学习。

## 5. 此次真实数据协议

语料为 Lewis Carroll 1865 年《Alice's Adventures in Wonderland》的公开文本，来源 `https://www.gutenberg.org/cache/epub/11/pg11.txt`。只接受 174311 字节、SHA-256 `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`；内容不符就停止，不替换成新任务或生成样本。

直接导入已冻结的 `natural_inputs/corpus.py`：章节 I–VIII 拟合，IX–X 验证；每 64 字节块重置历史。四个预先固定的历史长度为 1、2、4、8，全部使用相同的 104061 个训练目标和 26149 个验证目标。各 split 的 oracle 单独使用该 split 的标签计算，它不是外推预测成绩。实际预测控制仅拟合训练频次，每类加 0.1 平滑；未见完整历史回退到训练集的当前字节计数，再无计数则均匀。

全部四个配置都报告，不据此自动选取新 cell。完整书文件会为来源身份校验及章节解析而读取，但此模块不计算 XI–XII 的测试目标指标。104061 次训练观测、上下文表容量和原 HCSN 51200 次目标暴露不同，不能用这里的更低验证损失宣称同预算击败 HCSN/BP。历史键也不是完整 HCSN hidden。该书已在先前研究中使用，所以所有结果都是探索性诊断。

另对原实验实际保留的四个 `ridge_statistics_2941..2944.npz` 计算仿射 surrogate 残差。每个文件的内容摘要和完整数值输出均保留；没有重新生成其隐藏特征或训练标签。与原 `RESULTS.json` 的训练原始 surrogate 对比只判断相同固定平方目标还有多少优化空间，不把训练残差搬到测试概率指标上。

## 6. 运行与导出契约

在此目录运行（Python 3 和 NumPy）：

```bash
python check_diagnostics.py
python run_diagnostics.py --book /path/to/public-source-pg11.txt --output NATURAL_TEXT_DIAGNOSTICS.json
python run_diagnostics.py --npz /path/to/ridge_statistics_2941.npz --classes 256 --output MOMENT_DIAGNOSTIC_2941.json
python run_diagnostics.py --npz /path/to/cell_features.npz --classes 8 --output FEATURE_DIAGNOSTICS.json
```

行数据 NPZ：`features_q24`（有符号 64 位范围内的整数）或 `hidden`/`features` 二维矩阵，加 `target` 整数类索引。浮点输入禁止非有限值；Q24 不接受浮点近似。矩 NPZ：`count,x,xx,xy,counts,minimum,maximum`，对应总行数、一阶特征和、特征外积和、特征-标签和、标签计数、逐特征最小/最大值。均以 `allow_pickle=False` 读取。

若从其他目录或复制文件运行，可显式传 `--repo /path/to/hepta-private-ci` 定位冻结 parser。输出记录输入、诊断源码 SHA、Python/NumPy 版本；摘要用于复现身份，不证明训练或 useful-work 的真实性。

8 项代数和契约检查里的小矩阵是明确标记的检查夹具，不是任务性能数据。要诊断原生 cell，下一步应导出固定 generation 的真实 Q24 特征和动作标签，并保留任务、路由和观测契约；需要区分相同完整状态下的冲突与单纯线性不可读出。在没有新独立评估之前，这些诊断不构成获奖或自动部署证据。
