# 已有 Q24 仿射层的锚定连续 VJP：坐标、数值与边界

状态：source-only。未编译 Rust、未运行测试或数值入口，未调用 H、Encoder、外部模型、训练或下载。没有参数采用、P 更新或普通 Git ref 修改。

本候选继承 492e1c29068e214c251939afa4f0b7a6d05ea1d5 的有限图 credit 源稿；其实际生产父是 d6473aee54ef87f1ec191b66015b4e4e5a70b857。492e 本身仍是未经 Rust 资格的源候选，本稿不把它当已运行的梯度实现。

## 1. 绑定的两个真实前向

读取的生产原件和完整原文随包保存。

- codex-rs/hepta-neuron/src/multimodal_stem.rs，blob 624e4fcbd86d3d0b6604015db547d0a416b3afa9，21603 B，SHA256 94806c0e0cc3321089d3b4fb874dab95ac7f8eaa2432646f77d937d84c83c176。ModalityProjectorV1::project 使用不可变 row-major 参数；仅 present 分支调用它。missing 分支直接输出零并附 mask。
- codex-rs/hepta-neuron/src/cell_head.rs，blob 43e2259fd71a000c953cad69b85f024e506de1e3，11391 B，SHA256 1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7。CellHeadV1::evaluate 的前 action_width 行为 action logits，随后 value 和 uncertainty 两行；它不把这些行自动注册为环境 law 或真实终值。

令 Q=2^24，W、B、X 表示存储的有符号整数。两者每行的真实前向完全相同：

A_r = B_r Q + Σ_j W_rj X_j，
N_r = trunc_zero(A_r/Q)，
y_native,r = N_r/Q。

Rust checked_div 的负数结果向零截断，绝不是 ties-to-even，也不是 floor。原代码对乘加溢出、结果不能转 i64、输出超出 [-8Q,8Q] 返回错误，没有饱和或 clamp。CellHead 另拒绝负 uncertainty，并输出 abstain=(uncertainty>threshold)。原 API、这些错误和阈值规则全部不改。

## 2. 连续扩展恰好在基点对齐 native

定义归一化实坐标 w=W/Q、b=B/Q、x=X/Q。未量化仿射函数为 h_r(w,b,x)=b_r+Σ_j w_rj x_j=A_r/Q²。

在冻结基点 (w0,b0,x0) 保存 r0,r=(N0,r Q-A0,r)/Q²。新 profile 明确采用

tilde y_r(w,b,x)=h_r(w,b,x)+r0,r，

其中 r0 在本次求导和后续有限差分中固定。于是 tilde y(w0,b0,x0)=y_native,0，且 |r0,r|≤(Q−1)/Q²<1/Q。输出中的 affine_numerator_q48、native_q24、frozen_residual_numerator_q48 分别保存 A0、N0、N0Q-A0，足以精确重建关系。

这是一项明示的连续模型选择。原存储整数本身没有未经定义的欧氏导数。若把整个 native 程序扩展为“先实数仿射、再截断”，它在量化胞内部局部常数、导数为零，在跳跃边界通常没有普通导数；该导数不是本 profile 的 VJP。若每次改变参数就重新选择 residual，则 residual 也随参数变化，不能继续使用冻结 residual 的导数。

本 API 不对前置 F32→Q24 RNE 求导，不把其梯度默认为 1；也不求缺失模态 mask、argmax、abstain、reset、离散 state ID、clock eligibility 的导数。

## 3. VJP 及 raw-word 坐标

给定 row cotangent λ_r=dL/d(tilde y_r)，在冻结基点：

dL/dw_rj=λ_r x_j，
dL/db_r=λ_r，
dL/dx_j=Σ_r Wreal,rj λ_r。

全部 incoming 行对同一 input 必须相加，不能只保留最后一行。对存储 raw-word 坐标 W_rj、B_r、X_j 的导数，还须分别再除 Q。返回值采用归一化实坐标，不能直接当整数改变量。

这里 L 是上游已定义函数的占位符，VJP 不自己选择 loss。对完整 NDU，λ 必须由同一连续状态/模型/输出链反传而来。本实现只检查 seed 的形状、范围、参数和输入绑定，不能凭这些检查证明调用方已建立该链。测试中的标量 pairing 是局部 VJP 对照函数，不是生产训练目标。

## 4. 整数区间为什么覆盖

输入 cotangent 为 Q32 区间 [l_r/2^32,u_r/2^32]，满足 l≤u 且端点绝对值≤2^48。X、W 是精确 Q24 基点。对有符号 X_j，参数梯度的分子区间为

[min(l_r X_j,u_r X_j), max(l_r X_j,u_r X_j)]/2^56。

bias 使用 X=Q；input 使用对应 W 后对所有行相加。乘积端点、min/max 和累加在 checked i128 中完成，不先做除法，没有中途量化。各 λ 的相关性可能使矩形包围偏宽，但不会破坏包含关系。单点 seed 给出精确 dyadic VJP。

可选 outward_q32 将 Q56 结果传给下一层。令 D=2^24>0：

lower=floor(n_lower/D)，
upper=floor(n_upper/D)+1{n_upper mod D≠0}。

Rust div_euclid/rem_euclid 实现有符号 floor/ceil；没有用向零截断，也没有对 i128::MIN 取负。端点逆序或转换后超出 Q32 seed 固定 ±2^48 上限返回 CotangentRange，不饱和、不裁剪。

例如分子 +1 的 Q32 包围是 [0,1]；分子 -1 的包围是 [-1,0]。两者都不能用截零得到 [0,0]。

## 5. 边界、native 重算与有效范围

这是比原 inference 域更窄的 opt-in 连续 profile；拒绝不会改变原前向能力。

- 参数和输入须严格在 (-8Q,8Q)，原 native 在端点仍可合法，本 profile 返回 Boundary。
- 重算 native 输出越界返回 NativeOutputRange，等于 ±8Q 返回 Boundary。
- CellHead 的 uncertainty<0 保留原拒绝；等于 0 或 threshold 返回 Boundary。其余情况只求 affine row VJP，不为 abstain 或 action selector 输出导数。
- 原 CellHead batch 必须与 head 的 encoder digest、generation、cell membership、宽度一致；返回绑定还保留该实际batch的request ID、原input digest和encoder digest。projector 输入是明确的 present-vector 基点；函数不声称它来自真实 Encoder 或 host。
- 参数从现有不可变 ModalityProjectorV1/CellHeadV1 的 getters 读取，没有接受任意 detached 权重向量冒充已绑定 backend。
- seed 绑定 parameter_digest 和 input feature digest；变参数、输入、行数或非法区间会拒绝。digest 是内容绑定，不是授权或科学真实性证明。

在严格域条件下，锚定 affine 输出和参数约束有一个可行连续邻域。API 没有计算完整网络的信赖域半径。保持 downstream hard policy 仍须另核完整选择间隙、全部合法动作和连续链误差；层内邻域不能代替全程序 margin 条件。缺失模态的固定分支是常数映射，本 present-projector API 不以虚构输入代表它。

## 6. 同账户与资源合同

两个方法在 EpisodeRiccatiGraphV1 上调用，要求 private primal 成功完成，并继续使用同一 private EpisodeCounter；不接受新 account、公开累计量或外部 progress 作为真实已付工作。

每次全新输出依次：

1. 先收1 unit，检查 completed primal。
2. 再收1024 unit，才做 bounded batch membership/metadata 读取。
3. 固定 shape 上限通过后预收64(P+I+O) unit，再扫描向量、hash、分配、native replay 与VJP。
4. 每行及末尾沿原 absolute deadline/cancellation checkpoint；失败不退款、不清空前缀。
5. output.started 防止重用同一attempt；错误吸收account，unwind guard同样fenced。若数值完成后末次checkpoint失败，保留arrays但completed=false。

P≤262144、I≤4096、O≤1024，本调用新增结构额度至多17105921。它不是CPU时间、utility fee或Encoder MAC准入；episode总帽不增加。余额不足真实拒绝。原图/P/服务费用、clock、授权和native receipts不动。

时间与空间复杂度均O(P+I+O)。新增有效向量payload在保守每行128B估计下小于9MiB，不把它冒作allocator或主机实测RSS。原参数/batch借用，不clone整模型。最大native row numerator<2^67；Q56 product numerator绝对值≤2^75；最多1024行的input sum≤2^85，均在i128内；相应算术仍checked。

graph_digest只说明数学工作沿哪条完成图与账户发生。它不证明seed是该图的真实feature cotangent，也不把数学返回变成参数采用凭据。

## 7. 全局 canonical NDU 的现有与缺失链

492e canonical credit覆盖固定有限公共图、固定严格policy连续扩展的terminal net value、conditional p与logE坐标。它保留共享child全部incoming、mean-before-flow、完整terminal cost和公共信息时序。

若真实连续模型存在，且θ同时影响state transition、terminal assessment、law、clock或允许的held-P dynamics，须计算所有相应Jacobian/score，再把cotangent累加到同一θ。本affine VJP承担两个实际层的局部运算，不能省略其他依赖。共享参数在多个调用/公共节点出现时须累计全部贡献；已含路径权重的λ不能再无依据乘同一p。本层只累加一个调用内的共享input rows，不伪称已完成跨调用参数归约。

仍未闭合：

- SharedEncoderDriver::encode没有与具体可训练backend绑定的tape/recompute/VJP。已读生产命令driver是IdentityEncoder；recorded/provided feature资格port不是实际Encoder backward。
- JointWorldModelV1是已拟合计数表，按StableId/state/action查联合atoms，没有latent→概率/next-state/terminal/observation-history连续映射。
- CellHead value row或task classification score不是注册真实terminal assessor，不能代替canonical payoff。
- 随机模型score需要同一完整公共路径可微law、公共支持及合法条件化；score/pathwise须保留joint coupling。empirical counts或task softmax不提供该证明。
- 参数采用、量化后全图动作/risk/NDU评估及真实费用/clock仍沿owner/ledger合同。局部VJP成功不意味着正更新，不意味着基础模型已训练。

## 8. 固定源码回归合同

九个新增Rust tests，全部未执行：

1. 原projector的2×2实际参数及native对照；四weights、两bias、两inputs共8个精确中心差商，另有手推dyadic真值。
2. 正负1.5tick截零和冻结residual；native对输入±1word差商为零，扩展VJP非零。
3. interval seed的负系数、共享input累加、正负Q32 outward及i128极值拒绝。
4. 原stem→明确identity fixture→原CellHead的两层局部VJP，同账户两笔结构账；非零mask cotangent不回传为固定presence的导数，不冒作learned Encoder。
5. 原合法uncertainty==threshold在连续profile拒绝，保留先前3行。
6. 变参数/输入的stale seed拒绝。
7. shape、逆序/超帽cotangent、native边界拒绝。
8. 第二行native越界保留第一行/账/原参数。
9. incomplete、取消、不足预算在affine arrays分配前拒绝；预算负例仅给相同固定primal前缀加1025，下一192明确被拒。

原测试/参数/P/clock/caps不改。未来正常Rust门须先由Root审源码与请求，保留首次真实失败，再按测试→fix→fmt；本次未派发门禁。
