# upper32 保存残差传播界：完整计算与负结果

## 结论

**已发布的全域误差传播论证可以应用于全部 192 个保存的 Direct 候选，但这组保守界在本次数据上没有给出一个有效的 CE 改善充分条件。** 它没有成为直接编辑的训练下降保证。线性界和列最大值界在 80 步内严重放大；加入合法状态域截断后，全部 6,144 个候选–样本对的特征 L∞ 界都退化为 2。实际保存的自由特征误差中位数仅为 0.00742787。这里证明的是“这一套界很松”，不是真实网络发散或全部候选失败。[计算原报告](execution-v1/REPORT.json)

本轮在结果计算前冻结协议、源身份和脚本，实际只执行一次，exit 0。24 轮、192 个候选全部保留，包括 99 个原门拒绝候选；没有重新训练、人口 law replay、body forward、VJP/JVP、模型有限差分或回归求解。5,662 项记录/身份/顺序/有限性/保存误差一致性检查通过，错误 0。所用结果不是新的独立测试集。[协议](PROTOCOL.md) · [冻结身份](FREEZE.json) · [全部候选](execution-v1/CANDIDATES.json) · [错误记录](execution-v1/ERRORS.json)

## 1. 计算的真实对象

输入来自原 RAW_RESULTS.zip，21,510,946 B，成员身份在 [INPUT_USAGE.json](execution-v1/INPUT_USAGE.json)；准确完整 SHA-256 为 **68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f**，Git blob 为 4f821e45183f41d8a9a2774639934742deb824aa。源冻结为 9ea7e0641c721818e683bd2eaa4535f0f1f848e5，原请求 hcsn-da8d-reflected-comparison-cpu-v1 早已完整执行。本轮只读同一份既有字节，未提交第二个科学请求。

每轮保存的 COLLOCATION_ROWS.f64le 包含 32×80×4 个原 forced 设计行，列顺序为 [1,self,lower0..3,−Call,Risk,drive]。每个候选都有实际 installed_effective 和 PARAMETERS.f64le。采用实际安装系数计算
$$
r_n=X_n^*\theta-d_n^*,
$$
没有用未缩放回归解或目标 requested 系数代替。共计算 1,966,080 个 candidate–example–time–cell 残差。[实际 source](input-source/direct.rs) · [坐标/安装规则](input-source/coordinates.rs)

forced reference 使用 COLLOCATION.json 中原 native 真正产生的 actual_features。它与原 baseline + target displacement 的差经过重新核对；没有把两者当作逐位相等。自由候选的 features/logits/CE 均来自原 PREDICTIONS.csv。全体 134 个冻结参数在每个候选中再次与初值做 bitwise 比较。实际有效增益的跨语言 softplus 检查使用显式容差，残差仍以原 authoritative installed_effective 为准。

这里有 768 个原 round–example target，每个与八个候选配对，得到 6,144 个候选–样本记录。这不是 6,144 个相互独立的测试样本。全部轨迹、逐例数据和每项检查均保留，读取方式见 [README](README.md)。

## 2. 三种预先固定的传播方式

实际 profile 的四个 upper cell 各自仅接收本 cell 的 self/Call/Risk 及四个不变 lower 边界；upper 之间没有直接边。lower、初态和固定 readout 不变。因此每个 upper 可单独比较边界误差 B 与 48 状态概率的 L1 误差 E。[实际 network](input-source/network.rs)

协议使用已发布推导中同一组全域保守常数，没有按结果调参：
$$
F_C=1,\quad L_C=0.9513701793610124,\quad
L_P=38.723016914696146,\quad c_v=0.25,\quad c_b=30.
$$
这些由真实固定物理常数与解析字段给出，数值记录见 [CONSTANTS.json](execution-v1/CONSTANTS.json)。它们不是对本数据进行采样后把最大值冒充全域 Lipschitz 常数。

每个候选 cell 的实际 self 系数 k、正增益 g_C,g_P 决定
$$
A=2|k|/S+g_C L_C+g_P L_P,\qquad G=g_C F_C+g_P.
$$
共同初态给 B_0=E_0=0，依次计算：

| 方法 | 人口误差增量 | 域截断 |
|---|---|---|
| linear_sum | 用 c_v V + c_b B_next 的和，得到完整非负 2×2 矩阵 M | 无 |
| column_max | 用 max(c_v V,c_b B_next)，保留原按列估计 | 无 |
| column_max_state_cap | 同上，先截断 B_next，再计算 E_next | B≤S=0.4，E≤2 |

每一步始终使用旧 B、E 计算，且重新核对 column_max≤linear_sum、截断界≤column_max。完整矩阵、q 以及 A 各项分解共 768 条，见 [MATRICES.json](execution-v1/MATRICES.json)。域截断来自两条合法状态之间的最大距离，不是对真实误差的测量。

特征是每个 upper 的 80 步平均边界与最终边界，经归一化后：
$$
b_{i,\mathrm{mean}}=\frac{2}{80S}\sum_{n=1}^{80}B_{i,n},
\qquad b_{i,\mathrm{final}}=\frac{2}{S}B_{i,80}.
$$
这是八维误差盒。原自由 feature 只用于最终对照，不反向参与这些递推或选择常数。

## 3. 界究竟有多松

| 全部 6,144 对上的量 | 最小值 | 中位数 | 最大值 |
|---|---:|---:|---:|
| 实际保存特征误差 L∞ | 0.0000510187 | 0.00742787 | 0.02137385 |
| linear_sum 的特征 L∞ 界 | 3.9369×10^7 | 2.1782×10^10 | 2.8130×10^11 |
| column_max 的特征 L∞ 界 | 3.3129×10^6 | 1.7315×10^9 | 2.0910×10^10 |
| column_max_state_cap 的特征 L∞ 界 | 2 | 2 | 2 |

按列取最大值确实改善了简单求和，但仍相差多个数量级。域截断消除了无意义的巨大数值，却没有提供能够区分候选的 L∞ 资格：所有样本都取得同一个最大距离 2。[全部统计](execution-v1/REPORT.json)

截断界与实际误差之比的中位数为 **269.26**，最小值为 93.57，最大为 39,201.29。它与同一固定头、同一实际 target budget 的 L∞ 足够半径之比，中位数为 **1,214.57**，最小值也有 262.34。故此次失败不是仅在极小数值容差附近摇摆；界离所需误差预算很远。

24,576 个 candidate–example–upper 组合全部在 80 步内触及 B/E 的状态域 cap。E 首次达到 2 的步号范围是 8–40，中位 16；B 首次达到 0.4 的步号为 25–77，中位 48。终点全部饱和。全时域 1,966,080 个 cell-step 中，B cap 被触发 883,071 次，E cap 被触发 1,586,957 次。这些都是**上界**达到 cap，并非真实状态误差达到 cap。[保存 cap 标志与完整轨迹](execution-v1/trajectories/)

## 4. 固定头下降预算的对照

使用实际 forced feature f* 作为参考，计算其真实固定头 CE 降幅 D=L(f0)−L(f*)。768 个 target 全部有正预算；复制到候选配对后的预算中位数为 0.01274705，最小为 0.0001297275。它们不是重新选择的、更易满足的候选专属 target。

给定八维界 b，令 g*=W(softmax(W^T f*+c)−e_y)。原有限误差论证给出
$$
U_H=\sum_i|g_i^*|b_i+
\frac18\left(\max_{j,k}\sum_i|W_{ij}-W_{ik}|b_i\right)^2,\qquad
U_L=\max_j\sum_i|W_{ij}-W_{iy}|b_i.
$$
取 U=min(U_H,U_L)。在已声明的实数前提下，批平均 D−U>1e−10 足够保证原 CE 门；正确数门仍独立。这是对同一原 fixed-head bound 的分量盒代入，并未根据已知自由误差选择有利符号。[原 fixed-head 证明](input-source/DIRECT_REALIZATION_BOUND.md)

结果如下：

| 判据 | 通过的候选批次 / 192 |
|---|---:|
| linear_sum 驱动传播足够条件 | 0 |
| column_max 驱动传播足够条件 | 0 |
| column_max_state_cap 驱动传播足够条件 | 0 |
| 直接代入真实保存误差的 signed 足够条件，仅事后对照 | 4 |
| 保存 native 实际批次 CE 降低 >1e−10 | 96 |
| 原完整门：CE 降低且正确数不降 | 93 |

三组传播界甚至没有单个样本满足其 CE 足够条件。截断界的候选平均 D−U 全部为负，范围 −77.7702 至 −71.6448；中位 −74.3921。保存误差的 signed 条件四次成功与先前原 realization 审计一致，说明固定头误差论证仍能解释少数真实改善；把 forced 驱动残差传播到特征的这套保守界，是新诊断所揭示的实际不足。[逐例数据](execution-v1/EXAMPLES.jsonl.gz)

上述零成功不是 192 个真实候选全部失败的证明。96 个实际 CE 降低候选中，92 个连直接代入真实误差的保守 signed 条件也未满足。充分条件失败不能倒用成必要失败。

## 5. 放大发生在哪里，以及仍缺什么

所有 768 个上界矩阵的 Perron 特征值在 **1.360207–1.476973** 之间，中位 1.418735。它是用于误差比较的非负矩阵特征值，不是实际网络 Jacobian 的谱半径；不能由此宣布真实网络不稳定。对 B 换单位只会给该矩阵作相似变换，也不会消除这个上界放大因子。

从矩阵构造能看出两个保守来源。第一，E 的继承项是 1，没有假定人口通道严格收缩；移动速度与 reset 新坐标又不断注入额外误差。第二，A 的 Risk 全域项较大：768 个矩阵中 A_self 均值 12.5988、A_call 均值 0.8583、A_risk 均值 25.5442，A 总均值 39.0013。reset 的 c_b=30 与该反馈一起进入 B→E 误差通道。这里是公式构成与保存矩阵的描述，不是做过去掉某通道的因果消融。

本轮按冻结协议只使用原文全域常数。它没有实现更紧的 reset-gap 区间导数、带概率占用权重的 transition 差界、结构化符号/相关误差传播或新的回归目标。因此不能声称这些替代方案已经有效。

更细的 a posteriori 人口权重界还存在明确数据边界：现存 collocation 行保存两个观察值和边界，不保存每时刻完整 48 维 forced/free population，也不保存 releasing age bin 的逐时质量。两个观察矩不能唯一恢复该概率向量。本轮可以计算目前的全域界并对照平均/终点 feature，不能凭这些行重验真实逐步 E_n 或把未保存的 release mass 填入更紧公式。重建 law 将是额外模型数值执行，不能冒称本轮“只读保存记录”。

对于原来的直接权重编辑问题，这项结果关闭的是“现有保存数据能否检验这条误差论证”的缺口：数据足够，而且检验结果不支持用此界授予下降资格。仍未关闭的是“得到兼顾可证明条件、有效编辑半径和低计算成本的实际训练规则”。降低无权重平均驱动残差、可达 target 和省去 body reverse pass，都不能替代这个缺口。

## 6. 成本、文件和复现

唯一计算在本地 Python 3.12.16 / NumPy 2.3.5 完成，原输入只读。计时包含脚本后续导入、输入读取、界计算和报告前输出写盘；不包括解释器启动、最终 report/manifest 写入或后续封包：

| 工作 | 实际量 |
|---|---:|
| wall / CPU | 16.479089291 s / 17.221772573 s |
| 原 forced rows / inverse-drive consistency rows | 245,760 / 245,760 |
| candidate 残差行 | 1,966,080 |
| 三递推 cell updates | 5,898,240 |
| 新 fixed-head / CE / softmax 行 | 各 7,680 |
| 固定字段坐标求值 | 4 |
| 模型 forward、law replay、VJP/JVP、FD、solver、训练、云请求 | 全部 0 |

CPU 与 wall 来自不同计时，可能含数值库内部并行，不能视为单线程成本。输出共 32 个结果文件约 95.9 MB，含 24 个完整压缩轨迹文件；这是证据存储成本。没有删除失败候选，也没有只保留最优 tau。所有原输入成员的 SHA 在 INPUT_USAGE.json；所有结果大小和 SHA 在 OUTPUT_MANIFEST.json。

执行入口为：
```sh
python3 audit_saved_propagation_v1.py \\
  --archive /absolute/path/to/original/RAW_RESULTS.zip \\
  --out /absolute/new/output/directory
```
输出目录必须不存在。此入口仅供独立复现，当前没有第二次执行。加载轨迹时使用 numpy.load(path, allow_pickle=False)；完整轴说明位于 REPORT.json 的 trajectory_schema。脚本内部以 NaN 标记不适用半径，并在逐例 JSON 中转换为 null；此次全部实际 target budget 为正，未出现不适用半径，也未用缺失值补零。

这些结果属于小型 reflected research profile。它们不推出一般 Transformer、其他神经算子、去中心化跨 Cell Circuit 的训练性能，也不证明 HIA 自动给出这些全域常数。HIA 或原生 runtime 可以检查已提供的源身份、数值合同和明确预算条件；当前计算显示，这一组预算条件对保存候选全部不成立。

