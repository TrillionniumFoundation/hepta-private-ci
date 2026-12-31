# Hepta Neuron 异步物理目标下界

状态：前稿已完成独立静态审阅，并据此补明约束列分片和受约束最优点的变分条件；数值资格和分布式执行均未开始。基础源为固定提交 a37ba1f7efaf38a2def20e82a9307803f1d27209 的 THEORY_ZH.md 与 source_dual_gap.py。弱对偶、强凸及三角不等式是标准工具，本稿不主张这些工具的文献新颖性。

## 1. 固定物理问题

节点分片 I_i 不重不漏，定义
\[
J_i(x)=\tfrac12\sum_{a\in I_i}w_a(h_a^\top x-r_a)^2+
       \tfrac{\lambda_i}{2}\|x-p\|^2,\quad J=\sum_iJ_i,
\quad \mu=\lambda_{\rm phys}=\sum_i\lambda_i>0.
\]
w_a、lambda_i 非负，因此 J 至少为 mu 强凸。物理正则与另一个冻结 KL 概率投影的 lambda_prob=0 定义不同：必须先明确实际核验的目标，不能按符号同名套用。零概率正则也不自动排除后续最小范数提升自身的强凸性。

允许仿射保护及可选物理球：
\[
\mathcal C=\{x:|K^\top x-b|\le\epsilon,\ \|x\|^2\le R^2\}.
\]
epsilon 非负，物理半径平方非负。b 非零时零点未必可行；须单独证明 C 非空。一个已核可行候选即可证明非空，随后闭性、强凸和强制性给出唯一最优点 x_*。

约束列也须唯一且完整地分片，nu 按同一分片分配，使 sum_i K_i nu_i = K nu。目标特征 I_i 的去重覆盖不自动保证这个等式；若每个节点复制全部 K 并各自累加，会重复计算正规向量。

## 2. 下界及跨节点项

任意 x、nu，令 g=grad J(x)、t=K^T x-b、e=g+K nu、S=sum epsilon_j |nu_j|。则
\[
L=J(x)+\nu^\top t-S-\frac{\|e\|^2}{2\mu}
\]
是全局目标下界。对可行 y，由强凸性及配方：
\[
J(y)+\nu^\top(K^\top y-b)-S
\ge J(x)+\nu^\top t-S+e^\top(y-x)+\tfrac\mu2\|y-x\|^2
\ge L.
\]
可行性又令左侧不超过 J(y)，故 J(y)>=L。球约束只缩小可行集合；无需满秩、Slater 条件或矩阵逆。

只有 x 的真实可行性已通过时，才返回
\[
0\le J(x)-J(x_*)\le J(x)-L,\qquad
\|x-x_*\|^2\le2[J(x)-L]/\mu.
\]
距离界使用凸可行集上最优点的一阶变分不等式 grad J(x_*)^T(x-x_*) >= 0，再代入强凸式。小非零等式残差仍不可视为零。

令 e_i=grad J_i(x)+K_i nu_i。目标、梯度和配对可求和，但残差须先求和再平方，一般不能用 sum ||e_i||^2 代替 ||sum e_i||^2。反例：两个节点各有 J_i(x)=(x-1)^2/2，无约束，x=0。J=1、mu=2、e_1=e_2=-1，真实最优值0。正确下界为1-4/4=0，错误本地平方和会给出1-2/4=1/2。

安全替代是 ||sum e_i|| <= sum u_i，其中 u_i 是已核本地范数上界；或者 ||sum e_i||^2 <= m sum ||e_i||^2，不能漏掉 m。标量消息较小，但界一般更松，不能仅据此声称效率提升。


## 3. 延迟与数值误差

旧消息对应 x_i，Delta_i=x-x_i。固定目标的 Hessian 满足
\[
0\preceq A_i=\sum_{a\in I_i}w_ah_ah_a^\top+\lambda_i I\preceq L_iI,
\quad L_i=\lambda_i+\sum_{a\in I_i}w_a\|h_a\|^2.
\]
若 J_i(x_i) 在 [ell_i,u_i] 内，且 ||g_hat_i-grad J_i(x_i)|| <= eta_i，则
\[
\|\nabla J_i(x)-\widehat g_i\|\le
\rho_i=\eta_i+L_i\|\Delta_i\|.
\]
精确二次展开同时给出
\[
\ell_i+\widehat g_i^\top\Delta_i-\eta_i\|\Delta_i\|
\le J_i(x)\le
u_i+\widehat g_i^\top\Delta_i+\eta_i\|\Delta_i\|
+\tfrac12L_i\|\Delta_i\|^2.
\]
目标数据必须保持同一版本。特征或权重变化不能伪装成仅改变求值点。

若 ||a_i-K_i nu_i|| <= sigma_i，则取
\[
\widehat e=\sum_i(\widehat g_i+a_i),\quad
\rho=\sum_i(\rho_i+\sigma_i)
\quad\Longrightarrow\quad
\|e\|\le\|\widehat e\|+\rho.
\]
缺失节点不能默认贡献为零；允许省略时，须以其完整贡献的已证明界替代。

## 4. 有方向的聚合接口

若聚合器已核
\[
J(x)\in[J_L,J_U],\quad
\nu^\top(K^\top x-b)\ge T_L,\quad S\le S_U,\quad
\|e\|\le E_U,\quad 0<\mu_L\le\mu,
\]
则
\[
L_{\rm safe}=J_L+T_L-S_U-\frac{E_U^2}{2\mu_L}
\]
仍是全局下界。平方根、求和、点积和除法须维持方向，或使用已核精确整数/有理运算；普通 F64 算式本身不提供方向保证。

约束分量 t_j 在 [lower_j,upper_j] 时，配对下界逐项取：nu_j 非负用 nu_j*lower_j，否则用 nu_j*upper_j。可行性要求整个区间落入 [-epsilon_j,epsilon_j]，半径另行核验。等式需要确切零或 [0,0]；“区间包含零”不够。

可行性通过后才返回
\[
G_{\rm safe}=J_U-L_{\rm safe},\qquad
\|x-x_*\|^2\le2G_{\rm safe}/\mu_L.
\]
在上述前提下出现负 G_safe 应判定不一致，不能裁成零。

## 5. 实现前提与实测空缺

消息须绑定目标版本、候选 x 和旧点 x_i 身份、节点分片、lambda_i、nu_i、结果及误差界；分片去重、覆盖与版本一致性不能由向量求和替代。这里的梯度是固定二次目标的解析梯度，没有声称消除数学上的梯度或 PFT 伴随方程。

向量路线传 m*d 个数值，实际字节还取决于精度、编码、来源和失败记录。标量范数路线通信较小但界更松，可能增加迭代。已有 q224 精确传输没有建立通用压缩收益；本稿也没有新的网络、确认延迟或多运营商收益测量。

来源哈希和发送者签名绑定字节与身份，不能单独证明梯度或误差界数值正确。这些前提仍需可信执行或独立复核。HIA 可实现整数聚合和拒绝门，代码 verifier 也不能单独证明远端运营商确实执行了代码。

当前模型、候选、旧资格重放和物理分布式 worker 均为0。本稿明确可并发工作、必须保留的跨节点项及延迟误差的位置；独立 peer 的两项条件已补入；仍待有限新增资格、实际来源 adapter 和物理性能测量。
