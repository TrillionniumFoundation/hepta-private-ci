# 同一冻结表示上的低维末层组合：真实 NDU 编辑合同

## 1. 本稿补什么，哪些结论已经存在

本稿只给下一独立候选的数学和数据合同，没有运行新的模型、优化器、求根或质量实验，也不修改已冻结的 rank8、9915839、R5 科学源。研究对象是同一冻结 HCSN 表示上的若干兼容语音末层；以少量组合系数直接优化原 tanh 输出、原有效前缀 MSE 和原共同 NDU，最后折回一个末层。它不预报真实数据上会优于静默、原模型或 rank8。

以下基础结果已经在仓库中证明，本稿把它们用于一个具体可交付参数族，不能将这些结果重新计作新增定理：

| 已有内容 | 不可变来源 |
|---|---|
| 固定表示与概率律下的仿射继续值、平方误差凸编辑及相应 SOCP 条件 | `research/wsp_checkpoint_bridge_20261229_c072/NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md`，blob `3f0b3b187573bc72d979332679c9232554e56ef5` |
| 固定概率盒域的精确单调性，以及合法盒域上的 \(L^\infty\) 非扩张界 | 同目录 `NDU_SHARP_BOX_MONOTONICITY_ZH.md`，blob `bc191d4c047cdb4960f27261824cb9eccafb32b0`；独审 blob `5035cfcfc294c83299dd49fe906ae36d7963d167` |
| 实际末层 sigmoid/tanh 的最大逐目标凸区间及目标无关凸区间 | 同目录 `NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md`，blob `b3083bfad6b1954ce9d0c77526e5740cb694058b`；独审 blob `048cb35bc61894293cc4beab2c90cfa5f0f8a25c` |
| 原真实 NDU 的边际系数，以及最后一层沿零头方向标量收缩的条件凹性 | `NDU_MARGINAL_GEOMETRY_ZH.md`，blob `ab5a74ec4221eb5eccd84948f74586f146814377`，所在子树 `3e1beb1c277343053df171e0658b58733bb6ae2d` |

上述文件均已实际读取。去重范围是这些已绑定数学稿、实际训练及 rank8 源，不是全历史分支逐行审计。本文的净增量是：**多末层的同表示组合合同、一次末层的折回及费用口径、原始数据缺口，以及可核验的低维最优差界。**

## 2. 真实可执行对象和线性参数族

冻结全部上游 HCSN 参数、输入处理、状态选取、decoder 第一层及其 tanh。语音末层收到 \(h_i\in[-1,1]^{64}\)，原末层形状为 \(W\in\mathbb R^{4096\times64},b\in\mathbb R^{4096}\)。对同一组隐藏向量，提供 \(K+1\) 个事先冻结的兼容末层 \((W_k,b_k)\)，其中

\[
(W_0,b_0)=(0,0),\qquad
w_k\ge0,\quad\sum_{k=0}^K w_k=1.
\tag{1}
\]

每个候选必须绑定同一个上游参数身份、末层位置、shape、dtype、坐标顺序和激活。训练依赖不同上游 encoder 的两个完整模型，不能直接当作这里的两个末层；除非明确冻结一个共同表示、重新定义并评价这些末层在该表示上的行为。那是新的候选语义。

定义

\[
W(w)=\sum_k w_kW_k,\quad b(w)=\sum_kw_kb_k,\quad
Z_{ijk}=W_{k,j}h_i+b_{k,j},
\]
\[
z_{ij}(w)=\sum_kw_kZ_{ijk},\qquad
\widehat x_{ij}(w)=\tanh z_{ij}(w).
\tag{2}
\]

权重 \(w\) 对所有样本和输出坐标共用；它不是随样本目标变化的权重，也不是推理时读取目标的门控。式 (2) 在实数语义下就是原架构的一个普通末层，推理不需要逐个执行 \(K+1\) 个头。

特别地，

\[
\tanh\!\left(\sum_kw_kz_k\right)\ne\sum_kw_k\tanh z_k
\tag{3}
\]

一般成立。例如 \(z_0=0,z_1=\log2,w=(1/2,1/2)\)，两侧分别为 \(1/3\) 与 \(3/10\)。后者是输出 waveform 的凸组合，物理交付、费用和优化目标不同。随机选择其中一个完整输出又是第三种对象，不能把这三种语义混用。

## 3. 仅由训练信息定义可行凸域

令 \(t_{ij}\in[-1,1]\) 为固定语音目标，\(m_{ij}\in\{0,1\}\) 为原有效前缀 mask，\(L_i=\sum_jm_{ij}>0\)。不改变长度、归一化或评分：

\[
\ell_i(w)=\frac1{L_i}\sum_jm_{ij}
       \bigl(\tanh z_{ij}(w)-t_{ij}\bigr)^2.
\tag{4}
\]

已有 decoder 定理给出两种合法 slab：

* 统一 slab：\(-\tfrac12\log2\le z_{ij}\le\tfrac12\log2\)。
* 仅用训练目标得到的较大 slab：
  \[
  \operatorname{atanh}\frac{t_{ij}-\sqrt{t_{ij}^2+3}}3
  \le z_{ij}\le
  \operatorname{atanh}\frac{t_{ij}+\sqrt{t_{ij}^2+3}}3 .
  \]
  端点为 \(\pm1\) 时采用相应无穷延拓。

只对 \(m_{ij}=1\) 的坐标加入这些线性不等式。记它们与 simplex 的交为 \(\mathcal C\)。这是低维、闭、紧的凸多面体；维数至多 \(K\)，尽管训练坐标约束可以很多。无穷 slab 端点相当于省略该侧约束。

各原始头不必分别落在 slab 内：约束针对最终组合的 \(z(w)\)。零头 \(w=e_0\) 总在这些 slab 内，故仅有 simplex/slab 时 \(\mathcal C\ne\varnothing\)。这**不证明**零头通过“同时不差于原模型和静默”的额外质量门。若原模型的训练 MSE 已低于静默，零头就可能不满足该门。

允许新增训练损失上限 \(\sum_i a_i\ell_i(w)\le B\)（\(a_i\ge0\)），或同一凹目标下的训练 NDU 保留约束，但应声明它们改变了可行域并单独证明非空。本文默认只使用 \(\mathcal C\)；validation 只执行预先冻结的采用门，不用于拟合组合权重、扩张 slab、挑选头目录或调整阈值。

约束可以采用向内的有证明数值包络；不能仅凭浮点输出刚好不超边界就认证实数 slab。若需要简单有理阈值，预声明 \(|z|\le1/3\) 是一个更小的合法域，因为 \(\log2>2/3\)。它是明确收紧的研究合同，不能在见到候选失败后更换而保持原协议身份。

## 4. 原目标、凹性和真实梯度

本合同优先绑定原科学评价的单位步长 profile，不把 native 的一般 \(\delta\) 缩放目标偷偷替换成另一目标。原共同 law 是固定 64 个 image atoms 加 64 个 speech atoms、各概率 \(1/128\)，其中

\[
Y_i^{\rm image}=-\tfrac14-\ell_i^{\rm image}\quad\text{固定},\qquad
Y_i^{\rm speech}(w)=-\tfrac14-\tfrac12\ell_i(w).
\tag{5}
\]

本合同对实际 `common_value` 直接绑定
\(a_H=\operatorname{F64}(1.02)\)、\(\lambda=\operatorname{F64}(.005)\)、
\(\beta=\operatorname{F64}(.1)\)，\(r=0,\delta=1\)。
\(\rho=.02\) 只保留为原概念 profile 的可读标签，不能把
\(a_H\) 与 \(1+\operatorname{F64}(.02)\) 视为同一个精确实数：
二者差为 \(5/2^{58}\)。正式证据保存实际系数 words；本稿的严格逆函数和差界使用 \(a_H\)。定义

\[
\mu(w)=\sum_ip_iY_i(w),\quad
v(w)=\sum_ip_i(Y_i(w)-\mu(w))^2,
\]
\[
F(w)=\mu(w)-\beta\bigl(\sqrt{1+v(w)}-1\bigr)-C,\qquad
H(U)=a_HU+\lambda\log\cosh U=F(w).
\tag{6}
\]

原 `common_value` 的这项额外 \(C\) 为 0；若另一控制协议确实有预先声明的共同确定阶段费用，可保留固定 \(C\)，但那必须具有独立费用/目标身份，不能回写原结果。随机且与结果配对的费用应保留在相应 \(Y_i\) 内，不能先求期望再丢失协方差。本合同不修改任何原价格或风险偏好。

根据既有定理，\(\ell_i\) 在 \(\mathcal C\) 上凸，故 \(Y_i\) 在 \(\mathcal C\) 上凹。固定 law 的 \(\Phi(Y)=\mu-\beta(\sqrt{1+v}-1)\) 对 \(Y\) 凹；要把这项凹性复合到非线性 \(Y(w)\)，还必须有合法域的逐坐标单调性。

原 \(Y\) 包含于 \([-2.25,-.25]^{128}\subset[-4,0]^{128}\)。即使将实际 binary64 \(\beta\) 保守包在 \([0,101/1000]\)，旧充分门 \(\beta M\le1\) 在 \(M=4\) 时已通过。无需借扩大风险域制造正结果。其它固定 law/profile 可引用已证明的 sharp-box 条件，但必须同时绑定全域原子范围，不可只检查当前点。

因此 \(F\) 在 \(\mathcal C\) 上凹，连续性和紧性保证最大值存在。\(H'(u)\ge m_H:=a_H-\lambda>0\)，故最大化原 \(U\) 与最大化 \(F\) 有完全相同的解集合。这是既有 decoder 凸域定理的**有限维参数化推论**，不是新的全网络凸性定理；包含 tanh 的该问题也没有因此变成已有仿射输出的 SOCP。

这里使用真实平方误差，不使用 \(\operatorname{atanh}(t)\) 的 ridge 代理。令 \(s=\sqrt{1+v}\) 及

\[
q_i:=\frac{\partial\Phi}{\partial Y_i}
=p_i\left[1-\frac{\beta(Y_i-\mu)}s\right].
\tag{7}
\]

在已认证盒域内 \(q_i\ge0,\ \sum_iq_i=1\)。对于 speech 行，

\[
\frac{\partial\ell_i}{\partial w_k}
=\frac2{L_i}\sum_jm_{ij}
  (\tanh z_{ij}-t_{ij})(1-\tanh^2z_{ij})Z_{ijk},
\]
\[
g_k:=\frac{\partial F}{\partial w_k}
=-\tfrac12\sum_{i\in{\rm speech}}q_i
 \frac{\partial\ell_i}{\partial w_k}.
\tag{8}
\]

固定 image atoms 的参数导数为 0，但它们仍进入全局 \(\mu,v,s,q_i\)，不能删除。若新协议确有随 \(w\) 变化的合法费用项，还必须加入其真实导数，并另证整体凹性；本稿的一次同图末层合同不引入这种费用变化。原 \(D\nabla_wU=\nabla_wF\)，\(D=H'(U)>0\)，不意味着风险项可删除，也不意味着 \(a_H,\lambda\) 产生额外的最优权重选择。

此 128-law 是跨训练样本与两种任务的固定经验评价。它不是“给定同一用户 context 的多模态未来联合条件律”，也不是多时期动态 NDU 最优策略。低维末层训练闭合的是原经验目标中的一个真实可行子问题。

## 5. 可核的最优差界

给定真实可行 \(w\in\mathcal C\)，凹性直接给出

\[
0\le F^*-F(w)
\le G_{\mathcal C}(w):=
 \max_{a\in\mathcal C} g^\top(a-w).
\tag{9}
\]

对当前 simplex 加线性 slab 的 \(\mathcal C\)，右边是一个低维线性优化问题。需要的是该线性问题的可核上界，例如有效 dual 可行解及其数值误差界；仅有 primal 提议点或 solver 的 success 状态不能认证式 (9) 的上界。

不求这个较紧 LP，也有保守的 simplex 放松界

\[
G_{\mathcal C}(w)\le
\max_k g_k-\sum_kw_kg_k .
\tag{10}
\]

式 (10) 在某些 simplex 顶点被 slab 排除时仍有效，但在受限最优点不一定等于 0，不能因它不消失就断言优化失败。若加入额外凸训练保护约束，原 slab 多面体仍是外包，式 (9) 对该外包给出的上界继续保守；真实可行点仍须满足新增约束。

若经验证 \(\|\widehat g-g\|_\infty\le\epsilon_g\)，且 \(\overline L\) 是
\(\max_{a\in\mathcal C}\widehat g^\top a\) 的有效上界，则 simplex 的 \(L^1\) 直径不超过 2 给出

\[
F^*-F(w)\le
\overline L-\widehat g^\top w+2\epsilon_g.
\tag{11}
\]

内积与上界的舍入误差也必须纳入右边，不能用浮点近似值无误差替代。用 simplex 外包时 \(\overline L=\max_k\widehat g_k\)，无需假定顶点在实际 slab 内。最终

\[
0\le U^*-U(w)\le
\frac{\overline L-\widehat g^\top w+2\epsilon_g}{m_H}.
\tag{12}
\]

式 (12) 是指定头目录、固定数据、固定 profile、指定可行域内的全局差界。它不认证整个末层空间、HCSN 全参数、未知分布、其它费用合同或所有动态策略。若 \(w=e_k\) 对应某个父头且该顶点实际可行，数学最优值才保证不低于该父头；目录中包含它但它被 slab 排除，不足以作这个比较。没有额外严格性条件时不声称唯一最优权重。

## 6. 可接现有 rank8 产物，但不能补造缺失 atoms

本稿核读的候选科学源 freeze 为
`e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4`，
42 源、310001 字节。对应目录为
`research/ndu_portfolio_continuation_20261229/speech_speakerfold_rank8_20270101/`，
其中 `run_rank8.py` 的 SHA-256 为
`4d3537d074197b23b3bd4eff975f121ae858f3464d73c2de61720c48122bc175`。
这些是已独审的源身份，不是本稿新做的运行或收益证据。

| 下一合同输入 | 已有源明确提供的路径或语义 | 必须另外核的条件 |
|---|---|---|
| 训练隐藏状态 | 私有 `HIDDEN.train.npy`，64×64 FP64 | 实际文件已生成、完整回收；原始字节/SHA、行序和非有限拒绝 |
| 隐藏状态来源 | `HIDDEN.train.META.private.json` | 原输入 manifest、源 freeze、checkpoint、上游参数、提取操作、source row、有效长度、PCM 前缀 digest 全部吻合 |
| 原始头 | 原 `speech.pt` 经源规定的加载及 FP64 转换 | 仅末层位置与参数符合；不能拿不同上游模型的头冒充 |
| 新冻结头 | `CANDIDATE.weight.npy`、`CANDIDATE.bias.npy`；同时保留 coefficients/mean/projection/scale | 绑定已封存的 train-only OOF 选择、全训练 refit 身份和折回；不能重新选择 \(\lambda\) |
| 零头 | 精确零 \(4096\times64\) 权重及 4096 维偏置 | 这是同结构头的定义，不自动授予廉价 skip 执行合同 |
| 训练目标/长度 | 原 14 输入、原 manifest 指定的 64 条 speech 行 | 原 int16→float32/32768→float64 与原有效前缀；不得重排、填补目标或改 mask |
| 固定 image 部分 | `cache_original` 中实际算出的 64 个 image losses | 当前源只在内存保留该数组，不能假设它已经作为独立原件保存 |
| profile、law 和评分 | 原 `common_value` 及其源、128 atoms、固定价格标签 | 实际二进制参数、原子次序/概率、原评分与费用位置绑定 |

`run_rank8.py` 的 `summary` 保存 speech 的逐行 MSE 和共同 NDU 的 mean/variance 等汇总；它没有把内存中的完整 `image_losses` 数组作为逐行 image-loss 原件写入这些 summary。不能从舍入后的汇总伪造那 64 个原始 atom words，更不能用旧 validation/test 的 image 数据替代 train。

实际优化不一定需要携带全部固定 image atoms。若从合法、已认证的原始来源保全

\[
A_I=\sum_{i\in I}p_iY_i,\qquad B_I=\sum_{i\in I}p_iY_i^2,
\tag{13}
\]

以及相应值域、概率和来源身份，那么

\[
\mu=A_I+\sum_{i\in S}p_iY_i(w),\quad
v=B_I+\sum_{i\in S}p_iY_i(w)^2-\mu^2
\]

已足够计算原目标及式 (7)–(8)。可使用精确有理统计量或有证明的区间包络。已有四舍五入汇总若要转为这种包络，必须独立认证汇总算法、原子构造和舍入误差；不能把汇总点值直接当作精确 \(A_I,B_I\)。

因此下一次实现可选择：读入已有且身份匹配的 image-loss 原件；读入受验证的充分统计量；或在独立协议里预先计费重新取得所缺 train image 数据。没有可核来源时应明确拒绝目标装配。本稿不要求更改或重跑 e470，也没有读取新私有 tensor 或新增 image 前向。

旧缓存曲率诊断的“speech 全部落在统一凸域”只适用于其已读取的历史 validation/test 缓存。其证明与结果稿 blobs 为
`dacc140507dab20ccb836bf93e03def30debfab9`、
`f1f577e79402b40f628b866db30bbdf0c9b732aa`，
所在子树 `faf5c6506be9c9b005d1c76814b558be82d8a75d`。
它们没有认证当前 TRAIN、当前 rank8 头或整个组合多面体；本稿不把这项历史诊断移植成新通过证据。

## 7. 数值数学对象与实际折回必须分别验收

式 (2) 的精确数学系数 \(Z_{ijk}\) 定义为存储的 \(W_k,b_k,h_i\) 数字按实数内积得到的值。通常保存或缓存的 F64 矩阵乘法结果只是该量的近似。若把缓存近似 logits 作为提议优化器输入，最终认证仍要覆盖其误差；否则优化的是另一个被悄悄替换的函数。

下一实现至少应区分：

1. **提议**：有限、计费的浮点迭代，产出 \(w\)，可失败或无候选。
2. **数学验收**：真实 simplex/目标 slab 可行、值域、固定 law、目标和梯度误差包络，以及式 (11) 的有效上界。
3. **权重折回**：得到最终实际 dtype 的 \(\widehat W,\widehat b\)，绑定原头、\(w\)、折回算法和输出参数字节。
4. **实际回放**：同环境原执行图上核 train/validation 采用门、源/输入/上游参数不变；选择封存后才读取 test。候选失败必须保留证据并恢复原参数。

低维 slab 的系数误差可以直接做成可实现的内外两套线性约束。设
\(Z_{ijk}\in[\underline Z_{ijk},\overline Z_{ijk}]\)，
真实下界 \(\ell_{ij}\in[\underline\ell_{ij},\overline\ell_{ij}]\)，
真实上界 \(u_{ij}\in[\underline u_{ij},\overline u_{ij}]\)。
因为 \(w_k\ge0\)，要求

\[
\sum_kw_k\underline Z_{ijk}\ge\overline\ell_{ij},\qquad
\sum_kw_k\overline Z_{ijk}\le\underline u_{ij}
\]

给出可核的内域 \(\mathcal C_{\rm in}\subseteq\mathcal C\)；要求

\[
\sum_kw_k\overline Z_{ijk}\ge\underline\ell_{ij},\qquad
\sum_kw_k\underline Z_{ijk}\le\overline u_{ij}
\]

给出 \(\mathcal C\subseteq\mathcal C_{\rm out}\) 的外域。候选可以在内域验收，式 (11) 的线性上界则在外域求取。这样系数/阈值不确定性不会被当成精确 LP；内域过窄、无可行点或上界过宽应如实报告。若同时给参数折回留误差余量，也应进入这些边界，而不是验收后再无条件加上去。

普通 libm 的 tanh、浮点 autodiff、FP64 parity 或 optimizer 状态本身不提供式 (11) 的严格梯度误差。若没有经过认证的 tanh/运算包络，就应把结果称为数值候选与实际质量读出，不称具有证明的全局最优解。已有 NDU 标量区间后端只包围它接收的已定义 atoms，不能自动认证前面隐藏状态、tanh 和矩阵乘法。

若已证明最终实际 logits 与数学 logits 的逐行最大误差不超过 \(\eta_i\)，则目标和 tanh 输出均在 \([-1,1]\) 时，

\[
|\ell_i^{\rm actual}-\ell_i^{\rm ideal}|\le4\eta_i,\qquad
|Y_i^{\rm actual}-Y_i^{\rm ideal}|\le2\eta_i
\quad\text{（原 speech 系数为 }1/2\text{）}.
\tag{14}
\]

这是 tanh 的 1-Lipschitz 性及平方差分解的直接上界，适用于可变有效长度，不借用固定 4096 维全坐标平均的常数。若 image atoms、费用、law 也有误差，应另外加入，不能隐藏在 \(\eta_i\) 中。

在两个原子向量及连线都处于同一合法盒域时，已有
\(|\Phi(Y)-\Phi(\widetilde Y)|\le\|Y-\widetilde Y\|_\infty\)，故固定 \(C\) 和 profile 下

\[
|U^{\rm actual}-U^{\rm ideal}|
\le \frac{\max_i 2\eta_i}{m_H}
\tag{15}
\]

适用于仅 speech 变化的本例。一个实际候选对该数学族最优值的劣差，还需把式 (12) 与相应执行误差相加。若要比较全部有限精度执行程序中的最优值，需要对整个所比较类的**一致**执行误差；只验证选中点不足以作此推广。

例如隐藏状态相同且参数误差已有界时，单坐标的精确内积扰动满足

\[
|(\widehat W_j-W_j)h_i+\widehat b_j-b_j|
\le\|\widehat W_j-W_j\|_1\|h_i\|_\infty
 +|\widehat b_j-b_j|.
\tag{16}
\]

实际 matmul 舍入及隐藏状态回放差异还要另加。真实 slab 验收应留出这些误差的向内余量。简单地把 \(w\) 四舍五入、截负、重新归一化，也会改变式 (2) 的候选；需要重新验收，不能沿用修改前的证明。

## 8. 零头给出的低成本可判别入口

以“原头、已冻结 rank8 头、零头”为例，\(w\) 仅有两个自由度。这个目录是示例合同，不表示原件已经全部到位、已经采用 rank8 或已经观察到任何新收益。

在只有 simplex/slab 的域内，零头至少有每条头方向的一段可行线段。对统一 slab，沿 \(w(\alpha)=(1-\alpha)e_0+\alpha e_k\) 可取

\[
0\le\alpha\le
\min\left(1,\frac{\tfrac12\log2}
                 {\max_{i,j:m_{ij}=1}|Z_{ijk}|}\right),
\tag{17}
\]

分母为 0 时取上限 1。实际数值版本应保守向内并覆盖计算误差。

在零头处，式 (8) 化为一个可直接计算的加权训练相关量：

\[
\left.\frac{dF(w(\alpha))}{d\alpha}\right|_{\alpha=0}
=\sum_{i\in S}\frac{q_i(e_0)}{L_i}
       \sum_jm_{ij}t_{ij}Z_{ijk}.
\tag{18}
\]

若某个方向被严格认证为正，则连续可微性给出足够小、仍在 slab 内的训练目标上升步。它不保证一个预定离散步长通过、不保证 validation 上升，也不保证优化后的输出具备语义质量。

若所有方向的精确值均不大于 0，则零头的 simplex 放松差界为 0，因而它已是这个指定凸域内的全局最大点。没有理由继续把未成功迭代解释成优化器还不够努力；这时需要扩大有证据支撑的头族、改善表示或改变另行预声明的任务，而不能偷改当前价格、风险偏好或评分。若只得到跨 0 区间，结论应是未判定，不能按浮点符号选择上述任一分支。

式 (17)–(18) 是既有凸域与边际导数对本头目录的可实施推论。它既能给下一实验提供真正的 train-only 进入条件，也允许得出有意义的零改进结论。

## 9. 费用、封存与结果标签

一次折回后的生成合同可以沿原图只执行一个 64→4096 仿射层和一个 tanh；不需要同时运行全部候选头。该说法依赖实际部署确实使用折回后的单层且形状、dtype、有效序列执行规则与原图一致，不是把 \(K\) 个生成器的费用按 \(w_k\) 打折。

应分别记录：

| 工作 | 应保留的真实口径 |
|---|---|
| 读取既有 hidden、heads、目标及 image 统计量 | 原件身份、读字节和实际 I/O；历史已支付生成引用原回执，不虚构免费取得 |
| 装配 \(Z\)、检查所有有效 logits/slabs | 实际 head/dot 操作、元素数、逐次扫描；不能藏在“仅优化两个数”里 |
| 目标、梯度和线性差界计算 | 每次评价/扫描/LP 或上界构造、成功和失败计数、时间及预声明上限 |
| 末层折回及数值认证 | 实际乘加、参数写入、误差包络与失败记录 |
| 最终模型回放 | 原图 train/validation/test 的真实前向、输出及质量评分，单独计费 |
| 最终部署生成 | 实际一个末层的执行费用；若引入稀疏/零头 skip，应另列离散执行合同 |

数学优化只需 \(F\) 及其导数，既然 \(H^{-1}\) 递增，就无需为每次内循环评价额外求 NDU 逆根。最终报告原 \(U\)、验证误差或比较其它合同需要的根，应真实计数。不能把避免不必要逆根的代数关系宣称为实测硬件提速。

若零头在实际运行时走更便宜的 skip，费用就可能随执行选择离散变化。此时“各 \(w\) 共同一次完整 dense head 费用”的前提不成立；应把该真实便宜动作另列进目录进行比较。数学组合的凹性不会自动消除此前已经证明的复制/静默成本支配或训练平台区。

下一独立实现的最小接口应冻结：
`source/profile/law/input/hidden/head-menu/mask/fee/numeric-scope` 全部身份；
指定训练可行域；预定工作上限与无候选结果；
输出 \(w,\widehat W,\widehat b\)、全域前提、目标/梯度及差界证据、
实际已消耗工作与参数前后身份。缺失 fixed image 统计量、无法认证 slab、
资源耗尽或只得到未分离的数值界，均应成为明确状态，不能隐式换目标或自动重试。

保留原固定采用门时，训练优化完成后先封存该候选和训练证据，再用 validation 做采用判断；选择封存后再读 test。新协议本身受到已经公开的旧开发结果启发，旧 validation/test 不能重命名为未见确认集。没有通过采用门时允许保持原模型或明示无候选；这和数学子问题是否有最优解是两个判断。

本稿没有证明当前 rank8 满足 slab，没有宣称当前 image 统计量缺口已经闭合，没有声称全局 NDU owner 已接入、HIA 已执行、真实条件律已校准或多模态大模型已经完成。它提供的是一个**保持原实际输出结构与原训练评分、可以被否证和计费、能够给出指定低维域内最优差界**的后续合同。

## 来源说明

正文不可变 Git blob 身份均指 `TrillionniumFoundation/hepta-private-ci`。源文件定位与 blob 共同保留，便于在主线并发变化后复核原文。rank8 的来源是已冻结候选源，实际产物是否存在及其终态应以另行发布的原始执行回执为准。本稿只使用已读取源码、已存在数学结果与纸面推导；新增实际模型调用、NDU 逆根、优化器运行和 tensor 读取均为 0。


### 实现系数更正记录

本版本更正原 blob `15c3fb27cae43c73c624b3cb721ba0f0e634ff18`（已发布条件合同）的
H 系数精确绑定：原文把概念式 \(1+\rho\) 与实际字面量系数
\(\operatorname{F64}(1.02)\) 混写。现采用实际 \(a_H\) 及
\(m_H=a_H-\lambda\)。\(F\)、末层族、slab、成本、梯度符号和数据边界均未改变；
没有修改实际科学源，也没有新增求根或模型运行。
