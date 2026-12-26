# 无显式 Hessian 的受保护 logits 更新

保持父模块同一固定特征、同一概率不确定集合、同一ridge目标、同一保护子空间与同一primal/dual gap。只替换内层Newton线性系统的求解方式，并将声明profile扩展到最多512个支持样本、32768个保留系数。

## Hessian-vector 与预条件

记保留特征为 $S$、系数方向为 $V$、当前概率为 $q$，则

$$\mathcal H[V]=\lambda V+S^\top\{q\odot[SV-\langle q,SV\rangle_{\rm class}]\}.$$

这与显式 $\lambda I+\sum_i(s_i s_i^\top)\otimes(\operatorname{diag}q_i-q_iq_i^\top)$ 逐项相同。由于概率协方差半正定，$\langle V,\mathcal H[V]\rangle\ge\lambda\|V\|^2$。对角预条件

$$M_{rc}=\lambda+\sum_i S_{ir}^2q_{ic}(1-q_{ic})\ge\lambda$$

严格正。PCG计算 $\mathcal H[d]=-g$，不物化 $(rC)\times(rC)$ 矩阵；主要乘法临时量为 $N\times C$，求解向量为 $r\times C$。保护null空间和SVD仍有独立内存成本，不能将整个实现称为只需线性内存的无因子算法。

## 真残差与下降

目标相对残差采用 $\eta=\min(0.1,\sqrt{\|g\|_2})$。PCG每8步、候选收敛时及最后一步，重新计算真实残差 $-g-\mathcal H[d]$，据此报告收敛。迭代预算耗尽不是求解成功；每次乘法的尝试/完成数与失败耗时被保留。

真实数精确PCG从零开始时，$d$ 位于Krylov子空间且残差与该子空间正交，故 $g^\top d=-d^\top\mathcal H[d]<0$。有限精度下实现显式检查 $g^\top d<0$；若不满足，改用 $-M^{-1}g$，其下降性由 $M\succ0$ 保证，并记录fallback。再用父模块同一稳定损失差与Armijo条件控制步长。

非零且下降的方向对光滑目标保证足够小的Armijo步存在。有限回溯/PCG/外层预算不提供无条件完成保证，实际失败会返回原因。经典局部inexact Newton速率还依赖Hessian正定/局部光滑、真残差forcing等条件；本实现的最终验收仍为完整稳健问题的primal/dual gap，不用PCG收敛替代整个编辑收敛。

## 验证与规模解释

先在父模块相同8个小问题上比较完整dense与MF解，另以显式Hessian核查24个Hessian-vector乘积，以独立线性解核查PCG。真正SHD规模实验按独立进程测量完整进程peak RSS及构造、求解、评估时间，避免前一个dense运行的内存高水位污染后一个MF读数。

100个支持样本、20类别、满支持秩时，dense Hessian本体有400万个FP64元素，约32MB；400个支持样本时有6400万个元素，约512MB，还未计分解副本。MF避免这些矩阵，但并不预先保证更短墙钟。20-shot数据需重新定义并冻结嵌套支持/查询划分，其结果不能冒充原27组历史注册结果。
