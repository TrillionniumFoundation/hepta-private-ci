# Q24 连续扩展、离散执行误差与全局 NDU 更新准入

## 1. 绑定的实际前向与结论范围

本稿绑定生产提交 d6473aee54ef87f1ec191b66015b4e4e5a70b857 的两个实际算子；Root 已完整取回、全文读取并逐字核同。

| 文件 | Git blob | bytes | SHA256 |
|---|---|---:|---|
| codex-rs/hepta-neuron/src/multimodal_stem.rs | 624e4fcbd86d3d0b6604015db547d0a416b3afa9 | 21603 | 94806c0e0cc3321089d3b4fb874dab95ac7f8eaa2432646f77d937d84c83c176 |
| codex-rs/hepta-neuron/src/cell_head.rs | 43e2259fd71a000c953cad69b85f024e506de1e3 | 11391 | 1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7 |

两个算子均对每一 row 先用 checked i128 算完整仿射累加，再除以正的 Q24_SCALE，按有符号整数向零截断；随后检查输出范围。它们没有把越界值 clamp 到合法区间。CellHead 最后两行分别为 value、uncertainty，负 uncertainty 被拒绝，abstain 是 uncertainty > threshold 的离散比较。Modality stem 的 present/missing 分支、顺序、missing mask 和 generation/digest 接合都是原前向的一部分。

本稿证明三个可以直接用于实现的结论：一是明确连续 VJP 的坐标及其与 native 基点的关系；二是给出相对冻结 residual 的可验证离散误差界；三是在同一公共 law、评价合同和合法程序下，把这个误差传到全局递归 NDU，并得到充分的更新准入条件。真实 encoder、联合输出 law、一般终端评价者的 Lipschitz 常数及实际更新收益不由本稿自动获得。

## 2. 原算子的准确数值坐标

令 Q=2^24。一个 row 的存储整数为 B、W_j、X_j，且原执行完成、没有 overflow 或范围错误。定义

\[
 A=BQ+\sum_j W_jX_j,\qquad
 R=\operatorname{trunc}_0(A/Q),\qquad
 y_{\rm nat}=R/Q.
\]

对应的实坐标为 b=B/Q、w_j=W_j/Q、x_j=X_j/Q，因此未量化仿射值是

\[
 a(b,w,x)=b+\sum_jw_jx_j=A/Q^2.
\]

native 的实数 residual 为

\[
 r(A)=y_{\rm nat}-a=\frac{RQ-A}{Q^2}.
\]

这里的 trunc 是向零截断，不是 floor、round-to-nearest 或随机舍入。由整数除法的余数性质，

\[
 |r(A)|\le\frac{Q-1}{Q^2}<\frac1Q.
\]

A>0 时 r(A)≤0；A<0 时 r(A)≥0；A=0 时 r=0。等号和符号来自原整数算术，不能用浮点近似替代。

原项目参数/值上界为 ±8Q，shape 与参数个数另有硬上限。这些前件使原 API 有界，但它们不消除量化台阶，也不使范围拒绝成为一个可微 clamp。

## 3. 在 native 基点锚定的连续扩展

固定合法基点 θ0=(b0,w0,x0) 和原执行得到的 residual r0。定义

\[
 \widetilde y(\theta;\theta_0)=a(\theta)+r_0.
\]

r0 在这一局部扩展中是常数，而非随 θ 重新量化的函数。所以

\[
 \widetilde y(\theta_0;\theta_0)=y_{\rm nat}(\theta_0).
\]

对于给定输出 cotangent λ，连续扩展的 VJP 为

\[
 \bar b=\lambda,\qquad
 \bar w_j=\lambda x_{0j},\qquad
 \bar x_j=\lambda w_{0j}.
\]

多 row 共享输入时，必须累加所有 row 的贡献：

\[
 \bar x_j=\sum_i \lambda_iw_{0ij}.
\]

这些是相对于实坐标 b、w、x 的导数。相对于原存储整数 B、W、X 的形式导数另乘 1/Q，不能混用两种尺度。若 λ 是 Q32 区间而系数为 Q24 整数，可直接保存 Q56 的 signed i128 分子及区间端点，避免过早向零截断；任何后续除法必须遵守所声明的外向舍入。

这不是原量化函数的导数。在实数延拓下，量化函数在台阶内部局部常数、在台阶边缘不光滑；存储整数本身也没有通常意义上的无穷小变化。连续扩展提供可解释的候选方向，不能仅因基点值相等就宣称它等于整段 native 程序的真实梯度。

若冻结 x，只更新这一层的 b、w，则扩展对参数严格仿射。若 w 与 x 同时变动，则精确增量还包含

\[
 \Delta a=\Delta b+\Delta w\,x_0+w_0\Delta x+\Delta w\,\Delta x.
\]

最后一项是 VJP 一阶式没有包含的交叉项。多层、encoder、非线性 decoder 和参数相关 law 均须另外处理其完整链式关系。

## 4. 单层误差：一般界与同号改进

任意另一个合法整数候选 θ1 的 residual 为 r1，则

\[
 y_{\rm nat}(\theta_1)-\widetilde y(\theta_1;\theta_0)=r_1-r_0.
\]

由上一节的整数 residual 界立即得到可用的闭区间界

\[
 |y_{\rm nat}(\theta_1)-\widetilde y(\theta_1;\theta_0)|
 \le \frac{2(Q-1)}{Q^2}<\frac2Q. \tag{1}
\]

若基点与候选的 A 同属非负半轴或同属非正半轴，则两个 residual 同在长度 (Q−1)/Q² 的单侧区间，故

\[
 |y_{\rm nat}(\theta_1)-\widetilde y(\theta_1;\theta_0)|
 \le \frac{Q-1}{Q^2}<\frac1Q. \tag{2}
\]

相同原输出符号不一定说明 A 符号相同，例如两个绝对值小于 Q 的相反 A 都会输出 R=0。因此同号改进必须绑定 pre-truncation accumulator A，不能只检查最后的 Q24 输出。

界(1)的系数2无法在未加符号条件时普遍改成1：取 A0=Q−1、A1=−Q+1，则两个 native 输出都为0，但 r1−r0=2(Q−1)/Q²。该对 A 可由一个 row、B=0、X=1、W0=Q−1、W1=−Q+1 实现；原输入和参数都在 ±8Q 内。

一个直接反例说明正的 surrogate 方向不足以证明 native 改善：固定 X=Q/2、B=0，W0=2，W1=3。native 的 R0=R1=1，而锚定扩展从1/Q增加到3/(2Q)。若净终值是 −2 加该实输出，则在 E≥1 的递增 Riccati flow 下，surrogate 值严格增加，而真实 native 值没有变化。该例是精确代数反例，本稿没有把它冒称为已运行的模型实验。

## 5. 多层固定分支的误差传递

考虑一个明确声明的 L 层仿射串联。每层 native 执行在合法域内，每层扩展使用原基点该层的冻结 residual 向量；层间没有改变 present/missing、mask、abstain、reset 或其他离散分支。各层矩阵实坐标为 W_l^1。输入差界为 e0，定义

\[
 e_l=\|z_l^{\rm nat}-z_l^{\rm ext}\|_\infty,\qquad
 M_l=\|W_l^1\|_{\infty\to\infty}
     =\max_i\sum_j|w_{lij}^1|.
\]

对每层加减同一个仿射值，再用三角不等式，得到

\[
 e_l\le M_l e_{l-1}+q_l,\qquad
 q_l=\frac{2(Q-1)}{Q^2}. \tag{3}
\]

如果每个 row 都已经核实 candidate 的 native accumulator 与其基点 accumulator 同号，可用 q_l=(Q−1)/Q²。这里 residual r_l^1 取自该层实际 native 输入，扩展输入不同的影响已经由 M_l e_(l−1) 计入，不得漏掉或重复计算。

递推展开为

\[
 e_L\le
 \left(\prod_{l=1}^{L}M_l\right)e_0+
 \sum_{k=1}^{L}q_k\prod_{l=k+1}^{L}M_l. \tag{4}
\]

若输入和参数都固定为基点，逐层 induction 给 native 与锚定扩展完全一致。重新量化输入、参数或新增预处理误差必须进入 e0 或相应 q_l，不能被“锚定”一词自动消除。

本结论对两处实际仿射算子的任何合法串联适用；它不宣称仓库的 multimodal stem、未知真实 encoder 与 CellHead 已经形成了只含这两层的生产流水线。真实 encoder 的误差和 Lipschitz 接缝必须另行提供。若加入其他固定分支、已证明 Lipschitz 的算子，可在递推中使用其实际 Lipschitz 界；若无法给出该界，则不能由(4)推端到端误差。

## 6. 固定公共 law 下全局 NDU 的误差界

取同一个有限公共信息树，固定合法程序、终端评价合同、费用发生位置、条件转移概率和所有 flow 系数 E_v≥1。每个内部节点先按其真实公共条件概率取子值均值，再作用

\[
 F_E(y)=\frac{4Ey}{4-(E-1)y},\qquad y\in[-4,0].
\]

各 native 和 surrogate 终端净值都在[-4,0]；整个比较中所有内部值保持这一闭区间。在该域内，

\[
 0<F_E'(y)=\frac{16E}{[4-(E-1)y]^2}\le E.
\]

因此，对同一个概率行 p 和两个子值向量 v、w，

\[
 |F_E(\sum_jp_jv_j)-F_E(\sum_jp_jw_j)|
 \le E\sum_jp_j|v_j-w_j|.
\]

令 Pmax 是任意 root-to-leaf 路径的 E 乘积之最大值。由逆向 induction，若所有叶的净终值误差≤εY，则

\[
 |V_{\rm nat}-V_{\rm ext}|\le P_{\max}\varepsilon_Y. \tag{5}
\]

这个证明保留了每一公共均值与 flow 的先后顺序；随机完成时间可按实际完成/存活公共树展开。不能用平均 duration、隐藏 source 先 flow、或独立化 duration/outcome 来替代该同一树。

若同一终端净值映射在比较域内有已证明的 K-Lipschitz 常数，则 εY≤K e_L。若净值同时含其他可量化误差，必须先按原评价合同得到完整 εY。一般 running cost、偏好状态变化或改变 flow 的费用必须在对应节点处理，不能一概在最终 utility 后减一个误差预算。

上界 Pmax、K 和 M_l 应来自准确系数或外向包围。没有这些量的来源及有效域，式(5)只是条件定理，不是实际模型已拥有的误差保证。

## 7. 从扩展改进到 native 改进的充分条件

设基点扩展在完整比较程序上与 native 逐路径吻合，候选的 surrogate 改进为

\[
 g_{\rm ext}=V_{\rm ext}(\theta_1;\theta_0)-V_{\rm nat}(\theta_0).
\]

在第6节的所有前件下，由(5)，

\[
 V_{\rm nat}(\theta_1)-V_{\rm nat}(\theta_0)
 \ge g_{\rm ext}-P_{\max}\varepsilon_Y. \tag{6}
\]

若 g_ext 是区间计算或抽样估计，则必须使用有效下界 g_lower，并保留其数值/统计误差；充分准入条件是 g_lower>Pmax εY，同时满足全部硬约束。两个较高的保守下界之差不能代替改进下界，先前 tangent/sequential 定稿中的反例仍适用。

VJP只给一个局部一阶方向。一般情形应评估候选的实际有限 surrogate 前向，或提供沿整段参数路径有效的余项上界。若另外证明连续目标的 Hessian 范数≤H，则可用

\[
 g_{\rm ext}\ge \nabla V_{\rm ext}(\theta_0)^\top\Delta
                -\tfrac12H\|\Delta\|^2.
\]

H 的有效域、目标函数和范数都是额外前件。一个较窄的例外是：固定 law、flow 和公共树，所有叶净值对待改参数仿射；Riccati flow 是递增凸函数，逐层条件均值与递增凸复合保持凸性，此时一阶切面本身就是连续目标的全局下界。这个例外不能推广到共同更新 encoder、多个仿射层或一般 decoder 的情况。

## 8. 优化菜单、共同 θ 与法则变化

式(5)首先针对一个冻结合法程序。若两种执行表示在完全相同的可行程序类 Π 上对每个 π 都有同一 ε 界，则

\[
 |\sup_{\pi\in\Pi}V_{\rm nat}(\pi)-\sup_{\pi\in\Pi}V_{\rm ext}(\pi)|
 \le\varepsilon.
\]

证明是逐个程序的双向不等式取上确界。这不要求 unique winner，但要求同一个可行类和统一有效的误差界。

相比之下，使用“当前 winning action 的 VJP”作梯度时，需要适用邻域内 winner 稳定或正确处理非光滑包络。对每个状态独立选择最优 row 可能无法由同一个共享 θ 实现；量化、abstain 或输入缺失状态还可能改变可行菜单。只在局部节点有 strict gap，不能自动证明所有隐藏状态、后续动作和真实公共过滤都保持。

若 θ 同时改变叶质量 p、质量矩 q、终值、post/wait 时钟或参数相关 stopping law，第6–7节的固定-law前件不再成立。此前质量-矩稳定性界在其原公共树、同一 E 和合法域内给出

\[
 |V(p,q)-V(\widehat p,\widehat q)|
 \le 2(P_{\max}-1)\|p-\widehat p\|_1+
       P_{\max}\|q-\widehat q\|_1.
\]

它可作为另一个有来源的误差项，但 q 已包含 p 与终值的联合变化，不能再无条件重复加同一终值误差。公共树、隐藏信息披露或停止规则改变时，须先构造合法共同表示，或重新用完整 paired evaluation 比较两程序。仅知道两个神经网络输出的 softmax 向量接近，不等于知道环境联合 law 的上述差界。

## 9. 对当前实现的直接要求

连续 VJP 返回值应绑定真实参数、输入、generation、原 native output、完整 accumulator/residual、层顺序及梯度坐标；同一参数在多个 modality/cell/公共分支共享时累加其全部贡献。Q56 结果与后续 i128 运算需要完整 shape/位数/工作预算，不能以局部数值精确代替全局资源账。

固定 mask/present 状态只对当前输入合同有效；参数 digest 和 generation 在真正更新后必须按原规则形成新的候选身份，不能继续使用旧身份。原 output range、负 uncertainty、abstain 比较与其错误路径保持原语义。生成候选、有限前向、验证、传输与部署切换的实际工作均须计入原资源/费用合同。

建议把 native/extension 的单层残差、同号界、共享输入 cotangent 累加和“一阶正方向但离散值不变”的用例纳入实现回归。当前本稿的代数示例尚未通过新数值入口执行；它不继承已有201项或原Rust测试结果。

实现顺序是：绑定并计算层级 VJP；以实际共同参数生成合法有限候选；保留 native 对照与模型/法则误差；用固定任务、完整配对轨迹和正确费用位置完成准入；最后由原 owner 路径应用。完成这个链条之后，才有资格比较梯度训练、直接权重编辑与传统训练的端到端成本和收益。
