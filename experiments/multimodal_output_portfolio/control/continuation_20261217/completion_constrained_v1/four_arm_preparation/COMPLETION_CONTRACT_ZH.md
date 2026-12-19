# A+B：目标无关完成构造与真实内容接受的四臂后继
状态：新版本源码及正常请求准备；本 agent 未运行、AST/import、H 操作或改 ref。旧九源与旧实际结果完整保留。
## 1. 真实问题与版本边界
旧实验16提案全commit，joint_gated与joint_ungated逐checkpoint相同；所收代表文本为空。实际 P06_02 两棵树显示EOS/STOP/费用的退化与代理梯度—实际byte不一致同时存在，完整报告e9eb2a2ded8c15d9b08896b8d3c858f5c6c5d51f不改。
本版本A修改实际文本构造、合法菜单与未完成终端；B增加固定μ逐模态实际质量门。新objective/decoder定义不能冒充旧实验同一指标的直接改善，所有臂从同一新定义初始law重新比较。
新task为 /home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-completion-20261218-v1；独立run_01、schema与key。不存在自动重试、追加轮次或下一阶段。
模型91620b4daa31f7d36a7846b03a01f93424516f66、严格区间e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40、准入51318c39e852753ffb2c5ed098b25cd6d85b5bfb、生命周期b6e6ffa8e1fad77d9f23b217582d38409198567e原字不变。
因此提案仍是原soft surrogate的一次固定梯度步骤，未添加EOS margin、未宣称该梯度等于UTF8/量化实际byte梯度。B只认证接受时的实际离散结果，不能保证提案会通过。
## 2. A的公开完成定义
请求mask沿原已核bank固定为四个1。completion仅检查实际codec.decode的结果，不读target、视频ID、split、quality或费用。
文本必须有效严格UTF-8且实际payload长度1..63字节；numeric仍为原32×32 RGB、16000 PCM词、四帧RGB的合法固定格式。NUL、空白、无意义字符不排除；结构完成不是语义充分。
UTF8构造器首EOS禁止，EOS仅在无待续字节时可选；每一步仅允许合法前缀且剩余payload槽足够补完的byte。第63位置保留EOS，先前EOS后填充token256。最长63字节payload，所有Unicode标量在剩余槽足够时均在语言中可表示，不收缩ASCII。
E0/ED/F0/F4续byte区间排除过长编码、代理码与U+10FFFF以上；最高分合法token选择，平局最小tokenID，全head原torch有限门保留。该语言可表示性不等于有限共享网络实际可达到每个序列或存在正采样概率。
实际source1e6ede5207f0a41ab642e5d551460e025e1b5f97已由ROOT独立正常运行微性质源：32768检查／30656允许转移／18Unicode例／257首偏好均成功；这是ROOT报告的单组件事实，不是本整阶段执行。
## 3. 合法菜单、终止与完整概率
每个公开history由requested、当前四份实际payload的complete及remaining给菜单A：remaining>0时可refine请求模态；仅全部请求完成时STOP合法。A不依赖target或未观测innovation。
整数policy保每个合法动作至少1，非法动作0，精确和16。仅在A内归一原实际F32概率，先各给1，再按largest remainder分16−|A|，平局动作ID。非空|A|≤5；真正A为空的非终端直接拒绝，不能调用T公式伪造概率。
仍完整构造76payload、9policy节点、73规范路径；零概率的路径也存原tree，固定μ分母不随STOP或policy变化。
H=2未完成leaf保原正count，净reward事前固定−1；其fee另报告但不在−1之上再扣。低于horizon的非法STOP必须count0。不得丢弃失败路径后重新归一。
严格core仅过滤count=0，8context完整正概率仍总8192；atom数1..584。失败reward−1映射u=1+r=0，仍在原exp范围，Q32误差和2^-32 CE改善门沿旧证明。
## 4. 固定generator合法菜单oracle
同一public history的A必须相同。对continuation partition Q，整数n_a≥1、Σ_A n=16的最小值为T_(16,A)=(Σ_A Q+(16−|A|)min_A Q)/16。
证明：令n_a=1+m_a，m_a≥0且Σm=16−|A|；线性最小值把余量全放最小Q。A为空不使用该式。下/上Q端点分别代入形成有序界。
原public key/相同实际bytes分组、innovation等权、指数/对数严格core及cost界均沿旧。不可观测contextID、目标、innovation符号不是分组坐标。
该oracle是固定generator／全public-history／合法dyadic policy的放松，不是共享NN可实现policy最优、外层generator最优或自然总体误差界。原三个false/null结论保留。
## 5. B固定μ实际内容门
μ事前固定为8个train context×73条完整动作/innovation规范路径的均匀分布，分母584。所有树仍真正生成全部路径，按路径末实际四模态decoded payload的原quality精确Fraction求均值。
旧/新摘要绑定相同context顺序、完整路径SHA、四请求与分母；不按policy概率、STOP选择、成功路径或target分组改变μ。所有候选规范路径必须结构完成。
四个模态各要求严格Q_m(new)−Q_m(old)>0，门槛固定0，不从eval或本次结果调节。所有分数来源于已实际序列化且实际decode的payload；没有用soft值代替。
三gated臂commit当且仅当原严格CE改善门与B同时成立；joint_ungated保原无条件commit，仍记录两门。父门核decision原文件与verification逐字JSON值、布尔交集、hold/commit checkpoint身份和train-only context。
仅改变policy独占参数且所有shared-state/head/codec/path输入不变时，每条实际bytes与μ质量都不变，故四个严格提升门阻止纯频率改善通过。同时改变共享θ不属于此前提。
该交集可无可行proposal。hold后原确定性propose会再次产生相同提案；仍如实记录四轮，不额外尝试、改步长或替换为成功案例。
每轮content_gate新元数据≤4096字节，嵌入原decision≤16384与verification≤262144；失败位置留在完整tree字段，而非截断隐藏。
## 6. 比较与证据
保持joint_gated、joint_ungated、static_gated、factorized_gated四臂及四轮。所有臂共享A；static仍是原神经策略参数控制，公开合法性守卫一律适用；factorized仍只改变原提案代理终端。
训练选择仅8train；8eval在全部提案之后用于严格CE、逐模态μ、4个oracle和pairwise诊断，不回流选择。新初始四law的interval_input SHA必须相同。
新增evaluation_content_before/after明确used_for_selection=false。执行成功不要求正科学结果，所有global/population/deployment负断言保留。
128代表payload按最高真实count／源顺序选择，不按quality选择。17024 payload实际生成decode，但未全保存原bytes；tree保存SHA/feedback/分数，不能称外部已独立重评分全部counterfactual bytes。
## 7. 固定工作与资源
仍16提案、17完整checkpoint共56244364B、224完整tree、17024head/byte decode、2016policy、16352规范leaf score、28strict batch、4oracle、128代表媒体，无新encoder forward或trajectory RNG。
新增28 content摘要、16 content门、65408逐模态Fraction求和。UTF8最多4256×63=268128行访问，每行最多257有限分数检查与257 argmax key，分别最多68908896；原24-byte最长目标给最多6435072text DP cells。
上述有限计数不证明原480 CPU秒或1GiB必够。保持正常H600s／1GiB／CPU100／nice15；原START+576共享子窗、CPU480/481、清理2秒、完整FSIZE4MiB及原继承资源处理不变。
原output_schedule函数逐字不变：485 child文件；加stdout/stderr/child_phase、parent_receipt、根manifest共490。全部per-file cap和总96MiB不变，原failure inventory最多514。
485 cap和100104332B＋512KiB parent reserve=100628620B，距96MiB仅34676B；本版不加文件、不提高cap，不把未知实际输出量填成已满足。任一新JSON超原单件门或总门即失败保前缀。
两源helper/runtimelock/bank及九origin原件仍外置，沿原准入全字/后核；producer旧codec7f2身份不改为新训练codec。新生成source不是新的encoder产物。
## 8. 正常staging与验收
新TASK必须空，仅十个预物化source/plan文件。使用ROOT已审纯数据materializer的普通写入与全字核，不在TASK内逐件native CAS binary_write遗留.hepta-lock旁侧文件；不删除旧锁或放宽原namespace。
本包STAGING_FILES提供精确十原字与身份，SOURCE_CLOSURE提供九source，RUN仅两字段（schema/task_root）相对旧真实RUN变化；所有实际bank/runtime/origins沿已验原值。
PROCESS只有一次正常新key，worker/父源码与RUN外部SHA固定；无本agent H派发。需要ROOT完整审阅及peer，真实结果/成本/接受数保持null。
收件检查按新schema读取全部485及父5件；逐轮同时核CE和content、保所有hold、明确ungated，按新实际manifest固定独立数据导出器。旧490导出器不得无声明套新root/schema。
