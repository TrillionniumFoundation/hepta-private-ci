# 更紧的全域 risk–cost 导数界

原 `RESULTS.json` 与 `layer.py` 保持原样。`tight_bounds.py` 提供同一
primal/adjoint 的另一个验收域；只改变数学上可接受的 gain 上限。

在正 reset gap 区，写

\[
h=H_b(a),\quad d=1-\delta h,\quad
D=1-\delta(2h-h^2),\quad t=\delta h(1-h).
\]

对 active observation 的 \(H=H_b(x)\in[0,1]\)，直接微分
\(R=(2H-H^2)/D\) 得

\[
R_b=\frac{2\kappa}{D^2}
\{H(D+2t)-H^2(D+t)\}.
\]

由于 \(D+2t=1-\delta h^2\)、\(D+t=d\)，该凹二次式在

\[
H_* = \frac{1-\delta h^2}{2(1-\delta h)}\in[1/2,1)
\]

取最大。stopping observation 的 \(H=1\) 给同一式的端点。
因此

\[
R_b\leq\frac{\kappa(1-\delta h^2)^2}{2D^2(1-\delta h)},
\]

再乘 \(|b_c|=r/[q(1-\delta h)]\)，

\[
|R_c|\leq\frac{\kappa r}{2qD^2}
\left(\frac{1-\delta h^2}{1-\delta h}\right)^2.
\]

因为

\[
\frac{1-\delta h^2}{1-\delta h}
=1+\frac{\delta h(1-h)}{1-\delta h}\leq1+h\leq2,
\quad D\geq1-\delta,
\]

得到新的全域界

\[
\boxed{|R_c|\leq\frac{2\kappa r}{q(1-\delta)^2}.}
\]

在 release-into-stopping 区 \(h=1\) 且 \(H_b(a)\) 对 \(b\) 不再
变化，直接界为 \(\kappa r/[2q(1-\delta)^2]\)，也被上式包含。
refractory 通道只乘等待折现，仍满足同一界。

实现采用新界和旧界 \(\kappa r/[2q(1-\delta)^3]\) 的较小者，再乘
softplus derivative 的域上界 \(\operatorname{sigmoid}(U)\)。当
\(\delta>.75\) 时新界更紧，将保守的三次发散降为二次发散。它仍是
充分界，不是实际导数在每个合同上的最大值，也不保证更大 gain 会带来
更好的任务质量。
