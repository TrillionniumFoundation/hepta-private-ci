# Late moment-risk / entropic 增量：固定提交独立审计

日期：2026-12-29。固定审阅提交 **17bc5b840e93e931f7163784ef8764cffd7c4472**；比较基线 **359ec021398d9a3ed51a0a3189682d4694173b02**。不读取或追踪 17bc 之后的新提交。

范围为 experiments/multimodal_output_portfolio/moment_ndu_risk_20261229 的九个文件、STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md，以及解释该增量的 LATEST_MOMENT_NDU_DELTA_ZH.md。为核对 D=4 的来源，另读同一固定提交的有限桥接理论和 finite_control.py。联合外生修复使用上一轮已经审阅的工作区文件 SHA 作独立对照，不将它冒充固定提交的内容。两提交之间另有 HIA、cloud 等新增，本报告不覆盖那些资格。

本轮仅读取 Git 对象、核验文件散列和 JSON 内部一致性、复核数学与源码；没有导入或执行 moment_risk/qualify，没有重跑模型、训练、资格实验或测试。唯一新增文件是本报告。

## 1. 发布结论与确认发现

**特定完整创新 driver 的双矩表示、尖锐单调条件、矩误差包络，以及常率 renewal 计数的 entropic 推导，在文中适用条件下成立。** 已有 ROG 记录支持 128 个固定生成案例及一个预定反例的有限 CPU/F64 资格，训练步数为 0。全部八项 manifest 条目、四项源码 freeze、结果源码散列和 receipt 的两条 SHA 绑定一致；SUMMARY 与完整原始案例汇总一致。[理论][theory] [原始结果][qualification] [回执][receipt]

需要保留两个有具体证据的发现：

| 级别 / 身份 | 固定位置 | 结论与影响 |
|---|---|---|
| **P2，新确认的数值 API 边界缺陷** | moment_risk.py L48–64，尤其 L58、L63；调用入口 L67–77 | 二分中点直接计算 (lo+hi)/2。合法有限大数输入可使和溢出，而精确根及两个端点都有限；默认 F64 处理下可返回非有限 value/residual。详见 §6。当前 128 例均在较小数值域，不能覆盖或否定这个缺陷。 |
| **P2，继承的固定版本文稿缺口；工作区已独立修复** | 固定 17bc 的 STOCHASTIC_RENEWAL_LIFT_ZH.md L190 | 17bc 中 lift 仍与 359ec 字节相同，保留“输入路径独立于噪声即可”的不足表述。工作区联合外生修复已经关闭该工作区 SHA 的 P2，但不能追认为 17bc 已含修复。新增常率 entropic 公式自身不依赖该错误的随机输入推广；随机输入接口必须引用正确条件。详见 §5。 |

未发现上述有限案例的汇总伪增、训练结果冒称或 entropic 实数公式错误。这里的发布结论允许如实发布有限证据及开放缺陷，不支持宣称数值 API 已覆盖全部有限 F64 输入、一般 NDU 已双矩闭合、随机网络/七 cell 已完成最优训练或 RSI。[实现][code] [增量说明][delta]

## 2. 实际原始证据身份

下列内容均从 17bc 的 Git 对象读取，散列在本轮重新计算。前九项相对目录为 experiments/multimodal_output_portfolio/moment_ndu_risk_20261229。

| 文件 | 字节数 / 行数 | SHA-256 |
|---|---:|---|
| moment_risk.py | 5880 / 138 | a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec |
| qualify.py | 6773 / 122 | 50cbf3d02aafc1bb08415add96df6e1768e9e3562c293a1d1f8d02d53a1214db |
| THEORY_ZH.md | 7075 / 139 | a27b67a84d043ef188217e893a99ef5ffb2139bb3447ea678390e790b5c5a1be |
| PRE_RUN_PROTOCOL.json | 902 / 23 | 0db8f0c22546727e50397dcd7a06bd8e820541a9c9f1b8c5171d4a9ece260301 |
| SOURCE_FREEZE.json | 995 / 30 | b4503061f475587c5c19057987142d9d60636822cf8745eb7f48f418fe231cb0 |
| SUMMARY.json | 1967 / 45 | 8c7de26d91cc52cf62bda54902d3b64493e52e9dd427df309e5a39afe56080c4 |
| RUN_RECEIPT.json | 1117 / 44 | 497eb699491ea8f902fa6c5c5f3228952cfa5b7f8dc70bf61886b7216b010b15 |
| results_rog_v1/QUALIFICATION.json | 73029 / 1957 | f4dd6967b874b4a370f780314aaa37bbf3bcc94570c59de12578e78f26630884 |
| ARTIFACT_MANIFEST.json | 2159 / 79 | f2d1a68e35cf1415cc4be710c19092989b1f55f11a634b3d8dfbcd52fcdac6ae |
| research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md | 3354 / 68 | 740bc647080ca8de7a875d213c11ab314e1c5e7ca02b59fa855152eb07707775 |
| research/hcsn_rollover_theta_20261229/LATEST_MOMENT_NDU_DELTA_ZH.md | 8768 / 88 | 3fca9e8eb3f6a1d7d740077a0d685e2f7d36b305b82718feb2356cc54adf58a5 |

核心 Git blobs：moment_risk.py 为 eb373c5b6d36abbc1455fe8d3166cdabf33b6acc；qualify.py 为 49b456079671f87cc1a71967d8486d23702bf3b7；完整 QUALIFICATION 为 eb404c02402ee376d06ca1ea99a9440738742c74；entropic note 为 c5666690842d5184fb45fc4e064e3504957757f4。

补充核验的桥接依赖均位于 experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229：finite_control.py SHA-256 为 640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261；THEORY_ZH.md 为 e42bfd1bc6e735aafd0a55bf4e0b9a691b5525e0ab6908b2f393e27689392334。[桥接源码][bridge-code] [桥接理论][bridge-theory]

ARTIFACT_MANIFEST 的八个条目的 bytes、lines、SHA 全部匹配实际 Git 对象。SOURCE_FREEZE 的四个条目也匹配；RUN_RECEIPT L42–43 对 freeze 和完整结果的绑定匹配；QUALIFICATION L1953–1955 对两个 Python 源的绑定匹配。没有把 manifest 的自述当作独立实验执行。[manifest] [freeze] [receipt] [qualification]

## 3. 理论及实现的一致性

### 3.1 完整创新、凹性与坐标不变性

固定有限 law，p_i>0、和为 1；完整中心化创新有 N−1 个方向且协方差 Σ 正定，则 Y−m=ΞZᵀ，直接平方取期望得 v=ZΣZᵀ。标准化 Σ=ΔI 时 ||Z||²=v/Δ；非正交变基 Ξ'=ΞA 后 Z'=ZA⁻ᵀ，保持的是 ZΣZᵀ，而非任意新坐标下的 Euclidean 范数。[theory] L7–35。

在 Δ>0、ρ≥λ≥0、β≥0 下，

\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\qquad
H'\ge 1+\Delta(\rho-\lambda)>0.
\]

H 凸且满射；逆函数递增、凹，Lipschitz 常数 C=[1+Δ(ρ−λ)]⁻¹。所声明 driver 因而精确化为

\[
T(Y)=H^{-1}\!\left(m+\Delta r-\beta\Delta
 \bigl(\sqrt{1+v/\Delta}-1\bigr)\right).
\]

加权中心化映射线性，sqrt(1+v/Δ) 是增广范数；内层为凹函数，递增凹逆函数的复合仍凹。ρ=λ 时 C=1，不能称严格收缩。若原创新不完整，额外正交余项的方差不能被悄悄纳入原 Z-driver；理论 L129–135 已明确这一目标变化。[theory] [code] L27–36、67–91。

from_moments 的 penalty 使用等价的有理化形式 βΔ(v/Δ)/(sqrt(1+v/Δ)+1)，避免小 v 时直接相减。inverse_h 的实数夹逼区间符合 0≤logcosh(u)≤|u|，64 次二分的实数算法方向正确；这不消除 §6 的 F64 中间溢出。[code] L48–77。

### 3.2 两类单调域和 D=4 的来源

固定 p、Δ、r，解析梯度为

\[
\partial_{Y_i}T=
\frac{p_i}{H'(T)}
\left(1-\frac{\beta(Y_i-m)}{\sqrt{1+v/\Delta}}\right).
\]

由 v≥p_i(Y_i−m)²/(1−p_i)，全空间逐坐标单调的必要充分门槛为 βsqrt(Δ)max_i sqrt((1−p_i)/p_i)≤1。在 osc(Y)≤D 的凸域中，门槛变成

\[
\beta\max_i\frac{(1-p_i)D}
{\sqrt{1+p_i(1-p_i)D^2/\Delta}}\le1.
\]

一高、其余相等的构造给出尖锐性；门槛严格越界时可在域内取得负偏导。满足门槛时偏导非负且和为 1/H'(T)，才可得到对应域内的 sup 范数 C-Lipschitz 界。代码计算两个 factor，但 evaluate 不自动执行策略 admission；这一分工已在模块说明及增量说明中明确。[theory] L37–78；[code] L94–105；[delta] L19–29。

D=4 的论证确实依赖原两日期桥接：校准输出及 one-hot 目标在 [0,1]，终值为负平方损失，G∈[−4,0]；晚期揭示 J 后无新随机创新，Z=0。B≤2、服务价格 .15 时额外成本≤.3，隐式右端在 [−4.3,0]。默认 Δ=.5、ρ=.4、λ=.15 下 H(−4)≤−4.5<−4.3，故晚期效用亦在 [−4,0]。[bridge-code] L118–153、210–215；[bridge-theory] L14–22、44、96–115；[theory] L80–90。

这不是 arbitrary output_table、任意服务价格或无限多期的范围证明；桥接可接受有限外部输出表并不自动证明该表在 [0,1]。β=.45 的新 factor 比较也没有修改既有桥接 β=.3 或 admission gate。

### 3.3 矩误差和抽样独立性

在 |Y|≤M、固定条件 law 下，先将 m̂、q̂ 投影到 [−M,M]、[0,M²]，再取 v̂=max(0,q̂−m̂²)，有

\[
|\widehat v-v|\le\varepsilon_q+2M\varepsilon_m.
\]

风险项对非负 v 的导数不超过 β/2；逆映射的 C-Lipschitz 性给出

\[
|\widehat U-U|\le C\left[(1+\beta M)\varepsilon_m+
 \frac{\beta}{2}\varepsilon_q+\Delta\varepsilon_r+\varepsilon_H\right].
\]

这是实数中的误差传播；ε_H 是近似隐式方程残差，不能用一个样本残差代替全部矩误差或统一 F64 舍入预算。[theory] L92–114；[code] L108–126。

L 个预先固定 context、每个 context 内 n 次来自相应 law 的独立有界抽样，Hoeffding 的两个双侧事件及有限并集给出文中 log(4L/α) 常数。不同 context 之间无需独立；每个 context 内的独立性、真实幅度界和预先固定的集合不能删除。该结果不覆盖同一批数据上自适应训练的任意 critic 或全部未见状态。控制改变 law、奖励或 Δ 时，固定 Y 的偏导也不是参数总梯度。[theory] L47、116–127；[code] L129–138。

## 4. 已有执行究竟做了什么

实际证据记录为 ROG durable job **1a2c0e4b648-49c7-13985**：state=succeeded、exit_code=0、非 timeout、非取消、无自动重试，output_complete/output_durable=true；stdout 记录 560 bytes、stderr 0 bytes，回执称日志完整未截断。本轮没有访问该远端进程，只核对已保存的回执与结果。[receipt] L3–43。

环境为 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3，CPU / float64。资格函数计时 0.14631642399763223 秒，位置在写 JSON 和计算源码散列之前；不是端到端服务时延、加速比或 GPU 执行。[qualifier] L20、98–115；[qualification] L4–9、1946。

执行与计数边界：

- 128 个固定生成案例；事件数 3/5/8/13 各 32 个；Δ=.05/.5/1 分别 43/43/42 个。所有 128 个 stored row 的七项通过判据均成立，逐项重新汇总与 SUMMARY 一致。
- β 按每个案例 p、Δ 的预设公式选到 global factor=.7；原始 β 范围约 .0986084–2.1039455，不是 128 例全部共用 β=.3 或 .45。收益随机生成于 [−4,0]、即时 reward 于 [−.2,0]。
- 另有一个预定单调性反例，其四个判据均成立。这里的 passed 表示成功复现“域外单调性失败”，不能改写为全局单调性通过。
- Hoeffding example 只计算 M=4、n=10000、α=.05、L=36 的公式值；没有执行 36×10000 次抽样、没有训练 critic，也没有通过抽样观测置信覆盖率。
- PRE_RUN_PROTOCOL 的 training_steps=0 与实际资格源码相符。此次没有 actor/allocator、神经 critic、自然媒体、HCSN 全系统或 foundation model 训练。[protocol] [qualifier] L19–105。

| 原始结果指标 | 本轮从全部 128 行重算的汇总 |
|---|---:|
| 最大 matrix_root_difference | 5.773159728050814e−15 |
| 最大 variance_identity_error | 1.7763568394002505e−14 |
| 最大 complete_reconstruction_error | 1.4432899320127035e−15 |
| 最大 gradient_error | 7.043016864161089e−11 |
| 最小 minimum_gradient | 0.014756519907174094 |
| 最大 implicit_residual | 8.881784197001252e−16 |
| 最大 moment_estimate_value_error | 0.001904297390846743 |
| 最小 moment_error_budget−实际值差 | 0.0007666922073204252 |

SUMMARY 中的全部 maxima、最小余量、environment、elapsed、counterexample、limitations 和 source_sha256 均与完整结果一致。本轮所做的是保存数据的算术核对，不是再运行资格。[summary] [qualification]

预定负对照为 β=.45、概率 (.35/4)×4 与 (.65/4)×4：global factor=1.027566473345086>1，D=4 factor=.8711352261724243<1；osc(Y)=20 时稀有高收益坐标梯度为 −.001525698979668884，提高该坐标 1e−4 后值降低 1.525702018057018e−7。这个真实失败被保留，且明确处于 D=4 域外。[qualifier] L79–94；[qualification] L1933–1939。

参考实现的独立性有明确层次：完整加权特征空间、非正交变基、实际协方差解法，以及 SciPy Brent 与被测矩求值/二分是不同计算路径；但参考根调用同一个 driver.h，有限差分也调用同一个 evaluate，输入概率验证函数共享。因此可以称“独立矩阵/求根路径交叉核对”，不能称整套目标函数、数据和软件栈完全独立的 oracle。[qualifier] L25、32–51。

SOURCE_FREEZE 的 qualification_executed=false 是执行前快照，不能据此否定随后保存的成功结果；反过来，freeze、Git 提交和散列也不独立证明不可回写的事前登记。协议声明的 1 CPU thread、512 MiB、30 秒预算在此回执中没有 launch/resource enforcement 字段，本审计不额外认证实际资源限额。每行没有保存完整 p/y/reward 数组，其身份来自固定源码、seed 与所记录环境，不能说已逐字核验全部原始输入数组。[freeze] [protocol] [receipt] [qualification]

## 5. Entropic note 与联合外生修复的兼容性

### 5.1 常率公式正确

固定 0≤h≤1、ρ>0、T≥0，初态 R0~Bernoulli(a0) 与整对未来 Poisson 驱动独立。由 N_T≤P_T、P_T~Poisson(T)，每个有限 η≥0 的指数矩有限。按 ready/inactive 列向量的倾斜生成矩阵

\[
A(z)=\begin{pmatrix}-h&\rho\\zh&-\rho\end{pmatrix}
\]

与发放加计数方向一致。令 s=h+ρ、δ=e^η−1、D=sqrt(s²+4hρδ)，矩阵指数给出的 cosh/sinh 形式正确。[entropic] L5–28。

取 λ=2hρδ/(D+s)=(D−s)/2，q=(hδa0−λ)/D，代数展开确实得到

\[
M_T=e^{\lambda T}\bigl[1+q(1-e^{-DT})\bigr],\qquad
\log M_T=\lambda T+\log1p\!\bigl(q[-expm1(-DT)]\bigr).
\]

q≥−λ/D>−1/2，所以实数对数参数为正；h=0、T=0、η=0 的退化值为 0。[entropic] L24–46。

Cη=log M_T/η 的零点延拓是 E N_T；Taylor 的二阶系数为 Var(N_T)/2。Jensen 和 Poisson 支配给出的 E N_T≤Cη≤T expm1(η)/η 正确，不把 EN_T≤T 错写成 N_T≤T。恢复率 ρ=.5 与 moment driver 折现 ρ=.4 的符号复用也已明确区分。[entropic] L5、48–62。

a0=0、小 T 时 log M_T=(hρδ/2)T²+O(T³)，说明稳定形式仍有 O(T) 项相消。正文准确保留了小 T、η 大导致 expm1/中间乘积不可表示、退化分支导数等数值边界，没有宣称全域 F64 实现资格。此 note 是数学新增，无新执行；旧 1195 项资格没有覆盖新 entropic 实现，因为该实现尚未加入。[entropic] L7、64–68。

### 5.2 版本和联合条件必须分开

固定 17bc 的 lift 文件 SHA-256 仍为 **90aa4958b648291e785e342ff3f12a75b446763f74719adea17364ea03741a9f**，与 359ec 字节相同。其 §5 L190 仍只写完整输入路径与噪声独立，未加入已经审阅的联合初始信息条件。[fixed-lift]

工作区修复正文 SHA-256 为 **b68dd81b2e6ce12667dea2800c7773a7877a1abfa51cbe7383a26995246f4ec7**，修复审阅报告为 **0b80c92d473509bfd240c9182fe8760c1fd6bb854420c3573d34b1ab293e81dc**。这些是上一轮已核验、此次复核散列仍一致的工作区对象；不属于本报告声称固定读取的 17bc 内容。[修复审阅][exogeneity-fix]

随机输入推广应采用修复后的充分条件

\[
(R_0,B_0,\text{完整外生输入路径})\perp(\Pi,Q),
\]

且 Π、Q 相互独立；或直接要求加入完整输入 sigma 代数 G 及初态信息的扩大滤过仍保留原补偿与可预测性。初态允许与输入相关，条件初值须用 E[R0|G]、E[B0|G]。数学条件化不提供控制器未来信息。常率确定 h 的 entropic note 与此兼容，因为它不使用“两个边际独立便足够”的随机输入论证。

条件于随机外生路径，可以讨论条件 PGF/倾斜系统；无条件指数矩需再取外层期望，不能把条件 entropic 值直接平均后等同于无条件 log MGF，也不能把 h 或初态替换成无条件均值。新的 moment 代换本身是给定 law 的代数恒等式，不为 stochastic lift 提供额外独立性或均值闭合。

### 5.3 计数收益仍有开放边界

常 h>0、ρ>0、T>0 时 N_T 支持无界，虽由 Poisson 支配具有有限矩，也不能令 M=T 或套用 D=4 / 有界 Hoeffding。对 Y=N_T、β>0，所声明全方差 T 的方向导数在足够高计数尾事件上可为负，因此不能直接继承全域单调 Bellman 资格。[delta] L52–66。

有界读出或合并尾部的截断可以成为后续明确定义的目标，但必须另计目标偏差；本包没有实施此连接。一个精确 entropic 计数指标也不等于任意非 entropic NDU 的双矩闭合，更没有给出随机 B/N 联合效用、动作改变 law 时的训练梯度或最优策略。[entropic] L7、68；[delta] L54–66。

## 6. 新确认缺陷：有限输入仍可在二分中点溢出（P2）

定位为 moment_risk.py L58 和 L63；from_moments L67–77 只要求 mean/variance/reward 有限、variance≥0 并检查 variance/dt，没有对 inverse_h 的非有限返回值拒绝。[code]

静态构造，不执行实验：使用默认 Driver(dt=.5,rho=.4,curvature=.15,beta=.3)，mean=1.5e308、variance=0、reward=0。所有入口条件成立，penalty=0；a=1.2、b=.075，两个夹逼端点分别约 1.176470588235294e308 和 1.25e308，都在 F64 范围内，真实唯一根也位于该有限区间。

然而源码先计算 lo+hi，约 2.42647e308，超过 F64 最大值，首个 mid 因而为 +inf。默认浮点处理下 H(+inf)=+inf，比较分支把 hi 置为 +inf；随后中点和最终 u 持续为 +inf，L64 返回非有限残差。函数没有在返回前拒绝这种状态。这是直接由源码运算顺序与 IEEE F64 范围得出的确认缺陷，不是本轮声称执行出来的观测。

该例的精确答案可表示，故不能仅用“输入本身不可表示”解释。已有 [-4,0] 随机案例通过仍有效，但资格不涵盖这个入参边界。后续若修复此 API，可采用同号夹逼端点的避免求和溢出中点，并在返回前检查值/残差有限；任何修复和新增边界资格应单独执行、绑定新源码。本轮不修改代码，也不将其作为既有通过记录。

## 7. 最终范围与原报告保留

本增量为研究层增加了可检验的特定风险计算接口和常率计数数学指标。它支持把完整有限创新的风险值改写为均值/方差计算，在明确单调域、误差预算和固定 law 下继续审查；没有完成双 critic 训练、采样事件反向传播、七种 cell 的集成证明、全模型最优性或 RSI。

原固定审计 STOCHASTIC_PORTABILITY_INCREMENT.md 的 SHA-256 仍为 21176b39baa78cfccb9500b9470880a79626e746f8187dd800ff7b6eba116183；原修复审阅 STOCHASTIC_EXOGENEITY_FIX.md 的 SHA-256 仍为 0b80c92d473509bfd240c9182fe8760c1fd6bb854420c3573d34b1ab293e81dc。二者保持字节不改。本报告中所有 ROG 成功和数值结果均为固定上游已有记录的独立只读核验，不是本 root 新执行。

[theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/THEORY_ZH.md
[code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk.py
[qualifier]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/qualify.py
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/SUMMARY.json
[qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/results_rog_v1/QUALIFICATION.json
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/RUN_RECEIPT.json
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/PRE_RUN_PROTOCOL.json
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/SOURCE_FREEZE.json
[manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/ARTIFACT_MANIFEST.json
[entropic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md
[delta]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/LATEST_MOMENT_NDU_DELTA_ZH.md
[fixed-lift]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md
[bridge-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py
[bridge-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md
[exogeneity-fix]: STOCHASTIC_EXOGENEITY_FIX.md

