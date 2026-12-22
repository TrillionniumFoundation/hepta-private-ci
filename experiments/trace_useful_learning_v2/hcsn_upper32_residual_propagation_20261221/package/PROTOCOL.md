# 保存的 forced-drive residual → 自由特征误差：离线诊断协议 V1

## 1. 固定问题、冻结与边界

本协议在计算任何 192 个候选的传播界结果之前冻结。它只回答：已完成的 reflected upper32 三臂实验中，Direct 每个实际已评估候选在原 forced 设计行上的驱动残差，经已发布的有限时域误差界传播后，是否足够保持该原 forced reference 的固定头 CE 下降预算？

固定原结果：RAW_RESULTS.zip，Git blob 4f821e45183f41d8a9a2774639934742deb824aa，21,510,946 B，SHA-256 68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f。它属于 source freeze 9ea7e0641c721818e683bd2eaa4535f0f1f848e5，原科学请求 hcsn-da8d-reflected-comparison-cpu-v1；原三臂任务已经完成，不能重复提交。

本文和新脚本不更改原协议、target、beta、方向、tau、候选、固定头、自由特征或原结果。没有调用 body forward、VJP/JVP、有限差分、人口 law replay、回归求解器、训练更新或云科学请求。允许的新增数值工作只有读取保存数据、标量固定物理场常数、行残差、非负误差递推、固定 affine head/CE/softmax 和摘要统计。这里是 binary64 记录诊断，不是 interval 严格数值证明，也不是新确认集实验。

来源六个实际 native 文件从原 ZIP 原字提取，见 SOURCE_IDENTITIES.json。两份数学文档是 DRIVE_RESIDUAL_PROPAGATION.md 与 DIRECT_REALIZATION_BOUND.md，后者与原保存审计的 input hash 比较一致。FREEZE.json 绑定本协议、新脚本和所有来源；执行时先核身份。脚本实际失败、不可用行、数值溢出均需保留；不得用零补造缺失数据或为得到正结果改变版本后覆盖首版。

## 2. 选择范围与充分输入

24 轮 × 8 个 Direct 候选，完整保留接受、拒绝和选中状态。每轮 32 个样本、每样本 80 步、4 个上层 cell。现存数据：

- direct/COLLOCATION_ROWS.f64le：每轮 10,240 行，9 列 [1, self, lower0..3, negative_Call, Risk, drive]，example→time→upper 顺序；总 245,760 个原 forced 行。
- candidate_k/CANDIDATE.json：实际 installed_effective，不能换成 requested_effective、未缩放回归解或其他 tau 的系数。
- candidate_k/PARAMETERS.f64le：重核实际坐标布局、正增益及冻结 134 个参数；softplus 的跨 libm 差用显式容差记录，不替换 authoritative installed_effective。
- direct/COLLOCATION.json：32 个实际 forced features，不用 adjusted_target 近似替代；同时保留其与 baseline + target 的差。
- BASELINE.csv、候选 PREDICTIONS.csv：样本/标签/原实际 features、logits、CE。
- EVIDENCE_ROWS.json、TARGETS.json、Q_ROWS.f64le、DIRECT_SUMMARY.json、SELECTION.json：完整性、可行性、实际选择和原日志状态。

为 192 × 32 × 80 × 4 = 1,966,080 个 candidate–example–time–cell 计算驱动残差。保留全部 192 × 32 = 6,144 个逐例结论、768 个候选 cell 矩阵，以及完整残差和三组状态界轨迹。没有自由逐时完整人口状态，故不声称重新核验逐步真实人口 L1 误差或 forced law；自由终点和平均特征误差可以从保存记录直接计算。

输入校验失败会留下原因和原身份。原记录虽预计完整，协议并不把未评估、无记录候选当作零误差。

## 3. 来自实际 source 的域与常数

实际 native 固定值为 mu=-0.5、sigma=0.25、discount=0.5、Q=1、reset=0.2、tau=0.1、b_min=-0.45、b_max=-0.05、S=0.4、rho=1.5、L=2、h=0.05、age=8、dt=0.0125。实际上层 controller 只读取本 cell 的 Call/Risk/self 和四个 lower 边界；四个 upper 间没有直接连接。lower、初始边界和初始 population、整个 fixed head 均冻结。

实数域内 dt*rho=0.01875，边界更新为原边界与 sigmoid 目标的凸组合，故保持边界盒。速度绝对值最多 rho*S=0.6；扩散 D=sigma²/2=0.03125。网格左右率为 D/h² ± (mu-v)/(2h)，全速度盒最小率 1.5>0；最坏边缘 outgoing ≤48.5，dt*outgoing≤0.60625<1。reset gap∈[0.25,0.65]，严格位于 (2h,L−2h)，B3 stencil 不截断。反射将原 top kill mass 加回最后 active bin；48-state matrix 为非负列随机，age queue 与 release 位于原实际代码的顺序。

这些是原实数离散方案的域论证；native 状态检查实际有容差，binary64 总质量并非逐位等于 1。这里只记录原 native 成功、保存 mass error 和这些来源条件；没有新增每步舍入/质量 interval enclosure。

沿已发布推导只使用一组预先固定的保守常数，不根据结果调紧：
C*=C(L)，delta=exp(−discount*tau)，m=1−delta，H1=−hitting'(0)。
固定字段的调用与 native Fields.point/phase 同一解析公式及其 Taylor/expm1 分支求值，固定 4 个坐标 {0,L,reset−b_min,reset−b_max}；这不是 body/law evaluation。

对八个 age bin 的 waiting_j=exp(−discount*(j+1/2)*dt)，I(b)=(Q*b+D*C''(0))/discount，
gamma_j(b)=[waiting_j*(I(b)+C(reset−b))−I(b)]/C*。

$$
F_C=\max\{1,\max_j|\gamma_j(b_{min})|,\max_j|\gamma_j(b_{max})|\},\quad
L_C=Q/(discount\,C_*),\quad L_P=2H_1/m.
$$

Call 权重端点界来自其对 b 的单调性；0≤C'≤Q/discount 给出 L_C。hitting''>0、hitting'≤0 给出 |psi'|≤2H1，Risk 分母至少 m 给出 L_P。Risk 权重在 [0,1]。常数真实数值、源身份和所用边界单独输出，采样估计的最大值不能冒充全域常数。

## 4. 三组预先指定的递推

每个候选、upper cell 使用其实际安装系数 k=theta_self、g_C=theta_Call>0、g_P=theta_Risk>0，残差为

$$
r_{n}=X_n^*\theta-d_n^*,\quad
A=2|k|/S+g_C L_C+g_P L_P,\quad G=g_C F_C+g_P.
$$

令 alpha=1−dt*rho+dt*rho*S*A/4，lambda=dt*rho*S*G/4，eta=dt*rho*S/4；
a_v=rho*(1+S*A/4)，g_v=rho*S*G/4，e_v=rho*S/4；
c_v=dt/h，c_b=3/(2h)。

初值 B_0=E_0=0。每一步都使用旧 B、E，保存 n=0..80 的完整轨迹：

1. **linear_sum**：u_next=M*u+q*abs(r)，其中
$$
M=\begin{pmatrix}
\alpha&\lambda\\
c_va_v+c_b\alpha&1+c_vg_v+c_b\lambda
\end{pmatrix},\quad
q=\binom{\eta}{c_ve_v+c_b\eta}.
$$
2. **column_max**：B_next=alpha*B+lambda*E+eta*abs(r)，
V=a_v*B+g_v*E+e_v*abs(r)，
E_next=E+max(c_v*V,c_b*B_next)。
3. **column_max_state_cap**：相同递推，先 B_next=min(S,uncapped_B_next)，再用这个 B_next 计算 max，最后 E_next=min(2,uncapped_E_next)。不额外假设收缩或加入未证明的经验系数。

第二组不大于第一组，第三组不大于第二组；此顺序作为逐步数值一致性检查。舍入容差是诊断，不把其当形式证明。M 的两个特征值由 2×2 闭式计算作为该**上界矩阵**的放大描述，不解释成实际网络的线性化特征值或发散证明。

被截断的 B/E 首次步号、每步截断次数、到终点截断比例均保留。状态截断是合法先验域距离，不能制造任务改善。

## 5. 从每步界到固定头预算

对每个 upper cell 的平均和最终特征：

$$
b_{i,mean}=\frac{2}{80S}\sum_{n=1}^{80}B_{i,n},
\qquad b_{i,final}=\frac{2}{S}B_{i,80}.
$$

因此 |f_free−f_forced|≤b（分量）。保存 b、L∞/L2 范数、与实际保存特征误差的比值；零分母记 unavailable，不填 0。实际误差只用于事后诊断，不能回填递推或修改输入常数。

以每个样本实际 forced feature 为 reference，按冻结 head W,c 计算 f0 和 f* 的 CE，预算 D=L(f0)−L(f*)。没有重新解原方向或改 target。q*=softmax(W^T f*+c)−e_y，g*=Wq*。

分量盒给出无需自由 feature 的充分惩罚：
$$
U_H=\sum_i |g_i^*|b_i+
\frac{1}{8}\left[\max_{j,k}\sum_i|W_{ij}-W_{ik}|b_i\right]^2,
\qquad U_L=\max_j\sum_i|W_{ij}-W_{iy}|b_i,
\qquad U=\min(U_H,U_L).
$$

这是原 fixed-head 有限误差界的直接代入：|g*·e|≤Σ|g*|b，logit range≤max_jk Σ|Wj−Wk|b，max_j z_j−z_y≤U_L。因此平均(D−U)>1e−10 在所声明的实数前提下足以保证原严格 CE 门；不蕴含 correct-count 门或开发集收益。报告 raw gap 与 gap>1e−10+1e−10 的保守诊断标志；第二个 1e−10 只是固定观察容差，不是假定 roundoff enclosure。

同时按原 DIRECT_REALIZATION_BOUND.md 给出 L∞、L2 的 head-only 半径，以 D 为原实际预算。D≤0 或退化 head 的半径标为 unavailable。另对保存的实际 feature error 算 signed U 与其 batch gap，只作参考，不称预测界；这样可区别“界不够紧”和“自由候选真的未改善”。

## 6. 预定输出与解释

- PROTOCOL.md、SOURCE_IDENTITIES.json、FREEZE.json、新脚本；
- CONSTANTS.json、INPUT_USAGE.json、CHECKS.jsonl.gz、ERRORS.json；
- MATRICES.json：全部 192×4 矩阵和 A/G 分解；
- 每轮 compressed NPZ：actual installed theta、完整 signed residual、三组 B/E 轨迹、状态截断标志、三组八维特征界和真实保存误差；
- EXAMPLES.jsonl.gz：6,144 行，含每组界、原预算、半径、U/gap/比值；
- CANDIDATES.json：192 行，含接受/拒绝/选中、三组 CE 足够门、实际变化、截断与误差摘要；
- REPORT.json 和中文结果：数据完整数、工作计数、CPU/wall、各组有用程度、放大所在，不只给最好候选。

本诊断不提供独立泛化、训练加速、无梯度普遍优越或 Foundation Model 结论。即使全部实际误差落在界内，也不是数值严格验证；即使全部充分条件失败，也不是这些实际候选 CE 必定失败。若界松到饱和，报告这一负结果并指出哪项固定常数/反馈或 reset 敏感性造成放大，不用未执行的优化方案替代结果。

