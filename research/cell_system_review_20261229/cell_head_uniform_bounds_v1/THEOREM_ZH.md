# CellHead 的全域输出与两代参数差：源码驱动的整数结论

本文只做证明与显式纸面反例，没有执行模型、训练、科学实验或 Rust 测试，不修改 constructor、generation gate 或采用权限。

## 1. 固定来源与真实数值语义

固定提交 c256658982b2d25a8e41ab06865272cc15ccc945：

- [cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c256658982b2d25a8e41ab06865272cc15ccc945/codex-rs/hepta-neuron/src/cell_head.rs)，Git blob 4cdaf66c4934cdae98b2d05861565726666f7068。
- [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c256658982b2d25a8e41ab06865272cc15ccc945/codex-rs/hepta-neuron/src/shared_encoder.rs)，Git blob de693d7e60bbee25ce132f63c6c93d643e65f5a7。

令 \(S=2^{24},C=8S\)。合法共享特征的完整整数盒为

\[
\mathcal X_n=\{x\in\mathbb Z^n:|x_i|\le C\},\qquad1\le n\le4096.
\]

head 的每行参数为 signed Q24 raw 整数，满足 \(|b_j|,|w_{ji}|\le C\)。action 行在前，随后为 value 与 uncertainty。实际代码把 bias 先乘 S，再与全部乘积在 i128 中累加，最后仅做一次向零除法：

\[
N_j(x)=Sb_j+\sum_i w_{ji}x_i,\qquad
z_j(x)=T_S(N_j(x)),\quad T_S(a)=\operatorname{trunc}_0(a/S).
\tag{1}
\]

\(z_j\) 是 raw 输出，对应实数 \(z_j/S\)。不能误写成逐乘积舍入，也不能遗漏 bias 在除法前的位置。

对任意累加前缀，\(|N|\le(8+64n)S^2<2^{67}\)，且最终 raw 商的绝对值不超过 \((8+64n)S<2^{43}\)。所以当前合法域内的 i128 乘加与 i64 转换不会溢出；实现仍应保留 checked 运算。实际拒绝分支还包括身份不匹配、输出越界与负 uncertainty。

## 2. 共同尺度截断的差分引理

对整数 \(a,b\) 与正整数 \(S\)，

\[
|T_S(a)-T_S(b)|\le\left\lceil |a-b|/S\right\rceil.
\tag{2}
\]

**证明。** 同号时分别应用 floor 或 ceil 的差分不等式。异号时，左侧为
\(\lfloor|a|/S\rfloor+\lfloor|b|/S\rfloor\)，不超过
\(\lfloor(|a|+|b|)/S\rfloor\le\lceil|a-b|/S\rceil\)。零也包含其中。证毕。

因此共同数值 feature 上，

\[
|z_{1j}(x)-z_{0j}(x)|
\le
\left\lceil
\frac{|S\Delta b_j+\sum_i\Delta w_{ji}x_i|}{S}
\right\rceil .
\tag{3}
\]

无需额外的 \(2/S\) 实数舍入罚项；零分子差严格给出零输出差。ceil 一般不可去掉：取合法 \(x=1,b_0=b_1=0,w_0=S-1,w_1=S\)，两个分子为 \(S-1,S\)，raw 输出为 0、1，尽管分子只差 1。此处是纸面精确算例，没有声称已执行。

## 3. 全盒精确端点及实际返回成功条件

令

\[
R_j=8\sum_i|w_{ji}|,\qquad L_j=b_j-R_j,\qquad U_j=b_j+R_j.
\tag{4}
\]

**定理 1。**
\(\min_{\mathcal X_n}z_j=L_j,\ \max_{\mathcal X_n}z_j=U_j\)。

**证明。** 线性分子的两个极值为 \(S(b_j\mp8\sum_i|w_{ji}|)\)，分别在
\(x_i=\mp8S\operatorname{sgn}(w_{ji})\) 取得。零权重坐标任选端点。它们恰为 S 的倍数，向零截断不改变其除后值；再用 \(T_S\) 的单调性即得。证毕。

在 encoder、generation、cell 成员与宽度检查均已通过的前提下，整个 evaluate 对完整盒上所有输入返回成功，当且仅当每行满足：

\[
\begin{array}{ll}
-C\le L_j,\ U_j\le C,&\text{所有 action/value 行};\\
0\le L_u,\ U_u\le C,&\text{uncertainty 行}.
\end{array}
\tag{5}
\]

这是对**整个接口盒**的必要且充分条件。uncertainty 条件等价于
\(8\|w_u\|_1\le b_u\le C-8\|w_u\|_1\)。实际 encoder 可达集合若更小，(5) 仍充分，但可能不必要。

**合法参数仍被拒绝的反例。** 一维 action 行取旧 \(w=S,b=0\)，新 \(w=S+1,b=0\)；其余 value/uncertainty 行全零。两 head 参数均满足 constructor。合法数值 feature \(x=8S\) 下，旧 raw 输出为 \(8S\)，新为 \(8S+8\)，后者触发实际 OutputRangeViolation。所以“参数合法且更新很小”不意味着全域输出存在。

## 4. 两代 head 的精确最大数值差

同一行布局下，定义

\[
B_j^{\rm raw}=|\Delta b_j|+8\sum_i|\Delta w_{ji}|.
\tag{6}
\]

**定理 2。** 对 (1) 的数值表达式，

\[
\max_{x\in\mathcal X_n}|z_{1j}(x)-z_{0j}(x)|=B_j^{\rm raw}.
\tag{7}
\]

**证明。** 由 (2)，分子差的上界 \(SB_j^{\rm raw}\) 给出上界。取
\(\sigma=\operatorname{sgn}(\Delta b_j)\)，当 \(\Delta b_j=0\) 时取 1，并取
\(x_i=8S\sigma\operatorname{sgn}(\Delta w_{ji})\)，零差坐标任选端点。在任一这样的顶点，两个 head 的分子分别都是 S 的倍数，故

\[
z_{1j}-z_{0j}=\Delta b_j+8\sigma\sum_i|\Delta w_{ji}|
=\sigma B_j^{\rm raw}.
\]

上界取到。证毕。各行取得极值的顶点可以不同，仍有
\(\max_x\max_j|z_{1j}-z_{0j}|=\max_jB_j^{\rm raw}\)。

若两 head 都满足 (5)，(7) 是实际成功输出在整个接口盒上的精确最大差；否则只能把它称作**数值表达式的代数最大差**。在“双方恰好都返回成功”的较小子域或实际 encoder 可达子域上，Braw 仍为上界，但不能宣称最大值必可取到。

当前参数范围给出
\(B_j^{\rm raw}\le(16+128n)S<2^{44}\)。
实现可用 checked i128 算术并明确转换到返回类型。若两个 head 全域成功，action/value 最大差自然不超过 \(16S\)，uncertainty 自然不超过 \(8S\)，无需用人为 cap 掩盖全域条件失败。

有额外有效分量界 \(|x_i|\le F_i\) 时，可用
\(\lceil(S|\Delta b|+\sum_iF_i|\Delta w_i|)/S\rceil\)。
它一般只是上界；(7) 的精确性利用了完整 \(\pm8S\) 顶点。

## 5. 身份、generation 与离散输出边界

描述性比较接口应保留双方 cell_id、encoder_digest、input_width、action_width、head_digest 和各自 generation。共同 feature、同行语义的基础接口应拒绝 cell/encoder/宽度不相容的配对；若要允许异构比较，必须显式给出对应，不能暗自把相同下标当作相同环境行动。

**比较两代 head 不要求 generation 相等。** 数学式使用相同数值 x，但真正调用分别需要与各 head 匹配的合法 batch。不能重标旧 batch 或绕过 generation gate。相同 encoder_digest 本身不证明不同请求、状态或代际产生相同 feature；共同数值 x 是明示前提。此处也没有要求整个 population 共享一个全局 generation。

uncertainty 数值差不自动保证 abstain 相同。实际比较为 \(u>\tau\)。令
\(g_0=u_0-\tau_0,\ D=B_u^{\rm raw}+|\tau_1-\tau_0|\)，则 \(|g_1-g_0|\le D\)。利用整数与严格大于：

\[
g_0\ge D+1\Rightarrow\text{两者均 abstain},\qquad
g_0\le-D\Rightarrow\text{两者均不 abstain}.
\tag{8}
\]

单 head 在全盒恒不 abstain 当且仅当 \(U_u\le\tau\)，恒 abstain 当且仅当 \(L_u>\tau\)。没有间隔时不得宣布布尔不变。例如 \(u=1\) 不变，阈值从 1 降到 0，uncertainty 差为零，但 abstain 从 false 变 true。

此 CellHead 返回 logits，并不在该函数中执行环境动作。若下游按固定行动语义 argmax，父代赢家 a 满足
\(z_{0a}-z_{0j}>B_a^{\rm raw}+B_j^{\rm raw}\) 对所有 \(j\ne a\)，才可据此保证该输入的赢家保持。action_digest 的预映像还包含 head/generation/input 等身份；零数值差不蕴含 digest 相等。

## 6. 与 paired-risk 完整继续值的条件性连接

head readout 的名字不能证明它是真实完整继续值。一个明确的充分合同是：对每个被评价行动及全部真实后继支持中的 y，双方都能成功消费、具有共同数值 feature \(x(y)\)，而真正进入 paired-risk functional 的函数满足

\[
f_k(y)=a(y)+c(y)z_{k,v}(x(y))/S+r_k(y),
\quad |c(y)|\le C_c,\quad
\sup_y|r_1(y)-r_0(y)|\le\varepsilon_r,
\]

其中 a、c 双方共同且语义固定。此时

\[
\sup_y|f_1(y)-f_0(y)|
\le C_cB_v^{\rm raw}/S+\varepsilon_r=:\delta.
\tag{9}
\]

还须独立满足原方法的 \(f_k\in[-M,0]\)、完整继续值语义、共同动作与真实后继对应、共同采样分布、候选冻结、冻结后的独立新数据及全局尝试预算。不能任意缩放 surrogate readout 获得较小 δ，却沿用原先不同尺度或含义的目标。

若 encoder 更新，则需全支持整数耦合
\(|x_{1i}-x_{0i}|\le e_i\)。恒等式

\[
N_{1j}(x_1)-N_{0j}(x_0)
=S\Delta b_j+\sum_i\Delta w_{ji}x_{0i}
+\sum_iw_{1ji}(x_{1i}-x_{0i})
\]

给出 readout **实数**差上界

\[
\frac1S\left\lceil
\frac{S|\Delta b_j|+8S\sum_i|\Delta w_{ji}|
+\sum_i|w_{1ji}|e_i}{S}
\right\rceil .
\tag{10}
\]

交换 0、1 的另一分解也有效，可取较小值。有限 trace 的经验最大差并不自动证明这些全支持 e。

两个纸面反例：

- 参数完全不变、value 权重 S、bias 0，合法 feature 从 \(-S\) 到 \(+S\)，value 实数差为 2。参数差零不能覆盖 encoder 漂移。
- 两个 value 行均恒零，但 action logits 从 raw \((1,0)\) 变成 \((0,1)\)。若真正下游政策的两个行动带来继续收益 0 与 \(-M\)，完整继续值可相差 M，尽管 value readout 差为零。环境合同不能由 head 命名代替。

确定性全盒推导出的 δ 本身无需额外抽样失败预算；若 feature 支持、e、remainder 或语义对应来自概率性估计，其失败事件必须纳入既有全局预算，不能另开更宽松的选择后协议。本文没有证明正向改善，也不改变未知成本不得准入的原则。

## 7. 最小工程返回内容

可返回配对身份、双方逐行精确 L/U、逐行完整盒输出域判定、整个 head 全域可用性的合取、每行精确代数差 Braw、尺度 S、两 threshold 及其明确有限 abstain 结论。全域可用性 false 时保留触发行与条件；不能把代数表达式的差界伪装成实际全域成功输出。

这是纯只读数值验证结果，不发布、注册、选中或采用 candidate，不授权下一代 batch，不自行把 value 行认定为完整继续值。后续实现测试与真实执行必须另有回执，不把本文纸面推导登记成已跑实验。
