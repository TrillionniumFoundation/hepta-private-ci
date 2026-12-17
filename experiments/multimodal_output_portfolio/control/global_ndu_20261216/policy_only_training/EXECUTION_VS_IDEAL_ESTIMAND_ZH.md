# 将执行程序目标与理想连续模型目标分开验收

状态：数学与前瞻评估合同。没有新增样本、随机数、训练、回放或验收结论；不修改已冻结单轮accepted=false。来源为本轮entry f4bb6270d3d64887a20a66021149886129a082c5、外层RUN4033b5eb92606807133bfeeba7edc1174e2b51ca，以及已发表TRACE_SCORE_RECONSTRUCTION_ZH.md b4b7d16aba1a9db29ca166adc071aaa6ca208d92。

## 1. 两个明确不同的 estimand

固定encoder/transition/decoder/成本、硬件算术profile、源码、目标和候选参数。令ω表示一次完整world的所有外部随机输入，不是单个决策。必须先指定其分布D。

A：实际执行程序的回报 \(R_\pi^A(\omega)\)。F64状态、有限count上限、实际categorical选择器、已声明终止和费用、实际外部评分算术都属于这个映射。固定正η与共同center c，定义
\[
J_\pi^A=E_D[u_\eta(R_\pi^A)],\qquad
u_\eta(r)=\frac{1-e^{-\eta(r-c)}}{\eta},
\qquad
CE_\pi^A=-\eta^{-1}\log E_D e^{-\eta R_\pi^A}.
\]
这里u和CE可取实数标量函数，输入r是实际保存F64字所代表的精确实数。η也须明确是F64字还是数学7/10，不能无说明混用。

另一个可选A目标是程序直接返回的F64 utility字的期望；那是更窄的可执行评分目标，并不自动等于上述实数CE。若选择它，仍需其全域幅宽和样本均值/阈值的可靠算术。

B：理想实数SDE/control模型的回报 \(R_\pi^B\) 与CE/J。它额外涉及理想law、事件/STOP边界、无截断样本和精确算术。相同源参数、同样的梯度公式或相同种子，不证明A=B。

A并非自动具有良好的真实任务意义。它的外部评分仍要与目标相符；当前teacher是固定四特征合成任务，不能由此变成文字/声音/图像/视频质量结论。

## 2. 对固定候选的heldout值比较，不要求训练梯度无偏

候选π1与基线π0必须在这批heldout数据产生前冻结；它们可以来自一次有偏梯度、任意确定优化器或人工提出。只要heldout具有所声明的真实分布、候选不借此调参/择优，值比较的概率论不以训练gradient是A或B的无偏梯度为前提。

因此本轮“missing original Torch u字”“continuous-law score与computed sampler可能不一致”是训练数值/理想模型研究问题；它们本身不构成未来A目标heldout验收必须解决的全部前置条件。当前冻结trial仍规定numeric_error未知则accepted=false，不能追认或回填。

若用heldout选择多个候选、反复看结果后继续训练，再次比较须用新的独立数据或预声明的联合/序贯界。已有的source hash或把同一批world换一个名称不能恢复独立性。

## 3. 当前16×64设计的概率合同

总体目标是16个固定prompt的均匀混合。对每个prompt有64个完整world，共N=1024个paired observations。两臂在同一world可使用common bases；pair内部不要求独立。需要不同world独立（或另有适合该依赖的集中界），每个prompt的分布正确；不要求跨prompt同分布。

该分层均值的期望正是固定16点目标，不是新prompt总体。static基线按prompt是确定数，广播64次不会制造64次额外actor调用，也不会破坏该固定常数与world噪声的配对分析。

固定PCG64 seed、不同seed、不同数组SHA、候选冻结后创建generator都不能作为数学IID证明。一个未来可明确的A合同是每world独立有限随机bits，再经固定程序映射；有限bits经变换的分布即D，不冒充精确连续高斯。单stream PRNG模型可以作为明确假设，但不能把它写成已由seed验证的事实。本轮没有改变随机源。

## 4. 有界回报、失败和执行终止必须先定义

需要每个待比较策略的A映射在D下定义并满足统一 \(L\le R_\pi^A\le U\)。runtime profile须相同或另计backend变化；只保存源码/包版本不能证明所有硬件逐位等价。

原程序遇非法base、非finite、中途domain错误或resource timeout会中止，没有事前定义这些world的回报。观察到这次全成功，不证明未来所有输入都成功。不能只条件化“没有失败”的幸存数据，然后仍宣称来自原D。

未来方案可事前定义总映射：明确失败/无输出的业务效用与实际费用，或证明失败概率为零，或另外给失败/截断概率及最坏幅宽代价。此选择会改变或收紧评估对象，必须在新的数据前冻结。当前study不重写失败world、不以补采样掩盖失败，也不追认新的failure payoff。

## 5. A目标的标量数值误差可在观察点可靠处理

设
\[
V=u_\eta(U)-u_\eta(L)>0,\quad
D_i=u_\eta(R^A_{1,i})-u_\eta(R^A_{0,i})\in[-V,V].
\]
独立（可不同分布）bounded differences给出单侧界
\[
\Delta J^A\ge \bar D-r_\delta,\quad
r_\delta=2V\sqrt{\log(1/\delta)/(2N)}
\]
的概率至少 \(1-\delta\)。两项事前比较各取δ=.025，可用union bound给同时置信；common coupling不保证实际方差下降，亦不影响该幅宽界。

若在每个实际保存R字上，以确定、可靠的算法得到
\[
d_i^-\le D_i\le d_i^+,
\]
则在同一概率事件上
\[
\Delta J^A\ge N^{-1}\sum_i d_i^- - r_\delta .
\]
这里不必先证明旧libm在所有possible world上的统一误差；可以直接用观察点的严格实数函数区间。全域V与独立输入假设仍不可少。计算区间/其平均和半径都须向保守方向处理，未算出区间就不接受。

一种本轮数值幅度下可实现的标量办法：将η和R字转为exact Fraction，令 \(x=-\eta(R-c)\)。当 \(|x|\le1\) 时，Taylor截断
\[
S_n(x)=\sum_{k=0}^{n}x^k/k!,\qquad
|e^x-S_n(x)|\le 3|x|^{n+1}/(n+1)!
\]
给严格有理上下界，因为 \(e^{|x|}<3\)。再作精确有理减法/除正η可包住u；无需重跑模型或相信两组Decimal结果接近即为证明。对更宽x需另行冻结合适的范围缩减和余项，不默许这个范围外公式。

这条观察点方法可把原保存的NumPy utility字与真实u区间比较，也可以完全使用区间样本均值。它证明的是A目标的观察点scalar处理，不证明R_A接近R_B。当前后验validator只做math.expm1/数值诊断，没有实现这里的严格区间，故其accepted始终false。

## 6. 直接partition比较可避免在接受门中求log

η>0、正有限partition、同一root和相同η时，J_A的严格提高等价于CE_A的严格提高。若只要求正提高，比较 \(E[h_0-h_1]>0\)，其中 \(h_i=e^{-\eta(R_i^A-c)}\)，不需要求log。

若要求CE提高至少ε≥0，精确等价条件为
\[
E[e^{-\eta\varepsilon}h_0-h_1]\ge0.
\]
因此也可直接为该paired变量做有界置信下界和标量区间。其幅宽为
\((1+e^{-\eta\varepsilon})(b-a)\)，
\(a=e^{-\eta(U-c)},b=e^{-\eta(L-c)}\)。
只要center相同，归一尺度不改变本root判断；按prompt任意center/归一化再混合会改权重。

如果需要报告CE值或数值gain，再从正partition置信区间作单调log变换并包住scalar log。不能把J提高的数值大小直接标作同样大小的CE提高。平均conditional CE仍须逐prompt的partition/log处理，不能用上述joint混合偷换目标。

## 7. 从A升到B仍需要真正的模型/采样误差

以下是可用的充分条件，不是本项目已经取得的界。

若每arm有相同coupling且 \(|R_\pi^A-R_\pi^B|\le e_\pi\) 几乎处处，则cash-additivity与monotonicity给
\[
|CE_\pi^A-CE_\pi^B|\le e_\pi.
\]
A比较的CE gain下界再减 \(e_0+e_1\)，才成为B的下界。

若两种terminal reward law均在同一[L,U]内、其TV距离（sup_A convention）≤δπ，则令W=U−L，
\[
|CE_\pi^A-CE_\pi^B|
\le \min\{W,\eta^{-1}\log[1+\delta_\pi(e^{\eta W}-1)]\}.
\]
证明：partition差≤δπ(b−a)，较小partition≥a，再用log比值界；W来自CE均在[L,U]。这不是把payoff supnorm nonexpansive误作law距离的系数1。

部署backend变化、count截断、不同normal/exp离散输入、boundary/STOP处理和失败映射都可能进入这些误差。仅观察有限world上的误差小，不提供总体δπ或eπ。若回报无界，上述bounded-TV式不能直接使用。

## 8. 对当前工作的具体含义

当前实际trial及其接收规则保持不动。后验先核原件、费用/参数/路径/一次score，再如实报告实际heldout值与unknown。未来独立冻结的A评估可以比“先证明整个连续模型与数字程序等价”更早给出有效的执行目标比较；B仍保留单独误差账本。

这一分离允许先验证真正运行的控制器是否在定义清楚的任务上改善，再逐步证明它逼近理想NDU/Hepta控制模型。它不把工程通过、固定seed复现、gradient接近或理论存在性等同于真实训练收益。
