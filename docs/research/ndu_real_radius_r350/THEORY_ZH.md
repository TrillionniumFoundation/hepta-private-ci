# 完整 80 维的共同实数半径：定义、网络包围与比较范围

状态：SOURCE_ONLY 数学增量；0 候选导入、0 网络/求解器/区间根/训练调用、0 H。旧等半径 V2 的实际 binary64 参数、半径差、失败 V1 与全部正负结果保持原样。本稿定义新的实数比较对象，不把它追认为旧实验已执行。

## 1. 固定这次比较的实际输入身份

Root 已明确选择：

- 方向 d：旧 proposal 的 actual_delta_exact，即已保存 candidate 与 initial 两个 binary64 参数的**精确实数差**；
- 半径 r：该原比较对已声明的 common_nominal_radius_word，按原 binary64 字的精确正 dyadic 值解释；
- 初值 θ₀：该种子的完整 80 个原参数字，顺序严格采用 [S1]–[S2]。

旧源码 [S3] 还保存 actual_f64_subtraction_words、原 source_step0_loss_gradient_words、ideal_radius_squared_exact。它们分别是舍入减法字、生成旧 proposal 的梯度字、另一种理想平方半径；均不是本次所选输入的别名。不得静默替换，亦不得观察 evaluation 后改变方向或半径。

同一原比较对使用同一 θ₀、r。不同种子分别使用其自身冻结身份，不据此声称跨种子半径相同。每条方向在所有 context 上对应同一参数向量；不能按 context、split 或 hidden target 再归一化。此处不要求 d 是真实目标的梯度。

## 2. 射线定义与严格等半径

令
\[
 D=\sum_{i=1}^{80}d_i^2>0,\qquad
 s={r\over\sqrt D},\qquad
 \theta^{\rm rad}=\theta_0+s\,d .
 \tag{R1}
\]
d、θ₀、r 均为精确有理数；s 和 θrad 可以为无理数。直接展开得
\[
 \|\theta^{\rm rad}-\theta_0\|_2^2=s^2D=r^2 .
 \tag{R2}
\]
所以所有允许方向严格位于同一**完整 80 维**欧氏球面上。只归一化某个 head 或输出 latent，不满足此处的定义。

r>0 且 d=0 必须拒绝；不得丢掉该 arm 或借用别的方向。若以后另设 r=0 子域，可明确定义 θrad=θ₀；本次仍使用原已声明正 r。缺坐标、非有限字、不同参数顺序或不一致初值均应拒绝。

一般 θrad 不属于 binary64 网格：d=(1,1,0,…), r=1 的前两增量为 1/√2。即使 D 为平方也不保证二进制可表示：d=(3,4,0,…), r=1 给出 3/5、4/5。因此把 θrad 写回 80 个 binary64 字，通常已换成另一个候选。

## 3. 精确整数与有理区间构造

有限 binary64 数及其两两精确差均为 k·2⁻¹⁰⁷⁴。因此 d_i=k_i2⁻¹⁰⁷⁴，D=(Σk_i²)2⁻²¹⁴⁸，可用整数/分数精确核对。允许精确消去共同的 2 的幂，不允许用浮点 norm 替代 D。

将 S=r²/D 精确约成 P/Q>0。对事前固定的整数精度 p≥0，定义
\[
 m=\operatorname{isqrt}\!\left(\left\lfloor P2^{2p}/Q\right\rfloor\right),
 \quad s_-=m2^{-p},\quad
 s_+=
 \begin{cases}
 s_-,&m^2Q=P2^{2p},\\
 (m+1)2^{-p},&\text{否则}.
 \end{cases}
 \tag{R3}
\]
整数平方的定义给 s∈[s₋,s₊]，宽度≤2⁻ᵖ。m=0 仍合法，因为该区间不充当除数。按 d_i 符号传播：
\[
 \Theta_i=
 \begin{cases}
 [\theta_{0i}+d_is_-,\theta_{0i}+d_is_+],&d_i\ge0,\\
 [\theta_{0i}+d_is_+,\theta_{0i}+d_is_-],&d_i<0 .
 \end{cases}
 \tag{R4}
\]
分数运算后若转固定 P160 格，应分别向下/向上取整；不得中点或 nearest 舍入。于是 θrad∈∏Θ_i。

这 80 个坐标实际共享同一个实数 s。坐标箱会包含不在射线、也不在球面上的点；放宽相关性可以损失精度，却不破坏包含性。不能宣称箱内全部点具有半径 r，也不能把箱中点称为 θrad。

在额外 P160 取整前，相对共同中点 θ₀+(s₋+s₊)d/2，箱内任一点的欧氏距离≤√D·2⁻ᵖ⁻¹。该收敛性质不保证预定精度足以判定任何具体比较。必须事前限定位宽、系列项数、精度、时间与输出；触帽或比较区间重叠均保留，不提高精度直到获得正结果。

## 4. 原网络的准确 ABI 和实数扩展

已全文取回父包 dbca06bfac0a5b564895dc0a1b9884f9b62166cb，whole pin 精确。参数 [S1]–[S2] 依次为：

| 参数 | shape | 数量 | 零起点平坦坐标 |
|---|---:|---:|---:|
| trunk.weight | (6,3) | 18 | 0–17 |
| trunk.bias | (6,) | 6 | 18–23 |
| z_head.weight | (4,6) | 24 | 24–47 |
| z_head.bias | (4,) | 4 | 48–51 |
| alpha_head.weight | (4,6) | 24 | 52–75 |
| alpha_head.bias | (4,) | 4 | 76–79 |

原参数文件是 640 B little-endian 80 个 binary64；元数据的 word hex 采用原源码的 big-endian 字表示。解析须保持两者同一数值字身份，不因十进制显示重新选值。

对固定公共输入 x∈Q³，实数扩展为
\[
 h_j=\tanh\!\left(b_j+\sum_{k=1}^3W_{jk}x_k\right),\quad
 z_i={1\over2}\sigma\!\left(c_i+\sum_{j=1}^6U_{ij}h_j\right),
 \tag{R5}
\]
\[
 \alpha_i={c+2c\,\sigma(e_i+\sum_{j=1}^6A_{ij}h_j)\over3/2},
 \qquad c={3602879701896397\over2^{54}} .
 \tag{R6}
\]
源码 LENGTH=1.5 是精确 3/2；ALPHA_L_MIN=0.2 是 c；ALPHA_L_SPAN=0.4 是 2c；不能擅换成 1/5、2/5。LENGTH−1.0 在此恰为 1/2。

有限 preactivation 下，0<z_i<1/2，且
\[
 c<\alpha_i(3/2)<3c<2/3<\log2 .
 \tag{R7}
\]
最后一个严格不等式由 log2=2Σ_{n≥0}(1/3)^{2n+1}/(2n+1) 的正项级数可证。它提供曲线参数余量，不自动通过其他 law、风险、预算或 physical-context 门。

## 5. 区间 NN 的包含性与原代码边界

按 ABI 将 (R4) 重组为六个 interval tensor。有符号乘法取四角 min/max，所有和、乘、除向外取整，单调 tanh/sigmoid 按端点包围，便逐节点归纳得到
\[
 z_i(\theta^{\rm rad},x)\in Z_i,\qquad
 \alpha_i(\theta^{\rm rad},x)\in A_i .
 \tag{R8}
\]
输入、参数已包含；仿射和保持包含；单调激活保持包含；正的固定常数操作保持包含。这一归纳不要求各权重独立。

实际已读 [S7] 的 tanh_nonpositive 只接受非正区间。一般 tanh 可在端点分别用奇函数恒等式转为非正输入，再取单调包围；sigmoid 可用 σ(t)=(1+tanh(t/2))/2。这些是实数恒等式，不是 Torch 舍入顺序的同字保证。沿原 exp 的 |argument|≤128 限制直接复用时，应分别核 trunk preactivation 端点 |t|≤64、head preactivation 端点 |t|≤128；超域拒绝，不静默扩大超越函数范围。

原 [S6] 的 P160 binary64 输入必须恰在该格上，否则拒绝。新实数权重不能调用此 point-input 入口强制变成字，应由有理区间端点进入同一 Work；非 P160 精确的原公共观测也不能悄悄舍入后声称同源。

本稿区间对象是源码的**实数连续扩展**。Torch float64 的 matmul 累加、tanh、sigmoid 及其他舍入需要独立误差分析；没有这些界，不声称 (R8) 自动等于 Torch rounded intermediate。

[S8] 的 174 行 evaluate_saved 当前通过 vector() 把 profile.initial/alpha 解码为 binary64 点。它尚未提供完整80维 irrational 权重→interval NN→interval profile 入口。所需薄扩展是增加明确区间输入通道并保留原 point 通道、same Work、全部域检查；不能把中点塞回 vector() 冒充实现。

## 6. 复用保存控制与五个旧根中心，不伪造新前向

原 K 是完整 20 维 carry 域：
\[
 K=\{x\ge0,\ y_j\ge0:\ {\bf1}^{\!T}x+
                  {\bf1}^{\!T}y_j\le1,\ j=1,\ldots,4\}.
 \tag{R9}
\]
这里绝对初态 z 不扣该预算。旧保存 q=(x,y₁,…,y₄) 在新 η=(z,alpha) 下仍可用，前提是逐字绑定原 q、精确检查所有不等式，且继续保持相同 K；若改变预算定义，此复用失效。

新 interval-input 通道须逐项保留 [S8] 的原门：长度≥1、0≤Z≤L−1、alpha 下端>0、费用非负；dt>0、rho>lambda≥0、beta≥0；8 个正整数 event weights 及其归一化概率；严格 event margin；max(alpha_i L_i)<log2 的区间证明；target∈[0,1]；全部 root domain 和同一个 Work。由 (R7) 可知真实点的曲线域正确，但区间过宽时机器门仍可能拒绝，不能夹掉真实点。

原 root_at_center 使用一个保存的非正 binary64 中心 v₀，而非假定它是当前参数的根。令
\[
 H(v)=a v+b\log\cosh v,\quad
 a=1+\Delta\rho,\quad b=\Delta\lambda,\quad
 c_H=a-b>0 .
\]
对 v≤0，有 c_H≤H′(v)≤a。若真实右端 ξ≤0，则唯一根 v*≤0，并满足
\[
 |v^*-v_0|\le {|H(v_0)-\xi|\over c_H}.
 \tag{R10}
\]
证明由均值定理及正斜率下界直接得到。对新的 interval 右端，把残差绝对值上端除以 c_H 下端，可包围四个 late 根和外层根，再与非正域相交。因此**可以复用五个旧中心作为中心**，但残差、根区间、斜率、完整风险和梯度须针对新 η 重评；旧 root_records 不是新点的有效包围。

该路径不需要新的控制求解或根搜索；它仍是新的 interval forward 工作，必须单独计费、限额和保留失败。原中心、q、source 身份不变不等于新结果已被资格化。

## 7. 固定控制值、完整 support gap 与最优值

写 f(q;η) 为原完整控制目标，保留费用、交叉协方差、风险和隐式反应。若新输入通道得到
f(q;ηrad)∈[f_lower,f_upper]，并包围完整20维 g=∇q f(q;ηrad)，且原严格风险单调/曲线门保证 f(·;η) 在整个 K 上凹，则
\[
 \sigma_K(g)=\max\!\left\{\max_i g_{x_i},
                  \sum_{j=1}^{4}\max(0,\max_i g_{y_{ji}})\right\},
 \qquad \Gamma=\sigma_K(g)-g^\top q\ge0 .
 \tag{R11}
\]
证明：固定 t=Σx 后，四个 late 行各可独立使用余额 1−t；x 把 t 放到最大 early 系数，late 每行选择正的最大系数或不用。最后对 0≤t≤1 最大化线性式。第二项非负，所以式中已包含零控制顶点。

令 Γ_upper 是真实 Γ 的有效上包围，则由凹性
f(v)−f(q)≤gᵀ(v−q)，对 v∈K 取上确界得
\[
 f_{\rm lower}\le f(q;\eta^{\rm rad})
       \le V^*(\eta^{\rm rad})
       \le f_{\rm upper}+\Gamma_{\rm upper}.
 \tag{R12}
\]
这允许将旧 q 当可行 witness，完全不声称它是新 η 的最优解。只比较固定 q 时使用 [f_lower,f_upper] 即可；将它命名为 optimal value 必须另有 (R11)–(R12)。

梯度区间的 support/dot 操作必须保持带符号区间运算。直接以整个 g_upper 代替 g，再与 v−q 相乘，一般错误。原 [S8] 的 interval maximum、support−dot 可给保守包围，但必须针对新 profile 运行，不能转用旧 dyadic z/alpha 的小 Γ、曲率或误差界。

若某个 η 区间使严格单调或凹性门不再可证，不能仍以“原点已通过”应用全局上界。真实点符合域并不自动保证当前宽 box 足以证明该域。允许拒绝或未判定；不得先看收益再调整输入/精度。

## 8. 对比与采用的可陈述结论

两条新射线 A、B 的有效最优值区间分别为 [L_A,U_A]、[L_B,U_B]。L_A>U_B 才证明严格优于；区间重叠保留未判定，U_A<L_B 则保留反向结果。对预定非负权重 ω_l，
\[
 \sum_l\omega_l(L_{A,l}-U_{B,l})
 \le\sum_l\omega_l(V^*_{A,l}-V^*_{B,l})
 \le\sum_l\omega_l(U_{A,l}-L_{B,l}).
 \tag{R13}
\]
不得筛选 context、删负结果，或在 evaluation 后选择 r、方向字段、step、精度。既有 evaluation 已被观察，应保留其诊断集身份；径向定义不创造新 holdout。

初值 θ₀ 半径为0，可作基线，但不是非零 r 的同半径 arm。相同实数半径也不证明 NDU 改善、函数变化量相同、泛化、物理条件 law 校准或运行费用相同。固定参数化下的欧氏度量不是重参数化不变的函数距离；shared trunk 的路径消融可同时改变两个 head。

所有公开输入、law、clock、fee、目标和控制集合均固定在声明的比较范围。若后继让这些量依赖 θ，须另接它们的值与导数，不能把本节当完整控制/物理目标的证明。参数采用规则只能用预定允许数据；规划/包围费用单列，不由“同半径”抵销。

## 9. 真正重新部署 binary64 时的边界

若未来把 θrad 舍入为实际 binary64 向量 θtilde，这是另一个候选。若有逐坐标误差上界 e_i≥|θtilde_i−θrad_i|，则反三角不等式给
\[
 \big|\|\widetilde\theta-\theta_0\|_2-r\big|
 \le\|\widetilde\theta-\theta^{\rm rad}\|_2
 \le\sqrt{\sum_{i=1}^{80}e_i^2}.
 \tag{R14}
\]
e_i 可由已冻结 rounded word 到 Θ_i 两端的最大距离向外求得。若 Θ_i 跨 rounding cell，就不能声称整个区间唯一映到该字。实际权重与初值均 dyadic，故其实际平方半径可精确重算；一般不等于 r²。

若需把实数 θrad 的收益保证传到 θtilde，还要包围两者各自的 NN/value，或有独立参数敏感度界。(R14) 单独不是价值损失界；C0 值误差也不控制 C1 梯度。没有此接合时，应明确结论仅属于实数径向比较，不属于已部署二进制网络。

## 10. 需要的新实现与此次不增加的主张

最小继任不是新 optimizer：它是精确80维射线输入、interval NN、[S8] 的明确 interval initial/alpha 通道，以及沿旧 q/五中心的完整 value/support 包围。原 point-input API 与历史请求保留，不能把继任源套入旧请求。

新 freeze 至少包含：原80初值/actual_delta_exact/nominal radius 的全部身份；公共输入与六 tensor ABI；精确常数 c；同一 Work 的 interval/series 源；完整原 law/fee/clock/targets、q和五中心；原域门、位宽/时间/输出帽；比较与 train-only 接纳规则。全部负值、inconclusive、第一失败、cleanup 与已消费计数保留。

这里的 integer 与 interval 调用不是“免费”或逐条CPU指令/所有内存字节计量；应沿实际 owner 明确计数边界。现有 P160 的 Work 限制是显式调用、整数参数位宽及时间检查，不能扩大成全机器成本证明。

本稿没有执行这个新实现，也未更改任何旧科学输入、阈值、次数或结果。它完成共同实数半径的定义、可复用代码边界及可证明比较路径；Root 仍唯一决定新 source review/执行。

## 来源与读取范围

父完整包：Git blob dbca06bfac0a5b564895dc0a1b9884f9b62166cb；
4,726,309 B；SHA256 cf05b72cbe1bde35b153bc0bdf19ba5ab0c853a743e5b70a744fd94642a198c8。
该包完整原字已核；下列八件已逐字 pin 并全文阅读，均未导入。

| ID | 包内路径 | bytes | SHA256 |
|---|---|---:|---|
| S1 | deploy/source/joint_training/network.py | 3734 | c5f1d0e0cdde53cc92bba48027cfe243927dbc0e5588e63deb5a48ea1028e8f4 |
| S2 | deploy/source/joint_training/config.py | 1752 | 9a1a51a2934d8049d4c74e92cfbf526744f3f437c621808fee7d918c97eddf86 |
| S3 | deploy/source/radius_proposal.py | 8004 | 1c09e89e87080d8d0806473928ed7601fce81ce783b2392a02e38413feb73ece |
| S4 | deploy/source/radius_exact.py | 4117 | a958652a85168cd6c2e02842363e513782f156dd6e4e0d2aefc41e8b9cc1a75b |
| S5 | deploy/source/radius_normalize.py | 2881 | 29286fbfcdd4bbbbff89f345c95c17f7b19ffb2a1dcff16499f00cf31bfeebcb |
| S6 | deploy/source/enclosure/arithmetic.py | 5995 | 4d1f654d78e0cc3200387993a262c4cdc6eb45dbfffc91ce48a303353016103c |
| S7 | deploy/source/enclosure/transcendental.py | 2518 | a57ad11b9672226e1697a49e2b73d77abdeb6c2e92e2265b8734719d4d886eda |
| S8 | deploy/source/enclosure/model.py | 9756 | 397951c44d27fd1d4386216d06354f88345c4f60c29cc4a0475ca30326a314ed |

数学式 (R1)–(R14) 为本稿自足推导。来源用于实际 ABI、字段、常数及代码边界；没有把 source-only 结论升级为新数值资格，也没有将旧正收益转贴到 irrational 参数。
