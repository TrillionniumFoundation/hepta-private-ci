# 冻结系数场的风险范围与单调性证书

## 1. 结论和范围

对原 `liquidity_field_table_v1.json`，其余七个物理参数固定为表中记录的 binary64 CENTER，流动性参数取整个保存区间 \(\ell\in[.0345,.0355]\)，状态取 \(x\in[-1,L]\)，其中 \(L\) 是保存的 binary64 `.3`。把这些数与系数解释为精确实数后，已证明
\[
\boxed{0<R(\ell,x)<1,\qquad R_x(\ell,x)<0}
\]
在整个矩形上成立。这里 \(R_x\) 表示固定 \(\ell\) 时对 margin 的偏导数，不是任意参数或移动坐标的总导数。

这是冻结近似算子的结构证明；它不证明对真实金融函数的统一逼近误差，也不证明浮点求值、积分轨迹、周期或网络稳定性。上述风险通道仍是此前定义的归一化量，本证书不额外赋予它默认概率的解释。

## 2. 正侧的精确多项式

令 \(t=(\ell-\mu)/H\)、\(u=x/L\)。由实际保存常数，
\[
t\in\left[-1,\frac{72057594037927}{72057594037928}\right]\subset[-1,1],
\qquad u\in[0,1].
\]
写 \(\rho(t)=\sum_{j=0}^6\rho_jT_j(t)\)、\(Q(t,u)=\sum_{j=0}^6T_j(t)\sum_{k=0}^{30}q_{jk}u^k\)。那么
\[
R(t,u)=\sum_{j=0}^6 T_j(t)R_j(u),
\]
\[
R_j(u)=\mathbf1_{j=0}-\rho_j-L\rho_j u
+L^2u^2\sum_{k=0}^{30}q_{jk}u^k.
\]
证明使用精确有理数 \(L^2\)，没有用另行舍入的 binary64 `.09` 代替它。每个 \(R_j\) 的最高次数为 32；状态导数对应 \(S_j(u)=R_j'(u)/L\)，最高次数为 31。

将各行转成 Bernstein 基。若 \(p(u)=\sum_{k=0}^n a_ku^k\)，则其 Bernstein 系数是
\[
\gamma_i=\sum_{k=0}^i a_k\frac{\binom ik}{\binom nk},\qquad 0\le i\le n.
\]
Bernstein 基在 \([0,1]\) 非负且和为 1，因此 \(p\) 处在系数的凸包内。记 \(R_j\) 的 Bernstein 系数为 \(\gamma_{ji}\)，由 \(|T_j(t)|\le1\) 得到整个矩形上的界
\[
\min_i\gamma_{0i}-\sum_{j=1}^6\max_i|\gamma_{ji}|
\le R\le
\max_i\gamma_{0i}+\sum_{j=1}^6\max_i|\gamma_{ji}|.
\]
对 \(S_j\) 使用相同方法即得到 \(R_x\) 的界。程序还逐系数核对了两个表示中的导数恒等式：
\[
S_{ji}^{\rm Bernstein}=\frac{32}{L}(\gamma_{j,i+1}-\gamma_{ji}).
\]
这可以检查次数、状态尺度与微分因子。全部系数转换和比较均采用 `Fraction`；没有使用网格点或求根结果建立区间界。

程序保留精确 de Casteljau 中点细分作为判据不足时的有限后备。此次实际证明在原始完整 \(u\in[0,1]\) 区间上直接通过，最终单元数为 1，使用细分深度为 0。

## 3. 负侧、接触和全域合并

从原表重新计算出的 Chebyshev 系数界满足 \(0<\rho_-\le\rho\le\rho_+<1\)。负侧定义为
\[
R=1-\rho e^x,\qquad R_x=-\rho e^x.
\]
对 \(-1\le x\le0\)，有 \(1/3<e^x\le1\)。这里不需要数值计算指数：由 \(n!\ge2^{n-1}\)（\(n\ge3\) 时严格），
\[
e=2+\sum_{n=2}^{\infty}\frac1{n!}
<2+\sum_{n=2}^{\infty}\frac1{2^{n-1}}=3.
\]
因此可用有理数写出负侧界
\[
1-\rho_+\le R<1-\rho_-/3,
\qquad -\rho_+\le R_x<-\rho_-/3.
\]
在 \(x=0\)，两侧均有 \(R=1-\rho\)、\(R_x=-\rho\)、\(R_\ell=-\rho_\ell\)，所以联合 C1 接触没有产生未覆盖的点。

## 4. 实际得到的界

以下十进制界是对回执精确有理界的向外放宽，放宽方向已用有理比较核对：

| 区域 | 风险通道 | 状态导数 |
|---|---|---|
| 正侧 \(0\le x\le L\) | \(0.0067213<R<0.114284\) | \(-0.885945<R_x<-0.075996\) |
| 完整矩形 \(-1\le x\le L\) | \(0.0067213<R<0.704762\) | \(-0.885945<R_x<-0.075996\) |

七项检查全部通过。因此对每个固定的合法 \(\ell\)，风险通道在整条状态区间上严格递减，其状态导数与零之间存在上述余量。这不保证层间复合梯度不消失或不放大；网络权重、其他状态坐标及时间演化仍需各自分析。

## 5. 身份、复现和未宣称的结论

| 工件 | SHA-256 |
|---|---|
| 原冻结表 | `917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8` |
| `chebyshev_risk_shape_certificate.py` | `d4d86f80bae3c02ee2523fe90880d1ef3cdc86a929844d0490f4610ac6d9d987` |
| `chebyshev_risk_shape_v1.json` | `af50e3afdf72835df4f3f6650c6aa7f35aa40520bf8e2502a71a6d14caf56224` |

从仓库根目录运行，输出路径应尚不存在：

```bash
python3 research/hcsn_free_boundary_20261214/chebyshev_risk_shape_certificate.py --output /tmp/chebyshev_risk_shape_recheck.json
```

回执保存所有界的精确分子/分母、域、来源身份及完整区间覆盖信息；小数仅作显示。证明依赖 Python 的 binary64 解析、任意精度整数、有理算术和上述多项式恒等式，不是证明助理的形式化工件。

旧表、旧结构证书与生产核未改变。参数域没有扩大；旧生产核的负侧域也未因此改变。本次没有作轨迹稳定、任务泛化、运行速度或优于其他网络的推论。
