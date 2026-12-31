# Teacher metric 与单 hard-target：独立证明及实现说明

## 1. 目标及省略 D 的条件

已有同一 parent W0∈R^(q×d)、固定保留特征 H、λ>0。teacher 特指代数 D=HW0^T。令 ΔW=W−W0：

\[
E(\Delta W)=\tfrac12\|HW^T-D\|_F^2+\tfrac\lambda2\|\Delta W\|_F^2
=\tfrac12\operatorname{tr}(\Delta W A\Delta W^T),\quad A=H^TH+\lambda I\succ0.
\]

因此只需 H^TH。不同 teacher、新真值、别的 parent 或旧表征输出一般产生非零线性 cross term，不能省 D/G。实际 F32 logits 还含乘加舍入，不必精确等于实数 HW0^T；API 使用代数 teacher surrogate，真实消费者保留误差另测。

## 2. 完整最优性证明

给定 h≠0，令 v=A^-1h、γ=h^Tv>0。固定 δ=ΔWh，每行 x 满足 h^Tx=δ_j。A 内积 Cauchy–Schwarz 给
δ_j²=(x^TA A^-1h)²≤(x^TAx)γ，
等号唯一在 x=δ_jv/γ 取得。逐行相加得

\[
\boxed{\Delta W=\delta v^T/\gamma},\qquad
\boxed{E_*=\|\delta\|_2^2/(2\gamma)}.
\]

所有类别共用 A/γ，所以 δ 仍由 Euclidean score projection 给出。旧 s=W0h、g_j=s_j−s_y+m：

\[
\tau=\sum_{j\ne y}(g_j-\tau)_+,\quad
\delta_y=\tau,\quad\delta_j=-(g_j-\tau)_+.
\]

唯一性由 τ²/2+Σ(g_j−τ)_+²/2 严格凸得出；现有排序 active-set 算法适用。h=0 时无法改变无 bias query；已满足则 noop，否则不可行。H 满 span 不妨碍 soft metric 编辑，但不同于 ΔWQ=0 的硬保护。

两类费用分别为
||HΔW^T||²=||δ||²||Hv||²/γ²，
||ΔW||²=||δ||²||v||²/γ²；
加权得到 E_*。这不保证 NLL、KL 或未观察任务改善。若需另加 exact protection，可限制在 complement N 的 metric N^TAN；满 span 硬保护仍不能突破。

## 3. Feature-only QR 合并

各节点 H_i=Q_iR_i，堆叠 R_i 再 QR 得 R，满足 R^TR=ΣH_i^TH_i。λ 在根端仅加一次；parent、特征坐标、样本身份和全局行权重须一致。各节点自行平均会改变目标。

现有 Summary 需要至少两列 rhs。feature_only_summary() 使用两列零 dummy RHS/e=0，以复用现有 merge()；不用构造 q 维 D/G。尚未实现省略这些dummy的wire codec，R核心数值与实际Summary/message bytes分开报告。

输入已有 Summary 时，R 定义本次metric，G/e只做ABI验证，明确不参与目标；旧rhs列数不必等于新W类别数。这不是继续求解旧Summary原拟合目标。

d=128时dense F64 R为131072 bytes，明确上三角编码为66048 bytes。模型分发、身份、前向、q维query logits、patch和消费者成本并未消失，payload减少不是端到端加速证据。

## 4. 稳定求解与平衡因子

默认不形成 Gram 或 inverse。构造 X=[R;√λI]，取正列尺度 D_c，QR 得 XD_c^-1=Q_eR_e。以下式子是实数等式；实现不能先物化 h/h_norm 再除以 D_c：

\[
R_e^Tz=D_c^{-1}h/h_{norm},\quad n_z=\|z\|,\quad
R_ey=z/n_z,\quad d_v=D_c^{-1}y.
\]

精确算术中 v=h_norm*n_z*d_v，γ=h_norm²*n_z²。令 n_v=||d_v||，返回
right=d_v/n_v，left=δ*n_v/(h_norm*n_z)。
outer(left,right) 正是上述最优修改。V2逐分量分解 h_i、h_norm、D_c,ii 的二进制 mantissa/exponent，直接以 frexp/ldexp 计算 h_i/(h_norm*D_c,ii)，不先形成两个可能下溢或上溢的中间商/乘积。left也采用联合比例；报告gamma_log2。

同样的联合缩放用于增广矩阵列平衡、白化向量归一化、解方向除列尺度和最终方向归一化。已知非零输入若在该阶段变成零，或结果非有限，明确拒绝。三角代入检查各乘积的非零丢失、非有限及非零分子除法变零；最终outer的两个非零因子若乘为零也拒绝。这是保守的F64数值定义域，不是对实数问题的不可行证明；可能拒绝可以用高精度、不同缩放表示或受控近似解决的问题。没有声称检查了LAPACK内部所有舍入或给出严格区间误差界。

列平衡QR后对小R做SVD用于rank检查，rank<d明确拒绝；两次三角代入为O(d²)。QR/rank成本另计。记录三角residual、factor metric norm身份和query normalization；未解析时拒绝。这些是float诊断而非严格区间界。

## 5. 物化、预算和可报告成本

F64 candidate=w+outer(left,right) 后，重新计算实际差candidate−w、实际query margin、||RΔW^T||、Frobenius和metric energy；requested与materialized两者都不能超预算。V2还要求实际metric norm与预测最优metric norm在现有1e−8相对诊断阈值内一致；例如在1e16 parent上请求±1.5却写成±2时，虽然margin从3变4，费用已失真，必须拒绝。能量平方若下溢为零会明确标记metric_energy_underflowed，非零修改范数不会因此伪报零。预算只接收有限正值。

接口沿用margin module的actual margin≥requested*(1−1e−10)浮点门，不构成严格≥m的保证。F32/量化写回必须另设消费者验收；F64通过不替代它。新函数不编辑任何live模型。

源码计时覆盖validation、score projection、augmented QR/rank、query solve、dense materialization/checks与base field hash。还报告各显式buffer的形状/bytes；没有测RSS，LAPACK workspace与临时数组不在该列表。原始feature提取、网络及其他消费者成本明确不包含，不把该部分总时间称全训练时间。

## 6. 公开API与边界

模块：tools.parameter_field.metric_margin_readout。

- feature_only_summary(hidden,row_ids,coordinate_id) 返回现有Summary，两列零dummy RHS。
- minimum_metric_margin_patch(summary,source_coordinate_id,field,hidden,target,margin,ridge,*,max_update_norm=None,max_metric_energy=None) 返回left,right,info。
- 使用既有 tools.parameter_field.margin_readout.apply_margin_patch(field,left,right,expected_field_sha256=info["base_field_sha256"]) 绑定同一parent物化。

现有Summary ABI要求至少一条原始row，不接受空观察身份集。source_coordinate_id只核对声明一致；特征是否真来自同一parent仍是调用方需绑定的事实。没有把旧G/e当隐含的新真值，也不声称这些统计携带数据保密性。

## 7. 实际资格

V1的9项tests曾全部通过，但root随后发现下述实质反例，因此不能将旧通过记录当作V1可消费资格。V2的14项tests通过。32个小型例子在完整q*d权重空间构造raw-H weighted Hessian，枚举所有活动约束集合求KKT解，对照新实现的白化/score投影，算法不同。

另覆盖：feature-only分片合并对raw rows；改变旧G/e不改结果；两类budget；极小query与范数下溢；巨大query的energy-underflow明确标志；1e16独立尺度成功、1e20近共线rank拒绝；F64物化丢margin或费用失真拒绝；noop、zero query、coordinate/parent拒绝。新增四个极端对角案例由1100位Decimal计算精确F64输入的独立解析解，逐坐标比较使用atol=0，以免绝对容差隐藏小分量。

## 8. 保留的V1反例与V2数值边界

V1源码blob为9f8b5ea7b6e8019276800620238563406ea0ae15，SHA256为7b39b319d833a83260181ec11a16262080763241fae075c377d25441d42a31e4。输入H_ret=[[1e300,0]]、h=[1e300,1e−30]、W0=0(2×2)、λ=1e−300、target=1、m=1。

对角A的精确最优值为E*=1/(4γ)，γ=Σh_i²/(a_i²+λ)。V1返回target行[5e−301,0]，数值margin=1、energy≈0.25；独立Decimal解为E*≈2.5e−241，费用差约1e240倍。根因是先计算h/h_norm时第二分量1e−330变零。后续范数和能量身份均以同一错误方向构造，不能发现该问题。旧源码、独立复现脚本和原结果JSON均保留。

V2联合缩放的独立单测直接恢复[h_i/(h_norm*scale_i)]=[1e−300,1e−180]。整个原反例会更早在增广列平衡发现非零ridge分量1e−450无法用F64表示而明确拒绝；不再返回0.25作为最优费用。该问题的精确最优target行首分量约5e−541也不可表示，所以不能将拒绝描述为已计算完整最优F64结果。存在低费用的可表示近似，当前保守reference并未实现该近似分支。

将首个retention特征改为1e160，其他输入相同时，旧顺序仍会先丢h的小分量，但完整最优patch已可表示。V2返回target行约[5e−301,5e−11]，逐坐标匹配Decimal oracle，能量约2.5e−281。

另外固定125个尺度网格案例：feature指数∈{−150,−75,0,75,150}并取互为倒数的两个对角项；query指数∈{−300,−150,0,150,300}并取异号互为倒数分量；ridge指数∈{−300,−100,0,100,300}。此集合在运行前写入probe，未据结果选取案例或调参。33例接受、92例明确数值拒绝；接受案例按Decimal重新计算存储patch费用，相对最优值的最大误差为6.661338147750939e−16，逐坐标最大相对误差为4.629871231565231e−16。运行无warning。这是有限测试结果，不是任意尺度输入的正确性证明。

该公式属于经典正定metric projection/rank-one模型编辑的项目化实例，不称新发明。资格限于有限float64参考与明确目标，本文件记录的数值控制不包含新模型前向，实际消费者实验独立计账；不从单query外推自然语言质量或全模型训练。


## 9. 最新共同依赖回归

与包含实存预算及保护差分检查的 margin_readout.py（760911d）合并后，原 Summary、表征搬运、single margin、teacher metric 与 completion 五个模块共55个测试方法通过。测试在原 tools.parameter_field 包结构中执行；较早放在独立审阅目录的首次组装因原测试绝对import失败被保留，未修改原测试绕过包结构。
