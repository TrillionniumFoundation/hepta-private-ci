# 有限首达原子核的完整参数梯度

本页把 [FIRST_PASSAGE_BUDGET_DERIVATION.md](../FIRST_PASSAGE_BUDGET_DERIVATION.md) 第7节的完整微分落实到可执行的25维导数。单次动作仍是常系数 Brownian cell、有限物理预算和固定阈值；hit 与 timeout 共同进入一次 entropic CE。源准备与实际验收分开记录，本文不包含未执行的实验结果。

## 1. 已有工作与本次增量

前一固定源 ff828405bf5b3f2350f8a14c1de638bd32b3265f 的 [kernel.py](../first_passage_reference/kernel.py) 已实现有限预算原子值、物理质量和固定 law 的两个 bias 导数。本实现直接依赖其 Params、Value、数值域与前向检查；没有改写原文件、原122项验收或其结果。

已读取已有首达敏感度 [hitting.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67b04d5833f5660a22c5658a90793f7f76249aa0/experiments/continuous_spiking_network/reference/hitting.py)，完整一次 renewal 后继的 [reset_gradient.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67b04d5833f5660a22c5658a90793f7f76249aa0/qualification/hcsn_halfline_transport/reset_gradient.py)，以及 moving-node 有限生成元的 [first_hit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6a5a02835206697d154fc4a1977b4627aad372d9/qualification/hcsn_reset_aligned/first_hit.py)。首达 score、reset 链式项和固定 law 伴随均有既有来源。本次增量是在同一有限预算联合 CE 中保留所有 law、cap、真实后时间／预算、reset、风险和随机折扣项，并以不同坐标的高精度完整值复核。

## 2. 实数模型与可微域

令 \(a=b-x>0\)、\(\sigma>0\)、\(c_B>0\)，两个 cap 为

\[
T_H=H-t,\qquad T_B=(B-e_B-k_B)/c_B,\qquad T=\min(T_H,T_B)>0.
\]

只在严格 active branch 内取经典导数。对一个紧参数邻域，要求 a、sigma、T、两个 continuation 的 state_scale 有统一正下界；系数有界，两个 cap 不切换。时间和预算的 continuation 在有限支持上有界，状态 dependence 为有界 tanh。密度导数由 Gaussian 尾及 hit 的 \(\exp[-a^2/(2\sigma^2u)]\) 控制，允许积分内微分。以下梯度属于实数模型，其实现是浮点近似，不是对 IEEE 舍入阶梯映射逐位微分。

\[
dT=dH-dt\quad(T_H<T_B),\qquad
dT=\frac{dB-de_B-dk_B-T\,dc_B}{c_B}\quad(T_B<T_H).
\tag{1}
\]

在 \(T_H=T_B\) 处一般只有分方向的导数；若对应 cap 偏导恰为零，特殊模型可能可微，但本接口统一拒绝该边界的经典梯度。T=0 的前向确定 timeout 合法，完整梯度接口另行拒绝它。

rho、delta、时间及非负成本的零值是物理参数域边界。本文给出的平滑延拓梯度在这些点描述满足物理可行方向的单侧导数；尤其 rho=0 的风险导数为右导数。改变离散可行动作集合或后续 argmax 的导数不包含在这个原子接口内。

## 3. 把移动支撑变成固定支撑

### hit 分支

使用 \(u=Tv,\ 0<v<1\)，概率密度变成 \(h(v)=T f_\mu(Tv)\)。写 \(R=a-\mu u\)，保持 v 固定，有

\[
d\log h=
\left(\frac1a-\frac{R}{\sigma^2u}\right)da
+\frac{R}{\sigma^2}d\mu
+\left(-\frac1\sigma+\frac{R^2}{\sigma^3u}\right)d\sigma
+\left(-\frac12+\frac{a^2}{2\sigma^2u}
-\frac{\mu^2u}{2\sigma^2}\right)\frac{dT}{T}.
\tag{2}
\]

这里 \(da=db-dx\)，且 \(du=v\,dT\)。式(2)中的 T 系数包含密度 Jacobian T 的导数；漏掉它会漏掉原物理时间积分的移动端项。

### timeout 分支

使用 \(y=b-\sigma\sqrt T\,w,\ w>0\)，令

\[
s=\sigma\sqrt T,\qquad A=a/s,\qquad D=\mu T/s,\qquad z=A-D-w.
\]

原未归一 killed 密度乘空间 Jacobian 后恰为

\[
g(w)=\varphi(z)(1-e^{-2Aw}).
\tag{3}
\]

这不是条件 survival 分布，不除以 survival 质量。对固定 w，

\[
d\log g=-z(dA-dD)
+\frac{2w e^{-2Aw}}{1-e^{-2Aw}}dA,\qquad
dy=db-w\,ds,
\tag{4}
\]
\[
ds=s\left(\frac{d\sigma}{\sigma}+\frac{dT}{2T}\right),\quad
dA=\frac{da}{s}-A\frac{ds}{s},\quad
dD=\frac{T}{s}d\mu+D\left(\frac{dT}{2T}-\frac{d\sigma}{\sigma}\right).
\]

代码用 expm1 计算 \(1-e^{-2Aw}\)，避免边界附近两数相减。积分节点 w=0 的密度及其固定支撑导数都是0，按0返回；其邻域的可积贡献照常保留。

(2)–(4)给的是各自变换后密度的 score。后面的 payoff 路径导数也保持 v 或 w 固定；不再额外叠加原坐标的同一移动端项。总概率为1的恒等式给出

\[
\int_0^1 h\,d\log h\,dv+\int_0^\infty g\,d\log g\,dw=0.
\tag{5}
\]

程序记录原始质量和完整 score 积分并检查(5)，没有重归一密度或把 score 减去样本均值。

## 4. 实际后状态、预算和随机折扣

两个 payoff 保持原合约：

\[
q_H=-c_Uu-k_U+e^{-\delta u}V_H(t+u,r,B-c_Bu-k_B),
\quad
q_N=-c_UT+e^{-\delta T}V_N(t+T,y,B-c_BT).
\]

对 hit，定义 \(B'_H=B-c_Bu-k_B\)。完整链式项为

\[
dq_H=-u\,dc_U-c_Udu-dk_U
+e^{-\delta u}\{dV_H-V_H(u\,d\delta+\delta\,du)\},
\]
\[
dB'_H=dB-u\,dc_B-c_Bdu-dk_B,\qquad
dV_H=V_{H,t}(dt+du)+V_{H,x}dr+V_{H,B}dB'_H+d_{\rm coef}V_H.
\tag{6}
\]

timeout 对应地有 \(du=dT\)、\(dy\) 用(4)、\(dB'_N=dB-T\,dc_B-c_BdT\)，并且没有 hit-only 的 k_U 或 k_B 扣费。两个 Value 的 bias、time_rate、budget_rate、state_tanh、state_scale 都纳入 d_coef，合计10个坐标；Params 的15个坐标合计产生25维总梯度。

数值程序另加一个内部形式 T 坐标，以记录 \(\partial_T Q\,dT\) 的 cap 链式贡献。这是分解总导数的数学延拓，不能把它当作可越过预算边界自由增大的第26个控制动作。物理可行性仍由(1)和前向核逐路径保留 emit/reset 储备。

## 5. 完整 CE 梯度及零风险稳定公式

选一个计算点上的有限常数 c，写 \(d=q-c\)、\(h_\rho=-\rho d\)、\(M_c=E[e^{h_\rho}]\)。c 只用于数值中心化；求导时把它视为当前点常数，任何合法常数都给出同一总导数。对固定 rho，score 记为 s_theta。由(5)，

\[
\partial_\theta Q=
\frac{E[e^{h_\rho}\partial_\theta q]
-E[(e^{h_\rho}-1)s_\theta]/\rho}{M_c}.
\tag{7}
\]

式(7)的两个期望分别记录为 payoff 路径贡献和 law 贡献。rho=0 时第二项按极限 \(E[(q-c)s_\theta]\) 延拓；不能把改变了 law 的 mu、sigma、encoder 初值或 threshold 仅作为 continuation 参数更新。

同时定义

\[
C=E[\operatorname{expm1}(-\rho d)/\rho],\quad
I=E[d^2 B(-\rho d)],\quad
B(h)=\frac{h e^h-\operatorname{expm1}(h)}{h^2},\quad B(0)=\frac12,
\]
\[
L(a)=\frac{\log(1+a)-a/(1+a)}{a^2},\quad L(0)=\frac12 .
\]

利用总质量1，\(M_c=1+\rho C\)，得到稳定风险导数

\[
\partial_\rho Q=C^2L(\rho C)-\frac{I}{1+\rho C}.
\tag{8}
\]

推导：先写 \(\partial_\rho Q=(\log M_c+\rho E_{\widetilde K}[d])/\rho^2\)，再用
\(E[h e^h]=E[\operatorname{expm1}(h)]+E[h e^h-\operatorname{expm1}(h)]\) 消去一阶量。rho=0 时 C=-E[d]、I=E[d²]/2，(8)直接成为 \(-\operatorname{Var}(q)/2\)。这个形式避免先计算两个几乎相等的一阶量再除以 rho²。

B 的小参数级数为 \(\sum_{n\ge2}(n-1)h^{n-2}/n!\)；L 的级数为 \(\sum_{n\ge2}(-1)^n(n-1)a^{n-2}/n\)。在绝对值不超过1/8时，代码分别保留到 B 的 h^23、L 的 a^24，并对后者求导。几何／阶乘尾界分别小于1.4e-47、3.1e-23和6.1e-21；这些是实数截断尾界，IEEE舍入误差另计。其他范围使用直接 expm1/log1p 公式。

## 6. 独立验收与执行约定

生产实现使用 SciPy 的固定支撑向量积分。独立 oracle 使用 mp80，直接在物理时间 u 和未标准化距离 \(b-y\) 上积分原始反射 image-pair；不调用生产的 cap、Value.at、score、remainder 或标准化支撑公式。整个 oracle 值做1e-20复值扰动得到导数；额外对六个坐标使用1e-6对称差分。严格 active branch 由预注册实邻域固定，所选实扰动维持正 diffusion、正 gap 和 reserve 公式；rho=0 等边界的复扰动只评价数学解析延拓，其可行物理导数仍按单侧解释。

七组固定输入覆盖正／负／零漂移，两种 active cap、有限时间临界与超临界费用、rho=0和1e-8，以及时间／预算／状态相关 continuation。每组全部25坐标与独立值比较；另核对零风险方差、常数 payoff 的平移／现金恒等式、漏 law 梯度的反例、cap 切换的两侧斜率和数值辅助函数。预期248项，明细由 PROTOCOL.json 固定。数值误差栏是算法估计与逐例观察，不能称为整个参数域的严格舍入界。

完整源须先发布到一个40位 Git commit，根代理核对远端字节后才执行 verify.py。输出目录和文件独占创建，保留逐项记录、每个观察到的完整 operator 和真实异常；源准备阶段没有运行结果。CPU、墙时、实际依赖版本及退出情况属于随后的执行记录。

## 7. 对联合训练接口的作用

若 encoder、neuron 或控制器生成 \(\theta=(x,b,r,\mu,\sigma,\ldots)\)，该接口提供 \(dQ/d\theta\)，再与参数映射的 Jacobian 合成。它使固定生成 law 的价值伴随与可训练生成 law 的总导数明确区分，可用于验证局部权重编辑／策略更新是否对齐同一 NDU。显式解析核不取消 encoder／generator 的链式法则，也没有证明全局神经优化、真实多模态扩散校准或免反向传播的训练优势。
