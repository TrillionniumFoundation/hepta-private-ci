# FIT240：一次确定性全梯度与 Q24 网格安全更新（源候选）

状态：只生成源码与固定请求。没有运行新的损失、梯度、范数、步长、参数舍入、导出或 Reader。既有 grid 四例、warm 九例和原 actor 实验均不重跑。本文对应 7 个新 Python 文件，每个少于 500 行，以及 6 个逐字保留的原 Python 依赖。

## 1. 本次问题及不可变输入

固定原 capture blob 9f4a41275fab7d02623a9f528f8c259b4f941171：4,136,837 B，SHA256 1bfd0b1c178e35e4c26930a1a8960558f0e2f70d7bacac2b420a6e3793db5a14。

固定 WEIGHTS.json blob c7939a42d169ec68479cb74e0e14d1b73e1019c0：1,740,621 B，SHA256 01d9ba8ff923464f8aacc62a8e5bb3c4a8b97f72ac2849f1b95c8859fee20ddc；来自提交 9e1372999a45148e873ad37279a9647f8195055e 下 ndu_training_bridge_v1/exact_weight_constructor_v1/actual_v1/WEIGHTS.json。

原 capture 的 pending 文义原字保留。后续 Root 独立接受身份是 f757df0973ae4f3df12351bb650adf1f4c0819ae。新实验不把旧 pending 改为一次新的执行成功。

原 source bundle cb908a7677b25223e9579304bdba45d0f5f09c03：790,513 B，SHA256 a290a8459a86743ed3cf7a14d6022489f38b181ada5bd20075df37a672538c71。重用 english_pair_math.py、english_pair_fit.py、english384_head_export.py、actor_reader.py、common_clock_reference.py、task_cpu600_frames.py 六件原字。

执行时完整核两份输入的 bytes/SHA，并核 capture 内 40 原件及 2 份只读成员的完整 pin。实际只从既有公开表提取 240 个 [800 个 Q24 输入,4 个 legal bool]，逐行接合原 target、原读出和 WEIGHTS；不把 audit gid、worldID、隐藏标签、teacher value 作为 actor 新输入。

w_s 使用原 training_target_weight=lambda_s/Lambda。源码验证所有 w_s 非负、总和恰为 1、lambda 总和及原 policy pin 一致。统一整数分母 D 只允许不超过 512 位；超过时保留原已接受参数及失败前缀，不近似权重、不扩大帽。输入高精度权重与中间精确证明数据不冒称 32 位外部求解器系数。

## 2. 固定 surrogate 与唯一梯度

Q=2^24。每列参数 theta_a=p_a/Q，p_a 有 800 个权重及一个 bias。phi_s=(x_s/Q,1)，z_sa=theta_a·phi_s。

固定 tau=1/64，delta=3/Q，rho=57/(2Q)。不根据本轮输出更改这些常数。

F(theta)=sum_s w_s sum_{b legal,b!=y_s} [1-(z_sy-z_sb-delta)/tau]_+^2。

原整数参数点上令 K_sb=sum_j(p_yj-p_bj)x_sj，增广 bias word 为 Q；
h_num=max(0,Q^2-64K_sb+192Q)。若 w_s=L_s/D，则

F=sum L_s h_num^2/(D Q^4)；
grad_target += -128 L_s h_num x/(D Q^3)；
grad_competitor += +128 L_s h_num x/(D Q^3)。

源码每行先聚合 4 个 action 系数，再乘同一 801 维公开向量。这是同一个全梯度，不是多个随机估计。每列的所有坐标都可更新；不限制为两个阶段二分类或只修某几个输入。

仅一次完整 before 梯度。保存每个坐标的精确值及共享分母、M=||grad F||^2。确定性 Y=grad F，真实二阶矩 A=M，方差为零。n=1、一个 sampling branch；因此本实验不能证明多组 importance-sampling 分配有收益。

完整梯度额外核两个不同形式的恒等式：每个 feature 上四列梯度和为 0；从逐 pair 直接累计的径向导数，等于从完整参数与已累计梯度计算的内积。它们不替代全源审阅，也不新增一次梯度。

在已接受 WEIGHTS 所对应的固定图 regret 上界成立时，错误选择意味着某个合法竞争项的 affine margin<=delta，该行平方 hinge 和至少为1。因此 epsilon_numerical+Lambda*F(theta) 是条件 regret 上界。降低 F 降低这条保守上界，但不推出实际 NDU 严格提高，risk仍须独立核验。本轮不重算 teacher/transport。

全局有效光滑上界使用
L_trace=(4/tau^2) sum_s w_s k_s ||phi_s||^2，
k_s 是合法竞争动作数。每个平方 hinge 的 Hessian 在平滑段为 2w b b^T/tau^2，||b||^2=2||phi||^2；沿穿越 hinge 边界的线段仍给同一全局梯度 Lipschitz 界。没有用只在当前活跃集成立的 Hessian 冒全局界。

## 3. 原 C 与统一安全球

这里“原 C”逐字对应本次已接受 actor 的 actor_scale.constraints：
两侧 384 块各 L2<=1/8；32 control 的 L1<=1/2；bias 绝对值<=1/8。
本候选没有把更早 200-step 训练所用 65535/65536 内缩因子冒成本次 source 的原约束。

对当前整数点精确核 C；每个侧块范数取固定 40 位 dyadic 平方根包围。若当前整数点不满足这个 C，保留原 actor，报告当前 guarded 更新路线不适用，不能借旧 master 浮点约束通过而略过检查。

统一球半径下界 h 取以下所有余量的最小值：
- 每侧 1/8-upper_norm；
- 每列 (1/2-control_L1)/6，因为 sqrt(32)<6；
- 每列 1/8-|bias|；
- 所有 240×4 个 affine scores 的 (1/16-3/(2Q)-|z|)/29，因为 ||phi||<=sqrt(801)<29。

包括非法槽在内的四列都检查，是为了使本次原 Reader 的全部 960 个输出均不触发 clip；这是充分的 guard，不声称是合法动作实现的必要条件。

3204 个参数各自 RNE 的误差不超过 1/(2Q)，所以其整个向量的误差范数不超过 sqrt(3204)/(2Q)<rho。取统一 B>=||grad F||，只允许 eta B+rho<=h。则理想点及舍入点都在原 C 与上述 clip 安全域内。没有按最终舍入残差倒选 eta。

本轮 eta 的先验上限固定 1/64；再与 (h-rho)/B 取小。h<=rho、零梯度或向下有理表示得到零 eta 时，明确选择不更新。不能缩 rho、换 tau、加预算或自动第二候选。

## 4. 32 位方向界与解析 profile

保留精确 M、L_trace。外部 m_lower 向下，m_upper、A_upper、L、B、R_g 向上；A_upper=m_upper>=真实 A=M。R_g=B>=sqrt(m_upper)。平方根包围精度预定 40 位；每个向上/下系数选择分母 2^s，s 从 31 到 0，仅寻找满足同一 32 位规范有理数域的最细有向表示。这是编码，不是数值候选试验。

外部系数的约分后分子和分母均至多 32 位。无法给出向上的域内表示时明确 domain-unresolved；不夹断成假上界。内部 r、C0 和最优 eta 是有界精确有理派生，不重新解释为外部 32 位输入。

r=m_lower-L B rho，
C0=R_g rho+L rho^2/2，
Delta(eta)=r eta-(L A_upper/2)eta^2-C0。

独立 no-op 的真实参数位移为零、保证为零；active 路线 eta=0 的保守值 -C0 不能当成 no-op。若 r<=0，选择 no-op 是对这条保守保证曲线的判断，不证明模型或任务不可学。

N=1 时无需调用一般 FW 或求根器。若 r>0，则
eta_trial=min(eta_max,r/(L A_upper))；零曲率时直接取 eta_max。
验证导数 r-L A_upper eta>=0 及其与 eta_max-eta 的乘积为零。只当 Delta>0 才构造一个参数候选，否则 no-op。

源码还把同一计算转回 t=1、H=1/c_eff、z=eta H、F=A_upper c_eff，逐字有理验证 profile 公式等于 Delta/c_eff。lower/upper 是固定保守保证函数的最优值，不是真实训练收益或 NDU 最优值的上下界。本次不运行、修改或重演已冻结 generic grid/warm 程序。

## 5. 固定成本口径

sample cost c=0，k0=600，n=1，所以 c_eff=600。这里 k0 预先覆盖一次完整子进程的输入和 source 检查、精确梯度、方向界、profile、舍入、导出、Reader、输出持久化 CPU 秒上界。c=0 不表示梯度免费；整个工作已归入 k0。

明确不包括外部 Router、云 runtime 创建/绑定、历史 teacher/原 actor 构造的成本，也不声称是 EP11 query 的费用或实测 wallclock。此单分支的常数成本不改变所选 eta；不能由本轮推断跨设备或采样分配效率。

只有成功完整终态且原 H 实际全部 child CPU 成本满足 0<C_actual<=600 时，才可把正的 Delta/600 解释为同一 child-CPU 口径的保守下降/成本界。源码的收尾前 CPU 观察不替代最终原 H 资源与退出验收。若此成本接合未完成，仍保留有效的未除成本下降界，不把比值称已验。

## 6. 一次舍入及实际验证

eta>0 时，仅构造一个 theta-eta grad 候选。3204 次更新用精确 signed RNE。全部理想参数以一个明确公分母记录；逐坐标误差、整个误差范数、返回前缀均保留。它们用于验证，不用于重新选择 eta。

此后进行一次 loss-only 全240回读，验证 F_before-F_after>=Delta，并再次直接核整数 C 和四列 clip 余量。没有第二个 full gradient 或更新。

将已舍入 p/Q 精确编码为 F64，逐字比值检查；调用原 quantized_critic 一次，核 3204 个转换字恰等于候选整数；然后调用原 actor_reader.exports 生成 8 份原 typed HEAD、8 个 master 和8份 export receipt。原 exporter 内3080个量化字属于表示验证，不是第二个训练候选。

调用原 critic_projections / critic_scores，真实执行 1920 HEAD、2,949,120 projection multiplies、960 control 返回、30,720 control multiplies。原函数含四个 projection loop、attention 中间整数、第三 control+bias RNE、clip和 Q32 scale，不能用 affine 分数代替这些调用。

按同一公开 mask 做唯一最大、否则 slot3 的纯整数选择，与原 common_clock_reference.py 335–340 行比较规则相同。两份最小输入没有完整 state/p_table，所以本轮不调用 owner check_state、不伪造 confirmed 或 paid state，不称完成生命周期接线。Root 正独立准备原 owner 生命周期后继，届时可另行接合。

所有返回的 scores/projections、ties、选中动作、原 baseline scores 和 3-RNE 误差均保存。新旧目标全240一致时，只可引用同 graph/law/assessment 下的条件同槽操作路径定理；本轮仍不重新计算真实 risk、NDU 或 physical wallclock。若动作变化，risk/NDU 留为未评估，不能用 loss 下降代替。

既有查询预算预留 8 HEAD+4 control；这些是 actor 的实现，不另外添加 8 个 task HEAD。程序等价不证明执行时长等于一个服务时间单位或新的故障 law。

## 7. 固定工作边界

7 个新 Python 源都少于500行，且无新增 __future__。原6件依赖逐字保留。所有计算是标准库精确整数/有理数；唯一 F64 接点是已舍入 p/Q 的精确编码和原 exporter/Reader 接口。

训练 Exact meter：整数操作32,000,000；有理构造300,000；GCD步1,000,000；isqrt调用128；guards32,000,000。profile 独立 meter 把整数操作缩为600,000、guards缩为2,000,000；其余不增。两 meter 共用500s工作截止。约分后最多2048位，中间最多4097位；weight公分母最多512位。isqrt只接受此有界操作数，记录调用而不冒称记录其内部实现每一步。

这些计量只统计封装内明确的整数/有理原语，不包括 JSON、hash、Python解释器和原 Reader 的内部整数原语；后者另有原 work counts。完整 child CPU/内存/文件/FD/时间帽另行覆盖，不能把计数操作叫总算力或性能。

固定至多：1 full gradient；有正保证才有1 loss-only后验、1个3204参数RNE候选、1次原model quantizer、8 exports、240 Reader rows。no-op 时没有新 export 或 Reader，也不重跑旧baseline。

外壳只收紧现有资源上限：CPU至多550/560s、AS至多16GiB、单物理文件4MiB、FD64；nice至少15，既有cpuset只取一个CPU。内部工作500s、收尾580s、alarm590s，H外层不超过600s。当前宿主绑定、job和receipt均未产生，Root review后由正常已有执行入口一次绑定。

## 8. 运输与失败保留

13件源码+SOURCE_FREEZE.json+两数据物理文件恰16件；capture小于4MiB，所有物理输入合计小于8MiB。代码和参数先全部冻结，再按正常已有 provider 入口执行；不改provider限额、auth、锁或账户。

输出为 result.frames<=4MiB、state.frames<=3MiB、RUN_SUMMARY.json<=256KiB。使用原 task_cpu600_frames.py 的固定zlib6 codec，最多64个逻辑结果，单逻辑件<=8MiB、累计<=16MiB；不改编码后重试。实际provider的两份attestation仍独立保存和验收。

每个逻辑输出都带完整原bytes/SHA；append完成后fsync，收尾完整读回并有界解压核全部成员。先保存返回值再做资格判断。若文件/时间/算术帽耗尽，原baseline、已完成输出、当前phase和返回前缀保留；状态是incomplete或domain-unresolved，不能叫infeasible或成功更新。外部kill或物理容器已满时可能有未持久化尾部，必须由summary/原H标明，不能声称完整。

完整结果需要同时满足输入/source末读不变、逻辑和物理输出回读、stdout/exit及原H资源终态。局部 state 的 complete 是其保存时前缀，晚期失败由最终summary和H收尾覆盖。

## 9. 明确不声称的结果

当前没有新数值结果。源码冻结不是实验通过。无 heldout 泛化、全模态端到端训练、最优参数求解、重要性采样效率或生产部署结论。

未来即使本轮loss有严格下降，也只闭合固定有限公开teacher任务上的一次网格安全训练步。真实动作、风险、NDU、费用和生命周期接合必须按各自原条件报告。任何失败或 no-op 保留原样，不自动重选tau、eta上限、分母位数、数据、预算或第二候选。
