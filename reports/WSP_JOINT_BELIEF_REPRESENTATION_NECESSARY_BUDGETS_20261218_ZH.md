# 联合 Belief 与状态表示编辑的必要预算界

**状态：纯数学草案。尚未代入私有状态、权重或见证；没有运行模型、求解器、Actor 或 DP。** 本文保留 Q–表示与 Belief–表示交叉项，给出可用于排除过小编辑预算的必要条件，不构造候选，也不声称 NDU 收益。

## 1. 结构与参照点

把第一层偏置并入固定输入 $\bar x_i$ 的最后一维，设

$$
h_i(U)=\tanh(W_0\bar x_i+U\bar x_i),\qquad
\bar h_i(U)=[h_i(U);1].
$$

$U$ 是包含偏置的第一层变化，$B_0+V$ 是包含偏置的 Belief 参数，$q$ 是 continuation 头参数。只考虑可写成下式的固定比较行：

$$
g_i(q,V,U)
=v_i(q)^\top h_i(U)+\beta_i(q)
+c_i\Phi((B_0+V)^\top\bar h_i(U))-m_i.
$$

$v_i,\beta_i$ 对 $q$ 仿射，$c_i,m_i$ 固定。$\Phi(z)=\tanh(z/2)$，或对其输入加固定区间 clip；两者在实数算术中都为 $1/2$-Lipschitz。若实际控制器有额外 Q×Belief 乘积等结构，必须重推。

固定输入假设必须成立。若改权重会改变递归状态输入、过滤器、归一化、Reset 转移或 mask，不能把这里的 $\bar x_i$ 继续当作固定量。

记 $h_i^0=h_i(0)$。第一层与 Belief 的参照点为 $W_0,B_0$，Q 的预算中心记为 $r$；$r$ 不必是旧 Actor 的 Q。只有参照点就是父模型时，预算距离才是父模型的编辑距离。

## 2. 见证排除的集合

假设目标数学合同是全部 $g_i\geq0$。令 $A_0$ 为 $U=V=0$ 时关于 $q$ 的系数矩阵，包含 Q 偏置列。若固定非负乘子 $\lambda$ 满足

$$
\lambda^\top A_0=0,\qquad
\sum_i\lambda_i g_i(r,0,0)=-G,\qquad G>0,
$$

则对所有 $q$ 都有 $\sum_i\lambda_i g_i(q,0,0)=-G$。因此固定表示与 Belief 时，这个固定合同在理想实数模型中不能仅靠 Q 实现，不依赖 Q 半径。

**正 margin 与原始动作域必须区分。** 若 $g_i$ 是原始分数差减 $m_i$，原 first-argmax 条件是 $g_i>-m_i$ 或 $g_i\geq-m_i$；只有 $m_i=0$ 才能直接写为 $g_i>0/\geq0$。同一乘子从正 margin 系统转回原动作弱必要域时，缺口为

$$
G_0=G_{\rm margin}-\sum_i\lambda_i m_i.
$$

只有 $G_0>0$ 才能沿用后面的正缺口界。$G_0\leq0$ 表示该见证不提供这种排除，不表示原动作域已可行。严格比较可先放松为弱比较，得到必要条件；本文不使用“零缺口且严格行乘子为正”的额外分支。下文的 $G$ 始终指适用于当前合同的正缺口。

## 3. 联合修改时的必要不等式

设 $\|U\|_F\leq\eta_U$、$\|V\|_2\leq\eta_B$、$\|q-r\|_2\leq\rho$。实数 $\tanh$ 的 1-Lipschitz 性给出

$$
\|\Delta h_i\|_2\leq\eta_U\|\bar x_i\|_2.
$$

令 $T_i$ 为 $q\mapsto v_i(q)$ 的线性部分，$\kappa_i=\|T_i\|_{2\to2}$，则

$$
\|v_i(q)\|_2\leq\|v_i(r)\|_2+\kappa_i\rho.
$$

对不重叠的普通 action head 参数块，单行选取的 $\kappa_i=1$，两个不同行之差为 $\sqrt2$。一般情形必须使用真实 $T_i$。

去掉 Belief 偏置后的隐藏层权重记为 $B_{0,H},V_H$。Belief 输入变化**恰为**

$$
\Delta z_i=V^\top\bar h_i^0+(B_{0,H}+V_H)^\top\Delta h_i,
$$

所以

$$
|\Delta z_i|
\leq \eta_B\|\bar h_i^0\|_2+
(\|B_{0,H}\|_2+\eta_B)\eta_U\|\bar x_i\|_2.
$$

其中的 $\eta_U\eta_B$ 不能删除；偏置也不能从 $\bar h_i^0$ 或 $\bar x_i$ 中漏掉。

对同一 $q$ 的新旧分数差使用 Cauchy–Schwarz、$\Phi$ 的 Lipschitz 界，再以非负 $\lambda$ 求和，得到

$$
\sum_i\lambda_i[g_i(q,V,U)-g_i(q,0,0)]
\leq C_U(\rho)\eta_U+C_B\eta_B+C_\times\eta_U\eta_B,
$$

其中

$$
C_U(\rho)=\sum_i\lambda_i\|\bar x_i\|_2
\left[\|v_i(r)\|_2+\kappa_i\rho+
\frac{|c_i|}{2}\|B_{0,H}\|_2\right],
$$

$$
C_B=\frac12\sum_i\lambda_i|c_i|\|\bar h_i^0\|_2,\qquad
C_\times=\frac12\sum_i\lambda_i|c_i|\|\bar x_i\|_2.
$$

若新参数满足所有目标行，加权总分必须由 $-G$ 增加到至少 0。因此

$$
\boxed{G\leq C_U(\rho)\eta_U+C_B\eta_B+C_\times\eta_U\eta_B.}
$$

这是全局 Lipschitz 必要界，允许 clip 触发，不依赖局部 Taylor 展开。

## 4. 从必要不等式得到预算排除

右侧小于 $G$ 时，整个预算矩形均被排除，不是某个 optimizer 收敛失败。

固定 Belief 且 $C_U(\rho)>0$ 时，必须 $\eta_U\geq G/C_U(\rho)$。固定表示且 $C_B>0$ 时，必须 $\eta_B\geq G/C_B$。给定 $\eta_B$，若 $G>C_B\eta_B$ 且分母为正，则

$$
\eta_U\geq\frac{G-C_B\eta_B}{C_U(\rho)+C_\times\eta_B}.
$$

系数为 0 时应回到原不等式，不能机械除法。

若 Q 半径 $\rho$ 已固定，而 $\eta_U^2+\eta_B^2\leq R^2$，设

$$
L=\sqrt{C_U(\rho)^2+C_B^2},\qquad M=C_\times/2.
$$

由线性项的 Cauchy–Schwarz 和 $\eta_U\eta_B\leq R^2/2$，必要条件为 $G\leq LR+MR^2$。当分母非零时，

$$
\boxed{R\geq\frac{2G}{L+\sqrt{L^2+4MG}}.}
$$

这是保守的必要下界；各上界未必在同一个网络编辑中同时取等，不是精确最小编辑。

## 5. 把 Q 也纳入联合半径

写 $C_U(\rho)=C_0+K\rho$，其中

$$
K=\sum_i\lambda_i\kappa_i\|\bar x_i\|_2.
$$

若 $\eta_Q^2+\eta_U^2+\eta_B^2\leq R^2$，取 $\rho=\eta_Q$，则

$$
G\leq C_0\eta_U+C_B\eta_B+
K\eta_Q\eta_U+C_\times\eta_B\eta_U.
$$

二次项对应三维对称矩阵，其最大特征值是
$\frac12\sqrt{K^2+C_\times^2}$。故

$$
G\leq L_*R+M_*R^2,\qquad
L_*=\sqrt{C_0^2+C_B^2},\quad
M_*=\frac12\sqrt{K^2+C_\times^2}.
$$

这比把两个乘积分别放大到 $R^2/2$ 后直接相加更紧。同一正根公式给出联合必要半径。Q–表示和 Belief–表示两类交叉项均已保留。

对预先固定的正权重代价
$\alpha_Q\eta_Q^2+\alpha_U\eta_U^2+\alpha_B\eta_B^2\leq R^2$，先缩放各半径。线性系数变为 $C_0/\sqrt{\alpha_U}$、$C_B/\sqrt{\alpha_B}$，交叉系数变为
$K/\sqrt{\alpha_Q\alpha_U}$、
$C_\times/\sqrt{\alpha_B\alpha_U}$，再使用同一公式。不能在看见结果后改变代价单位来制造“小编辑”。

若 $G>0,L=0,M>0$，界退化为 $\sqrt{G/M}$；若 $G>0,L>0,M=0$，为 $G/L$；若 $L=M=0$，该结构内无有限预算可消除正缺口。

## 6. 残差见证与真实浮点模型

若 $n=A_0^\top\lambda\ne0$，在 $r$ 处定义缺口 $G_r$，则

$$
\sum_i\lambda_i g_i(q,0,0)
=-G_r+n^\top(q-r)\leq-G_r+\rho\|n\|_2.
$$

固定 $\rho$ 时，若 $G_r-\rho\|n\|_2>0$，可把它作为较小的有效缺口。不能把很小的浮点残差直接写成零。若 $\rho$ 本身也是待求预算，残差项必须随之保留，不能固定后外推。

保存的 F64 hidden words 不自动等于实数 $\tanh(W_0\bar x)$；对保存矩阵成立的精确零残差，不自动对理想实数矩阵成立。必须核对矩阵绑定，或提供统一误差界：

这里的误差是同一固定 $\lambda$ 加权总分 $F=\sum_i\lambda_i g_i$ 的非负、单侧、全预算统一上界：

$
F_{\rm ideal}(q,0,0)-F_{\rm saved}(q,0,0)\leq E_0(\rho),
$

$
F_{\rm deploy}(q,V,U)-F_{\rm ideal}(q,V,U)
\leq E_1(\rho,\eta_U,\eta_B).
$

逐行误差必须先以 $\lambda$ 加权汇总，不能把单行误差或平均误差当成这里的总分误差。

- $E_0(\rho)$ 覆盖保存基线与理想基线在整个允许 Q 域上的差异；
- $E_1(\rho,\eta_U,\eta_B)$ 覆盖理想新模型与实际部署模型在整个编辑域上的差异。

此时最多得到

$$
G_{\rm saved}\leq E_0(\rho)+E_1(\rho,\eta_U,\eta_B)
+C_U(\rho)\eta_U+C_B\eta_B+C_\times\eta_U\eta_B.
$$

上式明确要求保存基线的 $A_{\rm saved}^\top\lambda=0$。若 $n_{\rm saved}=A_{\rm saved}^\top\lambda$ 非零、$G_{\rm saved}$ 在 $r$ 处定义，则右侧还要加 $\rho\|n_{\rm saved}\|_2$；如果已经从有效缺口中扣除这一项，则不重复计入。

这里的误差是预算函数。只有先给出覆盖目标范围的统一上界，才能继续使用闭式正根；不能把某个固定半径上的误差冻结后向更大预算外推。

父模型单点误差不能覆盖整个编辑域。量化后的真实 F32 参数必须重新计算预算，不能沿用连续提案的范数。点积、tanh、sigmoid/exp、clip 边界和 first-argmax tie 的机器语义须另行处理。本稿不赋予这些误差任何数值。

## 7. 与可达策略和 NDU 的关系

本界只针对固定输入、固定比较行和固定结构。它不能排除其他 safe-action cell；若上游改路后某状态不再可达，原行可能不再需要，切割必须带 reach/保护守卫。

合适顺序是：固定目标 cell 和误差合同，核对正缺口；先筛掉过小预算；再对剩余参数族构造候选；最后验证真实 Actor 的全部动作与有限图价值门。通过必要界不等于可行，通过分数约束也不等于 NDU 改善。

正比例缩放 $\lambda$ 会同比缩放 $G,C,L,M,E$，最终半径界应保持不变。一致地对 hidden 做 signed permutation，并同步变换 Q、Belief 与参照点，也保持这些欧氏/Frobenius 界不变。因此这里没有提供神经元编号的唯一“电路解释”。

若部署参数以 BA 等适配器因子存储，必须说明这里的参数是否为实际有效矩阵增量。因子范数、因子 gauge 和 unmerged 执行次序不会自动满足本范数与浮点误差合同。

本稿没有给出新的 Hepta 半径数值，没有选择新候选，也没有消耗模型、优化或 DP 预算。
