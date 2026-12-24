# 内部随机化 count16：保持同一 floor 中心的精确接线

版本2：版本1原字节保留（9228 B，SHA256 9a845ea2681a3d0c0903f4cc2dc5a9465579ebe0a5f86ff1ab348cfb45579a20）。本版仅增加§5.1的现有u32 ABI精确约分、最小16倍数分母证明和固定来源；原随机化、路径律与成本范围不变。

状态：理论与前瞻接口；不执行抽样、模型、资格、数值实验或HIA构建，不改冻结实现。查过既有量化文档：其主体是确定性LR的TV界，§8已要求rank条件均匀；本稿补相关随机舍入的具体接线，不主张新数学或新随机数发生器。

## 1. 构造、合法性与边缘

五个有限正F32词精确归一化为 \(p_i\)，\(\sum p_i=1\)。令
\[
x_i=11p_i,\quad a_i=\lfloor x_i\rfloor,\quad f_i=x_i-a_i,\quad
F_i=\sum_{j\le i}f_j,\quad F_0=0,\quad r=F_5=11-\sum_i a_i.
\]
因为 \(0\le f_i<1\)，整数 \(r\in\{0,1,2,3,4\}\)。取条件均匀 \(U\in[0,1)\)，定义
\[
b_i=\lfloor F_i+U\rfloor-\lfloor F_{i-1}+U\rfloor,\qquad
n_i=1+a_i+b_i. \tag{1}
\]
相邻自变量差为 \(f_i<1\)，故 \(b_i\in\{0,1\}\)；并且
\[
\sum_i b_i=\lfloor r+U\rfloor-\lfloor U\rfloor=r,\qquad
\sum_i n_i=5+(11-r)+r=16. \tag{2}
\]
所以每次都是合法正count16，\(1\le n_i\le12\)。这不是五个独立Bernoulli舍入；相关性保证逐次总和严格16。

任意实数t满足 \(E\lfloor t+U\rfloor=t\)，写成整数加小数即可验证。于是
\[
E b_i=f_i,\qquad E n_i=1+11p_i. \tag{3}
\]
再取给定历史及U后均匀的整数 \(V\in\{0,\ldots,15\}\)，按counts前缀区间选择动作A：
\[
\Pr(A=i\mid U,h)=n_i(U)/16,\qquad
\Pr(A=i\mid h)=\bar\pi_i(h):=1/16+(11/16)p_i(h). \tag{4}
\]
相对于同状态的精确F32中心，确定性LR偏差被消除；不表示当前F64 softmax训练核与它逐字相同。

## 2. Fresh条件与整条实际反馈路径律

令 \(\mathcal F_t\) 含决策前全部物理/隐藏过去及过去随机量；actor仍只读声明的公开输入。要求：
- \(U_t\mid\mathcal F_t\) 均匀；\(V_t\mid(\mathcal F_t,U_t)\) 均匀0..15。
- 给定公开状态和所选动作，物理创新/输出/decoded feedback核与参考控制器相同，不受本次U/V未声明地影响。
- 后继state、actor、奖励及偏好clock不读取U/V/随机counts作为新信息；只通过动作与原物理结果传播。
- 合法支持、终止和预算规则相同。

fresh指条件分布，不强制某种发生器调用方式；未使用过且相互独立的预分配随机量也可满足。仅边缘均匀不够；只在public state条件下均匀也不足以排除与隐藏context/未来物理结果的相关性。

**命题及证明。** 参考控制器在每个实际decoded-feedback状态使用 \(\bar\pi(h)\)。式(4)给出同一动作条件核，后续物理核相同；根分布相同，逐步归纳即得公开历史、动作、实际输出/反馈、state与终止的联合律相同，STOP后吸收。比较对象是“连续中心+实际codec反馈”，不是soft-feedback训练树。

以下为精确代数反例，未运行抽样：
1. **全程重用U。** 两次均取 \(p_i=1/5\)，\(n_0=4\) 的概率为 \(1/5\)，否则为3。即使V各次fresh，两次都选非STOP动作0的概率为 \(E(n_0^2)/256=13/320\)，而fresh正确律为 \(1/25\)。
2. **U、V各自均匀却相关。** uniform p下令 \(V=\lfloor16U\rfloor\)。此构造 \(n_0=4\) 恰在 \(U\in[4/5,1)\)，所以动作0概率为 \(3/16\)，不是 \(1/5\)。
3. **重用V。** \(p=(3,2,2,2,2)/11\) 给恒定counts \((4,3,3,3,3)\)，U无影响；两次重用V使两次动作0概率 \(1/4\)，fresh时为 \(1/16\)。

## 3. NDU保持原信息图，不新增量化阶段

U是内部实现变量，不增加actor或utility节点。固定净回报R时，
\[
E_{U,V}e^{-\kappa R(A)}
=\sum_i\bar\pi_i\,E[e^{-\kappa R}\mid A=i]. \tag{5}
\]
因此terminal CE、每context conditional CE、固定先验下pooled CE分别等于参考中心；mean与pooled本来的区别仍保留。

一般有限DAG中，只要公开信息图、条件物理核、奖励、\(c,\gamma,\beta,\kappa\)及clock合同相同，每个原节点的聚合输入分布相同，反拓扑归纳给相同recursive值。不需风险clock兼容，因为没有把递归展平为终端CE。

不能用 \(\sum_jw_j C_\kappa(n^{(j)}/16,R)\) 代替 \(C_\kappa(\sum_jw_jn^{(j)}/16,R)\)：前者通常不同，\(\kappa>0\)时由−log凸性不小于后者。抽一次count表后将它当完整控制律评分也不等于式(5)。把U揭示为新增偏好阶段、采用不同风险参数或据此调整未来actor，都改变了合同。

policy-dependent reward（如log-policy项）须使用与参考一致的边缘 \(\bar\pi\)，不能默默换成条件 \(n(U)/16\)。一般递归只有终端边缘相同、条件信息图不同，仍不足以保持值。

## 4. 至多五个精确有理区间，无需随机实验

F32词精确归一化后 \(p_i,f_i,F_i\) 都是有理数。U的内部断点仅可能为
\[
t_i=(-F_i)\bmod1,\quad i=1,\ldots,4.
\]
去掉0、去重排序并加入0/1，至多五个半开区间；每段counts恒定，权重恰为长度。floor在端点取右侧值，连续U下这些端点零质量。可直接枚举段、counts和精确权重，核权重和1及 \(\sum_jw_jn_i^{(j)}=1+11p_i\)。uniform p对应五种“一个4、四个3”的等权混合。

明确u64域可取五个原F32词 \(p_i^{raw}\in[2^{-16},1]\)：
\[
N_i=p_i^{raw}2^{39}\in\mathbb N,\quad N_i\le2^{39},\quad
S=\sum_iN_i\le5\cdot2^{39},\quad p_i=N_i/S.
\]
该域内全部F32词是 \(2^{-39}\) 的整数倍。用bits拆解时，指数域 \(e\in[111,127]\)，
\(N_i=(2^{23}+\text{fraction bits})2^{e-111}\)，无需近似浮点归一化。

令 \(a_i=\lfloor11N_i/S\rfloor,\ d_i=11N_i-Sa_i,\ P_i=\sum_{j\le i}d_j\)，则 \(P_5=rS\)。fresh整数 \(u\) 条件均匀于 \(0,\ldots,S-1\) 可精确替代连续U：
\[
b_i=\lfloor(P_i+u)/S\rfloor-\lfloor(P_{i-1}+u)/S\rfloor. \tag{6}
\]
写 \(P=qS+d\)，离散平均floor为 \(q+d/S\)，故期望证明不变。所有断点落在 \(1/S\) 格；整数区间宽度除S就是精确混合权重。

共同分母计算中，\(11N_i<2^{43}\)、\(P_i\le4S\)、\(P_i+u<5S<2^{44}\)，counts加权区间和亦有界，相关加乘均小于 \(2^{48}\)。这不涵盖任意generic Fraction的交叉相乘，也不是已有HIA u64资格。实际概率仍须通过新域门，不能把观察范围称为程序全域证明。

## 5. 更简单的等价路线与HIA类型

直接共同分母策略同样精确：
\[
q_i=S+11N_i,\quad M=16S,\quad \sum_iq_i=M,\quad q_i\ge M/16. \tag{7}
\]
本域 \(q_i\le2^{43},M<2^{46}\)。runtime/ABI若能接纳，直接以一个条件均匀rank选择q即可，无需两阶段随机量化。约分后也须满足原ABI的总量/floor约定；u64数学范围不等于旧u32接口已准入。

randomized count16只是保留最终16-rank ABI的适配选择，不自动更快。最小逻辑类型为：
- ExactPolicyWords：原F32词、公开state/model/source绑定及确切归一化。
- CountMixture：S、至多五个整数区间宽度与合法n5；同public key须同混合，不要求每次所抽counts相同。
- DrawInputs：\(u<S,v<16\) 以及第2节的条件分布合同；不在此实现或声称已有合格随机数发生器。
- IntegerSelect：按已冻结HIA实际ABI选择给定n5和rank v。旧kernel证明只覆盖确定性选择，不覆盖新混合、u来源或条件独立性。

当前actual consumer的同key检查及保存格式假定确定counts，不能直接注入随机n并继承旧PASS。新profile记录完整混合或有理边缘核；完整树评价精确积分内部随机量。saved actual树的精确F32中心评价可作为这个新合同的理想边缘值，不是随机控制器已经运行的证据。

## 5.1 接入现有u32 ABI：精确约分与最小分母

现有ABI要求 \(16\le M\le2^{32}-16\)、\(16\mid M\)，五个u32质量之和为M且 \(16q_i\ge M\)。未约分的 \(16S\) 过大不等于不能接入。先令
\[
g=\gcd(N_0,\ldots,N_4),\quad N_i'=N_i/g,\quad
S'=\sum_iN_i',\quad q_i=S'+11N_i'.
\]
再取
\[
d=\gcd(S',q_0,\ldots,q_4),\quad
T=S'/d,\quad q_i^*=q_i/d,\quad M^*=16T. \tag{8}
\]
于是 \(q_i^*/M^*=\bar\pi_i\)、\(\sum_iq_i^*=M^*\)、\(q_i^*\ge T=M^*/16\)，全部精确。

**最小16倍数分母。** 任意 \(M=16L\) 精确表示同一律，须 \(S'\mid Lq_i\) 对所有i成立。由d的Bézout表示，\(S'\mid Ld\)，故 \(T=S'/d\mid L\)。反之 \(L=T\) 时 \(Lq_i/S'=q_i/d\) 全为整数。因此 \(M^*\) 最小，其它允许分母是它的整数倍；若它超过ABI上界，该律在此ABI内确实无精确表示，应拒绝而非近似。

第一次约分后 \(\gcd(N_i')=1\)，故 \(d=\gcd(S',11)\in\{1,11\}\)。第二因子不总为1：原F32权重 \((3/4,1/2,1/2,1/2,1/2)\) 给 \(N'=(3,2,2,2,2),S'=11\)，最终counts \((4,3,3,3,3)\)、\(M^*=16\)，而第一次约分仅给176。五个词全同则 \(N_i'=1,S'=5\)，最小16倍数分母是80，不是16。

**同binade充分准入界。** 五个正normal F32词处于同一binade时，有共同二进制尺度，24位有效整数均不大于 \(2^{24}-1\)。gcd至少去掉该尺度，因此
\[
N_i'\le2^{24}-1,\quad
M^*\le16S'\le80(2^{24}-1)<2^{32}-16. \tag{9}
\]
约0.2的词属于指数−3 binade，Q39共同因子至少 \(2^{13}\)。这是核同binade后的充分保证，不是整个 \([2^{-16},1]^5\) 都可接u32；跨binade且gcd为1的合法generic输入可超cap。最终一律检查实际 \(M^*\) 和完整counts/rank合同，同binade不是必要条件。

符合门槛的 \(q^*,M^*\) 可交既有整数选择核，无需新HIA算法；host精确适配器仍须功能验证及原件绑定，原F32身份不能因约分而丢失。当前参考为commit c4932549a8697c88e5d56c99d8e0ad476a3a4d2c下的 [integer_policy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4932549a8697c88e5d56c99d8e0ad476a3a4d2c/research/ndu_natural_hia_quantization_20261223/integer_policy.py)，Git blob aa78f9ff7953680775f1883a99f759ae3ecb555e；[HIA v4结果/范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4932549a8697c88e5d56c99d8e0ad476a3a4d2c/research/ndu_natural_hia_quantization_20261223/hia_v4_results/RESULTS_ZH.md)所引用原证明源码commit为1a6622e368982ae4a9cec2a73a05572f1bb710c4。本稿不重跑其473工作负载，也不把host源码审阅当新native证明。


## 6. 未修复项与资源成本

这里只消除同一F32中心的策略取整偏差。当前训练的F64概率、soft feedback、normalized loss及配对校正仍与actual codec合同不同；text/PCM/像素随参数的跳变、actor信息瓶颈和有界logits、共享参数可实现性、训练外泛化均未解决。不能据此推导代理改善、内容提升或生成器学习闭合。

精确归一化、区间构造、u/v取值及日志都有额外成本。若预算、clock、真实净回报或未来actor观察这些成本，成本增广核须重新比较；同媒体动作律不表示净NDU/耗时相同。固定研究价格的等价不证明免费、加速或资源可行。

## 来源与范围

- 既有量化推导：research/ndu_natural_hia_quantization_20261223/DERIVATION_ZH.md，SHA256 673c2e4ca01cd301e93db42858384f4338b59bb5ad7d2b3407a96065ee5929ff；确定性LR误差与条件均匀rank边界。
- 原integer_policy，neural_media_tree.py：ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179。
- 同中心soft图，stateful_recursive.py：ae0f4946df5082d0635de014abbf7216a1cfd6713086fa4f8b783540a9754c42。
- [soft→actual误差](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c58b463e15e2c41248dde459b94deeb02bd32cb/research/ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md)；[固定实际控制边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8745fed36eabf6e9afb19a73b581b76c17e4e92/research/ndu_fixed_actual_control_20261223/FIXED_ACTUAL_CONTROL_ZH.md)。

这是既有相关/系统随机舍入思想的具体有限接口证明。未执行本文构造、随机源、数值枚举、HIA构建或新实验；未对本轮结果新增重算或选择。
