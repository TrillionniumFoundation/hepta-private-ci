# ACT40：实际接口边界与固定捕获／同域对照方案（待审，未执行）

## 已闭合的对象身份

本方案只使用当前候选8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a、其94a8…完整adapter、原c216…已完成job、source450f0903…及固定20对40行。完整文件SHA和私有行顺序见PLAN_FOR_REVIEW.json。actual job的runtime是08082d…，不能用早期config的b6controller代替。六个ACT核心模块和两份PRICE校准源已逐字对应actual job pins。

40行不是未见集：原模型已经在这些行上进行80个ACT步骤。它们与此前42行缓存的row-id交集为0；此前42行不能替代本次表示。原969,972字节sealed source保存394个闭合行、40个固定calibration ID、20个固定pair、父概率/标签和116个原始文件pin；本次metadata审计没有重新证明全部116原文件内容。未来捕获须按原check_source规则核验这些原件，缺失即停止，不能自行关闭验证。

## 两个正确性目标必须分开

原代码明确使用FROZEN_PARENT_ANSWER_CORRECTNESS_ACT_VS_ESCALATE。40个parent_correct均与所存冻结父答案的首索引argmax及真实类别一致，20正20负。原标签没有发现翻转错误。resident_training_v2.action_observation同样接收布尔parent_correct，并据此计算ACT Brier；最终closeout调用者的完整当前源尚未取得，不能把未读的调用链作为已验证事实。

实际resident_predict先让当前模型的raw scorer softmax生成ACT所需top1、top1-top2和归一化熵；ACT还接收同次pooled768及k/255。外置PRICE calibration在模型forward之后才修改candidate_probs，不反馈ACT输入。action_inference依然输出父正确性概率与research-only建议，始终model_or_trade_permission=false。它并非对当前校准答案的自动交易许可。

若未来目标改为“当前冻结calibrator输出答案是否正确”，那是一个明确的新目标。已封PRICE源码RNE合同只允许类别2/3成为首索引赢家；40个真类中21个在其外，20个旧父正例中14个在其外。条件性的14条冲突不能写成旧标签算错，也不能声称已前向计算了当前40个答案。本次主训练目标保持旧父correctness；同次新捕获所得current-calibrated correctness仅作为固定诊断，不据此改标签或选模型。

## 表示为什么仍需一次完整模型加载

当前PRICE依赖冻结encoder、类型embedding、两层Transformer head、scorer LayerNorm/两仿射层及当前4个scorer adapter张量。pooled768不依赖scorer adapter，但三个置信特征依赖当前PRICE。ACT W1/b1、GELU、W2/b2及A64/B2不影响PRICE。完整母checkpoint绑定643,835,514字节SHA9d628f…；3个温度buffer不是本forward中的外置calibrator。

只允许最后P64 rank1读出时，H64与同次pre-LoRA baseACT2已经足够重放base2+linear(linear(H64,A),B)，40行最小数值载荷10,560字节。必须保留原两次dot及最后加法，不能换成融合BA矩阵dot。完整W2修改需要H256；W1或表示修改需要INPUT772。范数门另需原W2、父矩阵和PRICE不变项，不能从base2推导。

目前不存在已保存的这40行INPUT/H/base2。原run_closed_action_phase仅在进程内按pair缓存输入，job与candidate未引用parent-action-cache。实际scheduler没有Torch，GPU属于有界子进程；resident_launch只支持train/predict/owner-predict，每个worker随后导入Torch，predict再加载完整checkpoint。没有证据支持免费接管已加载321M模型；也不能把过期future-slot predict计划伪装成历史捕获。新离线捕获owner必须有单独合法用途、身份和资源门。

## 固定的一次捕获

建议在任何输出出现前冻结以下全部条件：

1. 仅20个原pair，按source.pair_row_ids原顺序；pair内部顺序保留。raw sealed state逐字复用，k=7时最后特征为7/255；不改prompt、不改padding/max_len、tokenizer或截断规则，不新增样本。
2. 复用实际08082模块、对应固定base、完整当前adapter和原父artifact。原Python3.14.4、Torch2.13.0+rocm7.14.0、ROCm7.14.60850、gfx1150只作为已观察身份；执行前需重新核七文件/实际库等profile，不继承Kaggle2.11资格。
3. 执行语义对应原closed-action首次pair forward：cell.train(True)使上游eval，PRICE及上游冻结，仅ACT A/B保留原requires_grad状态；全局grad-mode保持原路径。0 optimizer、0 backward、0loss用于选样。不改用torch.no_grad或单行batch冒充相同训练表示；二者可改变数值调度。
4. 使用观察hook保存同一次执行的INPUT772、W1输出Z256、GELU后H256、P64 H64、base线性层实际输出2、current最终ACT2、PRICE7 logits/raw probabilities/外置calibrated probabilities、mask与所有编码token数组。hook只读取/clone已有输出，不另做W1或base层forward。
5. 计数严格20 encoder/full-model调用、40 row；同一完整输入支持所有后续head比较。保存每个pair的长度、布局、dtype、device、profile和source/hash。完整frozen参数保护检查和原norm_report的费用单列。
6. 额外20次小rank1读出（40行）用于检查cached H64+base2是否逐字重现current ACT2；任何不一致保留全部差异并终止下游比较，不换后端、容差或reduction。这个控制是本次缓存合同，不是所有未来完整模型运行的决定性证明。
7. 仅基于捕获的raw PRICE复用actual calibration.apply与冻结profile生成诊断标签；同时保留原父标签、两个常量动作和所有40行，禁止根据输出重排/重配对。

RAW数值数组INPUT/Z/H/H64/base/current/PRICE合计远小于1MiB，编码数组和原记录另计。建议同次保留完整H256而非只10,560字节的最小载荷，以便验证原W2/范数及未来资格，避免再次加载321M。没有第二次backbone捕获或自动重试。

## 拟定的同域方法对照，当前仅为待审设计

先以固定缓存确认P64允许域是否能改变实际任务规则；若得到严格有限域不可达证书，作为边界结果报告，不为获取正结果扩球或改表示。旧336证书只覆盖原42 pooled，不能覆盖这40新输入。

为了消除“方法不同”和“目标/子空间不同”的混杂，建议先做64维canonical contrast内的两个同目标方法。令h_i=H64，b_i=baseACT0-baseACT1，固定B=(1/2,-1/2)^T、A=d。则理想margin为b_i+h_i d，两个通道的有效更新为(d/2,-d/2)，秩至多1，||C||_F²=||d||²/2。该域是原rank1域的一个显式子域，不能冒充66因子全域；实际当前Adam端点可有共同分量，仅作历史描述对照。

建议在捕获前固定名义||d||半径r=2^-8，算法内部半径r*(1-2^-20)；两方法完全相同。该明确子预算不冒称原允许球的全部边界。最终F32 A/B和全adapter完整typed保护、原parent-centred per-layer/global norm_report及原native参数门均必须通过；任何失败保留并回退CURRENT，不加临时缩放或搜索。原PRICE四张量不变，原W1/W2不变。

主目标是固定40个父标签的标准化ridge：
J(d)=1/(2*40) sum_i[(b_i+h_i d)/T-2s_i]^2 + (lambda/(2r²))||d||²，
s_i=+1父正确、-1父错误，T使用原2688.9150390625，lambda建议1/64。它是一个显式新head surrogate，不等于原温度CE；不能将不同loss的旧Adam端点称作匹配对照。

直接法用同一个64×64Gram的球约束KKT线性求解，零起点、固定64次乘子二分上限；首次无约束解在内部半径r_alg=r*(1-2^-20)内则mu=0，否则预定解析上界||g||_1/r_alg作为二分高端。所有浮点求解还需最终精确可行／gap核验，失败不推断无解。一阶对照用同Gram、零起点、固定L=||H/T||_F²/40+lambda/r²、步长1/L、1024步向同一内部球投影；检查点0/16/64/256/1024全保存。只按TRAIN J与完整可行门选择，平局最早步骤；不以当前PRICE诊断或旧42结果选步。未收敛不延长。二者所有计算/Gram/线性解/梯度/序列化／小头读出计数和成本全保留。

两方法输出RNE32 A=d、B固定±1/2，必须重新以真实factorized F32读出评价，而非把理想b+Hd当作实际输出。各40行actual-v8 rule、原父Brier/CE/0-3-0.5代理成本、current-calibrated correctness的同指标全部报告。原current模型、常量ESCALATE和常量ACT为固定对照。全部数据均见过；不声称市场NDU、经济收益、未见泛化或生产部署资格。此前42可作为另列的历史保留检查，但backend与表示来源不同，不当作本capture profile的未见集。

上述KKT/PGD数值参数是可具体评审的建议，尚未变成批准的科学执行协议；任何修改必须在捕获数值前记录。历史80步ACT Adam只作实际生产训练端点的描述，其目标、66因子参数化与运行费用均不同。不能把“解析KKT”叫完全不用任何导数，也不能把head一阶对照叫整网重训。

## 资源、内存与合法执行边界

已有完整state inventory有321,908,998个F32 state元素，权重/buffer数学存储下界为1,287,635,992字节，另有小非persistent buffer。16MiB只限制CPU widening staging，不是全加载峰值。原job记录GPU allocated1,591,958,016、reserved1,621,098,496、RSS1,839,026,176字节；UMA下RSS和GPU不是可相加的独立占用，也不是未来峰值上界。

原ACT阶段记录20 encoder/80 ACT head调用、GPU同步wall26.224687秒；全job100.903781秒还包括PRICE训练、加载等，未有可独立当作全成本的旧CPU数。新捕获建议整次120CPU/180wall硬成功上限（执行前仍需完整owner/source审查），独立子阶段预算、所有校验/模型加载/数据读取/输出归档/失败均包含；此前cloud失败和UNKNOWN费用保留，不补零。后续64维方法比较另冻小CPU上限；不让捕获成功自动授权训练。

03:28 UTC旧trainer-admission记录是HISTORICAL_TRAINING_RESOURCES_ONLY、ROLE_MEMORY_PSI_V2、minimum_available=8GiB；当时MemAvailable6,283,210,752、PSI avg10=.47/avg60=12.13，admit_new_worker=false。这是带时点的trainer证据，不是所有角色永久被拒。当前没有证明新的合法offline capture角色及准入通过，不能通过改target名字、绕过flock/cgroup或直接调用model.py来回避。原resident_launch要求真实owner task、parent-death guard、sandbox和无交易权限；不伪造任务。

现有Colab未解分配属于另一个NDU owner；原Kaggle ACT请求UNKNOWN且正常读取403。不得重提旧请求或接管该Colab。新40捕获若未来走云，必须独立用途、可查询权限和完整数据/资源协议；不能挪用旧42未知job的身份或成本。pocket4最近四个已知文件只读请求因正常传输端点不可达失败，完整记录保留，不循环探测、不换路径绕权限。

## 当前可执行前缺项

- dataset.py、resident_evaluate.py、resident_owner_consume.py、resident_owner_predict.py的actual08082完整源，已知精确job pins和路径，读取因连接失败尚未闭合；尤其完整encode contract与closeout parent_correct调用者。
- 新历史capture的合法owner/role、完整资源guard源码与fresh准入，保持原8GiB/PSI规则或明确经过审查的独立规则；目前无启动授权。
- 新capture数值profile的完整当次身份，不继承旧2.11或只凭pyvenv.cfg推断实际Torch库。
- 可读原116原件与完整母checkpoint/tokenizer核验；只需在原host读取，不需要为该计划新下载基座。
- 完整capture程序/owner及上列对照源的最终冻结审核。目前所有新增科学计数均0。

