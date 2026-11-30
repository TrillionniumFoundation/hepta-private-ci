# 用一致的输出层比较原始特征与物理边界

固定此前拟合的六维时间耦合 ALS 隐层，在逐维训练标准化后的原始时间序列和 HCSN 最后物理层的全部时间/价格/边界特征上，各拟合三种输出函数。使用相同数据与标签、正则化强度和核带宽规则，整个比较没有选择超参数。下表给出 DVS 六位主体、肌电十二位主体的等权准确率，以及三个语音拟合在相同 2200 条官方持出集上的平均。

| 表示与读出 | 事件手势 | 肌电手势 | 阿拉伯口述数字 |
|---|---:|---:|---:|
| 原始时间格 + 仿射岭 | 37.25% | 71.18% | 92.27% |
| HCSN 全时段 + 仿射岭 | 56.06% | 73.96% | 92.39% |
| 原始时间格 + 高斯核岭 | 66.46% | 80.56% | 95.11% |
| HCSN 全时段 + 高斯核岭 | 59.75% | 75.35% | 94.73% |
| 原始时间格 + RBF SVM | 68.54% | 82.29% | 95.76% |
| HCSN 全时段 + RBF SVM | 56.89% | 78.47% | 95.17% |

相同线性读出下，HCSN 在事件手势中增加 18.81 个百分点。换成同一规则的高斯核岭后，HCSN 在全部六位事件主体上低于原始输入，平均差 −6.72 个百分点，精确双侧 p=.03125，两个主要比较的 Holm p=.0625。肌电差为 −5.21 个百分点，原始及校正 p 均为 .0703125。语音的差别为 −.38 个百分点，同一留出集合的三个模型种子不作为独立实验单位。这个已有样本的交叉试验表明，对比仅有仿射原始特征的优点，在更强的同读出对照下不再出现。带核的传统对照也是无需任务 BP 的候选；直接法的效果和速度需要同时越过这些对照。

高斯核为 exp(−‖x−z‖²/p)，p 为实际特征数；每个读出只使用训练均值和标准差。高斯核岭对中心化 one-hot 标签求解 (K+.001NI)α=Yᶜ，并恢复类均值作截距；SVM 使用同一核矩阵、C=10 做凸二次规划。单个样本预测时，朴素核岭使用 DVS 945、肌电 432、语音 1152 个训练行。语音抽样有放回，重复项计入原协议预算。物理与原始 DVS 的 SVM 支持向量数分别为 736/865，肌电为 232/218，三份语音约 686–708/788–829。增加核输出层引入了支持样本查表成本。高斯核岭的全部十个算例相对正规方程残差 ≤4.1×10⁻¹⁵。初次五个任务/种子及双方表示、共三十个端点的训练、持出与写盘计时为 3.814 秒，另列物理特征计算与先前监督方向/读出训练代价。这是小样本 CPU 上的头部成本，未计入历史隐层训练，不能单独说明端到端大规模资源优势。

## 核查与复现

两个独立头部拟合的三十个端点逐元素相同。results.json 给出每个算法、种子、类别、参与者、计时与复杂度。outputs 内保存原始逐条得分或 SVM 分类及其额外的一对其余决策分数。验证脚本基于这些数组重新计算正确数和全部组别、统计检验。此研究使用此前已经看过的几个持出集，协议证据只覆盖本轮固定比较。底层推断是 [项目中的有复位物理算子](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/09711724e5a5a3838ec5cc3602973e15c7ea2e53/qualification/hcsn_native_direct_20261129)。

安装 Python 3.12、numpy、scipy、scikit-learn、joblib 和 CPU torch 2.6。在本包根目录工作，evidence 包括原始端点和输入检查点。将 UCI 语音原始压缩档放在 native_data/spoken_arabic_digit.zip，将 UCI 肌电原始压缩档放在 emg_source.zip。运行以下命令重算输入与所有核。肌电 held 输入准备需要此包的独立读取函数，原研究的检验和标注缺失处理已在独立肌电包中记录。
 
~~~bash
python dvs_transfer/prepare.py --split train --directory dvs_data
python dvs_transfer/prepare.py --split test --directory dvs_data
python -c "from pathlib import Path; from emg_study.prepare_emg import prepare; [prepare(Path('emg_source.zip'), s, Path('emg_replay/data')) for s in ('fit','test')]"
python kernel_compare/prepare_features.py dvs features/dvs.npz
python kernel_compare/prepare_features.py emg features/emg.npz
for seed in 71 137 263; do python kernel_compare/prepare_features.py speech features/speech${seed}.npz --seed ${seed}; done
python kernel_compare/compare.py features new_results
python kernel_compare/verify.py evidence new_results
~~~
