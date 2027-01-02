# 非零末层共同方向与有理曲率：独立静态复核

2027-01-02。结论：在下述精确实数、固定特征和有效位置条件下，所审稿的导数、曲率、几何上界及存储误差预算均正确；未发现阻止其作为纯数学文件发表的确定性错误。本次未读取任何权重、H、音频、OOF 数组，未构造头、计算经验矩、运行模型或改变既有三端点协议。

## 1. 被审原件

- 文件：M02_Nonzero_Readout_Common_Direction_And_Rational_Curvature_20270102_446d_ZH.md
- 绝对路径：/tmp/chain446d-m02-nonzero-baseline-theorem-v1/M02_Nonzero_Readout_Common_Direction_And_Rational_Curvature_20270102_446d_ZH.md
- 4,162 字节；SHA256：5a760e107437db67af5ed800e5555619845efcf81a32f6a0057a92ac7e57f612。

前提包括：每组非空、每行有效位置数 n_i>0，目标及 tanh 输出位于 [-1,1]，特征和 mask 沿参数直线不变；beta∈[0,1/4]，其他模态保持不变且质量支持 [-4,0]。隐藏 tanh 加 bias 的 65 维 trace 简化还需要全部特征坐标绝对值≤1。这里的输出及导数是实数函数，不是已取得误差证书的机器 tanh。

## 2. 导数与两个有理常数

对 q=−(t−p)^2/2、p=tanh(Theta_j x)、u=D_j x：

q'=(t−p)(1−p²)u，
q''=(1−p²)(3p²−2pt−1)u²。

令 v=|p|。最坏目标符号给 q''/u²≥−(1−v²)(1+2v−3v²)。在 v∈[0,1/3]，余项 v³(3v−2)≤0，所以该乘积≤1+2v−4v²≤5/4。在 v∈[1/3,1]，两个非负因子分别≤8/9 与 4/3，乘积≤32/27<5/4。两段推导有效，无需数值寻优。

同时 |(t−p)(1−p²)|≤(1−v)(1+v)²≤32/27；平方并对有效位置作 Cauchy 得 |S_i'|²≤(1024/729)Q_i，且 S_i''≥−5Q_i/4。

## 3. F 的曲率与角点量词

写 theta=beta/sqrt(1+VarY)、a=1+theta EY−theta Y。完整二阶恒等式为：

F''=E[aY'']−theta Var(Y')+beta Cov(Y,Y')²/(1+VarY)^(3/2)。

在 Y∈[-4,0] 上，0≤a≤K=1+4beta。丢弃最后非负项，以 Var(Y')≤E(Y'²)、theta≤beta 求下界，即得：

F''≥−[5K/4+(1024/729)beta] m sum_g pi_g Q_g(D)。

因此 kappa=5/4+(4669/729)beta 的算术与积分所得二分之一曲率系数均正确。m=0 时收益下界为零。

G_gc 的求和必须保持全文明确的分母 |g|；无效 j 贡献零，不能改成仅有效行的条件均值。给定实际 mu、theta 时，F'(0)是这些角点方向内积的凸组合，故 m min_gc<G_gc,D> 是有效下界。

“存在严格共同方向当且仅当 0 不在 conv{G_gc}”应明确解释为：存在 D 使 gamma(D)=min_gc<G_gc,D>>0，即对列出的全部角点同时严格为正。该有限集合的严格分离与最小范数投影结论正确。由于统一 mu/theta 矩形可能包含实际混合无法同时实现的角点，不能将该充要条件扩展成“实际混合族存在共同正导数”的必要条件；稿件最后关于 0 在凸包不否定有限非线性跃迁的限制仍需保留。建议在原句补上“即 gamma(D)>0”，这是量词澄清，不改变证明或实际候选。

## 4. PSD、trace、步长与误差

M_gj 为非负权重外积和，因此半正定。精确恒等式 Q_g(D)=sum_j D_j M_gj D_j^T 正确。每个 M_gj 的最大特征值不超过其 trace，且其 trace 不超过整个组 mean_i(||x_i||²/n_i)；于是全文给出的 L_upper 和 65 max_g mean_i(1/n_i) 均为保守上界。这里不是把全部 4096 个矩阵的 trace 再相加。

由 Q_g(D)≤L_upper||D||² 与二阶积分得到：
Delta F_ideal≥m[alpha gamma_lower−kappa L_upper R_D alpha²/2]。
gamma_lower>0 且分母正时 alpha=gamma_lower/(kappa L_upper R_D) 的收益式正确。零方向、零一阶下界和退化分母均不能进入该除法。

若实际存储参数相对理想终点的 Frobenius 误差≤delta，则 tanh 的实数 1-Lipschitz 性与 |t−p|≤2 给每组质量平均 L1 误差≤2 sqrt(L_upper) delta。再用 F 在支持 [-4,0] 上的 K-Lipschitz 界，得到损失≤2 K m sqrt(L_upper) delta。原、新端实际质量相对其对应实数存储头的 eta0、eta1 必须各自覆盖，故减去 K m(eta0+eta1) 正确。

近似 G 的 epsilon||D|| 项有效；机器内积、范数与根号的求值误差仍必须向外覆盖。不能把近似 Gram、FW 迭代数或 dtype 当作 gamma 的证明。原稿保留 gamma_lower/L_upper/R_D/delta/eta0/eta1 全为 null，边界正确。

## 5. 资格与本次动作

这是固定末层参数路径的条件定理，不是新的拟合、实验、完整 Torch 运行或总体收益证明。原 original/zero/FW 三端点 54 批、432 条前向仍只是既定协议，本审阅不授权执行或改变任何端点。既有正负实际、外部数据接触状态、独立抽样要求、实际费用与其他模态不变条件继续保留。

本报告只作手工代数和原文静态核对；经验量计算=0，数组读取=0，模型调用=0，H/Cloud 调用=0。除上述角点量词澄清外，无需修改常数或公式。
