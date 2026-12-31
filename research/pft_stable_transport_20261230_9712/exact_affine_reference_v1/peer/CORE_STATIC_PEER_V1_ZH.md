# 精确仿射提升核心：独立静态审阅 V1

## 结论与读取范围

接受固定核心快照的数学及实现范围；没有发现需要修改的实质阻断。完整审阅了 affine_contract.py（9383 B，dd5a40cff35c586a1c3b6a4f882fa310b3196c41cbf8fa6af4ac9d35fa65b060）、affine_linear.py（5686 B，6d66bd12659b6181f531ea0286e2b66e59f7cfffc2d083dd3796ad3d3a4dc1c2）、affine_lift.py（8116 B，9fc99cd72ce7923e35a8c8da1a020bfd196b9728f930888b726688a037366c20）及完整 API 文档 7fca63f6…。CORE_SOURCE_MANIFEST_V1.json 为777 B / ee5aba4f273ce03b997eee94c8fa75fde3bccc2b1737702b91ddee15ea7b5772。

最先读取的 contract/linear 当前稿与随后提供的不可变 snapshot 逐 SHA 相同；这里的判断只绑定上述字节。没有导入或执行核心、控制、模型、数组或求解器。作者 snapshot 明确 qualification/operator 尚未完成；本审阅不替它们准入，也不宣称性能或实际参数结果。

## 1. 对象、一般先验与完整方程

固定问题为：K∈Q^(d×m)，P,Y∈Q^(k×d)，B∈Q^(k×m)，最小化 ||X−P||F²/2，满足 XK=B。维数上限128/44/3和约束计数边界先于矩阵标量转换；bool、float、Decimal和数值库标量不被当作精确输入。显式dyadic也最终转为有界规范Fraction。

实现形成完整 G=KᵀK、q=B−PK、r=B−YK。physical_blocks对K的物理坐标行恰好覆盖一次，每块计算所有约束列对的内积，保留非对角交叉项；因此分块结果严格等于原Gram，并非约束列之间独立的平方和。

一次 solve_gram 同时处理 q+r 的2k个 RHS，最多6个。自由变量取零的解不必是最小范数dual，但任意两解相差ker(G)=ker(K)，故经K提升后的物理解相同。主入口得到 X*=P+ell* Kᵀ、C=z Kᵀ、Xbar=Y+C，分别满足最优提升和到可行集的最小修正意义。

每个 RHS 解都回代原G的每一行；随后 X* 和 Xbar 各自逐项检查全部原 XK=B。这两层复核没有只保留独立列，也没有用容差忽略被消元约束。

## 2. 秩退化和不可达

增广矩阵同时携带原G、全部RHS和行变换单位阵。所有枢轴、除法、消元均为精确Fraction，不用浮点秩或F64正交性。

零行出现非零RHS时，代码取对应行变换向量w，再直接核 wᵀG=0及wᵀrhs≠0，成功后才记录 witness 并抛UNREACHABLE_EXACT_CONSTRAINTS。因为G=KᵀK，这个原G左零向量同时满足Kw=0；若q与它配对非零，原等式确实不可达。预算失败不被冒充不可达证明。

rank0时无需特殊除零分支：G全零，可达RHS全零，free-zero解全零。因此最优解是P，而最小可行修正为0、repaired仍为Y。二者不能混同。任意B不在相应像空间均通过上述精确非零配对拒绝。

## 3. 修正、最优差距与共同dual

C是range(K)内唯一满足修正约束的向量，因此是最小范数修正；它并不自动删除Y−P已有的ker(Kᵀ)部分。一般先验下

    Xbar−X* = Pker(Kᵀ)(Y−P).

核心独立复核 ||C||²=Σ r·z 和 2[J(Xbar)−J(X*)]=||Xbar−X*||²，并核最优差距非负。一般P没有被偷换成零先验。

对于用户提供的任意共同dual ell，代码使用

    L(ell)=Σ q·ell − 1/2 Σ ellᵀGell.

线性项只计一次，完整Gram保留交叉项。它检查 L≤J(X*)，并在真正物理坐标分块上验证

    2[J(Xbar)−L] = Σblocks ||(Xbar−P−ell Kᵀ)_block||².

这要求相同ell对应同一对象；输入合同拒绝constraint-column轴、重叠或缺失的物理块。结果并不证明外部节点确实拥有这些物理片段，也不证明通信速度。

## 4. F32原字节残差

stored_f32必须是长度4kd的exact bytes，按little-endian解释，SHA匹配后逐word解码。有限F32以2^-149为共同单位：次正规单位为mantissa，正规单位为(2^23+mantissa)·2^(E−1)。E=255拒绝，符号精确作用于整数；负零原word另计数，但数学值为0。最大有限word解码的整数单位至多277 bits。

残差是真正存储值的 WK−B，用Fraction直接计算；没有用float32乘法或先将差重舍入。每个残差项都检查，即使先前已发现不等式也不短路剩余项。非零残差可以正常返回分析结果，但equalities_exact=false，最优gap字段为None；只有全部原等式精确成立时才计算非负feasible gap。

cast_relation_verified、native_output_verified及source_lineage_independently_verified均明确false。提供字节不能自动证明它来自某proposal的cast，或原生网络实现满足数学等式。典型边界3x=1的F32反例因此不会被精确核误判为可行。

## 5. 预算和部分失败

Work.start先记attempted，再判断1,500,000准入cap；只有准入成功才执行对应算式。算式返回后记returned，再检查规范Fraction位界并记validated。因此晚期位界失败保留已发生的返回，工作cap失败保留末次attempt而不执行该算式。

输入规范分子/分母上限2048 bits；结果32768 bits。它们不是所有临时Python整数的通用位界。dyadic的mantissa与绝对exponent分别有2048门，移位暂值可达4096 bits；两已准入结果的直接乘除或比较可涉及65536-bit整数，加减交叉分子可达65537 bits。API对此明确区分。Fraction内部约分、比较细节、hash、Python分配和序列化并未被工作账本声称为免费或全覆盖。

hash累计8 MiB前置检查；单个格式化片段本身受输入位界限制。stored hash/解码有专用attempted/returned/validated记录，bitmask等整数指令不等于全部进入Work计数。几何维数合法不保证通过位/工作cap。

主入口在有效空caller trace建立后，以try涵盖输入、数学及stored阶段；普通异常保留failed/completed0与partial work。非空或非exact dict的trace按合同在入口拒绝且不修改原值。进程被杀、内存不足而无法写dict及后续结果序列化成本仍须outer处理。

## 6. 不依赖执行的手算区分例

以下均为人工预期，不是本轮测试记录。

- 一般P：K=(1,0)ᵀ，P=(7,3)，B=2，Y=(5,8)。X*=(2,3)，C=(−3,0)，Xbar=(2,8)，J*=25/2，Jbar=25，gap=25/2，||C||²=9。
- rank0：K为2×2零矩阵，P=(2,−1)，B=(0,0)，Y=(7,3)。X*=P，C=0，Xbar=Y，J*=0，gap=41/2。B改(0,1)不可达。
- 奇异可达/不可达：K=(1,1)，P=0，B=(1,1)得到X*=1、J*=1/2；B=(1,0)存在原G左零见证，必须拒绝。
- 可行但非最优陈旧候选：K=(1,1)ᵀ、B=1、P=0、Y=(1,0)，修正0，Jbar=1/2而J*=1/4。
- arbitrary dual：K=I₂，P=(2,−1)，B=(3,4)，dual=(0,0)。任何Y修正后均为(3,4)，J*=13、exact optimum gap=0，但dual lower=0、primal-dual gap=13；两坐标block squares为(1,25)。
- F32原word0x3eaaaaab的实数值为11184811/33554432，因此3x−1=2^-25而不是0。即使某native乘法舍入成1，也不能改变本核equalities_exact=false。

另已交作者k=3、6 RHS的混合手算例：K=[[1,2],[1,2]]；P=[[0,0],[1,0],[-1,2]]；B=[[2,4],[3,6],[0,0]]；Y=[[0,0],[3,0],[1,1]]。X*=[[1,1],[2,1],[-3/2,3/2]]，C=[[1,1],[0,0],[-1,-1]]，Xbar=[[1,1],[3,0],[0,0]]，||C||²=4，J*=9/4、Jbar=11/2、gap=13/4。更改最后B行第二项为1应在完整RHS可达性验证中拒绝。

## 7. 接受边界与下一步

仅接受固定3模块及API的source-level结论。新的控制、资源操作器和资格freeze尚未在该快照中完成，本审阅没有读到它们；不能据此宣称64项或其他控制已通过。后续仍需独立审输入fixture预期、no-handle unknown成本、owned cleanup、完整终态、输入/源绑定和有界序列化。

本核求解的是给定精确有限矩阵的固定端点最小范数提升。没有重求概率目标，没有恢复未知模型权重，没有证明F32或native可行，也没有多机效率结果。0旧472重放，0新资格，0模型/数组执行。
