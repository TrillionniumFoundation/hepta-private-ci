# 反馈不变的 head 方向、整数改善事件与共同可行性的充分条件

本稿是新的受限方法论；不改已执行R3的48基、代理、单LP或原三λ菜单。没有生成新参数，也没有证明当前存在θF。THEORY_ZH.md的原θ0球、四保护块、96门和量词全部沿用。

## 1. 一个不依赖JwB近似的路由不变命题

考虑候选只改非文字head1/2/3的权重/偏置。adapter、flow1/2、policy、text head全字不变；相同输入、CPU数值环境、确定性原算子。另要求每个context的8个首次refine输出，经原feedback后实际传给advance的16个F32词，与锚点对应词逐字相同。

则：
1. protected adapter给出相同h0和persistent text memory。
2. 根policy输入/权重完全相同，根5个raw词相同。
3. 各首次advance的h0/action/budget/mask相同，反馈F32词相同，flow参数相同，故h1逐字相同。
4. 后继policy输入/权重相同，八个后继actor raw词逐字相同。
5. 合法菜单保持全五动作且所有payload完整时，三law每个节点、全部73物理叶概率都逐字/精确有理相同。

这是原程序“相同输入与参数→相同输出”的确定性论证，不需要tanh/BLAS误差小于几ulp，也没有把weight冻结冒充state冻结。关键新增条件是实际反馈词不变；只冻结policy参数显然不够。

初始numeric payload不被用于advance；后续最后一次emission也没有下一次advance。因此它们允许变化而不影响policy。first-refine numeric payload可以变化，但其反馈必须满足上述条件。

### 公共alias的边界

公共key使用root F32字节、action和首次输出原始payload bytes，不是feedback向量。首次payload变化但反馈相同，可能改变key等价类；本命题只保证物理actor及三law相同，不保证递归NDU分区不变。必须重新构建完整cohort公共分组。

若还要求全部首次payload原字节相同，则这些公共key及分区也不变。该更强条件会减少媒体可改空间，不能当作不花代价的等价替换。

## 2. 音频有一个精确且便宜的反馈不变量

音频反馈每bin读取整数z，做z/32768.0，sum，再除bin长度b，最后在tree中转F32。长度16000分15bin，b≤1067。

每个z/32768是精确dyadic；任何部分和最多1067个，整数分子绝对值<2^26，远小于binary64的53位精度。因此按标准binary64加法，所有部分和都精确。

本次另外取回CPython v3.12.3的真实sum实现：
Python/bltinmodule.c，官方Git blob84fbc33a48ca61043f111f62946dea956b22c616，2492–2640。
浮点分支使用Neumaier补偿。这里每次主加法精确，(sum−t)+x或(x−t)+sum也恰为0，补偿保持0。SLOW_SUM逐项加法分支同样精确。因此该特殊dyadic输入下
    obs_audio_bin
      =RN32(RN64((Σj∈bin zj)/(32768 b)))。
同一bin的整数和相同，得到相同反馈字，包括该式零值的固定舍入。最后validity通道同为1。

结论：对于每个首次音频payload的15个bin，
    Σj∈bin δzj=0                                           (A)
足以保持整个audio feedback F32向量不变。这允许改变sample，而不是要求音频原bytes全相同。

官方说明也明确Python3.12更改了浮点sum算法；本文没有把普通sequential γn界冒充实际所有反馈实现。官方来源：
https://github.com/python/cpython/blob/v3.12.3/Python/bltinmodule.c
https://docs.python.org/3.12/library/functions.html#sum

### 图像/视频不能直接照抄“整数和相同”

其逐sample操作为z/127.5−1，除数非2幂；不同z的F64舍入误差不同。相同Σz只保持理想实数均值，不自动保持CPython浮点sum的末位，更不自动证明其最终F32词相同。

可用的严格条件有二：
- 保持首次image/video的所有整数样本/原payload bytes相同；
- 或按固定CPython操作与F32转换逐字认证feedback相同，或证明该运算的sound区间完全落在同一F32舍入cell。

若用后者，需核实际sum的比较分支/补偿/最终加法，不从“更高精度”这句文档推一个未经证明的误差常数。

## 3. 一对音频事件可以改善媒体而不扰动反馈

同一bin选两个不同sample i,j，δzi=+1，δzj=−1，均不越合法PCM范围。令ri=zi−yi、rj=zj−yj。整数和守恒，而
    ΔE=2(ri−rj)+2，
    Δq=2(rj−ri−1)/B_audio。                                (B)
rj−ri>1则严格改善，等于1则不变。交换正负号得对称条件。

这是可检查的输出端改善模式。它不证明共享head能在指定context/innovation上独立实现这些事件，也不保证所有其他payload不退步。必须把该pair在全部相关head调用中的效果同时约束。

若一组事件在每个首次audio bin满足(A)，并且全部受影响payload的SSE增量满足三law共同的原κ预算，则在第1节限定方向族中可免去routing residual项。没有删任何质量门；只是选择一个能精确保持路由的受限候选族。

## 4. 共享head可达性必须面对真实17列矩阵

路由不变量成立时，所有h0/h1相同，innovation transform输入也相同。一个numeric head的每个输出sample行有16个weight和1个bias，共17个参数。该行会在8个context×每context19个head调用中使用，最多152个已固定input view。

每个modality的19次调用是：
- 初始innovation0：1次；
- 首次refine ±1：2次；
- 八个后继state上的±1：16次。

同一个17维row参数必须同时满足这些view的量化区间。不能把152个要求当作152个独立decoder，更不能假设任意输出pattern可插值。秩、box、原θ0总半径、参数F32写入与所有保留输出走廊都可能使交集为空。

### 有足够机器误差界时，理想走廊可变成可验证的充分约束

设真实候选F32 preactivation与理想仿射row值x·w+b之差，有已经证明的uniform界εlin；真实tanh实现与理想tanh差有已经证明的εtanh。给目标整数区间[a,b]，先用THEORY第2节的实际量化器确定足够的raw-head区间，再将其缩紧εtanh并通过单调atanh取preactivation走廊，最后为εlin预留量。

所得仿射走廊、共享参数box、L1子空间帽可形成有限可行性问题。若找到一个完整精确满足所有保守走廊的represented方向，并证明实际F32参数写入在误差范围内，它给出真正可达pattern的充分证书。

但当前没有上述Torch全域εlin/εtanh证明。普通F64 formal JVP或保存一个head SHA不能代替它。若以标准F32 sum-of-products误差公式作εlin，还须确认实际kernel、FMA/累加次序、FTZ/underflow等适用条件。本文不宣称这个线性走廊已经能在现有环境无条件运行。

### 不需要库全域精度声明的点态路径

对一个已固定方向及三个实际候选，由原forward取得真实head words、原codec整数及反馈词，逐字检查第1–3节条件，再按原96门验收。这给有限点上的精确事实，无须全域kernel误差界；但它不能在执行之前证明候选一定存在或一定成功。

## 5. 足以保证共同可行方向存在的命题

给定一个D及同一λ∈{1,1/2,1/4}。如果：

(1) Uλ(D)的保护块、box、相对原θ0的实际F32半径均通过；
(2) 所有原输出完整，三law合法，真实公共cohort由当前bytes重建；
(3) 对该同一点所有payload有经过证明的整数输出包围；
(4) 路由或者精确固定，或者有THEORY(7)/(9)–(11)的sound实际law界；
(5) 用THEORY(5)/(6)/(8)计算的同96个质量下界全部≥原κ；

则这个D确实提供原96共同可行的实际参数点。若另外逐叶joint下界
    g−=Σm qm−/8+min_m qm−/2
满足g−−fee(depth)≥0，且结构完整，则可充分保证当前正域profile的terminal域；仍不改变原domain实际检查。fee只扣一次，Q32仍按原精确ties-even。

任何方向集合的存在性都需要找到这样一个共同D，不能由每行各有某个D推出。三λ全量报告后是“存在同一λ，所有96行”，不是“所有λ都可行”，也不是“每行任选λ”。

一个更构造性的充分条件是：预先固定有限整数pattern/区间，使全部原96预算在最坏样本下都成立；再证明共享head走廊与原参数约束的交集非空，并出示其中一个实际F32参数见证。输出预算成立与参数交集非空缺一不可。

反面边界：
- 某局部48列LP无解，只排除该代理子空间/误差reserve，不排除原非线性问题。
- 完全固定媒体与legacy cell的坏行不可能改善；这是真正的子集不可行结论。
- F32参数map在不跨舍入边界的小邻域可为常数，即使formal梯度非零，实际输出也可能完全不变。
- text κ=1且全支持时是等式边界；不能引用严格Slater来保证96行统一方向。
- H/S filter的几何下降不保证有限步精确可行，也不保证存在固定本族内的可行点。

## 6. 对下一方法的具体意义

可试验的更新应明确选择：
A. 保留全参数方向，但为raw机器词与媒体量化事件提供真实区间证书；缺少sound包围时只能pointwise验收。
B. 新建head-only、first-feedback-invariant子族，用(A)/(B)等整数事件保持路由，再解共享17列走廊。该子族允许媒体变化，避免把“只冻结policy”误当固定law。

B是本稿提出的最小结构修复方向；它可能过于受限而无解，不能先填θF。若只选择音频pair却忽略video坏行，它仍不是96共同恢复方案。候选pattern必须保留所有模态、全部context、三law原κ。

具体下一份科学合同须在真实cold结果与当前剩余行明确后再冻结，固定一个pattern规则/一个有限求解/一个方向和原三λ；不得用无限枚举或失败后扩菜单来“证明存在”。本稿不启动该合同，也不修改R3。
