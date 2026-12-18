# 旧8开发、全新8盲测的三节点 NDU 停止策略

本切片把已付费并独立核验的真实反事实接到稳定U critic。对象是原MUNI feature-flow的k0、k1、k7三个节点和真正交付的FINISH，不改变backbone。它是固定动作树上的停止/继续策略，不是同时多模态输出的完整组合解。本目录目前只有可调用源码和事前契约；尚未计算训练q、拟合参数或读取任何新8数据。

## 1. 数据单位与冻结质量偏好

一个控制单位始终是同一批8张图。对样本i的既有standardized MSE m_i与raw-target cosine c_i，唯一注册质量为

\[
q=\frac18\sum_{i=1}^8\left[\frac{1/2}{1+m_i}+\frac14(1+\operatorname{clip}(c_i,-1,1))\right]\in[0,1].
\]

alpha固定1/2。先逐图计算再批平均；不能改成批平均MSE的倒数，也不能先逐图取指数再平均。全部cosine须已定义且有限；原cosine超出[-1,1]超过2e-12则拒绝整条记录，不选择性删样本。微小舍入越界按定义裁剪，原值仍保存。

旧数据是同8内容的3个seed×2个posterior×2个context，共12个配对cohort，不是12个独立内容批。64个风险训练点也不增加内容样本量。全部旧结果属于development；本设计不是对旧8的确认性检验。

初始eta固定为{0,0.125,1,2}，根预算B为{2,4,16}。所有组合完整报告，不在新8上挑alpha、风险、费用、特征或正则参数。较长路径可能始终不合算，最终策略可能全部k0停止；这也是有效结果，不事后调参制造动态切换。

## 2. 时钟、费用与支付时点

计算时钟h以实际decoder batch NFE为单位，不是内部u、sample NFE、MAC或墙钟秒。每个CFG场含2次decoder调用。固定

\[
\kappa=\log2/32,\quad\lambda_U=1/256,\quad D(c)=e^{-\kappa c},\quad
r(c)=-\lambda_U\int_0^c e^{-\kappa v}dv=-\lambda_U(1-D(c))/\kappa.
\]

运行费用沿计算时钟持续支付；质量q只在交付完成时点c支付，故完整相对回报R(c,q)=r(c)+D(c)q。物理预算扣除仍是整数c，不乘D。效用费是预定任务偏好，不是实测美元费用或墙钟价格。

实数上D(c1+c2)=D(c1)D(c2)，r(c1+c2)=r(c1)+D(c1)r(c2)。分成continue/FINISH不会改变同一路径回报。源码用expm1计算r；直接总时长与逐段浮点计算只按注册误差界核对，不要求字节相等。每段eta'=eta D(c)，不在节点重置风险。

## 3. 真实动作、预算与horizon

| 节点 | 动作 | 新batch NFE | 完成义务 |
|---|---|---:|---|
| k0 | FINISH0 |2|在k0执行原终端Euler交付 |
| k0 | continue到k1 |2|另保留2次FINISH额度 |
| k1 | FINISH1 |2|从原k1状态真实交付 |
| k1 | continue到k7 |12|另保留2次FINISH额度 |
| k7 | FINISH7 |2|强制实际交付，无继续动作 |

完整路径成本为2、4或16。k0/k1/k7的固定剩余决策层数为3/2/1，本版不支持任意H。根B=2–3只能FINISH0；B=4–15可到k1，但随后只能FINISH1；B=16可到k7。k1余量小于14不能继续，k7至少余2。

k0的short/full两个continue头只是**同一物理advance在不同预算可行域下的续策略值**。B16只用full头作为continue候选，不让short/full竞争，更不偷偷增加第三个动作。

## 4. 全局U Bellman与配对标签

记g_eta(x)=-expm1(-eta x)/eta、g_0(x)=x。正确续值是

\[
U_k^a=E[g_\eta(r_a)+D_a e^{-\eta r_a}
 U_{k'}(S_{k'},B-c_a,\eta D_a)\mid S_k].
\]

它等于完整路径的E[g_eta(R)]。质量、后状态与选择保持在同一cohort，不能拼接边际平均。FINISH标签是g_eta(r(2)+D(2)q_k)，没有在执行前免费得到q。

先训练k1，其eta是当前有效风险，未来标签为

\[
y_{1F}(\eta)=g_\eta(R(2,q_1)),\quad
y_{1C}(\eta)=g_\eta(R(14,q_7)).
\]

源码continue项用continue12加FINISH2的稳定Bellman式，与此实数等价。不能再带root已付的2。k7只有强制交付，直接使用其真实配对结果，不为无动作选择的节点另训头。

冻结k1两头后，按每旧cohort的S1与eta D(2)形成子策略pi1；精确并列时FINISH。root三个标签是

\[
y_{0F}=g_\eta(R(2,q_0)),\quad y_{0C,s}=g_\eta(R(4,q_1)),\quad
y_{0C,f}=g_\eta(r(2)+D(2)R(n_{\pi_1},q_{\pi_1})),
\]

子路径n为2或14，交付节点为1或7。full标签使用冻结pi1选中的**真实旧反事实回报**，不把head预测分数当作回报，不预先平均q。root完整费用相应为4或16。该选择只用旧训练数据。

## 5. 固定特征与两次ridge

观测x为当前accepted state，z为同路径initial noise，c为context，均为float32(8,1,768)。不读target、FINISH输出/质量、未来prefix、seed编号或condition标签。

只取e_x=mean(x²)、e_move=mean((x-z)²)、e_c=mean(c²)，各映射z_j=e_j/(1+e_j)。mean覆盖整批6144个元素，以float64标量fsum计算。phi为[1,z_x,z_move,z_c]与[1,t,2t²-1]的张量积，t=eta-1，共12维。无新数据标准化器；这些统计不是已标定质量。

风险训练点为64个固定Chebyshev中点eta_j=1+cos(pi(2j+1)/128)。各cohort/风险点等权。先一次解k1的12×2系数，再一次解k0的12×3系数，共两次lstsq、五个头。目标为

\[
\min_W\frac1N\|\Phi W-Y\|_F^2+10^{-3}\|PW\|_F^2.
\]

P仅不惩罚常数截距，其余11项均惩罚；使用堆叠设计[Phi/sqrt(N);sqrt(lambda)P]，不显式求正规方程逆。保存两次rank、奇异值、正规方程残差、全标签/预测/残差及root标签的全部子策略选择。没有超参搜索、随机初始化、BP或backbone调用。

同一旧数据拟合子策略并选择root标签，可能乐观；不声称无偏或cross-fit。新8测试必须等参数/策略固定。

## 6. 值域与信息限制

完成路径NFE≤16且q∈[0,1]，故R∈[-1/16,1]。eta∈[0,2]下真实U在[-1/8,min(1,15/(16eta))]中，eta0上界取1。下界用g_2(-1/16)>-1/8；上界用M≥exp(-2)>1/8，比预留1/16有严格余量。向下用Fraction取整cap保留浮点M≥1/16，非有限预测拒绝。投影只防止无效指数矩，不保证质量预测。

三项统计不是充分状态。在k0，x=z使位移项恒0，context批内循环置换不改变平均能量，故本特征不能区分同seed/posterior的matched与shifted输入。这是已知限制，不能因ridge唯一解而声称识别条件law。k1状态已受context影响但仍可能混叠；旧残差不控制新内容分布外误差。

若额外建立可达状态上k1真实条件action-U误差epsilon1，以及root相对冻结pi1的误差epsilon0，则两层比较给出

\[
U^*-U^{\widehat\pi}\le2\epsilon_0+2G_2\epsilon_1,\quad G_2=D(2)e^{-\eta r(2)}.
\]

CE损失可再用R≤1、eta≤2下的指数变换界控制，保守系数为e²<8。**本实验未建立这些统计全域误差界。** 768行中的风险复制、旧训练残差、已知两law critic的Chebyshev全域界均不能替代未知新内容条件期望的保证。

## 7. 盲测信息边界

源、alpha、eta网格、费用、特征、ridge和最终系数必须在**任何新8 decoder输出的质量评分之前**冻结。生成阶段只保存原始反事实，不计算质量；冻结policy后，独立policy进程只收到context/noise与当前合法节点观察，先固定全部144条cohort×budget×eta决定和输入摘要，再开放能读新target/质量的独立评价。

未来节点只能在该策略先前选择continue后读取。FINISH输出、目标图像/特征、目标质量报告不属于policy输入。新旧内容以raw/decoded/preprocessed摘要和来源组分离；换seed或重编码旧图不能成为新内容。context本身属于合法encoder输入，尽管此任务是自重建；这不等同于跨模态指令泛化。

runtime采集ABI为每cohort一个仅context_c/initial_noise_z的NPZ，每个k0/k1/k7独立state_x与JSON。JSON保存node/u、模型/源/精度绑定、实际prefix enter/complete=0/2/14、cap16下remaining=16/14/2、reserve2、horizon3/2/1。若没有实际共享owner事务，0/1/2应叫snapshot_revision，不能冒充owner的0/2/4；快照不得重建预算authority。effective_eta由policy沿自身选择推进，不由采集文件伪造。seed/condition仅评价包持有。

## 8. 实验费用和完整评价

新8完整采集计划624 batch/4992 sample NFE，包含Euler8、Heun4及所有三节点反事实。这是实际实验成本。离线策略的2/4/16是依据实际增量账本得到的**反事实选中路径费用**，不能退款其他已执行反事实，更不能声称整个实验只花这些调用。在线节省须另行只沿policy执行真实owner路径并记实际账本；本训练切片不调用模型。

新8仍只有一个8图内容批。每posterior/context组分别对3seed完整R求经验CE，不混同图像、风险点或条件变体为独立内容。全部3预算×4风险×4条件=48个汇总单元完整报告。

常量FINISH0、固定到k1再FINISH1、固定到k7再FINISH7在成本2/4/16可行时保留为基线。逐cohort事后最佳可行回报只可作为有未来质量的上界，须标不可部署。全停k0、性能下降或无新内容优势均原样报告。

## 9. 当前完成程度

核心policy_math.py、observables.py、policy.py、fit_heads.py可直接调用。development_data.py只接受OLD_DATA.json六件固定旧文件；development_quality.py只参与旧训练标签。已作纯只读schema准入：12个cohort、24件k1/k7 NPZ、108个质量数组成员的身份/shape；未算q、未调用fit、未运行模型。完整metadata来自NPZ，不从RESULT摘要误读。

一次执行包装、拟合资源门限、独立全路径数值读者与新8decision/evaluation封存须后续独立冻结。当前源码/设计不表示拟合已发生，也不表示盲测成功。一般最优law识别、充分状态、同时多路输出管理和backbone权重学习均仍有额外工作。
