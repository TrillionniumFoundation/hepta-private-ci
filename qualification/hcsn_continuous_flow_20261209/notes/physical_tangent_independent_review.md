# 六物理参数完整 renewal 通量导数：独立执行前复核

日期：2026-12-09（America/New_York）。审阅人角色：并行 HX 数学子任务。审阅覆盖主任务新建的 THEORY.md、physical_tangent.py、qualify_physical.py、PROTOCOL.md、固定上游 moving_boundary_volterra.py，以及修正后的 spectral_reference.py。此次审阅没有在本地先运行 prospective qualification。

## 1. 数学与实现核对

确认源码与下列推导一致：

- 初始/reset source 的漂移导数为负号，边界 kernel 的漂移导数为正号，源于 Gaussian displacement 中 drift 的相反符号。
- sigma 导数包含 Gaussian 归一化的负 \(1/\sigma\) 项，未只微分指数。
- corridor length 导数作用于上壁坐标；same-wall kernel 的直接 L 导数确为零，opposite-wall 使用壁序号差。
- initial 只进入初始 source；reset 进入每次 delayed source，没有混淆二者。
- \(u=t-s-\tau\) 给 \(\partial_\tau=-\partial_u\)，推导和代码的 delay 符号一致。
- 正 reset gap 使短时核及其有限阶 u 导数在 u=0 平坦。将核延拓为零后，flux 方程的 delay 导数没有遗漏 Dirac 接口项。
- 完整递推保留 \(H\dot j\)。负对照只删去 regenerated birth measure 的传播项，仍保留显式 reset-kernel 导数，符合协议。
- 固定正 gap、正 sigma、正 delay 的紧邻域下，same-wall 的弱奇异界与 opposite-wall 的 Gaussian 短时衰减足以支持所述有限时间 Volterra resolvent 微分。

W1-infinity 边界的速度只需几乎处处存在；当前连续论证的输出空间是有界通量，而不是未经证明的全域连续速度或任意零延迟极限。

## 2. 范围是准确的

所证明与实现的是 prescribed moving walls 下，六个常数物理参数对完整 lower-regeneration/upper-escape 通量及累计计数的导数。它不是 state-dependent delay，不是反馈控制器的全梯度，也不是原 FIFO 整数延迟的导数。

active/refractory readout 在 release interface 的端点项可能不抵消。THEORY.md 已给出需要的匹配条件，并明确新代码未宣称实现全部 readout 参数路径；该范围区分应在最终结果中保留。

## 3. 执行前发现并已修正的参考缺陷

最初计划用固定 120 个 eigen modes 作为 delay 有限差分的独立参考。delay 正负扰动 1e−5 会生成 u=1e−5 的正出生间隔。默认 sigma=.5、L=1.1 下，最高保留模态的衰减只有约 exp(−.147)，此时有限谱和并未收敛，会制造假的巨大 sensitivity 差异。

该问题在新 qualification 首次执行前被指出。主任务新增 spectral_reference.py，短时间改用 image sum，候选 Volterra forward 保持不变。

## 4. 新 image formula 核对

对区间 (0,L) 和 drift mu，下出口密度为

\[
f_0(u;x)=e^{-\mu x/\sigma^2-\mu^2u/(2\sigma^2)}
\sum_{k\in\mathbb Z}\frac{x+2kL}{u}
\phi_{\sigma^2u}(x+2kL).
\]

上出口以 gap L−x 代替 x，漂移 gauge 改为
\(\exp(\mu(L-x)/\sigma^2-\mu^2u/(2\sigma^2))\)。

这由 Dirichlet image heat kernel 在对应边界求法向导数得到；实现的系数、正负号、sigma 归一化及 u 的 3/2 次幂一致。

短时条件 \(\sigma^2u/L^2\le.02\) 下，保留 k=−4,…,4，省略项距离至少 9L，因此其 Gaussian 指数不大于 −2025，再乘固定协议域内有限 drift factor。长时分支的 120-mode 尾部也受到指数衰减。这个论证适用于本次固定参数域，不能泛称任意参数/任意浮点范围均已严格误差控制。

当前 overlap 的 dimensionless times .01 和 .02 真正比较 image/eigen；.03 和 .04 已走 long-time 分支，比较 120 与 180 个 eigen modes。主任务已获知该记录口径，最终应如实区分，不把后两点称为独立 image 对照。

## 5. 审阅结论

修正独立短时参考后，未发现六参数 source/kernel 的符号、链式导数或全 birth propagation 漏项。数学范围与协议的固定 forward、参数、epsilon、网格及数据隔离描述一致，可以进入 Colab 实际 qualification。

这是一份执行前的源与推导复核，不代替数值结果，也不宣称任务质量、速度优势或全网训练梯度已得到证明。
