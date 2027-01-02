# 已保存 fullfit 头的零点方向：零额外图像前向的精确资格

本文是新的只读计算合同，执行状态由独立冻结及原始回执给出。仅研究 e470 保存、ridge η=1000 的 **full-training-refit CANDIDATE**，从零头出发的 α 射线；不把 SELECTED 静默头当作候选，不重新选 η，不修改旧 9915839、e470、R5。

## 1. 被认证的函数

W、b、h 是保存的 binary64 words 所代表的精确实数。原 int16 PCM 除以 \(2^{15}\) 在原 float32→float64 路径中精确。固定有效长度 \(L_i\)，令

\[
z_{ij}=W_jh_i+b_j,\quad
\ell_i(\alpha)=\frac1{L_i}\sum_{j<L_i}(\tanh(\alpha z_{ij})-t_{ij})^2,
\quad y_i(\alpha)=-\tfrac14-\tfrac12\ell_i(\alpha).
\]
\[
y_i(0)=-\tfrac14-\frac1{2L_i}\sum t_{ij}^2,\qquad
d_i=y_i'(0)=L_i^{-1}\sum t_{ij}z_{ij}.
\tag{1}
\]

64 speech 和 64 固定未知 image atoms 的概率均为 1/128。保持原 β=F64(.1)；
\(F=\mu-\beta(\sqrt{1+v}-1)\)，
\(H(U)=a_HU+\lambda\log\cosh U=F\)，
\(a_H=\mathrm{F64}(1.02),\lambda=\mathrm{F64}(.005)\)。
概念标签 ρ=.02 不替代实际 \(a_H\)。价格、比例、评分不变。

令 \(A=\sum_S d_i/128,\ B=\sum_S y_i(0)d_i/128\)，则

\[
F'(0)=A-\beta\frac{B-\mu A}{\sqrt{1+v}},\qquad U'(0)=F'(0)/H'(U(0)).
\tag{2}
\]

这是实数数学函数的导数，不是离散舍入程序的导数。\(H'>0\) 使符号相同，无需求 U(0)。

## 2. 未知图像矩与两层支持

entry固定输出两个报告，主结果只用原 common_value 已验 image support [-4,0]。第二项 [-5/4,-1/4] 始终只是以该范围为前提的条件数学报告；当前不具有实际image资格，不能用其正方向或步证书覆盖主结果。其数学前提是同一image构造的sigmoid输出/目标在[0,1]、原MSE在[0,1]，且实际F64算术保留该域。e470的collect只检查输出FP64、CPU和有限性，未调用旧training_models.terminal的image范围验值；不能移植旧guard。缺少实际算术范围桥时，disabled的是该报告的实际资格用途，不是其固定计算和保全。今后若取得同一原子构造的独立值域证明，须另行冻结资格，不能见到本次跨0后追认。旧826554不同reduction的atoms同样不能直接替代e470。

记speech条件均值/方差为 \(m_s,v_s\)，image均值为 r、方差为 \(v_I\)。支持[a,b]给出

\[
a\le r\le b,\quad 0\le v_I\le(b-r)(r-a),\quad
\mu=(m_s+r)/2,
\]
\[
v=v_{\min}(r)+v_I/2,\quad
v_{\min}(r)=v_s/2+(m_s-r)^2/4.
\tag{3}
\]

方差上界来自 \(x^2\le(a+b)x-ab\)。这是包含真实未知矩的外包，不是重建原atoms或观测后验。
\(v_{\max}=v_{\min}+(b-r)(r-a)/2\) 与 \(v_{\min}\) 都是二次式。以端点和区间内驻点取得有理全局界 \(0\le v_-\le v_+\)；线性、常数、单点域分别直接取端点，禁止零除。

\[
1+x/(2+x)\le\sqrt{1+x}\le1+x/2\quad(x\ge0)
\]

给 \(s_-=1+v_-/(2+v_-),s_+=1+v_+/2\)。C(r)=B−A(m_s+r)/2 的端点范围，与正区间[s_-,s_+]的四个端点商包住C/s，得到向外F′区间。全过程仅Fraction整数代数，没有sqrt/isqrt、libm或NDU逆根。

## 3. 二次式收紧和退化状态

A=0 时直接 \(F'=-\beta B/s\)：B正/负分别给负/正方向，B=0或β=0给0。无需除A。实际β固定为原正word，β=0只是代数退化说明。

A≠0时令 \(R=C/A=B/A-(m_s+r)/2\)，于是 \(F'=A(1-\beta R/s)\)。
R≤0段的括号至少1，不需平方。R>0段精确为
\([a,b]\cap\{r<2B/A-m_s\}\)；纳入R=0端点安全。在该域检查

\[
P(r)=1+v_{\min}(r)-\beta^2R(r)^2.
\tag{4}
\]

二次系数可能为正、负或0，均以所有端点及落在内部的驻点检查；单点域只检查一次。若最小值 \(P_*>0\)，则令 \(R_+=\max R\)，

\[
\tau=\min\{1,P_* /[s_+(s_++\beta R_+)]\}>0
\]

可全域包住括号下界；上界 \(1+\beta\max(0,-\min R)\) 由s≥1得到。
乘A并按A符号排序后，与粗区间相交。若P_*≤0，不据此断言真实方向反转，只保留仍有效的粗界。A<0无需另猜符号；严格正括号使方向与A同号。

区间下端>0认证正；上端<0认证负；[0,0]认证零。上端=0且下端<0认证全支持非正。合法slab内F凹，非正导数意味着该α族的零点是全局最大点，**不声称唯一**。真正跨0保留UNDETERMINED，禁止据此写权重或猜符号。U′以正区间[a_H−λ,a_H+λ]除F′区间得到。

39项独立控制预声明覆盖A=0/B±、A±、R≤0、二次内点/边界/线性/常数/单点、两种支持的跨0见证、不可表示步及Q=0矛盾拒绝。跨0例为32个y=−3/8,d=28和32个y=−3/4,d=−27；image全部取r=−9/16或r=−5/4，分别有 \(1+v=521/512,1163/1024\)，平方比较给相反严格符号。它是预声明合成外包实例，不是原图像数据。

## 4. 同一遍算术给出的定量双保留步

精确dot同时累计
\(Q=\sum_{i\in S}(1/128)L_i^{-1}\sum_{j<L_i}z_{ij}^2\)。
\(Z_*=\max|z_{ij}|\)，
\(\alpha_{\rm cap}=\min(1,1/(3Z_*))\)；Z_*=0时cap=1。
因此 \(|\alpha z|\le1/3<\log2/2\)，满足既有tanh凸slab；这是保守cap。

slab内v=tanh(αz)，已有凸域公式给出

\[
0\le\ell_i''=2\,\operatorname{mean}[(1-v^2)(1-3v^2+2tv)z^2]
 \le(8/3)\operatorname{mean}z^2,\quad
|y_i'|\le2\operatorname{mean}|z|.
\]

固定全局盒M=4，有 \(0\le q_i\le p_i(1+\beta M)\)，
\(-\nabla^2\Phi\preceq\beta\operatorname{diag}(p)\)，故

\[
-F''\le L=\big[(4/3)(1+\beta M)+4\beta\big]Q.
\tag{5}
\]

原64行speech均MSE满足 \(\bar\ell'(0)=-4A,\ \bar\ell''\le16Q/3\)。

若稳健方向下界g0>0且A>0，固定
\(0<\alpha\le\min(\alpha_{\rm cap},g_0/L,3A/(4Q))\)，Taylor积分余项给出

\[
\Delta F\ge\alpha g_0/2,\quad
\Delta U\ge\alpha g_0/[2(a_H+\lambda)],\quad
\bar\ell(0)-\bar\ell(\alpha)\ge2A\alpha.
\tag{6}
\]

Q=0等价所有有效z=0，此时A及方向须为0；正收益报告是矛盾，拒绝。NDU方向正但A≤0时不认证双保留步。

源码选择不超过上述cap的最大 \(2^{-k}\)，只用整数bit_length/比较，且α大于cap的一半。k>1074时，该cap内没有正binary64数，拒绝F64步。即使α可表示，缩放W/b的精确性、matmul/tanh误差与真实采用门仍未认证。本阶段不写权重，不把理想增益当已实现收益。

式(6)只针对冻结common_value的训练质量目标。新学习/核验的整数运算、读取、时间全部实记，**没有自动扣进该标量**。它不证明付费推理portfolio的净效用增加；接costed selector须保持其完整费用位置、原子/时钟/目标身份并另算净比较，不能把本证书改标签为全局带费通过。

## 5. 七件只读输入和身份

只读下列七件，共2,803,169字节。不得在本运行读取RESULT中的validation/test数值或任何validation/test tensor。η=1000/fullfit来源已经由公开RESULT blob `3cc69921a1586b1c632e524e887923752275ba68` 及map `4dd016c190f43d5b6ab56b4dacf08d3213ebf81a` 固定，作为provenance常量，不重选。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| INPUT_MANIFEST.json | 90792 | c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b |
| speech.train.s16le | 524288 | 0d7e3eaf61bc3eb2a975490cf622e984f992039349212aad6027a6c2495aa184 |
| speech.train.valid.u32le | 256 | 71fe59d6fb26dd64d574361a26e0270c45ac985d03a1fedcdf36784ba385fd8e |
| HIDDEN.train.npy | 32896 | 85b3434b5f1eac52bc0abe2ef22242d4b2092d4e11ac12efbb53e34b3ac1b050 |
| HIDDEN.train.META.private.json | 24761 | d4e7fe7affc2a94f7c680a244a21ce4d1c459e4420f4a402a0dbe548bf2f1f12 |
| CANDIDATE.weight.npy | 2097280 | c0524a4d990c7cb4914689528b6fc202821267cdb036b96d645efebb202cc7a0 |
| CANDIDATE.bias.npy | 32896 | d4ea37d8baf7c19b71b94bd34f6d56d4b1136acec043a1a42c10df998d1be587 |

三个NPY分别为64×64、4096×64、4096，little-endian <f8、C order。PCM为64×4096，原长度为64个little-endian uint32，0<L≤4096，padding全零。固定source rows为0..15、64..79、128..143、192..207，不能再次抽样。

META必须绑定e470完整source freeze、原manifest、原speech checkpoint及22个初始speech参数身份、train提取操作、NPY原件，以及64条source_row/valid_samples/record digest/PCM prefix digest。原loader源为blob `16d37c800fdb93aa09703ae37960de7023913f0e`，SHA d4067bb522a4633dd9835bb40ab6fbc6b56c4690670161dff5cccee470c7ef9a。不得从coefficients重算另一个头或从静默checkpoint取头。

## 6. 账、结果和缺数据时的最小后续

construct_train_ray接扁平Python float tuples及原PCM ints，提升到公共二进制分母，用整数dot计算式(1)及Q。work初始化{}，heartbeat由有界driver提供。上限：270336个F64 word转换，262144个有效logits，16777216个dot整数项，262144个平方项及target moment坐标，64行。实际长度较小则按实计。它是明确付出的saved-hidden仿射算术，不能因为没有调用模型对象就称免费前向。

F64范围与|h|≤1给dot整数≤3179bit，单行平方和≤6370bit；这只是对应局部整数界，不是后续Fraction全部中间数的bit上界。完整运行另受固定CPU/内存/时间限额，超限即有账拒绝，不无限续算。每个支持报告最多9个二次点、8次区间商、1个步证书；最多两报告。0 image/backbone forward、0神经反传、0 NDU根、0 sqrt/isqrt/exp/log/tanh、0优化器。原件和源码前后hash、部分失败/中断计数及外层终态必须保全，无自动重试。

三个核心函数为construct_train_ray、bound_direction、bounded_step_certificate；最后一个只返回数学证书。由独立只读binder/once wrapper绑定七输入与原始来源，不扩为模型执行权限。结果schema建议hepta.frozen-head-train-zero-direction-result.v1，包含ray、固定两个support报告（第二项仅条件数学）、step证书、真实work、输入/源码前后身份和终态。Fraction以numerator/denominator十进制字符串保存。任何非正、跨0或资源拒绝都可以是有意义结果；production_adoption_authorized永远false。

独立synthetic控制源预声明39检查：8报告、71二次点、64有理商、5步证书中1次预期拒绝；另合成64行length=1的ray，270336 words、4096 dot项、64平方项。它不读七件自然输入、不重新训练，也不复跑旧实验。执行状态只能由其单次原件给出，本文不把预声明写成已通过。

若合法支持仍不足以分离方向，缺的是同一固定image部分的有效矩约束。最小补充是有来源证明的
\(A_I=\sum_Ip_iY_i,\ B_I=\sum_Ip_iY_i^2\)
区间或原64 atoms；无需因为缺它们就重训语音。可从已有同一epoch预测原件及原图像target计费取得，或另行预声明仅train64图像、8批B8的原image前向。旧平台不同reduction或混合mean/variance汇总只有在其误差/来源桥独立证明后才能收紧区间，不能精确倒算。补充信息身份、区间和采用规则须在后续资格前冻结，原UNKNOWN原件保留。

本次所有正方向/步长结论都是 **fullfit训练** 结论。OOF由四个折内模型产生，不是这个fullfit头；缓存OOF输出取atanh也不等于恢复真实logits。本协议不证明OOF方向或validation收益。旧验证/测试已暴露，不能改名为未见确认集。实际binary64折回、affine/tanh误差桥和固定采用门仍是后续独立条件。
