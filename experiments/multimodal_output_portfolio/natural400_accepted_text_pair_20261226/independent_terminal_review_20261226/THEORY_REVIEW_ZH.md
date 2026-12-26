# 已接受文本 owner 的静态—动态 CE 支配：独立审查

## 结论与审查边界

对 stage372 保存的同一 owner、同一八行输入、同一硬目标及同一终端收益表，两条外部 CE 界成立：

\[
\operatorname{CE}_{\rm dyn}\leq \operatorname{CE}_{\rm static}-\frac1{2000},
\tag{1}
\]

以及在每个非终止可见历史两种 Refine 动作的真实概率各不小于 \(1/16\)、深度 2 强制 Emit 时，

\[
\operatorname{CE}_{\rm dyn}\leq \operatorname{CE}_{\rm static}
-\frac{113}{64000}.
\tag{2}
\]

这里是精确收益表和真实归一化概率定义的实数 CE；不把保存的 IEEE 浮点返回当作实数包围。结论仅限制这个固定生成器和已曝光 train8 上的概率重分配。它不证明新权重、总体风险、一般递归 NDU 或所有自然任务的最优性。

本次独立审查直接读取已发布的完整 RESULT，使用 BigInt 有理数重新检查保存的质量、费用、路径差值及概率字节。没有运行模型、encoder、QVI、head、codec、exp/log、C0、采样或任何旧资格。没有重新下载或验证 633932724 字节的大原档，没有重新解码媒体。媒体质量的任务语义及原件保全继承已经发布的实际运行和根审；本次证明所需的表内精确代数重新独立核对。

## 1. 精确来源与实际观察

结果提交：

- e685de02db9d23c5176fb324938e65aca83c4a48
- 目录 experiments/multimodal_output_portfolio/natural400_accepted_text_pair_20261226/first_evaluation_v1
- source commit 191ae69db872a8301874ce10c363387e852f869c
- 原 RESULT blob 3d922f26b2beae09fcbdf35e3f5cea0a6d8f5012
- RESULT 长度 770766 字节，SHA256 892873d55169a682e50f41df6edcd3d104ee5465570a9cf46b1bf230ab74e609
- 同一 owner d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3

根已发布正常 job 1a2b206760b-d253-2ed46 的 exit0、完整持久输出及全原档审查。本次没有重新操作该 job。

保存的同 owner 比较有独立 static8 和完整 dynamic8；动态包含深度 0 的 1 个、深度 1 的 4 个、深度 2 的 16 个终止历史，共 21×8=168 行。加静态 8 行，共核对 176 行。全部 17 个参数块、825327 个字未更新。

原 IEEE 返回的显示值为：

| 量 | 保存的显示值 |
|---|---:|
| 历史原 C 的外部 CE | 0.7343182470373938 |
| 此 owner 的 static CE / NDU | 0.7453925636729573 |
| 此 owner 的 dynamic CE | 0.7347144157794537 |
| 此 owner 的 dynamic NDU | 0.6498217080511706 |

保存字的精确有理数差为：

\[
\text{dynamic CE word}-\text{static CE word}
=-\frac{96180205748379}{9007199254740992},
\]

\[
\text{dynamic NDU word}-\text{static CE word}
=-\frac{215206434882879}{2251799813685248}.
\]

这些等式是已返回浮点字的精确差，未重算 exp/log，也不声称包围理想实数目标。证明 (1)(2) 不依赖这两个近似目标显示值。

## 2. 本次独立重算的表内事实

对每行四种模态的原 Fraction 质量 \(q_1,\ldots,q_4\)，重新计算

\[
G=\frac18\sum_{k=1}^{4}q_k+\frac12\min_k q_k.
\tag{3}
\]

176 行均与原 joint、gross 完全相等。各质量属于 \([0,1]\)，Fraction 分子分母为规范、约分的精确整数。没有用十进制显示替代原分数。

同一行的 packet、target、setup fee 和 copy fee 在 static 与所有 dynamic 历史一致。抽象部署收费为

\[
P=\frac1{2000},\qquad
W_{\rm static}=15,\qquad
W_{\rm dyn}(d)=16+18d.
\tag{4}
\]

这表示原协议规定的部署 tariff，不能把它当作本次完整树枚举的真实计算次数或运行时间。

令 \(a_i\) 为第 \(i\) 行共同的 setup+copy fee，\(g_i\) 为该行 static gross，\(G_{i,h}\) 为终止历史 \(h\) 的 dynamic gross，\(d(h)\in\{0,1,2\}\)。保存净值满足

\[
S_i=g_i-a_i-15P,\qquad
R_{i,h}=G_{i,h}-a_i-(16+18d(h))P.
\tag{5}
\]

所有 168 对差值均按整数交叉乘积重新计算，并与根的完整表逐项相等。本次核实：

1. 深度 0 的 8 行满足 \(G_{i,\varnothing}=g_i\)，不是仅均值相等。
2. 深度 1 的 32 行和深度 2 的 128 行全部满足 \(G_{i,h}<g_i\)。
3. 每行精确满足
   \[
   R_{i,h}-S_i=(G_{i,h}-g_i)-(1+18d(h))P.
   \tag{6}
   \]
4. 因而全部历史满足
   \[
   R_{i,h}\le S_i-P-18P\,d(h).
   \tag{7}
   \]

需要整张表的逐行事实。仅“平均动态 gross 更低”或仅“当前 actor 的 CE 更低”都不足以推出任意重分配策略的结论。

## 3. 无动作下限时的固定表界

固定 \(i\)。令 \(Q_i(h)\ge0\) 且 \(\sum_h Q_i(h)=1\)，其支持限于已保存的合法终止历史。它可以来自任意满足这些条件的动作/可见事件 law，也可视为更大的终端分布放松。改变 law 只改变这些固定收益的权重，不能同时改变目标、hard payload、条件收益或费用。

对任意 \(\eta>0\)，由 (7)：

\[
\begin{aligned}
\sum_h Q_i(h)e^{-\eta R_{i,h}}
&\ge e^{-\eta S_i+\eta P}
       \sum_h Q_i(h)e^{\eta18P\,d(h)}\\
&\ge e^{-\eta S_i+\eta P}.
\end{aligned}
\tag{8}
\]

令上下文权重 \(w_i\ge0,\sum_iw_i=1\)，在静态/动态比较中完全相同。本轮为固定 \(w_i=1/8\)。定义

\[
M_{\rm dyn}=\sum_iw_i\sum_h Q_i(h)e^{-\eta R_{i,h}},
\qquad
M_{\rm static}=\sum_iw_i e^{-\eta S_i},
\qquad
\operatorname{CE}=-\frac1\eta\log M.
\tag{9}
\]

对 (8) 加权并用 \(-\log(\cdot)/\eta\) 的单调递减性，得到 (1)。原外部目标取 \(\eta=4\)。

如果允许完全自由的无 floor 终端控制，始终在根 Emit 的抽象策略达到额外费用 \(P\) 且无 gross 损失，因此 (1) 在这个放松类中可以取等。有限盒 softmax / 原共享 actor 未必能实现这一纯动作，不能把这个放松类的可达性替换成原神经参数类的可部署性。

## 4. 保留两种 Refine 下限时的深度界

再假设每个深度 0 或 1、具有正概率的可见历史，两个 Refine 动作的真实条件概率分别不小于 \(1/16\)。因此当时的总继续概率至少为

\[
\alpha=\frac18.
\]

停止深度 \(D\in\{0,1,2\}\)，深度 2 强制 Emit。对每个上下文分别有

\[
\Pr_i(D\ge1)\ge\alpha,
\]

\[
\Pr_i(D\ge2)
=\mathbb E_i\!\left[
 {\bf1}_{\{D\ge1\}}\Pr(\text{再次 Refine}\mid H_1)
 \right]
\ge \alpha\,\Pr_i(D\ge1)\ge\alpha^2.
\tag{10}
\]

由尾和恒等式，

\[
\mathbb E_i[D]
=\Pr_i(D\ge1)+\Pr_i(D\ge2)
\ge\frac18+\frac1{64}
=\frac9{64}.
\tag{11}
\]

这不要求两个 innovation 分支各为 \(1/2\)，不要求两次动作独立，不要求不同上下文共享同一概率。它要求事件 law 的真实非负归一化与所到达历史上的动作下限；不能把未归一化权重当概率。

## 5. 逐上下文 Jensen 与更强 CE 界

由 (7) 和指数凸性，在每一行分别有

\[
\begin{aligned}
\mathbb E_i e^{-\eta R}
&\ge e^{-\eta S_i+\eta P}
       \mathbb E_i e^{\eta18P D}\\
&\ge e^{-\eta S_i+\eta P+\eta18P\,\mathbb E_iD}\\
&\ge e^{-\eta S_i+\eta P(1+18\cdot9/64)}.
\end{aligned}
\tag{12}
\]

而

\[
P\!\left(1+18\frac9{64}\right)
=\frac1{2000}\frac{113}{32}
=\frac{113}{64000}
=0.001765625.
\tag{13}
\]

再按相同 \(w_i\) 混合，得到 (2)。

这里必须先有逐行的深度下界，才可提取相同的矩乘数。单独给出全队列平均深度下界，未必能推出同一 CE 界，因为各行的 \(e^{-\eta S_i}\) 不同。

Jensen 界是保守界，未宣称是该 floor 类的最紧 CE 上界。实际所有 refined gross 还严格下降，完整原报告的数值差也更大，但本次没有为此执行新的优化或超越已保存数据的数值计算。

## 6. IEEE 概率与真实归一化 law 的严格区分

独立检查了全部 22 个 policy F64 字块的原 bytes SHA，并精确解码二进制有理数。40 个非终止 dynamic 行的三种 action 原字均满足 \(p_a\ge1/16\)；将每行原字按其精确正和归一化后，这 40 行仍满足三动作下限。static 和深度 2 行均为精确 \((1,0,0)\)。

同时读取了 168 个保存的 path-mass F64 字，每个字均核 SHA、有限性、非负性。八行精确总和 \(Z_i=\sum_h m_{i,h}\) 与 1 的差如下：

| bank index | \(Z_i-1\)，精确有理数 |
|---|---|
| 8 | \(-13/144115188075855872\) |
| 9 | \(-5/36028797018963968\) |
| 10 | \(19/288230376151711744\) |
| 11 | \(-19/144115188075855872\) |
| 12 | \(-3/36028797018963968\) |
| 13 | \(17/144115188075855872\) |
| 14 | \(-31/288230376151711744\) |
| 15 | \(-1/36028797018963968\) |

八行均不精确等于 1。额外的纯有理数检查确认，对解释性 law \(Q_i^*(h)=m_{i,h}/Z_i\)，每一行都有 \(\sum_h d(h)Q_i^*(h)\ge9/64\)。所以这个明确归一化后的固定终端 law 也满足 (12) 所需的期望深度条件。

必须区分：

- 将原 policy 字逐行归一化，再给真实归一化事件 law 构造的抽象控制策略。
- 将已经保存的终端 path-mass 字逐行归一化得到的 \(Q_i^*\)。
- 原程序以 F64 的 log/exp、乘加和近似质量和返回的 IEEE CE。

前两种是明确的实数概率解释；本审查没有证明它们与原机器执行逐字相等。原程序的浮点中间舍入可能使它们不同。对第三种，保存字差已精确核对，但没有重新给 exp/log 舍入包围。

即使忽略机器 exp/log 误差，对未归一化 \(m_{i,h}\) 的实数变换也不能无条件直接套概率 Jensen。若只知道 \(0<Z_{\min}\le Z_i\le Z_{\max}\)，则原始质量变换与按行归一化变换之差至多位于
\[
-\frac{\log Z_{\max}}{\eta}
\ \le\
\operatorname{CE}_{\rm raw\ mass}-\operatorname{CE}_{\rm normalized}
\ \le\
-\frac{\log Z_{\min}}{\eta}.
\tag{14}
\]
这只是一般代数范围，没有在本次执行任何 log 或误差包围计算。

## 7. 可据此作出的训练判断

对当前固定收益表，仅调整 actor、停止概率或可见事件权重不能使带动态额外费用的外部 CE 超过同 owner static。保留 floor 时，(2) 给出更强的统一损失下界。没有必要再把这张固定表上的更好概率分配误当作能够创造新质量的学习方向。

可以改变结论的后续工作需要明确改变其前提，例如使 forward refinement / 状态转移 / 读出产生更高的条件 gross，或新增实际不支付动态初值/强制细化费用的静态 bypass。新增 bypass 是新部署动作及收费合同，不能在旧 dynamic profile 中免费去掉费用。是否有净收益仍需同 owner 静态比较与实际 hard CE 验收。

这里不把 head-only 等同于全仓训练能力上限，不否认同输入下有计算预算约束的 refinement 一般可能有价值，也不声称只要改 forward 就必定成功。结论只说当前这张收益表提供不了这种收益。

## 8. 未证明的事项

- 没有样本外、无偏总体或未见自然数据结论；八行均已曝光。
- 没有新权重、新目标、新 owner 或新候选树的结论。
- 没有由外部 CE 支配推导一般递归 C0/NDU 支配。原动态 NDU 返回继续作为原数值证据保存。
- 没有证明共享神经 actor 可以达到任何放松类的极点。
- 没有把部署 tariff 当作完整 21 支枚举、codec、日志和媒体处理的实际工作。
- 没有再验证原大 ZIP、所有帧、媒体原 bytes 的生成真实性或解码质量；这些沿用已发布的实际记录与根审。
- 没有运行新的模型、资格或优化，也没有修改原 source、结果或 Git ref。

## 可复核材料

配套 READ_RETAINED.js 是纯 JavaScript 函数体，输入为原 RESULT、根的完整差值表以及标准 SHA256 bytes 函数；只做 BigInt 和已保存字节的哈希/解码。READONLY_RESULT.json 保留全部 168 对净值/gross/费用差、40 个 action 行归一化检查及八行精确 mass/depth。其首次运行成功，无数值重试。

