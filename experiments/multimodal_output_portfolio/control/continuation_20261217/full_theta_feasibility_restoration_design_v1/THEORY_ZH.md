# 三分配律共同可行性恢复与受约束局部方向

## 0. 固定问题与结论范围

本附录使用 NEGATIVE_RESULT_ZH.md 与 TRAIN_EVIDENCE.json 绑定的训练原件。以下证明为纸面证明，没有执行数学程序。固定 θ 是同一个 827123 维、16 block、box4 内的模型参数向量；实际候选必须保存完整 F32 字节。所有节点、四种输出、状态流和 policy 使用这一个 θ，不引入逐节点独立的自由 q。

固定 8 个 train context、每树 73 个物理叶、原 32 个 κ、三个分配律 C/F/L、三个原 profile。C 表示 continuous_q；F 表示 fine64_q；L 表示 legacy_hamilton16。固定 preencoded bank，不把 adapter 训练宣称为外部基础 encoder 已训练。

对完整实际 checkpoint 定义
Q_{ℓ,c,m}(θ)=Σ_i μ_{ℓ,c,i}(θ) z_{c,i,m}(θ)，
其中 z 是实际 codec 解码后对原训练 target 的精确质量，ℓ∈{C,F,L}，m∈{text,image,audio,video}。因此有 96 个实际质量坐标，而不是只验某一种 law 的 32 个坐标。

主目标仍是原 continuous_q / implicit_cubic_q8over9 的全局递归 NDU J(θ)。mean 是等预算比较臂；三个 profile 分别报告。此处不将它们平均成另一个优化目标。

## 1. 上限行、共同不可行起点与真实 Phase I

### 命题 1：文字上限使全行严格 Slater 不可能

对任意固定 context，若全部叶质量 z_i∈[0,1]、全部 μ_i>0、Σμ_i=1，则

Σ μ_i z_i≥1 当且仅当每个 z_i=1。

证明：1-Σμ_i z_i=Σμ_i(1-z_i) 是非负项之和，且每个 μ_i>0。和为零当且仅当各项为零。

当前 all-five-action 的 C/F/L 每个动作至少 1/16；两层固定机会概率也为正，所以每个物理叶的概率都严格为正。原每个 text κ=1，因此可行性要求每个到达叶的 text 质量恰为 1。原 text quality=1-byte_edit_distance/max_length；这等价于该叶解码文本与对应 target 字节完全相同。

无论 θ 是否连续、可微或采用 F32，Q_text≤1 已经排除了 Q_text-κ_text>0。缺少全行严格 Slater 不等于问题无可行点；它说明必须按边界面/确定性输出约束处理这些行，不能用全行正 margin 的证明。

真实 baseline θ0 的 C/F 各有 16 个 κ 失败，所以它还不是三 law 的共同可行点。任何从 θ0 出发并声称整条线段都满足 κ 的论证，都已在 λ=0 处失败。参数路径经过 tanh、softmax、F32、codec、Hamilton 后，也不是旧 q 线段的二次式。

### 不回退的精确定义

后继任务新增的训练不回退以同一 live baseline 为锚：

Q_j(θ)≥Q_j(θ0)，j=(ℓ,c,m)。

与原 κ 联合，相当于
Q_j(θ)≥b_j，b_j=max{κ_{c,m},Q_j(θ0)}。

这里没有改变 κ；它是另外增加的 baseline nonregression 条件。旧训练资格只用了 κ，不应被回写成 b。每个 b_j 都必须由原保存的精确有理数比较形成，不能用两臂中更弱的值、均值或事后阈值代替。

定义真实残差
v_j(θ)=[b_j-Q_j(θ)]_+，
Ψ∞(θ)=max_j v_j(θ)，Ψ1(θ)=Σ_j v_j(θ)。

所有质量使用同一 [0,1] 单位，因此本设计不引入按结果调节的行权重。Ψ∞=0 当且仅当 96 个联合质量条件全部成立。正残差是真实未完成恢复，不能由 NDU 的正 gain 抵消。

### 共同恢复保持公平

从原 θ0 开始，只优化质量残差的共同 Phase I，不使用 mean 或 NDU 分数选择恢复起点。只有得到实际通过的 θF，才复制同一完整 θF 字节作为两个目标臂的初值。Phase I 的费用单列，两臂收到相同恢复结果、相同约束、相同搜索菜单和各自相同预算。

这不会保证存在 θF。甚至在有界的简单模型中，若
Q1(x)=1/2-ε+x，κ1=1/2，
Q2(x)=1/2-x，Q2(0)=1/2，0<ε<1/4，
恢复第一行要求 x≥ε，而第二行不回退要求 x≤0，二者不可同时成立。这个反例解释为什么不能承诺“反复缩步必然闭合”。

## 2. 可审的 elastic 线性模型与其有限结论

在当前已接受训练点 θk，固定真实 Q_j^k，选代理梯度 a_j，构造锚定模型

M_j(d)=Q_j^k+a_j^T d。

令 K_k={d: θk+d∈[-4,4]^P，||d||∞≤ρ}，ρ>0 在执行前冻结；0∈K_k。先求

min t
s.t. t≥0，d∈K_k，
     M_j(d)+t≥b_j (全部 96 行)，
     M_j(d)≥Q_j(θ0) (全部 96 个训练不回退模型行)。

当前点若保持 baseline nonregression，则 d=0、t=Ψ∞(θk) 总是该模型的可行解。原 κ 无须预先可行。文字行在“保持实际文本字节”的局部表示中使用 M_text=1，不使用 soft cross-entropy 的绝对值作截距。

为了避免用 step penalty 换取正违约，按固定字典序处理：
第一层最小化 t；固定它的最优值后最小化 Σs_j，其中
s_j≥0、s_j≥b_j-M_j(d)、s_j≤t；
再在前两层的最优面上最小化 d^T H d/2，H 正定且预先固定。

这个次序有明确数学含义。直接 min(t+λ||d||²) 的解可以选择正 t，即使存在 t=0 的模型点；它不能被当成“已恢复模型可行”的证明。实际数值求解若只达到容差，也只能报告保存系数下的真实 residual，不能把 solver success 当作 exact t=0。

### 命题 2：模型保证与实际保证必须分开

若上述线性约束和界非空，第一层最优值存在；在有界 K_k 上，可将 t 上界限制到已知可行 t0，使可行集紧。若 t*=0，则该线性模型有满足全部 b 的方向。若精确对偶证书证明 t*>0，则只证明这个线性模型在 K_k 内不能恢复；不证明原非线性共享模型、别的 trust region 或别的 Hamilton cell 无可行点。

没有代理误差界时，t*=0 也不证明实际 Q(θk+d)≥b。该模型的作用是提出方向，最终接纳仍以完整 F32 checkpoint 的实际三 law 结果为准。

### 最小可用的代理 Jacobian

在同一 current-anchor 实际 tree 上，可以复用附着于同一 θ 的 73×4 soft 质量张量。对 C 使用连续 floor-mixture 概率与 soft 质量的乘积法则；F 的提案梯度暂复用 C 的梯度，但它的真实截距、b 和验收仍独立。对 L，先把 current-anchor 的真实 Hamilton counts 作为常量，对内容质量求导；并将“候选 Hamilton counts 与 anchor 完全相同”作为此局部方案的实际 endpoint guard。

因此，非 text 的不同质量 VJP 最多为 8 contexts×3 modalities×2 families=48 个。它不是 96 个独立神经网络，也不把 fine64 的离散 count 当作可微。text 通过实际解码不变条件处理，完整 24 个 text/law 质量门仍保留。

若后继实现改用 codec 对齐的 soft 质量，应显式命名新提案代理；不得更改实际 codec、质量公式、κ 或主目标。旧 soft_quality 的音频归一与真实 PCM 评分并不完全同式，见第 6 节。

对单个 smooth 分配节点：
q_i=(1+11p_i)/16，dq_i=(11/16)dp_i。
对物理叶 μ 的导数必须同时包含根 reach 与 child q 的乘积法则。对连续质量：
dQ=Σ_i z_i dμ_i+Σ_i μ_i dz_i。
对固定 legacy counts：
dQ_L^cell=Σ_i μ_{L,i}^anchor dz_i。
所有这些 VJP 必须收缩到同一参数排列，不能将每个 actor 的 q 分别独立优化后声称共享 θ 可实现。

## 3. 可证明的局部安全命题

### 命题 3：带单侧误差界的充分条件

假定对每个真实质量坐标，在某个方向集合内已经证明

Q_j(θk+d)≥Q_j^k+a_j^T d-E_j(d)，E_j(d)≥0。

若方向满足 Q_j^k+a_j^T d-E_j(d)≥b_j，则实际 endpoint 满足全部联合质量约束。证明只需逐行代入。原阈值和所有 law 都未改变。

一种足够条件是：在同一 smooth regime，真实函数存在梯度且梯度 Lipschitz 常数为 L_j，并已证明
||a_j-∇Q_j(θk)||*≤e_j。
此时可取 E_j(d)=e_j||d||+L_j||d||²/2。

该命题没有自动适用于当前实际函数。F32 参数、F32 policy 输出、codec rounding、UTF-8 argmax、Hamilton 分配与公开相等关系都可以产生平台和跳变。旧 frozen-feedback VJP 没有给出 e_j 或 L_j，也没有覆盖这些离散边界。把代理截距改成真实 Q_j^k 只能消除 anchor 的值偏差，不能消除梯度或有限步长偏差。

即使是 smooth 情况，a_j^T d≥0 也只是一级条件；当一行当前恰在 b 上且一阶变化为零时，负的二阶项仍可能使它失败。不能仅凭 tangent halfspace projection 声称实际不回退。

### 实际 Phase I 接纳规则

每个预先冻结的候选完整保存 F32 checkpoint 后，重新生成全部 8 个 train tree，检查完整性、原域、同公开历史同 actor、三 law 全菜单，并计算所有真实 Q。

候选须先满足全部 baseline nonregression；文字 target 字节、合法菜单和原 NDU 域等结构 guard 也必须通过。然后仅以真实有理 (Ψ∞,Ψ1) 的严格字典序下降选择恢复进展。第一项相同才比较第二项；如果没有严格下降，则不接纳新的恢复点。NDU 不用作恢复阶段的 tie-break。

该规则保证每个被接纳的恢复点都保持指定 baseline nonregression，并使所报告残差下降。它不保证有限预算内达到零，也不保证存在可接受的非零方向。基线保存为回退原件，但不标作共同可行。

所有实际候选仅证明 endpoint。没有 interval/cell-path 证明时，不声称完整参数线段满足任何 κ；baseline 本就不可行，更不能把 Phase I 的线段称为可行射线。

## 4. Hamilton 跳变与不删菜单的处理

在 5-action 情形，原 L 为
q_i^L=(1+H_11(p)_i)/16；
原 C 为 (1+11p_i)/16；
原 F 为 (N+11H_N(p)_i)/(16N)，N=2^60。

Hamilton 的基础 floor f_i=floor(Kp_i)，余数 r_i=Kp_i-f_i，m=K-Σf_i。选余数最大的 m 个，平局按 action 索引小者优先。保持 f 与所选集合 S 的一个 cell 可由
f_i≤Kp_i<f_i+1，
以及所选 i、未选 j 的余数排序描述：i<j 时 r_i≥r_j；i>j 时 r_i>r_j。

这些是 p 空间的条件；其在同一共享 θ 下的原像通常非凸。一个固定 count 向量也可能来自多个此类 cell；单个 cell 仅是局部足够限制。strict tie 条件不能在数值 QP 里悄悄改成无条件容差通过。

最小后继方案只在 actual endpoint 重新核全部 72 节点的旧 L counts。若变化，则记录 CELL_EXIT，不能继续使用“legacy law 常量”的局部模型保证；该候选在本固定 cell 方案中不接纳。允许跨 cell 的更大方案需要一个单独冻结的新菜单，完整实测后才可接纳。此设计不枚举所有 cells，不宣称固定 cell 覆盖全共享策略类。

### 命题 4：Hamilton 的统一 TV 界

余数之和 m∈{0,…,4}。前 m 个余数的和 s 满足 s≥m²/5。故

TV(H_K(p)/K,p)=(m-s)/K
≤m(5-m)/(5K)≤6/(5K)。

乘以 11/16 的 floor-mixture 因子，得到
TV(q^L,q^C)≤3/40，
TV(q^F,q^C)≤33/(40N)。

同一个 checkpoint、同一个实际机会/codec 核、每个共同历史均满足该节点界时，将 STOP 视作吸收状态，最多两次 action 分配可通过 coupling/两核 telescoping 得到叶 law TV≤2δ。对质量 z∈[0,1]：

|Q_L-Q_C|≤3/20，
|Q_F-Q_C|≤33/(20N)。

这个界保持全部物理分支，不以混合平均误差代替逐 context 条件。一般质量区间要再乘其长度。它不控制不同 checkpoint 的 feedback/内容变化。

legacy 的 3/20 界过松，给所有 κ 加该 buffer 往往已超过质量上限；任何正 buffer 对 text κ=1 都不可能。fine 的界虽然小，也不能消除它的实际验收行。当前 baseline 的 C 和 F 同时失败，不能把共同不可行性解释为只有 fine rounding 的错误。

## 5. text 的可实现等式面

原 utf8_tokens 在合法 prefix 的 allowed token 集合上取 argmax，平局选最小 token ID。固定旧 decoded target prefix 与旧 token w，要在此位置保持选择不变，充分且逐位置必要的条件是：

logit_w>logit_j 对每个允许 j<w；
logit_w≥logit_j 对每个允许 j>w。

逐 prefix 归纳可保持同一字节串和 EOS。普通位置的 EOS=256 要严格胜过所有允许的较小字节；保留位置 63 的 allowed 集合仅含 EOS，条件为空，也不读取该行。

原 initial-memory text route 在每个 context 只有 σ=0,-1,+1 三种 head 输入 view；每树 76 次 head 中有 19 次 text emission。可用三种 view 的证明加真实重复字节同一性减少证明表示，但不能跨 context 合并，也不删去原 19 次实际调用/产物验收。

这些条件可以作未来确切 logit guard，或直接用完整候选 codec 字节相等作为 endpoint gate。它们不要求 text soft score 达到 1。在实数运算中，有限 logits 的 softmax cross-entropy 对此非平凡词表严格为正，故 1/(1+cross_entropy)<1；实际 F32 loss 可能舍入为 0。无论保存的 soft score 小于 1 还是恰等于 1，都不能代替 actual κ 门；前者会制造代理的假不可行，后者也不构成实际解码正确的证明。

若只检查 endpoint logit 和 bytes，证明仍只覆盖 endpoint。若要保证沿参数路径全程不变，需要另有真实 F32 计算/舍入与 logit 间隔的区间证明；本包没有提供该路径证明。

## 6. 可分离的代理误差，及一个可证明的 codec 局部界

为分清误差，固定实际 checkpoint 的实际 raw F32 head z，把这些字解释为精确实数。对 image/video 令 a=127.5(z+1)、target t∈[0,255]、D=255；对 audio 令 a=32767z、t∈[-32768,32767]、D=65535。定义 codec 对齐的连续质量

q_align=1-mean((a-t)^2)/D²。

这不改变原实际 codec 或质量；它只是后继可命名的新 soft 内容代理。原 soft_quality 的 audio 使用 target/32768 和除以 4 的形式，与上式不完全相同，不能声称已是原 PCM 评分的精确连续扩展。

原 emit 接收 F32 z 后执行 binary64 表达式和 ties-even 整数舍入。audio 的 32767×F32 字最多需要 39 个有效二进制位，有限范围内能由 binary64 精确表示，所以样本误差 e≤1/2。image/video 的加法与乘法各按 binary64 舍入，绝对输入到整数舍入前误差小于 2^-44；因此可统一取 e=1/2+2^-44。边界 clamp 对 [0,255] 内的理想 a 不放大该误差。

由于 |a-t|≤D，有
|(a_round-t)^2-(a-t)^2|≤2De+e²，
故
|q_actual-q_align|≤2e/D+e²/D²。

这是同一实际 raw head 下的有限量化界，不是 θ 梯度界。在固定同一实际叶 law 下，质量期望的差也不超过该 modality 的界。text 不使用这个 MSE 引理，而使用第 5 节的 exact bytes 条件。

该全域像素界未必足以证明本实验中很小的 κ 裕量，不能以它把实际门放宽。更关键的是，old frozen-feedback graph 在新 θ 下未必产生实际 feedback graph 的同一 raw head；它还存在未界定的 feedback/head/state 偏差和真实概率变化。因此这个可证明的 codec 部分不能被包装成完整代理误差证书。

对质量的概率/内容差分恒等式已在 NEGATIVE_RESULT 给出。对 NDU 则应区分：
固定图上的 soft-content/概率偏差、实际 codec/Q32 偏差、反馈导致的状态与 actor 偏差、public partition 成员变化。
当前三个 train checkpoint 的成员关系相同，最后一项在这个结构比较中没有出现；不代表未来候选永远不变。任何 member/key/actor 验收失败均要保存为独立 defect，不能丢叶或换成 latent 标签合并。

## 7. 恢复后的 constrained local direction

只有实际 Ψ∞=0 且全部结构/域门通过，才进入目标优化。令 θF 为同一恢复 checkpoint。对每个 arm 的目标代理梯度 g_arm，可求有界局部方向

max_d g_arm^T d-d^T H d/2，
s.t. d∈K，
     Q_j(θF)+a_j^T d≥b_j (全部 j)，
     以及显式保留的模型 cell/text 条件。

如已证明第 3 节的 E_j，应将它从左端扣除；否则这是提案模型。数值 QP 的 KKT/对偶残差至多说明其自身线性/二次子问题，不说明神经网络全局最优。所有方向再经完整 F32 生成与原实际 96 行接纳，最终仍要求主 J 的原 2^-32 unquantized 严格改善标准。

两臂使用同一 θF、同一代理质量 Jacobian/可行域、同一候选数量/顺序/精度/资源上限；只有目标 g_mean 与 g_NDU 不同。mean 臂在最终主 NDU 上更强时必须如实保留。不能从 heldout 选步或给 NDU 臂额外修复。

局部 Pareto 型条件有助于设计方向，但不保证原非凸/离散目标的共同改善，也不保证某方向同时改善全部三个 profile。三个 profile 继续逐一报告；任何新增目标不回退要求都应在新合同中单列，不能默默用平均分替代它。

## 8. 本文证明了什么，尚未证明什么

已证明：上限行的等式性质；非严格可行起点的 elastic 模型可行性；带真实单侧误差界时的充分接纳条件；Hamilton TV 界；text decoder 的逐 prefix 保持条件；同实际 raw head 的非 text 量化误差界；以真实残差下降接纳时的已接受点性质。

未证明：存在三 law + baseline nonregression 的共享 θ；代理梯度到实际 F32/codec 函数的误差界；Phase I 有限步成功；Hamilton cell 内或跨 cell 的全局收敛；公开分组永不变化；heldout 泛化；全参数全局最优；外部 encoder 已训练；旧 fixed-catalog upper 可转移。

这些未证项是实际方法的边界。后继代码只能在真实完整验收后报告具体 accepted checkpoint，不得从本附录直接生成 success 状态。

