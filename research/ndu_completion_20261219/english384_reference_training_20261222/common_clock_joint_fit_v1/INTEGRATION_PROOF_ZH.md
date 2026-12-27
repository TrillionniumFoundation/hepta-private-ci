# 完整 FIT64 common-clock 接线与联合拟合证明

## 1. 新实验与保留边界

本包是固定原 FIT64 保存输入上的新有限参考实验。它新增 common-clock phase graph、一个 scalar utility teacher、一次 κ=1/4 的 200-update 联合 critic fit、八个原格式 typed head、320 行实际整数读出及同 law 的固定 policy 评估。它不修改已运行的 f=0、atomic Φ、stable critic、CAL/TEST 或 secant 输出。原 270 件共 3,385,870 B 输入逐件全读并首末核对。旧 RESULT 仅全字节核验，不解析其中 CAL/TEST。

保留原完整 384+384+32 actor 输入和原 Q24/RNE、Q32 clip、scale64、唯一最大否则弃答规则。根动作0的语义变为 paid compiled LR，因此必须生成新目标、新权重和新 provenance；旧文件名中的 emit 仅作为 component0 的历史存储名。独立 cheap LR 是另一预承诺程序，无 query/P 调用。

## 2. Episode、信息与状态

注册的有限 Episode 从 T=0 开始。I0 只含左右 prefix 文本及 side 索引。两个 prefix encoder 按 L、R 顺序各占一个声明服务单位，P0=(0,0) 持有，成功末端公开对应保存的 384 词。T=2 后使用 post-prefix 时钟 t=T−2，截止 t=9，即 Episode 截止 T=11。单位不是测得的物理秒。

owner 输入中的 episode_id、split、root mass、receipt/file ID 为审计域；full/continuation 是服务执行器持有的潜在表，只有该侧 Refine 成功末端才公开。labels 永不作为 actor/分组特征。图节点按完整已公开 event 序列、控制状态和当前 query 输入条件化，不把 LR/RL 无条件合并。true P 是评价状态；本注册 profile 下它是公开 history 的固定函数。actor 只读 paid P 服务返回后的 P_hat；未执行旧 P estimator。oracle 使用完整文本/历史而800 actor更窄，此表示差另报，不能当模型漏斗已闭合。

图只接收本次构造器创建并经原 phase transition 产生的对象。check_state 不是外来 dict 恢复或授权验证器。pending、queue、phase 不从磁盘恢复。本实验注册 nominal successful finite service law；原 kernel 的明确失败/未结算路径保留，但没有从真实运行推得生产 failure law。

## 3. 完整程序菜单与费用

根先执行一次 paid query，随后四个后继：
- action0：full L → full R → head L → head R，后面不再 query/P；
- action1/2：该侧 Refine → paid P revelation →下一 paid query；
- action3：立即弃答。

非根 action0 是 head L → head R，其余 Refine/Abstain 同上。每个 head 在启动时置 paid bit、预留预算；仅成功返回才置 completed bit 和输出。原单侧返回后另一侧失败不能抹掉已完成输出，也不能补造缺失输出。承诺的 EmitPair 在两个 head 之间没有另一次控制决策；这个 partial completed 状态仍完整进入 phase 图。

五维 limit=(4,2,24,12,2)，分别为 encoder、task_reader、critic_reader、control、preference。每次 query 预留 (0,0,8,4,0)，P 服务 (0,0,0,0,1)，Refine/head 各相应一单位。逐步核 used+held+remaining=limit。服务开始收费并预留，返回结算，未知结算保留 held。两次 prefix 已用 encoder=2；终端 G 只计一次：
G=−eL−eR−E/32−H/1024−(query_count+P_count)/4096。
driver 是递归偏好项，不重复称为物理费。

同时评价10个独立预承诺 history∈{空,L,R,LR,RL} × {emit,abstain} 程序。主 cheap comparator 为 fixed_LR_emit；它没有输入相关的免费 gate。候选 root action0 仍比它多一个 query 费用和一个服务时长。一般 common-clock 下 break-even 不能只减一个固定常数；必须比较完整 phase backup 所得的两个值及各输出风险。

## 4. Late-reveal 算子与完整根

a(P)=(4Q32−PL−PR)/(256Q32)∈[1/128,3/128]。
固定服务内 P 持有，h=1，E=exp(4ah)，
F_E(y)=4Ey/[4+(1−E)y]，y∈[-4,0]。
分母≥4，F 对 y 严格递增，F 对 E 非增，区间不爆炸。服务内没有额外相关信息，故 backup 是
F_E(Σ count_child V_child / count_parent)，而不是 Σp F_E(V_child)。
48 项正 Taylor 与 term49/(1−u/50) 尾界给 E 包围，尾界<2^-192；逐节点向外舍入到 Q96。代码使用有理数与8192-bit限制，不把 exp 当精确有理数。

DP 在完整合法有限菜单上取 value 最大值区间。它没有声称风险约束最优；标量 oracle 不输出一个伪造的最优风险。固定实际 Q32 policy 的风险另外按真实 multiplicity p 递推，绝不乘 nonlinear utility 的 secant。

完整根在每个 I0 条件下，先接 R prefix backup，再接 L prefix backup，最后混合初始 I0 质量。post-prefix 平均值和 Episode 值分别保存。没有把 after-prefix 无权平均正 gain 推成 Episode 正 gain。

## 5. 新目标与一次 /64

每个原 episode 的5个合法 history 形成320行，掩码槽数896。图的 scalar oracle Q interval 取中点作为固定拟合代表，保存未缩放有理 Q，以及另存的 Q/64。原 critic_fit 仍只执行一次 (n/d)/64 到 F64。加入逐项 bitwise caller/design 接合，避免 bridge 已除64后再除一次。teacher enclosure 半宽与有理到 F64 的 utility 单位误差分别报告。

新 metadata 将 COMMON_CLOCK_OBJECTIVE、COMMON_CLOCK_NORMALIZATION、当前 source freeze 和实际 epoch 首照绑定到导出 provenance。原 NORMALIZATION 保留字节，其旧步长及训练陈述不冒用于新算法。

## 6. 未裁剪联合凸目标

令 z_i=(x_i,1)，A_i 为该行合法动作，k_i=|A_i|>0。令 e_ia=θ_a·z_i−y_ia，仅对 a∈A_i。
B_i=I_A−(1−κ)11ᵀ/k_i，κ=1/4。
F(Θ)=(1/N)Σ_i e_iᵀB_i e_i+λΣ_a||w_a||²，N=320，λ=1/1024，bias 不罚。

B_i 的常数方向特征值κ，合法对比方向特征值1，故目标凸；正均值锚保留绝对 value 语义，未任意平移 NDU value。此结论针对未裁剪的实仿射预测。部署 clip loss 不被称为凸目标。

∇_aF=(2/N)Σ_i 1[a∈A_i] z_i[e_ia−(1−κ)mean_A e_i]+2λ(w_a,0)。
H_(a,r),(b,s)=(2/N)Σ_i z_ir z_is B_iab+2λ1[a=b,r=s<d]。
实现每次只用同一个旧 W/B 计算完整 residual、完整 joint gradient，再生成所有列候选。

## 7. 联合 L 与实际下降门

两个各自有效的上界为：
L_op=(2/N)Σ_i ||z_i||² ||B_i||₂+2λ；
L_G=max_(a,r) [(2/N)Σ_(i:a∈A_i) |z_ir| ||z_i||₁ s_(k_i)+2λ1[r<d]]，
其中 s_k 是 B_i 的绝对行和，κ=1/4 时 k=1,2,3,4 分别为1/4,1,5/4,11/8。
L=min(L_op,L_G) 仍为有效上界。联合 exact Hessian trace 另算，不把 L_op 叫 trace。
固定 eta=2^-ceil(log2 L)，代码核实际 dyadic eta≤1/L，只由 fit design 和预注册 κ 确定，不试不同步长或读取CAL/TEST。

parent product set 为两384维L2球半径1/8、32维L1球半径1/2和bias盒±1/8；沿原 INTERIOR=65535/65536。理想产品投影欧氏可分。原 exact L1 KKT、L2有理包围和向内F64步骤复用。实际 rounded projection 不被称为精确欧氏投影，也不据此套理想PGD收敛率。

每轮在实际 binary64 参数的 dyadic 值上，完整核四列可行性及同一个 F_new≤F_old。只有全部通过才一次性 commit all4。任何失败保留 old全4和本轮 candidate/trace；不回退步长、不重试、不只提交通过的列。恰200更新、201次完整 exact objective。本包明确201次 joint objective，不沿用旧逐列800的计数。

## 8. Typed 读出与误差分层

原8 typed head 导出函数不变，实际 master/head/export 各8件。模型中加入新根/子动作表，并将历史 emit role 明示为component0。原两384 dot、32control+bias、RNE、clip±1/16、乘64/Q32和tie-abstain均不变。

对所有320行、全部4分量计算：
unclipped ideal utility =64(θ·z)；
clip delta =clip_[−4,4](ideal)−ideal；
quantization delta =actual_Q32−clip(ideal)。
原 coefficient/three-RNE 证书给每动作界，统一≤25728/Q24，实际逐行核。对896合法槽另给 teacher interval、midpoint error、δ、α、signed error range、local regret upper。正value锚、动作对比误差与部署clip误差分列；没有用 gauge 自由度平移实际 recursive value。

相同完整800+mask桶内，interval-certified max_a(max lower−min upper)/2 是单值Q预测器有限uniform误差下界；min_a max_row(max_b lower_b−upper_a) 是同一个确定动作的局部最坏regret下界。它们只针对这些桶，不声称全局学习不可能。

## 9. 真实读出与有限 policy

新320行读出真实调用原八 head/控制算术，共2560 head、3,932,160 projection multiply、40,960 control multiply、1280 score words。64条 nominal trajectory 使用这些实际 Q32 行，不重新 forward或另算critic；每次查询仍在 nominal ledger 收费。new_integer_critic_readouts=0 指回放阶段不重复算，不指整实验无读出。

同一可观察 group 必须同分数/动作。图中用于枚举的 one-hot tokens 明标 offline symbolic，不能冒实际票据。回放逐状态对齐图，并保存每服务 pending/returned、paid/completed和部分输出。候选值由同一图、同一law、同一selected policy计算；不会重新挑动作。与10个固定程序在两个根均比较两输出风险和utility。

## 10. 边界与接受

科学成功只表示图/fit/导出/读出/账及闭包完整。质量可能为负，结果仍原样保存。比较gate不是宿主预算、生产采用、风险最优、总体泛化或原Rust/Cell资格。

本包源审不执行候选；Root在原隔离venv运行。工作540s/收尾580s/H600s、3GiB与256MiB写帽保留；tmpfs逻辑余量不是物理reservation。精确算术一内层不能提供硬实时秒界，外H才提供终止上限；发生外部终止时只能保留已落盘前缀，不能补写未产生的trace。最终接受同时需要原H0、完整stdout/双EOF、无late/cleanup错误、44原输出及MF全pin、首末输入/源码/epoch相同。

## 11. 同次资本与 regret witness

同次 post-analysis 只读已构造 graph/teacher/candidate/policy，不再 teacher、fit 或 rollout。每个可达 cell 的 risk×支持大小必须是整数错误质量；service 的两质量相加，choice 沿冻结动作原样传递。terminal 是隐藏标签零时 assessment 的条件均值，不把 cell 均值称为逐 world 的资本上界。

choice 局部 regret 用 teacher 的所选 child 值区间，不能用 critic score gap代替。service 在两个 child conditional mean 上给 Riccati secant 包围。E的同一 Taylor 包围用于分母区间，斜率及导数上界再向外量化 Q96，以控制精确有理运输的位长；不是逐 child atomic 斜率。interval递推与direct值差取交集，空交集拒绝，非空交集不冒称 exact value identity。

另用同一个 dyadic 导数上界在反向 U 与正向权重中运输 local regret upper，精确 Fraction 核两种求和一致。支持所有 incoming 累加。post-prefix和接回两个公共prefix的EP11分别核验。root两风险只与cheap总质量比较，不新增逐cell必须优于cheap的条件。不声称 constrained-risk optimum。上界960个节点、704次额外exp enclosure/33,792 Taylor项；不扩大200训练或64回放。
