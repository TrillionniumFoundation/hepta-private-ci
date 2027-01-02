# Gaussian 参数场的有界 dyadic 区间参考

日期：2027-01-02。独立候选规范 v1；首次科学执行尚未开始。本文不修改既有 Chain Stage1 或其实际 math.exp 参考语义。

## 1. 目标与输入对象

已有参数场使用理想实数 Gaussian 函数。某台机器的 math.exp 返回值可以定义一个有限参考，但未自动给出另一平台同值，也不是对理想 exp 的严格误差包围。
本规范给出一个只用整数与 Fraction 的参考，输出理想 Gaussian gates、条件读出和当前 counts 的有理上下界。

固定输入：

- basis 数 K<=64，输入维度 d<=32，类别数 V<=32，统计行数 N<=256；
- centers、正 masses、正 width、严格正 coefficients、查询向量、非负样本权重；
- 每个标量是精确 dyadic Fraction，分子与分母各不超过256位；
- 本规范包围的是这些已保存 dyadic 输入所定义的场；不把原连续输入默认为精确已知。

记 d_j=||x-c_j||²/(2w)，d_*=min_j d_j，q_j=a_j exp(-(d_j-d_*))。
要求每个差 d_j-d_* <=2^16；超出即拒绝该有界profile。共同平移消去了原 exp 的巨大共同尺度，且至少一个指数因子精确等于1。
距离和差均由 Fraction 精确计算。受检查的有理运算结果限制8192位；运算内部临时整数和网格整数另由输入及固定常数界定，超限不降级为浮点。

精确simplex系数行下，原解析语义读出为 R_v=Σ_j q_j B_jv / Σ_j q_j。
模块同时能核验非unit的已保存正系数，所报告的归一化条件读出明确为
Rbar_v=Σ_j q_j B_jv / Σ_j q_j s_j，s_j=Σ_v B_jv。
标签y的responsibility始终是 r_jy=q_j B_jy / Σ_l q_l B_ly。

非unit行时不能把Rbar直接等同于原raw FBSDE场。重新定义同类场须使用masses a_j s_j、行系数B_j/s_j，并重绑定控制漂移和Z。
精确simplex上的凸目标、gap和有限停止定理，不能在省略行质量项的情况下直接套到非unit条件读出。

## 2. exp 的全有理包围

固定D=2^192。独立exp API的z可为一般精确Fraction，受8192位结果检查约束，且0<=z<=2^16；256位dyadic限制适用于场、查询和权重输入。
z=0返回[1,1]。否则选最小非负整数k，使u=z/2^k<=1/2，必有k<=17。
用整数除法构造u_L=floor(Du)/D、u_U=ceil(Du)/D，满足0<=u_L<=u<=u_U<=1/2。

只展开正项级数e^u=Σ_{n>=0}u^n/n!，避免交错项消减。
设t_n=u^n/n!。以D为分母保存整数上下端点T_n^-、T_n^+，初始化T_0^-=T_0^+=D，递推

T_n^-=floor(T_{n-1}^- * U_L/(D n)),
T_n^+=ceil(T_{n-1}^+ * U_U/(D n))，

其中U_L=D u_L、U_U=D u_U。
归纳得到T_n^-/D <=t_n<=T_n^+/D。求和是整数精确加法。

固定部分和到m=48，再向上计算第49项T_49^+。
所有之后项之比不超过1/2，所以余项满足

Σ_{n>=49}t_n <=2t_49 <=2T_49^+/D。

因此S_L=(Σ_{n=0}^{48}T_n^-)/D <=e^u<=
S_U=(Σ_{n=0}^{48}T_n^+ +2T_49^+)/D。
取倒数得到1/S_U <=e^-u<=1/S_L，分别向下/向上量化到D网格，然后重复k次向外平方。

若0<=L<=e^-v<=U<=1，下一次返回
floor(DL²)/D、min(1,ceil(DU²)/D)，仍包围e^-2v。
最后得到e^-z的严格有理区间。上端截到1使用已知解析事实e^-z<=1；没有截掉可能真值。

证明不调用math.exp、Decimal.exp、随机采样或浮点误差猜测。
固定48项不意味着每个结果都正确舍入到192位；输出是可靠包围，宽度按实际区间保存。
很小的正指数值允许得到[0,2^-192]；下端为0不是宣称解析概率为0。

## 3. 正归一化与 counts

若每个正q_j被[l_j,u_j]包围，且S_L=Σl_j>0，则

l_j/Σu_l <=q_j/Σq_l <=u_j/Σl_l。

左右端分别向外量化到D网格。上端可截到1，因为目标是非负向量归一化后的分量。
最小距离锚点有精确指数1；mass严格正，responsibility又乘严格正B，因此本模块的分母下界保持正。扩展到零系数须重新处理该条件。

读出先包围每类Σq_j B_jv，再对类别向量归一化；responsibility先包围q_j B_jy，再对basis归一化。
相同变量造成的区间依赖只会使包围变宽，不改变包含关系；本规范不以独立性缩窄区间。

原始权重w_i>=0时，C_jv=Σ_i w_i 1[y_i=v]r_ij。
逐项乘权重后精确相加上下端，得到raw counts区间；W=Σw_i也精确计算。
W>0时最后仅以同一W除上下端；W=0时raw为零、mean未定义、状态为zero_weight。
零权重行仍核验形状、标签和输入数值域，但不计算无用Gaussian。

raw区间可按既定、完整、不相交分片精确相加，再除全局W。
相加不认证样本来源，也不自动检测重复；task/partition仍由上层合同绑定。
相同源代码、输入和profile使用固定循环与整数运算，不依赖CPU libm舍入。结果身份、来源和原生执行资格仍须另行绑定。

## 4. 保存 producer counts 的误差接口

producer保存点值Ctilde_jv，独立reference得到[L_jv,U_jv]，定义

e_jv=max(|Ctilde_jv-L_jv|,|Ctilde_jv-U_jv|)，E=Σ_jv e_jv。

真实reference counts到保存点值的L1误差不超过E。
费用由已核输入和区间算出，不能由producer自报更小epsilon。raw与mean误差通过同一正W转换。
W=0不能除，也不能用空训练取得有用性结论。

cache误差或原输入编码误差须按对应已证传播关系另加；这里的exp区间只负责固定保存输入上的求值。
E可供当前gap或条件NLL区间模块使用；已有模块的尺寸、整数、位数上限各自保留，可表达接口不等于完成集成。

## 5. 数学完整性与执行预算

gaussian_dyadic_reference.py仅依赖标准库。公开API为exp_negative_bounds、reference_row、reference_counts和无损to_record。
typed Fraction/tuple输入不包含文件、网络、权重加载或模型调用。

固定precision=192、degree=48、max_squarings=17、max_argument=65536。
工作计数区分input_value、rational_operation、grid_round、argument_halving、positive_taylor_term、positive_taylor_tail、reciprocal_grid、outward_square。
预算不超过2,000,000个声明工作单元，超限为ReferenceRefusal。这不是Python指令数、FLOP、能耗或共识信用。
输入和通用有理中间量位数检查、维度上限共同限制计算；舍入辅助的有界整数乘法也纳入真实进程成本。

counts主要工作O(NKd+NK(48+17))，不形成完整词表向量；完整单行读出另有O(KV)求和。
basis存储O(K(d+V))，raw矩阵O(KV)。encoder、扫描、通信、迭代与存储仍须计费。

typed API不是网络解析器。wire接入须在构造Fraction前限制payload、整数文本长度和数组数量，并由执行器独占预算状态，不能让调用方替换预算或源码。
目前完成源码和证明准备；没有声明HIA机器码、跨运营商执行、支付或共识计费资格。

## 6. 首次验证的冻结要求

固定验证至少覆盖：

1. z=0、网格附近、最大z、低预算拒绝、非法输入和超域；
2. 预定独立高精度对照；检查代码，不替代全域包含证明；
3. 零/重复中心、dyadic质量、非unit正行的真实归一化；
4. raw/mean counts、零权重和分片精确合并；
5. 当前候选身份、全部成功/拒绝调用账本、总wall/CPU和峰值内存。

首次执行前冻结源摘要、fixtures、容差和预算，随后保存结果与原输出。
若出现失败，保留原失败及原因；修订使用新版本，不把调参后结果冒称原版本通过。

