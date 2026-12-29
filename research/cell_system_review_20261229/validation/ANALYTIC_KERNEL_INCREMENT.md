# 已知解析目标正权重编译与 CI portable 修正：固定增量审阅

审阅日期：2026-12-29。固定源提交为 79313411f9a102007b3eabbcbe57c38ea6cd6231，比较基线为 613d138b3ffeaf1e316ef00050c392cf33efefb9。Git 对象确认两者间共 51 个变化文件；本报告审阅用户指定的 13 个文件/差分，只为核对执行身份与门的实际含义补读直接 runner、生产 retention gate、旧 lock、R4 归档、失败 ZIP 和 R5 保存结果。dynamic portfolio 的另一组文件不在本报告范围。

本轮通过固定 Git 对象读取源码、JSON 和 ZIP 内既有记录，仅做哈希、字段、字节身份与源码数学核对；没有导入执行候选模块，没有运行测试、拟合、积分、编译或新实验。唯一写入为本报告。以下通过数均为上游保存执行的证据，不是本 root 新执行。

## 1. 结论

**未发现需要阻塞本次已声明研究范围的数学或实现缺陷。** 正谱的充分条件、固定率库上的权重构造、归一化误差因子、两项质量转移以及 materialized F64 锚点门相互一致。CI portable 修正保留了生产门和旧失败证据，替换了原三个负控制中不成立的跨后端舍入假设。

| 审阅点 | 判断 | 必须保留的边界 |
|---|---|---|
| 解析密度与正权重 | 数学成立；固定实现与公式对应 | 一般参数族给的是充分正性域；实现仅支持固定 α=1/20、τ=1/5、151-rate 库。 |
| 边界匹配 / anchoring | 保持两个旧离散输出，实际漂移门确实检查物化候选 | 不是精确连续目标的两个强制边界条件，不是逐位相同，也不是任意输入/导数/轨迹保持。 |
| 全时间误差 | 理想实数 C0 绝对误差证明成立 | 约 1.42444e−6 的尺度不是完整 F64 全输入界，也不能沿用旧选格 1e−6 为新目标误差上限。 |
| 原失败 CI 与 R5 | 负控制修复有依据，原失败、源身份、独立 norm gate 均保留 | 本地 R5 42/42 不能改写原 CI 的 39/42，也不证明所有后端或当前提交远端 CI 成功。 |
| 当前资格层级 | 保存结果与固定来源 SHA 一致 | 没有由此得到未知语义学习、基础模型训练优势、BP 全面替代或 RSI 闭环资格。 |

没有发现新增 P0/P1 问题。本报告没有要求添加可选扩展来改变上述结论；尚未核验的远端运行与完整 F64 全域界应保持未声称。

## 2. 固定源与产物身份

以下 SHA-256 均由本轮读取固定提交中的 Git blob 字节计算。每个链接固定到同一提交；不能以移动 main 的同名文件替代本表。

| 固定路径 | 行数 | SHA-256 |
|---|---:|---|
| [tools/hcsn/analytic_target_20261229/compiler.py][S0] | 135 | bae4d9c77ac05e39944a0fb90a0506ee2585014397065c98bc61f01ed6fff545 |
| [tools/hcsn/analytic_target_20261229/qualify.py][S1] | 199 | 41260be11e2f0e57d6d16872878ed28d4ffc9bf642fec733aa8f3053010d89f7 |
| [tools/hcsn/analytic_target_20261229/README.md][S2] | 104 | 8694c1e5829ebc74c1e85e44f41fa279ccf590cb3935a10d9fd21ddf1cfb8bce |
| [tools/hcsn/analytic_target_20261229/RESULTS.json][S3] | 7147 | 91013c6d1c49a4d47481067af4590646fc2cb9504d319c6516209ba1ead21822 |
| [tools/hcsn/analytic_target_20261229/FROZEN_BANK.json][S4] | 315 | f8e90262a2460675dff4d9310c072baa9af0772aa1abfcd855082ca7ecc20d10 |
| [tools/hcsn/analytic_target_20261229/SOURCE_MANIFEST.json][S5] | 14 | 883cc2492bcf41486b7ccb57c0be2cf681047cf8c68f575ef6b59ef691c3b70b |
| [tools/hcsn/analytic_target_20261229/SHA256SUMS][S6] | 6 | ad348f093396d485a30d3a1e5754e1a51cdc6a3dd6a1d68064d8d4f56e83afe9 |
| [research/hcsn_rollover_theta_20261229/ANALYTIC_TARGET_POSITIVITY_ZH.md][S7] | 377 | 403963e8c657e0d06bc1c6f3260a6c701b08c46501ee67765963139c1f6379be |
| [research/hcsn_rollover_theta_20261229/ANALYTIC_AND_POLARITY_REVIEW_ZH.md][S8] | 78 | 9df2ec0fd0b55f13247aa322a339849333f579d0bcb3d932ebe3e491788ad947 |
| [research/hcsn_rollover_theta_20261229/ci_qualification/CI_PORTABILITY_REVIEW_ZH.md][S9] | 51 | 043fe53056baebc9d4480ad153b08044566b849b580470ecbfa1cb1aff88550e |
| [research/hcsn_rollover_theta_20261229/ci_qualification/FAILED_CI_52471737049.json][S10] | 57 | 2fbaab03e4dbe66ce1b32051a29c4678085082424206436873dc12817a665707 |
| [tools/hcsn/theta_memory_20261229/qualify.py][S11] | 303 | 2c5d93199cb2d0a514debf2f84d8b5ba8d808fd8b4a44f8dbbc4f77b1add7e5b |
| [.github/workflows/hcsn-numerics.yml][S12] | 60 | 703f93cbbefa79fa697f402124a15f99f3dbcabc46f486aafe01bb64ad102c47 |

本轮逐项验证 SHA256SUMS 中六个条目全部相符；SOURCE_MANIFEST 的三个 source_sha256 与 RESULTS 的同名字段及真实 blob 相符，result_sha256 也相符。FROZEN_BANK 的 151 个 rates、151 个 baseline_weights 和旧锚点均与 SHA 为 8dc8cb5c5488c133e44345cdc64149643386800122e9b9377d5cf101428a5675 的旧 SELECTION.lock.json 一致。这里是内容身份核对，不是不可回写登记或独立第三方执行认证。[S4]；[S5]；[S6]；[LOCK]

主要补充证据的固定身份：

| 工件 | SHA-256 |
|---|---|
| 原失败 CI ZIP，40450 bytes | ac14e3ae33078417e0ad0b741504972a5fc7280449af1f06d31999246a03fac0 |
| ZIP 内 SUMMARY.json | ffe627e70233a3aa81b11a61996b2b508307acc47df0ae8c05031464156fc1a6 |
| ZIP 内 theta_memory.json | 1b5a6c6ee77be4c076dad5a5dfb0425c26fe9b02d296aa321b43c9797387340f |
| 保留的 qualify_revision4.executed.py | f99a5d9af56735317c7923f56de9679af617c6e70479ef4c5b81b2ef0503116b |
| RESULTS.portable_v5.json，16332 bytes | 8161b5db489e3adf812297dc6c68c56679dd6cbf9f72864d024bb71c71e43491 |
| 未变的 theta_memory/memory.py | e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b |
| 当前直接 runner：qualification_20261229/run_cpu.py | e5200328801d0191009446b221e33bb2193377182110d6eab612173d7f328bb1 |

[ZIP]；[R4]；[R5]；[MEM]；[RUN]

## 3. 解析正性构造：条件与公式一致

### 3.1 正谱不依赖有限节点扫描

对 α≥0、τ≥0，定义

\[
f_{\alpha,\tau}(t)=e^t\operatorname{erfc}(\sqrt t)
+\alpha\frac{t(t-\tau)}{(1+t)^3},
\qquad t\ge0.
\]

相应密度为

\[
\mu_{\alpha,\tau}(\lambda)
=\frac{1}{\pi\sqrt\lambda(1+\lambda)}
+\alpha e^{-\lambda}
\left[1-(\tau+2)\lambda+\frac{\tau+1}{2}\lambda^2\right].
\]

逐项 Laplace 积分分别给出 1/(1+t)、−(τ+2)/(1+t)^2、(τ+1)/(1+t)^3，合并为 t(t−τ)/(1+t)^3；修正密度总质量为零。这与文稿的基密度表示、总质量 1、f(0)=1 及 f(τ)=r1(τ) 一致。τ=0 时两个时刻重合，文稿已明确不能算作两个独立约束。[S7] L14–58。

令 Pτ 为括号中的二次式。配方给出其最小值

\[
-\frac{\tau^2+2\tau+2}{2(\tau+1)}.
\]

对 q(λ)=sqrt(λ)(1+λ)e^−λ，有

\[
\frac{q'}q=\frac{(1-\lambda)(2\lambda+1)}
{2\lambda(1+\lambda)},\qquad \max_{\lambda>0}q=2/e.
\]

因此

\[
\frac{\mu_{\alpha,\tau}}{\mu_0}
\ge1-\frac{\alpha\pi}{e}\frac{\tau^2+2\tau+2}{\tau+1}>0
\]

在文稿声明的严格充分域内成立；没有声称必要条件。固定参数给出 P=1−11λ/5+3λ²/5、min P=−61/60，以及全谱下界 c0=1−61π/(600e)≈0.8825010527712562。这个下界来自实数推导，不能与有限节点最小比值 0.8979417011701626 混为同一证据。[S7] L60–99；[S3] construction。

正密度允许在 t>0 对积分求导，故严格完全单调；起点一阶导数趋于负无穷，文稿给出的高阶渐近也与基密度尾部一致。没有把 t=0 连续误写成起点可微。[S7] L101–134。

### 3.2 实现确实编译固定目标，没有拟合路径

compiler.py L21–33 重建旧网格；L94–100 要求传入 rates 与旧权重逐项等于该网格。L101–106 计算旧权重乘密度比并重新归一化；这在理想实数中等于 qj=bj·dj、vj=qj/sum(q)。生产文件没有 SVD、最小二乘、自动微分、训练循环或按结果搜索节点的调用。[S0]

density_ratio 的两个根 (11±sqrt(61))/6 与系数 0.03π 恰好重写了 0.05π·0.6 倍的因式分解。使用 log-amplitude 避免大 rate 下 polynomial×exp 的 inf×0；在根处 log(0)=−∞ 对应零修正，而最终仍检查 ratio 有限且严格为正。资格脚本另用直接多项式核对冻结网格；保存的最大差为 0。[S0] L36–51；[S1] L89–92；[S3] checks。

这是已给定目标、谱和率库的显式编译。它没有从未知数据推断目标或谱，也没有实现文稿的一般 α、τ API。对 NumPy 等环境采用精确数组身份比较，使“可接受的固定输入”与具体构造环境有关；现有跨环境结果不能由这一源码检查自动推得。

## 4. Anchoring 的真实含义与实际门

### 4.1 实数转移条件

预定选择最接近 0.1、10 的 rate，平局取首项；固定库中得到索引 69、81，而非扫描误差后择优。令 t*=0.2、λL<λH，

\[
D_*=e^{-t_*\lambda_L}-e^{-t_*\lambda_H}>0,\qquad
\eta_*=\frac{K(t_*)w^0-K(t_*)v}{D_*}.
\]

将 vL 增加 η*、vH 减少 η*，理想实数中同时保持总质量和旧离散值 K(t*)w0。其他权重已正时，该两项转移严格保正的充要条件是 −vL<η*<vH。没有用连续目标完全单调来替代实际容量条件。[S7] L253–287。

文稿进一步给出

\[
|\eta_*|\le(\epsilon_0+2E)/D_*,
\qquad
v_i\ge \frac{c_0h}{\pi\cosh(x_i)(1+E)}.
\]

推导使用该目标在 t*=0.2 与原连续核相同、旧归一核误差≤ε0，以及新未归一误差≤E；不能无条件移用到任意保留时刻。对声明配置，保守的 |η*|<3.75e−6 与两个权重均>1/500 足以给出理想转移的正性余量。[S7] L289–330。

### 4.2 F64 门检查的是实际候选

生产代码先物化 candidate，再调用 admit_candidate，检查形状、有限性、全部权重>0，以及两行 K(0,0.2) 的最大实际输出漂移≤1e−12。分母无正 leverage、候选不正或锚点漂移超限都会明确拒绝；未见 clip、重选节点、自动放宽容差或结果驱动搜索。[S0] L59–74、L107–118。

固定结果如下，均取保存的正式两行矩阵口径：

| 项目 | 保存值 |
|---|---:|
| rate L / H | 0.08531259635475832 / 11.721598482850826 |
| F64 η | 4.719538700379534e−9 |
| 旧锚点 t=0 / 0.2 | 1.0 / 0.6437883065021563 |
| 新锚点 t=0 / 0.2 | 1.0000000000000004 / 0.6437883065021563 |
| 最大实际锚点漂移 | 4.440892098500626e−16 |
| 最小最终权重 | 2.7209419252881693e−8 |
| 权重 sum | 1.0000000000000002 |
| 相对旧权重的实际更新 L2 范数 | 0.010621600213080546 |

[S3] L205–280；[S2] L36–52。本轮检查了保存权重的 151 项身份，除 69、81 外最终权重与 unanchored 权重逐项相同；未重新求解或运行候选。

因此“匹配”的正确表达是：**保留两个旧离散输出，F64 物化后通过声明容差。** 连续精确目标在 0.2 的 F64 求值约为 0.6437882721321624，与旧离散锚点不同；转移没有消除旧库在该点的原逼近误差。0 时刻的几个 ulp 差异也说明不能声称逐位保持。独立一维 dot 与正式两行矩阵末位差异已分开记录。[S7] L341–371。

更新范数仅被计算并记录，该新接口没有配置范数上限门。独立审阅文稿 L42 的“检查更新范数”必须结合其 L60 的明确限定阅读，不能转述为额外 trust-radius admission。它也不是自由边界/smooth-pasting 证明、任意时间点的相等约束或高阶导数匹配。[S8] L32–60。

## 5. 新目标的全时间实数界与有限 F64 证据

条带 A=π/6 内，Re(exp(2z))≥exp(2x)/2，基密度项每侧 L1 范数≤sec A，修正项每侧≤1.02。因此新目标的无限梯形误差项为

\[
T_q=\frac{2\sec A+2.04}{e^{2\pi A/h}-1}.
\]

两侧已经计入分子，未重复乘 2。实轴有限窗口两尾分别为

\[
D_b=\frac{4h}{\pi}\frac{e^{-(N+1)h}}{1-e^{-h}},
\qquad
D_e=h(0.38+C_R)\frac{e^{-2(N+1)h}}{1-e^{-2h}},
\]

其中 CR 的三项最大值常数与文稿相符。令 E=Tq+Db+De，则未归一新核 Q 的全时间误差≤E。正性给 S=Q(0)>0、0≤Q(t)/S≤1，从而归一误差≤2E；不需要额外 (1−E)^−1。转移只增加至多 |η*|，最终理想实数界为 2E+|η*|。[S7] L153–251、L281–287。

该推导直接作用于新密度，没有错误地将旧误差乘一个 density-ratio 上界。compiler 中 1e−6 仅固定旧网格参数；新目标约 1.42444e−6 的实数界不能改称同一个 1e−6 保证。JSON 代入 F64 η 的 1.4244390421717849e−6 已标明仅作尺度求值，未覆盖 exp、rate、归一化、加法、矩阵求和及 η 的完整浮点误差链。[S0] L10、L21–33；[S7] L369；[S3] L7129–7138。

保存的 37 项资格是独立名称的 37 个 checks，全部为 true；本轮只核对记录与源码，不重新执行：

| 保存证据 | 数值或身份 | 可以支持的结论 |
|---|---|---|
| 已知目标固定网格 | 0 加 logspace(−12,12,2001)，共 2002 点 | 有限 F64 误差检查，不是未知数据泛化 |
| 最终候选最大绝对误差 | 1.1951139022858825e−7，峰值点 t=1e−12 | 该保存网格上的误差 |
| 最终候选 MSE | 1.232912784919609e−14 | 该网格平均误差 |
| 原 baseline 对新目标最大绝对误差 | 0.006719981654247753 | 同一保存网格上的对照 |
| 13 个独立正密度积分 | 最大目标差 6.661338147750939e−16 | 独立公式路径的有限数值一致性 |
| 最大求积器误差估计 | 6.028155399666822e−14 | 求积器估计，不是区间算术证明 |
| 单独解析积分截断尾界 | 5.409172637881154e−18 | 对固定 s∈[−40,40] 窗口的尾部控制 |

[S1] L24–56、L93–130；[S3] fixed_grid、independent_density_integrals。本轮核对了数组长度和保存的最大值字段；没有新增时间采样、计算目标函数、重新积分或重评旧 train/validation/heldout。

独立积分重新写出整个正密度，不调用生产 density_ratio 或有限指数 bank；它仍是 F64 自适应积分，不是新机器证明。新网格在代码中只用于资格统计，没有反馈至节点、η 或权重构造。[S1]

长尾负对照真实保留：t=1e14 的相对误差为 0.9928336025397413，t=1e16 和 1e20 的保存相对误差为 1，最后有限库输出为 0。正有限指数和不能全局相对逼近代数尾部；起点导数奇性也排除将这项 C0 结果升级为含零点的全时间 C1/Hessian 保证。正权重不把原卷积端口自动变成单位 DC 低通；后者需独立动力学定义。[S3] L7073–7094；[S7] L101–134、L377。

## 6. 原 CI 失败与 portable 修正

### 6.1 原失败来源已经保留并相互吻合

FAILED_CI 记录 run 52471737049、job 162324806304、artifact 18124564358，执行 head 为 1466940fc26191200410096cf40a2a9f9c02e963。固定 ZIP 的 SHA 与记录一致；ZIP 内 SUMMARY 的 github_sha、环境与失败状态一致，theta_memory.json 为 revision 4、42 checked / 39 passed。[S10]；[ZIP]

该归档环境为 Python 3.12.16、NumPy 2.2.6、SciPy 1.15.3、Torch 2.7.1+cpu。原四个 Torch unittest 通过，HX renewal/readout 通过；三个 Theta 失败行恰为 1e12、1e14、1e15 尺度的 materialized retention controls，全部记录实际漂移 0、未拒绝。SUMMARY 的 all_sections_passed=false，没有被改写。[ZIP]

原 R4 的 K=[1,−3]、Θ=[3S,S]、Δ=[0.5,1/6] 并不保证每个 binary64/BLAS 后端在物化后出现非零漂移。实际后端漂移为零时，原生产门没有理由仅因该夹具的预设意图而拒绝。失败在负控制的跨后端前提，而非证据显示生产门忽略了已观察到的超限漂移。[S9] L5–9；[S10]；[MEM] L247–268。

保留的 R4 文件 SHA 与比较基线 613d 的 qualifier，以及原失败提交 1466940 的 qualifier 都精确相同，均为 f99a5d9a…0503116b。本轮实际比对了三个 Git 对象，未仅信任文稿说明。[R4]

### 6.2 R5 修复保留负控制强度

差分只为三个控制更换构造、引入 Fraction 独立参考，并将 qualification_revision 从 4 升为 5。新构造为 K=[1,−7]、Θ=[7·2^p,2^p]、Δ=[0.5,0.5/7]，p=43、46、49；同时要求实际 NumPy 漂移、分开舍入两个乘积的漂移、精确和一次舍入的漂移均超过门限，并要求原 production 函数按 retention 原因拒绝。[S11] L213–257。

| p | 分开乘积舍入漂移 | 精确和一次舍入漂移 | 保存的 NumPy 漂移绝对值 |
|---:|---:|---:|---:|
| 43 | −0.0078125 | −0.005859375 | 0.005859375 |
| 46 | −0.0625 | −0.046875 | 0.046875 |
| 49 | −0.5 | −0.375 | 0.375 |

[R5] L311–343；[S9] L13–21。以 p=43 为例，第二坐标的物化增量按其 binary64 格点成为 37/512，而第一坐标仍增加 1/2；精确差为 1/2−7·37/512=−3/512。再单独舍入乘积得到 −1/128，与记录一致。这是静态算术核对，不是本轮执行的新 FMA/NumPy 实验。

线性增量检查仍约 2.77556e−17，而物化漂移显著超限；因此没有靠放宽门限让控制转绿。两种参考覆盖此二项和的相关舍入方式，实际 NumPy 输出仍单独检查；它不是对所有硬件、BLAS 实现或任意 fast-math 的普遍证明。

独立 norm control 之后显式恢复原 K=[1,−3]、Δ=[0.5,1/6]，预算仍为 0.528。R5 保存 proposed norm=0.5270462766947299、actual norm=0.5287163848652697，并按原实际范数门拒绝。没有让新 retention 夹具改变该测试目的。[S11] L259–283；[R5] L344–351。

memory.py 在比较基线和固定提交间字节完全相同，其 retention_tolerance、max_update_norm 与 materialized candidate 校验没有变化。三项旧控制被三项更有判别力的控制替换，旧 R4 源码和失败 ZIP 均继续可审阅。[MEM]；[R4]；[ZIP]

### 6.3 不能将 R5 资格通过误读为旧拟合成功

保存的 R5 执行为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，本地 CPU F64，42/42；其源码 SHA 精确绑定固定提交中的 R5 qualifier 和未变 memory.py。[R5] L1–18、L525–528。

同一结果仍保留原未正则读出的 81 点反例：baseline heldout SSE=0.000559764022414708，edited heldout SSE=0.9458473568062479；heldout_quality_gate_passed=false、candidate_admitted=false。42 项资格成功包括正确识别该失败，不代表该候选通过质量门。[R5] L494–523。

解析构造 RESULT 记录运行前后 12 个旧文件 SHA 相同。本轮核对发现这些 SHA 在 613d 基线均相符；到固定 793 提交，仅 theta_memory/qualify.py 因 R5 升版不同，其余 11 个仍匹配。README 已在 L98 明确此时间边界，原“12 文件未变”没有被错误扩张为之后永不修改。[S3] L7101–7128；[S2] L96–98。

## 7. Workflow 的实际覆盖与当前证据边界

workflow 差分只新增 hx_opposed、analytic_target、theta_edit_selection 三组 path trigger 和 sparse-checkout 路径，共 6 行；没有移除已有 Torch/HX/Theta 任务，也没有变更数值依赖版本或生产门限。[S12]

本轮补读直接执行入口 run_cpu.py，确认当前 v2 runner 实际调用 hx_opposed 与 analytic_target；对 Theta 要求 checked=passed=42，对 analytic_target 要求 checked=passed=37 且 all_checks_passed=true。因此新增路径并非仅触发而不执行。不过 selection 路径提供锁与既有源数据，没有调用旧 selection 拟合/选择流程。[RUN] L30–49、L67–97；[S1] L66–88。

CI 仍固定 Python 3.12、NumPy 2.2.6、SciPy 1.15.3、CPU Torch 2.7.1，并在失败时保留 artifact。新解析构造及 R5 保存本地结果使用 NumPy 2.3.5、SciPy 1.17.0，故不能以它们替代固定 CI 环境的远端回执。本报告读取的证据确认了原 CI 失败与两个上游本地资格结果；未核验当前 793 提交的远端 CI 成功，也没有因此要求降门执行。[S12] L45–60；[S3] environment；[R5] environment。

| 证据 | 身份 | 可报告状态 |
|---|---|---|
| 原 GitHub CI | head 1466940…，run 52471737049，保留 ZIP | 原四项 Torch 通过；Theta 39/42；整体失败 |
| 新解析目标资格 | compiler/qualify/bank SHA 与固定源相符；RESULTS SHA 91013c6d…21822 | 上游保存本地 37/37；固定已知目标有限资格 |
| Theta portable R5 | qualifier SHA 2c5d9319…d7e5b；RESULTS SHA 8161b5db…43491 | 上游保存本地 42/42；旧质量负例未采用 |
| 本 root / 本审阅 | 固定 Git 对象只读审查 | 新执行数为 0，不新增任何测试通过数 |

该增量可记为 Theta/记忆读出方向的一个自洽研究原语：**已知正谱标量目标可以显式编译为固定库上的正权重，并通过两个旧离散锚点的物化检查。** 它没有扩张为未知语义目标生成、任意记忆保持、全模型表示学习、动态 portfolio 资格或七类 Cell/RSI 的整体完成；另一组 dynamic portfolio 文件应使用其独立审阅和执行身份。

[S0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/compiler.py
[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/qualify.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/README.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/RESULTS.json
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/FROZEN_BANK.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/SOURCE_MANIFEST.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/analytic_target_20261229/SHA256SUMS
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/research/hcsn_rollover_theta_20261229/ANALYTIC_TARGET_POSITIVITY_ZH.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/research/hcsn_rollover_theta_20261229/ANALYTIC_AND_POLARITY_REVIEW_ZH.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/research/hcsn_rollover_theta_20261229/ci_qualification/CI_PORTABILITY_REVIEW_ZH.md
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/research/hcsn_rollover_theta_20261229/ci_qualification/FAILED_CI_52471737049.json
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/theta_memory_20261229/qualify.py
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/.github/workflows/hcsn-numerics.yml
[LOCK]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/theta_edit_selection_20261229/SELECTION.lock.json
[ZIP]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/research/hcsn_rollover_theta_20261229/ci_qualification/failed_run_52471737049.zip
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/research/hcsn_rollover_theta_20261229/ci_qualification/qualify_revision4.executed.py
[R5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/theta_memory_20261229/RESULTS.portable_v5.json
[MEM]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/theta_memory_20261229/memory.py
[RUN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/qualification_20261229/run_cpu.py

