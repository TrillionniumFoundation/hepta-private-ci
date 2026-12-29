# 有限状态全局 NDU 控制与数值接口

承接 THEORY_ZH.md 的隐式算子，设有限状态集 \(S\)、非空有限合法动作集 \(A(s)\)、冻结后继分布 \(p_{saj}\) 和效用率 \(r(s,a)\in[-R,0]\)。预算、已完成输出和可观测历史若影响合法动作或转移，必须进入状态定义。固定参数满足 \(\rho>\lambda\ge0,\beta M\le1\) 及 \((\rho-\lambda)M>R+\beta M^2/(8\Delta)\)。

## 1. 固定点与策略取得

令 \(H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u\)，\(m_{sa}=\sum_jp_{saj}v_j\)，\(q_{sa}=\sum_jp_{saj}(v_j-m_{sa})^2\)，并定义
\[
B_{sa}(v)=H^{-1}\!\left(m_{sa}-\beta\Delta(\sqrt{1+q_{sa}/\Delta}-1)+\Delta r(s,a)\right).
\]
标量证明给出 \(B_{sa}\) 在 \([-M,0]^S\) 上的不变域、单调性及共同收缩常数 \(C=[1+\Delta(\rho-\lambda)]^{-1}<1\)。Rust 次数总和最多 \(10^9\)，故可表示正概率至少 \(10^{-9}\)；数学单调性证明无需这个概率下界。

定义 \(Tv(s)=\max_aB_{sa}(v)\) 和 \(T_\pi v(s)=B_{s,\pi(s)}(v)\)。逐状态有限最大值保留单调性、不变域及共同的上确界范数收缩性；这里不要求最大值算子凹。Banach 定理给出唯一 \(V^*=TV^*\) 和各 \(V^\pi=T_\pi V^\pi\)。在 \(V^*\) 处逐状态选择最大动作，得到一个 \(\pi^*\)，满足 \(T_{\pi^*}V^*=V^*\)，故 \(V^{\pi^*}=V^*\)。对任意 \(\pi\)，\(T_\pi V^*\le V^*\)；单调迭代并取极限给出 \(V^\pi\le V^*\)。因此
\[
V^*(s)=\max_{\pi\in\prod_jA(j)}V^\pi(s).
\]
这说明一个确定性 Markov 策略同时在全部状态最优，也支持独立资格实验枚举全部16个策略、解各自四个耦合方程后逐状态取最大值。从 \(v_0=0\) 开始的精确 Bellman 迭代逐坐标递减至 \(V^*\)。有限资源任务须显式加入预算状态和终止状态。

## 2. 残差必须对应返回值和返回策略

设 \(\delta=\|Tv-v\|_\infty\)，并在同一 \(v\) 处取贪心 \(\pi_v\)，则 \(T_{\pi_v}v=Tv\)。收缩性给出两个界
\[
\|V^*-v\|_\infty,\ \|V^{\pi_v}-v\|_\infty\le\delta/(1-C).
\]
再利用贪心等式和两次收缩，
\[
\|V^*-V^{\pi_v}\|_\infty
\le C\|V^*-v\|_\infty+C\|v-V^{\pi_v}\|_\infty
\le2C\delta/(1-C).
\]
因此 Rust 返回被评估的 \(v_k\)、\(Tv_k\)、在 \(v_k\) 处选择的动作及对应残差。sweep 上限与观测容差达标分别记录。不能返回新迭代向量却将旧策略、旧残差当作在新向量处测得。

若全部数值动作 backup 有统一完整误差界 \(\varepsilon\)，数值最大值映射为 \(\widehat T\)，数值贪心策略为 \(\widehat\pi\)，且 \(\widehat\delta=\|\widehat Tv-v\|_\infty\)，则
\[
\|V^*-v\|_\infty\le(\widehat\delta+\varepsilon)/(1-C),\qquad
\|V^*-V^{\widehat\pi}\|_\infty\le2(C\widehat\delta+\varepsilon)/(1-C).
\]
两类精确固定点残差均不超过 \(\widehat\delta+\varepsilon\)，精确动作选择差至多 \(2\varepsilon\)，合并即得第二式。当前 F64 求根残差未覆盖概率归一化、均值、方差、超越函数与动作比较的全部误差，因此 numerical_error_bound=None；ideal_* 字段只计算条件精确算术表达式。

## 3. 多模态接合条件

编码器压缩可接此前 abstraction 逐阶段误差界，动作取整可接 budget rounding 界，但它们必须使用相同效用、状态和可行策略定义。真实成本计入约束或效用率一次，真实执行结果被观测后更新状态。固定有限模型的策略最优性与神经网络参数空间的全局优化分别需要论证。

本版本使用非正效用率及 \([-M,0]\) 域。因为 \(H\) 含 \(\log\cosh u\)，任意平移正效用通常会改变递归目标，不能无证明地套用原参数。学习后继分布、训练编码器和解码器、评价实际输出质量仍需独立数据。
