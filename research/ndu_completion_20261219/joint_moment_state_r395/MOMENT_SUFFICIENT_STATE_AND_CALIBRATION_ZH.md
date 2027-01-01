# 联合矩充分状态：把随机折扣与费用接到 NDU 控制

状态：证明与接口草案；未运行新候选、模型或数值资格。固定对照为 main@57c7b86a93a38bf70923f0cdc548aec957c2a6b6。

## 1. 已有实现与本轮增量

已全文读取的 moment_ndu.rs（c51ff48aa0def707e826a12936906587c948046b）从 count/value 求均值与方差；stationary_ndu.rs（79597f413d84cbeb328a6dd00862ffc5ac525a5b）转移只有 count/next_state，确定 reward rate 在风险之外乘 δ。原 outward enclosure、stationary residual/gap、保守策略改进继续复用。十份源码的窄查重报告及全文保存在 blob 1a7b89831b1235e3d4bb459a7f4b3bd8269cddba；该范围不是全仓理论的穷尽不存在证明。

这里3d+2是一组充分坐标，不是所有特殊profile的最小独立维数。

增量是联合 \((Z,\gamma,c)\) 的 \(3d+2\) 矩接口、两个固定风险偏好下的系数识别、矩误差到控制误差的桥，以及随机费用下 payoff 域与逆根域分开的充分稳定条件。

## 2. 固定联合 law 的精确压缩

固定真实状态或公开历史 h、合法控制合同 a。后继编码状态 \(Z\in\{1,\ldots,d\}\)，随机折扣 \(0\le\gamma\le\Gamma\)，费用 c 有界，三者可相关。改变 continuation 向量 v 时，law 保持不变；根据 v 改变行为的生成器需要另一个冻结合同。定义
\[
Y_v=\gamma v_Z-c,\quad
m_j=E[\gamma1_{\{Z=j\}}],\quad a_j=E[\gamma^21_{\{Z=j\}}],
\quad b_j=E[\gamma c1_{\{Z=j\}}],\quad c_0=Ec,\quad d_0=Ec^2.
\]
c 的单位、收费时点和折扣位置预先固定。资源扣账、合法菜单、时钟、完成条件及 owner 仍按真实路径处理，不能由这几个效用矩代替。

**命题1。** \(3d+2\) 个矩确定所有 v 上的
\[
\mu(v)=m^\top v-c_0,\quad
q(v)=EY_v^2=\sum_j a_jv_j^2-2b^\top v+d_0,\quad
\sigma^2(v)=q(v)-\mu(v)^2.
\]
因此也确定
\[
F(v)=\mu(v)-\beta\delta(\sqrt{1+\sigma^2(v)/\delta}-1),\qquad
Q(v)=H^{-1}(F(v)+s)
\]
在其声明域内的值，其中 β≥0、δ>0，H/s固定。

证明：令 \(X_j=\gamma1_{\{Z=j\}}\)。j≠k时 \(X_jX_k=0\)，所以展开 \((X^\top v-c)^2\) 后没有 \(v_jv_k\) 交叉项，取期望即得。证毕。

γ/c可连续分布；无需真实 law 与经验点质量有小 TV。Z 表示联合后继控制状态，而非四种模态边缘的和。只保留各模态边缘矩通常不能恢复联合质量或相互一致性，这是另一个近似。

## 3. 充分性与必要性的量词

同一 encoder 类的历史，若每个共同动作的上述矩、H/s/β/δ、合法菜单及后继状态解释相同，则对全部可比较编码 continuation 的备份相同。这是充分条件，不要求完整联合 law 一致，也不宣称是单个 β 下最优策略的必要条件。

**命题2。** 两个固定 law 使用同一严格递增 H、同一 s 和 δ。在非空开放盒 \(U\subset\mathbb R^d\) 上，所有所需根均在声明域。分别比较固定 \(\beta_0=0\) 和固定 \(\beta_1>0\)。两个偏好下的备份各自对所有 \(v\in U\) 相等，当且仅当两组 \(m,a,b,c_0,d_0\) 逐项相等。

证明：H单射先给相同RHS。β=0给相同线性多项式μ，故m/c0相等。β>0时由相同μ及平方根对非负方差严格单调，得相同方差，故q相等。多项式在非空开放盒恒等，系数逐项相同，得到a/b/d0；反向由命题1。证毕。

两个β是识别定理的两个固定评价合同，不是允许训练靠降低风险厌恶增加分数。真实候选比较保持同一外部评价、风险偏好、费用单位及初始任务分布。有限v点、低维曲面、不同H/s或随v改变的law均不能继承必要性。

## 4. 可实现性与 PSD

令 \(W=(X_1,\ldots,X_d,c)\)，则
\[
S=E[WW^\top]=
\begin{pmatrix}\operatorname{diag}(a)&b\\b^\top&d_0\end{pmatrix},
\quad u=EW=(m,c_0),\quad \Sigma=S-uu^\top\succeq0.
\]
\(\sigma^2(v)=(v,-1)\Sigma(v,-1)^\top\ge0\)。只检查 \(\operatorname{diag}(a)-mm^\top\) 会漏掉费用与相关项。

PSD不充分保证带支持约束的联合可实现性。d=1、γ∈[0,1]、c=0时，取m=1/2、a=3/4、b=c0=d0=0，Σ=diag(1/2,0)满足PSD，但 \(E\gamma^2\le E\gamma\) 被违反。一般 \(0\le a_j\le\Gamma m_j\)、one-hot、费用支持等仍只是必要约束。

最小入口拒绝全部count为零；由合法atoms及非负归一权重直接reduce，保留状态索引、γ/c支持和来源。此时
\[
\Sigma=\sum_i p_i(W_i-u)(W_i-u)^\top
\]
给合法联合构造与PSD恒等式。神经网络自由预测矩即使通过PSD，也不自动成为真实law或获得预算、授权、部署准入。供重复备份的压缩矩可与原始law/样本证据分别保存。


## 5. 联合矩误差到风险误差

固定同一v，\(\|v\|_\infty\le B_V\)。两law的全部payoff落在共同[A,B]，宽度D。记矩差为Δ，取共同锚点 \(C=(A+B)/2\)。中心化payoff \(Y_v-C=\gamma v_Z-(c+C)\) 使用
\[
b^C=b+Cm,\quad c_0^C=c_0+C,\quad d_0^C=d_0+2Cc_0+C^2.
\]
定义
\[
\epsilon_\mu=B_V\|\Delta m\|_1+|\Delta c_0|,
\]
\[
\epsilon_2=B_V^2\|\Delta a\|_1+
2B_V\|\Delta b+C\Delta m\|_1+
|\Delta d_0+2C\Delta c_0|.
\]

**命题3。**
\[
|\Delta\mu|\le\epsilon_\mu,\quad
|\Delta\sigma^2|\le\epsilon_2+D\epsilon_\mu,\quad
|\Delta F|\le(1+\beta D/2)\epsilon_\mu+(\beta/2)\epsilon_2.
\]
证明：逐项比较线性式与中心化二阶式。两中心化均值都在[-D/2,D/2]，其平方差≤Dεμ。由“二阶矩减均值平方”得到方差界。风险扣项对非负方差的导数≤β/2，得到最后一式。证毕。

不用锚点但有 \(|Y_v|\le W\) 时，也可令
\(\epsilon_q=B_V^2\|\Delta a\|_1+2B_V\|\Delta b\|_1+|\Delta d_0|\)，
得到 \(|\Delta F|\le(1+\beta W)\epsilon_\mu+(\beta/2)\epsilon_q\)。
这些是确定性统一误差界，不能直接用训练MSE填入。

不要求两law共用细粒度事件标签，只需共同Z索引与payoff域。费用和折扣模型误差已经进入联合矩，不应又把相同误差作为独立εc/εγ重复加入；其他数值/计量误差须分清来源。

## 6. 接到 encoder 与策略误差

真实后继完整历史h′的编码为 \(Z=\phi(h')\)。先在同一真实law内把 \(V(h')\) 换为 \(\bar V(Z)\)，再比较两模型对同一 \(\bar V\) 的矩。这样不必把两模型随机事件逐一配对。

若全部被比较payoff及连接段在共同域，βD≤1，则同law的F不放大无穷范数误差。沿线段求导的权重
\[
1-\frac{\beta(Y-EY)}{\sqrt{1+\operatorname{Var}(Y)/\delta}}
\]
非负且期望为1；有界支配收敛使证明适用于有界连续随机变量。

后继价值误差≤E、γ≤Γ时，先替换continuation的误差≤ΓE。再用命题3，且真实 \(H'\ge m_H>0\)、两根与其连接区间合法、\(\sup|H-\bar H|\le\epsilon_H\)，有
\[
|Q-\bar Q|\le(\Gamma/m_H)E+\eta,\quad
\eta=\frac{(1+\beta D/2)\epsilon_\mu+(\beta/2)\epsilon_2+
|\Delta s|+\epsilon_H}{m_H}.
\]
同H时εH=0。逆根存在、两端单调性和同合法菜单仍是前件。

有限时域取
\[
E_T=\epsilon_T,\qquad
E_k=\max\{\epsilon_{\mathrm{stop},k},
\eta_k+(\Gamma_k/m_{H,k})E_{k+1}\}.
\]
真实历史最优值与抽象最优值相差≤E；抽象最优selector的实际部署损失≤2E。抽象求解器另有全局优化差距εopt时再加εopt；这里εopt指该可执行抽象策略相对抽象最优策略的全局价值差距，不能直接填训练loss、梯度范数或未经转换的Bellman residual。归纳与真实训练目标见 encoder_state_error_r394/ENCODER_STATE_ERROR_AND_POLICY_REGRET_ZH.md，提交cf25f2bc2ae1e8dad364991ddc44fa64bb5f965f。

这些界的量词统一覆盖共同合法菜单、continuation值盒和同一encoder纤维中的全部声明可达历史，不能由一条轨迹上的几个矩推得。此处β/δ是同一评价目标；若模型校准也近似这些参数，使用前文已独立证明的校准项，不能改变目标后宣称收益提高。

## 7. 随机费用下分离两个值域

旧stationary令atom.value=V(next_state)，一个bound同时约束输入与逆根。新增γV−c后要单独处理payoff域。取 \(B_V>0\)、\(V\in[-B_V,0]\)、γ∈[0,Γ]、c∈[0,Cmax]，则
\[
Y\in[-B_P,0],\qquad B_P=\Gamma B_V+C_{\max}.
\]
对项目的
\[
H(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u,\quad
\delta>0,\quad0\le\lambda<\rho,\quad s=\delta r,\ r\in[-R_{\max},0],
\]
设
\[
m_H=1+\delta(\rho-\lambda),\quad
\beta B_P\le1,\quad
(m_H-\Gamma)B_V\ge C_{\max}+\delta R_{\max}.
\]
另要求Γ<mH，则L=Γ/mH<1。

**命题4。** 这些充分条件下，每个固定合法law备份有唯一根u∈[-BV,0]。有限状态、有限非空菜单的Bellman映射保持该值盒，且以L收缩；合法直接STOP支付在该盒内时也成立。

证明：H′≥mH，log cosh BV≤BV，故
\(H(-B_V)\le-m_HB_V\le-B_P-\delta R_{\max}\)。
F在共同payoff盒单调，故F(Y)∈[-BP,0]，RHS位于[H(−BV),H(0)]。连续严格递增的H给唯一根。改变continuation使payoff至多变化Γ倍无穷范数，F不扩张，H逆再除mH；菜单max不扩大界，直接STOP的敏感度为0。有限闭值盒完备，收缩迭代给唯一不动点。证毕。

STOP在此是直接支付或固定边界。完成态若保留未知自由值的NoOp恒等自循环，整体可能只具L=1，不能继承严格收缩。应固定完成态边界或从未知向量剔除。

这是独立的新充分profile，不取消旧profile的原门。新源码、浮点外包、根域、真实计费与owner消费分别验证。c已包含的费用不再作为负reward重复加入。


## 8. 最小实现与训练接合

分三层落实：

1. Joint atoms：非负count、后继编码状态、逐事件discount/fee，绑定同任务、来源、物理时钟与真实owner。
2. Reducer：算出m/a/b/c0/d0并保留联合witness；重复备份求点积、对角二次式及原风险/H。自由预测矩与合法law压缩矩有不同准入状态。
3. 误差桥：moment-L1建模误差接到现有arithmetic enclosure、Bellman residual及policy gap。HIA可承载受界算术与执行，不提供统计可实现性或真实任务收益。

n个atoms一次O(n) reduce，每次新v的矩计算O(d)。这是算术操作规模，不是已测wall-time加速；d与n同阶或转换、存取、验证开销占主导时不保证更快。

浮点q−μ²可能抵消。不能把任意负预测方差裁0后当作合法law。先用exact rational/dyadic参考，再接outward arithmetic；只有合法witness及确实包围真实方差的区间，才可与[0,∞)相交。区间完全为负应报告不一致。

Encoder训练可保持对候选动作联合矩的辨别力，监督来自同一动作的联合观测；不得分别打乱γ/c/Z边缘。encoder或生成器更新后，条件样本分组和误差可能失效。选择、独立确认和未来保持集分开；预测loss降低不等于统一误差或外层全局NDU提高。

## 9. 有限资格与剩余实证

新的固定资格应覆盖：同后继但不同γ/c、相同边缘不同相关性的两law、零count/零折扣、多后继、压缩与直接原子矩一致、PSD但违反支持的反例、矩误差界和两个值域的解析不变性。

此稿仅给条件数学与待实现接口，不报告这些新资格已执行。原始文字/声音/图片/视频的编码校准、联合任务质量、真实费用/预算、HIA数值后端和生产采用分别推进。
