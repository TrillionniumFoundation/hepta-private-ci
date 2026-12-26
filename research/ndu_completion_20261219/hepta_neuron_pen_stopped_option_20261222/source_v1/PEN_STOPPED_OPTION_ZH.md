# 从真实 PEN 首次命中/reset 到有界停止算子

状态：源码与证明；新 Rust 接口、三个真实路径测试和 JS 后处理均未编译/运行。原停止桥接四例实际结果不在本包重跑。本文给一个具体可落地的接点，不把 PEN 分类器、He–Xiong 价格通道或一个 affine profile 改称一般 NDU 控制器。

## 1. 本次选的真实对象与版本

选定 codex-rs/hepta-neuron/src/hcsn_pen_phase.rs 的 HcsnPenPhaseV1。发现源 918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9、Root 研究 ref 5831f971882a1abd851f056bb004de94cd2ea25a、本次钉住的 main e97eadd75d6da5222614c97b18b021cb025544c8 三处都是 blob 74946f3a54486a8d9f191001baa418d0e1bd1ea7（7863 B）。当前 main 的观察不是对未来 HEAD 的承诺。

这是八个二维输入、24 个状态单元、48 维 mean/last 特征和 10 logits 的已存在标量实现。每个点区间内 drive 持定，内含阈值首次命中及 reset。原训练参数610个；完整文件还含归一化和价格表。冻结真实模型 HCSNPD01 为10664 B/SHA256 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74；八行真实笔迹 fixture 为500 B/SHA256 284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10。两份原字节已从固定 Git 读取并核同，尚未在本任务执行。

原 pen_phase_reader（bba0205d677fb42bbecf570df7d08dc55883b30b）已给解析常 drive 首次命中解与数值测试；本文不重复宣称其解析解是新发现。新增内容是可观察的完整状态/机器事件词、真实同 epoch 逐位入口对照、明确的 affine continuation 算子，以及理想流与机器程序之间尚待证明的条件。

相邻原文的边界也保留：
- boundary_channels_20261221/DERIVATION.md 明说 He–Xiong first-passage 价格不自带神经 reset；Call 与 Risk 作为 drive 输入，不是自融资资产组合。
- fixed_upper_phase_20261222 的平滑二状态 Hopf 系统明确没有硬 reset，不可当成本对象。
- fixed_upper_temporal_20261222 的反射密度/不应期 FIFO 是另一个完整分布模型。其 source 已指出末端释放引入额外 dt 偏差，reset 后 Call 也非自动连续。本文不把该分布模型的结论移给 PEN。

## 2. 与原 NDU 定义逐项接合

已核 Neural Foundations 内部稿（ECTA.tex，93e6a870…）的明确形式是
du=h_theta(u,c)dt+sigma_theta^h dM^h，
dV=−[f_theta(c,u,V)−lambda L(u,theta)]dt+dM^V，V_T=0。
仓内 NDU_FBSDE_SPEC 的控制/终端约定另需按 profile 绑定；recursive.rs 则是给定事件路径的有限 Q32 clip reverse fold，不提供本对象的条件 law。

本包 opt-in affine 特例取净 driver F(y)=r−y，r 是用户明示的净效用率，不由 PEN logits 或算子计数暗中推定。reset 处采用明确的效用跳映射 J(y)=y−k，k≥0；物理 voltage reset 与此效用扣项是两个不同定义。终端 continuation V 可来自后续控制或 decoder。效用跳是本profile的显式扩展，不声称原NF方程已包含firing支付。若严格保留原稿 V_T=0，则在终端放一个有界 Emit/terminal 效用跳映射 J_terminal(0)=G，等价地在前段采用终值 G。PEN 源码没有给出该 G，也没有给出 r、k 的物理价格，故默认接口返回算子系数，数值 value 保持 null。

这里允许固定有界 r、k、G，固定 forward 参数与完整可见输入。一般 f(c,u,y)、依赖 z 的 driver、随机隐状态或完整多模态网络仍需相应 filtered segment；不能因为本特例有解析系数就省去这些条件。

## 3. 真正需要的状态和时钟

对点边界 k，足够复现本固定程序的状态至少是
s=(model/input identity, k, v[24], z[24], sum[24], last[24], clock identity, resources, mode, continuation identity)。
当前 held point 及其归一化坐标也须绑定；进入区间后 drive 不改变。固定入口 encoder 初值在本对象中明确为 phi(c)=(v,z,sum,last)=(0,0,0,0)，每项24维；参数/输入身份与 k=0 同时绑定，不把它换成已训练的随机隐藏初态。原 predict 接受全部16输入字节并从零启动。若未来改成流式输入，未到达的点不是已知状态，必须另给其条件 law/可见 belief；本文不把离线全输入计算变成了已证明充分的在线 encoder。

只保留 voltage 不够：同 v、不同 filtered z 的下一输出差为非零衰减后的 z 差。只保留 v,z,last 也不够：sum 不同会改变24个平均读出特征，即使末点 v,z,last 相同。decoder 的48输入因此要求整个对应状态，而不是 spike_count 或最后一次命中。

有三种时间，必须分开：
1. 源码说明的 nominal model interval 为1/5；
2. remainder 的 F32 字面量0.2是精确有理数 delta_m=13421773/67108864，word 0x3e4ccccd；
3. Owner 的实际墙钟/CPU/资源时间。它不是八乘0.2，也没有本包内已知的换算系数。
continuous_time.rs 的时钟 epoch、完整 state digest、左端采样/右端输出及 commit 门可作为未来外层接口，但它目前不是 PEN 的自动接线。不能拿它的微秒计划声称此次预测在物理时间里恰经历1.6秒。

## 4. 原生轨迹接点与可证明范围

TRACE_CORE.patch 保留原 PEN 文件前7863 B完全不变，仅末尾追加可选方法及类型；lib只加五个导出。旧 predict 不调用 trace，不建新容器、不计新计数。新方法一遍计算，不先调用完整旧 predict 再装作获取轨迹。

新增私有计算体删去19个 TRACE-BEGIN/END 块并恢复签名后，与原 predict 方法逐字相同。所有原 projection/price FMA、sigmoid、decay、free、log、expm1、exp、shape、sum、readout 表达式和求值顺序保留。观察语句只复制已经得到的字、保存 stage 和增加有界整数计数。

这证明源操作图的对应，不替代当前编译器/硬件上的实际逐位对照。因此测试固定原八条真实 row，分别调用旧 predict 一次和新 trace 一次，比较 logits.to_bits、class 和 spike_count；没有使用旧0.003的历史跨库容差。即使源擦除相同，任何实际 bit mismatch 都保留并阻止把新入口当作同一机器语义。

每个 cell 保存 before/after=[v,z,sum,last]、drive/free、原 remainder word 或 None、phase/shape。每个正常预测192条；before链接前一对应cell的after。原归一化坐标、decay、48 features、10 attempted logits 均保存。非有限值一律用u32 words传输，不把NaN/Inf写成JSON数值。失败 result 保留原 error enum、已完成前缀、当前 stage 和已开始算子计数；失败 decoder 的整个192-cell前缀不丢失。

allocation abort、进程终止、文件持久化和实际费用上限仍由原 Owner 负责，不是这个内存 Result 可以保证的。没有新增 checkpoint 提交、恢复或中途动作 API。

## 5. 定理 A：原生事件词定义的 affine schedule lift

此处先给一个可执行的精确定义，再单独谈与理想 ODE 的误差。成功原生 trace 在本模型时钟下有 T=8 delta_m。对第 j 个点（j=0..7）的每个 hit，设原 remainder 的精确 F32 实数为 r_e。要求0≤r_e≤delta_m；若不满足，后处理拒绝，不夹紧、不选择性忽略。定义
tau_hat_e=(j+1)delta_m−r_e。
于是该事件落在对应闭点区间内。原 raw input/model 在入口已固定，所有这些量在本次确定性程序下都由入口信息决定；这不等于宣称一般在线输入可预知。

定义新 affine option：在固定模型时钟上 driver r−Y；在上述事件时刻扣除 k；在T采用有界continuation点值V=V(s_T)。若终值仍随机，以下(A)右侧整体取同一过滤的条件期望；执行核只接给定点值。该定义只使用实际记录的事件词和端点 continuation。它不声称机器 voltage 的每一个内部时刻等于理想微分方程。由于 driver 不依赖内部 forward 轨迹，在保持同一事件和终端的任何适应插值下，所得该特例的 continuation map 相同。

令 D=exp(−T)，K=sum_e exp(−tau_hat_e)。则
B_native(r,k,V) = r + D(V−r) − k K.             (A)

证明：每个无跳区间上解 dY=(Y−r)dt，或对 exp(−t)(Y_t−r) 作积分。reset 条件 Y_{tau−}=Y_{tau+}−k 在起点价值中贡献 −exp(−tau)k。有限求和即(A)。全部事件个数≤192，终端和参数有界，积分/求和合法。多个同刻事件是加性扣项，顺序无关。V系数D>0，因此严格保序且Lipschitz常数D；没有把K误当成概率。将相邻点的 affine maps 逐个复合，指数的乘法与事件绝对时间平移得到同一(A)，故在同一固定输入、driver、reset语义下时间一致。若未来输入随机，需对同一过滤的完整条件分支取条件期望并满足停止tower的条件，不能把当前一次deterministic trace直接充当该law。证毕。

本对象不允许在native cell循环的第j项随意插入动作。cell循环次序不是24个物理hit的时序。定理A可求和，是因其driver为常数affine且reset扣项可交换；非线性driver或依赖先后顺序的reset必须恢复真正的事件排序、信息揭示与中途路径。

## 6. 有界精确算术实现

pen_stopped_affine.js 仅消费新的固定 trace schema。它检查模型/八row/input字节绑定、192个完整cell顺序及状态词链、原free>=1/2分支、event数、成功结果/选择性工作量与decoder边界。它不会从这些自洽字段反推任意外来JSON是真实计算；外层仍必须先绑定新Rust的完整源码/模型/输入/runtime/实际结果身份。

所有有限F32 word转成精确dyadic rational；不使用JavaScript exp、Rust libm或浮点近似比较作为enclosure。tau用原字精确计算，再以Q=2^64向外投影[floor(Q tau)/Q,ceil(Q tau)/Q]，仅用于包围，不替换事件时刻。

对0≤x≤2，S_n(x)=sum_{k=0}^n (−x)^k/k!。在截断尾部k≥25，项严格递减至0（x=0时尾项全0），所以
S_25(x) ≤ exp(−x) ≤ S_24(x)，两界差x^25/25!。
对[a,b]中的tau，由指数单调性取[S_25(b),S_24(a)]。所有本固定八步事件时刻与T都小于2。下界为正可由exp(−2)>1/8及2^25/25!<1/8得出，也由实际有理门检查。单个bracket的保守宽度至多2·2^25/25!+2^−64：两端各自的Taylor误差至多2^25/25!，而 exp(−x) 在非负域为1-Lipschitz，网格区间宽度至多2^−64。K的宽度至多事件数乘此界。没有把此算术误差解释为原libm或连续forward误差。

各Taylor分母整除25!·2^1600；任一单项/和的有理分母小于2^1684，K的最多192项共用此分母界，未约分交叉乘保守小于3378 bit。复用原4096-bit exact kernel，超帽立即reject；可选r,k,V原输入受256-bit parser和实际算术帽共同限制，不能许诺所有可表示实数都接受。

缺省只输出D、(1−D)、−K的向外区间，value=null。若调用者另给完整declared utility三元组，则按r+D(V−r)−kK同式保留D的相关性，给包含精确(A)的区间；不能把三个系数分别任意取点再叫同一精确值。这个数值域是affine model-clock profile。它既不是已有PEN分类准确率，也不是固定η=5 root law，更不是一般f(c,u,Y)的解。

## 7. 定理 B：理想 held-drive neuron 与解析积分

这条定理只用于说明理想连续模型何时可接上；不把它的假设倒填到机器trace。取theta=1/2，0<delta≤1/4，0<d≤2，0≤v_0<theta，z_0≥0。区间内
v'=d−v，z'=−z；
首次v=theta时v→0、z→z+1，随后仍用同一d推进到delta。

无reset的v_free=d+(v_0−d)E，E=exp(−delta)。若d≤theta，则无hit；若d>theta，v单调上升，hit当且仅当v_free≥theta，命中时
tau=log((d−v_0)/(d−theta))，
q=exp(−tau)=(d−theta)/(d−v_0)。
reset后再次hit所需时间至少log(4/3)>1/4≥delta；严格不等式来自exp(1/4)<sum_{n≥0}(1/4)^n=4/3。因此每区间至多一次，等号hit在区间右端按reset后状态取值。

设I是hit指示；有
v_delta=d+(v_0−d)E−I theta E/q，
z_delta=z_0 E+I E/q。                       (B)
无hit时含I的项整体定义为0，不计算q。原源码正是以log、expm1写这个理想公式的数值实现。它不是Euler；不过机器常数、舍入和库函数仍然有误差。

进一步取净driver a_0+a_v v+a_z z−Y，reset效用仍扣k，定义
H=I(q−E^2/q)/2。
则
B_ideal=E V_delta+a_0(1−E)
 +a_v[d(1−E)+(v_0−d)(1−E^2)/2−theta H]
 +a_z[z_0(1−E^2)/2+H]−I q k。             (C)
证明：reset后的完整路径可写
v_s=d+(v_0−d)e^−s−I theta e^{−(s−tau)}1_{s≥tau}，
z_s=z_0e^−s+I e^{−(s−tau)}1_{s≥tau}。
分别对e^−s、e^−s v_s、e^−s z_s积分，reset响应积分为
integral_tau^delta e^−s e^{−(s−tau)}ds=(q−E^2/q)/2，
并加terminal与效用跳项即(C)。多cell的加性running terms可逐cell求和；它们不是独立概率的必要假设，因为本点给定drive后本来确定。证毕。

(C)说明只知道endpoint、duration、spike_count仍不够：不同的hit时刻改变q/H。即使某个decoder恰给相同终值，连续state-dependent running utility也可能不同。这个缺项不能由原价格表的Call/Risk数字代替。

### 7.1 同 endpoint/时长/命中数仍非同一个 option

一个精确的理想 held-drive 反例足以隔开这两种合同，无须新模型执行。取 delta=1/5、E=exp(−1/5)，已知4/5<E<5/6。两组初态/drive为
d_1=1，v_1=1−9/(20E)，z_1=1/(10E)；
d_2=3/2，v_2=3/2−14/(15E)，z_2=1/(15E)。
两组都满足0<v_i<1/2、z_i>0及0<d_i≤2。各自恰命中一次，q_1=10E/9、q_2=15E/14，均在(E,1)内。代入(B)，两组区间末状态完全相同：v_delta=1/10、z_delta=1。因phase/shape只依赖末voltage，末output也相同；若进入区间的sum相同，则末sum同样相同。时长、命中数和这个末状态对应的decoder终值都相同。

但在r=0、相同k>0及相同终值V下，(A)/(C)给
B_1−B_2=−k(q_1−q_2)=−5kE/126<0。
因此即便保留末v/z/sum/output，也不能丢掉命中支付时刻来定义这个停止算子。相异的是起始state/drive及区间内事件，不是同一固定初态下的非唯一解。此例仅是上述理想profile的解析否例，未声称它出现在固定八条真实输入中，也不新增或执行toy资格。

## 8. 理想/机器关系需要哪些新数值证据

原代码的decay为exp(-0.2_f64)后转F32，而remainder中0.2为F32；log/expm1/exp无此任务已证明的正确舍入性质。原八行fixture允许历史跨库logits差，不能证明整个参数盒内的(B)/(C)。

将(A)当作某个理想profile的近似，必须给完整state/drive/decoder误差、同一clock或非零clock差、全部hit/no-hit边界包围及事件对应、每个tau_hat/tau误差、终端utility误差、state-dependent running driver的全区间误差，以及同一Emit/failure/reset和累计费用定义。未知界保持unknown，样本ULP不能补成全域保证。跨阈值时不能沿用只在固定分支内的光滑误差。

固定同一T、同一事件对应、常r,k时，若|V_native−V_ideal|≤e_V、|tau_hat_e−tau_e|≤e_e，则
|B_native−B_ideal|≤e^−T e_V+k sum_e e_e。        (D)
证明：exp(−t)在t≥0上为1-Lipschitz，逐项相减并用三角不等式。一般running误差另加integral e^−s e_r(s)ds。没有事件对应时(D)无效，必须包围整个选项，不删除不匹配事件。

原readout是固定affine48→10；理想线性head误差可由sum |w|·feature_error包围。机器FMA误差另加，argmax分类还需要margin；不从小logit误差推质量不变。

## 9. 预算、Emit/failure与可拼接性

原spike_count只是阈值分支次数，不是计算费、能源、墙钟或总资源。正常forward的选择性计数为projection FMA192、table FMA384、readout FMA480、sigmoid exp384、shape exp192、decay F64 exp1；每hit另有ln/exp/expm1各1。load softplus、归一化、其余标量算术、内存、trace、decoder/dispatch仍有费用，未知不填0。

执行前必须有覆盖每个正支的完整资源上界和预留，否则动作不获预算准入。时间deadline来自明确物理clock；不足时转已定义Emit/failure terminal，不能把已花费用清零。reset不改变累计支出、绝对时间或writer epoch。未达decoder的失败需原error、前缀和独立有界G_failure；不能成功条件化后删除失败支。trace本身不创建决策权。

每输入共同费用只有在同一输入、同一支付时刻及对应utility平移规则下才可在局部比较抵消。跨输入root entropic聚合一般重加权风险，受限同μ集合未必封闭；绝对逐路径资源帽仍包含费用。“共同”不等于免费。

在point/segment目录上控制，child预算分配和共同root μ必须沿原条件预算合同保留。独立逐状态重选最坏μ不是原静态root集合。固定模型和已给完整16-byte输入下的PEN forward是确定性的，源码没有区间内Brownian随机驱动。跨样本根不确定性不能改称该内部噪声；输入分期揭示需新filtration/条件law。Merton或金融自融资解释也需要额外假设，本包没有它们。

## 10. 固定后继验收与开放项

真实路径检查新增三个Rust exact名称，固定原八行ID 0/1/24/512/1313/1790/2048/3497。每行一次旧predict＋一次traced forward；原head溢出负例各一次；三个输入早拒各两入口，不做forward。新工作18个完整forward、9份trace（8成功＋1失败）、1728 cell记录。验证state/features另执行1728个F32加法和216个F32除法，独立计费。

只有八份真实成功trace可进coefficient fold；失败保留而不作成功law。模型、row、源码/编译/runtime、stdout、完整word payload必须同一实际绑定。原字失败不放宽门、不换样本、不重复直到通过。默认不选r/k/G，不宣称实际NDU点值或物理预算通过；须用户任务的真实utility与费用合同才能评价(A)。

完整predict的trace只是观察：八点/readout已经完成，后验Emit不能节省它们。真正停止/续行需下一独立接点：按point可中断推进、完整state/clock/resource延续、付费readout、已定义Emit/failure、不能读label的控制器，还需证明未选后续point未执行。当前不改活动native workspace或原unit29身份；真实编译须独立source/target或明确下一epoch。

本包交付候选trace源、有界affine系数核与可检查条件，不把待运行写成完成。真实8row逐位结果、全域数值误差、物理价格、在线可见性和真实decoder utility均未闭合。
