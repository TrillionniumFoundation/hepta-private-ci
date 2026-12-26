# PEN stop-conditioned readout 与逐输出风险 critic：固定目标的两阶段接口

## 1. 本后继改变什么

本文件是独立方法合同，不改原 PEN 模型、原 fit512 critic、原 actor α=1/8 或已冻结的 16 条 backoff 规则，也不把它们的负面结果改成成功。具体后继已经写为作者的固定源码 pen_stop_readout.py（17510ca6f2fbea0499da40fd286ee8f97a16bfb0）、saved consumer（976f06e895f1c72ef0c393eba28d6e83ebea25ca）及12个固定例（6b8795cfb5c50dc3880faf359777872e4e9b6129），均未执行。本补充逐项绑定该源码与 PREREG dab823404988bd957ff40e6657cd9ce598668ec0，不另写 ridge、Owner、调度器或模型执行器。

固定外部质量目标仍为
    r=(1{ŷ_L=y_L}+1{ŷ_R=y_R})/2，η=5，
    M=E exp(−5r)，q_L=P(ŷ_L≠y_L)，q_R=P(ŷ_R≠y_R)。
标签只用于离线 readout/critic target、校准和终态评估；在线 policy 的输入不含标签、ID 或未来输出。未知物理价格、加载/选择/复制/critic 开销保持未知。

作者预先确定的数据分工是：原 critic_fit 的前 256 pairs（512 digits）训练三个 stop readout；后 256 pairs（512 digits）训练 critic。decoder 永久冻结后才构造 critic targets；不作全 fit 重训。原 cal128 和 exposed-test256 不用于任一拟合。此分工避免“cross-fit 头的 target 当作全 fit 头的 target”的错配，但不消除既有 encoder 训练或旧 test 的曝光。

## 2. 精确来源与状态

核心原始接口是 hcsn_pen_point.rs blob b421c3b84f95dacabecfe573ca8bff83eb82b56d：
- 15 维 operation 标签及 BEGIN/POINT/EMIT 为 6–29 行；
- Ready/Emitted/Failed 和 view 是 38–79 行；
- emit/emit_inner 为 265–309 行。Emit 成功后永久 Emitted，失败保留已付前缀；
- feature 前 24 项是原 F32 sum/8，后 24 项是最新 last，不改为 sum/k；
- readout 逐类从 F32 零 dot 开始，48 次 w.mul_add(h,dot)，再加 F32 intercept；共 480 FMA、24 feature divisions。

原 teacher/test 验证器为 5150e3dbbdd4f4aac245beb70a10b3a86d83aa98。Teacher 严核 stop4/6/8、同一 common-four96 字和真实 paid terminal；Test 严核三完整菜单、两输出 paid mask、shared budget 和相同 predecision192字。原 critic 6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad 的 192D 顺序、标准化和 sequential F64 推理，是新 critic 的可复用算术父，而非新权重或目标已完成的证据。

来源模型 SHA256 为 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74；原数据 receipt 为 8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85。真实保存值来源是已接受 receipt reconciliation publication 09b8d148ba24ffdeb92530a4bbefe520a3a14cf7；原科学 H1/QUALITY=false 保持。原 37 文件的 pins 由 INPUTS.json 93a5be7d394bfa6abd74b0ff06898626389bf563 给出。

### 状态与 post-Emit 的区别

记固定 body 为 θ；输入 x 是已给完整的 16 bytes，区间内没有新增 Brownian 或随机揭示。P_{θ,k}(x) 包括 point index、voltage、filtered、sum、last、decay/model 参数、spike count 和剩余 operation budget。在线相位还需 Ready、active_cell=None、attempted_logits=None；共同状态 S44 是两个实际 Ready child 的固定 192 字及共享预算/paid 状态，不是只含一个抽象 k=(4,4)。

原 teacher 在 Emit 后保存的 sum/last 可用于只读离线特征提取，因为 emit_inner 不修改这些神经数组。但该 view 是观察，不允许拿来 restore 真实 session。离线提取特征不意味着运行中可以免费 peek/readout，也不能把 Emitted 恢复为 Ready。

当前192维critic输入只是该完整执行状态的数值投影。Ready相位、已付输出、模型身份、共享预算及原输入context由调用合同另保留；源码不证明192维本身是Markov充分状态。固定三完整菜单的离线评价不需要假称已取得多模态encoder充分性，后续逐步重选则必须另核同一条件law及状态/信息合同。原16-byte输入早已给定，后续PEN point是计算状态逐步显露，不是新外部随机观测。

## 3. 同一 body 下保存特征的可识别性

**命题 1（固定 body 的保存特征）。** 假设原存储行通过 model/input/point/完整输出/操作账的固定校验，所有 point 运算按原顺序执行，且 body transition 不读 decoder 的 readout/intercept。则每个 k∈{4,6,8} 的保存 sum/last 唯一确定原 FP profile 的 48 维 feature φ_k。

**证明。** begin 和每一 point 只由 θ、固定 x、此前状态决定。按 k 归纳，替换终端 head 不改变原 point 状态。emit_inner 只构造 feature、执行 readout、记录 attempted_logits、扣费并关闭；不修改 sum/last，因此成功 Emit 后保存的这两数组等于 Emit 前对应数组。依原 F32 除法构造 sum/8 和原 last，得到同一 φ_k。此结论不给出新 head 的 logits，也不授予恢复 session 的权限。证毕。

在声明的新 head 算术图 D_k 下，label y 和这些 φ_k 可识别新 head 的预测类别及离线错误；必须真正计算 D_k，不能复用旧 logits。当前作者已明确选择独立 F64 profile：先按原 F32(sum/8)＋last 构造48维值，再用该 stop 的固定 F64 mean/scale 标准化；逐类以 intercept 起始，48次单独 multiply/add，finite 后取最小类别索引打破最大值平局（core L161–182）。这不是原 F32 mul_add 图。三个 stop 的 mean/scale 也属于 D 的冻结身份，不能只固定斜率而遗漏标准化。

原 F32 feature 的只读重建按声明的 IEEE binary32 round-to-nearest-even 语义，2幂除法在F64中精确后作一次F32舍入；作者第一固定例检查subnormal ties和负零。此处没有运行该例，不凭数学等式声称新native图已逐字通过。新F64图目前只给保存数据的 counterfactual readout evaluation，不能冒称旧F32 head已改善。未来任何F32量化或改变归约顺序均须另立身份并重新生成target/核输出；F64拟合或loss下降不提供这种等价。

## 4. 第一阶段：只训练 decoder，随后永久冻结

设 A={0,…,255} 为原 fit pair 索引；每 pair 的两个 digits 都属于 A。每个 k 先将 φ_k 的精确 F32 值提升到 F64，只用这512个digits计算48维 mean 和 population std，并将scale下截到1e−6。用这些固定标准化值和末列常数1形成 X_k∈R^{512×49}；Y∈{0,1}^{512×10} 为真实 digit one-hot。当前core的 _ridge L78–113完成这个顺序，fit_heads L115–145只接受(512,3,48)状态和512真实标签。

固定 λ_D=1，拟合
    W_k = argmin_W ½||X_k W−Y||_F² + ½||W_{1:48,:}||_F²。
不惩罚 intercept；不以 cal/test 选择 λ、stop、checkpoint 或候选。新科学执行必须记录 F64 solver 的 runtime 身份、有限值、残差以及实际返回；理论实数最优不等于某次 F64 solve 已精确求得。

**命题 2（确定训练目标）。** 实数下三个 ridge 问题各有唯一解。

**证明。** 对任意 u=(v,b)，uᵀ(XᵀX+diag(I48,0))u=||X u||²+||v||²。等于0先推出 v=0，再由512个常数行推出 b=0。因此矩阵正定，每个输出列有唯一最小点。该结论只针对平方 surrogate，不推出分类错误或 NDU 下降。证毕。

拟合后执行预先声明的权重转换/布局，记录三头完整 bytes、dtype、布局、feature/rounding/argmax profile 与 source/runtime/data pin，形成 D=(D4,D6,D8)。**冻结 D 之后不再用 B、cal 或 test 重训它。** 非有限、布局或准入失败返回失败前缀，不挑另一个结果。

当前原 point API 的 emit 只用原 model.readout，作者没有改它。此轮完整保留原paid head，再对保存终态作新的付费F64后处理。可实现的最小live后继也应按同一语义：原PortfolioSession先正常推进并paid Emit；在Emitted或其不可变终态view上另执行绑定D_k的F64后处理，另外扣费并生成新的输出。它不恢复Ready，也不删除已经执行的旧head。如果未来想直接用新头替换原head以节省那480 FMA，必须另改受费Emit API并新验；当前没有这种节省结论。

## 5. 第二阶段：固定 D 后建立 joint 与两个 risk targets

令 B={256,…,511} 为原 fit pair 的另256对。A∩B=∅，两个集合按预先给定索引划分，不用标签或结果重新分组。新 critic 的训练规模是256 pairs；它不是对旧 fit512 critic 的不动声色替换。

固定菜单 m0=(8,4)、m1=(6,6)、m2=(4,8)。对每个 i∈B、action a、output j，用同一 frozen D_{m_a,j} 和同一 φ 构造
    e_{i,a,j}=1{argmax D_{m_a,j}(φ_{i,j,m_a,j})≠y_{i,j}},
    k_{i,a}=2−e_{i,a,L}−e_{i,a,R},
    t^M_{i,a}=exp(−5 k_{i,a}/2)，t^L=e_{i,a,L}，t^R=e_{i,a,R}。

joint target 从同一个 pair 的联合正确性构造；不能用两个边际 moment 的积代替，除非另有对应条件独立性证明。

输入 Z_i 为实际 common-four 192 个 F32 字提升后的值。只用 B 拟合192个 mean/scale，保留原 floor 1e−6 与末列常数1，得到 \bar X∈R^{256×193}。固定 λ_C=1，九个输出列（3 action×M/L/R）共用一个 Gram、一次多右端 solve；只罚192 slopes，不罚 intercept。正定性证明与命题2相同。

数值 target 的 exp 三点复用旧 FIT.target_words 的固定 F64 words，评价复用旧两个 exp160 外包；这两者的语义不同。前者定义有限 ridge proposal，后者包住外部真 exp。risk_targets L194–203以同一pair的两类结果一次生成[M,left-error,right-error]，fit_risk L205–230将HEADS完整SHA嵌入RISK。新实现不需要新 exp/log，但必须核两个来源都对应同一 η=5、同一奖励三个原子，不能将浮点训练target当作外部真moment。

**命题 3（decoder 冻结后的目标一致性）。** 若所有 critic target 行都绑定同一个 D 的完整 pin、同一 body/input/feature/inference profile，且此后 D 不变，则 critic 的拟合对象严格是该已冻结 decoder 的三个动作的经验 M/L/R 目标；预测值不因此等于目标或真实条件期望。

这不要求 critic 拟合误差为零，也不把它变成条件期望的无偏估计或置信上界。反之，若先用交叉拟合头产生 target，随后换成全 fit 头 D'，仅凭共享架构、损失下降或相同 stop 不能保证 target 不变；必须重新计算或证明逐输入输出相等。当前 A/B 分工通过永久冻结 D 避免这个目标漂移。

## 6. 可执行的有限 policy 提案与最终门

新 critic 输出九个 finite score。冻结的唯一提案规则是：先将三个M估计裁剪至[旧F64 exp(−5),1]、六个risk估计裁剪至[0,1]，以新D的m2为预测reference；保留预测L/R风险均不高于m2的action，再按预测joint M最小、原index最小选择（core L271–292）。m2自比保证预测菜单非空。此裁剪只使提案值在合理范围，不产生置信上界；比较对象仍是预测新D的m2，不能据此声称对旧baseline可行。

该新规则属于独立 epoch。当前已冻结 16 margin backoff 不调用它。若作者另选有限规则族，必须在 cal/test 之前完整冻结；未填规则不能由已暴露 test 临时选取。

外部reference在当前PREREG中唯一固定为原旧head的static action2；它的真实输出必须与同一输入/标签逐行接合。三个新D静态菜单仅作diagnostic，不能因其中一个较好而换掉唯一proposal。当前定理不顺带证明相对旧learned critic或16规则backoff的改善；若后续要求这种比较，要预先固定相应reference并另过相同门。cal只决定是否接受；未接受时保留原decoder＋原baseline2，不能将未经验证的新D的m2当作旧baseline。

对 n=128（cal）或256（exposed test），固定
    μ_i=(511/512)U_n+(1/512)e_i。
同一个 μ 同时用于 candidate/reference 的 M、左错误、右错误。对 shared3atom 系数先合并再按原 exp160 区间取外包；严格 M 改善须全部上界<0。每个输出的 hard gate 为
    [511 Σ_i (e_new−e_ref)+n max_i(e_new−e_ref)]/(512n)≤0。
不得因 joint M 下降而删除右输出门，也不得在 test 失败后改 λ、分割、规则或 reference。

**命题 4（固定经验域的外部改善）。** 若完整新 policy 的每个被选固定菜单输出均按所绑定 D 的实际图得到、labels 未进入 policy、上述三个门对全部顶点通过，则对其凸包中每个同一 μ，外部 η5 CE 严格提高，两个输出错误不增加。

**证明。** 记端点差d_i=M_new,i−M_ref,i、δ_{ij}=e_new,ij−e_ref,ij。先合并同一奖励原子的带符号系数再用exp160包络，得到每个μ顶点的真实moment差上界U_i；取U=max_i U_i<0。顶点线性性给凸包内每个同一μ都有ΔM(μ)≤U，且两个错误差≤0。M_ref,M_new>0，令x=ΔM/M_ref>−1，则−log(1+x)≥−x。因此CE_new−CE_ref≥−ΔM/(5M_ref)≥−U/(5M_ref)≥−U/5，因为质量奖励在[0,1]使M_ref≤1。误差支持公式是各顶点表达式[511Σδ+nδ_i]/(512n)的最大值，故硬门确实同时覆盖整个同μ凸包。证明完全不依赖critic自报误差小、surrogate下降或ridge loss；这些只产生候选。证毕。

该定理是冻结经验支持的终端评价，不是一般递归 NDU/Bellman、逐时 rectangular robust DP、连续 HJB 或全局神经最优结论。cal/test 已曝光，不能据此作新独立泛化声称。

## 7. 当前数据能与不能识别什么

可识别：固定 body 的4/6/8特征；固定新 head 图的离线类别；真实 pair 联合 M 三原子计数；两输出错误；固定 policy 在这些保存行上的同μ门。现有数据中两输出关联必须保留。

不能仅由数据识别：未保存输入或新噪声下的条件 law、全域风险上界、真实 completion时延/能量/硬件价、改变body后的轨迹、与随机时长NDU driver的完整段算子。由保存的 post-Emit state 也不能识别一个已实际执行的新 live controller。

joint scalar 的信息缺口是严格的：correctness(1,0)与(0,1)具有同 reward=1/2 和同 moment=exp(−5/2)，但 L/R 风险相反。因此至少需要两风险目标，或等价的完整 joint correctness 分布；joint scalar 不可逆地丢失了这些约束信息。

旧恒定完整策略混合的否定结论只对与输入无关的同一w成立。条件policy的端点值是Σ_i μ_iΣ_a w_a(S_i)M_{ia}，一般不能把w_a移出输入求和；更换冻结decoder又改变了各M_{ia}和错误列。因此旧constant-mixture dual或当前16规则校准拒绝不能推出所有条件policy不可能改善，也不授权在已见test后扩搜本轮规则。新readout/risk是预先固定的独立epoch，仍须自己的真实cal/test门，任何失败保留。


### 三个真实条件目标足以确定二输出错误的联合表，但回归分数未必是概率

令t=exp(−5/2)∈(0,1)。在任一固定可见状态S及完整动作law下，记q_L=E[e_L|S]、q_R=E[e_R|S]、b=E[e_Le_R|S]。逐个枚举四种(e_L,e_R)可得恒等式
    M=t²+t(1−t)(q_L+q_R)+(1−t)² b。
因此若这三个数是**同一条件law的真实值**，则
    b=[M−t²−t(1−t)(q_L+q_R)]/(1−t)²，
并由b、q_L−b、q_R−b、1−q_L−q_R+b恢复四格表。其可行性恰为0≤q_L,q_R≤1以及
    max(0,q_L+q_R−1)≤b≤min(q_L,q_R)。
这些条件充分，因为四项此时非负且和为1；必要性来自事件交/并界。这也证明joint M单独不可恢复两项risk，而加入两真实risk在二输出二元正确性问题中已包含完整四格信息。

该恒等式中的t和t²是真实exp；若讨论训练用F64原子c1/c2，应分别保留两word，使用c2+(c1−c2)(q_L+q_R)+(1−2c1+c2)b，不能假设两word恰满足c2=c1²。

当前ridge的三个预测分数并不自动满足这套一致性。分别clip到三个区间仍不足：q_L=q_R=0强制真实M=t²，任取另一个clip合法M都会与联合law矛盾。当前代码没有声称这些分数是概率或置信界，其功能只是固定proposal；本补充不添加coherence筛选、不改变已冻结选择规则。原始真实类别产生的targets与最终同μ gate不依赖预测分数恰好满足上述表条件。未来若把三个预测接成递归转移law，必须补这一一致性及误差范围，不能直接把point estimates当作真实联合转移。

## 8. 费用与失败合同

当前新decoder没有沿原F32图：每个额外F64 head需24次原feature F32除法/48次提升、48次标准化减法和除法、480次F64 multiply＋480次F64 add、9次类比较。原paid Emit的480 F32 FMA和24div全部保留，不能拿新图替代或抵扣。每pair另有192维标准化、9×192 F64乘加与固定控制比较；读头/加载/复制/选择价格和频率仍未知。旧15维上限不是这些工作的免费额度。

联合三菜单仍是12个point+2个head的目标路径，仅在每步原shared budget、Emit reserve、failure prefix及同状态约束均通过时有这个模型操作结论。任何非有限新 logits、余额不足、头pin变化或不合法stop都失败；保留已支出账，不能只对成功路径条件化再宣称无条件质量。

训练/离线评价是新的工作：三个49×49多输出ridge、一个193×193九输出ridge、规定次数的新 head 数值评价和保存词比较都须计账。可以复用已验证 body states 避免重跑 body，不能把新 head 计算计为0。

机器合同将 native post-readout/parity、actual trained artifacts、完整物理价格与泛化结果保持null。它们是后续明确的接线项，不是本次方法证明产生的值。

## 9. 同源离线评价何时对应未来live后处理

**命题5（限定同源复用）。** 设一条真实候选live执行按原预算从Ready(4,4)选择固定三菜单之一，直到两次原paid Emit成功；其两个终态sum/last的全部F32 words、stop、输入、body参数均等于保存行。再设新HEADS完整字节、F32 feature转换、F64标准化/逐项乘加/平局规则与本包完全相同，且所有额外资源均预留并实际计入。则保存consumer计算的新两输出类别及由真实标签确定的质量atom，等于该live后处理结果。

**证明。** 相同state words经相同feature图产生同48值。每stop的mean/scale/weights/intercept都由相同HEADS字节确定；逐个浮点操作归纳得到同scores words，进而同argmax。两个类别和固定标签确定同correctness atom及左右错误。比较只针对新输出的确定映射，不把其执行时间或费用由离线数值推定。若任何中途或paid输出失败，前述成功终态假设不成立，必须保留失败支付而非改成只对成功样本归一化。证毕。

本命题不是已经完成的native parity。现有源码只有保存数据后处理，native同源执行/额外资源接线仍null。即使新F64成本恰对两candidate相同，输入依赖的公共成本也不能无证明从根entropic aggregation中删除；本次外部reward严格限质量r，物理price未知，不宣称完整成本NDU提高。

## 10. 具体源码绑定、有限检查与工作量

CORE 17510ca6…的HEADS格式为8-byte magic＋model/data/PREREG三项32-byte摘要＋3×586个F64，共14168 B；每头586=48mean＋48scale＋10×49参数。RISK为8-byte magic＋model/data/HEADS/PREREG四项摘要＋2121个F64，共17104 B；2121=192mean＋192scale＋9×193。旧7776-byte critic格式不复用。

saved consumer 976f06e… L193–217只用states[:512]与labels[:512]拟合头，先真实write/fsync/readback HEADS，再用states[512:1024]和common[256:512]拟合risk；之后永久不改头。L218–255完成cal和六件冻结输出；拒绝时0 test shard reads。L256以后才读取已暴露test，且仅评唯一冻结proposal。Teacher物理文件是80-digit一片，teacher_06跨A/B、teacher_12跨B/cal；可以完整读文件验证SHA，但必须在任何统计前按给定索引过滤。物理读取边界不等于训练角色许可，也不构成独立抽样保证。

作者已有12固定例，覆盖feature舍入/非法词、stop选择、非零F64算术、wire绑定、9target联合与逐输出、风险筛选、clip/tie、常量feature ridge、HEADS错配、test前冻结与joint单独改善不能越过右错误门。该12例/15预期拒绝/1个两行资格ridge均source-only；本补充不执行也不再复制另一套资格。CHECK_PLAN列明它们与各命题的对应。

全成功分支的有限新增算术上界：decoder fitting提取1536个feature；B/cal/test共3840次新head预测，合计5376 feature、129024原F32除法、258048提升；head1,843,200乘和同数add、34560类比较。风险cal128＋test256共384次预测，663552乘及同数add、73728提升/标准化各项、最多6912 clip比较/2304risk比较/768moment比较。三个49维head solve和一个193维9目标solve的normal-equation逻辑dot项为14420992，残差逻辑dot项407271；这些不是实测BLAS指令。原teacher/test验证和旧critic回放、interval gate、序列化/IO另记。所有计数只是冻结有限工作界，不是运行结果或物理时间保证。
