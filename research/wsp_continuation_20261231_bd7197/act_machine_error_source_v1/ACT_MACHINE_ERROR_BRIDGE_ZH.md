# 固定 ACT 捕获界到实际机器动作的条件误差接口

## 0. 当前结论与量词

现有 captured72 计算给出的是条件余量，不是实际 ACT 排除。Root 报告最小低侧余量约为 1608.4175；本稿不重新读数值数组、不运行模型、不重新计算这 72 个余量。正式应用须绑定原逐行精确有理数结果，不能把四舍五入的摘要数字当精确门。

本稿新增两项可核数学结果：第一，把摘要、ACT 第一层、GELU、嵌套 LoRA 输出和 F64 消费者分开组合为统一绝对误差；第二，在原消费者 T∈[1,10^6] 和有限 F32 两 logits 下，利用相邻 F32 格点，给出非 OOD 分支中独立 F64 除法的无巨大公共偏置放大界。这允许给出明确的充分条件：若每行 baseline 与所有允许 candidate 的 ACT gap 误差之和不超过 1600，且实际双类 F64 softmax 有 2^-20 的绝对概率误差证书，则消费者阈值误差小于 7.2；如果逐行已保存余量至少 1608.4175，总误差严格小于该余量。

以上是带前提的定理。尚未验证 Pocket 的实际后端满足这些证书。actual_ACT_excluded 保持 null。R35 捕获界的原报告、所有失败和当前模型/训练/交易权限不改变。没有新的数据、目标调用、候选选择或科学执行。

## 1. 已固定的软件图与两个设备身份

来源是已审 ACT saved-bound 源树 b4ac2f762717c434d06b6d07a299207f1426a714，SOURCE_FREEZE SHA 363114113b5b361c2aaae89c48806272d929f164bbea501ab76759b63a636b57。

该树 core.py（blob fde035935e113373533e2a4c320b7d96068d4fe8）构造 772→256 的 F32 Linear、默认 nn.GELU、固定的 MaskedActionLinear；fixed_ACT_tail（rules.py blob bdc3e5e94695306d6fce56323057700d0b18696a）将 pooled 的 768 个字段与四个 raw-softmax 摘要拼接。它检查 autocast 状态，不等于无条件关闭 autocast。resident.py（44d2bc3f597d44162b933adf212d2b0f705e0545）实际输出是 base(h)+B(Ah_selected64)，不是先合并权重再执行一个线性层。

model.py（a4a594f87f530191cb11487a26885a8178fc8845）的正常部署加载器可要求 Pocket GPU，而 ROG 离线 oracle 可以选择 CPU。因此以下官方 PyTorch v2.9.1 只是一组已读取的候选实现源码；它不证明捕获现场的 Torch 版本、device、CUDA/cuBLAS/oneDNN、CPU capability 或 dispatch 相同。

官方源码确实区分以下路径：

* nn.GELU 默认 approximate=none；这只是 erf 数学族选择。[activation.py](https://github.com/pytorch/pytorch/blob/v2.9.1/torch/nn/modules/activation.py)
* 连续 CPU F32、numel>1 且 mkldnn enabled 时，gelu_out_cpu 可以走 oneDNN eltwise_gelu_erf；不能默认 std::erf。[Activation.cpp](https://github.com/pytorch/pytorch/blob/v2.9.1/aten/src/ATen/native/Activation.cpp)
* 原生 AVX2/AVX512 float erf 使用固定五系数多项式与 SLEEF exp；它不是 SLEEF erf_u10，也不能从 std::erf 的误差断言推导其误差。[vec256_float.h](https://github.com/pytorch/pytorch/blob/v2.9.1/aten/src/ATen/cpu/vec/vec256/vec256_float.h)、[vec512_float.h](https://github.com/pytorch/pytorch/blob/v2.9.1/aten/src/ATen/cpu/vec/vec512/vec512_float.h)
* 二维带 bias 的 Linear 使用 addmm；float CPU GEMM 先有 reduced-f32/oneDNN 分支，然后可能进入 BLAS。F32 存储并不自动证明每一步为 IEEE F32 乘加归约。[Linear.cpp](https://github.com/pytorch/pytorch/blob/v2.9.1/aten/src/ATen/native/Linear.cpp)、[CPUBlas.cpp](https://github.com/pytorch/pytorch/blob/v2.9.1/aten/src/ATen/native/CPUBlas.cpp)
* F32/F64 最后一维 softmax 含最大值归约、exp、和归约、倒数与乘法；exp/归约实际实现仍需与实际 build 绑定。[SoftMaxKernel.cpp](https://github.com/pytorch/pytorch/blob/v2.9.1/aten/src/ATen/native/cpu/SoftMaxKernel.cpp)

文件 blob、SHA256 和读取范围另列 SOURCE_PINS.json。这里没有通过修改后端开关来制造符合条件的现场。

## 2. 理想参考点可选实际 raw logits

对一个固定捕获行，pooled 向量 v∈R^768 固定，mask 为七个有效候选。让 zhat 是某个候选实际产生且通过 finite 检查的七个 F32 logits。定义 p=softmax_R(zhat)，即把这些机器数作为精确实数输入的理想 softmax。这里不要求 zhat 等于数学 PRICE 点积。

定义摘要 s=(top1(p),top1(p)−top2(p),H_epsilon(p)/log 7,7/255)。H_epsilon=-Σp_i log(max(p_i,epsilon))，epsilon 是明确固定的正 clamp 常数，小于 1/7。故
s∈[1/7,1]×[0,1]×[0,1]×{7/255}。
浮点 clamp 常数可作为精确存储有理数定义参考点；若沿原十进制理想定义，则另计常数转换误差。不能在二者之间无记录替换。

固定 ACT 第一层 W,b，理想 h_j=g(W_j[v;s]+b_j)，g(x)=xΦ(x)。固定最后一层 C,d 和 A∈R^64、B∈R^2，精确 gap 为
D(s)=d0−d1+Σ_j c_j h_j，
c_j=C0j−C1j+1_{j<64}(B0−B1)A_j。

原已证明 |g'|<5/4，因此任意两个理想摘要点的差满足
|D(s1)−D(s0)|≤M=(5/4)Σ_j|c_j|Σ_{k=0}^2|W_{j,768+k}|r_k，
r=(6/7,1,1)。
这在理想层面覆盖整个摘要盒，范围比单独 scorer3 A 的预算集合更大。它只针对同一个 pooled、同一 ACT 参数图和同一 mask/profile；不是整个网络输入变化的界。新的实际误差问题集中在机器摘要、ACT tail 和消费者，不必先证明 PRICE 点积误差。

保存的 dcap=(F32logit0−F32logit1) 是两个原字的精确有理数差；它不是已知的理想 D(s0)，也不是必然等于现场做过一次 F64 减法的结果。

## 3. 可组合的机器误差，不任意指定归约 K

令一次受证书约束的基本操作满足 |fl(x)−x|≤u|x|+eta，并确保该局部表达式没有未处理的溢出。u、eta、FMA、舍入模式、输入 DAZ 与输出 FTZ 的处理均是后端合同的一部分。

对 n 项点积加一个 bias，设每一项恰使用一次、乘法后经任意二叉加法树归约、没有隐蔽低精度转换或额外重缩放，S=|bias|+Σ|a_i x_i|。则
R_n(S)=gamma_{n+1}(u) S+(2n+1)eta/[1−(n+1)u]，
gamma_k=ku/(1−ku)，(n+1)u<1，
是一个保守绝对误差界。证明：沿任意项到根的路径至多有一次乘法和 n 次加法舍入；误差因子乘积被 1/(1−(n+1)u) 覆盖。总局部绝对尾项少于 2n+1 项，用同一最大传播因子外放。FMA 可以减少舍入，但不能用它省略未绑定的实际语义。

这个式子给出有来源的 n=772、256、64、1，而不是任意 K。它不直接适用于未核的 BLAS、TF32、BF16、oneDNN 混合精度或任意矩阵算法。若原实现不满足树合同，可用该实现独立证明的 R_n 取代；不能默认二者等价。RNE/gradual-underflow 可使用相应 u、eta；如果 DAZ 把输入数改成零，必须把输入替换误差另计，不能只换一个结果 eta 掩盖它。

若机器摘要误差为 epsilon_s,k，第一层 j 的计算误差为 R0_j，则
epsilon_a,j=R0_j+Σ_{k=0}^3|W_{j,768+k}|epsilon_s,k。
设实际 GELU 对所有允许机器 preactivation 有绝对误差 G_j，则
epsilon_h,j≤(5/4)epsilon_a,j+G_j。

G_j 是实际 GELU kernel 的证书，不是函数名。对于明确绑定到 Gelu.h 中 scalar/vector 公式的分支，可进一步计算：
* |t|≤R，c=1/sqrt(2)，存储常数 chat 的 |chat−c|≤delta_c；
* yhat=fl(chat*t) 给 e_y≤R delta_c+u R|chat|+eta；
* erf kernel 在完整 yhat 域的误差≤epsilon_erf。由 |erf'|<2，e_erf≤epsilon_erf+2e_y；
* e_v≤(1+u)e_erf+2u+eta 覆盖 1+erf；
* e_q≤uR/2+eta 覆盖 t/2；
* G≤(R/2)e_v+e_q(2+e_v)+u(R/2+e_q)(2+e_v)+eta。

这不是 oneDNN GELU 误差公式，除非另证它采用并满足相同表达式。AVX 多项式的近似误差、其 exp、常数和 FMA 都必须计入 epsilon_erf；std::erf、SLEEF erf 或“准确模式”名称不提供替代证明。

## 4. 嵌套输出必须按真实三层算，不只看合并 c

定义：
Ebase_r 覆盖 base 第 r 行 256 项点积及 bias；
EA 覆盖 64 项 A hhat_selected；
Emul_r 覆盖 B_r 与该计算结果的乘法；
Eadd_r 覆盖 base 输出与 LoRA 输出的最后相加。
这些误差全部相对于其实际机器输入的精确实数结果。于是机器 F32 输出的精确实数差 Dmachine 与理想 D 的误差满足
E_ACT = Σ_j|c_j|epsilon_h,j
       +Ebase_0+Ebase_1+(|B0|+|B1|)EA
       +Emul_0+Emul_1+Eadd_0+Eadd_1。

证明是依次插入以 hhat 为输入的理想 base、理想 A 点积、理想 B 乘法和理想末加，使用三角不等式；Σ|c_j|epsilon_h,j 只负责隐藏向量变化，不能替代这些嵌套舍入项。index_select 的原字复制不增加数值误差，但索引集合/顺序需要身份绑定。

baseline 与 candidate 分别给 E0、Ec。M 覆盖两个理想摘要点，因此
Dmachine,c≤dcap+M+E0+Ec。
captured 的 dcap 是原 F32 字差，不能直接令 E0=0。可在另一个明确计费的 saved-data 任务中，利用保存的 act_input、act2_input、两 logits 与所有固定 head 原字，直接给 baseline 的点上残差证书；这能缩小 E0，但不自动证明 candidate 全域 Ec。

## 5. 摘要的一个明确误差接口

以下是充分条件，不声称已由实际 Pocket backend 满足。设七类 softmax 满足每坐标绝对误差 ep≤1，实际概率非负；clamp log 在 [epsilon,1+ep] 上绝对误差≤elog；log(7) 的绝对误差≤ed<d_lower，其中 d_lower≤log7≤d_upper。取 L 为 f_epsilon(x)=-x log(max(x,epsilon)) 在 [0,1+ep] 上的 Lipschitz 上界，并取 Llog 为该 log 的绝对值上界。均须从明确的 epsilon 和区间证明，不能靠观察有限 p 点。

top1 误差≤ep；排序值本身是 infinity 范数下 1-Lipschitz，原 topk 的索引变化不破坏此值界。gap 的误差≤2ep+u(1+2ep)+eta。对于 entropy，令
EN=7L ep+7(1+ep)elog+R_7(7(1+ep)(Llog+elog))。
逐项插入 log 值、乘法和归约即可得分子误差≤EN。理想分子在 [0,log7] 内，所以
epsilon_entropy≤(EN+ed)/(d_lower−ed)
                  +u(d_upper+EN)/(d_lower−ed)+eta。
第四项可以保守取 epsilon_3≤u(7/255)+eta；若另明确以固定机器 7/255 为共同参考常数，可证明其跨候选差为零，但不得悄改已有理想 box 的定义。

原源码没有 entropy 的输出 clamp；上面的 [0,1] 是理想参考域。机器 entropy 超出该域的可能偏差归入 epsilon_entropy，而不是直接当作已经 clamp。不能把 PRICE 校准后的 prior/model_weight 凸组合误差当作这个 raw-softmax 摘要误差。

## 6. 原 F64 消费者阈值：不把 D/T 当作它的实际计算图

action.py（blob 46095ffd684a5e00c254448740d967c6a16165ee）的研究消费者先把两 logits widen 到 F64，再：
(1) 用 abs(z0−z1)>10*T 判 OOD；
(2) 对两个分别计算的 z_r/T 做 softmax；
(3) 以 probability>=5/6 给研究 ACT 建议。
profile 明确 1≤T≤10^6；这不是交易许可，也不是 held-out 校准。以下只讨论 action_optimizer_admitted=true；否则原源码直接升级处理。

设 u64=2^-52，可保守覆盖四种标准 IEEE binary64 舍入模式的基本正常数运算。任何 transcendental 证书仍须覆盖实际舍入模式；若它只覆盖 RNE，则最终结论也只覆盖 RNE，不能借本段基本运算界扩域。

### 6.1 F32 格点消除巨大公共偏置

引理：不相等的有限 F32 实数 a,b 满足
max(|a|,|b|)≤2^24 |a−b|。
同号时，以较大幅值所在 binade 的前一个可表示数距离为下界；在 2 的幂边界，最小距离恰为 2^-24 倍较大幅值。次正规格距更大于所需相对下界；异号时差的绝对值至少是最大幅值。故该式对所有有限 F32 对成立。

T∈[1,10^6] 时，非零 F32/T 至少大于 2^-169、幅值小于 2^128，故 F64 除法无 underflow/overflow；原 F32 差同样处于 F64 正常范围或恰为零。乘法 10T 也在正常范围。

在未被原 OOD 门拒绝的分支，
|a−b|/T≤10(1+u64)/(1−u64)<11。
令 d0,d1 是两个实际 F64 除法结果，r=(a−b)/T，rtilde=d0−d1 的精确实数差。若 a!=b，
|rtilde−r|≤u64(|a|+|b|)/T
             ≤2*u64*2^24*|r|
             <11*2^-27。
若 a=b，同一 T、同一 IEEE 除法与舍入规则给相同结果，差为零；不同零符号不改变实数差。这里要求的是原同一操作语义，不假定不同未知 kernel 可任意保持一致。

这一步只分析消费者两除法，未使用任何模型样本统计或新 forward，也没有把共模很大时的两个独立相对误差直接外放成无限制的阈值误差。

### 6.2 可核的低侧充分条件

令实际两类 F64 softmax 相对其两个机器除法输入的理想 softmax 有绝对概率误差 epsilon_sm。它包含该 softmax 的 max/subtract/exp/sum/reciprocal/multiply 全路径误差，不是单独 exp 的误差。sigmoid 的导数≤1/4，所以相对 sigma(r) 的概率误差≤epsilon_sm+|rtilde−r|/4。

令机器阈值 qstar 与精确 5/6 的差≤epsilon_tau。定义
delta=epsilon_sm+eta_div/4+epsilon_tau。
若 0≤delta≤1/12，logit 在 [5/6−delta,5/6] 上的导数≤36/5。因此
logit(5/6−delta)≥log5−(36/5)delta。

令 l5≤log5 是原保存的有理下界，R_i=T*l5−dcap_i−M。只要
E0_i+Ec_i+T*(36/5)*delta < R_i，
机器 probability 就严格小于机器 qstar；即使 OOD 门拒绝，也仍不是 ACT。此处严格不等号必需，因为原 ACT 使用 >=。不必假定模型的概率已经校准。

一个明确、可审而未实际授信的误差证书组合是：
* 实际 softmax2 的 epsilon_sm≤2^-20，且证书覆盖实际模式与完整非 OOD 输入域；
* epsilon_tau≤2^-52，基本 binary64 操作满足上述合同；
* 每行 E0_i+sup_allowed_candidates Ec_i≤1600。
则 delta<524/2^29<10^-6，T*(36/5)*delta<7.2。
所以总误差<1607.2；若原逐行余量确实至少为 1608.4175，这一组合留下严格正余量。1600 是待证的总 ACT 误差预算，不是已经测得的误差，也不按观察结果调节候选。更紧的逐行预算可直接用上式，不必采用本例整数预算。

### 6.3 高侧 OOD 条件

若 Dmachine>0，基本 F64 减法与 10T 乘法的误差合同给出：
Dmachine>10T(1+u64)/(1−u64)
即可保证实际 abs(diff)>fl(10T)。
因此 high_room=dcap−M−10T 严格大于
E0+Ec+20T*u64/(1−u64)
足够。负侧可对 -D 作相同处理。这个条件不需要 softmax 概率精度，因为它直接保证原 OOD 分支，但不能省略原代码实际计算 softmax 的资源和异常语义。当前捕获数据是否满足高侧门由原结果决定，本文不重算。

## 7. 实际 Pocket 绑定与新参考后端的两种验收

### 7.1 证明原后端所需的最小证据

需要同时绑定：
1. 72 行原 capture、mask、pooled/act_input/act2_input/action_logits、PRICE raw logits、原 ACT 权重/B/A/偏置及同一温度 profile；每个张量的 dtype、shape、原字 SHA 和行次序。
2. 捕获现场与候选求值现场分别的实际 Python/Torch build、device/设备架构、CUDA driver/runtime/cuBLAS 或 CPU capability/BLAS/oneDNN、实际加载库原字；版本文本不替代二进制身份。
3. autocast、TF32/BF16/FP16 归约选项、f32_precision/matmul precision、舍入/FTZ/DAZ、线程/dispatch、GELU approximate 与张量布局。不能因 ROG oracle 是 torch 2.9.1+cpu 而填 Pocket 的 GPU 字段。
4. 第一层/嵌套输出归约、GELU、softmax7+entropy、softmax2 的区间证书。每份证书的域必须覆盖对应所有允许 candidate 的实际输入，不能仅覆盖保存的 72 个 baseline 点。
5. E0+Ec+threshold_error 对每个原精确余量的严格比较，和元数据/源/参数的前后身份核验。只有这些门闭合，才能产生独立的新 actual exclusion 证书；本文本或调用者布尔不授予它。

26 个缺失 pooled 原件的纯字节恢复只关闭输入完整性。它不证明任何库函数误差，也不等于新 forward。原 72 个标签无需为这项误差证明重新读取。

### 7.2 声明新参考后端时不能混淆的证据

若选择一个可证明的隔离参考后端，应新建语义、source/runtime/profile 身份，保留原 Pocket backend 未闭合。参考可以使用 F32 原字作精确 dyadic 输入，精确矩阵和与有理 GELU/log/softmax 外包，再输出确定动作或 UNKNOWN。这是新数学消费者，不可冒充未执行的原 torch 路线，也不能安装它来绕过生产资格。

最小的 72 行交叉核验应保存：原所有输入的哈希、每行 preactivation/hidden/最终 gap 的参考区间、原保存 hidden/logits 是否包含、两 ACT/OOD 比较的严格方向。原保存节点是观测点，只需读字节；新区间求值则是独立计费的数学工作。若按原两头嵌套图逐行完整读出，每个参数图至少列出：
72×256×772=14,229,504 个第一层乘积；
72×2×256=36,864 个 base 输出乘积；
72×64=4,608 个 A 点积乘积；
72×2=144 个 B 乘积；
合计 14,271,120 个乘积，另列 bias/归约、72×256 个 GELU 区间和摘要/阈值计算。不能写成“0 模型调用所以 0 数值成本”。可使用已经冻结的精确代数重构减少重复项，但必须另计真实工作，不将表达式合并当原机器位同。

72 个观测包含性通过，只证明这些固定点与该区间实现相容。要覆盖完整 scorer3 A budget，仍须证明所有允许 candidate 的 raw logits finite、同一 pooled/ACT 图/profile、整个摘要盒上的参考算法与原机器误差合同；有限交叉测试不能替代全域论证。若改变 encoder，使 pooled 改变，原 captured-only 定理不再覆盖。

## 8. 下一步最小可改变接口与不干扰前提

固定 pooled 与固定 ACT head 时，PRICE 只经三个可变化的摘要坐标进入 ACT。即使把整个 PRICE 分支的理想输出任意改变到合法七类概率，M 仍限制这条路径。若上述实际误差门被证明，继续在同一 PRICE-only 写集搜索 ACT 翻转就被结构证书排除；这不评价 PRICE 本身的正确性或 Brier 改善。

现存 adapter 图中更小的可研究接口是 act_head.2.A 的 64 个原位置，并保持 B/其他权重和原 parent 锚。固定隐藏 h 时，
Delta D=(B0−B1)Σ_{j<64}Delta A_j h_j。
若 B0=B1，这个写集对 gap 完全无效；即使非零，也仍须核原三层/full-effective 预算、全部保护和因子物理写集，不能仅凭方向存在推可行或质量提高。原 Scorer3A owner 的精确写集不覆盖 ACT A，须另立 reviewed typed-owner 合同；当前不作编辑或派发。

改变 ACT 第一层摘要权重、最后 bias、B 或 encoder/pooled 是不同的参数权限和输入域。它们可能绕开该结构界，但需新的 parent/full-image/cost 与未曝光验收，不是本稿批准的修复。对 encoder 的证明必须包含新 encoder 输出与真实调用链，不能把 captured 72 pooled 当全部未来输入。

低范数神经元不是不干扰证书。要采用外部编译器的 exact splice 理想等价，需要其 dead/pruned 槽及块间连接为零的明确前提；一般非零路径的权重移动和 F32 归约都不继承该结论。本稿没有调用 splice，没有编辑模型，也没有将理想线性合并的 c_j 等同原嵌套 F32 执行。

## 9. 本稿证据状态

已完成：原固定源码图静读、官方候选 v2.9.1 相关分支静读、上述代数证明和条件接口源码编写。未完成/未执行：实际 Pocket backend 全绑定、任何新数组解码或算术求值、实际误差数值证书、参考后端 72 行交叉核验、全 budget 的机器 ACT 排除。captured72 原实际标量由 Root 的既有运行提供，本文不升级其 actual=null。
