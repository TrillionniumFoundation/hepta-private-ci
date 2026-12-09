# 当前 proper 目标的媒体控制变量：首阶证明与边界

固定公开输入 x、生成器参数 θ 以及不依赖 θ 的完整条件目标律 Q。每个学生路径相互独立，
共享同一 θ。路径中的离散 Hepta 事件采用正确事件 score；存活态由原条件输运重参数化。
终端三路媒体先生成 Z_i=μ_i+σε_i，再作 sigmoid/tanh 和原 codec 量化。两类文字的完整
条件概率已经在目标/text RB 中显式积分。以下结论对理想连续创新、可交换微分与期望、
有限所需矩及当前合格区域中的光滑输运成立；它不声称有限 PRNG 或舍入程序严格无偏。

设 n=4，核的文字条件期望为 K_ij、目标核期望为 A_i=E_Q[K(Y_i,T)]。原经验风险是

    R = 2/[n(n−1)] Σ_{i<j} K_ij − 2/n Σ_i A_i + E_QQ K(T,T').

粒子 i 的路径 score 系数为

    c_i = 2/[n(n−1)] Σ_{j≠i} K_ij − 2/n A_i.

它含所有涉及 i 的配对项，因此两个学生端点的参数导数均保留。原代码中的完整
target/text RB 梯度是文字/条件输运的直接导数，加 Σ c_i(S_Hi+S_Zi)。这里 S_Zi
是 **raw Gaussian** 的 score，不能更换为量化 cell 的 score 后沿用下面的式子。

## 1. 为什么减去依赖自己样本的 proxy 仍然合法

用同一 raw Gaussian 的量化前有界媒体定义平滑核，得到 R̃、c̃_i。记 D_fixed R̃ 为
把 raw Gaussian 值固定但保留文字概率等显式 θ 路径时的导数；D_transport R̃ 为同一
raw Gaussian 使用 Z_i=μ_i+σε_i 的路径导数。条件于完整核心结果、所有其他粒子以及
外部目标，Gaussian 积分分部给出

    E[D_transport R̃ − D_fixed R̃] = E[Σ_i c̃_i S_Zi].

若两条学生共用 θ，上式对两个端点分别求导再相加，仍然成立。平滑 proxy 随文字概率
显式改变的导数出现在两边的 D_fixed 与 D_transport 中并抵消，不能多加或漏加。
所以用 (c_i−c̃_i)S_Zi 替换 c_iS_Zi 的同时，加回
D_transport R̃−D_fixed R̃，得到与原梯度相同期望。**仅减 c̃_iS_Zi 会有偏。**
proxy 不改变量化输出、实际媒体、canonical kernel、外部目标 law 或报告的风险值。

## 2. 为什么核心基线可以减

令 b_{−i} 仅由其余 n−1 条完整独立路径与固定 Q 构成：

    b_{−i} = (2/n) [2/((n−1)(n−2)) Σ_{j<k;j,k≠i} K̃_jk
                     − (1/(n−1)) Σ_{j≠i} Ã_j].

条件于 x、θ、其余路径，它不依赖第 i 条的创新。核心完整条件事件 score 满足
E[S_Hi | x,θ]=0，因此 E[b_{−i}S_Hi]=0。代码在乘 score 前 detach 基线，避免把
基线关于共享 θ 的路径导数误加进目标。它估计原 influence 的平均水平，不要求等于
方差最优基线，不保证每个参数方向的方差都降低。

## 3. 实际首阶估计器

    G_CV = D(R_quant − R̃_fixed + R̃_transport)
           + Σ_i (c_quant_i − b_{−i}) S_Hi
           + Σ_i (c_quant_i − c̃_i) S_Zi.

它与原目标/text RB 的 G_raw 期望相同，条件与边界如前。实现从原 form.objective
增加首阶 correction，再使用 correction−correction.detach 保持原风险逐位一致。
代码中的 `latent + (mean − mean.detach())` 在前向恰为已经实际采到的 latent，导数
等于均值导数；它不会新增 Gaussian 抽样，也不会重新选择一条更好的交付。

## 4. 数值程序与证明不同

核/softmax 的有限浮点输出不总是精确归一化。proxy 保留两个文字头的原总质量及
两个配对端点，使用 literal polynomial；不能在一处将总质量偷偷替换为 1。原有限
canonical form 是唯一报告的风险。新增 correction 使用标准 float64 和 autograd，
不声称它是所有舍入程序的精确条件平均。样本资格用相同 raw 路径比较两个梯度，
合成组件另外检验 literal polynomial、有限差分、Gaussian 平滑积分恒等式和四粒子
留一基线的零均值。三者共同提供代码与数学证据，但不证明未来训练或泛化一定改善。

## 5. 实验必须回答的具体问题

固定 hepta-17-32、三个预定公开输入和每个输入 16 个独立创新重复，各重复只有四条
物理生成路径。原梯度和 CV 共享这些路径与外部目标 law，不做优化、裁剪或挑种子。
对全部 55 个参数块及整个生成器分别计算样本 covariance trace、梯度均值和配对
差异。若方差增加或出现数值失败，原结果仍然保留。该资格之后才有理由另立训练
研究；当前形式不含新的正式 TEST 或训练端点效果结论。
