# Heat gate-origin V1 独立源码静态审阅

## 1. 审阅结论与范围

对冻结版本 e4b66a79e7473b9c3a7216545e394b172040f03c938554cd26e1b26cb7643e29，
已逐字读取全部七份新增 Python 源、332 行 V1 数学规格及 112 行准备记录。
已按冻结清单核对归档内全部 21 项文件的 SHA256、字节数、行数，全部相符。
新 namespace 没有导入 producer 的 gate、word posterior 或 row solver。

未发现阻止按原六组固定 fixture 开始一次独立首次执行的实质数学或源码问题。
这是一份 source/static 审阅：本审阅科学导入、科学 API 调用、fixture 构造、测试执行均为 0。
没有新的数值结果、训练收益、模型质量结论或 Git ref 变更。
首次运行是否通过及其实际成本仍须由独立执行记录判定。

审阅对象是从绑定的精确有理状态到理想 Gaussian 数值目标的误差证明。
它不认证外部原始数据、原文到 encoder 状态的执行、生产者历史算法、native 执行或 PoN 权利。

## 2. 不可变来源与本地恢复边界

来源 ZIP：pft_heat_gate_origin_v1_source_05110.zip，61,110 字节。
ZIP SHA256：64b7d0b20cabe232d562b4bafbeb9e4fd7441c7c3864ca8eafdb0995bd920291。
原件 Library ID：libfile_fde3_f-205916ef7d08819195374ea6ff6eb1c2_8da960a3c0b48191a74898256d846263。
冻结清单 SHA256：e4b66a79e7473b9c3a7216545e394b172040f03c938554cd26e1b26cb7643e29。
共享 reader 原冻结：018aded87d8707848bcb4a8b5b295d4404e3429c737b2356b118d2b865608f13。
V1 数学规格 SHA256：86be8d4f6acf3568785512c537cd5e5ce4af7cc2ee8ecff4abb49342e38ccb03。

当前 workspace 恢复目录含新增源码和文档，但没有同目录的 common_dyadic_heat_v1 依赖子目录。
因此本次完整字节身份核对以保存的原 ZIP 为准；不是假定恢复目录可直接运行。
归档确实包含全部十份共享依赖，其字节均与原冻结一致。
准备首次运行时应从完整归档展开，并绑定加载路径；此处没有补写或改动依赖。

| 新源码 | 行数 | SHA256 |
|---|---:|---|
| __init__.py | 1 | d25288cb5543aca84ece0bea5c1061f86e8add982c6014a9c4cbe20e1389e317 |
| origin_plan.py | 32 | 2260d616076065c68811a5280587e3866bece2d4e69e3dcc26742769f6ba0791 |
| origin_rational_exp.py | 86 | 154128adfa5a1375433ee90cdb2351d395ab13b957087d13fb754b00bbea3576 |
| origin_reconstruct.py | 178 | 9f58e190be8ed6190f8067a20b0166bea75925e79bde010840e413cdbc1be1d0 |
| origin_ideal_reader.py | 117 | da0a2bd160cae35c1d5e0acecff7fde0c9015964544234de7e2846bab3e76c32 |
| origin_fixtures.py | 120 | 0e5c30fdf23862582697983623c6e25ca2e1c933d36bf35536a3b1506efceb23 |
| test_origin_static_fixtures.py | 136 | 991e3c54fc8487daf40855a8a725a76b7f67b2aa17e970e41ca49d372630ca04 |

## 3. 原模型、前因子与两层稳定化

源码使用 w = ell² + sigma²(T−t)，正确把 ell 解释为长度。
共享 decoder 约束共同 ell、sigma、T、共同 scopes 分割和精确有理状态。
局部 heat 前因子 (ell²/w)^(块维数/2) 对 s、k 相同；
所有 component 的块维数总和均为 d，故局部和外层归一化都可消去此前因子。
这个省略不适用于不同 component 宽度或不同热算子。

origin_reconstruct._point 先逐中心计算精确平方距离和能量；
每个 (s,g) 减去其最小能量，并精确累加所有并列最小中心的质量。
局部零指数锚点保留为 1，局部分母至少为正有理 l_sg。
外层仍乘 exp[−(sum_g b_sg − min_s sum_g b_sg)]。
这一步保留了不同 component 的相对物理尺度，没有把所有局部归一化结果直接等权混合。

外层分母锚点 D 为取得全局最小位移的 component 质量乘局部锚点乘积之和；
至少一项严格正。源码同时检查局部与外层中点分母不低于对应锚点、
实际中点概率行精确归一，以及最终误差的精度门。
这些检查没有借用生产者的 exp 输出或量化算法声明。

## 4. 有理指数区间

stable_exp_bounds 要求原生 Fraction、A≥0、整数 p∈[1,128]。
拒绝 bool、float、普通 int 参数以及超计划 p；实际输入位数由 OracleBudget 检查。

三个分支的数学包含关系正确：

- A=0：返回精确 [1,1]，不破坏稳定化锚点。
- A≥p：返回 [0,2^(−p)]，因 e>2；不把真实正指数定义成 0。
- 0<A<p：n=6p，S 为 0 至 n−1 阶和，t_n=A^n/n!；
  返回 [1/(S+2t_n),1/S]。

后续项比小于 A/(n+1)<1/2，故 exp(A)−S≤2t_n。
由 n!≥(n/e)^n 和 e<3，有 2t_n≤2^(1−6p)≤2^(−p)。
S≥1，使逆数区间宽度不超过同一尾界。
源码另外逐项验证端点范围、顺序、实际宽度和计划宽度，预算不足时拒绝而不改用 libm。

这是独立的新 rational exp 实现，不是先前 192-bit Gaussian 模块的执行复用。
768 阶上界只限定项数；分数分母和临时乘积仍可能超过有限预算。
更高 p 不能保证所有 admitted model 都完成，更不能改变已经保存的 gate 网格误差。

## 5. 理想 gate 到实际字节的 TV

令 z 为本查询全部局部和外层 exp 包络的最大实际宽度，
l=min l_sg，D 为上述外层锚点。精确中点概率与理想概率之间满足

TV(local_ideal,local_mid) ≤ z/l，
TV(mixture_ideal,mixture_mid) ≤ (G+1)z/D。

局部未归一化误差按质量和 1 累加；外层每项有 G+1 个 [0,1] 因子，
乘积望远镜给出 G+1，归一化分母统一由 D 控制。
因此 latent mixture/product 的总 TV 不超过 C z，
C=(G+1)/D+G/l。源码没有展开 Cartesian latent 空间。

源码再从完整 gate bytes 的整数分子计算

rho = TV(pi_mid,pi_saved)
      + sum_s pi_saved_s sum_g TV(p_mid_sg,p_saved_sg)，
eta = min(1, C z + rho)。

第二项使用实际保存的 mixture 权重符合先改 mixture、再改各 product 的分解。
两边均为相同结构的归一 mixture/product，故这不是仅凭一般边缘分布推断 joint 分布。
源码保留实际 TV 声明，但该声明不参与可信误差计算。
若独立上界大于自报上界，只说明本上界没有支持该更小声明，
不能据此证明自报声明为假；报告字段与 V1 规格保留了这一区别。

所有 ordered query rows 都重新核验，包括零权重行。
mean_eta 仅按原始权重分子除 Wnum 一次；max/来源门仍检查全部查询行。
全部行满足独立 reader_plan.max_joint_tv 才标来源精度通过；
阈值失败仍可返回有效的已算误差，但状态为 inconclusive_precision。

## 6. 实际 candidate、理想 NLL 与当前父状态 gap

新 wrapper 自行重新运行来源核验和冻结 reference field reader。
两者使用同一个预算对象，不接受 caller 自报的“已验证 eta”来跳过重算。
同时对 task、parent、完整 Dataset 和完整 gate bytes 的身份做交叉检查。
实际 candidate 仍由原 strict layout 验证相同 basis、网格、floor 与逐坐标 cP 保留。

令 s*=product_g delta_g，delta=min_g delta_g。
每个有效 token 至少有一个 alias，因此父和同域候选的 token 概率均≥s*。
gate latent TV 经共同 readout/alias 随机核不增加；
每个 token 概率误差≤eta_i，单个 log 误差≤eta_i/s*。
对父和候选各收费一次，理想 mean NLL gain 区间为

[reference_lower − 2 mean_eta/s*, reference_upper + 2 mean_eta/s*]。

源码只有来源精度通过且理想 gain 下界严格为正才选择候选 bytes。
下界跨零或来源不足保留父状态；上界负时可报告该候选确实变差。
未把原 reference 报告的 ideal=inconclusive 原地改写；
旧报告嵌套原样保存，新结论使用单独 schema 与独立字段。

条件事件概率≥s*，条件后验 L1 差≤4eta_i/s*。
跨全部 G 个因子加权累加给 gate count 误差

E_gate/W ≤ 4G mean_eta/s*。

此费用与独立 reader 已证保存 counts 对精确 reference counts 的误差相加，
再按 W=Wnum/Qw 转回 raw counts；没有多除或漏除全局权重。

fresh reference gap 已由重新计算的 reference count 区间产生。
因此其理想传递只额外收费 E_gate/(W delta)，
没有把保存 counts 的误差重复加入 fresh gap，也未将 producer gap 视为证明。
gap 下界以 0 截断，上界用于当前 parent 的 epsilon 一阶停止门。
源码明确 candidate_gap_recomputed=false、first_order_only=true。
一般 alias/factor 目标仍可能非凸；此结果不构成全局最优性界。

实际 candidate 的 all-domain c^G 保留来自逐行 bytes 约束，
不是仅在训练查询点观察到的比例。来源门和 NLL 门不替代它。

## 7. 输入、预算、拒绝及成本边界

reader plan 为闭合三字段 JSON，最多 4,096 bytes 且受任务 document cap 限制。
exp_bits 1..128，TV 阈值严格正且≤1，计划 2^(−p) 不大于任务 exponential_width。
显式预算不得超过任务 gate_temporary_bits/gate_work_units；共享预算硬上限
为 65,536 temporary bits、20,000,000 声明工作单位。
类型/身份/JSON/范围错误使用原 ContractRefusal 或 OracleRefusal，未转换为科学通过。

有理乘、加、比较、除法的整数输入与预测临时位数在相应操作前准入。
Fraction 归约和容器行为使用共享基础设施；并不等于机器指令或 bit complexity 计数。
源码未声称 Python 任意精度整数是 u256/native 执行。

预算建立后的 Exception 附加 origin_accounting_at_raise 后 bare raise，
保留实际原异常。预算建立前的 decoder/gate 字节拒绝没有伪造数学工作计数；
其真实解析、摘要、分配和 IO 成本须由外层资源记录覆盖。
同一个 budget 的嵌套快照是累计状态，不能相加作为总工作量。
reserve_evidence 明确不是完整输出 JSON/ZIP 字节界，外层须另有实际字节和持久化硬限额。

每个查询最多 J+S 个 exp 内核调用；距离运算还涉及相应块维度。
虽然存在稳定移位，构造原始有理距离和比较仍有实际成本。
verify_ideal_field_bytes 会重复原件 decode；
来源阶段核验全部查询，reference 阶段重算 counts，候选阶段再重算父/子 token 概率。
本版没有缓存省略这些工作，也没有据此宣称廉价验证或原生部署完成。
首跑仍应保留真实 wall/CPU/RSS/输入输出和拒绝时已耗工作。

## 8. 六组固定 fixture 的静态核对

以下是源码与手算核对，不是运行结果。

| 固定组 | 核对结果与边界 |
|---|---|
| 01 anchor 与 ideal gain | 所有指数为 0，eta=0；(1/2,1/2)→(3/4,1/4)，gain=log(3/2)，位于 1/3 与 1/2 之间；旧 reference ideal 状态仍 inconclusive。 |
| 02 重复中心 | 理想 gate (1/3,2/3) 与实际 (3/8,5/8) 的 TV=1/24；1/16 门可容纳，1/32 门不可容纳；修改自报 TV 不改变重算误差。 |
| 03 外层尺度 | t=T、w=1、中心 0 与 2；理想 pi0=1/(1+e^(−2))>4/5，保存 (1/2,1/2) 的真实 TV>3/10；三次零锚点和一次有限 Taylor 的预期与源码分支一致。 |
| 04 exp 分支/拒绝 | 0、8、1/2 与 p=8 的三分支；负 Fraction、int/bool/float、p=129、超 64-bit 输入均有明确拒绝路径。 |
| 05 原件身份 | Dataset/time/gate 原 bytes 改变需重绑；gate 尾空白会改变其 SHA 并被 count binding 拒绝；ell=2 时 w=5 的预期正确。 |
| 06 零权重与已耗预算 | 零权重查询仍重算；work_limit=1 在第二次准入前拒绝并保留 attempted=2、admitted=1；大 plan、精度不足与 W=0 有固定拒绝路径。 |

fixture 中重复中心的保存 posterior (5,0,3,0) 对应手算责任 (9/14,5/14) 的 Qc=8 最大余量；
outer-scale fixture 的 (6,0,2,0) 与原 dyadic reference 责任 (3/4,1/4) 一致。
这些字面值用于独立的固定功能检查，不证明生产者曾运行或形成质量收益。

六组原 fixture 没有做 candidate 磁盘写回，API 如实保持 disk_readback_performed=false。
外层若额外保存并回读，可独立记录这一动作，不应改写本 API 的内存行为。
不要把此前 reference 首跑、此次静审或原归档身份当成新 origin 首跑已经通过。

## 9. 实际需要保持的验收口径

首次执行可沿用此冻结源码和原六组顺序；静审没有提出源修改或扩大案例。
完整部署输入应来自包含十份共享依赖的原 ZIP，而非不完整的局部恢复目录。
独立 reader_plan 的实际字节及摘要必须随结果保存，生产者 plan 摘要只作身份声明。

通过来源和严格增益门后，只能称绑定有理输入上的理想 Gaussian 数值更新已被核验。
完整训练有限停止定理所需的统一精度/次优性计划、实际累计收益、
外部 encoder、真实数据、生成质量、原生 ABI 与经济采用仍各自需要证据。
本审阅不升级其中任何状态。
