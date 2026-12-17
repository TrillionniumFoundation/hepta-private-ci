# 下一 profile 的可达状态与更紧 teacher 回报范围

## 1. 结果与固定对象

对原 B14、gamma=1、62 个非 policy 参数冻结的 teacher 控制任务，预算使任意合法完整轨迹最多访问两种 channel。这一可达性约束把理想质量范围收紧为

\[
\frac{131}{324}<Q<\frac{80}{81}.
\]

计入全部 init、policy、refinement 和 decoder 费用后，可以先得

\[
\frac{2141}{8100}<R<\frac{1919}{2025}.
\]

进一步利用“正 target count 至少需要两次 paid decision”，可把上端收紧到

\[
\boxed{\frac{2141}{8100}<R<\frac{1838}{2025}}.          \tag{1}
\]

这些是对整个原 85 维 policy 类的理想完整轨迹范围，不是从样本极值推断的范围。原 actor 源、实验、硬件合同及已冻结 bounds 都不改变；下一 profile 若要用于执行程序目标，必须满足第5节的全域算术和失败映射条件。

精确来源：actor 39a098712a83959c9484a92588299a60b7d1aa37；外部 feature collector/scorer ab1ab98344b197e59ffae591afb2c5a2ec3bfba3；ONE_ROUND_PLAN d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c；已有非平凡性证明2419154c4476ae877d37ffbaff97223adf0e949e。它们固定了 one-hot teacher、最近 count readout、gamma=1 和全部 unit price=1/100。

## 2. 预算减少可达输出组合

原总预算14，初始化消耗2，并为 decoder 保留2；可用于 policy/refinement 的余额为10。每次实际 policy 调用必须支付1，四个 refinement cost 为2、3、3、4。

访问三个不同 channel，至少消耗

\[
(2+3+3)+3=11>10.
\]

所以任何完整合法动作历史至多有两个不同 channel 被推进。重复访问并不增加被访问 channel 的种类，但会覆盖该 channel 的最近 count。未访问 channel 的最近 count 始终为零。

这一步同时计了 policy 调用成本；若把三次 policy 省略，就会错误地认为三种 channel 可达。decoder reserve 也不能再次当作 refinement 可用余额。该结论对任意合法随机动作概率成立，不依赖该轮更新或新的采样。

## 3. 质量范围的严格证明

设

\[
a=\sigma(-2)=\frac1{1+e^2},\qquad
o(n)=\sigma(4\tanh n-2),\quad n\in\mathbb Z_{\ge0}.
\]

理想 readout 有 o(0)=a 和 a<=o(n)<=1-a。固定 target 为 one-hot e_j，质量为

\[
Q=1-\frac14\sum_i(o_i-1_{\{i=j\}})^2.
\]

最坏平方误差可由 target 保持 a、两个被访问的 wrong channel 取上界1-a、另一个 wrong channel 保持 a 给出。无论实际是否能同时达到这些端点，都有

\[
Q\ge1-\frac{3(1-a)^2+a^2}{4}
=\frac14+\frac32a-a^2.                               \tag{2}
\]

这也覆盖 target 已被访问的情况：其 target 误差不会更大，而且可变 wrong channel 数量更少。

另一方面，每个 wrong 输出至少为 a，target 输出至多1-a，故

\[
Q\le1-a^2.                                           \tag{3}
\]

有 a>1/9，因为 e^2<8。例如
e<1+1+1/2+1/6+(1/24)/(1-1/5)=87/32，
而 (87/32)^2<8。函数 1/4+3a/2-a^2 在 0<a<1/2 上递增。将 a>1/9 代入 (2)(3) 即得

\[
Q>\frac14+\frac16-\frac1{81}=\frac{131}{324},
\qquad Q<1-\frac1{81}=\frac{80}{81}.                  \tag{4}
\]

原先单纯把四个输出看成独立 [0,1] 坐标，会丢失这项预算产生的支持约束。

## 4. 费用与可选 dyadic profile

gamma=1 时，所有收费都在同一 root 单位；每个 logical work unit 价格为1/100。任何完整轨迹的总费用 C 满足

\[
\frac1{25}\le C\le\frac7{50}.
\]

下端是一次初始化和一次 decoder；上端来自总预算14。于是 R=Q-C 给出

\[
R>\frac{131}{324}-\frac7{50}=\frac{2141}{8100},\qquad
R<\frac{80}{81}-\frac1{25}=\frac{1919}{2025}.          \tag{5}
\]

原提出的 dyadic [1/4,31/32] 对 (5) 有精确余量：

\[
m_L=\frac{29}{2025},\qquad
m_U=\frac{1367}{64800}.                              \tag{6}
\]

还可进一步收紧上端。若 target 最近 count=0，target 输出仍为 a，wrong 输出增加只会降低质量。因此 Q<=Q_0，且

\[
R\le R_{\rm static}
=\frac{71}{100}+\frac a2-a^2
=\frac{309}{400}-(a-\tfrac14)^2
\le\frac{309}{400}.
\]

若 target 最近 count>0，至少发生了一次 refinement。第一次 refinement 后余额至少为10-1-4=5，因此原 B14 还必须进入第二次 paid decision；此时既未达到 H4，也未触发无可负担 refinement 的强制终止。到最终 emission 前，至少支付两次 policy 和一次 refinement，额外费用至少4/100，总费用至少8/100。故这一分支

\[
R<\frac{80}{81}-\frac2{25}=\frac{1838}{2025}.
\]

由于 309/400<1838/2025，两个分支共同给出 (1)。于是可选的更紧 dyadic profile 为

\[
[L_{\rm next},U_{\rm next}]=[1/4,15/16],
\]
\[
m_L=\frac{29}{2025},\qquad
m_U=\frac{967}{32400}.                               \tag{7}
\]

无论使用 (6) 还是 (7)，较小余量均为29/2025。这里没有把 learned STOP 的 policy fee 删除，也没有给真正 static STOP 添加一次 policy。

## 5. 从理想范围到执行范围所需的合同

不必先证明 F64 sampler 的整个 law 接近理想 Brownian law，才能讨论上述结构范围：对任意合法实际动作历史与非负整数 counts，在同一组 counts 上定义理想 frozen readout 和整数账本即可应用 (1)。

但将 (7) 用于执行程序的全域范围，仍须证明所有合法完整输出的确定算术误差。例如设四个 head 的统一误差为 epsilon_o，计算外部平方评分、费用和最终减法的附加误差分别为 epsilon_Q、epsilon_C、epsilon_sub；理想与计算 head 都在[0,1]内，则

\[
|Q_A-Q_{\rm ideal}|
\le\tfrac12\sum_{j=0}^3|o_{A,j}-o_{{\rm ideal},j}|
+\epsilon_Q
\le2\epsilon_o+\epsilon_Q,
\]
\[
|R_A-R_{\rm ideal}|
\le\epsilon_R
:=2\epsilon_o+\epsilon_Q+\epsilon_C+\epsilon_{\rm sub}. \tag{8}
\]

若得到全域 epsilon_R<=29/2025，(7) 的闭区间可用于这些完整输出。这个余量不是已经测得的误差，也不许可用少量样本误差替代统一证明。

进一步，若 tanh 的全域误差为 epsilon_t、raw readout 的附加误差为 epsilon_raw、sigmoid 算法相对实数 sigmoid 的误差为 epsilon_s，则 sigmoid 的1/4-Lipschitz 性给

\[
\epsilon_o\le\epsilon_t+\epsilon_{\rm raw}/4+\epsilon_s.
\]

这些误差须对应被准入的 Torch/CPU/F64 实现、非负整数 count 范围和实际运算顺序。源码 SHA、若干工程点通过或厂商函数名称都不自动提供这些统一数值界。

**失败映射是另一层。** 若执行目标 A 对失败/无输出赋予的回报低于1/4，例如质量0再扣真实费用，则全域 totalized 回报范围必须扩大为

\[
[\min(L_{\rm next},\inf R_{\rm fail}),
 \max(U_{\rm next},\sup R_{\rm fail})].
\]

abort-on-any-failure 的子事件证明不会自动使较窄的完整输出范围适用于该 totalized 目标。需要事前定义合适的失败目标、证明失败几乎不发生，或显式加入失败概率/幅宽代价。当前原 trial 未被补写失败回报或改变接受条件。

## 6. 对下一次分析的直接用途

在全部上述条件真正闭合后，可用更小的 V=u_eta(U_next)-u_eta(L_next) 构造下一 profile 的值比较界。确定 static 的每-prompt辅助半径仍为 V sqrt(log40/(2N))，两随机 arm 保持2V版本；当前 d797 和原 trial 继续使用旧 bounds，不追认替换。

训练时还可以事前固定一个 law-score baseline 来减少无关的共同回报偏置；这与更改 exponential 的 per-prompt center 不同。前者在正确的条件零均值 score 合同下保持目标梯度，后者可能改变 joint-root 权重。实际方差是否下降、额外计算费用及 F64 score 范围仍须各自说明。

本页新增的是预算可达性、正 target 所需的最低调用数、精确范围和数值余量；没有新增模型、抽样、积分、训练或数值 cohort。将这些约束放进状态和正算子计算，可以减少原本不可能的输出组合；扩大样本量不能替代这项结构信息。
