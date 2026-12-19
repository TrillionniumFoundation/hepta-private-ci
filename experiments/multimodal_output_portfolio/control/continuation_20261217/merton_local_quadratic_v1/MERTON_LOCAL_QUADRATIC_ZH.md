# 从资源时钟到 Merton 形式：何时得到真正的内点输出组合

本页补充已发表的NDU状态/时钟推导。研究对象是生成过程的资源与增量控制，输入固定编码c保留在状态；w不表示把最终UTF8、PNG、WAV、AVI字节线性混合。当前H2单步训练未切换到本页控制器。

## 1. HJB中的组合选择位置

设足够的Markov状态s包含c、各生成器状态、共同输出历史、预算、时间及需要的belief。令
dS=b(t,S,w)dt+Sigma(t,S,w)dW，终端G，递归效用driver
g=r(t,S,w)−beta V−eta|Z|²/2，eta>0。在足够光滑及动态规划成立条件下，

\[
0=V_t+\sup_w\{b^\top\nabla V+\tfrac12\operatorname{tr}(\Sigma\Sigma^\top D^2V)
+r-\beta V-\tfrac\eta2\|\Sigma^\top\nabla V\|^2\}.
\]

存在唯一受控SDE/BSDE解、可测选择、边界/停止和动态规划条件必须另外满足。公式只定位组合问题，不自动证明整个神经系统最优。

若每路只改变内部时间d tau_i=u_i dt，独立噪声的振幅为sqrt(u_i)，drift为u_i，且奖励/费用对u线性，则Hamiltonian对u线性。simplex上存在顶点最优，不能从Merton类比推断严格内点分散。

## 2. 两类能产生凹二次组合子问题的真实机制

第一类是并行增量控制：
b=b_0+B w，Sigma(w)=sum_i w_i Sigma_i，r=r_0+c^T w−(lambda/2)||w||²。
这里各Sigma_i的列对应同一个Brownian维度，允许共同创新及交叉协方差。把独立时间变换的sqrt(u)直接改成w会改变模型，必须由实际生成过程支持。

第二类保留独立时间控制，但采用经过定义/测量的严格凸拥塞或资源成本。此时二次项来自成本，不是由未存在的金融财富模型推出来。

固定(t,s,V,p=grad V,H=D²V)，第一类Hamiltonian中依w项为

\[
\mu^\top w-\tfrac12 w^\top Q w,\qquad
\mu=B^\top p+c,
\]
\[
Q_{ij}=\eta(\Sigma_i^\top p)^\top(\Sigma_j^\top p)
-\operatorname{tr}(\Sigma_i\Sigma_j^\top H)+\lambda\,1_{\{i=j\}}.
\]

H对称使Q对称。若H负半定，则对任何z，
z^TQz=eta||sum_i z_i Sigma_i^T p||²
−tr[(sum_i z_i Sigma_i)(sum_j z_j Sigma_j)^T H]+lambda||z||²>=lambda||z||²。
lambda>0充分保证严格正定；一般神经critic的H未必负半定，因此不能默认该条件。添加lambda I属于改变目标，需显式声明，不能用数值抖动掩盖原问题非凹。

## 3. 四模态的精确活动集解

考虑w>=0、1^T w<=1，未用份额为闲置容量；Q正定。真正STOP须另设停止障碍或离散停止动作，不能把w=0自动当终止。对非空活动集A，驻点形式为

\[
w_A=Q_{AA}^{-1}(\mu_A-\nu\mathbf1),\quad w_{A^c}=0.
\]

先考虑不紧预算nu=0；需要w_A>0、sum w_A<=1，且inactive j满足mu_j−Q_{jA}w_A<=0。
紧预算时

\[
\nu=\frac{\mathbf1^\top Q_{AA}^{-1}\mu_A-1}
{\mathbf1^\top Q_{AA}^{-1}\mathbf1},
\]

并核nu>=0、w_A>0、sum w_A=1、每个inactive mu_j−Q_{jA}w_A<=nu。A为空时w=0的条件是mu_j<=0。四模态仅15个非空活动集，每个最多检查不紧/紧两类；重复零权候选按明确规则合并。

这些KKT条件充分且解唯一：对任意可行v，目标差
f(v)−f(w*)=(mu−Qw*)^T(v−w*)−(v−w*)^TQ(v−w*)/2。
由互补条件与预算不等式第一项<=0；正定性使不同v第二项严格负。此证明使用原Q，不借近似求逆的数值残差当精确条件。有限精度实现需有向误差界或重新核对应候选的实际目标/约束。

## 4. 可手算的非退化例子

Q=I_4，mu=(3/4,1/2,1/4,1/8)。活动集前三路、nu=1/6给
w=(7/12,1/3,1/12,0)，总和1，第四路1/8<=1/6。
mu^T w=5/8，||w||²=11/24，最优目标为19/48。
全投第一路目标为1/4，四路无成本线性目标才会选择第一路顶点。
这是给定凹QP的精确代数例子，没有执行生成器或测得多模态质量收益。

另取Q=I_4、mu=(1/4,1/8,0,−1/8)，解w=(1/4,1/8,0,0)，预算只用3/8，nu=0，目标5/128。强制sum w=1会改变这个允许闲置容量的问题。上述份额约束是即时容量，有限总预算还须由状态中的预算动力学约束。

## 5. 接入Hepta的具体边界

需要先从真实输出轨迹估计局部B/Sigma、资源成本和critic的p/H，再判断Q的凹性；错误的协方差与费用会给错误配置。四维组合不要求显式存整个状态H，可用Sigma列方向的Hessian-vector product形成所需二次型，但这仍是额外张量计算。

给定近似critic的精确四维QP最优，只是该局部近似Hamiltonian的最优，不能称为真实V或共享权重的全局最优。非线性g、跳跃文本、reset及可停止预算需对应的扩展HJB/Bellman，而非把二次QP固定套在所有状态。该simplex QP未包含32个实际质量底线；后继若作为候选生成器，仍须原完整law的底线/CE验收，或另行证明把质量承诺状态和约束接入动态规划。

HIA已有本轮bounded Q32 U/Z有限工作负载符合性。后继可为四维组合实现有界矩阵/活动集/KKT误差检查与资源所有权，并明确输出的适用域和残差；当前尚无此实际QP kernel，也无完整F32/GPU训练闭环。学习B、Sigma、critic和生成器参数仍须独立训练/权重编辑与真实law验收。

本页推导解释“类似Merton”何时成为数学上明确的优化子问题，何时仅是资源调度类比。下一项可运行研究是公开解析四维QP与独立整数/有理KKT回归，然后才接入真实生成轨迹。

## 一手背景

Merton (1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory 3(4):373–413, https://www.sfu.ca/~kkasa/Merton_71.pdf 。
Duffie and Epstein (1992), Stochastic Differential Utility, Econometrica 60(2):353–394, https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf 。
上文Q矩阵、活动集例子及Hepta适用边界在本页直接推导，未宣称文献给出了多模态神经模型的全局最优解。
