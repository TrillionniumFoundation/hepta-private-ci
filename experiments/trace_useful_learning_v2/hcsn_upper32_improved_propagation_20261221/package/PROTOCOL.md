# Upper32 保存残差的改良全域界：独立 follow-up 冻结协议 V1

## 身份、范围与先前结果

这是对已完成的 `upper32-residual-propagation-v1` 的一次后续离线诊断。旧协议、旧常数、旧 192 候选与全部负结果原字保留。本次不运行 HCSN body、population law、原生模型、训练、回归求解、FD、VJP/JVP 或新的云端科学请求；也不改变候选、时间步、目标、batch、原接受规则或已曝光 dev 集。

旧完整包 SHA256 为 `e377f76d5bab65b58d5b52c62c06a66bc7f58d3050c0007b8357e5b3abc3b1de`，其 `PACKAGE_MANIFEST.json` SHA256 为 `c6ba92446cda7670d4255326f0d6d25b2a5208f713f3fbde69c4d9421d344a1e`。旧报告 SHA256 为 `0b1e70589e586d69be7eb3cf5ae448152c2667f94a7473871d7184d1d64f99ba`。原科学归档 SHA256 为 `68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f`。原科学代码固定到 `9ea7e0641c721818e683bd2eaa4535f0f1f848e5`。

先前曾考虑在 main 上运行新诊断，但该准备稿没有执行。本次唯一执行环境明确为现有 local，读取同一已固定的 24 份 NPZ；main 的原 94 MB 镜像沿原 upload ID 单独继续。协议与脚本先冻结，再运行一次；结果不能反向修改常数。实际 Python、NumPy、平台、日志、退出码与成本分别记录。

## 1. 只使用已经保存的输入

旧 `execution-v1/trajectories/round_00.npz` 至 `round_23.npz` 的完整字节 SHA 必须与旧包清单相同。每份提供全部 8 候选的实际 installed theta、原 forced-drive residual、样本/标签、原 forced features、保存的实际自由特征误差、旧三种递推的完整轨迹/特征界、固定头预算与半径。全数处理 24 × 8 × 32 个 candidate-example，不能只选成功或困难样本。

不重新计算 residual。对旧 NPZ 的有限性、shape、候选编号及旧结果自洽作读回检查，不重放原 source/body/law。另从原归档只提取已校验的 `direct_search/INITIAL.f64le` 166 参数；其中索引 76..155 为 8×10 固定 head，156..165 为 bias。提取操作和输入 SHA 单独保存。对每个 round 的 32 个 forced feature，只重新计算固定仿射 head 的 softmax 与 CE 梯度，不调用 body，也不重新计算 CE 预算。

## 2. 冻结的新常数：同一联合改良，不作事后选择

固定实数模型域为 40 active + 8 age 状态、单位非负人口、边界 b ∈ [−0.45, −0.05]、reset = 0.2、gap g ∈ [0.25, 0.65]、dt = 0.0125、rho = 1.5、S = 0.4。源解析字段的证明见随附 `SHARPER_BOUNDS_AND_DATA_SCOPE_20261221_ZH.md`，不扩张到未分析的 native 容差域。

令 delta = exp(−discount tau)、m = 1 − delta、h 为固定 hitting solution，psi = 2h − h²。源函数满足 h′ ≤ 0、h″ > 0，因此

$$
U_\psi=2[1-h(g_{max})][-h'(g_{min})],\qquad
d_{min}=1-\delta\psi(g_{min})=m+\delta[1-h(g_{min})]^2,
$$

$$
L_{P,gap}=mU_\psi/d_{min}^2,\qquad
L'_P=\min(L_{P,old},L_{P,gap}).
$$

两个端点用与源解析表达式等价的稳定 `expm1` 表达式计算。只计算两个固定场函数点，不执行任何 law。保留旧 Call 边界常数 L_C。两个已证明上界取较小值是预先规定的，不根据输出决定。

对于精确概率差 u（1ᵀu = 0），|aᵀu| ≤ osc(a) ||u||₁ / 2。Risk 测试函数范围在 [0,1]。Call active 测试函数在 [0,1]，age 权重 gamma_j(b) 随 b 递减；用旧保存并已固定的两组端点定义

$$
m_C=\min(0,\min_j\gamma_j(b_{max})),\quad
M_C=\max(1,\max_j\gamma_j(b_{min})),\quad K_C=(M_C-m_C)/2.
$$

对每个实际候选每个 upper cell，固定使用

$$
A'=2|k|/S+g_C L_C+g_P L'_P,\qquad
G'=g_C K_C+g_P/2.
$$

这里 g_C、g_P 是保存的实际正增益，不从参数 raw 值猜测。原 theta、残差、field domain、时间步和参考强制轨迹均保持不变。新的全域 A′、G′ 必须不大于旧值（浮点容差仅用于诊断比对）。

**数值限定：**上述界首先属于精确实数、单位非负人口模型。本次用 binary64 求值，不作有向区间舍入，不能称为 native 数值证明。浮点人口的质量差未逐步保存，不能声称逐位为零。若要包络实际浮点误差，必须补充 |mid(a)| |1ᵀu|、参考人口 L1 因子及字段/算术舍入项。本次不捏造这些项，也不以 epsilon 反复调参；对保存自由特征的覆盖只是一致性诊断。

## 3. 固定三种递推及特征映射

用 A′、G′ 替代旧常数，其余计算完全照旧：

$$
\alpha=1-dt\rho+dt\rho SA'/4,\quad
\lambda=dt\rho SG'/4,\quad \eta=dt\rho S/4,
$$

$$
a_v=\rho(1+SA'/4),\quad g_v=\rho SG'/4,\quad e_v=\rho S/4.
$$

令 c_v = dt/h_grid，c_b = 3/(2h_grid)，r 为旧保存残差的绝对值。

1. `linear_sum`：从零误差开始，以 M = [[alpha, lambda], [c_v a_v + c_b alpha, 1 + c_v g_v + c_b lambda]]、q = [eta, c_v e_v + c_b eta] 计算 x_next = M x + q r。
2. `column_max`：B_next = alpha B + lambda E + eta r；V = a_v B + g_v E + e_v r；E_next = E + max(c_v V, c_b B_next)。
3. `column_max_state_cap`：先将上述 B_next 截为 min(S, B_next)，再用这个 B_next 算 E_next 并截为 min(2, E_next)。两个截断都来自固定合法状态域，不由数据挑选。

完整保存时刻 0..80 的新增 B/E 轨迹。前四个特征界为 (2/S) mean(B_1..B_80)，后四个为 (2/S) B_80。三种界和旧同名界逐项配对。报告新界不超过旧界的诊断、新界对保存实际特征误差的覆盖，以及各 cell 第一次/最后一次截断和饱和数。上界矩阵谱半径是所构造的非负界矩阵的数值，不是实际 Jacobian 或系统发散证明。

不把 25 步 minorization 的极小 epsilon 从 1 作 binary64 相减并宣称有效收缩。该实数证明单独保留，完全不进入本次数值递推。

## 4. 固定头下降预算与配对输出

复用旧保存预算 D = CE_base − CE_forced 与正半径，不重新挑 target。对固定 head W、forced softmax p*、标签 y，g* = W(p* − e_y)。对非负逐坐标特征界 b，预先规定

$$
U(b)=\min\left\{|g^*|^Tb+\frac{[\max_{j,k}\sum_i|W_{ij}-W_{ik}|b_i]^2}{8},\quad
\max_j\sum_i|W_{ij}-W_{iy}|b_i\right\}.
$$

按旧协议报告 batch mean(D−U) > 1e−10 与 > 2e−10 的数量、individual 正 gap 数、全部 6144 逐例的新旧 b/U/gap/∞与 L2 范数/比率/实际误差，以及全部 192 候选的新旧完整统计。此充分条件只针对固定头 batch CE；不证明正确率、native 接受、held-out 泛化、任务收益或原生 interval 正确性。原 93 acceptable、24 selected、96 CE decreased 和 4 实际有符号充分条件只是旧结果标签，不能用新界改变它们。

## 5. 执行、失败与交付

`FREEZE.json` 在运行前包含本协议、独立脚本、数学短文、小型固定 head 输入与身份文件的完整 SHA/大小。脚本首先复核这些 pins、旧 manifest、全部使用输入的 SHA，再开始计算。预计完整递推读取 1,966,080 个已有 residual 标量，执行 5,898,240 个 cell-step 递推更新；实际计数为准。固定头/softmax最多 768 行，CE 新计算为零，模型/训练/solver/FD/VJP/JVP/law/cloud 计数为零。

输出仅包含真正新增的矩阵、常数、逐例/逐候选配对结果、全部必要的新递推轨迹和原输入引用。**不复制旧 80 MB 轨迹或重复存储旧 residual。**输出逐文件清单绑定新 bytes 与 SHA；原始 stdout/stderr、终态退出码、任何失败/缺失/NaN 一律保留。失败不允许改目标或丢候选；必要程序修正应另版本保留先前失败，不反向覆盖。

墙钟与 CPU 时间包含输入校验、计算和结果写入（截止 REPORT 写入前），排除解释器启动、最终报告写入/封包/传输。冻结稿本身不等于已执行；只有实际日志、终态与完整输出支持执行结论。若新界仍不能满足下降条件，直接报告负结果，并列出下一步所需最小逐时 population/b/v/质量与合法域记录；不启动其收集任务。
