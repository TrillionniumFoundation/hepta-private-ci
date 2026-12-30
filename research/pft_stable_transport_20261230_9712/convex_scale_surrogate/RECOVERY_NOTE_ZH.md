# 一维凸 surrogate：离线后的公开恢复说明

## 身份

本文件是新整理的证明说明，不是原文的原字节恢复。核心源码 convex_scale_surrogate.py 已从此前成功工具输入机械恢复，5997 字节，SHA256 精确匹配
ce0b8686298938284aed50381e30777670903237fc3e7ad7e9df128126e36a92。
没有重跑原来的 13 项 Python 控制，也没有执行真实候选优化。原文、原测试、原结果的冻结哈希保存在配套恢复索引中；本文件不能代替那些原文件的字节核验。

## 1. 抽象目标与凸性

固定有理系数，令

\[
 B(u)^2=q_2u^2+q_1u+q_0+\sum_j\omega_j\kappa_j(u)^2,\qquad
 \kappa_j(u)=\max(0,\max_k\{a_{jk}+b_{jk}u\}),
\]
\[
 F(u)=B(u)^2+c(1/u-1)^2,\qquad 0<u\le1.
\]

源码要求 \(q_0,q_2\ge0\)、\(q_1^2\le4q_0q_2\)、\(\omega_j\ge0\)、\(c>0\)。
因此二次项是全实轴非负的凸函数；每个 \(\kappa_j\) 非负且凸，平方后仍凸。
头部项二阶导数为 \(2c(3-2u)/u^4\ge2c\)，所以 \(F\) 严格凸，并且当 \(u\downarrow0\) 时趋于正无穷。故在 \((0,1]\) 存在唯一最小点。

包含零分支是必要的。若仿射最大值允许为负，它的平方一般不再凸；不能删除零分支再沿用证明。源码接受明确的整数、有理字符串或 Fraction，并拒绝隐式 float；这避免把未经声明的二进制近似混入有理目标，但不会自动证明输入系数对应真实物理问题。

## 2. 非光滑点的左右导数与固定步数求解

在给定 \(u\)，令活跃仿射分支的最小、最大斜率分别为 \(b_j^-,b_j^+\)。
则

\[
 F'_\pm(u)=2q_2u+q_1+
 2\sum_j\omega_j\kappa_j(u)b_j^\pm+
 \frac{2c(u-1)}{u^3}.
\]

若 \(F'_-(1)\le0\)，唯一最小点为右端点 1。否则，从区间 \([0,1]\) 开始精确有理二分：若右导数小于零，把中点变成左端；若左导数大于零，把中点变成右端；若零位于次梯度区间，则已精确找到最小点。

源码使用预先给定的整数步数，不按实际结果追加迭代。若固定步数结束时尚未隔离出严格正的左端点，会明确失败，不用 \(u=0\) 计算奇异头部项。

设最终 \(0<\ell<h\le1\)，取 \(g_\ell=F'_+(\ell)<0\) 与 \(g_h=F'_-(h)>0\)。
两条支撑线

\[
 L_\ell(u)=F(\ell)+g_\ell(u-\ell),\qquad
 L_h(u)=F(h)+g_h(u-h)
\]

都是 \(F\) 的全域下界。其交点 \(u_\times\) 位于 \([\ell,h]\) 内：这由凸函数分别在两端的支撑不等式直接推出。
因左线斜率负、右线斜率正，两线最大值在交点处最小。因此

\[
 \max(0,L_\ell(u_\times))
 \le\min_{0<u\le1}F(u)\le F(h).
\]

源码选择 \(h\) 作为可行候选，返回这个精确上下界和差值；同时验证

\[
 0\le F(h)-\mathrm{lower}\le g_h(h-\ell).
\]

这里没有假定 kink 处二阶可导，也没有用未经证明的平滑 Taylor 误差冒充全局 gap。

## 3. 已知有限算子下的物理映射

设 \(H\in\mathbb R^{n\times d}\) 满行秩，\(K=H^\dagger\)；\(S\) 是穷尽、不相交、非空组的指示矩阵，因此 \(S\mathbf1=\mathbf1\)。定义

\[
 Qx=x-S(KS)^\dagger Kx,\qquad
 x(u)=u(t-c)-Z_0w,\qquad
 Y_0(u)=Z_0+\frac{Qx(u)w^\top}{\|w\|_2^2},
\]
\[
 \kappa_j(u)=\max(0,\tau-\min_iY_{0,ij}(u)),\qquad
 Y(u)=Y_0(u)+\mathbf1\kappa(u)^\top.
\]

这里 \(w\ne0,\tau>0\)，所有数组与所选 head/backbone 作用域已知。
因 \(KQx\perp KS\) 且 \(\mathbf1\in\operatorname{range}(S)\)，有精确分解

\[
 \|K(Y-Z_0)\|_F^2
 =\frac{\|a_0+u a_1\|_2^2}{\|w\|_2^2}
  +\|K\mathbf1\|_2^2\sum_j\kappa_j(u)^2,
\]
\[
 a_0=-KQ(Z_0w),\qquad a_1=KQ(t-c).
\]

将此式除以预先固定的 body 参考尺度平方 \(b_*^2>0\)，再加上 selected-head 更新 \((1/u-1)w\) 的归一化能量，恰得到第 1 节的结构。\(S\) 仅满列秩不够，不能遗漏 \(\mathbf1\in\operatorname{range}(S)\)。浮点投影残差、特征误差、因子恢复与最终字段存储也必须另行计入；源码刻意返回 physical_mapping_verified_by_this_function=false。

## 4. 正支 GELU 逆构造的同族能量差

令 \(G(z)=z\Phi(z)\)，\(\psi\) 是其非负支逆函数。对 \(y\ge\tau>0\)，设 \(z=\psi(y)\)。因为 \(G(z)\le z\)，故 \(z\ge y\)，并且

\[
 0\le\psi(y)-y=z(1-\Phi(z))
 \le\varphi(z)\le\varphi(y)\le\varphi(\tau).
\]

因此 \(\|K(\psi(Y)-Y)\|_F\le\|K\|_2\sqrt{nm}\varphi(\tau)\)。
用 body 参考尺度 \(b_*>0\) 归一化后，记这个统一误差上界为 \(\varepsilon\)。

在同一个固定 selected-row/floor/gauge 构造族中，令 \(E_{\rm inv}(u)\) 为实际逆激活字段 \(K(\psi(Y)-Z_0)\) 与相同 head 缩放的理想实数能量。若 surrogate 的归一化 body 范数在所有 \(u\in(0,1]\) 上不超过 \(L\)，则

\[
 |E_{\rm inv}(u)-F(u)|\le\Delta:=2L\varepsilon+\varepsilon^2.
\]

这是平方范数展开与三角不等式的直接结果。由于 body 的平方范数是凸函数，取

\[
 L^2\ge\max\{B(0)^2,B(1)^2\}
\]

即可；这里只在端点 0 评价有限的 body 项，不评价奇异 head 项。

若源码返回候选 \(\widehat u\) 及 surrogate gap 上界 \(\eta\)，则

\[
 E_{\rm inv}(\widehat u)-\inf_{0<u\le1}E_{\rm inv}(u)
 \le\eta+2\Delta.
\]

证明是依次比较
\(E_{\rm inv}(\widehat u)\le F(\widehat u)+\Delta\le\inf F+\eta+\Delta\)
与 \(F(u)\le E_{\rm inv}(u)+\Delta\)，再对 \(u\) 取下确界。
这只控制同一构造族，不是对任意多行编辑、任意 gauge 或未知全参数场的最优性保证。病态 \(K\) 会放大 \(\varepsilon\)，所以这个界可能宽松，必须保留其实际数值。

## 5. 接口、边界与未完成项

恢复源码提供 prepare_problem、body_value、value_and_slopes、
minimize_surrogate 和 real_energy_gap_bound。默认固定二分步数为 128；
精确找到 kink 或边界时可提前终止；固定步数不能隔离有效区间时明确失败。
它只使用 Python 标准库 Fraction，不导入模型、数值矩阵库或数据文件。

正权重、非负 hinge、\(c>0\)、\(0<u\le1\) 都是当前接口契约。带额外概率门的闭区间 \([u_{\min},1]\) 需要新增显式边界接口，不能假称原函数已经实现。零 head、无 head 惩罚、一般不定二次项、未知表示、native 舍入和未见质量也不在这个求解器的证明范围内。

原 Python 13 项控制是在环境离线前执行且已报告的历史证据；其结果没有在本次重新计算。新 rank-2 草稿另有独立 Cloud V8 控制，二者必须分开计数。

