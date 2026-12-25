# 固定候选集合的 root CE 选择、拒绝及原生接线条件

日期：2026-12-25。接续 [实际负结果](SHARED_STUDY_RESULTS_ZH.md)。本文件只定义精确命题与可执行规则，不修改冻结学习源码，不重训，不用旧 heldout 反选。

## 1. 九候选及其实际费用

每份冻结 checkpoint 单独定义固定索引：0 为 Emit；1–2 为 A、B；3–6 为 AA、AB、BA、BB；7 为原共享 actor 的随机控制；8 为同一 actor logits 的确定性 argmax 控制。每项使用同一 encoder/body/decoder 权重。基线 b 是上一轮已记录的 selected-static 索引，属于 0–6；其余六条静态路线也全部保留。

共同 hard budget 为 15，最多两次 refinement，质量与费用保持原协议。执行 k 次 refinement 时，

\[
C_{static}(k)=3+5k\in\{3,8,13\},\qquad
C_{dynamic}(k)=3+5k+\min(k+1,2)\in\{4,10,15\}.
\]

初始化 1、decoder 2、每次 refinement 5；每次非终端 actor 调用再收 1。静态模式只跳过确实不执行的 actor；动态不免收费。所有候选保留 decoder 的原 Bernoulli 输出律，确定性只指动作选择。

actor 只读当前 latent、剩余深度和已执行动作次数；不能读标签、未来结果或测试集评分。argmax 必须在新路径实际访问的状态重新计算，不能重加权旧随机路径冒充新轨迹。动作平局及合法 mask 先固定；mode 选择按 root CE 最大、平局时 validation 期望成本较低、再按固定索引较小。

如果“不变基线”指另一个历史 checkpoint，它不是本表的同一 generator 下第 b 项，必须另加候选、保留旧权重及成本、重算多重比较数量。不能用新权重悄悄替换旧基线。

## 2. 命题：基线包含性与 frozen-Q 顶点性质

**包含性。** 有限集合 \(\mathcal P\) 含基线 \(\pi_b\)，所以对同一总体目标 J，
\(\max_{\pi\in\mathcal P}J(\pi)\ge J(\pi_b)\)。对同一经验评价集也有
\(\max_j\widehat J_j\ge\widehat J_b\)。后一条只保证该评价集不下降，不推出总体、独立确认集或每个输入的质量都不下降。

原动态类强制调用 actor，即使达到立即 Emit 的确定性极限，保持完全相同质量律 Q，也有

\[
CE_4(Q-0.012\times4)=CE_4(Q-0.012\times3)-0.012.
\]

union 类增加的是实际可执行的静态旁路，没有删掉动态费用。若另学逐输入 mode gate，gate 的实际工作仍须计费。

**tau=0 顶点性质。** 冻结当前合法动作的条件值 \(Q_a\) 后，

\[
C(\pi)=-\eta^{-1}\log\sum_a\pi_a e^{-\eta Q_a},\qquad \pi\in\Delta,\quad\eta>0.
\]

负对数严格递减，最大化 C 等价于最小化线性函数。因此
\(\max_\pi C(\pi)=\max_aQ_a\)，总有 simplex 顶点最优；混合策略达到同值当且仅当支持仅落在最大 Q 的动作上。Q 不全相同时，全支持 softmax 严格低于自由局部最优。共享有界 logits 还有跨状态约束，不能用局部 envelope 宣称其已实现最优。

这不消除动作内部的输出随机性，也不把确定性反馈控制变成固定静态 schedule。**argmax logits 不是 argmax Q**：取 \(Q=(0,1),\pi=(0.6,0.4),\eta=4\)，随机策略值约 0.124672，logits argmax 选择第一动作却得到 0。候选 8 必须实际评价，不能预先宣布胜过候选 7。

## 3. 共同 root 目标和配对指数变量

质量 \(q\in\{0,0.25,1\}\)，净回报 \(R_j=q_j-0.012C_j\)。各候选使用同一输入分布 \(\rho\)、同一风险 \(\eta=4\)：

\[
J_j=-\eta^{-1}\log E_{X\sim\rho,\pi_j}e^{-\eta R_j}.
\]

费用只扣一次。由评分范围和共同预算得到总体界
\(L=-0.18\le R_j\le U=0.964\)，不是样本极值。使用共同平移

\[
a=e^{-\eta(U-L)}=e^{-4.576},\quad w=1-a,\quad
A_j=e^{-\eta(R_j-L)}\in[a,1],\quad \mu_j=EA_j.
\]

于是 \(J_j=L-\eta^{-1}\log\mu_j\)。配对变量为

\[
D_{b,j,i}=A_{b,i}-A_{j,i}\in[-w,w],\qquad
d_{b,j}=ED_{b,j}=\mu_b-\mu_j.
\]

\(d_{b,j}>0\) 当且仅当 \(J_j>J_b\)。直接使用未平移的
\(e^{-\eta R_b}-e^{-\eta R_j}\) 也可，只是共同缩放；分别平移不同候选却不恢复比例会比较错误目标。

每个样本可以是真实独立 episode，也可以是有限模型中对独立输入 \(X_i\) 完整求条件矩
\(A_j(X_i)=E[e^{-\eta(R_j-L)}\mid X_i]\)。后者精确积分动作/输出随机性，但仍有输入抽样误差。先平均回报再取指数、或平均条件 CE，均不是这里的 root 目标。

## 4. 统计前提及旧 validation 的选择问题

条件于此前的训练/设计资料，候选函数、模型权重、目标分布、质量映射、费用、sample size n、置信度 delta 和选择规则必须固定。资格数据的各行是来自该同一总体的 iid 样本。行内可共享输入、共同随机数及同一份 baseline；各候选间无需独立，但每个候选必须保持自己的正确执行边际律。跨行延续模型记忆、缓存价格或自适应采样可能破坏 iid，不能省略该前提。

上一轮 baseline 是在同一 48 validation 上从七静态中选出的，不能把它当作与这批 validation 独立的预先固定 baseline。若要在该批样本上声称保守比较，至少同时覆盖**每个可能被选的静态 baseline 与每个候选**。还须证明整个候选函数集合没有针对该批结果调参；单纯扩大比较数量不能修复任意数据依赖的候选设计。

对本次事后方法设计，最清楚的口径是：旧 validation 的九选一属于明确的经验选择；新确认数据在源码/协议发布后首次生成，模式在看到确认结果前冻结，确认结果不再用于重选。没有上述条件证明时，旧 validation 的置信界只能标为诊断，不能追认成预注册采纳保证。

## 5. 命题三：同时覆盖的保守改进界

设需覆盖 M 个有序 baseline/candidate 配对，及 B 个可能作为 baseline 的指数均值。全部候选在同一资格集的 n 行上评价，\(0<\delta<1\)。一半失败概率分给所有配对下界，一半分给 baseline 上界：

\[
\epsilon_D=w\sqrt{\frac{2\log(2M/\delta)}{n}},\qquad
\epsilon_B=w\sqrt{\frac{\log(2B/\delta)}{2n}}.
\]

定义

\[
\ell_{b,j}=\widehat d_{b,j}-\epsilon_D,\qquad
u_b=\min(1,\widehat\mu_b+\epsilon_B).
\]

至少以 \(1-\delta\) 概率，对整个预先声明的比较集合同时成立
\(d_{b,j}\ge\ell_{b,j}\)、\(\mu_b\le u_b\)。

**证明。** 配对变量范围长为 \(2w\)，Hoeffding 单侧界为
\(P(\widehat d-d>\epsilon)\le e^{-n\epsilon^2/(2w^2)}\)；baseline 变量范围长为 w，
\(P(\mu_b-\widehat\mu_b>\epsilon)\le e^{-2n\epsilon^2/w^2}\)。代入上式后，每个配对失败率至多 \(\delta/(2M)\)，每个 baseline 至多 \(\delta/(2B)\)。union bound 得到结论，不要求这些比较彼此独立。

若 \(\ell_{b,j}>0\)，在该共同覆盖事件上

\[
J_j-J_b=-\eta^{-1}\log(1-d_{b,j}/\mu_b)
\ge -\eta^{-1}\log(1-\ell_{b,j}/u_b)=:G_{b,j}.
\]

因为 \(\mu_j\ge a>0\)，覆盖事件上必有 \(\ell_{b,j}\le u_b-a<u_b\)。若机器计算得到不一致区间或非法对数参数，按数值失败拒绝，不输出无穷大改进。

事先固定所需效用 margin \(\gamma\ge0\)。只接受 \(G_{b,j}>\gamma\) 的候选，否则保持 baseline。任意在这些已通过候选间按预先规则选择，均保留共同事件上的 \(J_j-J_b>\gamma\)。保持 baseline 时差为零。因此最终选择在声明前提下以至少 \(1-\delta\) 概率不低于相应 baseline；这是对**总体 root CE 的统计命题**，不保证独立有限 heldout/confirm 的观测值也必然较高，更不保证每个输入或每种质量指标都提高。

### 必须使用的比较数量

| 声明的同时推断范围 | M | B |
|---|---:|---:|
| 一份模型，baseline 已在更早独立资料冻结，新资格集比较其余八候选 | 8 | 1 |
| 一份模型，同一 validation 可从七静态选择 baseline，并比较九候选 | 63 | 7 |
| 六模型共同声明一次 95%，每份 baseline 可由同一 validation 从七静态选择 | 378 | 42 |
| 新独立确认集，只检验六份事先冻结 selected policy 相对各自已冻结 baseline | 6 | 6 |
| 新独立确认集，对六模型的全部八个非 baseline 候选作同时推断 | 48 | 6 |

63 使用 7×9，包括实际恒为零的对角项，稍保守但易核查；若排除对角项可用 56，必须在公式和 manifest 中一致。378 对应六组各自的比较；若允许跨模型任选 baseline 与候选，则应覆盖真正的交叉集合，不能继续使用 378。例如 42 个 baseline 对 54 个候选需 M=2268、B=42。

本费用范围下 \(w=0.989704001969745\)。取 \(\delta=0.05\)：旧 n=48、M=378、B=42 时，\(\epsilon_D\approx0.6267183423\)、\(\epsilon_B\approx0.2752727601\)；新 n=384、M=B=6 时约为 0.1672131035、0.0836065517；若新确认同时推断全部非 baseline 候选，M=48、B=6 时配对宽度约 0.1963893447。界可能十分保守，必须保留“不足以认证”的结果，不能据此缩减真实比较数量或事后更改 delta。

## 6. 可执行规则：经验选择与保守拒绝分别记录

**规则 E，经验 union 选择。** 按冻结索引执行全部九候选，计算相同 root CE，按其降序、平均成本升序、索引升序选一个 mode；保存候选身份、比较值和所选索引，再进入独立确认。由包含性，只保证该 validation 的最佳经验值不低于纳入的静态 baseline。确认时原 mode 与 baseline 不再变，其他候选只作完整报告。

**规则 C，保守采纳。** 下面的伪代码针对已冻结的比较集合；默认 baseline 保留，不能把缺失估值填成零。设需要的总体效用改进 margin 为事先固定的 gamma。

```text
input: frozen candidates, allowed baseline set, comparison pairs,
       n, eta, L, U, delta, gamma, all paired evaluation rows
require: iid/frozen-law assumptions, finite values, common objective/cost units
require: every needed row and comparison is present; no confirm-based reselection

M = number of declared ordered comparisons
B = number of declared possible baseline means
compute eps_D and eps_B with the constants in section 5
compute enclosed empirical means of A_b and paired A_b - A_j
u_b = min(1, upper_endpoint(mean_A_b) + eps_B)
ell_bj = lower_endpoint(mean_paired_difference_bj) - eps_D

accepted = []
for each candidate j for the selected baseline b:
    if ell_bj <= 0: reject j as unconfirmed
    else if u_b <= ell_bj or interval contract is inconsistent: numerical reject
    else:
        G_bj = lower_enclosure(-log1p(-ell_bj/u_b) / eta)
        if G_bj > gamma: accepted.append(j)

if accepted is empty: retain b
else: choose by the frozen root-CE/cost/index order restricted to accepted
save all estimates, bounds, accepted/rejected labels and the selected identity
```

数学命题按实数计算。机器实现要把指数、均值、配对差、平方根和对数的数值误差向外包含；如只提供已认证的绝对误差上界，则从配对下界再减该误差、给 baseline 上界再加该误差。普通 F64 的 `1e-12` 容差不是自动成立的全域误差证书。没有数值包围时可输出统计诊断，但不能宣称已完成“机器数意义的 95% 采纳保证”。

规则只适用于一次预先固定 n 的评价。边看结果边扩样、重复选 delta 或反复测试直到通过，需要另外冻结 time-uniform 或失败概率分配方案。不能把多次固定 n 检验仍当一次 95%。

计划中的新确认集 seed 202612252、n=384 应在源码发布后首次生成；全部候选结果可以报告，模式不能重选。如果保守界只作该确认的诊断，应在发布前明确它不是模式选择或通过门禁。即使原模式失败，也保留它的结果；下一轮修改需使用新的协议与独立数据。

## 7. 训练、推理与原生 MP1 的实际边界

训练可以使用目标标签形成离线 reward、拟合 conditional critic 和更新候选权重；推理的 actor/critic 只能读实际可用输入、状态、预算、已到达反馈及固定版本。新的方法没有把 root 风险信用当抽样概率，也没有用确认集答案生成 Q。质量与成本的实际联合律仍是评价对象。

原 [MP1 owner](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs) 已有 `Clean`、`Committed(Vec<ModalityV1>)`、`Adaptive`：预定直接 Emit 对应 Clean；固定模态序列对应 Committed；Adaptive 比较外部提供的真实效用 Q，按注册平局规则选择。这与第 2 节 frozen-Q greedy backup 一致，但不是自动执行共享 actor 的 argmax logits。

本轮 [联合适配器](../../../codex-rs/hepta-shadow-qualification/src/modality_portfolio_joint.rs) 消费同一 model/state/target 的完整合法联合备份，保留独立 Emit 值、named modality mapping、decoder reserve、单位/净回报合同及真实确认。所有估值与错误检查发生在 owner 变更前；执行后须回填实际结果，不能把预测 successor 当已发生事实。

若要原生执行候选 7 的随机 law 或候选 8 的 actor argmax，需要一个明确接受该已资格策略/动作的协议桥，并继续复用原预算及确认 owner。当前只收 Q 的 Adaptive 入口不能把 logits、概率或任意排序分数伪装成 utility Q。这个入口差异保持为待实现项，本文没有将 Python 候选评价写成原生 actor 已部署。

九候选针对当前两符号、两种 refinement 的有限实验。四模态、深度二时完整静态路线有 \(1+4+16=21\) 条，再加入两类 actor 是 23 项，统计比较数需重新计算。MP1 现有 351,232 MAC profile 与本实验的 15 个抽象单位不同；接线前必须独立冻结真实成本、controller 费用、模态名及效用单位，不能直接换算或省略控制开销。

这些命题给出明确的优化对象、拒绝条件及执行边界；没有证明当前 actor 已最优、九候选穷尽所有策略，或自然全模态生成已完成。
