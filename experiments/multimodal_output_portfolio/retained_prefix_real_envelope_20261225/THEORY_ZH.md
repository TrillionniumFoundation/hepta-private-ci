# 保留实际前缀之后的实数动力学包络

## 1. 本片严格限定的对象

本片不是再次训练，也不调用既有 QVI、encoder、decoder 或 adjoint。输入仅为已经完成的 fit16 阶段所保存的实际初态 boundary 字、encoded5、冻结 head/actor 和完整联合目标 law。所有这些有限 binary64 字按精确 dyadic 有理数解释；从这个给定前缀开始，后续动力学、读出、输出头、actor 和 scalar utility 按实数公式定义。它不是从原输入重新按实数 encoder 算出的前缀，也不是原 NumPy/F64 执行的完整包围。

分析类仍对应冻结的 78 个自由坐标：body[0:68] 与两个五维 driver_raw；body[68:76]、encoder、initial adapter、head、actor 与目标 law 固定。只要求候选满足旧物理有效性条件；包络通过放宽后续边界的可达集合覆盖整个有效类，不需要枚举这些参数或求导。所有 context 共用参数的约束也被放宽，因此下界可能较宽。

目标概率的原字精确和不必为1。本对象明确取 alpha_s=w_s/sum(w)，保留同一原子中的 label 和 image，不把两种目标边际独立化。这个有限声明 law 不是学习到的真实后验。它沿当前物理树各节点不变：当前内部创新依赖可见生成状态而不向策略提供额外隐藏目标信息。此包络不覆盖另一个具有真实目标观测、逐节点 Bayes 更新的研究合同。

常数 LOW、已解析 SPAN、DT、PRICE 和 margin 的实际字列于 SOURCE_ABI_METADATA.json。尤其 SPAN 是旧源的 F64 常数减法结果，不将其替换为两个字的精确差。relaxation=3/2、eta=4。margin 使用原1e-10的 binary64 字，但这里比较实数 C_Emit+margin，不冒称已包围旧程序那一次舍入后的接受阈值。

## 2. 边界盒覆盖真实有限步算子

令 l=LOW、s=SPAN>0、d=DT>0、lambda=3/2，k=d*lambda∈(0,1)。每次有效更新满足 b'=(1-k)b+k*t，其中 t=l+s*sigmoid(raw)∈[l,l+s]。active、age、escape、phase、reset 和 driver 如何影响 raw，都不改变这个值域。此处复用旧离散算子的真实 boundary 更新，而不是把 generic tanh body 当作 Hepta。

给定初始实际 boundary 字 b0，实数读出 r0=2(b0-l)/s-1。令 rho_t=(1-k)^t，则逐步归纳得到

r_t ∈ [rho_t*r0-(1-rho_t), rho_t*r0+(1-rho_t)]。

该式不要求前缀字精确落在理想闭区间，因此不把带原 validator 容差的初态偷偷裁回[-1,1]。程序对 r0 的除法及上述盒端点都向外取整，取 t=16和32。中间 400-state 不用重算；因此这里没有连续化400物理的结论。

## 3. 固定头的共同概率多面体与联合目标矩

对每个边界盒，输出头 logits 是精确字权重的 affine 形式。token y 的概率写成

p_y = 1 / (1 + sum_{k≠y} exp((W_k-W_y)^T r + h_k-h_y))。

直接求每个对比 affine 的盒极值，避免先把两个独立 logit 盒相减造成额外放宽。得到各坐标下、上界后仍要求同一 p 满足 sum p=1。missing32 的连续像素区间来自对应 affine 的 sigmoid；visible32 保留输入字。本对象不执行PNG/uint8量化，也不把它等同于另一真实codec合同。

对每个完整目标原子 s，像素盒到目标图的逐坐标平方距离给 MSE_s 的下界，全部64像素均在定义中。令 chi=1-exp(-2)，选取包含运算给出的上界 chi_plus<1，且

a_s_minus ≤ alpha_s exp[-2(1-MSE_s)]。

用同一组 a_s_minus 定义 B=sum_s a_s_minus、A_y=sum_{s:label_s=y} a_s_minus。因为每项 token 因子1-chi*p_y非负，联合 terminal moment 满足

M ≥ B - chi_plus * max_{p in P} sum_y A_y p_y = L > 0。

不能改成不相关的 B_minus−chi_plus*A_plus。有限 P 是由坐标上下界与共同 simplex 组成的多面体。精确最大化先填各下界，再按 A 降序、固定索引打破平局填剩余质量。若 A_i>A_j、i未满且j在下界之上，转移正质量 j→i 增加目标；交换论证证明该贪心取得最大值。程序保存排序、完整最优概率与精确有理目标值。它不是把某个浮点可行解当作最大化上界。

根状态固定，程序还直接对完整 joint target/token 和式求上下区间，为固定 Emit3 提供 moment 上界。保存的机器 outputs、token probabilities、terminal CE 不充当此实数头的值；它们不被解码使用。

## 4. 动态费用与全局 pooled CE

actor 的合法输入为该节点 readout8、固定 encoded5、generation/2 与 remaining/40；generation0/1的末坐标分别为39/40和21/40。这里的分数按实数解释，不用实际 F64 clock 字暗中替换。停止概率 q=1/16+(13/16)*softmax(logits)_Emit 的包含区间由同一对比方法得到。generation2强制Emit，但原收费不减。

令 P 为PRICE的精确字。三个深度的累计动态费用为4P、22P、40P，分别包括 encoder、每次 controller、创新调用、16tick refinement 与输出头；独立直接 Emit 旁路为3P。令 T_d=exp(4P*work_d)*L_d，所有乘法与 exp 下端方向保持。

对depth1停止区间[q1_minus,q1_plus]，计算

H1=min_{q在两个端点} {q*T1+(1-q)*T2}。

再对根停止区间取 Z_i_lower=min_q {q*T0+(1-q)*H1}。此函数对q线性，所以端点覆盖区间极小值。动作A/B和正负创新只决定进入哪个后继；每一个可能后继都被同一相应深度盒覆盖，因此对任何归一化后继 law 求均值仍不小于H1。不删除名义稀有路径，也不只取某个最坏端点的概率支持。逐深度使用累计费用，没有再次扣根费。

全局 Z_lower=mean_i Z_i_lower，而不是mean conditional CE。固定 Emit 的 Z_Emit_upper 来自各根 joint moment 上界与3P费用。只有严格满足

Z_lower > upper(exp(-4*margin)*Z_Emit)

才输出 excluded_real_profile。若区间合法但不严格，输出 not_excluded；这不证明存在可行参数。输入、资源或算术合同失败则 invalid_or_incomplete。显示的 CE 上界是 -log(Z_lower)/4 的包含区间上端，不用显示小数代替最终有理比较。

## 5. 不依赖 libm 的超越函数包含

所有核心端点是 Fraction，基本操作完成后分别向下/上投影到2^-96网格。正有理 exp(x) 先将 |x|除以2，直到t≤1/2。固定 N=32：S_N=sum_{j=0}^N t^j/j!，第一个遗漏项a=t^(N+1)/(N+1)!，其余项比值不大于t/(N+2)，所以

S_N ≤ exp(t) ≤ S_N+a/(1-t/(N+2))。

重复区间平方还原；负x取倒数，方向相反。范围固定|x|≤512，超出立即invalid，不放宽上限或截断成近似值。很小正值的下端可能是0；它仍是合法包含下界。若随后需要除以该区间而不能证明正性，改用等价的反号exp分支；若必须的正除数仍得不到则失败，不填一个经验epsilon。

log先精确提出2的整数幂，使m∈[1,2)。令y=(m-1)/(m+1)∈[0,1/3]，固定40个奇次项。未计部分不超过2*y^81/[81*(1-y²)]，因此给出严格上下端。整数倍log2及加法也向外取整。需进入下一已检查算子或区间输出的有理数超过16384位、计数超过2000000个声明的区间操作或16000次超越调用，都停止并保留invalid结果。构造有理数时的底层临时整数可以更宽；该检查不是Python整数内存的硬上限。计数是可审查的抽象工作账本，不是整数乘法条数、MAC、FLOPs或硬件成本证明。

固定资格使用另外实现的直接128项exp级数、192项交错log(1+x)级数和有界simplex全部顶点枚举。它们是独立有限对照，不是实数包含证明的替代。运行前不读fit数组，也不靠运行结果挑精度、病例、阈值或预算。

## 6. 解释结论与剩余机器误差桥

本包络同时放宽了不同时间/样本共享参数、边界真实可达相关性、像素最优与token最优的相关性、actor概率与终端质量相关性。方向均安全，但任一项都可能导致not_excluded。失败恢复搜索与一个未排除的宽包络仍不能区分优化器未找到、包络太松或真实类不可行。

即使得出 excluded_real_profile，原 NumPy 的 FMA/BLAS归约、sigmoid/exp/log、概率质量误差、copy/费用/score舍入仍未由此覆盖。原完整 outward 证明给出的这些条件尚须逐项成立，才可升级为机器执行排除。本程序始终输出 machine_enclosure=not_established，不生成机器排除结论。

来源：冻结外部可行性源及输入 pin [3f7b3450](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3f7b3450a43544e44a2bde86a1a76c3eb901e816)；条件式机器桥和真实字常数说明 [377b5a65](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/377b5a654cb910c1fc79fecbcdfc18c0cd4aebeb/experiments/multimodal_output_portfolio/frozen_head_outward_enclosure_20261225)。具体上游源码逐字SHA见SOURCE_ABI_METADATA。没有把本片认作原项目首次出现边界不变量，也不引用任何未运行资格为通过。
