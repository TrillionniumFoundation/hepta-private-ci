# 稳定指数 critic、有限时域误差界与一次线性参数求解

## 1. 同一全局目标的稳定坐标

对完整折扣回报R、初始风险eta0，定义
\[
 M_\eta=\mathbb E e^{-\eta R},\quad
 U_\eta=(1-M_\eta)/\eta=\mathbb E g_\eta(R),\quad
 g_\eta(r)=-\operatorname{expm1}(-\eta r)/\eta.
\]
eta0连续延拓为g0(r)=r、U0=ER。状态包含已观察历史、预算、剩余时域与有效风险eta。
概率必须精确归一；否则(1-M)/eta与E g有质量误差/eta。本有限profile只接受原参考的1/2或1概率，不做重归一。

数值上不直接用binary64计算1-M。恢复CE采用
\[
 V_\eta=-\operatorname{log1p}(-\eta U_\eta)/\eta,\qquad V_0=U_0.
\]
固定law的U展开为ER-eta E[R²]/2+O(eta²)，而CE的一阶系数为-Var(R)/2。二者不能混淆。
若encoder、生成器、law或回报参数变化，仍需要相应的完整law与路径导数；固定law回归不提供这些梯度。

## 2. 保留联合law的精确Bellman方程

一次动作的同一原子为(p_i,r_i,D_i,C_i,s'_i)，D∈[0,1]，B'=B-C，eta'=eta D，剩余回报R=r+D R'。
指数矩塔式性质和M_child=1-eta D U_child给出
\[
 U(s,B,\eta)=\max_{a\in\mathcal A(s,B)}
 \mathbb E_a[g_\eta(r)+D e^{-\eta r}U(s',B-C,\eta D)]. \tag{1}
\]
eta0按连续延拓，终端后继U=0，交付回报计入最后r。从叶到根归纳，(1)等于完整路径E g_eta(R)。
CE是U的严格递增变换，因此最优策略相同。无额外随机化约束时，混合动作的指数矩是凸组合，有限profile中确定动作足够。

D、r、C与后继必须一起平均，不能分别代入均值。物理C不乘D。
D=0只使续值权重为0，不免除当前费用和后续完成义务。实现继续递归验证被选续策略，包括D=0分支，而非仅检查存在别的可行策略。
旧clock的完成mask保持原样。本参考仍是三节点历史树；不是任意合流图的全部历史策略枚举。

## 3. 值域、误差传播与策略损失

若剩余完整回报L_h≤R≤H_h，则
\[
 g_\eta(L_h)\le U_h\le g_\eta(H_h),\quad
 1-\eta U_h\ge e^{-\eta H_h}>0.
\]
实数区间投影不扩大绝对误差。但浮点g_eta(H)可能舍入成1/eta，必须另保证数值正裕量，第5节落实本profile的实现。

设w=D exp(-eta r)≥0，域对后状态、预算及eta D闭合，则
\[
 |T_hu-T_hv|(s)\le\max_a\mathbb E_a[w|u-v|(s',B-C,\eta D)],
 \quad G_h=\sup_{s,a}\mathbb E_a w.
\]
负即时回报可使w和G_h大于1，单位折扣且负观察回报的参考root就是例子；这里不宣称普通sup范数收缩。
若投影后实际近似函数的Bellman残差≤delta_h，E_0=0，则
\[
 E_h=\|\widehat U_h-U_h^*\|_\infty\le\delta_h+G_hE_{h-1},\quad
 E_N\le\sum_{j=1}^{N}\delta_j\prod_{k=j+1}^{N}G_k. \tag{2}
\]
delta包括目标、拟合、求积及需要计入的数值误差。有限验证点不能替代uniform delta。
对贪心pi_h∈argmax_a T_h^a Uhat_(h-1)，令L_h=||U*_h-U^pi_h||∞，有
\[
 L_h\le G_hL_{h-1}+2G_hE_{h-1}.
\]
亦可令S_0=0、S_h=delta_h+G_hS_(h-1)，分别控制近似函数与最优/贪心策略值的距离，得L_h≤2S_h。这是有限深度界。

若真实U损失为ell≥0且完整回报上界为H，则
\[
 0\le V^*-V^\pi
 \le\operatorname{log1p}(\eta e^{\eta H}\ell)/\eta
 \le e^{\eta H}\ell. \tag{3}
\]
eta0取ell。式(3)来自两个正指数矩的比，U误差不能直接称作CE误差。

## 4. 一次线性参数求解的准确范围

固定eta∈[0,2]、x=eta-1，特征phi_k=T_k(x)，k=0..8。两列头拟合原safe确定回报1/2与risky的{-1,5/2}等概率terminal动作。
64个风险节点预定为eta_j=1+cos((2j+1)pi/128)，j=0..63；标签是完整已知law的条件期望E g_eta(R)，实际标签误差独立核验。
\[
 \widehat\Theta=\arg\min_\Theta\|\Phi\Theta-Y\|_F^2,\quad
 \Phi_{ik}=T_k(\eta_i-1),\quad Y_{ia}=\mathbb E_a g_{\eta_i}(R).
\]
64个不同节点与degree8多项式保证实数设计满列秩；数值程序仍核对rank9与法方程残差。
一次np.linalg.lstsq同时求两列，无BP、优化器或自适应调参。保存全部节点、标签、系数、奇异值及训练残差，然后系数数组只读。

这只解决固定特征的线性头。Phi若依赖未知encoder/backbone参数，原问题仍非线性，不能从这个解得到LLM全部权重。
风险节点是同一law的函数采样位置，不是64个内容任务。验证风险点未参与求解，但不是独立内容泛化。

## 5. 注册投影的正裕量

仅对两种terminal law，R∈[-1,5/2]、eta≤2。e<3给
\[
 U_\eta\ge-(e^2-1)/2>-4,\quad
 M_\eta\ge e^{-5}>1/243,\quad U_\eta\le5/2.
\]
采用较宽、与验证标签无关的区间
\[
 I_\eta=[-4,\min(5/2,255/(256\eta))],\quad I_0=[-4,5/2]. \tag{4}
\]
上界用输入eta的精确二进制有理值计算并向下取到float64。
cap生效时，真实U上界与精确cap的间距至少(1/243-1/256)/2，远大于[0,5/2]内一次向下float误差，因此浮点区间仍包含真实U。
投影后精确eta*U≤255/256；该上界本身可精确表示，最近偶数乘法单调性使浮点乘积也不会越过它，所以浮点1-eta*U至少为1/256。
非有限系数或预测直接拒绝。此预定critic约束不用于修复law、预算或观测，也不能直接用于其他支持范围的多步U。

## 6. 全域拟合误差界，不用验证点冒充uniform误差

对每个terminal law，
\[
 g_\eta(r)=\sum_{k=0}^{40}\frac{(-1)^k r^{k+1}\eta^k}{(k+1)!}
 +\mathcal R_{40},\quad
 |\mathbb E\mathcal R_{40}|
 \le\frac{243\,2^{41}\mathbb E|R|^{42}}{42!}. \tag{5}
\]
这是指数Taylor余项积分后的界；eta≤2、|r|≤5/2使exp(eta|r|)<243。
概率、回报、阶乘、拟合float系数的实际二进制值都转换成Fraction。
通过(1+x)^k的二项式展开与x^m的精确Chebyshev展开，把40阶多项式精确表示为sum q_k T_k(x)。
|T_k|≤1给真实多项式头p与真实U的全域误差≤sum|q_k-c_k|+尾项。全部系数差与尾界均为精确有理数。

实际头采用前向Chebyshev递推及逐项乘加，必须另界定执行误差。令u=2^-53。
x=fl(eta-1)的绝对误差≤u，|T'_k|≤k²给最多64u的坐标影响。
在固定浮点x上，递推T_k=fl(fl(2x*T_(k-1))-T_(k-2))。
误差≤1时，乘法与减法的局部绝对误差合计≤11u：|T_hat|≤2，乘法误差≤4u，随后减法误差≤7u。
因此C_0=C_1=0、C_k=2C_(k-1)+C_(k-2)+11，C_8=3168；该值反过来保证归纳中的误差≤1。
9次系数乘法及逐项累加再贡献小于32u*sum|c_k|。源码不使用FMA或重排，系数l1范数≤2^20，排除溢出。
取
\[
 E_{\rm fp}=2^{-38}(1+\sum|c_k|)
\]
覆盖上述误差与绝对下溢项；常数1的余量远大于有限次2^-1074误差。
epsilon=sum|q-c|+尾项+E_fp作为精确有理数保存，展示用float界再向上取一格。
(4)包含真实terminal U，故投影不扩大该界。

此论证不为任意libm给统一舍入保证。expm1/log1p的实现以70位独立oracle在冻结点核对。
全域拟合界直接比较真实解析law和实际拟合系数，不依赖训练标签恰好计算正确。

## 7. 拟合策略的实际完整路径后悔值

物理mask后只按投影头选择terminal动作，再由完整路径Decimal oracle评价；不按验证目标重选参数。
每个leaf的U损失≤2epsilon，epsilon取两个头全域界的较大者。
root仅有observe，r∈{-1/8,-1/4}、D≤1、eta≤2，故E[D exp(-eta r)]<2；根U损失≤4epsilon。
完整回报上界≤5/2，由(3)得CE损失≤972epsilon，并保留实际后悔值。该界保守，不要求拟合达到事后挑选的精度。

六个联合折扣/成本profile包括相同边缘分布、不同成本相关性的两种模型。
预算3、eta1时，成本较低位于慢分支的模型可以选择该分支的risky，完整全局值严格更高。
这验证联合law不能换成边缘均值，不是新的内容泛化实验。

## 8. 冻结验证与边界

协议固定degree8、64训练点、38个未参与拟合的风险点、6个联合profile、预算3/4。
覆盖eta=0、1e-14、1e-10、1/8、1、2，完整保留456个拟合策略的路径、物理费用、估值和U/CE后悔值。
原clock.py与enumerate_paths.py逐字节复用且先核对SHA；不改已通过的源或结果。
模型调用、autograd与backbone训练均为0。这是已知有限law的数学及线性参数实验。

本切片提供稳定目标、正确风险坐标、物理完成mask和固定特征头的可解子问题。
真实多模态训练仍需可观察特征、联合轨迹样本、偏好标定、独立内容验证和实际媒体交付。
HIA可承载这些字段与预算约束；它不把线性头解自动推广成整个大模型的参数解。
