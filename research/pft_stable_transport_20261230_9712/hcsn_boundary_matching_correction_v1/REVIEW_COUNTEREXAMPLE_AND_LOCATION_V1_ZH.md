# FBSDE reconstruction稿：reset边界梯度的定点修正审阅

## 1. 具体旧段与结论

固定来源：TrillionniumFoundation/hepta-private-ci，commit 118762f1ce142d7b20e46d75e4a69f7a3bc25b55，
research/hcsn_fbsde_review_20261231/FBSDE_RECONSTRUCTION_REVIEW_ZH.md。
全文137行已读；blob 4b827abe0d571892e1878e27947e0a4bf7104432，13545 B，SHA256 d7845f6602e6eeceaecd77a7ea43b028f95039278468cb526f00fa8f7a1dfbb3。
固定commit路径返回正文也与该blob逐字核对。

须替换的是§5中第83–85行：起于“例如最小化费用、固定光滑 reset R 的局部价值匹配为”，止于“……各自的额外条件。”。相邻call/put段与其他章节无需变动。直接替换文本另存 SECTION5_RESET_REPLACEMENT_V1_ZH.md；本次没有修改原稿。

旧全梯度公式在全状态开邻域内的匹配合同下成立。但在本段first-passage/边界匹配语境下，仅写“可微”不够；需要保留guard-normal乘子，或明确全邻域/零乘子的额外前提。后一句笼统提“额外条件”不能修复前一句已经无条件使用的全梯度等式。

## 2. 自包含证明与精确成立条件

令
F(t,x)=V^-(t,x)−c(t,x)−V^+(t,R(t,x))。
假设需要的一侧C¹导数可连续取迹，或选相应C¹延拓；g的时空梯度非零。F在g=0的正则超曲面上恒0，因此dF湮灭该面每个切向量。余维1立即给
dF=ν dg。
分出时间与空间分量，即为替换段中的两式。c/R若只在边界给定，延拓的选择也会改变法向表示，不能把某个延拓的ν无理由固定为0。

边界值本身允许V^-延拓加a g：边界值不变，而法向导数增加a dg。这说明仅由匹配不能确定ν；并不是说真正解决域内PDE后的价值梯度仍可任意选择。

原空间全梯度等式精确成立 iff νn=0。在n≠0处即ν=0；时钟guard n=0是另一个退化情形。任意只沿固定时刻边界切向量的方向导数不受νn影响。若匹配在状态开邻域恒成立，则直接链式法则给全梯度式。固定外部跳时不需要额外Hamiltonian连续性条件；状态触发跳时则不能按固定时刻处理。

确定性C¹局部流、固定事件拓扑及γ≠0给事件时间微分。结合完整running/junction成本，或由域内一阶价值方程与时空边界式消去V_t，可得νγ=λ^+·v−b_c。这与已发布reset稿的μ=−ν、p=−λ及新event_pullback.py完全一致。需要的是同一事件的一侧flow/cost，而非只读取DR。矩形DR也适用，无须逆reset。

## 3. 真正价值函数的具体反例

取一个没有控制选择的有限时域确定性系统：

- pre模式 qdot=1，post模式 qdot=2；
- guard q=1，仅一次强制切换；R(q)=q；
- running与junction成本均0，终端成本Psi(q)=q。

在固定t<T、q<1且t+1−q<T的同一稳定事件分支，首次事件时刻为t+1−q，故
\[
V^-(t,q)=2(T-t)-1+2q,\qquad
V^+(t,q)=q+2(T-t).
\]
两者在q=1严格value matching，而且都是光滑函数；但
\[
\partial_q V^-=2,\qquad R_q\,\partial_qV^+=1.
\]
这已反驳“边界匹配可微⇒无normal项的全梯度式”，不需要随机噪声或不光滑值函数。实际上F=q−1=g，所以ν=1；γ=1、v=1、b_c=0，完整事件式准确给S=2和λ^-=2。正号Hamiltonian两侧均为2，也与事件时钟闭合一致。

## 4. 扩散边界为何不能使用同一pathwise步骤

对给定强Markov/可积成本/即时强制reset并有合法边界迹的扩散，value matching仍是边界合同。法向扩散项nᵀσ dW不具有普通时间导数，因此ODE隐函数步骤δτ=−nᵀz/γ不能凭γ非零直接迁移。仅有边界值也不产生normal smooth fit。

若再有C^{1,2}经典值函数，域内方程还含(1/2)σσᵀ:D²V。即使选择γ非零的点，所得到的法向闭合会含两侧二阶项；它不是确定性saltation或完整随机最大值原理。已有发布reset稿§7.2的有限时域扩散反例已展示漏掉该项会把法向伴随量算成两倍；本修补不重跑或重做该实例。

## 5. 必要的一手核验与范围

1. Pakniyat–Caines, MCSS 2024，作者托管刊出稿：
https://pakniyat.github.io/Publications/Pakniyat-MCSS2024.pdf
本次只核Theorem 2陈述、Hamiltonian约定及(19)–(22)，并读取刊页29的原PDF截图确认法向乘子和时间/reset/cost符号。没有声称重审50页全文或全部适定性证明。原文的正号Hamiltonian边界形式与本文一致；本报告的切向证明和反例是自包含推导。

2. Bect–Baili–Fleury, arXiv:math/0504583v1：
https://arxiv.org/html/math/0504583v1
本次核§2的首达reset模型、生命周期/no-Zeno限定、Proposition 3的随机链式与generator式(9)–(13)。其模型使用Stratonovich记法，本文显示的Itô公式已明确保留二阶项。没有把该文forward-density结果冒称为本修补的全梯度/value验证定理，也未审完整forward定理。

对照来源还包括已发布reset理论blob2b88c52b…、θ补充98acf528…，以及刚完成静态审阅的event核c957840b…。不依赖任何旧实验通过状态。此修正只关闭一个边界推导的具体前提缺口，不推出一般FBSDE适定性、全局最优或历史权重可识别。

状态：0代码import/执行、0数组/模型/solver/资格/云/HIA、0离线executor探测、0旧UNKNOWN操作、0commit/ref修改。只有固定Git/primary文本读取、纯推导、身份元数据与未引用Git交付。
