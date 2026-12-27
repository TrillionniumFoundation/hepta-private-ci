# 全模型 NDU 梯度：概率项反例与有限生成器消融

## 1. 问题与协议

参数改变联合 outcome 的概率时，完整 NDU 梯度必须包含概率变化；遗漏它可以把上升方向反转。正确重参数化到参数无关的随机基底时，则使用相应路径导数，不能重复加入输出密度的 score 项。

本例以一个可学习 encoder、四个标量 decoder 和完全可枚举的有限分布核对训练公式。四标量不代表自然文字、声音、图像或视频；本检查没有取代真实 checkpoint 与多步控制实验。

源码和协议在执行前推入提交 [cfaca7ee58ef469704d4f6d6a7e3ea8dc4e06da9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cfaca7ee58ef469704d4f6d6a7e3ea8dc4e06da9)。协议 SHA-256：`ca280dd4aad83cba7df720e3b349eea1ece58cef9d39da5d66c5c2f1c36b263d`。运行器核对源码哈希和冻结时间并拒绝覆盖结果；全部初值和轨迹见 [training_gradient_results.json.gz](training_gradient_results.json.gz)。

## 2. 完整导数

对固定有限索引、正可微概率、可微净 outcome 和固定 eta>0，令

\[
C(\theta)=-\eta^{-1}\log\sum_i p_i(\theta)e^{-\eta X_i(\theta)},\qquad
w_i=\frac{p_i e^{-\eta X_i}}{\sum_jp_j e^{-\eta X_j}}.
\]

直接求导得到

\[
\nabla C=\sum_iw_i\nabla X_i-\eta^{-1}\sum_iw_i\nabla\log p_i.
\]

第一项经过 encoder、latent 演化和 decoder 回传，第二项包括所有改变概率的因子。固定索引轨迹的概率若由初始条件、策略、转移及终端 decoder 概率相乘，log 概率导数就是各可学习因子的 log 导数之和。固定数据来源分布没有参数项。

这复用仓库已有完整梯度公式，并新增可执行核验。一般 first-passage、reset 或离散停止还可能改变轨迹支持、事件时刻；本例只有一个终端事件，没有自动解决这些边界导数。

## 3. 闭式方向反例

令 eta=1，坏分支概率 `q(theta)=sigmoid(10 theta)`，好／坏分支净 outcome 分别为 theta 与 theta−1。则

\[
C(\theta)=\theta-\log[1+q(\theta)(e-1)],\qquad
C'(0)=1-5\tanh(1/2)\approx-1.3105857863.
\]

忽略概率变化得到的导数却恒为+1。theta=0、固定步长0.01时：

| 更新 | 重新计算的实际 CE |
| --- | ---: |
| 更新前 | -0.620114506958 |
| 仅路径项，theta增加0.01 | -0.632938665042 |
| 完整导数，theta减少0.013105857863 | -0.602514798749 |

两条分支本身都随 theta 改善；坏分支概率增长使完整风险目标下降。这是特定遗漏项的反例，没有否定梯度训练本身。

## 4. 九参数条件生成器

encoder 为 `h=tanh(theta0*x)`；四路 decoder 为 `y_m=tanh(d_m*h+b_m)`，共9个可训练参数。固定目标为 `t_m(x)=tanh(k_m*x+c_m)`，质量同时惩罚四路误差与共同误差：

\[
G=1-0.12\sum_m(y_m-t_m)^2-0.08\left[\sum_m(y_m-t_m)\right]^2.
\]

终端共同坏事件的概率 `q=sigmoid(4h−3)` 随 encoder 变化，净 outcome 为 G 或 G−0.8。四个固定 context 与两个终端分支全部枚举；root CE 对这8个联合原子计算，eta=1.25。该数学坏事件没有接入 MP1 的执行失败状态机。

16个预先指定 encoder scale 下的9个导数，共144坐标，与重新计算完整概率的五点中心差分一致，最大绝对差为 **2.57660282×10⁻¹¹**，预设容差为10⁻⁸。数值差分核验的是本例实现，没有将 binary64 计算称为形式化实数证明。

训练使用固定 contexts `[0.15,0.35,0.55,0.75]`，评价使用 `[0.2,0.4,0.6,0.8]`。这两组都是预设确定点，不能称为总体独立抽样 holdout。两臂从同一8个种子初值出发，执行300步相同的投影梯度上升、步长0.05，唯一差别是是否保留概率项；没有按评价结果选择超参、初值或epoch。代码中的 `frozen_probability` 指每一步求导时忽略概率项；概率的数值仍随当前参数重新计算，没有将整个训练过程的分布固定在初始值。

## 5. 完整结果与取舍

下表为8个初值在固定评价 contexts 上的均值：

| 指标 | 完整梯度 | 遗漏概率项 |
| --- | ---: | ---: |
| 根 CE | 0.874909205858 | 0.693137122516 |
| 原始质量 G | 0.948380817879 | 0.993875783136 |
| 共同坏事件概率 | 0.055163899074 | 0.265416263356 |
| decoder 均方误差 | 0.030620300602 | 0.004749321708 |

8个初值的 CE 差均为正，范围 `[0.164737941969,0.199588018104]`；全部轨迹保留。完整梯度在此更好地优化了指定风险目标，但原始质量与均方误差较差。这一负面指标没有删除：固定效用明确在质量与共同尾部风险之间作取舍。

若产品要求各模态质量底线，应把这些底线写入可行控制／训练约束，并独立验收，不能仅从较高 NDU 推出每项质量均提高。本例没有证明非凸全局最优、泛化优势或自然模型性能。

实际 CPU 计时为1.127743989秒，覆盖本脚本的导数资格、两个方法的全部训练和汇总计算，不含模块导入与最后JSON序列化。完整结果包含4,816个训练前／后参数快照；4,800次参数更新，不把参数快照当成独立数据样本。

## 6. 复核入口

- [training_gradient.py](training_gradient.py)：明确模型、完整／遗漏项梯度与投影更新。
- [training_gradient_experiment.py](training_gradient_experiment.py)：冻结核验、差分、反例与全部两臂运行。
- [training_gradient_protocol.json](training_gradient_protocol.json)：运行前固定的源码身份与设置。
- [training_gradient_results.json.gz](training_gradient_results.json.gz)：逐次训练和所有不利指标。
- [training_gradient_independent_review.json](training_gradient_independent_review.json)及[verify_training_gradient_independent.py](verify_training_gradient_independent.py)：独立解析消去Bernoulli后重建全部4,800次更新，参数与CE最大差均4.44×10⁻¹⁶；144个复数步长导数的最大差2.78×10⁻¹⁶。复现脚本与原执行脚本分别记录SHA及两处路径／输出包装变更。

复现时将源码与协议复制到独立目录，运行 `python3 training_gradient_experiment.py`；运行器会拒绝覆盖已有结果。本轮已保存结果的校验无需重新训练。与真实生成器接线及完整训练路线的关系见 [MODEL_AND_TRAINING_ZH.md](MODEL_AND_TRAINING_ZH.md)。

完整结果采用无损gzip保存；运行 `python3 restore_evidence.py` 可按 [EVIDENCE_STORAGE.json](EVIDENCE_STORAGE.json) 恢复原始JSON，再运行独立复核。冻结源码、协议和原始结果字节不变。
