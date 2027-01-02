# 带噪目标下的 24 参数内部编译：稳定条件、拒绝与真实失效区

日期：2026-12-08。上游为 `math_work/coupled_boundary/` 的 strict 2+2 同步 QVI 层；本目录没有修改上游封存源码、参数或结果。

## 1. 结果先说明

**原精确编译的成功不能直接外推到带噪目标。** 原等式投影在本轮所有非零噪声 cases 都拒绝；严格保持旧 contexts 的无正则最小二乘在较大噪声下产生不合法的大参数改动。显式正则化和约束信赖域显著扩大了可执行范围，但收缩证书和旧行为保持都通过时，holdout 保真仍可能失败。

预注册 160 次拟合中，112 个候选通过参数/执行域验收，其中 96 个达到预先声明的 holdout 最大边界误差 `1e-4`。剩余 16 个都是目标扰动上界 `eta=.01` 的 ridge/trust 候选：**它们保持旧行为且有合法收缩证书，却全部未达到保真标准**。这是真实失效区，保留在结果中。

本实验只提供“已知合法 teacher 产生内部控制目标之后”的条件编译。它没有从任务标签发现这些目标，也没有训练跨时刻演化的 law。不能据此宣布替代多模态网络的全部 BP。

## 2. 预注册设计与隔离

协议见 `PROTOCOL.json`，在执行之前固定。使用上游已封存的两个完整程序：original 和合法 teacher。teacher 每行相对 original 的 Euclidean 改动恰为 `.03`，全 24 参数改动范数 `.06`，最大固定加权收缩行界约 `.48310`。

- 精确保留 2 个 original contexts 的完整四维 control vector；teacher 已经保持这些 contexts。
- 目标集分别为封存的 8 个 contexts，及其加 24 个新 contexts 得到的 32 个嵌套集合。
- 固定 24 个独立新 holdout；两种训练 context 数共享它们。
- 原始输入为 `Uniform[-1.2,1.2]^2`，每个单元的完整 active/age law 从 Dirichlet(2) 产生。
- 噪声上界为 `0,1e-8,1e-6,1e-4,1e-2`。每一级含 3 个 bounded uniform seeds，以及一次确定性的 `2*eta` 步长就近量化。相同 seed 在噪声级别和嵌套 context 集之间复用同一方向。
- 只扰动新 requested controls；retention targets 保持精确。没有裁剪目标。目标必须严格位于控制盒内，越界/非有限值会拒绝。
- 拟合函数只看 observed targets、完整输入/law、已声明噪声上界和参数域。干净 teacher 与 holdout 只用于测量和证明检查。

零噪声的多个重复是同一确定性问题，报告中没有把它们当作独立统计证据。所有精度阈值、种子、上下文分布、正则规则、半径及优化器设置都没有根据 holdout 调整。

当前层是 **fixed current law 下的自主联立控制解**。每个 holdout 都重新自主求出 C/R、u 和 b，绝不把 target control 直接送入前向；但这不是 moving-law 时间轨迹回放。

## 3. 四种方法与相同外部验收

每个 cell 只有六个合法参数，共 24 个：下层可接 raw input、own C/R 和 self b；上层只有 bias、own C/R、self b 及 lower b links。上层没有 raw input 路径。

令精确 retention 行为 `D0 theta=t0`。对 original `theta0`，求正交 null basis N，写成

\[
\theta=\theta_0+Nz,\quad N^TN=I,\quad D_0N=0.
\]

对 requested rows，定义 `A=D_new N`、`y=t_new-D_new theta0`。

| 方法 | 所解问题与拒绝规则 |
|---|---|
| `exact_projection` | 原封存编译器不变：联合 retention/requested 的最小改动等式投影，再验收等式 residual、收缩域和 edit budget。一般噪声会使过定等式不相容，拒绝就是结果。 |
| `retention_ls` | 在 retention nullspace 最小二乘 `Az≈y`，再做相同运行域/编辑验收；不把 unsafe 解投入自主前向。 |
| `retention_ridge` | 最小化 `||Az-y||²/(2m)+lambda_i||z||²/2`，其中 `lambda_i=(beta_i eta/.1)²`；eta=0 时就是 LS。beta 的定义见下一节，来自 observed controls 和合法域，不来自 holdout。 |
| `retention_trust` | 最小化同一 unregularized LS，同时限制每行 `||z||<=.1` 及加权 L1 收缩行界<=`.75`。四个行球共同保证全局 edit norm<=`.2`，但这是比单一全局球更强的约束，不能宣称求解了整个 `.2` 球上的最优值。 |

所有方法最终都要求固定权重 `v=[1,1,1.4,1.4]` 的最大行界<=`.75`、全局 edit norm<=`.2`、retention preactivation residual<=`2e-10`，并调用原执行 API 的完整 domain guard。

信赖域将 weighted L1 约束写成所有符号面的线性不等式：下层每行 8 个面，上层每行 32 个面，避免优化目标图中的 `abs` kink。若无约束 LS 解已经严格可行，它就是同一凸问题的最优解；否则 SLSQP 从 original 的 `z=0` 开始。数值求解使用略向内的预算，最后严格检查原外部预算，**没有通过 clipping 伪造验收**。记录优化器状态、约束余量及数值凸目标 gap 上界；不把 optimizer 的 success 字段当作唯一证据。

## 4. 噪声必须同时进入 design 和右端项

teacher 控制为 u*，观测为 `u_tilde=u*+e`，`|e_j|<=eta`。目标逆变换为

\[
t_i(u_i)=U_i\operatorname{atanh}(u_i/U_i).
\]

design 中 own C/R、self b 和 lower b 都依赖目标控制。因此这是 errors-in-variables 问题：

\[
\widetilde D=D+E,\qquad \widetilde t=t+e_t,
\qquad
r:=\widetilde t-\widetilde D\theta^*=e_t-E\theta^*.
\]

单纯用 `D_plus e_t` 会漏掉第二项。

### 4.1 一个可执行的噪声残差界

令 `u_cap_i=max_k |observed u_ki|+eta < U_i`，则干净与观测之间的整段都被覆盖，且

\[
L_{t,i}=\frac1{1-(u_{cap,i}/U_i)^2}.
\]

已知 teacher 在预算 κ*=.75 内。用正权重 v 的收缩证书，target-dependent preactivation 的变化满足

\[
|\Delta(D_i\theta_i^*)|
\le\kappa_*v_i\|e\|_{v,\infty}
\le\kappa_*v_i\eta/v_{\min}.
\]

因此

\[
\beta_i=L_{t,i}+\kappa_*v_i/v_{\min},\qquad
\|r_i\|_2\le\sqrt m\,\beta_i\eta.
\]

代码另加 clean root residual 和 retention nullspace 浮点误差的实测上界。所有本轮 residual bound 检查通过。这个 bound 使用的是噪声上界，并非依赖 uniform 噪声均值为零；量化也适用。若观测接近 tanh 控制盒边缘，L_t 会变大，目标域 guard 不能省略。

### 4.2 何时参数恢复稳定

对 full-column-rank 的 noisy reduced matrix `A_tilde`，且 `theta*=theta0+N z*`，LS 有

\[
\widehat z-z^*=\widetilde A^+r,
\qquad
\|\widehat\theta-\theta^*\|_2
\le\frac{\|r\|_2}{\sigma_{\min}(\widetilde A)}.
\]

用各 feature 的全域导数界可得到

\[
\|E\|_2\le\sqrt m\,\eta K_i,
\]

其中下层 `K_i²=H_Ci²+H_Ri²+B_i²`，上层再加 `B_0²+B_1²`。乘正交 N 不增加该界。Weyl 不等式给出

\[
\sigma_{\min}(\widetilde A)
\ge\sigma_{\min}(A)-\sqrt m\eta K_i.
\]

**只有右端仍显著为正时，这条事前最坏情况参数界才有效。** 右端非正表示该充分界无法证明稳定，不等于当前样本实际降秩。当前上层在 eta=1e-6 时，这个全域导数版本的 Weyl 界已经可能非正；实测参数矩阵仍满秩，实际边界预测仍然很好。不能混淆这三件事。

### 4.3 Ridge 的噪声与偏差

令 `M=A_tilde^T A_tilde/m`。Ridge 的误差分解为

\[
\widehat z-z^*
=-\lambda(M+\lambda I)^{-1}z^*
+(M+\lambda I)^{-1}\widetilde A^Tr/m.
\]

设 `s_j=singular_j(A_tilde)/sqrt(m)`，则

\[
\|\widehat z-z^*\|
\le\frac\lambda{s_{\min}^2+\lambda}\|z^*\|
+\max_j\frac{s_j}{s_j^2+\lambda}\frac{\|r\|}{\sqrt m}.
\]

对 λ>0，第二个系数<=`1/(2sqrt(lambda))`。这限制噪声放大，但第一项是真实 shrinkage bias。不能把正则化描述为无代价恢复原 teacher 权重。

Trust 方法直接给出 `||theta_hat-theta*||<=R+||z*||`，这里 R=.1、`||z*||=.03`。它保证不发生无界权重改动，不保证得到正确输出。所有实际候选的这些参数界均包含实测误差。

## 5. 从参数误差到自主边界误差

固定同一个 context/law。teacher 和候选的控制解分别为 u* 和 u_hat；候选对加权无穷范数的收缩常数为 κ<1。令 `d_i(u*)` 为 teacher 控制处的完整 design row。tanh 是 1-Lipschitz，因此

\[
\|\widehat u-u^*\|_{v,\infty}
\le\frac1{1-\kappa}
\max_i\frac{|d_i(u^*)(\widehat\theta_i-\theta_i^*)|}{v_i}.
\]

记各内生边界对 control 的全域导数界为 B_i，则

\[
\boxed{
\|\widehat b-b^*\|_\infty
\le\frac{\max_i B_iv_i}{1-\kappa}
\max_i\frac{|d_i(u^*)\Delta\theta_i|}{v_i}.}
\]

代码加入 teacher preactivation root residual 和 candidate fixed-point residual。对所有 112 个合法候选、24 个 holdout，数值误差都被该界包含。

用 Cauchy 再替换成 `||d_i|| ||Delta theta_i||`，可以与上一节噪声界组合。固定 physical support、输入范围和控制盒后，feature 也有全域范数界。然而本轮该 whole-context-domain 界十分松，**不能拿它宣称对任意完整 law 都有 1e-4 保真**。例如 eta=1e-6 的某个 32-context ridge 候选，其全域组合界约为 13，实际 holdout 最大误差只有 `1.69e-7`。前者仍有效，但几乎没有精度判断价值。

### 5.1 为什么参数不稳不等于当前预测不稳

上述松界导致一次明确披露的后续解析处理，见 `FOLLOWUP_ANALYSIS.md`。只读取已经冻结的 fits，未改变参数、数据或阈值。对 LS，真正控制当前预测放大的是

\[
\ell_i(d)=\|d_iN\widetilde A_i^+\|_2,
\qquad |d_i\Delta\theta_i|\le\ell_i(d)\|r_i\|_2,
\]

而不只是 `1/sigma_min`。如果 holdout features 对参数弱方向同样不敏感，权重识别误差会大，当前边界误差却可以很小。

Ridge 对应的 transfer matrix 为

\[
L_\lambda=(\widetilde A^T\widetilde A+m\lambda I)^{-1}\widetilde A^T,
\]

同时保留 `-m lambda (A^T A+m lambda I)^-1 z*` 的偏差；事前 bias bound 使用已声明的 `||z*||<=.1`。对 trust，若凸目标误差上界为 ε_opt，teacher 可行，则

\[
\|\widetilde A(\widehat z-z^*)\|
\le\|r\|+\sqrt{\|r\|^2+2m\varepsilon_{opt}}.
\]

乘 `||dN A_plus||` 后同样可界定预测。若只使用已观测 fit residual，可改用 `||r||+||A z_hat-y||` 的后验界。

`LEVERAGE_RESULTS.json` 对全部 112 个候选的 noise-based 和 posterior transfer bounds 都通过包含性检查，原 `RESULTS.json` SHA256 保持不变。它们明显收紧了参数范数组合界，但仍不应夸大：

| 设置（取四个重复的最坏值） | 实测 holdout 最大边界误差 | noise-based transfer 上界 |
|---|---:|---:|
| 32 contexts，eta=1e-6，LS | 2.37e-7 | 5.28e-5 |
| 32 contexts，eta=1e-6，ridge | 2.04e-7 | 5.27e-5 |
| 32 contexts，eta=1e-4，ridge | 1.48e-5 | 5.97e-3 |
| 8 contexts，eta=1e-4，ridge | 4.51e-5 | 2.47e-2 |

前两项在这个固定 holdout/realized design 上给出有用的 1e-4 充分证书；后两项仍不能以该最坏情况 bound 证明 1e-4，尽管实测通过。holdout teacher features 只用于事后验证，这种证书没有证明未知 OOD context 的保真。

## 6. 实际失效图与条件数

下表取每个设置三个 uniform seeds 与一次量化中的**最大**自主 holdout 边界误差。除标明拒绝外，均为 4/4 合法候选。精度门限在预注册时固定为 `1e-4`。

### 8 个 requested contexts + 2 个精确保留 contexts

| eta | 原 exact 投影 | retention LS | noise-aware ridge | constrained trust |
|---:|---:|---:|---:|---:|
| 0 | 6.53e-14 | 4.69e-14 | 4.69e-14 | 4.69e-14 |
| 1e-8 | 4/4 拒绝 | 9.36e-9 | 9.31e-9 | 9.36e-9 |
| 1e-6 | 4/4 拒绝 | 9.23e-7 | 6.21e-7 | 9.23e-7 |
| 1e-4 | 4/4 拒绝 | 4/4 拒绝 | 4.51e-5 | 6.05e-5 |
| 1e-2 | 4/4 拒绝 | 4/4 拒绝 | **2.66e-3，4/4 保真失败** | **4.64e-3，4/4 保真失败** |

### 32 个 requested contexts + 相同 2 个精确保留 contexts

| eta | 原 exact 投影 | retention LS | noise-aware ridge | constrained trust |
|---:|---:|---:|---:|---:|
| 0 | 1.87e-14 | 1.93e-14 | 1.93e-14 | 1.93e-14 |
| 1e-8 | 4/4 拒绝 | 2.30e-9 | 2.22e-9 | 2.30e-9 |
| 1e-6 | 4/4 拒绝 | 2.37e-7 | 2.04e-7 | 2.37e-7 |
| 1e-4 | 4/4 拒绝 | 4/4 拒绝 | 1.48e-5 | 1.55e-5 |
| 1e-2 | 4/4 拒绝 | 4/4 拒绝 | **2.26e-3，4/4 保真失败** | **1.90e-3，4/4 保真失败** |

这里更多 contexts 改善了整体表现，但没有解决高噪声保真，也不是每个 seed、每个参数误差指标都单调改善。量化可能有系统偏差，不能默认其随样本数无偏平均掉。

干净联合 design 的四行条件数：

| requested contexts | 下层 0 | 下层 1 | 上层 2 | 上层 3 |
|---:|---:|---:|---:|---:|
| 8 | 683.5 | 194.2 | 1.2835e6 | 1.2876e5 |
| 32 | 180.6 | 117.7 | 6.8271e5 | 6.4307e4 |

精确保留 nullspace 后，上层 2 的 reduced condition 仍为 `4.04e4 / 3.41e4`；相应 `sigma_min/sqrt(m)` 仅从 `7.75e-6` 提升到 `1.12e-5`。结构性近共线仍在。

参数结果同样保留：

- eta=1e-6、8 contexts 时，合法 LS 的全参数 teacher 误差最大 `.02817`，已接近原真实 edit `.06` 的一半，而 holdout b 误差仍小于 `1e-6`。
- eta>=1e-4 时 16 个 LS 候选全部触发收缩、edit 或 execution-domain 拒绝；其中最大 teacher 参数误差 `7.778`。
- eta=1e-4、32 contexts 的量化 trust 解，teacher 参数误差约 `.08351`，自主 holdout b 误差仅 `7.07e-6`。因此“恢复相同权重”和“在给定 contexts 恢复行为”是不同目标。
- eta=.01 时 trust 候选可接近 edit 边界；其最大 teacher 参数误差约 `.18195`。合法域防止失控，但没有恢复精确 teacher 行为。

不编辑的 original 在相同 holdout 上，相对 teacher 的最大 b 误差为 `.00320584`、RMS 为 `.00136062`。某些高噪声 trust 编辑比这个 baseline 更差；没有把“总能输出一个合法程序”描述成“总有用的编辑”。

## 7. 数值资格、成本与不可能的范围

首次正式运行所有数值资格通过；没有改变阈值后重跑。详细案例、拒绝原因、完整参数、holdout 回放及界均在 `RESULTS.json`。

- 112 个合法候选最大 retention b 误差 `8.17e-14`。
- 每个合法候选的第一个 holdout 又用独立 numerical-threshold/renewal oracle 复核；最大 control/b 差 `1.12e-13`。
- 最大合法固定加权收缩行界 `.7499999999`，严格小于 `.75`。
- 全部 accepted candidates 的目标域、运行域、编辑范数、retention 和扰动包含性检查通过。
- 独立测试了开放控制盒边界与非有限 target 的拒绝。
- 信赖域共触发 38 次 SLSQP 行求解，其余利用已可行的无约束最优解；没有 optimizer failure。数值凸目标 gap 上界最大约 `2.21e-9`，不是声明所有求解都具有 machine-precision 最优权重。

整个首次 CPU 资格脚本约 45.46 秒：训练/retention teacher targets 取得 `.480s`，holdout teacher 与不编辑 baseline `.613s`，40 个共享 target-field design 构造合计 `1.506s`，全部 160 次 fit/certificate 合计 `.141s`，自主与独立验证约 `42.51s`。这不是训练速度比较，也没有把其他阶段的成本藏在线性解之外。后续 transfer 处理只重建已保存的数学 design，没有重新训练或选择更好的 fit。

### 7.1 可靠识别的必要限制

如果存在两个合法 teacher，它们在所有训练 contexts 的完整 control targets 相差不超过 `2eta`，那么两套测量噪声可以产生同一份 observed targets。任何只看这份数据的算法都无法保证精确区分两个 teacher。若它们在某个 holdout 的边界相差超过 `2epsilon`，也不能保证对两者都达到 epsilon 精度。这是一般的不可区分性条件；本目录没有额外声称已为当前随机 fixture 构造了最坏情况 teacher pair。

这项信息限制也约束使用同样内部监督的 BP。它不构成“BP 可以解决而直接编译不能解决”的证据；它说明**直接编译不能获得无条件精确恢复的特权**。正则化的先验、可辨识性、目标精度、验证集和拒绝/回滚机制都仍然必要。

更根本的原目标距离仍在：这里 teacher 与完整 law/内部 controls 已知。真实任务只给标签时，内部 targets 的产生、跨时间 credit assignment、表示能力和多模态泛化并未被线性编译解决。这个实验关闭的是特定条件式编辑的噪声语义、稳定界和可复现失效区，不是全面替代 BP 的证明。

## 8. 复现与文件

```bash
python weight_work/noisy_boundary_compiler/run.py
python weight_work/noisy_boundary_compiler/leverage_bounds.py
```

结果文件具有防覆盖检查。重现实验应使用一个新的输出副本或先保留原目录，不能覆盖现有 provenance。`CONTEXTS.json` 保存全部合法 teacher targets 和固定 contexts；`PROTOCOL.json` 是预注册；`FOLLOWUP_ANALYSIS.md` 单独披露了后续 transfer 分析的时间和理由。全部是低成本数学资格，没有接触 Kaggle 任务或未知训练数据。
