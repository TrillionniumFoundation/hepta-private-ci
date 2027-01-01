# 从固定方向盒的仿射无解到实际 F64 动作无解：条件性桥与尚缺契约

## 结论与本次范围

可以给出一个明确、成本很小的**条件性数学桥**：将既有零裕量 Farkas 分离下界减去非负乘子加权的评分误差上界，若仍严格为正，则同一个固定方向盒内的实际浮点头也不能同时实现该固定教师的全部比较。但现有原件尚未证明实际 NumPy/BLAS 的全盒误差契约，以及重新计算的受保护终点评分相对保存字的误差。本轮应保留已证明的精确仿射范围，不能只凭库版本、父样本逐字复现或差距看起来很大就改标实际 F64 无解。

本文件只做源码阅读、数学推导和来源登记。没有读取大 CSR、H48 或 world 载荷，没有进行新的误差数值验算、LP、矩阵乘法、模型、DP 或 PMF。既有数值结果不被重算或改写。

## 1. 首先纠正约束评分的混合定义

本次实际 `teacher_geometry.py::affine_state` 与早期 196 头 MSE 的保存父输出残差中心不同。对保存的 H48 字和参数字，令

\[
\phi=(h_1,\ldots,h_{48},1),\quad
\theta(u)=\theta_0+d\odot u,\quad u\in[0,1]^{147}.
\]

三条 Continuation 评分是**存储字所代表的精确实数点积**：

\[
S_a(u)=\sum_{j=1}^{49}\theta_{a,j}(u)\phi_j,
\qquad a\in\{1,2,3\}.
\]

`base[a]` 用 `Fraction(parent_word) * Fraction(hidden_word)` 的 49 项精确和产生，不是保存的父 Q1/Q2/Q3。相反，`S_0=0`，`S_4`、`S_5` 是保存父 Q4/Q5 字代表的精确数，并在仿射系统中固定。

因此，若实际新头得到 \(\widehat S_a=S_a+e_a\)，三条可变头只需一个绝对点积误差界。不能误加一个不存在的“保存父 Q 与精确父点积偏移”，也不能省掉真正存在的固定终点字与实际重算终点的差。

作为区别：若另一系统确实以保存父输出为截距，其误差才是 \(e(\theta)-e(\theta_0)\)，同一单头界 E 会变成 2E。本文件不把那个系统混入实际 Farkas 行。

源码依据是 `q147_filtered_teacher_box_lp_v1/full_review_v4/teacher_geometry.py` 的 `affine_state`、`comparison_rows` 和 `independently_check_serialized_state`，以及同目录 `cached_program.py` 的完整 Q/sigmoid AST 保留。

## 2. 用同一见证吸收评分误差

沿用原行、原教师、原合法动作集和原正尺度 \(s_i\ge1\)。一行比较教师 t 与竞争者 c，未加 margin 时为

\[
a_i^Tu\le b_i^0,
\quad a_i=\operatorname{coef}_c-\operatorname{coef}_t,
\quad b_i^0=\operatorname{base}_t-\operatorname{base}_c.
\]

旧归一化矩阵对应 \(a_i/s_i\)、\(b_i^m/s_i\)，其中 \(b_i^m=b_i^0-m_i\)、\(0\le m_i\le m=2^{-40}\)。设已独立通过的原区间见证给出非负精确乘子 \(\lambda_i\) 及下界 \(\delta_m\)。旧包围正确覆盖原精确归一化行是本推论沿用的前提。它给出对所有盒内点的下界

\[
\sum_i\lambda_i\left(a_i^Tu/s_i-b_i^0/s_i\right)
\ge\delta_0,
\qquad \delta_0:=\delta_m-m\Lambda,
\quad \Lambda=\sum_i\lambda_i.
\]

这里 \(\delta_0\) 是保守下界，不是另求的最小分离值；旧尺度即使依赖旧 RHS，也继续合法使用，不重新归一化、不重建矩阵。

现在要求每个相关实际评分满足 \(|\widehat S_a(u)-S_a(u)|\le E_a\)，对整个盒成立。实际 first-legal argmax 若选择 t，则对每个合法竞争者都有 \(\widehat S_t\ge\widehat S_c\)。竞争者编号更小时实际还需要严格大于；取非严格不等式只是放宽必要条件。因此

\[
S_c-S_t\le e_t-e_c\le E_t+E_c,
\quad
\sum_i\lambda_i\left(a_i^Tu/s_i-b_i^0/s_i\right)
\le\sum_i\lambda_i\frac{E_{t_i}+E_{c_i}}{s_i}.
\]

得到充分条件：

\[
\boxed{\delta_0>
\sum_i\lambda_i\frac{E_{t_i}+E_{c_i}}{s_i}}
\quad\Longrightarrow\quad
\text{同盒中不存在满足全部教师比较的实际浮点头。}
\]

若不读取各行尺度，只用 \(s_i\ge1\) 可进一步保守化。若所有参与评分都有共同界 E，则只需

\[
\boxed{\delta_m>(m+2E)\Lambda.}
\]

相等不通过。该不等式必须最终从保存的精确有理数和已证明的有理误差上界判断，不能使用显示小数、假定乘子和恰为 1，或复用 LP status2。

也可以分可变头界 \(E_C\) 与固定终点实际误差界 \(E_T\)。对于既有见证中 Continuation–Continuation 与 Continuation–terminal 两类行，保守右侧为

\[
2E_C\Lambda_{CC}+(E_C+E_T)\Lambda_{CT}.
\]

本文件不重新加总这些乘子。只在乘子为正的比较行上满足误差契约就足够；这不需要重新评价全部世界。

## 3. 序列化边界可以精确闭合，不必另付一个舍入项

`geometry` 要求全部 parent/reference 参数字绝对值不超过 16。`verify_box` 要求序列化后的实际 F64 参数相对父值处在原精确坐标线段内，零方向保留原字，49 个受保护字逐字不变。

对通过这个门的实际存储字 \(\widehat\theta_j\)，若 \(d_j\ne0\)，直接定义

\[
u'_j=(\widehat\theta_j-\theta_{0,j})/d_j\in[0,1].
\]

所有量都按其存储字的精确值理解。故整个序列化候选本身就是原实数盒的某个点；无需把“生成时的浮点 u”强行当成这个点，也无需额外估计参数序列化误差。零方向单独用原字处理。Farkas 下界对所有实数盒点成立，当然覆盖这个实际候选。

这一结论依赖**实际序列化后**的逐坐标线段门和保护字门。仅验证编辑范数、预序列化 u 或构造公式不能代替它；也不能把整个半径球当成已证明的盒。

## 4. 一个很小的条件性 binary64 点积界

源合同已要求保存 H48 的每分量属于 [−1,1]。盒内每个参数仍在两端之间，故每个参数绝对值≤16。因此三条可变头均有

\[
B=\sum_{j=1}^{48}|w_jh_j|+|b|\le49\cdot16=784.
\]

若实际审定内核确实是以下算法族：每项乘积被计算一次，随后有限加法归约并单独加 bias；binary64 RNE；没有低精度乘法、遗漏或重复项；每项传播路径及总舍入计数由不超过 100 的上界覆盖；无溢出；FMA 按其一次正确舍入语义计；渐进下溢累计绝对误差≤\(2^{-1000}\)，则标准逐步误差展开给出

\[
u_f=2^{-53},\quad \gamma_{100}=\frac{100u_f}{1-100u_f},\qquad
E_C\le784\gamma_{100}+2^{-1000}<2^{-36}.
\]

最后的严格粗界可纯代数核定：\(\gamma_{100}<101u_f\)，而 \(784\cdot101+1<2^{17}\)、\(2^{-1000}<u_f\)。该界不依赖逐行数据或候选，不需要运行模型。普通顺序求和、满足同一计数的树状归约或 FMA 可分别落入这一条件；不要求它们产生同一机器字。

但这里的“≤100”和下溢项是**待与实际机器实现绑定的算法前提**，不是从 Python 的 `@` 语法自动得出的事实。应确认实际 NumPy matmul 路径是否调用所钉 OpenBLAS、调用哪个形状/转置内核、是否有额外精度转换、归约如何覆盖各项，以及实际 FPE/FTZ/DAZ 模式。若采用别的有效计数或下溢界，只能重新写明数学上界，不能悄悄放宽原现场执行合同。

## 5. 49 个保护字与重新计算的终点评分是两个不同保证

实际原源的完整头是 `out = W2 @ hidden + b2`，含四行。随后

\[
p=\operatorname{float}\!\left(1/(1+\operatorname{np.exp}(-\operatorname{clip}(out_3,-700,700)))\right),
\quad Q_4=1-2p,\quad Q_5=2p-1.
\]

`CachedProgram` 保留了这个外层 matmul、独立 bias、sigmoid 和完整 Q 生成的原 AST。它没有把保存 Q4/Q5 直接透传到真实候选输出。

若能证明本次 4×48 内核按输出行独立执行，且未改第四行在候选调用与保存父基线调用之间具有相同实际归约、精度、FPE 和必要的布局/对齐条件，则第四行输出逐字相同。确定性的后续 sigmoid 和终点算术也随之逐字相同，\(E_T=0\)，不必另证 exp 的全域逼近误差。

当前源码检查只固定 dtype、shape 和 C contiguous，没有把实际指针对齐或 native 分支写成契约。相同 49 个参数字、相同库摘要本身不证明上述机器路径性质。已有父模型在 76,984 个固定状态的逐字复现是有价值的实测资格，但不能量化所有未试盒内候选。

另一条合法路线是直接为实际第四行、`np.exp`、除法和终点算术建立相对保存父 Q 的统一 \(E_T\)。实数 sigmoid 的 1/4-Lipschitz 性可用于组合证明，却不能替代 `np.exp` 的机器实现误差与保存父字来源。若只新增“实际输出须等保存 Q4/Q5”的准入门，可以证明通过该门的较窄候选族；不能据此倒推原盒全体自动通过。

## 6. 保存 H48 与完整 Actor 的范围

本问题的系数由固定保存 H48 字给出。对这个缓存头问题，H48 是精确输入字，不需再给 tanh 逼近误差。`CachedProgram` 只用保存 hidden 替换原内层 tanh 表达式，未改变外层头公式。

若要将结论用于另一次完整 Actor，则需另外证明该 Actor 产生同一 H48 字，或为表示变化重新建立可覆盖误差。仅知道新 H 仍在 [−1,1] 不够：已验证 Farkas 行使用特定 h，而不是整个 H 立方体。不允许把任意新 host、BLAS、上游表示或世界都纳入当前定理。

已存 `ORIGINAL_NUMERIC_PROFILE.json` 固定 Python 3.14.4、NumPy 2.3.5、OpenBLAS 0.3.32 Cooperlake 单线程及相关文件 SHA；记录 FE_TONEAREST 和一个 gradual-underflow 代表性检查。原 `head_common.py` 还明确写出 `full_historical_dispatch_or_FPE_identity_proven=False`。这些提供了静态审计的精确入口，并未自行构成全输入舍入证明。

## 7. 建议的最小后续与当前结论

不需重读大 CSR、重新拟合或重新执行 Actor。若要补完，下一阶段最小输入是：

1. 本文已列原 `CachedProgram`、geometry、原 profile，以及实际固定 NumPy core / OpenBLAS 文件身份；从实际调用链静查固定 4×48×48 的算术实现和调度条件。
2. 参数加载与存储布局的原源；确认实际 stored box 门、零方向原字和49保护字门，避免只验证生成前的 u。
3. 受保护第四行的行独立及同路径依据，或明确的 sigmoid/终点误差证明。这个环节没有闭合时，不能直接取 \(E_T=0\)。
4. 在上述契约已审定之后，再单独冻结一个小的保存结果有理数检查：读既有 \(\delta_m\)、\(\Lambda\) 和已证明的误差常数，判断严格分离式。它不需要新 LP、H48、world 或模型。本次没有执行这个检查。

如果现有 native 库不能低成本给出这种全域实现契约，可以用一个显式 binary64 点积内核定义并资格验证**新 producer**，但其结果不能冒充原 OpenBLAS producer 已被证明。

当前准确表述是：**已验证见证排除了固定 parent→reference 坐标盒中、使用原存储 H48、Continuation 精确绝对点积和保存父终点字的零裕量仿射教师动作系统。对实际 F64 头的升级已有充分条件，但实际归约与受保护终点误差契约尚未齐备。** 它不排除其他编辑方向、其他教师、相同根收益的其他策略、完整147维球内所有编辑，或其他 NDU/未见世界目标。
