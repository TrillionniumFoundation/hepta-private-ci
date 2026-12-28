# 部分观测联合生成的风险信息态

日期：2026-12-27。主干审查基线 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。

## 1. 接续位置与新增问题

[12/23 数学约束](../native_joint_20261223/THEORY_ZH.md) 已明确联合 outcome/successor、固定风险 entropic backup、全局初始效用和三种 portfolio 权重；[分阶段数据附录](../native_joint_20261223/FINITE_HORIZON_SPLIT_ZH.md) 已证明有限模型的统计残差与策略误差。另核对 `c689b229bcaaa1da160b5259ce99f72bb97ffad6` 的完整路径训练、区间改进、期望预算组合，以及 `5ab36e813c7fcefec96f2df1fb4eb37ba35d8389` 的 sharp TV modulus。本轮不重新计入这些已有结果。

本轮补充状态充分性：**当已发生的奖励尚未完全被观察，普通隐状态 posterior 可能丢失累计收益与当前隐状态的相关性，从而改变全局 NDU 的最优动作。** Encoder 保留一般 belief 标签、或为 latent 赋一个身份摘要，都不自动保留这项信息。

风险敏感 POMDP 的信息态已有成熟理论：Bäuerle–Rieder，*Mathematics of Operations Research* 42(4), 1180–1196 (2017)，[期刊正文入口](https://pubsonline.informs.org/doi/10.1287/moor.2016.0844)。本文件给出适配仓内固定 entropic profile 的有限联合核推导、硬预算接口、反例和精确回归，研究新增点是仓内的具体状态合同及验证，不将经典信息态理论计为新发明。

## 2. 固定模型与全局目标

设阶段 `t=0,...,H-1`，隐状态 `X_t` 有限，观察 `O_{t+1}` 有限。联合核

\[
P_t(r,j,o\mid i,a)
=\Pr(R_t=r,X_{t+1}=j,O_{t+1}=o\mid X_t=i,A_t=a)
\]

为冻结模型；每个 `(t,i,a)` 的全部质量和为一。`r` 可以与后继、观察相关，不能先独立拟合三个边际再相乘。输入条件、输出义务、已发布前缀、模型身份等已知信息须作为冻结条件或显式可见状态保留，以下省略其记号。

策略只能使用实际观察历史 `h_t` 和已知预算。每个动作有确定、已登记的非负整数成本 `c_t(a)`；剩余预算为 `b_t`，必需终端解码保留成本为 `d`。下一预算为 `b_t-c_t(a)`，合法动作还必须保留完成所有未来阶段的费用。对本参考模型中仅依阶段的动作集合，这等价于 `c_t(a)+d+sum_{k>t} min_{a'} c_k(a') <= b_t`。只保留 decoder 成本会允许当前便宜、后续却无法完成的动作。初始预算须有至少一条完整合法策略。状态依赖的输出义务、可见成本须通过可见状态和可完成性条件扩充；随机且不可见的成本不由这一简单预算式覆盖。

固定 `eta > 0`，总收益有界，且终端收益 `g(X_H)` 与联合输出评价相对应。目标为

\[
\max_\pi J(\pi),\qquad
J(\pi)=-\frac1\eta\log\mathbb E^\pi
\exp\left[-\eta\left(\sum_{t=0}^{H-1}R_t+g(X_H)\right)\right].
\]

这等价于最小化正的指数矩。这里没有隐式折扣、状态变化的 eta、向量偏好或一般 BSDE driver。策略类允许按可见历史自由拼接，没有跨历史的共享参数限制。

## 3. 风险过滤与充分性证明

记 `A_t=sum_{k<t} R_k`。对给定可见历史 `h` 定义两个未归一化向量：

\[
\beta_t^h(i)=\Pr(X_t=i,H_t=h),\qquad
\alpha_t^h(i)=\mathbb E[e^{-\eta A_t}\mathbf1_{\{X_t=i,H_t=h\}}].
\]

`p_t=beta_t/sum beta_t` 是普通 posterior；`q_t=alpha_t/sum alpha_t` 是风险信息态。`q_t` 是控制计算中的倾斜质量，不是现实隐状态的概率预测。

给定所选动作 `a` 和新观察 `o`，令

\[
(K_{t,o}^a\alpha)(j)
=\sum_{i,r}\alpha(i)P_t(r,j,o\mid i,a)e^{-\eta r}.
\]

**过滤恒等式：** `alpha_{t+1}^{h,a,o}=K_{t,o}^a alpha_t^h`。证明：按上一隐状态和本次奖励分解条件期望，利用 `exp(-eta(A_t+R_t))=exp(-eta A_t)exp(-eta R_t)`，再用冻结联合核的条件 Markov 性。初始累计奖励为零时 `alpha_0=beta_0=prior`。普通过滤使用相同联合核求和，但不乘指数奖励。

令 `W_t(alpha,b)` 为从该信息态出发的最小未归一化最终指数矩。有限策略树给出

\[
W_H(\alpha,b)=\sum_i\alpha(i)e^{-\eta g(i)},\qquad
W_t(\alpha,b)=\min_{a\in\mathcal A_t(b)}
\sum_o W_{t+1}(K_{t,o}^a\alpha,b-c_t(a)).
\]

**全局最优性：** 给定本次动作，下一步策略可按观察分别选择；每个观察分支的未归一化矩相加正好是总矩。对剩余阶段倒推，终端恒等式成立，逐分支的有限最小值均能取到并可拼接为观察策略，因此递推等于全体可行历史策略的最小值。它没有让策略读取真实隐状态或未观察奖励。动作随机化不会降低有限候选矩的最小值，因为矩关于随机化质量是线性的。

终端函数和递推都是正一阶齐次，故 `W_t(lambda alpha,b)=lambda W_t(alpha,b)`。所以在上述可行集合下，最优动作只需 `(t,q,b)` 及已保留的可见条件；累计质量的绝对尺度不改变动作选择。若约束或损失还使用现实概率，则仍需同时保留普通 posterior `p`。

条件于已经看到历史 `h` 的完整累计收益 CE 是

\[
-\eta^{-1}\log\frac{W_t(\alpha_t^h,b)}{\Pr(H_t=h)}
=-\eta^{-1}\log\frac{\|\alpha_t^h\|_1}{\Pr(H_t=h)}
 -\eta^{-1}\log W_t(q_t,b).
\]

前一项此刻与未来动作无关，但恢复真实 root 数值时不能删去。根状态 `alpha_0=prior` 且历史概率为一，直接取 `-log W_0/eta`。

## 4. 归一化时不能丢失质量

对归一化 `q`，令 `z_o=||K_o^a q||_1`，`q'_o=K_o^a q/z_o`。`z_o=0` 不构造归一化 belief。为使该策略可在另一初始 belief 下完整执行，零质量观察分支仍补一棵确定的预算合法后续策略；本参考选择每阶段最小成本动作。写 `C_t(q,b)=-log W_t(q,b)/eta`，则

\[
C_t(q,b)=\max_a -\frac1\eta\log
\sum_{o:z_o>0} z_o\exp[-\eta C_{t+1}(q'_o,b-c_t(a))].
\]

`z_o` 一般不构成概率，`sum z_o` 不必等于一。若接口需要归一化权重，应设 `Z_a=sum z_o`、`w_o=z_o/Z_a`，并保留即时项 `-log Z_a/eta`。只把 `q'_o` 和归一化观察质量传下去会丢掉效用，甚至把不同确定收益的动作变成相同动作。

实现可用 `q` 加累计 log-mass，避免未归一化数值长时下溢。对动作计算和根评价要使用同一个规范。仅看一步对分量归一化正确，不足以验证完整 CE 正确。

## 5. 相同普通 posterior、不同最优动作的精确反例

取 `eta=ln(2)`，隐状态 `X` 等概率为 `0/1`。先看到一个独立且等概率的标签 `h=0/1`，但没有看到此前收益：当 `X=h` 时收益为 `0`，否则为 `2`。两个标签下普通 posterior 均为 `(1/2,1/2)`，而风险 belief 分别为 `(4/5,1/5)` 与 `(1/5,4/5)`。

随后选择动作 A/B。A 在状态 0 给予收益 1、状态 1 给予 0；B 相反。两个动作成本都是 1，终端保留解码成本也是 1，总预算 2。两个状态都使用相同合法动作集合。

| 策略 | 两个标签后的动作 | root 指数矩（精确） | root CE |
|---|---|---:|---:|
| 风险 belief / 完整历史最优 | A，B | `3/8` | `1.415037499278844` |
| 仅保留普通 posterior 的最好策略 | A，A 或 B，B | `15/32` | `1.093109404391482` |

收益差为 `log2(5/4)=0.321928094887362`。只有普通 posterior 的控制器看见两个完全相同的表示，因而无法在两个标签后采取不同动作。该限制下任意随机混合也有相同 root 矩 `15/32`。完整历史控制器能达到同一最优值，因此优势来自避免状态信息丢失，不是给风险 belief 策略额外观察隐状态。

参考实验逐一枚举四棵历史策略树，并在每棵树下枚举真实隐状态路径；参考检查不调用风险过滤器来评价策略。

## 6. 何时普通 belief 已经足够

若累计已发生收益 `A_t` 是可见历史的可测函数，那么
`alpha_t^h=exp(-eta A_t(h)) beta_t^h`，所以 `q_t=p_t`。这是可直接验证的充分条件。每期净成本完全可见、且真实收益只在最后由 `g` 交付时，之前的 `A_t` 也可见，不必仅因为采用 entropic 目标就更换全部 belief 接口。

另一种充分条件是 `E[exp(-eta A_t)|X_t=i,H_t=h]` 对 posterior 支持内的 `i` 为相同常数。完全观察当前状态时，两种归一化向量也都集中在该状态。一般相关的隐藏收益不满足这些条件。

对 encoder 的具体要求因此是：给定控制目标、可行动作与未来核，保留足以区分风险信息态的历史信息，或明确证明采用的压缩仍然充分。仅有重建损失、嵌入维度、任务分类准确率或普通 posterior 校准，不能推出这一性质。若 encoder 已保留整个相关历史，本反例不说明它有缺陷；若它将两个标签压为同一个 posterior，则反例给出明确失败模式。

## 7. 近似风险 belief 的策略损失

设同一已知预算与可见条件下，任何可行未来策略的总未来收益都在确定区间 `[L,U]`，记 `D=U-L`。两个风险 belief `q,qhat` 的 TV 距离为 `delta=(1/2)||q-qhat||_1`。定义

\[
\omega_\eta(D,\delta)
=\eta^{-1}\log[1+\delta(e^{\eta D}-1)].
\]

对任意固定观察策略 π，令 `m_i^pi=E[exp(-eta future_payoff)|X_t=i,pi]`。所有 `m_i^pi` 在 `[exp(-eta U),exp(-eta L)]` 内，且该策略的矩为 `sum q_i m_i^pi`。TV 有界函数不等式控制两个矩差，较小矩至少 `exp(-eta U)`，于是其比值及反比均不超过 `1+delta(exp(eta D)-1)`。取 log 得

\[
|C^\pi(q)-C^\pi(\widehat q)|\le\omega_\eta(D,\delta),\qquad
|C^*(q)-C^*(\widehat q)|\le\omega_\eta(D,\delta).
\]

若 `pihat` 在 `qhat` 下最优，分别比较最优值与同一固定策略，便有

\[
0\le C^*(q)-C^{\widehat\pi}(q)
\le\min\{D,2\omega_\eta(D,\delta)\}.
\]

sharp modulus 本身已在 `5ab36e813...` 的联合律敏感性工作中出现；这里的新用途是给风险状态压缩/过滤误差一个明确控制出口。此结论比较两个初始风险 belief 下的完整后续策略，不是反复错误过滤时的自动累计界。第 10 节另在完整联合核的统一 TV 误差假设下控制物理路径律，不将该核误差视为每步 posterior 误差。共同可行策略类、真实总体范围与真实 `delta` 必须独立成立，样本重建误差不能冒充它们。

## 8. 有限核验证与恢复身份

本轮执行环境发生整体重置，旧 `risk_belief_experiment.py` 的未提交源码字节丢失，不能逐字节恢复其 `f5437ff442b1f6b108f158771f735a9baa6ad2dcb7998a13ec8ae10687875915` 身份。旧结果与独立复核分别保留为 [pre_reset_risk_belief_results.json](pre_reset_risk_belief_results.json) 和 [pre_reset_risk_belief_independent_review.json](pre_reset_risk_belief_independent_review.json)。前者恢复后的 SHA-256 仍为 `60cac05ef77fe730af73d2ac3478d2ba55b7aba42667fef8bbaee6662087a35b`。

其中 48 核、641 策略、74,245 路径及 384 次已观察收益等式是重置前的历史观察，不据此声称新文件具有旧源码身份，也不把历史回放记成新执行。数学命题及具名反例不因源码恢复而改变。

重建的 [risk_belief_experiment.py](risk_belief_experiment.py) 使用 `recovered-v2` 新身份、标准库 `Fraction` 及固定种子 `2026122700..2026122747`。[新运行结果](risk_belief_results.json) 的全策略 oracle 实际枚举 **48 个核、632 棵共同预算合法策略、64,768 条物理隐藏路径**，与风险信息态 DP 的最优矩逐项精确相等；另检查 384 次多步已观察收益下 `p=q`、48 次正齐次性、48 次初始近似 belief 策略损失界，全部通过。最大已测近似 belief 策略损失矩比为 `218293/217817`，显示 CE 差约 `0.003149311468`。

这些统计均来自新的实际执行，没有要求与历史计数相同。物理 oracle 不调用 `risk_branches`，而是在完整隐藏路径终点一次指数化累计收益；普通 posterior 也从实际物理核计算，不由输出标签硬编码。结果 JSON 绑定当前脚本 SHA-256。

[新独立复审](risk_belief_independent_review.json) 已由独立子进程重跑并逐字节核对结果，另完成 728 次完整策略树、4,864 个观察历史叶子的合法动作与预算检查；这些叶子不是物理路径计数。禁用风险递推 helper 后，独立物理 oracle 仍复现四棵反例策略的手算矩。[复审方法与范围](INDEPENDENT_RISK_REVIEW_ZH.md) 和 [可复现复审脚本](risk_belief_independent_review.py) 一并保留。

复现：`python experiments/multimodal_output_portfolio/native_joint_20261227/risk_belief_experiment.py --output /tmp/risk_belief_results.json`。CE 显示用浮点 `log2`，矩、预算、最优排序及所有损失不等式均用有理数核验。

此前独立审查发现的两个缺口仍是必检项：其一，当前动作可支付不代表未来强制动作和 decoder 可支付；其二，近似 belief 下概率为零的观察在真实 belief 下可能可达，转移策略必须补全合法后续分支。另需检查单隐状态两观察的质量 `1/2` 与 `1/8`：正确 root 矩为 `5/8`，重复乘观察概率会变成 `5/16`，丢掉质量会变成 `1`。

## 9. 与 Hepta / HIA 的下一步接线

| 对象 | 要求 | 本轮范围 |
|---|---|---|
| 生成状态 | 区分可见 latent/前缀与未观察的语义质量、偏好状态；标明奖励是否立即可见 | 数学合同与反例完成，真实生成轨迹映射待接 |
| 联合世界模型 | 保留 reward–hidden successor–observation 的联合关系；在线控制只用合法可见统计 | 有限参考核；不能仅靠把既有 world model 改名得到隐状态过滤器 |
| 风险 belief | 维护必要的普通 posterior、风险向量及 log-mass，绑定模型版本和 eta | 已有本轮原生过滤器与有限 planner 源码；实际测试身份另见验证记录 |
| 预算 | 动作费用及必需解码费用登记并逐路径检查 | 确定性费用参考，真实 wall time/随机费用另行处理 |
| 训练 | 学得 observation kernel、联合 outcome 核及充分表示；按模型版本独立评价 | 未由有限实验关闭 |
| HIA | 有界矩阵向量更新及动作核，保留数值范围和质量 | 本轮正风险质量单行微核有独立回执，不等于完整过滤器 |

HIA 有价值的落点是计算已明确的控制原语与接线协议。生成质量由 encoder、动力学、decoder、联合目标及数据共同决定；实现风险过滤不会补出这些模型能力。真实实验应先判断目标轨迹是否存在隐藏累计收益，再决定使用普通或风险 belief，并在相同观察、预算和生成器下比较两者。

## 10. 从有限经验核策略到真实核：条件性的全路径误差界

本推论把有限共同质量耦合与第 7 节已有 CE 模数组合，补足“在声明模型里最优”到“在另一核上执行”的接口；不宣称新的基本定理。它假设误差界已经成立，不声称有限训练样本自动给出真实误差或其置信保证。

### 10.1 共同策略、状态与真实误差假设

从 episode 初始、累计收益为零时比较两个物理模型 `P` 与 `Phat`。两者有相同的状态／动作／观察编码、相同的固定 `eta>0`，以及共同的非空可行完整历史策略类 `Pi`。资源和输出义务的可行性在两个模型上均成立；停止可补成吸收步，使时域同为 `H`。允许比较的共同总收益函数 `F(path)` 在两种路径律及全部策略下均属于 `[L,U]`，`D=U-L`。

初态距离为 `TV(mu,muhat)<=delta0`。每一步的误差必须约束完整的 `(reward,next,observation)` 联合核，而非三个边际；含其他随机费用或状态变量时也应纳入同一后继编码。要求

\[
\sup_{s,a,h}\operatorname{TV}\!\left(P_t(\cdot\mid s,a,h),
\widehat P_t(\cdot\mid s,a,h)\right)\le\varepsilon_t,\qquad
\delta_0,\varepsilon_t\in[0,1].
\]

Markov 模型可以省去 `h`。该上界覆盖所有声明状态、动作和历史，不能用平均训练损失或仅已见轨迹上的误差替代。以下比较**同一个完整策略**在两个环境核中的执行：若策略内部使用某个模型的过滤器，该过滤器随策略冻结，不能在比较时更换为另一环境的真实过滤器。

`Phat` 下不可能而 `P` 下可能出现的历史，仍须有预算合法且完整的 fallback；对零分母 belief 直接归一化或返回缺失动作，会使被转移策略不属于 `Pi`。同一前缀下的合法动作和完成义务若也被模型近似改变，需要先建立共同可行策略类，本推论不能消除这项要求。

### 10.2 路径传播与策略损失

对任意固定 `pi`，两个完整物理路径律满足

\[
\operatorname{TV}(\mathbb P^\pi,\widehat{\mathbb P}^{\pi})
\le\delta_{\rm path}
:=1-(1-\delta_0)\prod_{t=0}^{H-1}(1-\varepsilon_t).
\]

**证明。** 有限初态分布可通过逐点共同质量耦合，使初态相同的概率至少为 `1-delta0`。设前 `t` 步完整路径仍相同，则可见历史相同；同一策略的动作也可完全耦合，包括随机策略的共同随机抽样。随后对该共同状态／动作／历史的两个联合核取共同质量耦合，使下一 reward、后继和观察同时相同的条件概率至少为 `1-epsilon_t`。归纳得到全路径相同的概率至少为上述乘积；路径 TV 不超过此耦合的不同概率。证明没有对 rare observation 条件化，因而不需要、也没有推出逐步 `p` 或 `q` 的 TV 界。

将第 7 节模数应用于完整路径上的同一有界 `F`，得到

\[
|J_P(\pi)-J_{\widehat P}(\pi)|\le\omega_\eta(D,\delta_{\rm path}),\qquad
|J_P^*-J_{\widehat P}^*|\le\omega_\eta(D,\delta_{\rm path}).
\]

若 `pihat` 在经验核中对同一 `Pi` 精确最优，比较 `P` 的最优策略与固定 `pihat`，中间的模型内最优性项非正，因此

\[
0\le J_P^*-J_P(\widehat\pi)
\le\min\{D,\;2\omega_\eta(D,\delta_{\rm path})\}.
\]

这里的 `D` 截断来自所有真实策略 CE 都在 `[L,U]`。若仅有模型内策略损失 `epsilon_plan` 的已证上界，则右端改为 `min{D,2 omega+epsilon_plan}`；无误差证书的浮点点估计不能自动令 `epsilon_plan=0`。对罕见观察条件化可能大幅放大误差，模型概率为零时 posterior 甚至未定义；不能把本推论的 `epsilon_t` 偷换成每步 belief 的误差。

### 10.3 独立评价函数误差与避免重复计算

上述联合核已经包含净奖励坐标，且两边使用相同 `F`，因此没有另加“reward error”。若还存在**未包含在该联合律误差中的**外部评价函数近似 `Fhat`，并已知两种模型所有路径上 `|Fhat-F|<=b`，由 CE 对常数平移的性质及单调性，另有 `|CE(Fhat)-CE(F)|<=b`。此时每策略比较界为 `omega+b`，用 `Fhat` 优化经验核所得完整策略的真实损失不超过

\[
\min\{D,\;2\omega_\eta(D,\delta_{\rm path})+2b\}.
\]

逐阶段独立函数偏移可取 `b=sum b_t+b_terminal`；若采用这种奖励函数拆分，应明确用于计算 `epsilon_t` 的共同核表示。对同一 reward 坐标已计入的联合律误差不能再重复加一次 `b`。

### 10.4 本轮独立 Fraction 实验

[kernel_transfer_experiment.py](kernel_transfer_experiment.py) 不导入风险 belief 脚本。它枚举三阶段、两个隐状态、两种观察下的 25 棵完整共同预算合法策略和 350 条物理路径，直接累计路径概率及总收益；没有调用过滤或 Bellman 递推。[结果](kernel_transfer_results.json) 对全部策略验证路径 TV、完整 CE 模数和独立评价误差界，全部通过。

上述 [独立复审](risk_belief_independent_review.json) 的 `kernel_transfer` 节也记录该实验的独立子进程逐字节重跑，核对同一完整策略、联合 reward／后继／观察核、模型零支持历史 fallback 与额外评价偏差的分离。

该显式有限 fixture 的 `delta0=1/64`、逐步统一核误差为 `(1/32,1/64,1/64)`，`D=3`；路径上界为 `637151/8388608`，枚举的最大路径 TV 为 `391073/8388608`。经验最优策略在另一核执行的实际 CE 损失为约 `0.0223735655`，条件上界为约 `1.2302302655`。所有排序和不等式均以 Fraction 核验，CE 浮点只用于显示。

模型不可能的第一观察在另一核中有概率 `33/2048`；封存策略在该历史有合法 fallback，但并非另一核的最优动作，故损失严格为正。另以固定额外评价偏移 `b=log2(7/4)` 验证独立函数误差：联合 reward 核不变，经验偏置最优策略的真实损失约 `0.5844147745`，上界约 `2.8449401096`。它展示评价偏差可能改变策略，不是对真实效用的改善。

这些核与误差是显式构造输入，实验中的另一核也只是有限参考分布；本轮没有从真实生成数据估计统一 `epsilon_t`。复现：`python experiments/multimodal_output_portfolio/native_joint_20261227/kernel_transfer_experiment.py --output /tmp/kernel_transfer_results.json`。
