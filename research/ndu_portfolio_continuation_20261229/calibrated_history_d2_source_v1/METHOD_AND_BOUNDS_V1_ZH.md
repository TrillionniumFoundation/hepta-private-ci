# D=2 完整行为枚举与占用误差控制器 V1

状态：SOURCE_ONLY，候选、测试、编译器、格式化器及数值参考均未执行。此稿是作者证明，不是独立审查或实际结果。

## 1. 本次完成的接口

新增 solve_research_calibrated_history_controlled_v1(task, calibration, control)，输入原 ResearchMomentTaskV1 和固定校准声明，输出全部行为代表、选中完整策略、所选下界、全策略上界与后悔上界。首版完全不剪枝。

新代码只追加四个运行模块、两个测试模块和 lib 导出片段；不修改旧求根、区间核、占用核、Cell 默认路径或 owner。基准主提交为 eebcaecc47895f96eabc7ed4deef4e6a08a14dba。占用依赖必须先按已接受包 d05b4072a070b555dfade15cffe08b5aa678ac21 接入；它尚未在本次读取的主提交中。

真实接口如下：

| 用途 | 本次实际调用 |
|---|---|
| 完整任务验证/身份 | research_moment_graph::validated_research_moment_identity_v1 |
| 合法单调区间 profile | MomentNduProfileV1::new_monotone_range_v2 |
| 两个端点的候选点 | moment_ndu::evaluate，使用共享累计计数 |
| 两个端点的真实向外包围 | moment_ndu_enclosure::enclose，使用共享累计计数 |
| 占用 scope | bind_research_occupancy_scope_controlled_v1 |
| 路径 TV 整数界 | evaluate_research_occupancy_controlled_v1 |

前两项 task helper/occupancy 接线沿原 accepted overlay；没有通过重命名另一套数据结构替代真实 API。

## 2. 固定任务与可证明范围

每个实际菜单宽度为 1..4，总终端原子不超过 128；根动作、可见观察、第二动作、终止结果均取原 task 中的顺序与标签。每个 count law 总数为 1..10^9，允许单项为零。

参数是同一组精确 binary64 实数：Delta>0、rho>lambda>=0、beta>=0、0<M<=4、beta*M<=1，以及 range_v2 已证明的严格容量充分条件。所有阶段采用同一 Delta，根/第二动作 loss_rate_ticks 表示费率，原核乘 Delta；终止 loss_ticks 不另乘时长。

每个完整策略在全部可见历史定义动作，包括模型零质量历史。隐藏状态 j 仅用于误差加权，从不进入动作索引。此范围是固定任务的完整确定性历史策略笛卡尔积；共享神经权重可实现的子集、任意更长时钟或任意随机策略不是已求解对象。

真实与近似过程必须共享动作、标签、费用、终止评分及可见信息。随机失败/费用/评分若未进共同联合结果，不能由本控制器补造。规划期间输入是不可变借用快照；真实过程变化必须另建有效快照及共同误差事件。

## 3. 闭盒与数值包围

原任务只检查 ticks<=4e10，本适配器另以整数精确检查 ticks/10^10<=M 或 R。解码正 F64 为 m*2^e，比较 ticks*2^(-e) 与 m*10^10；输入域保证 e<0，右侧小于 2^87，移位过宽直接证明不合法。无坏输入归一化。

合法 tick 比值由一次 correctly-rounded 除法的 next_down/next_up 包围，再与 [-M,0] 或 [-R,0] 相交。子值和父值亦逐层先交闭盒，空交失败。所有零权重原子也验证其值，不用零权重掩盖域外输入。

对合法子区间 [l_i,u_i] 和费率区间 [r_L,r_U]，使用同一精确 count law：
- lower 调原点求解和独立 enclose 于 (l,r_L)，取其 root lower；
- upper 调原点求解和独立 enclose 于 (u,r_U)，取其 root upper。

单调性来自 beta*M<=1，而非仅 rho>lambda。父真实值夹在两个合法端点备份间；enclose 给每个备份独立向外根区间。因此按层归纳，model_value_interval 包围该策略在原精确 tick/count 问题中的值。原点解的 numerical_error_bound=None 未被改写；证明依赖独立区间核及普通 IEEE binary64/gradual-underflow/sqrt/nextUp/nextDown 合同，不允许 fast math。

本适配器没有把调用次数 1088 当成只做 1088 次数值求值：每个数学备份实际最多两次点求解、两次 enclosure。

## 4. 完整行为枚举

先缓存每个 (first,observation,second) 的子动作备份，包括所有零质量观察，最多 4*4*4=64 件。

对每个固定第一动作 a，枚举其所有观察菜单的混合基数乘积。第一个观察是最高位，动作原下标为稳定 tie 顺序。未选第一动作的所有观察填合法动作 0。选中第一动作下的零概率观察仍枚举全部动作，不作删除。

同一确定性根动作使其他第一动作的历史在真实和近似模型中均不可达，故把这些反事实菜单规范成动作 0 不改变值或占用误差。每个完整策略与一个被枚举代表等价；每个代表本身也是完整合法策略。因此最多 4*4^4=1024 个代表覆盖该确定性完整策略空间，不声称逐字枚举所有反事实等价表。

每个代表自己的 v 区间、完整策略表、occupancy scope、输入身份和原始误差存同一行。子备份缓存只共享同一实际子动作的数值，不把一个策略的 v 与另一策略的 e 拼接。

## 5. 共同占用输入与未截断误差

所有第一动作共用同一个 B、q、s、初始律半径 d/R、bindings、E0 与任务参数。每个第一动作提供 joint[i][j][y]，每个第二动作提供 radius[y][second][j]。所有 inactive padding 必须是精确 0 或 Known(0)，未访问但 active 的行仍全部验证。

原占用 binder 对精确可见投影与原 task count 比例逐项相等校验。不兼容的非 dyadic 可见 count law 明确拒绝，不截断概率或更改 task。

记 Q=2^q、R=2^s，q in 1..20，s in 0..20。沿原核：
Z=dQ^2+Q sum_i B_i e0_i+sum_ijy B_i T_ijy e1_jy，
D0=Q^2 R，Gamma=min(Z,D0)/D0。

保留原 path_radius.unclipped_numerator=Z（表示 delta_b+e），同时以精确 checked subtraction 输出 pure_e=(Z-dQ^2)/D0。原始 Z 与 pure_e 均不提前截断；只有 Gamma 按既有路径 TV 定理截至 1。新控制器不会再加一次 delta_b。

Unknown 半径仍由原核按 1 计入，同时保留 unknown_mask 和输入摘要；未知与恰好为 1 的已知上界不重标签。

bindings/model/task 的摘要只绑定提供的字节。原 occupancy API 没有完整第二潜在转移核；它能核第一阶段可见投影，不能独立证明第二阶段 terminal count law 是所声明第二模型及 posterior 的边际。此相容性、真实 eta、共同校准事件、样本来源与 encoder 状态充分性仍是外部前提。结果 physical_calibration_verified=None、authority=DENY_ALL。

## 6. 条件 NDU 下界、上界及 regret

沿已接受 weighted-occupancy/dual-frontier 理论，设
C=[1+Delta(rho-lambda)]^(-1)，A=C(1+beta*M)，B0=M+C*beta*M^2，
L2=M*A^2+B0*(1+A)。

同一完整策略的真实/近似完整路径 TV<=Gamma 时，值差 <=min(M,2*L2*Gamma)。实现用 range_v2 的 C 上界和每步向上舍入计算 2*L2 上界，不调用另一数值求根器。

额外误差 E0 必须是同一任务、所有枚举策略同时有效的未重复计费上界。DeclaredUpper(x) 要求有限非负，原 x 保留在结果/身份中，数值使用 min(M,x)。Unknown 使用平凡盒宽 M 并保持 Unknown；不作为 0。原 endpoint enclosure 已覆盖的数值/刻度转换误差不再加入 E0。

对该策略 model 区间 [a,b]，E=min(M,up(2*L2*Gamma+E0))：
lower=max(-M,down(a-E))，upper=min(0,up(b+E))。
E=0 时不人为扩大原区间。Gamma 的 dyadic 分母<=2^60，转换整数分子时先 next_up，再除精确二幂分母并 next_up；不会向下缩小半径。

取稳定第一个最大 lower 的策略 pi*，输出 L*=lower(pi*)、U*=max_all upper、regret_up=min(M,up(U*-L*))。在共同事件和上述模型/费用前提下，
U_true(pi*)>=L*，max_all U_true<=U*，
0<=max_all U_true-U_true(pi*)<=regret_up。

这只证明完整任务集合内的控制界。若真实物理成本包括本次规划的 host 开销而 task/E0 未有效包含，该完整经济比较仍未知；full_host_cost=None，不因省掉某调用假设费用为零。

## 7. 跨调用预算

原 public occupancy bind/evaluate 每次局部计数归零。本实现不把共享 WorkControl 当作跨调用累计证明。

在每个 public bind 前预留 378；每个 public evaluate 前预留 606。预留先检查当前累计+上界，成功才进入子调用；全部使用同一绝对 deadline/cancellation。eval 成功还核 observed completed<=606。未回退未用预留；本地操作数不伪称等于保守预留。

纸面上界：
- task validate: 1+4+16+64+128+1=214；
- bind: 1+214+69(model)+16(policy)+68(projection)+9(bindings)+1=378；
- eval: 1+378+21(radii)+205(contraction)+1=606；
- point 每个端点: 2n+128+1<=137；
- enclosure 每端点: 3n+288+2<=302；
- 每个数学备份端点数值部分 <=2*(137+302)=878。

最多 1088 数学备份；点/包围各<=2176。最多 1024 外部 bind 和 1024 eval；eval 内部 rebind 已包含在 606，不能再次省略或重复混算。

所有 point/enclose 和顶层任务验证直接传同一个累计 counter，不重置。外层 guard/枚举 checkpoint 纸面 <=41646：
684(input)+192(child cache)+14144(endpoint assembly)+25600(policy assembly)+1026(final selection/return)。

因此一次完整调用 budgeted_operations<=955264+1007616+41646=2004526。固定测试给 2100000 上限，仍受同一时间门约束。各 started/completed、reservation、successful occupancy steps 分别返回；预算预留失败不进入该子调用。

这是源级语义 checkpoint 界，不是实际指令数/CPU 秒/总物理费用。重复验证、SHA、分配和释放仍有真实 host 成本，未测量时不填 0。

## 8. 容量、失败和接线

有效输入 task 的原序列化布局<=65536 B，菜单<=4、终端<=128，校准只有最多4个固定尺寸模型。缓存最多64个两端点区间，输出最多1024个固定字段策略记录，临时 atom 数<=4。没有文件/媒体/数据库 I/O、按 Q 循环或模型加载。

本模块不定义 JSON/Bincode 文件预算，也不以估算 Rust repr 冒充严格字节上限。实际 ABI sizeof、allocator/cgroup 与结果收取须由后续限定运输记录；本次只声明结构计数界。

任何输入/闭盒/数值/占用/预算/取消/截止错误立即保留原 error 和已完成计数，返回 Failure，不交付半张策略表。正常返回再检查同一 control；无新控制对象重开时钟。分配器 abort/panic、进程监督及原件收取仍由 Runtime 外层处理，未声明本函数能捕获它们。

集成仅复制新 src 文件与追加 LIB_EXPORTS.fragment；先核 accepted occupancy overlay/所有 basis pins。不得覆盖现有 lib、默认 Cell 调度或并发修改。三个逻辑审阅组分别为类型+输入、数值+枚举、测试+手锚，均<500行；具体格式化、编译、限定 tests 仅由 Runtime 后续执行。

## 9. 证明依据

- dual-frontier V2 主文 eee0195ffac58c9de28518ca143a0440d7709c10，合同 91aeb40f4cb3ed25d2902b204ba50a2c4b357c42，独审 6112a0dabc1232eaa3a62c9851430959aa67d6fa；
- weighted-occupancy V2 正文在 accepted occupancy packet 的 basis/WEIGHTED_OCCUPANCY_NDU_V2.md；
- occupancy ROOT 接受 043cb13de778ad7b33651f2fde1feb6be14a403b；
- pinned moment_ndu_range_v2、moment_ndu_enclosure、moment_ndu_interval 原件随源包附入。

现阶段未获得自然输入的共同校准，未验证真实部署的完整 host 成本，也未执行本轮任何候选或测试。先前 UNKNOWN/失败/负结果不改变。
