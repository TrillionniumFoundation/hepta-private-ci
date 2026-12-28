# 真实 LoadedTaskHeadV1 的有界、锚定连续拉回

## 1. 交付对象与严格范围

本稿绑定生产父 d6473aee54ef87f1ec191b66015b4e4e5a70b857 的真实
codex-rs/hepta-neuron/src/task_head_native.rs：
blob de86c6716dc495f257f16b3f17fea66d13f7b232，12910 B，
SHA256 a75cdad0fbcb4e99141e1b35d6525f595b06a1759e56e32fe0f4df7f3986c227。
NDU 薄接合的源码父是已交付、尚未在本包执行的 c609d30010cb1f2ff6b4b01360f72aa76c334b87；
它继承 492e 图伴随。SOURCE_PARENTS.json 保留完整准确身份。

新增实现直接借用已有不可变 LoadedTaskHeadV1 的私有 manifest 和 weights。
不引入可任意替换的 detached weights，不新增构造成功占位接口。
原 from_artifact、predict、JSONL examples、参数 ABI、SHADOW_ONLY/DENY_ALL 均原字保留。
只薄注册新模块。无新 Cargo 依赖。所有测试、编译、格式化、模型调用及训练实际均为 null。

被实现的是一个明确的、逐节点锚定的实连续扩展在冻结基点的 VJP 包围。
它不是原 f32 字/比特程序的数学导数，不是 Q24 导数，不是原 erf 真函数的替换导数，
也不是自动成立的“全局 NDU→Encoder→联合环境 law”梯度。
本包不实施参数更新、不提交 controller 动作、不改偏好 P、不改 canonical NDU。

## 2. 真实参数与前向

原形状 d=width，s=state_width，r=adapter_rank，K=task_count。
原 loader 约束 5≤d≤4096 且 d=4k+1，1≤s≤64，1≤r≤16，2≤K≤256，
P=d+s+1+2dr+K(d+1)≤262144。因此有效最大 d=4093。
全部 payload 是 little-endian f32，顺序固定：

1. gate feature weights w_g[d]；
2. gate state weights w_s[s]；
3. gate bias b_g；
4. down D[r,d]，按行；
5. up U[d,r]，按行；
6. task T[K,d]，按行；
7. task bias b[K]。

原 state_contract 是 zero_state_only，w_s 确实未参与非零输入运算。
其在本扩展的导数为零；这不适用于另一个非零状态合同。
原 affine 使用 sequential f64 sum/multiply 后 cast f32，非有限结果拒绝。
gate 为稳定 sigmoid 后 cast f32；hidden 是原 finite erf 分支 GELU 后 cast f32；
residual 为原 affine；adapted 是 f32 的 x+gate*residual；task affine 给 f32 logits。
softmax 在 f64 中按固定温度 τ 计算。confidence 与 predicted_class 为硬输出。

predict 先核完整 feature_identity 和 present_mask。新实现仍调用这个真实入口。
原 input feature_layout 名称包含 concat/product/absolute-difference/cosine；
本包没有读到或运行其具体 Encoder/组合生产器，故输入 VJP 仅对传入 d 个 feature 实数坐标。
本包不替不存在的上游生成器假定 abs(0)、cosine 零范数、clamp 或 reset 的导数。

## 3. 唯一冻结扩展

以真实一次 predict 和逐操作回放得到 native anchors：
t̄，ḡ，z̄，h̄，v̄，ā，ℓ̄，以及 native probabilities p̄。
每个连续节点 H 采用唯一的数学残差 δ_H=H_native−H_real(base)，在本次拉回中冻结。
返回记录只包围这个唯一残差；没有允许调用方任取区间中点作为新的残差。
恢复扩展的前提是保留原 artifact、feature words、seed 和本次基点记录。

返回 binding 明示 profile=node-anchored-finite-erf80-cf64-normal64-v1。
在固定局部分支域内定义：
t=w_g·x+b_g+δ_t，
g=σ(t)+δ_g，
z_j=D_j·x+δ_zj，
h_j=G(z_j)+δ_hj，
v_i=U_i·h+δ_vi，
a_i=x_i+g v_i+δ_ai，
ℓ_k=T_k·a+b_k+δ_ℓk，
p_k=softmax(ℓ/τ)_k+δ_pk。

每个节点在基点恰等 native anchor。这里权重、输入坐标是所存 f32 数的实值；
没有 Q24 的 1/Q，也没有“浮点位模式的导数”。
τ、feature identity、mask、结构、generation、revocation、threshold 都固定。
若这些量本身随共享 θ 变化，本拉回不自动提供其额外项。

softmax 残差的坐标和不必是严格数学零；扩展离开基点后也未被声明为概率 law。
返回的是输出 map 的导数，不能作为新 categorical law 的规范化或可行性证明。
原 task posterior 仍不等同环境的 (next_state,outcome,cost,time,observation) 联合分布。

## 4. 原 finite erf 函数的导数

令 κ 为原代码 FRAC_1_SQRT_2 的精确 f64 实值，c 为 FRAC_2_SQRT_PI 的精确 f64 实值。
两常数与原前向来自同一代码/工具链，不将其误认成无限精度解析常数。
G(z)=z(1+E(κz))/2。

在 |s|<3：
E(s)=c Σ_{n=0}^{79} (-1)^n s^(2n+1)/(n!(2n+1))，
E′(s)=c Σ_{n=0}^{79} (-1)^n s^(2n)/n!。
实现对这个有限多项式求导。其导数不是未经说明的 2 exp(-s²)/√π。

在 3<|s|<6，x=|s|，从 r_65=0 向下递推 n=64,…,1：
r_n=(n/2)/(x+r_(n+1))，
r′_n=−(n/2)(1+r′_(n+1))/(x+r_(n+1))²。
设 v=x+r_1，则
E(s)=sign(s)[1−(c/2)exp(−x²)/v]，
E′(s)=(c/2)exp(−x²)[2x/v+(1+r′_1)/v²]。
负侧的两个符号抵消，E′ 为偶函数。所有分母必须严格远离零。

在 |s|>6，E(s)=sign(s)，E′=0；
因此 G′ 正侧为1、负侧为0，不能把整段 GELU 导数也写成0。
一般 G′(z)=(1+E(κz))/2+κz E′(κz)/2。
在 z=0，G′=1/2。代码为这个可精确说明的点保留直接分支。

任何 s 包围接触/跨越 ±3、±6 或不能确定原分支，一律 UnresolvedBranch。
不声称这两个有限近似分支处可微，也不把单侧数值代入当完整导数。
已返回成功只覆盖冻结基点所处的开放连续分支；不保证任意后续更新仍在其中。

## 5. sigmoid、softmax 与完整反向

gate 的导数是 σ(t)(1−σ(t))，其中 σ 是精确实 sigmoid。
乘积融合中另一因子使用锚定的 native ḡ/v̄。
把导数替换为 ḡ(1−ḡ) 会在原 f32 gate 已舍成1而实 σ′>0 时错误归零。

令输入 seed 为 λ^ℓ、λ^p，各自是 K 个有界区间。
对本次精确实 softmax 值 s：
c_k=λ^ℓ_k+s_k(λ^p_k−Σ_j s_j λ^p_j)/τ。
数值实现包围 s，而不是把 native f64 probabilities 当作精确 s。
seed 中所有合法实向量均被区间计算覆盖；关联性丢失只会扩大包围。

随后反向：
∂T_ki=c_k ā_i，∂b_k=c_k，ā_i=Σ_k T_ki c_k；
x̄_seed_i=ā_i，g_seed=Σ_i ā_i v̄_i，v_seed_i=ā_i ḡ；
∂U_ij=v_seed_i h̄_j，h_seed_j=Σ_i U_ij v_seed_i；
z_seed_j=h_seed_j G′(z̄_j)，∂D_ji=z_seed_j x_i；
x_seed_i+=Σ_j D_ji z_seed_j；
t_seed=g_seed σ′(t̄)，∂w_gi=t_seed x_i，∂b_g=t_seed；
x_seed_i+=w_gi t_seed。
所有共享坐标按 += 累积；没有丢掉 residual skip 或 gate 分支。

返回参数向量保持第2节原 payload 顺序，state span 为零。
该 VJP 不包含温度梯度、hard class/accepted 的导数、缺失模态替代分支、参数再量化或参数采用。
本包的解析/差分测试只是验证这些导数的对偶配对，不把测试线性函数作为生产 NDU 目标。

## 6. 向外 binary64 的前件与拒绝

所有进入严格区间算法的 endpoint 必须是有限 normal 或 ±0。
分类使用原位 to_bits，不用可能把 DAZ subnormal 比为0的浮点比较决定分类。
所有非零 f32 subnormal 参数、输入或已记录 native tape 字也保守拒绝。
原 loader/predict 对此的较宽允许域不变；严格 API 是 opt-in 更窄 profile。

每个基本加/乘/除结果以相邻 next_down/next_up 包围，前提是 IEEE 基本运算返回精确结果
两侧邻近的可表示数，且编译器不施加 fast-math 重排/融合破坏声明的操作序列。
不依赖 std exp/erf 正确舍入，也没有固定“给 libm 加若干 ULP”的假设。

端点零只在可证明精确零时接受：结构零乘法、零分子、或两实数恰好相反的相加。
非零算式下溢为0、实际 subnormal、nextafter 进入 subnormal、有限溢出或邻接到无穷均 unresolved。
区间分母跨0也 unresolved。正常输入上的保守假溢出拒绝是允许结果。

因此不会用 ±最小 subnormal 去包围一个被 FTZ 冲成0的未知结果。
不声称少数测试可以证明任意 FFI 修改浮点环境后的有效性。
原 native predict 与回放要求同一稳定原运行环境；逐字 replay 是观测一致性检查，不是环境认证。
源只在这些明确基本运算前件下给数学包围；宿主浮点环境仍由后续资格明确记录。

## 7. 不调用 libm 的指数包围

只需要 exp(x)，x≤0。
x=0 精确返回1。x≤−64 时利用 e>2，返回 [0,2^−64]。
这故意允许宽区间，而不是把小真值写成精确0。

其余取 r=−x/128∈(0,1/2)。若缩放产生 subnormal 或0，拒绝。
在正常域内乘 2^−7 精确。以基本向外运算计算
t_n=r^n/n!，Σ_{k=0}^n t_k，最多 n=40。
n≥1 时以后各项比值≤1/[2(n+1)]≤1/4，故
Σ_{k>n}t_k ≤ t_n/3 ≤ t_n。
当已算 t_n 上界≤2^−70 或到40项，给上端加该上界，下端不加。
取倒数后连续平方7次，最后交已知值域 [0,1]，包围 exp(x)。

有限 erf 多项式可在第 n 项包围绝对值≤2^−70 且以后比值上界≤1/2 时提前停止；
余下有限项的绝对和≤当前项绝对上界。
值的余量还乘 s，导数直接加对称余量。这是对同一80项函数的余项包围，
不是运行时悄悄改变声明的函数或把早停算法本身当导数。

softmax 先在未除温度的精确 f32 logits 中选最大值，再作 (ℓ_k−ℓ_max)/τ。
至少一个分子精确0，因而分母区间下界正。
这与实 softmax 恒等，但 native replay 仍保留原代码先除 τ 的浮点顺序。
这种不同计算顺序的差只进入冻结残差，不改变原预测。

## 8. 工作、内存和失败前缀

形状取自不可变 loaded 对象，不接受外部 shape report。
同账户包装先 charge(1)，核私有成功图，再 charge(131072)，然后
charge(256(P+d+K+r)+8192(2r+K+2))。
这些收费全部发生在扫描参数/输入、哈希、克隆 identity、分配数值向量或任何 forward 之前。
最大新增结构单位为70,733,825；它不提高当前账户的200m或任何已有上限。

这是一份明确的保守结构 tariff，不是测得的 CPU 秒、MAC 成本或 utility fee。
主张的有限性来自原尺寸帽、最多2次原前向操作序列、有限非线性循环和一次反向。
每个 affine/reverse term 固定工作；每个 exp 最多40项/7平方，series最多79更新，fraction最多64更新。
既有 WorkControl 的绝对 deadline/cancel 沿同私有 counter 反复 checkpoint，未创建替代账户。

逻辑向量 payload 上界使用
16P+256d+256K+512r+262144，须≤10MiB。
它覆盖记录/工作向量的逻辑元素字节；不声称 Rust allocator capacity 或进程 RSS 恰等该数。
原 loaded 参数、原输入 artifact 的持有费用与内存属于调用者既有对象；不把其历史成本退款。
原 predict 的分配/宿主 abort 不会被假造为普通 Result 成功。

Progress 私有、非 Clone、无 reset。每个尝试至多1次真实 predict 和1次 bitwise replay。
Err 保存已经取得的 native return、tape、anchor、数值数组前缀和第一错误。
数值数组在 completed=false 时只可检查，部分零不构成完整导数。
NDU 外层 completed 还包含最后同账户检查；numeric completed 单独不等于账户继续可用。

wrapper 的普通错误和 unwind 都吸收到账户首错；已经付出的工作不会退款。
若别的 scope 在本次已准入期间吸收账户，保留本次真实前缀，最终检查拒绝。
没有 owner/Head 参数变更，没有 fresh-account 入口，没有 detached spent 报告反写。
最外层错误保留真实 Work failure；不会用一般 numeric Interrupted 覆盖它。
一次小图的预算成功也不能推广成完整竞争图在200m全局预算成功。

## 9. 如何与 canonical NDU 接合，以及还缺什么

既有 492e 图信用来自固定有限公共图、同一连续扩展和固定严格策略的 scalar Riccati 递归。
如果真实已注册终值评估 Y=h(o,θ) 存在，叶信用 λ_Y 的对应 output seed 为
λ_o=(∂h/∂o)^T λ_Y；多叶/多调用点须求和。
若 head 同时影响 joint law、完成时钟、披露、费用或 held系数，还须加入这些坐标的全局信用项。
本模块能消费这种已建立的输出 seed，但不能凭 digest、图完成状态或 task probability 自证其成立。

当前真实缺口包括：
- canonical terminal-assessor 对此 task 输出的可调用、绑定 VJP；
- Encoder/完整 feature producer 的 backward/tape；
- latent→(next state,outcome,cost,completion/public observations) 联合 law 的可微绑定或合法 score；
- 参数改变时 reset/first-passage、离散 mask/argmax、量化边界与新支持的处理；
- 真实训练 optimizer/adoption、费用时钟资格与效果评估。

没有拿 BSDE Z 当参数梯度，也没有用局部 reward/softmax 训练代替全局 utility。
实际随机模型的 score 项只有在真实同源概率及支持/可积条件成立时才能接上；
一个固定有限 artifact 的 task posterior 不满足这些条件的自动证明。
本包仍是具体真实 Head 的可复用数值后端及账户接缝，不是全基础模型训练完成。

## 10. 固定未运行资格

新增13个 tests：neuron6个真实artifact/路径测试、neuron4个数值边界测试、NDU3个同账户接合测试。
包括全参数解析向量、positive/negative tail、独立 dyadic 中心差分、softmax 温度/硬tie分界、
有限多项式交错和界、fraction奇偶性、±0/subnormal/overflow/分支交叉、
真实 predict 后中断保留、stale identity、充分/不足预算和取消。
测试入口不调用模型下载、不加载真实 checkpoint、不执行 Encoder，不更新任何参数。

这些是尚未编译/运行的 source fixtures，不是 PASS。
正常门必须加入 codex-hepta-neuron 与 codex-hepta-ndu；不得继承此前仅 NDU/Bellman 的通过数。
Root 后续审 exact 集成父和预算，单独冻结正常请求后执行。所有首次失败须完整保留。
