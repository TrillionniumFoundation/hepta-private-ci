# 永久期限双风险通道的限定参数识别

本模块实现一个两参数解析逆映射。它识别已声明常系数扩散模型的相对漂移和
扩散率，不识别一般神经网络权重。两输入分别是首次触达概率及其贴现变换，
不是原 He–Xiong 模型的完整 equity value 或 default put 合约。

## 模型、唯一性和接口

已知 `x>0,q>0`，设 `X_t=x+a*t+sigma*W_t`，`tau` 为首次达到零的时间。
严格限定 `a>0,sigma>0`，并使用永久期限：

\[
F=\Pr(\tau<\infty)=e^{-2ax/\sigma^2},\qquad
G=\mathbb E[e^{-q\tau};\tau<\infty]
=e^{-x(a+\sqrt{a^2+2q\sigma^2})/\sigma^2}.
\]

因此必有 `0<G<F<1`。令 `A=-log(F)`、`B=-log(G)`、`D=B-A>0`，则

\[
\boxed{a=\frac{qxA}{BD},\qquad \sigma^2=\frac{2qx^2}{BD}.}
\]

证明：令 `u=A/x`、`w=B/x`，由第一式 `u=2a/sigma²`。第二式给出
`w*sigma²-a=sqrt(a²+2*q*sigma²)>0`。平方后
`sigma²*w*(w-u)=2*q`，从而得到上述必要解。反代时
`w*sigma²-a=sigma²*(w-u/2)>0`，所以没有平方产生的伪根。
任意严格三角域 `0<G<F<1` 都有唯一正参数解。

```python
from inverse import inverse_parameters, inverse_jacobian, relative_condition_number

drift, sigma = inverse_parameters(0.8, 0.6, distance=0.2, discount=0.7)
jacobian = inverse_jacobian(0.8, 0.6, distance=0.2, discount=0.7)
condition = relative_condition_number(0.8, 0.6)
```

函数支持 NumPy 广播；参数最后一维顺序为 `(a,sigma)`，Jacobian 行同此顺序，
列为 `(F,G)`。无效输入被拒绝，不做概率裁剪。正参数或绝对导数无法用
binary64 表示时明确报错。

## 条件数、稳定实现与统计相关性

定义相对弹性矩阵 `E_ij = d log(theta_i)/d log(p_j)`，则

\[
E=\begin{pmatrix}
-1/A-1/D & 1/B+1/D\\
-1/(2D)&1/(2B)+1/(2D)
\end{pmatrix}.
\]

绝对 Jacobian 为 `diag(a,sigma) * E * diag(1/F,1/G)`。
其诱导无穷范数给出局部逐分量相对误差放大率：

\[
\kappa_\infty=1/A+1/B+2/D.
\]

当 `G` 接近 `F` 时 `D` 很小；当 `F` 接近 1 时 `A` 很小。两种情形都
会病态，后一种尤其影响接近零的漂移相对误差。矩阵行列式
`-(1/B+1/D)/(2*A)` 在严格内部非零；这不保证边界附近统计估计稳定。

实现对近邻概率使用 `log1p((F-G)/G)` 求 `D`，避免先算两个几乎相等的
大负对数再相减。远离近邻时使用 `log(F)-log(G)`，避免比值溢出。
参数和绝对导数均在对数域组合后再指数化。对极小概率，绝对 Jacobian
可能溢出而相对弹性仍可表示，两个接口分别处理这种情况。

来自同一条轨迹的 `Y=1{tau<infinity}` 和 `Z=exp(-q*tau)*Y` 并不独立：

\[
\operatorname{Var}(Y)=F(1-F),\quad
\operatorname{Cov}(Y,Z)=G(1-F),\quad
\operatorname{Var}(Z)=G(2q)-G(q)^2.
\]

N 条独立轨迹的均值协方差为该矩阵除以 N；逆参数的局部协方差应按
`J*Cov(Fhat,Ghat)*J.T` 传播。未观察到触达或全部触达时，经验统计量可能
落在域边界；本函数不会用静默裁剪伪造可识别性。需要额外的置信区域、
显式先验或受约束估计。永久期限的“永不触达”事件也不能被有限观察时间
直接证实；有限时间采样的删失需要自己的模型。

## 必须保留的退化和不可识别方向

- 如果允许 `a<=0`，永久期限 `F=1` 饱和。固定 `w=-log(G)/x>0` 后，
  任意 `0<s<=2*q/w²` 配合 `a=s*w/2-q/w<=0`、`sigma²=s` 都满足同一个 G。
  因而两个参数不再唯一。`F(a)` 在零漂移两侧的导数也不同。
- 若 `a=mu-v` 且两者均未知，只能识别差值。`(mu,v)` 同时加同一常数
  不改变两通道；已知 mu 后才能恢复 `v=mu-a`。
- 若 x 未知，`(x,a,sigma)->(c*x,c*a,c*sigma)` 对任何 `c>0` 保持两通道
  不变。这是空间尺度冗余，不能由此逆映射自动消除。
- 有限期限统计量满足 `exp(-q*T)*F_T<=G_T<=F_T`，但不能直接代入永久
  期限逆式。当前目录上级的有限 T 移动边界风险层不因此获得通用解析逆。
- equity、Put 合约价格、随机反馈边界、未知隐藏轨迹和一般权重张量不在
  此识别命题内，也没有在这里声称 BP 被全面替代或 HIA 已获得速度优势。

## 预先冻结的独立验证

`protocol.json` 固定三个面板，正式执行前先发布源码与协议：

1. 四个物理参数案例直接积分首次触达时间密度
   `x/(sigma*sqrt(2*pi*t³))*exp(-(x+a*t)²/(2*sigma²*t))`，分别以
   100 和 130 位十进制工作精度求 F/G，再反解原参数。这个前向参考没有
   通过逆式生成输入，避免只有镜像 roundtrip。
2. 四组概率对，将解析 Jacobian 与五点中心有限差分比较。
3. 六个近邻、饱和或极小概率案例，与 100 位逆式参考比较，单独检验浮点
   稳定性。此面板本身不被称为独立的物理模型验证。

100/130 位是工作精度；两次求积的一致性及误差估计不是严格区间误差界。
脚本记录源码哈希，拒绝覆盖已有输出，逐案例写盘并保留失败。

```bash
python -B dual_channel_identification/verify.py --output /tmp/hepta-dual-risk-new
```

该命令从上级研究目录执行。源码中的目录定位基于 `__file__`，也可用脚本
绝对路径从其他工作目录运行。正式面板结果应另行发布，不能把协议当结果。
