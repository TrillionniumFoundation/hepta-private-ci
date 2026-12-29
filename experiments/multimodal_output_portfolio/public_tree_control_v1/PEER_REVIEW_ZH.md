# 公共信息生成树证明：独立全文审阅

审阅者：`/root/runtime_hia`。状态：独立数学与源码审阅；未运行模型、参考入口、H、编译、梯度或随机实验，未修改原稿或普通 refs。

## 独立审阅结论

**核心控制最优命题、导数公式、精确细化门槛和 3/8 剪枝常数均成立，未发现能在冻结任务前提内推翻它们的反例。** 可以据此继续设计保存结果的公共树 DP。

需要补清楚的是三类边界：

1. **原 HCSN 的近似公式切换并不处处连续。** 固定参数下的价值与控制最优结论不受影响，但不能把所有切换点概括成存在 Clarke 广义梯度的普通拐点。
2. **实数半群不等于原 binary64 计算的逐字恒等。** 保存数据分析应明确沿原递推重算，不能用 `exp(d * kappa)` 的一次流替换两次原流后宣称逐 bit 等价。
3. **可零新增 forward 完成双 split 分析的是已保存的 8 个 initial/final 快照。** 中间训练 step 的报告只有 train law，不能补称已有相应 eval 路径值。

另外，平滑最大值的定义应显式写出 **tau > 0**。这是定义域补充，不涉及模型、参数或控制目标的变更。

### 审阅范围

完整读取了：

- `PUBLIC_TREE_OPTIMUM_ZH.md`：9,772 B，155 行，SHA256 `1f3b1fcf22623344468ec95b7a13acde851bfca0832c3adb005d69c48e7f4a00`。
- `/tmp/ndu_root_recovery_r338_282018/COHORT_BUNDLE.original.json`：482,815 B，SHA256 `e65de4efa2678b0179530c9084ea179e3634ecafbf71c6e036b9f39ae83e70df`。

对 bundle 内的 `objective.py`、`attempt.py`、`binding.py`、`config.py`、`data.py`、`evaluation.py`、`training.py`、`run.py`、`io_bound.py`、三个原模型依赖及 `INFORMATION_AND_ABI_ZH.md` 作了全文核对；读取成员的实际 bytes/SHA 均与各自封存值相符。下文所述源码均是这一个固定 bundle 的原文，不是重新加载或运行的模型。

本次没有导入模型，没有执行模型、参考入口、H、编译、梯度或随机实验。结论来自源码与解析推导。文件读取和 SHA 校验不计作模型或数学参考入口执行。

## 1. 21 路径最优性与公共可实施性：接受

源码确实满足证明所用的较强前提，不能只将它简写成“没有外部反馈”：

- `binding.public_inputs` 只产生固定模板与四个模态 cue，不接收 world、split、目标、数据索引或 RNG。
- `CohortAttempt.capture` 先调用同一个 `InitialStatePortfolio.enumerate`，完成公共图捕获与绑定；之后 `value` 才取得八个 assessor worlds。
- 原 `encode/refine/decode` 在固定参数、公共 cue 和动作历史下确定。
- `refine` 仅更新所选模态的状态；其 rates 可依赖联合前态，但联合前态本身仍是公共历史的确定函数。
- actor logits 也来自同一公共图，没有逐 world actor。
- 固定任务的 world law 是每个 cue 下八个等权世界；root law 是四个 cue 等权。`objective.assess` 先计算逐 world 终端效用，再作 `terminal.mean(1)`，之后才调用 cohort 递推。

因此，在正概率公共动作历史上，

\[
b(w\mid q,a_{0:t-1})=b(w\mid q)
\]

与实际接口相符。独立随机化不会提供隐藏世界信息。

直接写出当前深度二的 Bellman 式，更容易看到为什么恰是 21 个固定路径。令 \(g_\varnothing,g_a,g_{ab}\) 都已经包含对应累计终端费用，则

\[
V_a^*=\max\left\{g_a,\;\max_b\Phi_\kappa(g_{ab})\right\},
\]

\[
V_\varnothing^*
=\max\left\{g_\varnothing,\;\max_a\Phi_\kappa(V_a^*)\right\}.
\]

由严格单调性与半群，

\[
V_\varnothing^*
=\max\left\{
g_\varnothing,\;
\max_a\Phi_\kappa(g_a),\;
\max_{a,b}\Phi_{2\kappa}(g_{ab})
\right\}.
\]

这正是

\[
V^*(q,\theta)=\max_{p\in\mathcal P_q}
\Phi_{d_p\kappa}\!\left(\mathbb E[G_p\mid q]\right).
\]

每个节点的概率混合不超过该节点最大的动作值；完整概率单纯形包含单点分布，所以确定性选择可达到该上界。四个 cue 是不同的公共输入，可以各自固定一个路径，故全局 root 均值是四个 \(V_q^*\) 的平均。

原稿已经正确保留的限制应继续保留：

- 这里允许的是完整公共历史控制集合，不等于有限 logits 的共享 softmax actor 已精确实现所有边界策略。
- 不能逐隐藏世界选路径，再把这些选择称为公共控制。
- 内部生成状态确定也是必要前提。将来若生成器本身产生会被控制器观察的随机结果，哪怕没有外部传感器反馈，也需重新建相应公共树，不能直接保留本次 21 条固定路径公式。
- 该最优值针对冻结经验 law；源码也明确不声称已经识别人口条件 law。

没有必要为上述结论新增 forward。

## 2. 半群与软路径混合：接受，但须分开实数与浮点语义

令 \(E=e^k\)、\(D=4+(1-E)v\)。在 \(v\in[-4,0]\)、\(k\ge0\) 上，\(D>0\)，且

\[
\Phi_k'(v)=\frac{16E}{D^2}>0,\qquad
\Phi_a(\Phi_b(v))=\Phi_{a+b}(v).
\]

原 `objective.recursion` 的顺序是：

1. STOP 的终端值；
2. 各 child 值先经过一次流；
3. 按该公共节点 actor 概率求平均。

因此，随机策略的根值确实为

\[
J^\pi
=\pi_{\varnothing,0}g_\varnothing+
\sum_a\pi_{\varnothing,a}
\Phi_\kappa\!\left(
\pi_{a,0}g_a+
\sum_b\pi_{a,b}\Phi_\kappa(g_{ab})
\right).
\]

它一般不同于按完整路径概率平均确定路径值。

还可以给出更强的解析判断。对 \(\kappa>0\)，

\[
\Phi_\kappa''(v)
=\frac{32e^\kappa(e^\kappa-1)}
 {[4+(1-e^\kappa)v]^3}>0.
\]

所以，同一公共策略诱导的路径分布满足

\[
J^\pi\le \sum_p \Pr_\pi(p)\,J_p\le\max_p J_p.
\]

只要一个被正概率到达的子节点混合了不同 continuation 值，第一处不等式可以严格。故“路径 Gibbs 加权均值”既不能冒充原递归 NDU，也不能用作原 actor 值的替代。

### 必须保留的数值边界

原代码逐边使用 `growth = math.exp(kappa)`，每次 `flow` 都经过 binary64 运算。因此：

- 两次原浮点 `flow`；
- 一次使用 `math.exp(2 * kappa)` 的 `flow`；
- 将同一 binary64 growth 视为精确实数后进行代数复合；

是三个需要分别说明的计算口径。实数半群不能自动证明前两者逐 bit 相同。

下一份保存数据 DP 宜保留原逐边递推顺序，并把直接路径公式作为解析一致性关系。若要宣称安全剪枝或真实实数最优路径，而候选间隙接近计算误差，则必须有误差证书；原 `NUMERIC_ATOL` 只是既有浮点诊断容差，不是自动获得的全域误差上界。

平滑目标的界

\[
V^*\le S_\tau\le V^*+\tau\log21
\]

正确，请在定义中显式加入 \(\tau>0\)。

## 3. Danskin、完整 law/clock 导数与 actor 参数：主体接受

在固定公共树、固定路径集合、路径值在所讨论点可微的条件下：

- 唯一赢家：\(D V^*[h]=D J_{p^*}[h]\)。
- 多个活跃赢家：\(D V^*[h]=\max_{p\in A(\theta)}D J_p[h]\)。

原稿正确拒绝将某个字典序赢家的梯度称为所有方向的唯一导数。最简单的辨别是 \(\max(\theta,-\theta)\)：任选一个活跃分支的梯度，不能代表两个方向的方向导数。

流的 clock 导数为

\[
\partial_K\Phi_K(g)
=\frac{4e^K g(4+g)}
 {[4+(1-e^K)g]^2}
=\Phi_K(g)\left(1+\frac{\Phi_K(g)}4\right),
\]

故原式

\[
D J_p
=\Phi_{K_p}'(g_p)Dg_p+
J_p\left(1+\frac{J_p}{4}\right)DK_p
\]

正确，符号也正确：在内部负效用域，增加 clock 会降低值。

而

\[
Dg_p=\sum_w b_w DG_p(w)+\sum_w G_p(w)Db_w
\]

是完整乘积法则。当前任务固定 \(b\)、\(\kappa\)、\(c\)，因此 \(Db=DK=0\)；若一般化到可变费用，则 \(DG_p\) 还应包含 \(-d_pDc\)。若 \(K_p=d_p\kappa\)，则 \(DK_p=d_pD\kappa\)。

公共 root law 可变时，在唯一赢家的光滑域，

\[
D J^*
=\sum_q\lambda_q\,D J^*_q+
\sum_qV_q^*D\lambda_q.
\]

发生 ties 时，第一项应按各 cue 的活跃路径方向导数处理。law 的导数还要满足归一化约束；可变支持、信息分区或随机 clock 并没有被这组固定有限树公式自动覆盖。

### 原参数结构与梯度验收

`InitialStatePortfolio.actor` 的两张参数只用于 `log_policy`。`encode/refine/decode` 不读取 actor 参数。所以，对原稿讨论的自由公共控制最优值，这两张参数的梯度确实应为零或未使用。

但旧训练入口明确要求：

- `CohortAttempt.backward`：29 个参数梯度全部 present；
- `training.train`：梯度 key 集必须等于全部模型参数；
- `training.update`：逐参数读取 `gradients[name]`。

因此，后续若训练精确控制包络，不能直接沿用原 29-present 资格门。保存结果 DP 本身不需要改变这些接口；将来真训练应另行明确 actor 参数冻结/未使用的处理，不能靠人为接入零值路径伪造“参与了目标”的证据。

还应区分两种时间：原 body 的 `affine_coefficients` 中 `dt` 是可学习的内部状态演化量，其导数进入 \(DG_p\)；本任务估值 \(\kappa=1/16\) 是独立冻结参数。它们不是已证明相等的物理服务时长。

## 4. 一处需要精确补文的梯度边界：原近似切换有跳跃

原依赖 `upstream.model.affine_coefficients` 使用：

```python
near = gap.abs() < 1e-4
blend = torch.where(
    near,
    1 + gap * (-.5 + gap * (1/6 - gap/24)),
    -torch.expm1(-gap) / safe_gap,
)
```

令

\[
T(x)=\frac{1-e^{-x}}x=\int_0^1e^{-tx}\,dt,\qquad
P_3(x)=1-\frac x2+\frac{x^2}6-\frac{x^3}{24}.
\]

由指数函数的四阶 Taylor 余项，对于 \(x\ne0\)，

\[
T(x)-P_3(x)>0.
\]

所以在 \(x=\pm10^{-4}\) 两个分支并非严格连续拼接。差值很小，但非零。除非后续乘数恰好使该差异消失，完整路径值也不能自动被视为在该点局部 Lipschitz。

这不影响固定参数下的 max-path 值、半群、费用门槛或剪枝证明。它影响的是“所有算子边界均可使用广义梯度”的读法。

建议将第 4 节的边界说明最小补成：

> 上述微分结论用于固定路径集合、且相关路径值可微的参数点。clamp 等局部 Lipschitz 边界可另按已说明的广义导数语义处理；原 affine_coefficients 在 \(|gap|=10^{-4}\) 的截断多项式/指数比值切换并非严格连续拼接，不能自动宣称该点具有 Clarke 广义梯度。此处须分别保留实际分支值与边界行为，不把 autograd 选定分支的返回值当作全函数的经典或广义梯度证书。

这是对已存在实现的适用范围澄清，不要求更换原 body 或调整阈值。

## 5. 精确细化门槛：接受，费用位置正确

STOP 值 \(v=-\bar L_s-dc\) 已经包含过去费用；再细化一步的终端值为 \(v+\Delta\bar L-c\)。将新增费用放在流内部，符合原 `terminal = -loss - STEP_FEE * depths` 的语义。不能改成流后任意扣费。

对负 clock 延拓，\(\Phi_{-\kappa}\) 在整个 \([-4,0]\) 上分母为正，且是 \(\Phi_\kappa\) 的递增逆。因此

\[
\Phi_\kappa(v+\Delta\bar L-c)>v
\iff
\Delta\bar L>c+\Phi_{-\kappa}(v)-v.
\]

展开得到

\[
\sigma_\kappa(v)
=\frac{-v(4+v)(1-e^{-\kappa})}
 {4+(1-e^{-\kappa})v}\ge0,
\]

没有符号错误，两个闭端点也成立。

又因为

\[
e^{-\kappa}\le\Phi_\kappa'(x)\le e^\kappa
\quad(x\in[-4,0]),
\]

原稿对正超额改善 \(\delta\) 的上下界正确。

根节点比较固定深度 \(d\) 路径时，用 \(dc,d\kappa\) 也正确；这没有授权把末层局部状态变化界直接用于整个中间子树。

## 6. 3/8 与 Frobenius 充分剪枝：接受

源码的损失缩放与稿件完全一致。设 \(r\) 是隐藏三个模态的完整残差拼接，则：每模态先作 768 维均方，隐藏三个模态再平均，随后乘 `DIMENSION`。故 `scaled = ||r||² / 3`，进而

\[
L(r)=\frac{\|r\|^2}{3+\|r\|^2}.
\]

这里没有遗漏或多余的 768 因子。

梯度为

\[
\nabla L(r)=\frac{6r}{(3+\|r\|^2)^2}.
\]

令 \(t=\|r\|\)，其范数

\[
f(t)=\frac{6t}{(3+t^2)^2},\qquad
f'(t)=\frac{18(1-t^2)}{(3+t^2)^3}.
\]

全局最大值确为 \(f(1)=3/8\)。

末层只修改一个隐藏模态时，取该模态完整的 24 维状态——boundary 与 ready 合并——有

\[
\Delta\bar L
\le\frac38\|W_m\Delta h_m\|_2
\le\frac38\|W_m\|_F\|\Delta h_m\|_2.
\]

该界不含隐藏目标，逐 world 成立，因此条件平均也成立。

- \(B_m\le c\) 是 law 无关的充分支配条件。
- \(B_m\le c+\sigma_\kappa(v)\) 依赖所使用的 STOP 条件值；不能把 train-law 的强门槛直接挪作 eval-law 最优值剪枝。
- 已观测模态的末层更新不改变隐藏残差，但仍支付新增费用，故末层支配成立。
- 原 `rates` 读取联合状态，第一步更新已观测模态仍可能改变下一步隐藏模态的 rates；所以不能将末层结论扩成“整个路径永远无需更新已观测模态”。

浮点实现还应涵盖实际 readout 误差：实数式中的 \(\Delta y=W_m\Delta h_m\) 若在机器计算中变为 \(W_m\Delta h_m+\varepsilon_a-\varepsilon_s\)，就应把该误差计入变化范数的上界，或直接对实际预测差建立外包围。只给 Frobenius 范数的舍入界并不自动覆盖 readout 的全部误差。

## 7. 差距分解与保存数据 DP 的准确边界

同一 root law、同一 world law、同一费用/clock/profile 下，

\[
J_{\rm mean}-J^\pi_\theta
=(J_{\rm mean}-V^*_\theta)
 +(V^*_\theta-J^\pi_\theta)
\]

是恒等式，且第二项非负。第一项有号，不能误称非负的“生成器次优度”。

若 \(J_{\rm mean}>V^*_\theta\)，保持当前生成器不变，仅改变公共动作策略确实无法追上该基线。它不证明生成器参数类无解，也不证明均值预测器是 bounded-loss 的最优预测器；原 baseline 源码已经明确保留这个区别。

### 后续分析应固定的字段和范围

1. **所有 arm 都用正确的 `cohort_ndu` 比较。** 不要根据训练 arm 直接使用 `training_objective`；后者可能是 risk-neutral 或 row-first 目标。否则非负控制 gap 的前提会被改变。
2. **train 选路径，eval 仅按同一路径评分。** eval-law argmax 可以另报为事后上界，不能反馈路径选择。
3. **双 split 快照为现有 8 个完整 initial/final。** `run.experiment` 每个 seed 保存一个 shared-initial 双 split 评估，并为三个 arm 各保存 final 双 split 评估，合计 8 个。`training.train` 的中间 step 使用 `value(bank, ("train",))`，保存的是 train 观测；没有相应中间 eval 路径值。不能在零新增 forward 的口径下补称有这些 eval 数值。
4. **保存数据分析仍是数值计算，不是新增模型调用。** 应保留全部 21 路、所有 cue、所有既定快照、ties、原 actor 律及费用。`world_terminal`、`cohort_terminal` 与公共节点律都有原保存来源，不必重新生成预测。
5. **不可把经验最优提升成人口或真实媒体最优。** 原数据是冻结特征、历史 eval；此处不新增自然媒体 decoder，不证明人口条件 law，也不证明物理延迟收益。

建议将第 7 节的数据分析句最小补为：

> 所有已保存训练 step 可作 train-only 路径分析；零新增 forward 的 train 选路/eval 对照仅使用已保存两种 law 的 8 个 initial/final 快照。中间 step 没有保存的 eval 路径值保持缺失，不重建或补称已有。数值 DP 保留原逐边 flow 顺序，并明确实数公式、浮点复算与严格误差证书的区别。

**最终判定：核心数学接受；补上 tau > 0、实际近似切换的梯度范围及保存快照/浮点语义说明后，可直接作为下一份保存结果 DP 的证明依据。原稿无需改变控制目标、生成器、参数或路径集合。**

## 8. 本报告与后续修改的关系

本报告保存上一轮完整独立审阅内容。Root 随后仅授权在新文件 `PUBLIC_TREE_OPTIMUM_v2_ZH.md` 中加入四项补正及可选的同路径律 Jensen 上界；原 `PUBLIC_TREE_OPTIMUM_ZH.md` 保持原字。V2 是证明文字后继，不是模型源码、数值入口或运行结果。具体逐条来源、父件与新件 pin、完整正反补丁核验记录在同目录 `PEER_REVISION_MANIFEST.json`。
