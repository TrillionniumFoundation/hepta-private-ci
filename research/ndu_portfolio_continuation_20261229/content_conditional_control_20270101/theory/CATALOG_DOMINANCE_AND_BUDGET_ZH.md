# 原经验目录的严格支配、硬预算与九根选择推论

## 1. 结论及资格范围

在原始 21 个 train captures 的经验支持、原价格、原八槽 front-loaded 动作及终端揭示时钟下，原十个计划的最优选择可以解析确定：**若 image1_video0 可行，选择 image1 加最大可行 video 前缀；否则选择 image0_video0。** 四轴外生硬预算只能截短这一严格递增链，不能使 image 与 video 出现依赖后验的取舍。

这是一项针对已绑定经验模型的严格结论。它不证明真实未知视频分布有相同支持，不证明全模态大模型最优，也没有运行新模型或真实反馈控制器。原 R4 的协议、数据、价格、模型与冻结源码均未改变。新增快速 backend 必须有新身份和响应合同；其实现及执行资格由独立对照建立。

本稿直接复核的源码前缀记为 P：

~~~
research/ndu_portfolio_continuation_20261229/natural_inputs/
shared_capture_conditional_selector_v1/actual/science_repo/
research/ndu_portfolio_continuation_20261229/natural_inputs/
~~~

以下为 P 内的实际来源，不是另造的模型：

| 来源 | 本稿使用的合同 |
|---|---|
| shared_capture_conditional_selector_v1/portfolio_catalog.py | PROFILE、PRICE_SPEC、十计划、八槽、四轴费用、owner 操作及 cleanup/close |
| shared_capture_conditional_selector_v1/conditional_law.py | 原 CellLaw、self-exclusion、image 的 cell mean 点值、配对四帧视频原子、向下量化 |
| shared_capture_conditional_selector_qualification_v1/qualification_reference.py | 从 binary64 精确提升的参数、八次 H 逆、每根 283 次 residual evaluation |
| shared_capture_conditional_selector_v1/return_contract.py | 有界 loss 与 bank 合同 |
| 当前 implementation/decimal_predictor.py、response_contract.py | 原可行目录逐项求值、共同 setup 根、固定费用及失败工作未知口径 |
| 当前 implementation/live_session.py | 真实 32 次操作上限、四轴预算及逐动作 owner 检查 |

绑定 train_bank.json 的原始字节 SHA256 为：

~~~
146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0
~~~

原件 35,193 bytes，模型 generation 为 9ca5f25ae07903ac56b2abc21ddf5379cad21f6619de69f9aaf86a6b8279d12e。仅从此前已读取且固定 SHA 的原件做标量支持检查；未再次采样。公开汇总见 [GENERATED_IMAGE_FEEDBACK_DATA_AUDIT.json](GENERATED_IMAGE_FEEDBACK_DATA_AUDIT.json)，不包含 bank 本体。

## 2. 精确支持与原终端目标

21 行完整 train 数据的四个 past-feature cell 数量是 (11,1,7,2)。逐字解码原 F64 loss words 得到：

| 量 | 数量 | 最大值 F64 word | 最大值显示 | 严格有理上界 |
|---|---:|---|---:|---:|
| image MSE | 21 | 3fb5e4be90482070 | 0.08552161238196887 | 1/8 |
| video frame MSE | 84 | 3f9ab709c790f739 | 0.02608886032634603 | 1/32 |

F64 words 对应精确二进制有理数；支持检查不是用四舍五入的十进制显示来判界。所有 loss 非负。故任意非空子集、self-exclusion 后的非空 cell，以及这些原子的任意概率重加权，仍满足

\[
0\le I_j<1/8,\qquad 0\le V_{jr}<1/32. \tag{1}
\]

原 CellLaw 实际使用 \(\bar I=\sum_jp_jI_j\) 作为 image 点值，**没有**把跨 capture 的 image 差异放入未来风险。视频是保持四帧配对关系的原子 \(V_j=(V_{j1},\ldots,V_{j4})\)。原目录的终端原子为

\[
G_{i,v,j}
=-\frac{i\bar I+(1-i)}2
-\frac{\sum_{r=1}^{v}V_{jr}+4-v}{8},
\qquad i\in\{0,1\},\quad v\in\{0,\ldots,4\}. \tag{2}
\]

实际传入求值器的是 \(g_{i,v,j}=\lfloor S G_{i,v,j}\rfloor/S\)，其中 \(S=10^{10}\)。若两项未量化终端收益逐原子相差至少 \(d\)，量化后相差严格大于 \(d-1/S\)。

支持为空时必须拒绝。特别是单元素 cell 自排除后为空，不能因为有本定理而绕过原 query/law 合同。以下所有选择结论均以合法、非空的经验 law 为前提。

## 3. 原 H、Phi 与可检验的比较引理

取原代码 binary64 精确值 \(\rho,\lambda,\beta\)，其 words 分别为 3f947ae147ae147b、3f747ae147ae147b、3fb999999999999a。不要将它们偷偷替换为十进制有理数 \(1/50,1/200,1/10\)。本证明仅需要以下宽松有理界，原精确值均满足：

\[
0<\rho-\lambda,\quad \rho+\lambda<1/32,\quad 4\beta<1,
\quad (\,\rho-\lambda\,)4>1/32. \tag{3}
\]

原 \(\Delta t=1\)，故

\[
H(u)=(1+\rho)u+\lambda\log\cosh u,\qquad
\Phi_p(x)=\sum_jp_jx_j-\beta\!\left(\sqrt{1+\operatorname{Var}_p x}-1\right).
\]

在 \(u\in[-4,0]\) 上，

\[
1<1+\rho-\lambda\le H'(u)\le1+\rho<33/32.
\]

所以令 \(a=32/33\)，对于区间内的逆像，

\[
a|x-y|\le |H^{-1}(x)-H^{-1}(y)|\le |x-y|. \tag{4}
\]

对正概率原子，

\[
\frac{\partial\Phi_p}{\partial x_j}
=p_j\!\left(1-\frac{\beta(x_j-\mu)}{\sqrt{1+\operatorname{Var}_p x}}\right)
\ge p_j(1-4\beta)>0.
\]

因此在 \([-4,0]\) 盒上 Phi 单调、平移等变，并且关于 supremum norm 的 Lipschitz 常数为 1。零概率原子不影响值。此处用的是原有非线性风险项，不是换成 entropic utility。

原终端属于 \([-1,0]\)。所有原 generation stage fee 非负且不超过 \(1/32\)；setup fee 也在此界内。由 \(\log\cosh4\le4\) 及 (3)，

\[
H(-4)\le -4-4(\rho-\lambda)<-4-1/32.
\]

Phi 对盒内子值位于其最小、最大值之间，所以 \(\Phi-c\in[H(-4),0]\)。每层逆像仍在 \([-4,0]\)。下述比较中的中间模型把两条费用逐槽取最大，仍满足同一费用界，故不会借域外计算证明域内结论。

**比较引理。** 在相同 law、相同观察树和相同至多 \(m\) 次 H 逆的时钟下，假设新计划的终端逐原子比旧计划至少好 \(\delta\)，两者费用序列为 \(c'_k,c_k\)。若均满足上述盒与费用条件，则

\[
V(G',c')-V(G,c)\ \ge\
a^m\delta-\sum_k(c'_k-c_k)_+. \tag{5}
\]

证明分两步。先固定旧费用，提高终端至少 \(\delta\)：Phi 的平移等变与单调性保留每层的常数增益，H 逆再至少保留 \(a\) 倍，因此收益至少 \(a^m\delta\)。再把费用改为逐槽 \(\max(c'_k,c_k)\)：每层 Phi 与 H 逆均非扩张，累计损失不超过正费用差之和。最后降低到 \(c'_k\) 只会提高值。证毕。

这一步不能简化成“新计划总费用较低，所以较好”：费用发生在不同槽，折现及非线性递归会区分它们。式 (5) 显式控制的是各槽正费用差。

## 4. 精确资源与费用

四轴顺序固定为 (dense_macs, neural_calls, events, output_bytes)，价格为 (10,1000000,10000,10) ticks/单位，每次 owner operation 另收 100000 ticks。增加模型动作的控制器槽操作在两计划间相同，不重复计入增量。

| 增量 | 四轴资源 | 不计 cleanup 节省的正费用上界 ticks |
|---|---|---:|
| image initialize + readout | (312832,2,28,3136) | 5,639,680 |
| video initialize + 第一帧 readout | (958464,2,256,12288) | 14,467,520 |
| video advance + 后续帧 readout | (411648,2,64,12288) | 7,079,360 |

这些费用包括新增的两次模型 member operation。已有八次 controller operation 是共同费用。第八槽按原公式另计所有 unfinished model、decision 的 stop 和最后 close；不能删除等待槽、把 finish 时间提前，或漏掉 cleanup。

定义 \(A_v=\mathrm{image1\_video}v\)，\(B_v=\mathrm{image0\_video}v\)。总资源及从 run 起点计算的全部 owner operation 数为：

| v | B_v 四轴 | A_v 四轴 | B_v 操作数 | A_v 操作数 |
|---:|---|---|---:|---:|
| 0 | (0,0,0,0) | (312832,2,28,3136) | 16 | 17 |
| 1 | (958464,2,256,12288) | (1271296,4,284,15424) | 18 | 19 |
| 2 | (1370112,4,320,24576) | (1682944,6,348,27712) | 20 | 21 |
| 3 | (1781760,6,384,36864) | (2094592,8,412,40000) | 22 | 23 |
| 4 | (2193408,8,448,49152) | (2506240,10,476,52288) | 23 | 24 |

操作数包含已准入的 3 次 setup/decision operation。原 PaidQuery 强制 used_operations_post_admit=3、maximum_operations=32；全部十项均小于上限，故该门不会逆转下文的支配替换。实际 owner 的逐动作准入、状态/绑定验证、retained bytes 限制、终止与恢复门仍须照常执行，本表不豁免它们。

## 5. 三个逐原子的严格支配关系

### 5.1 在相同 image 选择下，多生成一帧严格更好

由 (1)–(2)，增一帧的未量化收益超过 \(31/256\)。量化后仍大于 \(3/25\)。最大正费用是第一帧的 14,467,520 ticks，故八槽生成值满足

\[
V_{i,v+1}-V_{i,v}
\ge a^8(3/25)-14{,}467{,}520/S
=\frac{1353194488040235383}{14650089773343750000}
>0.0923676584>0. \tag{6}
\]

后续帧实际费用更低；忽略末帧使 cleanup 少一次的节省只会使下界更保守。

### 5.2 固定视频前缀，增加 image 严格更好

增加 image 的未量化收益超过 \(7/16\)，量化后大于 \(2/5\)。因此

\[
V_{A_v}-V_{B_v}
\ge a^8(2/5)-5{,}639{,}680/S
=\frac{1714888600214015077}{5493783665003906250}
>0.3121507334>0. \tag{7}
\]

### 5.3 image 加少一帧，严格支配 video-only

对 \(v=1,\ldots,4\)，

\[
G_{A_{v-1},j}-G_{B_v,j}
=\frac{1-\bar I}{2}-\frac{1-V_{jv}}8
>5/16.
\]

量化后仍大于 \(3/10\)。新计划在早期增加 image，删除最后一帧；原 cleanup 费用没有增加。逐槽正费用差之和最多是 image 的 5,639,680 ticks。于是

\[
V_{A_{v-1}}-V_{B_v}
\ge a^8(3/10)-5{,}639{,}680/S
=\frac{428463956871338359}{1831261221667968750}
>0.2339720580>0. \tag{8}
\]

可执行实现应使用等式中的精确整数分子/分母或 Fraction 重新计算，而非把十进制显示当阈值。原参数、support、价格、时钟或 rounding 变化时，不能复用这些常数。

## 6. 为什么四轴硬预算不能制造真实取舍

原资源向量满足

\[
R(B_1)-R(A_0)=(645632,0,228,9152)\ge0;
\]
\[
R(B_v)-R(A_{v-1})=(98816,0,36,9152)\ge0,\quad v=2,3,4. \tag{9}
\]

A_(v−1) 的操作数亦不超过 B_v：v=1,2,3 少一次，v=4 相同。因此，对任意向下闭合的四轴累计可行集合，只要 B_v 可行，A_(v−1) 也可行，且由 (8) 严格更好。所有非空 video-only 计划都不可能最优。

A_0 的四轴逐分量不大于任意非空 B_v。若 A_0 不可行，所有非空计划均不可行，剩下 B_0。若 A_0 可行，则由 (7) 优于 B_0；由 (6)，A_0,…,A_4 随 v 严格增值，且资源逐分量递增。于是最优项为最大可行 v 的 A_v。

这里的“向下闭合”指只要资源向量 r 可行，任意非负 r'≤r 也可行；包括各轴独立上限和固定非负权重的资源和上限。不包括提前 deadline、与中间状态有关的禁行动作、不同动作时钟、另一个价格函数或绕开原八槽的自由调度。若添加这些约束，要重新求证。

结论是**没有只靠改变原四轴上限而产生 image-vs-video 后验切换的预算区间**。A_v 仍构成质量与资源的非支配递增链；这里没有声称它们在质量—资源二维意义下互相支配。固定预算只是决定链的末端。

## 7. 可直接实现的九根 backend

对合法的初始 paid query：

1. 仍逐字校验 bank/provenance、原 profile/prices、原 model generation、self-exclusion 非空、四轴余额及 owner 身份。
2. 用整数资源和原 operations 规则得到可行目录；它只需最多十项资源比较，**不需计算各计划的 NDU**。
3. 对该固定 bank 验证 (1)、(3) 及 (6)–(9) 的有理证书。若不满足则显式 unsupported；不得对任意新数据默认支配。
4. 由第 6 节选择 A_v 或 B_0；只对所选计划运行原 fixed_value：保留原终端量化与原八槽 rate，恰好 8 根。
5. 预收本次 setup 根的固定工作价，再求同一个共同 outer H 逆，恰好再 1 根。

此 backend 保留原 generation argmax；它降低原目标中真实发生的求值工作费，不改变输出质量项、模型或计划。其响应应列出所有 feasible keys、支配证明绑定、唯一所选计划及该计划真正求出的值。原 CriticResponse/validate_value 要求全部计划预测值，故不能直接套旧 schema，也不能伪造未求解计划值。

原 reference.inverse 每根固定执行 2 次 bracket residual、280 次 bisection residual 和 1 次最终 residual，共 283。设原可行目录大小为 N，原路径计算 8N+1 根，新路径计算 9 根。成功完成时：

\[
C_{\rm scan}=1{,}300{,}000+283(8N+1),\qquad
C_{\rm fast}=1{,}300{,}000+283\cdot9=1{,}302{,}547. \tag{10}
\]

\[
\Delta c=(C_{\rm scan}-C_{\rm fast})/S=2264(N-1)/S.
\]

全预算 N=10 时，81→9 根，22,923→2,547 次 residual evaluation，setup ticks 从 1,322,923 降到 1,302,547，差 20,376。只有 B_0 可行时 N=1，原路径本来已是 9 根，费用不降低。

**新增检查的费用合同。** 新 backend 必须明确声明不变的 1,000,000 predictor fixed ticks 覆盖 bank 读取/解析、support/profile 校验、支配证书、可行性判断及响应序列化；另 300,000 是不变的三次 setup/decision owner operation。这里只减少真实不再执行的 residual 计数。实际 host seconds、存储和执行器账单继续单独报告；这不是硬件运行时间加速证明。若新检查的实际计价规则要求另收费，该费用必须加入，不能仍套 (10)。

若在同一次 paid query 中为对照实际跑了旧全目录及新路径，二者工作都要计费。可以把原 Decimal 全目录放在 post-seal 独立资格对照中，单列其诊断资源；不可一边在线执行全目录，一边宣称在线只花九根。

## 8. 共同 setup H 逆下的精确净值改善界

令 W 是同一所选计划的精确 generation value。两条路径的完整目标为

\[
U_{\rm scan}=H^{-1}(W-C_{\rm scan}/S),\qquad
U_{\rm fast}=H^{-1}(W-C_{\rm fast}/S).
\]

二者都在原盒内，且 \(\lambda\ge0\)、\(u\le0\) 给出 \(1+\rho-\lambda\le H'(u)\le1+\rho\)。由均值定理，

\[
\frac{\Delta c}{1+\rho}
\le U_{\rm fast}-U_{\rm scan}
\le\frac{\Delta c}{1+\rho-\lambda}. \tag{11}
\]

N=10 的完整精确有理下界和上界分别为

\[
\frac{1911778041818775552}{957014920816230400390625}
\quad\text{与}\quad
\frac{22941336501825306624}{11427884054452633603515625}.
\]

显示为 \([1.9976470588235294,\,2.007487684729064]\times10^{-6}\)。N>1 时严格为正；N=1 时为零。这是费用减少带来的原 NDU 改善，没有输出质量提升的含义。

式 (11) 是 exact-real 目标的数学界。原 Decimal90、F64 point-ranking 的运行结果仍须单独比对，不能把普通 residual 检查自动称为 directed-rounding interval proof。上述支配下界远离零；实现仍应保留原失败拒绝、有限域检查和“不完整工作未知”的口径。失败中的部分求值不能按成功九根开票、不能退款成零、不能自动重试掩盖成本。

## 9. 对生成后反馈研究的直接含义

在已经共同完成原槽 0、1 的 image 和第一帧 video 后，可比较的原目录后缀是 v=1,…,4。对任意只重加权原经验支持的 image-bin 后验，原 (1) 仍成立。增加后续帧的剩余六槽值至少增加

\[
a^6(3/25)-7{,}079{,}360/S
=\frac{1332653564707271}{13452791343750000}
>0.0990614907.
\]

所以在相同后缀可行预算下，每个非空后验都选最大可行 video 前缀。**在相同新观察时钟和同一 joint-law 模型下，允许后验改变动作并不产生策略收益。** 新观察本身可能改变递归 NDU 的值，即使选择不变；这属于信息时钟/模型改变，不能计成动态选动作收益，见 [PENDING_RECEIPT_INFORMATION_CLOCK_ZH.md](PENDING_RECEIPT_INFORMATION_CLOCK_ZH.md)。

若要找真实内容相关的选择收益，需要实际存在非链式动作、不同可靠性/质量分布或另一个真实约束，并在原信息边界内测得支持。为得到正例而改 utility、改价格或读取 future terminal，不是本次任务的闭合方式。

