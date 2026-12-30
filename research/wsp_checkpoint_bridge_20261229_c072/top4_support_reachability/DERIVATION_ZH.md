# top4 支持族：固定参考和可达性上界

本推导在本次执行前固定。它检查一个新的假设支持族，不更改生产 profile，不构造可上线 adapter。

## 参考权重与固定差分

用完整历史 parent 的已捕获 F32 effective 权重作为实数模型参考，记第一层为 (W_p)，线性 head 为 (w_p)。当前 child 第一层为 (W_c)。先仅按 (|w_{p,k}|) 从大到小选取四个行索引 (S)；相同数值按索引升序。该选择不读取标签、状态、错行或计算后的界。

令 (E=W_c-W_p)，(E_{\bar S}) 表示把 (S) 行置零、保留其他行的差分。新固定参考为

\[
M=W_p+E_{S^c}.
\]

新支持族定义为 (W=M+D)，其中 (D) 只在 (S) 上非零；head 为 (w_p+v)。这里始终保留完整 parent，且在新支持以外保留当前 child 差分。旧 profile 的非零行不会因改选索引而丢失。当前 child 对应 (D=E_S)、(v=w_c-w_p)，因此应属于新定义的支持族；源码显式核对这个身份和原预算。

因为 (E_{S^c}) 与 (D) 的非零行互不相交，

\[
\|W-W_p\|_F^2=\|E_{S^c}\|_F^2+\|D\|_F^2.
\]

因此必须扣除固定差分的费用，不能把新参考重新当作零成本 parent。

## 原预算的安全外包络

每层相对界仍为 0.005，全局相对界仍为 0.0025。ACT 固定为当前 child；记其相对原 parent 的绝对差分平方为 (A)，固定 (S) 外费用为 (F=\|E_{S^c}\|_F^2)。令

\[
G^2=0.0025^2\left(\|W_p\|_F^2+\|w_p\|_2^2+\|ACT_p\|_F^2\right).
\]

真实全局约束是

\[
F+\|D\|_F^2+\|v\|_2^2+A\le G^2.
\]

使用独立上界

\[
R_1^2=\min\{0.005^2\|W_p\|_F^2-F,\ G^2-A-F\},
\]

\[
R_3^2=\min\{0.005^2\|w_p\|_2^2,\ G^2-A-F\}.
\]

于是所有可行 (D,v) 都满足 $\|D\|_F\le R_1$、$\|v\|_2\le R_3$。这是耦合球的外矩形；不能把两个半径同时用满称为真实全局可行候选。把原 rank2 限制放宽为任意 (S) 支持的 Frobenius 扰动同样只是安全外包络。

## 选项对的有限扰动界

对固定输入行，令 (j) 为原 child 的错误 argmax，(y) 为该行原标签。两者的已捕获 post-LayerNorm 输入为 (x_j,x_y)。定义

\[
a_k=Mx_k+b,\qquad h_k=\operatorname{GELU}(a_k),\quad k\in\{j,y\}.
\]

使用 exact erf GELU 的全局安全常数 (L_1=1.13)、(L_2=0.8)，分别上界一阶导数绝对值和二阶导数绝对值。令

\[
C_\triangle=L_1(\|x_j\|+\|x_y\|),
\]

\[
C_{pair}=L_1\|x_j-x_y\|+L_2\max_{k\in S}|a_{j,k}-a_{y,k}|\min(\|x_j\|,\|x_y\|).
\]

设 (q_k=\operatorname{GELU}(a_k+Dx_k)-\operatorname{GELU}(a_k))，则

\[
\|q_j-q_y\|\le R_1\min(C_\triangle,C_{pair}).
\]

配对界的关键是 (g(a,t)=\operatorname{GELU}(a+t)-\operatorname{GELU}(a))。固定 (a) 改变 (t) 用 (L_1) 控制；固定 (t) 改变 (a) 时，

\[
|\partial_a g(a,t)|\le L_2|t|.
\]

分别交换 (j,y) 的分解顺序后取较小输入范数，就得到上式。这是有限扰动界，不是舍弃高阶项的 Jacobian 近似。

## 联合 head 和表示变化

参考的错误类减真类间隔为 (m=w_p^T(h_j-h_y))。扰动后的变化完整展开为三项：

\[
\Delta m=w_p^T(q_j-q_y)+v^T(h_j-h_y)+v^T(q_j-q_y).
\]

因为 (q_j-q_y) 只在 (S) 上非零，

\[
|\Delta m|\le (\|w_{p,S}\|+R_3)R_1\min(C_\triangle,C_{pair})+R_3\|h_j-h_y\|.
\]

源码同时报告不使用配对抵消细化的三角界。若 (m) 严格大于上界，该原错误类仍严格高于真类，足以排除真类成为 argmax。若不大于，只能说这个界未排除；不能由界的松弛推出存在可行修复。

## 数值与结论边界

计算使用捕获的 F32 effective 权重转为 F64，并在理想实数合并模型上使用 exact erf GELU 的解析界。源码记录原 parent、child 合并模型与 capture 的误差及 argmax 一致性；它不是新的 native Torch operator 验证，也没有给出全域 F32 舍入误差证明或区间算术证明。

所有 32 行均已在原训练与选择中出现。无候选、无参数写回、无训练、无 encoder、无 ACT 前向、无新增市场观察。这次支持族的结论不能扩大到全 encoder、其他支持、其他预算、ACT 控制或 NDU 收益。
