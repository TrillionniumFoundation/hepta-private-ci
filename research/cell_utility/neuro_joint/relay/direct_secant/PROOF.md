# 从初值和当前梯度得到的曲率信息

## 正则项与批次

设端 $i$ 在全部训练行中占 $n_i/n$，含截距的矩阵为 $A_i$，目标为 $t_i$，$G_i=A_i^\top A_i$。初始解使用 $\lambda_i=4n_i/n$，故 $\sum_i\lambda_i=4$。模型 $b_i$ 满足

$$(G_i+\lambda_i I)b_i=A_i^\top t_i.$$

每端收到同一个当前系数 $x$。[原求解器](../direct_line/solver.py)在完全相同的行上发送

$$g_i(x)=A_i^\top(A_ix-t_i).$$

这只是局部平方损失的半梯度。根端单独加入 $4x$，局部报文中没有正则项。因此在理想算术下

$$G_i(x-b_i)=g_i(x)+\lambda_i b_i.$$

只换一批训练行，这个等式就可能失效。漏掉正则修正也会破坏它。例取一行一列 $A=t=1$，$\lambda=1$，$x=1$。此时 $b=1/2$，$g(x)=0$，真实割线响应为 $1/2$，漏补算法将拒绝该方向。

## 可利用的秩一项

暂时省略端下标。设 $s=x-b$，$y=Gs$，$c=s^\top y>0$。对任意 $v$，

$$v^\top(G-yy^\top/c)v
=\lVert Av\rVert^2-\frac{((Av)^\top As)^2}{\lVert As\rVert^2}\ge 0.$$

故 $w=y/\sqrt c$ 给出 $ww^\top\preceq G$，且 $w_j^2\le G_{jj}$。这只刻画了一个方向。即使没有量化，以对角项替代剩余矩阵后一般也不会保持原割线等式。

实际接收的 $\hat b,\hat g,\hat d$ 来自原 8 位模型、梯度和非负 Gram 对角报文。对 $\hat s=x-\hat b$ 和 $\hat y=\hat g+\lambda\hat b$，计算 $\hat c=\hat s^\top\hat y$。若非正则设 $u=0$，否则将 $\hat y/\sqrt{\hat c}$ 的每个元素截到 $[-\sqrt{\hat d_j},\sqrt{\hat d_j}]$。这样

$$P=uu^\top+\operatorname{diag}(\hat d-u\odot u)\succeq 0,\qquad \operatorname{diag}(P)=\hat d.$$

$\hat c$ 很小时同样适用。该结论不要求接收端的估计满足 $uu^\top\preceq G$。后者在量化后没有保证。独立符号扰动对照只改变 $u$ 的符号，漏补对照用 $\hat g$ 替换 $\hat y$，两者均应用相同的裁剪与非正拒绝规则。

## 全局下界

令 $d_0$ 为当前根端本地的真实 Gram 对角，$D=d_0+\sum_{i=1}^7\hat d_i$。按[上一轮全维半权](../direct_roots/PROOF.md)，将根端有值列缩放到目标平方范数 $D_j$，缺列补入目标对角，得到半正定 $C$。原预条件矩阵为

$$B=4I+\tfrac12 C+\tfrac12\operatorname{diag}(D).$$

新矩阵为

$$B'=4I+\tfrac12 C+\tfrac12\operatorname{diag}(d_0)+\tfrac12\sum_{i=1}^7P_i.$$

故实数算术下 $\lambda_{\min}(B')\ge4$，且 $B'$ 与 $B$ 对角完全相同。实现只计算七行矩阵 $U$ 的 $U^\top U$，清零对角后乘 $1/2$ 加到 $B$。没有必要保留七个稠密 Gram 矩阵。每一步用 binary64 做 Cholesky，另离线检查最小特征值。不以连续方向的理论下降替代对实际压缩和舍入候选的逐端整数检查。

## 量化误差分解

设本地数值解为 $b_\star$，正规方程误差为 $r=(G+\lambda I)b_\star-A^\top t$，$\Delta b=\hat b-b_\star$。主算法的响应偏离恰好满足

$$\hat y-G\hat s=(\hat g-g)+(G+\lambda I)\Delta b+r.$$

第一项来自当前梯度，第二项包含初始模型误差的传播，最后一项来自本地数值求解。误差方向可能抵消，故分开报告每个范数，不能把各自中位数相加。省略正则的对照还有 $-\lambda\hat b$ 一项。

[离线检查](audit.py)重新求同一批次的 $b_\star$，直接用 binary64 的行矩阵重算 $g$、$G\hat s$ 和理想投影，故观测值还包括浮点重算误差。每项分解的二范数残差不得超过 $10^{-7}$。理想投影按当前接收的 $\hat s$ 固定方向，报告施加裁剪及符号操作后的向量与理想投影之差。远端行只参与独立审计和已有的本地计算，不进入根端方向函数。证明未涉及外部预测质量、未观测用户消费或任何结算。
