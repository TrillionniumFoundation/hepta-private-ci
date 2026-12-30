# 输入条件 HCSN：跨层系数扰动与完整输出误差

## 1. 对应源码与结论对象

本推导针对 `tools/hcsn/direct_stem_20261227/upstream/model.py` 的
`input_conditioned_frozen_erlang_v1`，固定 Git blob 为
`36f6c71d0b01cfab16bb28f2d6e22041587444cd`，文件 SHA-256 为
`3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。
配置定义的 Git blob 为 `2d8cece354840fc1aa952d3d54ea67e97fe9d892`。
本文已读取两个完整源文件；数学结论只使用下面逐项列出的公式和条件。

这一 specialization 的速率取决于本层输入，而不取决于本层上一时刻的
boundary。上一层输出改变后，下一层的 drive、duration、gate 会重新生成。
因此，把同一系数序列的 Q24 误差界直接逐层套用并不成立。

本文给出一个完整的条件性传播界：从输入与初始状态误差、每层矩阵范数、
系数求值缺陷和其它算术缺陷，递推到最后 hidden 和每个线性 head 的误差。
内部状态收缩与跨层放大分别保留。结论比较同权重、同配置的理想实数网络和
一个满足明确局部误差合同的 Q24 混合实现；没有把旧 float32 对照运行重新
标为严格实数误差验证，也没有产生训练、质量提升或 RSI 结论。

Q24 实现采用已接通的 sequential 逐 token 递推。源码另有 parallel scan；
若实际使用并行组合或改变取整位置，必须单独核对其局部误差合同。
两个实现的初始 b/ready 都须处于单位方块；源码并未对所有外供
`initial_state` 自动验证这个前提。所有误差合同输入必须非负、有限，且
实际数值路径不能产生未被合同处理的 NaN、无穷值或非法 gate/整数状态。

## 2. 从实际仿射系数还原其理想流

记 channel 输出为 \(c,p,h\in[0,1]\)，duration 为 \(\tau\)，
\(\lambda=1/2+h\)。`affine_coefficients` 所对应的理想、输入冻结状态流是

\[
\dot b=-\frac34 b+\frac{9c+27p}{64}+\frac{3h}{16}r,
\qquad
\dot r=\frac12-(\frac12+h)r.
\tag{1}
\]

这由源码中的
\(\text{steady}=(3c+9p+4eh)/16\)、\(e=(1/2)/\lambda\)
及 \(g=(3/16)h I\) 直接化简得到：steady 中的 \(eh/4\)
与 \(g e\) 所对应的常数项相消。

在方块 \([0,1]^2\) 的四条边上，向量场均指向内部或切向。因此初始状态在
该方块内时，理想流一直保持在其中。流的线性部分为

\[
A_h=\begin{pmatrix}-3/4&3h/16\\0&-(1/2+h)\end{pmatrix}.
\]

其最大范数对数范数满足

\[
\mu_\infty(A_h)
=\max\{-3/4+3h/16,-1/2-h\}\le-1/2.
\]

所以对同一冻结输入与任意两个合法初始状态，

\[
\|F_{u,v}(s)-F_{u,v}(s')\|_\infty
\le e^{-\tau(v)/2}\|s-s'\|_\infty.
\tag{2}
\]

这里 \(u\) 是 drive preactivation，\(v\) 是 time preactivation。
该结论统一覆盖所有 channel 值，且不需要先假设某个实际权重矩阵很小。
它只约束本层内部的两个状态。

理想仿射系数非负，且满足
\(d_b+g+r_b\le1\)、\(d_a+r_a\le1\)：非负性来自合作线性系统的流，
行和结论来自以 \((1,1)\) 为初始值时仍不离开方块。实际浮点系数的行和
不能直接用这一理想结论替代，仍须检查原生整数定义域。

## 3. channel 与 duration 对输入的统一界

源码中的三个常数由有理运算生成、最后转为 Python float。把这些存储的
常数作为精确实数解释时，它们分别满足

\[
0\le A\le1/5,\qquad0\le U\le27/100,\qquad0\le W\le9/50.
\]

未转 float 前的比值为 \(469/2474,2944/11133,640/3711\)。
端点 clamp 是 1-Lipschitz，不会放大以下界。

对 \(y\ge0\)，写 \(z=e^{-y}\)、\(q=1-z\)。call 的第一部分为
\(q^2[A(2+z)+U(3+2z+z^2)]\)。由
\(2qz\le1/2\)、\(|[A(2+z)+U(3+2z+z^2)]'|\le A+4U\)，
以及 \(|(1-4y)e^{-4y}|\le1\)，有

\[
L_c\le\frac52A+7U+2W\le\frac{11}{4}.
\]

put 的导数绝对值为 \(9y e^{-3y}\)，不超过 \(3/e<9/8\)。
hit 在负半轴的导数绝对值不超过 \(3/4\)，在正半轴为
\((3/4+y)e^{-2y}\le3/4\)，且在零点连续。两者与 call 在
\(y=\max(x,0)\) 的连接也连续。因此可统一取

\[
L_c=11/4,\quad L_p=9/8,\quad L_h=3/4.
\tag{3}
\]

channel 输入是 \(0.825-u\)，平移与符号改变不改变 Lipschitz 常数。
对式 (1) 的两个不同冻结 drive，采用其中一个系统的状态矩阵，并把另一个
系统的状态保持在单位方块中，外部差异项的最大范数不超过

\[
K|u-u'|,\qquad
K=\max\left\{\frac34\left(\frac{3L_c+9L_p}{16}
  +\frac{L_h}{4}\right),L_h\right\}=\frac{513}{512}.
\tag{4}
\]

结合式 (2)，同一 duration 的 drive 扰动贡献不超过
\(2K(1-e^{-\tau/2})|u-u'|\)。另一方面，方块内
\(|\dot b|\le3/4, |\dot r|\le1\)，故改变 duration 的贡献不超过
\(|\tau-\tau'|\)。

对源码的
\(\tau(v)=\tau_{\min}+(\tau_{\max}-\tau_{\min})\sigma(v)\)，
sigmoid 导数不超过 \(1/4\)。令

\[
q=e^{-\tau_{\min}/2},\qquad
A_\tau=2K(1-e^{-\tau_{\max}/2}),\qquad
B_\tau=(\tau_{\max}-\tau_{\min})/4.
\]

对合法的两个状态及任意有限 preactivation，得到

\[
\|F_{u,v}(s)-F_{u',v'}(s')\|_\infty
\le q\|s-s'\|_\infty+A_\tau|u-u'|+B_\tau|v-v'|.
\tag{5}
\]

需要有理数上界时，可完全避免计算指数，使用

\[
\overline q=\frac1{1+\tau_{\min}/2}<1,\qquad
\overline A_\tau=K\min\{\tau_{\max},2\}.
\tag{6}
\]

式 (6) 分别来自 \(e^x\ge1+x\) 与 \(1-e^{-x}\le\min\{x,1\}\)。
任何配置下都应使用该配置实际存储数值的精确解释或有方向保证的包围；
不能默认十进制文本等于 binary64 存储值。

## 4. Q24 原语与系数求值缺陷

记 \(S=2^{24}\)。混合实现对实际得到的非负系数逐个向下量化，且必须通过

\[
D+G+C\le S,\qquad A+H\le S,
\quad B,R\in\{0,\ldots,S\}.
\tag{7}
\]

原生商见证核验证实际商，因此输出就是已检查分子的向下整商。式 (7)
保证下一状态也处于整数单位方块，且分子不超过 \(S^2=2^{48}\)。

将实际生成系数与**同一实际 preactivation 对应的理想式 (1) 系数**比较，
定义或独立上界

\[
\eta_b\ge|\widetilde d_b-d_b|+|\widetilde g-g|+|\widetilde r_b-r_b|,
\qquad
\eta_r\ge|\widetilde d_a-d_a|+|\widetilde r_a-r_a|.
\]

由于乘数是已经处于单位方块中的整数状态，系数求值缺陷、系数量化和最终
取整的合计单步误差不超过

\[
\epsilon=\max\{\eta_b+4/S,\eta_r+3/S\}.
\tag{8}
\]

式 (8) 不假设两个网络使用相同系数。它也不把 float32 系数求值误差设为零。
单纯观察一些点的数值误差小，不能证明所有调用点都满足所需 \(\eta\)。

### 近零 gap 的多项式分支

源码近零分支使用的是
\(1-g/2+g^2/6-g^3/24\)，而理想函数是
\((1-e^{-g})/g\)。即使所有算术改为精确实数，这个多项式也是近似。
若该分支的 \(|g|\le a<1\)，Taylor 余项给出积分误差

\[
|I_{\rm poly}-I_{\rm exact}|
\le\tau_{\max}\frac{a^4}{120(1-a)}.
\]

这里只在实数公式中比较两个分支，使用了 \(d_b\le1\) 和
\(e^a\le1/(1-a)\)。由于 \(g\) 系数前因子为 \(3h/16\)，且
equilibrium 不超过 1，这个近似单独造成的 b 行系数缺陷不超过

\[
\eta_{\rm series}\le\tau_{\max}\frac{a^4}{320(1-a)}.
\tag{9}
\]

这里的 a 必须包围理想实数 gap。实际 near 谓词使用的是舍入后的 gap；
仅包围存储阈值并不能自动包围理想 gap。若另有
\(|\widetilde g-g|\le\zeta\)，才可在该分支取
\(a=t_{\rm upper}+\zeta<1\)，其中 \(t_{\rm upper}\) 包围实际阈值。
若没有这个 gap 缺陷界，应直接为式 (8) 提供有效的系数缺陷包围。
实际浮点 exp/expm1、分支选择及其它中间运算造成的误差仍须另计。
式 (9) 既不忽略分支的微小差异，也不把近零分支称为逐位精确 ODE 解。

## 5. 一层完整 HCSN block 的误差合同

本节同一层的两个网络权重、bias、residual scale 和配置相同。
hidden 使用欧氏范数；每个 token 的所有 b/ready 分量合用最大范数。
令 \(d\) 为宽度，\(\varepsilon_{\rm rms}>0\) 为配置值。

参数无关 RMS 映射为

\[
R(x)=x/\sqrt{\|x\|_2^2/d+\varepsilon_{\rm rms}}.
\]

其 Jacobian 在与 x 正交方向上的特征值为分母的倒数，在 x 方向上为
\(\varepsilon_{\rm rms}(\|x\|_2^2/d+\varepsilon_{\rm rms})^{-3/2}\)。
因此全局有

\[
\|R(x)-R(x')\|_2\le\varepsilon_{\rm rms}^{-1/2}\|x-x'\|_2.
\tag{10}
\]

取可核实的矩阵范数上界

\[
D\ge\|W_{\rm drive}\|_{2\to\infty},\quad
T\ge\|W_{\rm time}\|_{2\to\infty},\quad
G\ge\|W_{\rm gate}\|_{2\to2},\quad O\ge\|W_{\rm out}\|_{2\to2}.
\]

最大行欧氏范数给出前两个量；Frobenius 范数可以作为谱范数的保守上界。
若使用浮点计算范数，必须另有向上包围，不能把最近舍入值直接当数学上界。

对第 t 个 token，令：

- \(X_t\) 是本层两个输入 hidden 的欧氏误差上界；
- \(E_t\) 是本层所有整数/理想状态的最大误差上界；
- \(a^u_t,a^v_t\) 分别包围该 token 的实际 drive/time preactivation 向量相对于
  `W R(actual_hidden)+bias` 的最大范数误差，包含实际 norm 和 Linear 的算术影响；
- \(a^g_t\) 包围实际 gate 向量相对于该实际 hidden 的理想 sigmoid gate
  的欧氏误差，且实际 gate 必须仍在 \([0,1]^d\)；
- \(a^o_t\) 包围实际输出相对于
  \(x+\rho[W_{\rm out}(6(\widehat b-3/8)\,\widehat{gate})+b_{\rm out}]\)
  的欧氏算术误差。这里包括没有由前面各项覆盖的 boundary、mix、cast、
  out Linear、residual 运算，避免遗漏或重复混入状态系数误差。

这些是明确的数值合同输入，必须由实现的独立分析或包围产生；本定理不赋予
调用者随意填写零误差的权利。令 \(R_\varepsilon=1/\sqrt{\varepsilon_{\rm rms}}\)，
\(\epsilon_t\) 由式 (8) 给出，其中该 token 的 \(\eta_b,\eta_r\) 分别对
全部通道取最大值，因而 \(\epsilon_t\) 同时包围全部状态分量。则

\[
L=(A_\tau D+B_\tau T)R_\varepsilon,
\qquad
z_t=A_\tau a^u_t+B_\tau a^v_t+\epsilon_t,
\]

\[
\boxed{E_t\le q E_{t-1}+L X_t+z_t.}
\tag{11}
\]

证明是把式 (10) 给出的 preactivation 差代入式 (5)，最后加入式 (8)。
候选状态用式 (7) 保持在单位方块中，理想状态由第 2 节保持在方块中。
因此式 (5) 和系数缺陷项的乘数条件在每一步都成立，归纳没有循环假设。

输出 boundary 的绝对值不超过 \(15/4\)，其两轨差不超过 \(6E_t\)。
sigmoid 为 \(1/4\)-Lipschitz，实际 gate 在单位区间，于是完整 block 输出满足

\[
\boxed{Y_t\le C X_t+H E_t+w_t,}
\tag{12}
\]

其中

\[
C=1+\frac{15}{16}|\rho|OG R_\varepsilon,
\quad H=6|\rho|O\sqrt d,
\quad w_t=\frac{15}{4}|\rho|O a^g_t+a^o_t.
\]

具体地，将 mix 差写成
\(6(b-b')gate+6(b'-3/8)(gate-gate')\)，分别用
\(\|b-b'\|_2\le\sqrt d E_t\) 与 gate 的欧氏差界，再通过 out 和 residual。
共同 bias 抵消；数值求值误差已经在对应的 a 项中保留。

还可同时使用两个不依赖线性化的小范围界：两个合法状态的差不超过 1，
故式 (11) 的右侧可与 1 取最小值。两个 mix 的每个坐标都在
\([-9/4,15/4]\) 内，因此

\[
Y_t\le X_t+6|\rho|O\sqrt d+a^o_t.
\tag{12b}
\]

式 (12) 与 (12b) 可取较小值；后者只使用实际 gate 仍在单位区间的条件，
不需要另加 gate 误差。这可以避免保守全局 Lipschitz 常数产生无必要的大值，
但没有把真实精度误差直接改成观测最大值。

## 6. 有限序列、任意有限层数与 head

式 (11) 的精确递推形式是

\[
E_t\le q^t E_0+\sum_{j=1}^t q^{t-j}(L X_j+z_j).
\tag{13}
\]

把当前层的 \(Y_t\) 作为下一层的 \(X_t\)，就得到逐 token、逐层的完整
误差传播。下一层的系数变化由其自己的 L 项承担，没有冻结成上一轮的系数。
输入投影的误差须作为第一层 \(X_t\) 提供；每层 checkpoint 的实际初始状态
误差须作为该层 \(E_0\) 提供，不能用另一个 generation 的状态替代。

若仅需统一的保守表达，记 \(X=\max_t X_t\)、\(z=\max_t z_t\)、
\(w=\max_t w_t\)，则可取

\[
\max_t E_t\le E_0+\frac{LX+z}{1-q},
\]

\[
Y\le\Gamma X+\mathcal B,
\quad \Gamma=C+\frac{HL}{1-q},
\quad \mathcal B=H E_0+\frac{Hz}{1-q}+w.
\tag{14}
\]

对第 \(1,\ldots,m\) 层分别使用其实际配置和范数，有

\[
X_m\le\left(\prod_{\ell=1}^m\Gamma_\ell\right)X_0+
\sum_{j=1}^m\left(\prod_{\ell=j+1}^m\Gamma_\ell\right)\mathcal B_j.
\tag{15}
\]

空积为 1。在初始误差和全部 \(\eta,a\) 数值合同输入非负、有限的前提下，
有限层、有限权重、正 RMS epsilon 和正 dt_min 保证这些表达式有限；
有限参数本身不能排除实际浮点中间值溢出。
对实际有用的数值界，优先使用式 (11)–(13) 的逐 token 版本，避免不必要的
全时域最坏值乘积。

对同一线性 head，取 \(N\ge\|W_{\rm head}\|_{2\to\infty}\)，并包围其算术
最大范数误差为 \(a^{\rm head}_t\)，则每一输出坐标的差不超过

\[
e^{\rm head}_t=N Y_t+a^{\rm head}_t.
\tag{16}
\]

若理想分类 logits 的最大值唯一，且与次大值的间隔严格大于
\(2e^{\rm head}_t\)，则其 argmax 与候选实现一致。等号或间隔不足时，
该定理不作 argmax 保持声明。回归头直接使用式 (16)，不需要人为转成类别。

## 7. 对现有证据及架构的含义

1. **内部状态收缩已从实际方程得到。** 同一输入下可取统一率 1/2；这比
   仅在若干系数点观察到行和小于 1 更强。它仍然只针对这个输入冻结的
   Erlang specialization，不覆盖原反冲、Brownian QVI、任意 reset 或同层状态反馈。
2. **完整残差层没有自动收缩。** 式 (14) 中 C 已至少为 1，跨层范数、RMS
   epsilon 与小 dt_min 还会放大上界。不能从 b/ready 的稳定性推出所有 hidden、
   logits、学习 Jacobian 或整个 agent 的收缩。保留学习可塑性与控制状态误差
   是不同设计问题。
3. **已有两层 float32/原生对照保持其原义。** 原运行实际记录了不同层输入
   下的重新生成系数和最终输出差异。这是数值实验；本文没有原权重快照、完整
   per-op 浮点包围，也没有为那次运行生成新的范数或零舍入误差记录。
4. **下一项实现工作有明确接口。** 对真正部署的冻结权重计算有方向保证的
   行范数/谱范数上界；对 exp/expm1、norm、Linear、gate 等实际算术提供局部
   包围；带入真实初始状态身份与式 (11)–(16)。若上界太大，应改善分析或
   核实现，并实测更合适的 epsilon、scale 和权重结构，不应把观测最大误差
   当成统一界。
5. **权重编辑与任务改进另有义务。** 本文比较同权重两实现；改变权重需要
   再加入参数扰动项。输出误差小、argmax 保持和任务效用提高也不是同一结论。
   候选采用仍需真实评价、全成本及 owner 的既有发布/撤销路径。

本文件是源码对应的数学推导。独立审阅、精确常数检查与任何后续执行结果应
各自保留来源和状态，不能将本推导记作新的 HIA 编译证明或已发生的云运行。
