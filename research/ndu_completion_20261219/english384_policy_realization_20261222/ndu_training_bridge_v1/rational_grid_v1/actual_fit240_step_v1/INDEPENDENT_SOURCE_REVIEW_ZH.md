# FIT240 单全梯度与 Q24 网格安全更新：独立源级审阅

## 结论与范围

在本次冻结输入、固定 240 行、四列 801 维参数和源码的有界域内，未发现会使正常路径的梯度、全局光滑上界、外向系数、舍入后下降保证或 N=1 解析选择失效的确定缺陷。不要求因本次审阅修改冻结科学源码。

本审阅没有调用损失、梯度、参数舍入、原 Reader、导出器、求解器或任何 fixture；没有编译、H、训练、模型调用、源码修改或 ref 写入。未来 complete、下降数值、动作保持和 CPU 成本仍须由唯一实际执行确定。

对象为 blob e060681ea34a53b35b5cab931321a0c6a34be96d，164703 B，SHA256 610a6e941fb3e3b697fb06b5668a94ecfc6bdc00a90fbe9cfdedd9cf1e0425cf。一次授权 GET 的完整原文及 21 个成员 bytes/SHA 已核同。全文审读七个新 Python、合同及复用的 english_pair_math、english_pair_fit、english384_head_export、actor_reader、frames；common_clock_reference 本次直接核其选择与收费状态边界相关段落，不冒称再次全文审阅整个状态机。部署/provider/原 H 接合由 Root 独立负责。

## 1. 输入与角色

fit240_inputs.py:35–156 先核两份物理输入的完整 pin，再核 capture 的 40 原件与两件只读成员。policy、weights、旧 READOUT_240 按公开 key、行号、mask、target 和审核 gid 接合；旧八 HEAD 与 CRITIC_Q24 的参数及六身份摘要一致。

四列是 emit/left/right/abstain critic 排序参数，每列左384、右384、controls32、bias1；没有把四列当成两个任务输出，也没有把 profile 的 q=1 当成输出动作。teacher 目标仅用于监督损失，不进入新 Reader 的公开800特征。

w=lambda/Lambda、sum w=1、sum lambda=Lambda 用精确有理数检查。D 超过512位明确停止，不能据此称无解或改权重。本审阅不重新证明 weights 的图论来源；前件是此前接受的同一图权重构造，其完整字节在本轮重新绑定。

## 2. 梯度与全局光滑界

Q=2^24，phi=(x/Q,1)，theta_a=p_a/Q，tau=1/64，delta=3/Q。固定损失是

F(theta)=sum_s w_s sum_{b legal,b!=y} [1-(theta_y·phi-theta_b·phi-delta)/tau]_+²。

增广 x 最后一词为Q；K=(p_y-p_b)·x_aug。因此正部整数分子恰为 Q²−64K+192Q。objective.py:18–44 的符号及64/192系数正确。w=L_s/D时，loss分母DQ⁴，gradient公共分母DQ³、分子系数128，均对应连续参数theta的导数。

每个平滑段 pair Hessian 为2w bbᵀ/tau²，其中b在两action列放phi和−phi，||b||²=2||phi||²。因此全局梯度Lipschitz上界为

L_trace=(4/tau²) sum_s w_s k_s ||phi_s||²。

源码用全部合法竞争数k_s，不按当前active set缩小界。正部平方是C1，沿穿越hinge边界的线段仍可积分同一界。objective.py:46–54、95–97 的16384和DQ²正确。

M是唯一全梯度的平方范数。确定性Y=g使真实二阶矩A=M，没有采样方差/多组重要性采样结论。逐坐标四列梯度和零、pair径向导数与参数内积相等，是一致性核验，并非第二次梯度或外部正确性证明。

## 3. 原C、安全球与三种误差

geometry.py:13–60 的原C为两侧各L2≤1/8、controls L1≤1/2、|bias|≤1/8。侧L1≤3是兼容的额外检查，因为sqrt(384)/8<3。未借用更早NumPy训练的65535/65536内缩因子。

须区分三个量：3204坐标更新RNE的全向量误差rho=57/(2Q)；原Reader每action相对同一量化参数affine的误差3/(2Q)；两action误差差3/Q，即损失中的delta。它们不是同一个半径。

h的各项均为合法保守下界：侧范数余量、control L1余量/6、bias余量、全部240×4个affine的clip余量/29。sqrt(32)<6，||phi||≤sqrt(801)<29；侧范数使用固定40位dyadic上端点。非法槽也检查是充分guard，失败不意味着合法动作不可表示。

若B≥||g||且eta B+rho≤h，则理想点及舍入点均在原C，并确保原三个RNE后不触发normalized clip。整个参数欧氏球同时控制各子块位移；没有按已观察到的舍入残差倒选eta。

## 4. 外向系数

exact.py:158–190 的sqrt先对n·2^80/d整数商取isqrt，再用相邻2^-40端点并平方核包围，方向正确。mlo向下；mhi、A=mhi、L、B、Rg向上；B先包围sqrt(mhi)再上取整，故B²≥mhi≥M。cap向下编码且先验≤1/64，不会放大可行步长。

外部系数约分后的分子、分母≤32位；内部r/C0/eta和证明数据仍是有界精确有理数。不能包围时为coefficient_domain_unresolved，不夹断假上界。mlo下溢或h≤rho造成的no-op只是本保守路线不选更新。

## 5. 保证对应实际舍入参数

对g=grad F(theta)、M=||g||²、theta_plus=theta−eta g+e、||e||≤rho，L-smoothness给出

F(theta)−F(theta_plus)
≥ eta M−||g||rho−(L/2)(eta²M+2eta||g||rho+rho²)
≥ eta(mlo−LB rho)−(L mhi/2)eta²−Rg rho−Lrho²/2。

方向替换要求eta≥0、L≥0，源码满足。它证明实际保存参数的下降，不仅是理想theta−eta g。

fit240_run.py:33–65 使用公共分母den=eta_den·gradient_den；理想Q24坐标分子p_old·den−Q·eta_num·gradient_num。一次signed ties-even返回后，参数误差分母Q·den，逐坐标半tick和全rho球均核验。随后135–146只对实际舍入参数做一次loss-only，核实际下降≥Delta，再直接核C与clip；没有第二个全梯度或候选。

reader.py:19–36检查p/Q的F64 as_integer_ratio精确相等，再核原quantized_critic的3204字等于候选。exporter的3080次再量化是同一个格点的表示核验，不是第二次训练更新。

## 6. N=1与no-op

r=mlo−LB rho，C0=Rg rho+Lrho²/2，active保证为

Delta(eta)=r eta−(L mhi/2)eta²−C0，0≤eta≤cap。

r≤0则active值非正；r>0且曲率正时最大点min(cap,r/(L mhi))；零曲率取cap。导数非负和cap互补乘积为零的源码检查正确；仅Delta>0才生成参数候选。

独立no-op的位移和改善都是零。active公式eta=0的−C0不能当作no-op，源码保留区别。profile的lower=upper仅是固定保守保证函数加独立no-op的最优值，不能解释为真实损失或NDU最优值。

H=1/600、z=eta H、F_profile=mhi·600的变换与Delta/600相符。F_profile不是损失F(theta)。零梯度、C不符、球无余量、外部表示失败、预算停止与active下界非正都不能升级为不可学习结论。

## 7. Reader、selector与同策略边界

原english_pair_math.py:95–118的query/key=0、value=local单行HEAD，实际执行四投影循环。value/local相等，attention关系项精确等于value，平均不额外舍入；侧L1与输入域使±8侧clip不触发。原critic_scores将两侧整数加control+bias的第三RNE，再共同clip、乘正Q32比例。

fit240_reader.py逐行先保存真实projections/scores，再核三RNE误差。1920 HEAD、2949120投影乘法、30720control乘法、960control返回、零critic clip与八头×240行相符。所称原Reader是既有Python整数参考调用，不由本源码产生新的Rust执行证据。

public_selected等于原selected_action的比较部分：legal内唯一最大，否则slot3。它不执行owner check_state/paid状态，报告也明确0；不能与完整生命周期混称。

错误选中目标以外动作时，至少一个合法竞争项native分数≥target；在无clip/三RNE界下，affine margin≤3/Q，故对应hinge≥1。于是已接受同图权重前件下，numerical_term+Lambda F是条件regret上界。降低F只降低保守上界，不推出真实NDU严格提高或风险通过。

即便全部240目标保持，同槽继承仍要求同完整公开状态/root law/任务assessment/菜单/预算/clock/P/费用/合法终止。8 critic HEAD+4controls的逻辑预留不自动证明实际延迟或故障law相同。动作变化时risk/NDU未评估，源码未自动采用。

## 8. k0=600成本

k0单位为完整成功child CPU秒上界；c=0表示全部工作归入固定k0，不表示梯度免费。输入/source检查、精确计算、导出、Reader和持久化在同child。外壳仅收紧继承资源，CPU目标550/560秒，work/final/alarm为500/580/590秒；Exact计数不覆盖解释器/JSON/hash/Reader内部所有操作，但它们属于同child成本。

只有正Delta、最终完整成功、原H证实0<C_actual≤600，才有实际surrogate下降/C_actual≥Delta/600。summary的持久化前getrusage不是最终成本接合。未除成本下降可先成立，归一化效率仍须最终接受。外部Router、runtime创建绑定、历史teacher/actor明确排除，不能称端到端训练效率或原图query效用费用。

no-op可能已花梯度等CPU，但改善为零；其改善率零仍正确，不意味着运行免费。

## 9. 有限性与执行待确认项

整数/有理/GCD/isqrt计数及共同截止有界；中间4097位、约分后2048位、D≤512位可能中断，本审阅未预测必足够。算术计数不是总机器成本。

run_update持久化完成阶段后用pin替换，未完成阶段保留已返回数值前缀。外壳记录首错、journal poison后不继续正常append、最终input/source全回读和容器全解码。局部state.complete不代替晚期持久化、exit或H终态；外部kill/满容器未持久化尾部已明确。没有因某个局部complete把失败转换为成功。

未来应如实报告no-op或一次更新、Delta和实际下降、C/舍入/clip、240选择是否保持、实际CPU及最终持久化。它们各自都不单独证明风险下降、NDU改善或独立泛化。本审阅不增加任何新实验或验收门。

结论：限定源级范围未见确定阻断；0候选执行，实际仍未知。
