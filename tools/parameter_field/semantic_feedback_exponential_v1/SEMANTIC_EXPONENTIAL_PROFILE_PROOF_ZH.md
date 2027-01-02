# 指数语义反馈有限区间 profile：证明与源码接线

## 1. 对象、冻结量与表示

本稿对应 semantic-feedback-exponential-interval-v1。
它是纯有理运算及指数区间的源码交付；没有运行新模块、fixture 或质量实验。
原理论最终稿的 SHA256 为
a49f85a3ed4959b9edbbcfd6def0fc704d871db68744ea11316c22a869232ad9。

Field 固定 \(H,T,\sigma,\nu,\delta,p\)，并保存 \(\beta,B\)。
\(\lambda=\sigma^2/\nu>0\)，B 每行精确和为1、每项至少 δ，
且每项为 \(2^{-p}\) 网格值，\(1\le p\le53\)。
β 是独立的一般有理参数，不要求位于该网格，也不声称可精确存为 binary64。

β 的确切含义是初始 logit 参数：
\[
\log a_j=\beta_j-\frac{\sigma^2T}{2\lambda^2}\|HB_j\|^2,
\]
\[
q_j(t,x)=\beta_j-\frac{(HB_j)^\top x}{\lambda}
-\frac{\sigma^2t}{2\lambda^2}\|HB_j\|^2.
\]
因而 \(h_j=e^{q_j}\) 正好满足 backward heat；
不能把 β 误作未经上述变换的 log a，再重复加入 T 项。

令 \(p_j=h_j/\sum_kh_k,\ R=\sum_jp_jB_j\)，则
\[
dX=-\nu HR\,dt+\sigma\,dW,\qquad dY=Z\,dW,\quad Y=R(t,X),
\]
\[
Z=-\frac{\sigma}{\lambda}\operatorname{Cov}_p(B)H^\top.
\]
这是零 driver 的指数族，参数边界随 β/B 学习而变。
它不是另一条 Gaussian 加补偿 driver 的实现，也不训练 encoder。

对每个 j，\(\partial_t h_j+(\sigma^2/2)\Delta h_j=0\)；
分子 \(N_v=\sum_jB_{jv}h_j\) 也满足同一方程。
商法则给 \(R_t+(\sigma^2/2)\Delta R+\sigma^2\nabla\log h\cdot\nabla R=0\)。
又 \(\sigma^2\nabla\log h=-\nu HR\)，Itô 公式给上述零 driver FBSDE。
固定有限参数下，R 有界，\(\nabla R=-\operatorname{Cov}_p(B)H^\top/\lambda\)
全域有界，故 drift 全域 Lipschitz；任意平方可积 X0 有唯一强 forward 解。
若另一 \(S^2/H^2\) 候选满足同一终端 \(Y_T=R(T,X_T)\)，
令 \(E=Y-R(t,X)\)，则
\[
dE=\nu(\nabla R)H E\,dt+(Z-\sigma\nabla R)\,dW,\quad E_T=0.
\]
系数有界，线性 BSDE 的零终端唯一解为0，再由 forward 强唯一得全系统唯一。
该结论只针对该已匹配终端的指数族；监督学习改变 β/B 时也改变终端边界。

## 2. 向外区间与公共依赖

唯一数学依赖是已冻结 Gaussian192 模块的公共
exp_negative_bounds 与 Budget；依赖原字节 SHA256 为
8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c。
该公共指数函数接受精确 Fraction，要求参数在 [0,2^16]，
其指数区间、工作量和有理位数拒绝规则保持原样。

本源码只计算 \(e^{q_j-\max q}\)，所有指数实参均非负。
假设该冻结函数返回合法向外区间，则其下游区间包含性如下：

- 分母为正时，非负商使用 numerator.lo/denominator.hi 与相反端点。
- 一般乘法取四个端点乘积的最小与最大值。
- 不确定区间的端点向192-bit dyadic grid 外舍入；负数同样有向取整。
- 已经是精确点的有理区间原样保留，不人为引入舍入误差。
- p 的 [0,1] 与 R 的 [δ,1−(V−1)δ] 交集来自已验证 simplex 的数学性质。

至少一个 max-shift 指数为0，对应项为1；posterior 分母也有该项乘正 B。
因此真实归一分母严格为正。
若算术、输入范围或工作预算无法完成包含性计算，源码拒绝，不替代为点估计。

## 3. 扩散场的无消去写法

对有限概率 p，
\[
\operatorname{Cov}_p(B)H^\top
=\sum_{j<k}p_jp_k(B_j-B_k)(HB_j-HB_k)^\top.
\]
证明：展开全 j,k 和的一半；两个平方项各给一份二阶矩，
两个交叉项各给一份均值外积。对称两项相同，转成 j<k。
因此代码的 pairwise 形式没有遗漏 1/2，也没有遗漏负号。
它避免直接相减两个大二阶矩，但有明确的 \(K^2Vd\) 工作量。

field_row 返回 p、R、Z、forward drift 的区间；
可选 label 仅在提供训练标签时返回 parent posterior。
无标签推理不读取未知标签。

## 4. 同一 parent 和全局 W 的条件梯度

在时间0，\(z_i=H^\top x_i/\lambda\)，真实父 posterior 为
\[
r_{ij}=\frac{p_{ij}B_{j,y_i}}{\sum_kp_{ik}B_{k,y_i}}.
\]
代码由同一组 max-shift 指数乘以 B 的标签列后归一得到它。
非负 raw weights 总和 \(W>0\) 时，
\[
g_{\beta,j}=\frac1W\sum_iw_i(p_{ij}-r_{ij}),
\]
\[
g_{B,jv}=-\frac1W\sum_iw_i(p_{ij}-r_{ij})z_{iv}
-\frac{C^{\rm raw}_{jv}}{WB_{jv}}.
\]
raw 计数、两个梯度块及 z 的二阶量都使用同一个 W。
零权重行仍校验形状、数值和标签，但不执行该行指数计算。
W=0 返回 mean 未定义的 no-op，不构造平均梯度。

这里没有把 posterior 的区间中点当作一个新的精确 posterior。
所有区间包围的是同一真实父 posterior 与真实梯度，
后面的误差项直接支付梯度区间的不确定性。

## 5. full-Q 的曲率界

令 \(\theta=(\beta,B)\)，训练目标只取时间0。
固定本轮真实父 posterior \(r\)，定义条件 EM surrogate
\[
Q(\theta'\mid\theta)=\sum_i\omega_i
\left[\log\sum_je^{\beta'_j-z_i^\top B'_j}
-\sum_jr_{ij}(\beta'_j-z_i^\top B'_j)
-\sum_jr_{ij}\log B'_{j,y_i}\right],\quad\omega_i=w_i/W.
\]
这是 β/B 的凸函数，但原条件 NLL 一般并非联合凸。
两个块共用同一个 B，不能漏掉门控对 B 的导数。

softmax 的协方差矩阵 \(S_p=\operatorname{diag}p-pp^\top\)
满足 \(0\preceq S_p\preceq I/2\)。
例如对任意 u，方差不超过 \((\max u-\min u)^2/4\le\|u\|^2/2\)。
对方向 \(D=(D_\beta,D_B)\)，
\[
\sum_j(D_{\beta,j}-z_i^\top D_{B,j})^2
\le(1+\|z_i\|^2)(\|D_\beta\|^2+\|D_B\|_F^2).
\]
负对数发射项的 Hessian 是对角矩阵，
对角项 \(C^{\rm mean}_{jv}/B_{jv}^2\le\delta^{-2}\)。
因此在全部 \(B\ge\delta,\sum_vB_{jv}=1\) 上，
\[
D^2Q\preceq L_*I,\qquad
L_*=\frac12\left(1+\sum_i\omega_i\|z_i\|^2\right)+\delta^{-2}.
\]
代码使用这个保守全局界，不假定候选来自精确最优方向。
parent 和候选都在该凸域内，所以连接两点的整个实数线段也在域内；
中间点无需属于保存用的 dyadic 网格。

若 \(r'\) 是候选的真实 posterior，直接展开可得
\[
L(\theta)-L(\theta')
=Q(\theta\mid\theta)-Q(\theta'\mid\theta)
+\sum_i\omega_i\operatorname{KL}(r_i\Vert r'_i).
\]
这里 B 严格正、p 严格正，所以有正权重的 posterior 全部严格正。
二阶上界于是给出
\[
L(\theta)-L(\theta')
\ge-\langle g,\Delta\rangle-\frac{L_*}{2}\|\Delta\|^2,
\qquad\Delta=\theta'-\theta.
\]

## 6. 实际候选与区间误差收费

若已经从同一 parent、同一真实输入行和同一 raw weights
重算得到逐坐标区间 \(g_\ell\in[\underline g_\ell,\overline g_\ell]\)，令
\[
m_\ell=(\underline g_\ell+\overline g_\ell)/2,\qquad
e_\ell=(\overline g_\ell-\underline g_\ell)/2.
\]
则代码计算的有理数
\[
D_{\rm lower}
=-\sum_\ell m_\ell\Delta_\ell-\sum_\ell e_\ell|\Delta_\ell|
-\frac{L_*}{2}\|\Delta\|^2
\]
满足 \(L(\theta)-L(\theta')\ge D_{\rm lower}\)。
这是针对“实际传入的候选分数值”的验收界，不是拟议浮点方向的界。

verify_candidate 不接受生产者自报的 gradient/counts 来替代重算。
接受同时要求 \(D_{\rm lower}>0\)、达到预定 minimum_gain、
以及下一节的保留下界达到 minimum_retention。
未达到、已知输入拒绝或数值预算/精度不够，selected 均保持 parent。
W=0 时 mean 目标不存在，返回 no-op；不会把它计为训练下降。
未知实现异常继续抛出，不伪装为数学拒绝。

## 7. 实际参数的全时域、声明空间域保留

令 \(v_j=HB_j\)，并以 Δ 表示候选减 parent。
对 \(x\) 位于闭盒 \(|x_a|\le R_a\) 及 \(0\le t\le T\)，
\[
\Delta q_j(t,x)
=\Delta\beta_j-\Delta v_j^\top x/\lambda
-\frac{\sigma^2t}{2\lambda^2}\Delta\|v_j\|^2.
\]
对每对 j,k 先取空间支持函数，再对仿射时间函数取两个端点，得到精确 supremum
\[
\Omega=\max_{j,k;\,t\in\{0,T\}}
\left[\Delta\beta_j-\Delta\beta_k
+\lambda^{-1}\sum_aR_a|\Delta v_{j,a}-\Delta v_{k,a}|
-\frac{\sigma^2t}{2\lambda^2}
  (\Delta\|v_j\|^2-\Delta\|v_k\|^2)\right]\ge0.
\]
这里的 Δ 平方范数必须由实际 B' 与 B 分别计算，不能只用一阶近似。

\[
\frac{p'_j}{p_j}
=\frac{e^{\Delta q_j}}{\sum_kp_ke^{\Delta q_k}}
\ge e^{-\Omega}.
\]
若同时逐项核验 \(B'\ge cB\)，则每个输出类别均有
\[
R'_v(t,x)\ge c e^{-\Omega}R_v(t,x).
\]
代码用公共指数区间并与 \(e^{-\Omega}\ge\max(0,1-\Omega)\) 相交，
得到可有理比较的保留下界。
该加强不延长公共 exp 的输入范围；超出其范围仍明确拒绝。
固定 floor 另给全空间粗界 \(\delta/[1-(V-1)\delta]\)，
当前 acceptance 不暗中切换到该不同判据。

盒域保留是点值陈述；X0 在盒内不保证 Brownian 路径全程留盒。
它不证明旧样本 NLL 严格改善，也不证明新任务泛化或全参数最优。

## 8. 真实 bytes 接线与固定手算候选

semantic_exponential_storage 的 writer 输出规范 ASCII JSON bytes。
β/H/物理标量以既约十进制整数 n/d 字符串保存；B 额外保存 binary64 hex。
reader 独立解析 schema、维度、n/d、simplex、floor、p-grid、hex 与分数一致性，
并核验规范 bytes；它不调用 writer。
两者共享 Field 类型、Fraction 与有限输入验证，不能声称是完全独立数值实现。

B 在 \(p\le53\) 网格、位于 [0,1]，故每项可精确表示为 binary64。
β=1/3 原样读回为 Fraction(1,3)，不将它转换为浮点后声称仍然精确。
reader 的成功只证明这些 bytes 的表示一致性，不证明数据来源、作者或磁盘读取。
verify 的 stored_bytes_authenticated 继续为 false。
首跑外层若需要磁盘来源，必须自行持久化、读回并记录原字节。

固定非平凡例使用 \(H=(-1,1),\sigma=\nu=T=1,\delta=1/8,p=10\)，
两行父 B 为 (3/4,1/4)、(1/4,3/4)，β=(0,0)。
时间1/2、x=0 时 \(p=R=(1/2,1/2)\)，
\(Z=(1/8,-1/8)^\top\)，forward drift 为0；一般 x 上 drift 依赖语义。
训练输入为两份 x=0，标签0、1，raw weights 为1、9。
精确父梯度与曲率是
\[
g_\beta=(1/5,-1/5),\quad
g_B=\begin{pmatrix}-1/10&-9/10\\-1/10&-9/10\end{pmatrix},
\quad L_*=129/2.
\]
预先固定候选
\[
\beta'=(-1/256,1/256),\quad
B'=\begin{pmatrix}763/1024&261/1024\\255/1024&769/1024\end{pmatrix}.
\]
有 \(\|\Delta\|^2=21/262144,\langle g,\Delta\rangle=-1/160\)，所以
\[
D_{\rm lower}=\frac1{160}
-\frac{129}{4}\frac{21}{262144}
=\frac{19223}{5242880}>\frac1{1000}.
\]
该父场的指数实参都是0，冻结依赖返回精确点，故此手算例的梯度区间费用为0。
盒半径1给 \(\Omega=1/64\)，而 \(c=1/2\) 时
\(c(1-\Omega)=63/128>49/100\)。
这是一项待首跑核验的明确函数性预期，不是已观察到的运行结果。

另设不等范数 B=(3/4,1/4)、(1/2,1/2)，则 t=1、x=0 时 logits 为(-1/8,0)。
这检查时间项的负号与 B 范数项；x=1 的单样本断言检查共享 B 的门控梯度。
逆向 β 候选、过高保留门、丢失 cB、零权重和非法预算均有预定拒绝断言。

## 9. 成本、来源和当前实现范围

有限 profile 限制 K,V,d≤8、N≤16；外部 Fraction 每端最多128bit。
公共指数仍固定192bit grid、原48项 Taylor 与原工作预算。
核心精确中间值最多8192bit，临时交叉乘积最多16386bit。
不确定区间每次向外舍入，固定精度不保证任意小误差或任意 ε 一定可验收。
时间和 box 的假设是使用方声明并通过有理输入表达的，不替代 encoder 的范围证明。

parent_statistics 逐行重算，主要工作为
\(O(KVd+N[K(d+V)+dV])\)，另有 NK 次公共指数求值；
field_row 的 pairwise Z 另有 \(K^2Vd\) 费用；retention 有 \(K^2d\) 费用。
预算计数是公开 helper 工作上界机制，不等于机器指令数、wall time 或多机加速。
保存 reader 有64KiB、深度、token、字符串、维度和独立工作预算。
它拒绝多余字段、重复 key、非规范有理数、JSON 浮点与不一致 hex。

本轮没有通用候选优化器、encoder 训练或语料质量评估。
它提供解析场区间、同父条件梯度、实际候选的下降/保留核验及精确表示读回。
手写 candidate 只能说明该接口可被具体非零更新调用；不能替代通用训练算法。
目标是理想指数族在给定精确输入上的 conditional NLL；
native libm、float encoder 和部署路径的偏差需要独立边界。
本稿与源码第一次科学执行均由根代理在完整冻结后安排。
