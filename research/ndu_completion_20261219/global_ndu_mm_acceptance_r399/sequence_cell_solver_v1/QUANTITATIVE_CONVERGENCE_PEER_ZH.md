# Sequence-cell 方法定量收敛补充：独立审稿

## 0. 结论、范围与来源

**结论：四组拟议界均成立，须保留本文列出的域与资源前件。** 第一组的统一收缩因子为 5/6；第二组的逐轴深度界与二叉树计数没有少计一次分裂。对原隐藏信息 H 构造，第三组确实给出至多 7 个完整 cell、至多 467 次原 Arithmetic.checked 调用。第四组的 48-bit 结果界成立，而且共同分母结构可给出保守的 **26-bit 已约分 Fraction 结果界**。

这些是冻结源码的纸面推论。本轮没有导入或调用候选、oracle、资格菜单、旧求解器、平方根、模型、H、CI 或远端服务。没有修改任何冻结源、输入、控制器、普通 Git ref，也没有产生新的科学实际。后文的“至多 7”是条件数学上界，不是新增运行结果。原 S07 的 max_cells=127、预声明 3 个 cell / 223 次 checked 调用，以及原七例总计 937，均保持原字。

### 本轮使用的完整来源

已发布源码位置：commit 13364975b8059a42e3caa189c9f798f6ac9943f5，global_ndu_mm_acceptance_r399/sequence_cell_solver_v1/。完整原源码包 e0c1364fd4faac8f61e698229c6d42def7d9a8ee（115733 B，SHA-256 ed4abdb73352f28aa5c514e572f3b236a2d8181a78a6017ae41448f6cc43cc63）。

| 完整原文件 | UTF-8 bytes | SHA-256 |
|---|---:|---|
| sequence_cell_control.py | 11426 | f5cb7253a0e86891bbe9464058493920fdb56364ed6cf0a7b008c4ea85248ea6 |
| sequence_information.py | 15559 | f9c411812ad4962e3e237a17ad4ff789beb8b9c123759c47d0334027952de620 |
| finite_terminal_control.py | 17505 | 9e7061985d7877b0fcbe4c476b379992276378b1a6d0162bbe4581a14f9eb044 |
| information_partition.py | 4804 | 719f83ea9448352e5e91b963cfecc78956cfc0b3bc0ef69d2d5c672d64e88fc1 |
| qualify_sequence_cells.py | 9856 | d1bfa09615c81b03b3eaf7b4990decaec3e1d22d3d986a33ebff9ba0b6870bb0 |

本轮逐算术核查覆盖 sequence_cell_control 的全部数学路径、sequence_information 的 admit_sequence / optimize_sequence，以及原 core 的 Arithmetic / admit；原 core 的旧 Bellman、旧网格、旧根函数不在本方法调用图中。完整原文件保留，不能把完整文件的保留范围误作本轮重新逐行审查所有未调用函数的声明。

同时全文复核既有证明包 41fa8d5a6f3d7cf1fdc6f11be5d6aff28e3bcc93 中的：

- ADAPTIVE_COVER_AND_SOURCE_SCOPE_ZH.md，3561 B，2d3684aab39ae14c800ac24080828efe95e36682528d08fab354e4235c0cd85a；
- PERFECT_RECALL_SEQUENCE_DP_ZH.md，5038 B，69d49f4099f319a5fbc60a55251b33e11b0b2acca77335c454d762031fef00a1；
- QUADRATIC_COORDINATE_CONTROL_REVIEW_ZH.md，6166 B，d3cdffb2f7bfc51f97ca8177049663e30837bab9573e5716cea73d2d5fa25d86。

精确二次表示、序列递推、随机混合支配与正容差的定性有限终止已经在上述材料中，本稿不重新计为新贡献。新增内容是显式收缩率、细分深度/完整 cell 数界及固定 H 的算术位宽上界。

## 1. 前件与记号

固定 beta>0、delta>0。声明净终值共同位于 [L,U]，D=U-L，C=delta+D²/4。辅助二次系数域为正有理闭区间 [a,b]，0<a<=b；均值域为 [L,U]。此处 lambda 是二次效用的系数，不是旧 core 的无量纲 lambda_upper。

每个 cell c 的中心、半径记为 lambda_c,m_c,r_lambda,r_m。定义

    M_c = lambda_c*r_m²,
    R_c = (C/lambda_c)*r_lambda²,
    E_c = M_c+R_c.

同一自由信息策略类的精确中心 oracle 完整返回 H_c 与合法完整策略。既有 gap 恒等式给出：接触点在 c 内的策略，其真实 J 不超过 H_c+E_c；任意中心返回策略的 J 不小于其 H_c。

冻结实现采用：

    U_c = min(U, H_c+E_c, parent_upper 若有),
    LB  = max{H_c : c 已完整完成},
    UB  = max{U_c : c 在当前完整 leaf cut 中}.

全局 UB>=LB 仅在完整覆盖上检查；不能要求每个局部 U_c>=全局 LB。父 cell 在两个 child 都完成之前仍属于覆盖。第一个 child 可以更新 incumbent，但不提前退休父节点。一个未完成的系数和、未完成 oracle 或几何界不是新的 LB/UB。

所有以下“保证达到容差”的结论还要求：完整内层同一策略类、精确算术及足够的 cell / checked-call / 位宽 / 物理时间 / 内存 / 输出预算。任一实际资源拒绝或 IO 故障都不能被纸面终止证明改写为成功。

## 2. 一次分裂的统一收缩

### 2.1 Mean 分裂

冻结判断在 M>=R 时选择 mean 轴（退化 rate 轴时 R=0，结论相同）。lambda_c 与 r_lambda 不变，r_m 减半，因此每个 child：

    E_child = M/4+R.

由 R<=M，

    M/4+R <= (5/8)(M+R).

等价差为 3(M-R)/8>=0。M=R 时恰为 5/8；不是把两个 child 的误差相加。

### 2.2 Rate 分裂

设父 rate 区间 [l,u] 满足 0<l<u。父中心 lambda=(l+u)/2；两 child 中心分别 (3l+u)/4 与 (l+3u)/4。令 x=lambda_child/lambda，则

    x_left  = (3l+u)/(2(l+u)) ∈ (1/2,1),
    x_right = (l+3u)/(2(l+u)) ∈ (1,3/2).

Rate 半径减半而 mean 半径不变，所以

    E_child = xM + R/(4x).

此分支有 R>M。令 t=M/R∈[0,1)，则比例为

    f_x(t)=(xt+1/(4x))/(1+t).

对固定 x>1/2，其 t 导数为 (x-1/(4x))/(1+t)²>0。因此

    f_x(t) <= (x+1/(4x))/2.

右式在 x∈[1/2,3/2] 上为凸函数；两端分别为 1/2 与 5/6，故不超过 5/6。真实正下端和严格 R>M 使 rate 分裂通常严格小于该上界，但统一定理只需 <=5/6。

### 2.3 深度界

mean 因子 5/8<=5/6，故任意从初始根出发、深度 h 的完整 cell 都有

    E_c <= (5/6)^h E_0.

深度以根为 0。这个 E 是未裁剪的几何误差；support / parent upper 的裁剪只会降低上界，不会破坏该式。

## 3. 从误差收缩到完整 cell 数

若当前 global gap=UB-LB>epsilon，源码选择 active 中 upper 最大的叶 c。于是

    epsilon < UB-LB = U_c-LB
            <= H_c+E_c-LB <= E_c,

最后一步使用已完成该叶的 H_c 已在 incumbent 候选中。此论证不要求 c 的 upper 高于所有历史 H 的局部合理性，只要求全局完整覆盖。

对 epsilon>0 定义

    d = min{j>=0 : (5/6)^j E_0 <= epsilon}.

当 E_0=0 或已不超过 epsilon，d=0。深度 d 及更深的 cell 不会被选为需分裂叶。所有被完成的 cell 深度至多 d，故

    P_completed <= 1+2+...+2^d = 2^(d+1)-1.

源码在第一个 child 改善 LB 后仍完成第二个 child，再提交两个 child 替代父亲；这个行为没有被计数漏掉，完整二叉树界已经包括两者。每个 cell 只创建一次；父节点及已退休祖先也计入 P。

若固定 max_cells 小于该上界，定理并不证明该次资源配置足够；可能实际更早收敛，也可能返回 CELL_BUDGET_LIMIT。当前 API 只接受 1..127，不能因精确算术的理论有限性而声称 127 对任意 epsilon 足够。epsilon=0 无一般有限停止结论。beta=0 直接调用 mean oracle，根本不建立这些 cell；D=0 的冻结源码压缩辅助域后 E_0=0，单 cell 是独立退化情形。

## 4. 逐轴深度界

令 W=b-a，定义

    A_m = bD²/4,
    A_r = CW²/(4a).

沿一条路径已经发生 j 次 mean 分裂、k 次 rate 分裂时，区间半径分别 D/(2*2^j)、W/(2*2^k)。全部 cell 中心仍在 [a,b]，因此

    M <= A_m*4^(-j),
    R <= A_r*4^(-k).

令 k_m、k_r 为满足 A_i*4^(-k_i)<=epsilon/2 的最小非负整数；若 A_i=0，则 k_i=0。

每次实际分裂的轴项是 M、R 中的较大者；由上一节所选 E>epsilon，所选项严格大于 epsilon/2。故在 j>=k_m 后 mean 轴不可能再被选择，在 k>=k_r 后 rate 轴不可能再被选择。任一路径各轴深度分别不超过 k_m、k_r，总深度不超过其和，因此

    P_completed <= 2^(k_m+k_r+1)-1.

该证明处理了 equality：界恰等于 epsilon/2 时，不能再以该项为需要分裂的最大项。两个独立有效的 P 上界可以取较小者；轴界不声称对所有问题都严格优于 5/6 界。

## 5. 固定隐藏信息 H 的七-cell 推论

### 5.1 原问题与域

本节只使用 qualify_sequence_cells.py 的 hidden_problem(observable=False,beta=1/4)，不改变树：

- 根唯一 observe 以 1/3、2/3 到两个共享信息标签 h 的节点；
- 第一节点 left→0、right→-2；
- 第二节点动作存储顺序为 right→0、left→-1；
- 支持 [-2,0]，delta=1，原 lambda_upper=3/2。

共有 T=4 个终端、E_edges=6 条原树边、2 个信息类、4 个序列及 2 条完整纯信息策略。标签重排仍由原 mapping 处理。

原准入给 D=2、C=2、a=1/12、b=1/8、W=1/24。取 epsilon=1/20，则

    A_m = 1/8,     A_r = 1/96,     epsilon/2=1/40;
    A_m/4=1/32 >1/40,    A_m/16=1/128<=1/40;
    A_r=1/96<=1/40.

所以 k_m=2、k_r=0，最多 P=2^(2+0+1)-1=7 个完整 cell。

因为 k_r=0，在 gap>epsilon 的任意待分裂叶上均不可能选择 rate 轴。所有被评估的 cell 的 rate 区间保持 [1/12,1/8]，中心恰为 5/48。此处不是将真实辅助域改成 singleton；仅是证明这次容差下无需沿 rate 细分。

根几何项 M_0=5/48、R_0=1/120，E_0=9/80。统一收缩界的 d=5 会给 63 个 cell；逐轴界给 7。该比较是有理手算，不是新增数值求解。

### 5.2 精确 checked-call 上界

对这棵固定 H 树，原 Arithmetic.checked 的计数逐源为：

| 阶段 | checked 调用数 |
|---|---:|
| tolerance 检查 | 1 |
| 原 admit：5 个参数、6 个域操作、4 个 payoff、每边 probability + mass | 27 |
| sequence chance：每条原边一次乘法 | 6 |
| 构造辅助域 | 6 |
| 以上一次性合计 | 40 |
| 每 cell 坐标 | 8 |
| 每 cell oracle：2 个输入检查 + 13 参数操作 | 15 |
| 每 cell 的 4 个 terminal，各 6 操作 | 24 |
| 每 cell 反向递推：2 个信息类，各 1 次加法 | 2 |
| 每 cell 策略重建：3 个非零 realization 加法 + 1 次常数加法 | 4 |
| 每 cell 几何界 | 7 |
| 每完成 cell 对应一次完整 global snapshot | 1 |
| 每 cell 合计 | 61 |

根完成后有一次 snapshot；每一对 child 又产生两次 snapshot，所以在任何完整正常返回时 snapshot 数=P。由此

    checked_calls = 40+61P <= 40+61*7 = 467.

这是受计数 Fraction 检查/操作数，不是全部 Python 指令、比较、排序、复制、序列化或 CPU 时间。没有平方根和完整策略枚举调用。对 7<=max_cells<=127 且正常物理资源足够，467 远低于原 250000 操作帽；第六节另说明原 256-bit 门不会阻止这一 H 数值路径。

### 5.3 不变的冻结资格

原 S07 输入 max_cells=127、原预声明完成 3 个 cell、checked_calls=223=40+61*3，均不修改。原七调用总计 937 不替换成新的 467。这里的 467 是仅 H 一次调用的保守保证，不能加成或冒充新实际计数。

## 6. 固定 H 的分母与已约分结果位宽

### 6.1 范围限定

仅考虑第五节同一 H、epsilon=1/20 和最多两次 mean 细分的调用图。rate 从不细分，所有 oracle 中 rate=5/48。下面包括原 admit、sequence chance、cell 坐标、全部 oracle 中间返回、几何界及 snapshot；不包括未调用的旧 core 根/网格函数，也不是对所有已准入树、任意 tolerance 或一般 sequence solver 的位宽保证。

深度 h∈{0,1,2} 处，均值中心 m 的分母整除 2^h，mean 半径为 2^-h。定义

    Q_h = 64*3*48*5*2^(2h)
        = 2^(10+2h)*3²*5.
    Q_0=46080,  Q_2=737280=Q_max.

Q_j 整除 Q_h（j<=h）。以下“分母整除”指 Fraction 约分后的正分母。

### 6.2 每组原算术操作的分母表

| 源码路径 / 返回值 | 足够的公分母或精确值 |
|---|---|
| tolerance、原参数、payoff、probability、admit 的 diameter/target/scale square/mass | 分母整除 240 |
| 原树 chance 每边乘积、全部 chance 前缀 | 分母整除 3 |
| cell mean_sum / center / width / radius | 分母整除 2^(h+1)（此表的安全外包；center/radius 实际整除 2^h） |
| cell rate_sum / rate / width / radius | 分母整除 48 |
| twice_rate、linear_offset、linear | 分母整除 24*2^h |
| beta_delta、beta_square、beta_square_delta | 分母整除 16 |
| center_square、center_delta | 分母整除 4^h |
| rate_term、first_difference | 分母整除 48*4^h |
| four_rate、reciprocal_term | four_rate=5/12；reciprocal_term=3/20 |
| constant | 分母整除 240*4^h |
| terminal square、linear、penalty、utility | 分母整除 48*2^h |
| terminal weighted、coefficient_after、reverse partial/value、selected expectation partial | 分母整除 144*2^h |
| selected with_constant（H_c） | 分母整除 720*4^h |
| mean_radius_square、mean_error | 分母分别整除 4^h、48*4^h |
| rate_radius_square | 1/2304 |
| rate_factor、rate_error | 96/5、1/120 |
| E=M+R | 分母整除 240*4^h |
| H_c+E、与 support 或 parent upper 的 min | 分母整除 Q_h |

说明：

1. H 树所有 terminal y 都是 0、-1 或 -2；两条同一 action 标签下的 terminal chance 总质量为 1。序列求和只做加法，不引入新的除数。
2. 选定策略在 empty、observe 以及所选 h-action 的 realization 恰为 1；另一个 action 序列为 0。所有重建 partial 均在表内。
3. rate_radius_square 的 2304=2^8*3² 也整除 Q_0。不能只看最终 R=1/120 而漏掉这个较大分母中间值。
4. 子节点裁剪可选择较浅祖先的 upper；Q_parent 整除 Q_h，因此复制父上界仍在表内。
5. 所有表中公分母均整除对应 Q_h。跨不同 cell 的 incumbent / upper 共同整除 Q_max，不需假设它们来自同一深度。

### 6.3 普通值大小

在这些 cell 中 m∈[-2,0]、lambda=5/48，

    1+2lambda*m ∈ [7/12,1],
    u(y)=(1+2lambda*m)y-lambda*y² ∈ [-29/12,0].

即使以全部四叶未选 action 的总 chance 质量 2 作粗求和界，相关 coefficient / reverse / reconstruction 值的绝对值仍小于 5。该固定树的实际合法 action 系数更紧。常数

    C_const = 1/4 - (5/48)(m²+1) - 3/20
            ∈ [-101/240,-1/240].

坐标加减绝对值不超过 4，center_delta<=5，原域中间数也不超过 4。几何中的最大所列因子为 rate_factor=96/5<32；其余几何值更小。于是所有非 snapshot 普通 checked 结果统一满足 |x|<=32。Snapshot 是两个此类数之差，安全使用 |gap|<=64。

### 6.4 位宽结论与原提案接合

普通值既约分母<=Q_max，分子绝对值<=32Q_max=23592960<2^25。

原提案即便对 snapshot 使用未约分乘积分母，也有

    denominator <= Q_max² = 543581798400,
    |numerator| <= 64Q_max² = 34789235097600 <2^46.

所以“checked Fraction 结果<48 bits”成立。但这里还可更紧：所有参与数的分母都整除同一个 Q_max，相减后既约分母仍整除 Q_max。因此

    snapshot denominator <=737280<2^20,
    |snapshot numerator| <=64Q_max=47185920<2^26.

所有本节覆盖的 checked Fraction 结果，其 numerator/denominator bit_length 最大值 **至多 26**。这是保守纸面上界，未报告实际 maximum_fraction_bits；不声称 26 是尖锐常数。

**必须保留的实现范围：** Arithmetic.binary 先由 Python Fraction 计算并约分，再交 checked。上述位宽约束指这些约分后返回值及原 checked 输入；不能将其写成所有临时整数、比较交叉乘积、对象分配或完整序列化的 26-bit 内存界。若需要临时运算或物理资源界，必须另行核 Python 实现与运行层。本稿没有更改原256-bit/250000计数门。

## 7. 必要措辞与不适用情形

建议正式补充采用以下限定，不需要修改源码：

1. 明确 beta>0 与 a>0；beta=0、D=0 独立按冻结代码处理。
2. d、k_m、k_r 的结论是完整精确 cell 评估下的最坏节点数；物理故障、算术拒绝、空间或输出失败仍保持失败/前缀状态。
3. max_cells 至少达到所用充分界才可直接据该界保证；固定127不覆盖任意正容差。
4. “7 cells /467”仅指固定 H、epsilon=1/20，不更动原 S07 或七例937。
5. 48-bit（或更紧26-bit）只指本 H 的 checked Fraction 已约分结果，不是一般方法位宽或执行总成本。
6. 不将同一 declared free information class 的上界推广到共享参数 NN、期望预算、缺失信息、未观测真实费用或未校准物理核。

没有发现需要退回或修改冻结算法的确定错误。完整源码、既有证明与本独立审稿一起保留；本稿的执行状态始终为 **SOURCE_AND_PAPER_REVIEW_ONLY**。
