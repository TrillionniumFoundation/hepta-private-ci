# MAC 二阶界的记号

本说明明确 [THEORY_ZH.md](THEORY_ZH.md) 第 6 节式 (10) 的 Taylor 余项含义，原冻结源和实验结果保持。

令同一固定上游、理想连续参考下的期望路径成本为 $C(\tau)$，并定义

$$\mathcal R_{\mathrm{MAC}}(\tau)=C(\tau)-C(0)-\tau C'(0).$$

式 (10) 应读为

$$|\mathcal R_{\mathrm{MAC}}(\tau)|\le1600\tau^2\sum_i w_i\left(\frac{S_{1,i}^2}{64}+\frac{S_{2,i}}{16}\right).$$

这是 $|C''|$ 的全段上界经 Taylor 积分余项乘以 $\tau^2/2$ 后的结论；3200 为该路径 MAC 的增量系数。它不约束总成本 $C(\tau)$ 为 $O(\tau^2)$，也不直接约束未扣一次项的成本变化。参考系数误差、F64／归一化机器桥与整数 q+ 桥仍按原第 4–6 节另行计入；当前包没有提供它们的全段数值上界。
