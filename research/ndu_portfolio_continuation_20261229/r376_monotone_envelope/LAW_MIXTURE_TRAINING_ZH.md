# NDU 名义分布梯度、任务混合与输出暴露

状态：证明与接口设计；没有执行新模型、训练、provider 或目标替换。基于同目录 MONOTONE_ENVELOPE_ZH.md 的 M1–M17，以下始终固定偏好参数 beta、delta，且显式区分真实名义分布 p、风险评价概率 q 与输出暴露 alpha。

## 1. 名义分布变化时的完整一阶式

先取 p_i>0、sum p_i=1、beta>0。将单调扩展写成
\[
 \bar F(Y,p)=\min_{q\ge0,\ \sum q=1}
 \left\{q^\top Y+
 \beta\delta\left[1-\sqrt{1-\frac{S(q,p)}{\beta^2\delta}}\right]\right\},
 \quad S(q,p)=\sum_iq_i^2/p_i-1\le\beta^2\delta.
\]
最优 q 唯一，且 S 严格小于球半径。记
\[
 w_i=q_i/p_i,\qquad
 s=\beta\sqrt{1-S/(\beta^2\delta)}>0.
\]
惩罚对 S 的导数为 1/(2s)。在概率单纯形的切向 sum dp_i=0 上，固定 q 有
\[
 d_pS=-\sum_iw_i^2\,dp_i.
\]
局部最优点保持在范数球内；可在固定概率 simplex 上使用唯一最优解的包络导数。故
\[
 d\bar F=\sum_iq_i\,dY_i+\sum_it_i\,dp_i,\qquad
 t_i=-\frac{w_i^2}{2s}. \tag{P1}
\]
t 允许加任意共同常数，因为 sum dp=0。相同结论可从带归一乘子的 KKT 导出，得到等价的 (1-w_i^2)/(2s)。

beta=0 必须另走期望分支：q=p、t=Y。不能把 s=0 代入 P1。p_i=0 处也不计算 q_i/p_i 或直接沿用正概率导数；需要支持集变化的单侧分析。

在活动前缀 I 上，设 M6 中的 P、mu、h=s^2，则
\[
 w_i=1/P+(\mu-Y_i)\sqrt h,\quad
 t_i=(Y_i-\mu)/P-
 \frac{(\mu-Y_i)^2+1/(P^2h)}2\sqrt h,\quad i\in I;
 \qquad t_i=0,\ i\notin I. \tag{P2}
\]
q、值和 t 均能用同一二次根表示；未加入第二个独立风险根。活动集合切换的取值由唯一解连续性处理，不能假设该点具有经典二阶 Hessian。

对于参数 theta 同时改变 p 与 Y 的有限模型，
\[
 \nabla_\theta\bar F
 =\sum_iq_i\nabla_\theta Y_i+\sum_it_i\nabla_\theta p_i.
\]
若 p_i>0，也可把第二项写作 E_p[t_i grad log p_i]。若模型采用固定外生噪声的重参数化，使名义 p 真正固定而 Y 随参数变化，则使用相应路径导数；不能重复计同一次分布变化，也不能把所有模型都误写成必须使用 score-function 的情形。

若共同外层方程为 H(U)=barF-C_det+delta r，固定 H 参数时
\[
 \nabla_\theta U=
 \frac{\sum q_i\nabla_\theta Y_i+\sum t_i\nabla_\theta p_i
       -\nabla_\theta C_{\rm det}+\delta\nabla_\theta r}{H'(U)}. \tag{P3}
\]
随机费用已并入 Y 时不再扣第二次。参数改变 H、时标或可行域时，P3还需相应项；这不是缺省全参数训练公式。

P1–P3是固定有限模型的微分结论，不提供总体law识别、无偏Monte Carlo估计或跨first-passage/reset边界的梯度。当前128叶训练固定p，不能据此声称已实现参数化生成law的全部credit。

## 2. 随机选择模态不同于同情景输出组合

固定同一有限收益向量 Y。作为概率 p 的函数，
\[
 v(p)=\sum p_iY_i^2-(\sum p_iY_i)^2
\]
是凹函数，sqrt(1+v/delta)也是凹函数。因此原 F(Y,p) 对 p 凸。M10 对每个 p 成立，且可行的 X<=Y 与 p 无关，所以
\[
 \bar F(Y,p)=\sup_{X\le Y}F(X,p)
\]
同样对 p 凸。零概率坐标按剔除支持集定义，结论也成立。

若动作 a 只是选择一个给定的名义law p^a，并在同一收益空间上以概率 lambda_a 随机选一个动作，则
\[
 \bar F(Y,\sum_a\lambda_a p^a)
 \le\sum_a\lambda_a\bar F(Y,p^a)
 \le\max_a\bar F(Y,p^a). \tag{P4}
\]
共同递增 H 的逆保持最后的最大值排序；这里不声称 H逆复合后的函数对p仍凸。动作相关费用需已进入相同联合结果空间；若并行生成有额外共同成本或互补收益，不能把它简化成这里的随机选一项。

P4说明：在没有最低服务、覆盖或其他约束时，单纯优化“随机输出哪种模态”的概率并不会自动产生金融式分散化收益，可能只选择最容易获高效用的一种模态。

真正的同情景输出暴露问题则是固定联合场景 s、固定联合分布 p_s，
\[
 Y_s(\alpha)=\sum_m\alpha_m X_{sm}-C_s(\alpha).
\]
同一情景内的各模态收益、费用与共同语义约束共同决定组合价值。若 C 是确定的凸费用，利用现金平移得到 M13 的凹最大化范围；随机凸费用在每个情景中也是凹的负项，结合坐标单调与凹性可得值目标凹，但梯度Lipschitz常数须重新计完整Jacobian/Hessian。

alpha 若改变decoder、生成law、token长度、停止时间或模型拓扑，Y(alpha)通常不再是固定矩阵的仿射映射；M13不能据符号相同直接推广。分布相关性必须来自同一任务/语义事件的证据或明确的不确定集合，不能把互不相关的image与speech样本按行拼接后声称恢复了真实联合law。

本次实际128叶实验固定image/speech任务概率各1/2，是混合任务的训练读数。它验证了这份读数下的执行和门；它尚不是同时生成多个模态的最优output portfolio。

## 3. 严格单调的可选固定偏好

若应用要求每个正概率情景改善都严格提高价值，可另定义 q_i>=epsilon p_i，0<=epsilon<1，其余惩罚与球约束保持不变。作 q=epsilon p+(1-epsilon)q'，直接代入得到
\[
 \bar F_{\epsilon,\beta,\delta}(Y,p)
 =\epsilon E_pY+
 (1-\epsilon)\bar F_{0,\beta/(1-\epsilon),\delta}(Y,p). \tag{P5}
\]
于是 grad_Y barF_epsilon>=epsilon p，任意Delta>=0满足
\[
 \bar F_\epsilon(Y+\Delta,p)-\bar F_\epsilon(Y,p)
 \ge\epsilon E_p\Delta.
\]
真正的严格改善要求epsilon>0，并且至少一个正名义概率坐标严格改善。q>=epsilon p只相对保护当前p；它不能阻止decoder把某情景的名义概率改成0。

epsilon=1单独定义为期望。beta=0也为期望。对有限正p，固定epsilon下的加权梯度Lipschitz界仍为beta；由M11和P5直接得到。

与原F相等，当且仅当原唯一自由风险权重满足q_free>=epsilon p；否则偏好已改变。epsilon不是事后为改善结果调出的补丁，必须作为新固定版本的参数预先声明。它也不能替代各模态/条件层质量约束：整体效用上升仍可伴随某些质量下降。

本文件没有将P5加入已运行的R376训练或当前参考求解器的冻结范围。
