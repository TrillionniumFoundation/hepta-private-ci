# 条件 NDU 算子与动态生成控制 V1

SOURCE_ONLY：新增推导，无新科学运行。四臂终端训练与此处的多阶段条件控制分别评价。

状态 \(x=(c,z_1,\ldots,z_m,y_{\le t},b,\ell)\) 包含持久上下文、快态、可观测输出、剩余资源和提交版本。若不足以确定未来条件分布，必须加入信念状态；encoder不自动保证状态充分。动作 \(a\in A(x)\) 的真实条件转移核为 \(K_\delta^a\)，效用率为 \(r(x,a)\)。各内点的可行动作集非空，r在状态及动作上一致有界；没有可行动作的资源边界按明确的终值或停止值赋值。条件核为概率核。本文有限状态/有限动作实现中的后退及策略均可测；推广至一般状态/动作空间时，另需核实sup与策略选择的可测性。固定 \(\rho>\lambda\ge0,\beta\ge0,\delta>0\)。对下一阶段函数 \(v\)，定义
\[
\mu=K_\delta^av,\quad q=K_\delta^a(v^2)-\mu^2,\quad
F_\delta^a(v)=\mu-\beta\delta(\sqrt{1+q/\delta}-1)+\delta r,
\]
\[
h_\delta(u)=(1+\rho\delta)u+\lambda\delta\log\cosh u,\quad
T_\delta^av=h_\delta^{-1}(F_\delta^a(v)),\quad
B_\delta v=\sup_{a\in A(x)}T_\delta^av.
\]
允许停止时取 \(\max\{G,B_\delta v\}\)。终端条件、预算耗尽和reset边界另行定义。核须包括实际成功、失败与费用；独立任务的终端样本分布不能替代状态转移核。策略只用当时可见信息。

## 命题1：单调性和收缩

假设 \(v,w\in[-M,0]\)、\(\beta M\le1\)，核及动作集不依赖待求值向量的数值。则 \(T_\delta^a\) 单调，且
\[
\|T_\delta^av-T_\delta^aw\|_\infty
\le c_\delta\|v-w\|_\infty,\qquad
c_\delta=[1+\delta(\rho-\lambda)]^{-1}<1.
\]
同一动作集的sup及固定停止项保持该界。

证明：有限核 \(p_i\) 下
\[
\alpha_i=\frac{\partial T_\delta^a}{\partial v_i}
=\frac{p_i[1-\beta(v_i-\mu)/\sqrt{1+q/\delta}]}{D},\quad
D=1+\rho\delta+\lambda\delta\tanh(T_\delta^a).
\]
区间宽度不超过M，故 \(\alpha_i\ge0\)，且 \(\sum_i\alpha_i=1/D\le c_\delta\)。沿连接v和w的线段积分即可。一般核用有界方向导数和积分得到相同结论。再用sup的差不超过逐动作最大差；固定停止值对两候选相同。归一化后的偏导权重是风险调整权重，不能冒称原物理概率。

## 命题2：稳定区间

在命题1的假设下，若 \(r\in[-R,0]\) 且 \(R\le\rho M-\lambda\log\cosh M\)，则 \([-M,0]\) 对上述算子不变；较易检查的充分条件为 \(R\le(\rho-\lambda)M\)。停止值也需位于此区间。

证明：单调性给出 \(-M-\delta R\le F_\delta^a(v)\le0\)。下界不小于 \(h_\delta(-M)\)，上界为 \(h_\delta(0)\)。严格递增的逆映射保持区间。任务尺度与成本必须验证此条件，不能对任意未标定奖励直接套用。

## 命题3：有限步后退误差

固定N步问题，各阶段精确值及近似值均在上述稳定区间内，终端误差不超过 \(e_N\)，第k层近似算子的统一误差不超过 \(\varepsilon_k\)。必要时可用到该区间的非扩张裁剪，并把裁剪纳入近似算子。由命题1和三角不等式，
\[
e_k\le c_\delta e_{k+1}+\varepsilon_k,\quad
e_0\le c_\delta^Ne_N+\sum_{k=0}^{N-1}c_\delta^k\varepsilon_k.
\]
若各层误差≤ε，累计项≤\(\varepsilon(1-c_\delta^N)/(1-c_\delta)\)。这要求真正的统一算子误差界；训练loss、少量路径成功或浮点residual不能提供该界。条件核、近似函数、动作搜索、求根与资源模型的误差分别进入。

有限动作集的sup可取得；紧动作集还需相应连续性。共享神经参数的actor仅覆盖适应策略的一个子集，逐状态Bellman最优不能自动等同于全网络参数全局最优。输出抽签与同时输出组合也是不同对象，后者需要共同条件样本和联合协方差。

递归效用及其Markov条件下的HJB表征具有既有基础：Duffie–Epstein（1992），*Stochastic Differential Utility*, Econometrica 60(2),353–394，[作者公开论文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本文三个命题针对项目平方根方差/log-cosh算子直接推导。当前有限law、持久化、固定模型梯度结果不替代状态充分性、条件核与多阶段学习的实际验证。
