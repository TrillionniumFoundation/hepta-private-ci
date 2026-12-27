# 固定公开输入下的定点动作 margin

令Q=2^24，x为原800个Q24整数，S=Σ|x_j|。对通过原参数域和typed导出检查的F64 master，使用精确系数定义连续仿射分数，避免把浮点矩阵乘近似当成已核实数margin。

每侧head的系数量化误差至多S_side/(2Q²)，有效投影RNE误差至多1/(2Q)。原query/key为0、value/local相同、critic侧bias为0；attention relation和末尾平均精确。导出L1q≤3Q且|x|≤Q使两个±8Q side clip均不触发。

control系数量化贡献S_control/(2Q²)，bias量化和control整体RNE各贡献1/(2Q)。两侧加control共三次有效数值RNE。因此每列归一化分数的误差为
\[
 \epsilon(x)=\frac{S(x)+4Q}{2Q^2}.
\]
最终公共clip是1-Lipschitz，同一界仍适用。×64与Q32位移精确且保持排序。

取
\[
 k(x)=\lceil S(x)/Q\rceil+5,\qquad\eta(x)=k(x)/Q,
\]
即有η≥2ε+1/Q。若目标a对每个其他合法b的真实clip后差至少η，实际定点差至少一个tick，a唯一最高。整数实现为k=(S+Q−1)//Q+5。

原三条线性clip条件继续适用：
\[
 f_a-f_b\ge\eta(x),\qquad f_a\ge-1/16+\eta(x),\qquad
 f_b\le1/16-\eta(x).
\]
目标3的严格最高仍仅为充分条件，原tie→3可能有其他实现；最终完整native核验保留。

因为S≤800Q，上式恢复均匀ε≤402/Q和η≤805/Q。对原88个公开输入作精确整数求和，初始32行的k为44–45，后续56行的k为46–47。逐行S保存在 FIXED_INPUT_QUANTIZATION_ANALYSIS.json。

这是训练前由公开x计算的充分界紧化。它不救已证四点不可能，不保证固定步数优化成功，也不证明实际加速。下一张参考表应按其完整可达输入重新计算并冻结，不能直接沿用旧88行。

本次未训练、未运行新模型/H、未使用CAL或后验拟合误差选阈值。Root与ep11_peer均逐源核了export_head、quantized_critic、head、critic_scores，以及原critic_fit中typed value_q24与实际reader系数的相等检查。证据源位于已固定bundle 434146d277f608f560193d239c66c2b6f1ca2114；typed export为5609 bytes/SHA256 f8a2af2bdbd4076b8436b1e68348be1b8f06533f6bfecb8e74ff28ba18072fc2。
