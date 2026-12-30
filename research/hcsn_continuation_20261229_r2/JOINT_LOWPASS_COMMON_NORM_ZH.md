# 固定 HX 与归一化低通记忆的共同加权衰减界

固定 `07111fcb2be4c72dd75695acb45d32dd5958f318` 的审计曾发现联合记忆文档缺失；这是历史快照状态。后续固定 `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4` 已交付 [MEMORY_FEEDBACK_ZH.md](MEMORY_FEEDBACK_ZH.md)、一般 `compile_margin` 及其 5040 项保存资格。本文件不替换上游理论，也不把旧缺口继续列为当前未实现。

新增 [joint_lowpass_admission.py](../../tools/hcsn/hx_feedback_admission_20261229_r2/joint_lowpass_admission.py) 是固定实际 HX 参数类的窄适配器：严格 F64 输入、自动保守速率、逐细胞允许零项的混合，以及覆盖整个已准入 W 类的共同范数。一般门接收外部证明的 L、调用方给定 gamma、全细胞共享的严格正 bank 权重，其范数依赖当前 L；两者的输入域和用途不同。本文复用原 [HX model.py](../../tools/hcsn/hx_feedback_admission_20261229_r2/model.py)，不修改其源码、原资格或原结果，也不建立第二套 PDMP。当前 raw theta 模型的生产接线、原生 HIA 和学习质量仍须单独验证。

## 1. 明确的过程与不变域

共有有限个细胞及有限个记忆模式。`R_i` 为二元 readiness，`0→1` 的恢复率固定为 `rho=1/2`，`1→0` 的率为现有固定 HX 输入图给出的 `h_i(y)`。金融参数、神经时间单位与该输入图保持原准入 profile；金融累计首达概率的数值在此被明确声明为神经时间发放率，不改变其金融含义。

\[
q'_{jk}=\lambda_k(R_j-q_{jk}),\qquad
y_j=\sum_k\alpha_{jk}q_{jk},\qquad
\lambda_k>0,\quad\alpha_{jk}\ge0,\quad\sum_k\alpha_{jk}=1.
\]

初始 `q_jk` 必须在 `[0,1]`。低通解是初值与二元输入的正加权积分，因此此盒子保持不变，`y_j` 也始终在 `[0,1]`。现有 HX 图的 `h_i` 在 `[0,1]`，有限网络总跳率有界。当前准入函数验证权重、率和混合参数，不观察实际运行状态；初始域、实际执行图及过程身份仍须由调用方绑定。

只接收现有 HX 精确列预算已准入的最终 F64 权重。由 [HX_FEEDBACK_ADMISSION_ZH.md](HX_FEEDBACK_ADMISSION_ZH.md)，

\[
|h_i(y)-h_i(\widetilde y)|\le\sum_jL_{ij}|y_j-\widetilde y_j|,
\quad L_{ij}=\frac{2189}{1600}|W_{ij}|,
\quad s_j:=\sum_iL_{ij}\le s:=\frac25.
\]

这里是**列和**。源文件 SHA256 固定为 `3a9e9b30dd006030c8cc89b680acd5b01426cbab2679bfcb38f09a14ee1594b2`；实现拒绝身份变化或基础门不通过，不能用该公式替代未知模型的导数界。

## 2. 从共同跳跃耦合得到联合比较系统

使用每个细胞共同的恢复 Poisson 时钟和共同带标记的发放提议。当两条轨迹的 readiness 不同，恢复会消除差异，当前 ready 一侧的发放也只会消除差异；当两侧均 ready，新增差异的率是两侧 hazard 之差的绝对值。因此耦合生成元满足

\[
\mathcal G|R_i-\widetilde R_i|
\le-\rho|R_i-\widetilde R_i|+|h_i(y)-h_i(\widetilde y)|.
\]

连续记忆的绝对差在零点使用右上 Dini 导数，有

\[
D^+|q_{jk}-\widetilde q_{jk}|
\le\lambda_k\bigl(|R_j-\widetilde R_j|-|q_{jk}-\widetilde q_{jk}|\bigr).
\]

取期望并用 `|y_j-y'_j| <= sum_k alpha_jk |q_jk-q'_jk|`，得到题设中的非负比较系统。相应矩阵为 Metzler 矩阵；这不使用细胞独立性或平均场闭合。

定义共同距离

\[
D=\sum_j|R_j-\widetilde R_j|+
\sum_{j,k}v_{jk}|q_{jk}-\widetilde q_{jk}|.
\]

只要全部 `v_jk>0`，且

\[
\sum_k\lambda_kv_{jk}\le\rho-c,\qquad
\alpha_{jk}s_j\le(\lambda_k-c)v_{jk},
\]

就有 `d E[D]/dt <= -c E[D]`，进而 `E[D_t] <= exp(-ct) E[D_0]`。对任意初始耦合取下确界，也得到相应加权 Wasserstein 距离的衰减界。非齐次输入只在两侧使用相同安排时应用这一比较；没有因此声称存在时间齐次平稳 law。

## 3. 对整个准入类构造同一严格正权重

冻结 `rates`、`alpha` 及模式数 `m>=1`，取

\[
c=\min\{1/20,\lambda_{\min}/20\},\qquad
b_{jk}=\frac{\alpha_{jk}(2/5)}{\lambda_k-c},\qquad
g_j=\rho-c-\sum_k\lambda_kb_{jk}.
\]

因为 `c <= lambda_k/20`，有 `lambda_k/(lambda_k-c) <= 20/19`。由精确归一化，

\[
\sum_k\lambda_kb_{jk}\le\frac8{19},\qquad
\rho-c\ge\frac9{20},\qquad
g_j\ge\frac9{20}-\frac8{19}=\frac{11}{380}>0.
\]

最终取

\[
v_{jk}=b_{jk}+\frac{g_j}{2m\lambda_k}.
\]

每项严格为正，包括 `alpha_jk=0` 或整个 `W` 列为零。readiness 列剩余量恰为 `g_j/2>0`；记忆列剩余量至少为 `(lambda_k-c)g_j/(2m lambda_k)>0`。因此它是真正作用于全部 `(R,q)` 坐标的加权 L1 范数，没有丢弃不可见的慢模式。

构造使用全准入类的 `s=2/5`，不使用当前 `W` 的实际列和选择范数。因此在固定 rates/alpha 下，所有已准入权重共享同一个范数和速率；两侧接受相同的已准入权重/偏置切换安排时，比较界继续成立。两侧采用不同或状态依赖的学习更新、改变 rates/alpha、增减模式时，必须重新绑定比较系统，不能自动继承此结论。

若比较两个不同的已准入 HX 参数图，且原 `edit_bound` 给出全盒子偏移 `epsilon_i`，相同 rates/alpha 下可加上强迫项：`d E[D]/dt <= -c E[D] + sum_i epsilon_i`。其积分给出 `E[D_t] <= exp(-ct) E[D_0] + (sum_i epsilon_i)(1-exp(-ct))/c`。这是模型漂移上界，不是能力或收益改进保证；慢记忆使该界变松。

## 4. 实现与拒绝边界

公开函数返回过程 profile、`bounded-lossless-binary64-v2` 输入 profile、实际权重、rates、alpha、精确 `c,w,v` 和各列 margins。只接收 Integral（含 NumPy 有符号/无符号整数）、Fraction、Python float 和 NumPy floating；必须能无损表示为 binary64。Python/NumPy bool、所有 complex 及任意仅有 `__float__` 的对象均拒绝。整数经 `int` 保留精确值，宽浮点用原始 `as_integer_ratio` 核对，不能先转 float 后掩盖舍入。

容器须为有限可索引 Sequence（排除文本/字节）或所需维度的 ndarray。先检查细胞数 1..128、模式数 1..256 及全部行形状，再逐项转换；无长度迭代器不消费即拒绝。alpha 行和必须在实际值的精确 Fraction 表示上等于 1，不进行容差归一化。非正/非有限率、不合格 HX 权重和 raw theta profile 均拒绝。

返回值中的有理数不转换为浮点诊断。`json_record` 输出有理数字符串和整数/文本元数据，拒绝浮点字段。最小正 F64 率仍能得到严格正的精确 `c`，即使将这个数转换为 F64 会变为零；某些范数权重也可能超过 F64 范围。这是有理数验收记录，不代表目标浮点执行器已经能稳定计算该范数或已获得 HIA 资格。

## 5. 实际验证及反例

v1 首次 9 项测试通过，但随后独立检查实际复现了 NumPy 整数静默舍入、complex 丢虚部及 bool 接受，故 **v1 不是最终通过版本**，也未获得云执行授权。[原始结果](../cell_rsi_audit_20261229/evidence/joint_lowpass/local_v1/result.json)、[独立失败记录](../cell_rsi_audit_20261229/evidence/joint_lowpass/input_boundary_baseline.json) 和 [v1 源码留存清单](../cell_rsi_audit_20261229/evidence/joint_lowpass/v1_source_preservation.json) 保留，原 9 项记录不改写。

v2 冻结 [JOINT_LOWPASS_PROTOCOL.v2.json](../../tools/hcsn/hx_feedback_admission_20261229_r2/JOINT_LOWPASS_PROTOCOL.v2.json)：保留原数学检查，新增 5 项输入类型/有限形状回归，以及 1 项正共享 bank 下与上游 `compile_margin` 的接受结果交叉核对，共 15 项。一般门源码绑定 SHA256 `9bf28761f84546900aff5c05349c8b0825fed8ea263522639b8a653c4ae792ff`；不会重跑或重复计数上游 5040 项。

v2 首次本地执行 **15 通过、0 跳过**，unittest 测试体 0.071 秒，含子进程启动/依赖加载 1.6708 秒，6 份输入源码/协议前后 SHA 一致。[原始 result.json](../cell_rsi_audit_20261229/evidence/joint_lowpass/local_v2/result.json)、[test_log.txt](../cell_rsi_audit_20261229/evidence/joint_lowpass/local_v2/test_log.txt) 和 [admission_example.json](../cell_rsi_audit_20261229/evidence/joint_lowpass/local_v2/admission_example.json) 保存。环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0；longdouble 尾数精度为 63、binary64 为 52，有损宽浮点及下溢回归分支确实执行。此处不预报尚未完成的云端结果。

测试消费现有 HX `radial_admission` 返回的实际 F64 矩阵，并调用原 `hazards`：24 组实际导数检查、48 组共同跳跃生成元与低通 Dini 导数检查。独立组装比较矩阵，用 `Fraction` 逐列验收，再用 SciPy `expm` 在五个时间点及一次切换组合上检查加权半群界。包含零 alpha/零列、最小正率、精确归一化、错误行和、源身份变化和非有限输出拒绝。这里的矩阵由确定的现有 HX 数值接口产生，不是生产训练所得循环权重。

慢率反例使用实际 `W=0` HX 图及相同 readiness 路径。记忆差精确按 `exp(-lambda*t)` 衰减；`lambda=1e-8` 时，将 readiness 余量 `1/10` 直接套给联合系统已不成立。新函数返回随该率降低的 `c=lambda/20`。

原始卷积 `q'=-lambda*q+R` 缺少输入前的 `lambda`。例如 `lambda=.01,R=1,q(0)=0`，到 `t=2` 已离开 `[0,1]`；一个基础门允许的 `W=.2` 对应的 raw 比较矩阵还具有正特征值。后者只说明不能沿用这个比较上界证明收缩，不证明实际非线性过程不稳定。本门明确拒绝该 profile；上游一般理论另有 raw 增益与状态域。当前 theta 模块使用 raw 卷积及 `z` 驱动，不能套用这里的归一化、状态盒子或速率。

解析推导是上游联合比较理论在固定 HX 准入类上的共同范数推论；有限测试负责实际输入、数值和拒绝行为交叉核对。本节交付的是**明确 binary readiness＋归一化 lowpass profile 的共同范数适配器**，尚未证明原始 theta 生产闭环、全部浮点误差、长期语义保持或 RSI。

## 6. 独立 Colab v2 执行

冻结后的六文件（35,793 bytes）另在 Colab CPU 执行，15项全部通过、0失败、0错误、0跳过。Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3；进程线程数前后均为1。测试体0.078秒，含预检脚本0.435888秒。源文件执行前后及归档时身份完全一致。原始输出见[云端结果](../cell_rsi_audit_20261229/evidence/joint_lowpass/colab_v2/result.json)及[完整测试日志](../cell_rsi_audit_20261229/evidence/joint_lowpass/colab_v2/test_log.txt)。

新请求 `cell-rsi-0cac303a-20261229-joint-v2` 已COLLECTED，其owned runtime已released，run/release提交各一次。该独立环境复核与本地15项覆盖同一测试方法，不相加为30个独立科学案例，也不改变本证明的归一低通/固定HX适用范围。
