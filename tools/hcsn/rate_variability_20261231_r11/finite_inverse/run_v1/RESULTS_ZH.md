# R11 有限逆映射域：一次保存数据算术的实际结果

原始四状态 ODE 结果在 [eec777 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eec777cfa6d679a6033ea17908434021160e4180/tools/hcsn/rate_variability_20261231_r11/run_v1/science/RESULTS.json)。本目录保留随后一次分数算术的完整原件和执行收据，输入字节身份逐字核对相同。原始 ODE、当前后处理和后续联合参数写入是三个独立执行范围。

## 实际完成

唯一请求为 hcsn-r11-finite-inverse-saved-20261231-v1，ROG 持久任务 1a2cc6b99a1-13a23-4c73。输出执行身份 8638fa24-1314-44c0-b5e0-09f7e5cc66da。七项门全部通过：正半径、严格位于原漂移盒、统一负漂移、J 有号分离、均值正下界、非空标准化目标域、非空物理率域。输入与源码执行前后未变。

新 ODE、金融调用、网络前向、优化器、求根和参数字段写入均为零。后处理记录的计算至写出前耗时 0.003716569975949824 秒；资源包装段为 0.014947653020499274 秒；包含源码准备和执行的启动段为 0.05474259899347089 秒。三者是不同边界的计时，不能相加当作独立任务成本。使用一个进程、CPU 0、地址空间 256 MiB、CPU 限制 20/25 秒、文件限制 16 MiB；收据峰值 RSS 25,841,664 字节。没有 Colab/Kaggle 新分配，也未将后处理误计为四次 ODE 的成本。

完整结果 87,413 字节，SHA256 为 bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8。原始输入 179,016 字节的唯一不可变 Git 位置和散列在 SOURCE_IDENTITY.json；不再存第二份相同原件。

## 从点分离到有限域

活动时间首达均值和方差记为 m(c)、v(c)，物理不应期 h=1/5，活动时间倍率 s。物理率和长期 renewal Fano 因子满足

\[
r=\frac{1}{h+s m(c)},\qquad F_\infty=s^2v(c)r^2,\qquad
\frac{F_\infty}{(1-rh)^2}=C(c)=\frac{v(c)}{m(c)^2}.
\]

因此 C'(c)=J(c)/m(c)^3，其中 J=m v_c-2v m_c；雅可比行列式为 s²r⁴J。原始点的理想模型区间给出 J∈[24.1384234065816213,24.1384234083587166]，严格为正。该点结论本身只给局部可逆性；本后处理另构造正的有限域。

对 b_c=c+epsilon(g-g_L)、|g|≤1，固定 w=2epsilon=1/5。若整个漂移盒上 b_c≤−beta，则首达 Green 表示的参数微分给出

\[
|m^{(n)}|\le a n!/\beta^{n+1},\quad
|v^{(n)}|\le Da(n+2)!/\beta^{n+3},\quad
|J'|\le 38Da^2/\beta^6.
\]

取原点 c0=−1944656781398585/4503599627370496，
beta0=−c0−w、beta=beta0/2、gamma=J(c0) 的严格区间下端、LJ=38Da²/beta⁶，再取

\[
\rho=\min\{(c_0-c_{\min})/2,\;(c_{\max}-c_0)/2,\;
\beta_0/2,\;\gamma/(2L_J)\}.
\]

设 m_l=m0_lower−a*rho/beta²、m_u=m0_upper+a*rho/beta²，
k=gamma/(2 m_u³)。整个漂移盒上 J≥gamma/2，C'≥k。原点 C 的区间为 [C0_lower,C0_upper]，故下面的精确开域中的每个目标均有唯一 (c,s)：

\[
C0_{\rm upper}-k\rho < \frac{F_\infty}{(1-rh)^2}
 < C0_{\rm lower}+k\rho,\qquad
\frac1{h+(3/2)m_l}<r<\frac1{h+m_u}.
\]

唯一性限于 c∈[c0−rho,c0+rho]、s∈[1,3/2]。第一条利用连续严格单调性与端点夹逼得到唯一 c；第二条保证由 s=(1/r−h)/m(c) 得到的时钟仍在指定区间。全部端点和逆映射 Lipschitz 界均以精确分数保存在 RESULTS.json。

## 数字与读法

rho≈3.329770035458782e−6。漂移盒的向外十进制显示为
[−0.431803876510467238,−0.431797216970396319]。为防止把显示的向外舍入误当作更宽的保证范围，以下单独给出一个向内取整的可读目标子域：

\[
0.344865170541<r<0.499947330582,\qquad
1.729197280596<\frac{F_\infty}{(1-r/5)^2}<1.729211057513.
\]

实际准入必须使用 RESULTS.json 的精确分数，不使用 DISPLAY_OUTWARD.json 的外包络端点。该结果解决固定理想金融场下一个正半径域的率/变异性联合可辨识性。它没有计算新目标根，没有写入新 F32/F64 字段，没有执行训练或证明未见任务上的改善。F_infty 是长期 renewal 指标，不是有限窗口 T=1.2 的计数方差。

## 复现边界

冻结源码位于上级 bound_inverse_domain.py，提交 44c55ec2c8cdaba6543fbe7aef09e7ff03fac4ae；精确输入位于 SOURCE_IDENTITY.json 指定提交。命令接口是 --input、--expected-sha256、--output，要求输出路径不存在。原 CONFIG.json 保留执行主机的真实绝对路径，saved_arithmetic_runner.py 保留当时资源包装；迁移目录需要另存新配置，并产生新的执行身份。读取和核对原件不构成一次新实验，不应覆盖本目录原始收据。
