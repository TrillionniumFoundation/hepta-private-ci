# 数值界推导

## 一、参考问题与包围算术

同级 dyadic_kernel 的 verify.py 先静态核验作业与输入摘要。audit.load 复算 33×8 个边界、时钟、分组、全部数据摘要，核对四个方法各八种布局。rollout.py 另外复核记录的精确归并、原始 Gram、右端与求解摘要。frontend.py 解出相同冻结输入中的参数与配置，逐项还原二进制 FP64。全输入参考使用这些值作为精确实数常量，时间为整数微秒除以一百万。目标保持原始二进制值。模型采用原始 legacy step 的单次写入和仅初始活跃质量的首次命中语义。

以 $S=2^{256}$ 作为定点分母。端点用任意精度整数表示。加减直接计算，乘法对四个端点积的最小值下取整、最大值上取整，倒数先排除跨零区间。每个浮点输入在格上必须恰为一点，无法精确表示时中止。报告实数上下界时比较二进制有理数，必要时向外移动一格。矩阵求逆用区间 Gauss–Jordan，每个主元的下端必须为正。归一化后主元恒为 1，消去列恒为 0。其余元素保持区间运算，最后检验逆乘积包围单位阵。

对实数或矩阵 $B$，令 $\rho$ 包围 $|B|$ 或 $\|B\|_\infty$，且 $\rho<m+2$。余项首项之后相邻项的范数上界之比至多 $\rho/(m+2)$。因此

$$
\left\|\exp(B)-\sum_{k=0}^m B^k/k!\right\|_\infty
\le \frac{\rho^{m+1}}{(m+1)!}\frac{1}{1-\rho/(m+2)} .
$$

矩阵取 $m=44$，每个矩阵核对 $\rho<2.1$。记录矩阵用公共整数分母精确计算有限项，完整前端所得的区间矩阵用区间 Horner。标量 tanh 使用精确仿射值，直接对 $2z$ 作 96 阶整数 Horner，检查 $|2z|\le5$，再以带余项的 $E=\exp(2z)$ 求 $(E-1)/(E+1)$。这些界相对于固定离散模型，不估算连续物理过程的逼近误差。

## 二、从输入到整条轨迹

初始活跃概率是四个格中心对 reset_margin 的线性帽权归一化，标记通道为零。边界按给定轨迹变化。旧格与移位新格按交长除以格宽 $h=1/2$ 重映射，低于下界的部分送入第一等待相位，高于上界的部分进入吸收账户。相位和吸收账户保持。逐行验证重映射矩阵 $P$ 非负且行和为 1。

冻结仿射层给出驱动 $a$ 和两维写入值 $z$。漂移为 $d=b+s\tanh(a)$，向左、右的上风速率分别为 $\max(-d,0)/h$、$\max(d,0)/h$，二者均加扩散率 $\sigma^2/(2h^2)$，两侧终点的外流率各再加一次扩散率。矩阵 $B$ 有四格和两个吸收账户。七维生成器 $G$ 将下界流入两级等待链，以 $2/\text{refractory}$ 的速率推进并按初始分布释放。下界流率列为 $e$，前四格指示列为 $u$。

重映射后的概率不变。活跃格中每个标记质量按 $(1-f)m+f\tanh(z)p$ 更新，$f$ 为写入分数，其他格不更新。令 $W$ 为写入后的三行质量，输运和积分为

$$
[Y,\Delta]=W\exp\left(\Delta t
\begin{bmatrix}G&e&u\\0&0&0\end{bmatrix}\right)_{1:7,\cdot}.
$$

事件与标记特征等于边界下穿量加第一积分列。风险等于概率下穿量加剩余活跃概率与 $\exp(\Delta t B)$ 下界列的点积。距离由末态活跃概率与归一化中心点积，occupation 由概率第二积分除以时长，call 由末态概率与 $(\text{discount}\,I-G)^{-1}r$ 点积。$r$ 为原始活跃奖励减去事件成本。条件参考固定记录的增广矩阵和空间矩阵、writer 预激活，按二进制时长反推 $G,e$，单独报告两种参考之差。

固定输入与控制后，密度更新 $\Phi_i$ 和七特征映射 $\Psi_i$ 都对上一时刻完整密度线性。令 $\widehat x_i,\widehat f_i$ 为记录，$x_i,f_i$ 为实数参考。局部缺陷与总误差半径按分量定义为

$$
d_i=|\widehat x_i-\Phi_i(\widehat x_{i-1})|,\qquad
c_i=|\widehat f_i-\Psi_i(\widehat x_{i-1})|,
$$
$$
r_i=d_i+\Phi_i^+(r_{i-1}),\qquad R_i=c_i+\Psi_i^+(r_{i-1}).
$$

上标 $+$ 表示沿算术图将有符号系数换成绝对值。其余系数非负。由三角不等式逐步归纳，$|\widehat x_i-x_i|\le r_i$ 且 $|\widehat f_i-f_i|\le R_i$。每条轨迹从精确初态、零半径开始，首步缺陷吸收可能的初态舍入。特征本身不反馈到下一步。每个局部缺陷考虑当前步从原始输入到输出的全部数值影响。此为依赖记录的事后界。

## 三、固定记录的岭后验界

令 $Z$ 为全样本参考特征加常数列，$X$ 为前 $n$ 行，$n\in\{200,264\}$。目标 $y$ 固定。惩罚 $\Lambda=\mathrm{diag}(\lambda,\ldots,\lambda,0)$，即 SUM 损失，偏置不惩罚。记

$$
H=X^\top X+\Lambda,\quad A=H^{-1},\quad
w=AX^\top y,\quad J=ZA,\quad p=Zw.
$$

当 $\lambda>0$ 时，$v^\top Hv=\|Xv\|^2+\lambda\|v_{1:7}\|^2$ 仅对零向量为零，常数列保证截距可辨。λ=0 的事后压力点由区间消元正主元逐个核验。报告的条件数为 $\|H\|_\infty\|A\|_\infty$。

用帽号表示记录，$\widehat G,\widehat c$ 为记录的 Gram 和右端。定义

$$
s=(\widehat G+\Lambda)\widehat w-\widehat c,\quad
U=\widehat G-\widehat X^\top\widehat X,\quad
v=\widehat c-\widehat X^\top y,\quad
d=\widehat p-\widehat Z\widehat w .
$$

记 $E=Z-\widehat Z$、$E_n=X-\widehat X$。将第二节的特征半径按行堆叠并增加零截距列得到 $R$，训练部分 $R_n$。常规界先算

$$
G_b=|U|+|\widehat X|^\top R_n+R_n^\top|\widehat X|+R_n^\top R_n,
\qquad C_b=|v|+R_n^\top|y|.
$$

由 $H(\widehat w-w)=s+(X^\top X-\widehat G)\widehat w+\widehat c-X^\top y$，得到

$$
|\widehat w-w|\le Q=|A|(|s|+G_b|\widehat w|+C_b),\qquad
|\widehat p-p|\le |d|+R|\widehat w|+(|\widehat Z|+R)Q.
$$

改进界保留共同设计矩阵的符号。令 $b=s-U\widehat w+v$，$q=X\widehat w-y$。直接展开可得

$$
H(\widehat w-w)= b+X^\top E_n\widehat w+E_n^\top q-E_n^\top E_n\widehat w.
$$

令 $L=[I_n,0]^\top$ 将训练行嵌入全体行，$D=I-LL^\top$，$\alpha=R|\widehat w|$，$\beta=R_n^\top |q|$，$\gamma=R_n^\top \alpha_{1:n}$。于是

$$
|\widehat w-w|\le |Ab|+|AX^\top|\alpha_{1:n}+|A|(\beta+\gamma),
$$
$$
|\widehat p-p|\le |d+Jb|+|JX^\top-L|\alpha_{1:n}
+D\alpha+|J|(\beta+\gamma).
$$

这里 $-E\widehat w$ 的训练部分与 $JX^\top E_n\widehat w$ 合并，剩余行用 $D\alpha$ 控制。即使条件数较大，先收缩带符号乘积也可显著缩紧界。两种后验界用 $1+|\widehat a|$ 下界缩放分母，将 $R$ 形式替换为 $tR$ 后按非负次数分解。SUMMARY 的后验倍率固定已观测参数和舍入，仅用于分析这一份记录。

## 四、允许任意符号扰动的邻域

现在假设另一份结果满足逐分量预算。其设计偏差 $F=\widehat Z-Z$ 满足 $|F|\le tR$，前 $n$ 行为 $F_n$。密度误差不超过 $t r$。第三节定义的 $U,v,s,d$ 分别不超过 $tU_b,tv_b,ts_b,td_b$ 的绝对值预算。这些预算用原运行的相应误差向上包围，两种预测取逐项较大者。新结果的权重不再固定。

令 $\delta=\widehat w-w$，$\Delta G=X^\top F_n+F_n^\top X+F_n^\top F_n+U$。精确恒等式为

$$
\delta=A[v+s-Uw-X^\top F_nw-F_n^\top(Xw-y)-F_n^\top F_nw]-A\Delta G\delta.
$$

设 $G_1=U_b+|X|^\top R_n+R_n^\top |X|$，$G_2=R_n^\top R_n$，$M(t)=|A|(tG_1+t^2G_2)$，$e=R|w|$，$B=v_b+s_b+U_b|w|+R_n^\top|Xw-y|$。由此

$$
|\delta|\le Q(t)+M(t)|\delta|,\qquad
Q(t)=t(|A|B+|AX^\top|e_{1:n})+t^2|A|R_n^\top e_{1:n}.
$$

若 $\rho(t)=t\||A|G_1\|_\infty+t^2\||A|G_2\|_\infty<1$，则

$$
\|\delta\|_\infty\le
\frac{t\|Q_1\|_\infty+t^2\|Q_2\|_\infty}{1-\rho(t)}=:u(t).
$$

其中 $Q_1,Q_2$ 为 $Q(t)$ 的一、二次系数。对预测展开 $d+Fw+Z\delta+F\delta$，仍先收缩投影。令

$$
P(t)=t(d_b+|J|B+|JX^\top-L|e_{1:n}+De)
+t^2 |J|R_n^\top e_{1:n},
$$
$$
N(t)=tR+|J|(tG_1+t^2 G_2).
$$

最终逐分量半径为 $Q(t)+M(t)\mathbf 1u(t)$ 和 $P(t)+N(t)\mathbf 1u(t)$。Gram 与右端半径为 $tG_1+t^2G_2$ 和 $t(v_b+R_n^\top|y|)$。各项使用 $1+|a^*|$ 作为分母下界。uniform.py 分别对独立项、反馈项的同次系数取逐字段最大值，再代入有理数上界。非负系数保证在 $\rho(t)<1$ 上单调，按 $2^{-20}$ 网格用整数与有理数二分查找可证明的最大网格尺度。下一个格点无法由这一充分界担保，不能据此断言实际失败。

## 五、检查边界

所有直接判定使用缩放误差本身的双侧包围。上端不超过阈值则通过，下端超过阈值则失败，其余记为未决。JSON 中以可向外表示的 binary64 给出端点，阈值按精确十进制比较。crosscheck.py 使用 352 位小数、58 阶矩阵与 122 阶标量级数再算。1242 组报告区间全部相交，2391 个判定或标签一致，16 组邻域头部尺度一致。另有 16026 项有理运算、闭式逆与幂零矩阵检查。这些复核均在本地完成。
