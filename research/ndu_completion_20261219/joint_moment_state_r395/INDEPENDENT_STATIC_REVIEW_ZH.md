# R395 联合矩模块、固定资格与 owner 独立静态审阅

## 结论

对下列固定原文的完整静态审阅，未发现阻止当前固定八 law 菜单进入根代理正常资格流程的确定计算、计数或生命周期缺陷。此结论不是编译、import、资格运行或物理 law 准入；本审阅 0 candidate execution、0 H、0 Rust、0模型/provider、0 refs。尚未形成/提供的 RUN_FREEZE、实际安装根和实际启动 argv 不在本次已验实际范围。

有两项应保留的精确措辞：
1. 256-bit 是输入/算术结果的受检接纳界；Fraction 运算先产生结果再检测，拒绝路径及库内部暂存不保证也只有256 bits。不是全过程 RSS/指令数硬证明。
2. 若字面参考比较失败，qualifier 已保存调用标签和 API journal，但不匹配的 returned 对象有些在写 rows/evaluations 之前就被 assert 拒绝。因此失败前缀可定位调用，不能声称所有错误返回值都已完整序列化。

以上不改变现有固定菜单的计算结论；若需要更强失败样本保留，可另作明确小修订，不悄悄覆盖本次源。根代理仍须冻结完整 source/interpreter/operation/root，唯一启动并完整接合双流、RESULT 与外层终态后，才能称实际 PASS。

## 原文与全文 scope

全部来自 /home/agent/ndu-r395-joint-moment-state；逐件本地 regular-file、完整 bytes/SHA 校验，之后只作文本/身份封存。

| 文件 | 全文行数 | 字节 | SHA256 |
|---|---:|---:|---|
| joint_moment_state.py | 267 | 11423 | 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db |
| qualify_joint_moments.py | 249 | 15017 | e2f7f0ddb8abc173d5bb80e7e9582e79d4a935238d2142e8006a6e01941fdf27 |
| RUN_OWNER.py | 311 | 13316 | 87fc9d50e4cd00981d3c3e41c1bfc97893553b389339ae4df977c1ec8a2299fd |
| RUN_ONCE.py | 232 | 9148 | 2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777 |
| OWNER_ONLY_DIFF.patch | 86 | 4814 | f24c58a9dd37aec63a495c918e1b5fd5ed191a42b2b713a416ea4cbbbcf544df |
| FIXED8_SPEC.md | 32 | 2952 | 3c76ca8c2f89babddd06c4334692c8c1664b75c21a96d0505176dc1f715b7823 |

另完整读 MATH_PEER_CLARIFICATIONS.diff（3000 B / 915f75d4764e9f6eaa78e5aefe691f5b5bc26a3f0fe88b9394119f43db73cc51）及两份 draft identity。四处数学澄清对应既有独审：充分而非最小坐标、拒绝全零count、epsilon_opt的策略价值含义、全部共同菜单/值盒/可达历史的量词。不新增canonical信用。完整数学独审仍见6156a818af37206aace467d9de5cf2adbe29d215。

## 1. 三个数学入口与真实 witness

### 1.1 reduce_atoms（模块152–195）

输入必须 exact tuple、1..64 atoms；dimension是exact int且1..8；Atom类型也精确。count是非bool的exact int，逐个非负并不超过1,000,000，累计也有同上界。next_state即使在零count atom也检查；discount/fee精确Fraction并全部检查支持。这使“零权重携带非法状态/fee而绕过校验”不能成立。总count为零明确拒绝。

令p_i=n_i/N，逐atom按同一索引j累加：
m_j=Σp_i γ_i；
a_j=Σp_i γ_i²；
b_j=Σp_i γ_i c_i；
c0=Σp_i c_i；
d0=Σp_i c_i²。
程序的pg、pc复用与上述式相同，没有把γ与fee拆成独立边缘。one-hot下一状态使不同j的γ1_j乘积为零，因此second只需对角a_j，不应额外添跨状态v_jv_k项。

成功后保存所有原atom的count/index/精确γ、c文本以及total_count、dimension和supplied_atom_count；零count也保留。synthetic_joint_witness=True仅证明这个有限合成分布见证，physical_law_admitted=False仍保留。没有从这些数自动证明真实传感器、同context law、费用时钟、预算、菜单或部署资格。

### 1.2 validate_moments 与 evaluate（127–149、198–219）

validate检查类型、共同长度和1..8维、非负Fraction、sum(m)≤Γ、c0≤C、a_j≤Γm_j、b_j≤Cm_j、d0≤Cc0。这些是必要支持约束的子集，不是完整PSD/概率可实现性判定，代码和SPEC没有把它冒称为充分条件。

evaluate用μ=m·v−c0，q=Σa_jv_j²−2Σb_jv_j+d0，variance=q−μ²；不裁负方差。点处非负不证明全盒PSD。例如自由Moments取m=1/2、a=0，其余零，在v=0会得到非负零方差，但并非真实γ分布；在v=-1则被负方差拒绝。该范围由joint_law_witness_checked=False与入口说明保留，是直接Moments调用的前件，不是reducer产生非法law。

values必须tuple且维数相同，每一精确值在[-4,4]。代码没有计算risk平方根或H逆，更没有激活策略。

### 1.3 difference_bound 的中心化符号（222–267）

两输入需另有合法joint witness，并使用同一有语义的state坐标；代码只验证长度，不能替调用方证明索引的物理对应。用共同Γ=max(ΓL,ΓR)、C=max(CL,CR)，v盒[l,h]给出
L=min(0,Γl)−C，U=max(0,Γh)，D=U−L，z=(L+U)/2，B=max(|l|,|h|)。

源中shifted_cross使用Δb+zΔm，constant_error使用Δd0+2zΔc0，符号正确，因为
E(Y−z)²=Σa_jv_j²−2Σ(b_j+z m_j)v_j+d0+2z c0+z²。
共同z²在law差中消掉。所得
εμ=B||Δm||1+|Δc0|；
ε2=B²||Δa||1+2B||Δb+zΔm||1+|Δd0+2zΔc0|。

若两组确为有效law，其均值都在[L,U]，故|Δvariance|≤ε2+Dεμ。固定δ>0、β≥0的NDU方差项导数绝对值≤β/2，代码risk_function_error=εμ+(β/2)(ε2+Dεμ)成立，且对δ>0一致。此代数差界不需要额外βD≤1；后者是另一个保序/动态收缩条件，不能混用。

返回值不是H逆根误差或策略regret；后两者还需既有数学稿的共同根域、斜率、菜单及全域量词。

## 2. 资源界与错误 journal

Work只接受fresh exact dict，写STARTED；op先检查两个Fraction，再记录当前mode/两个操作数、检查8192计数、递增后执行一次add/sub/mul/div，检查结果后清current_operation。操作失败不会自动重试。ValueError变REFUSED，其他异常FAILED，保留error类型/前512字符；finish才COMPLETE。初始journal不满足要求时在进入with前拒绝，不能保证向不合法caller journal写回。

有限入口的循环全部由tuple长度/维数/atoms约束。逐语句手工计数：成功validate_moments是3d+1次受检运算；reduce_atoms是11n+3d+1，最大729；evaluate是10d+7，最大87；difference_bound是14d+26，最大138。比较、字符串、Fraction构造、I/O和解释器指令未计入checked_operations，SPEC已明确不是完整RSS/指令证明。固定38次正常返回按源结构预期合计1084次受检运算，这仅是纸面预测，尚未读取实际journal。

输入已经在caller构造的Fraction不在入口分配预算内。运算也先得到新Fraction再以number检查结果；正常被接纳的operand/result均≤256bit，但拒绝结果和Python内部乘加/gcd暂存可能更大。不能把SPEC的“每个输入和中间分数最多256bits”解释成任何临时整数都被分配前截断。该实现有有限operand/次数范围和外层AS限制，当前固定菜单无确定资源失控路径。

journal.maximum_fraction_bits会包含被拒绝输入/结果的bit长，资格只汇总COMPLETE journals为maximum_accepted_fraction_bits，二者名称不能互换。R08故意提供超界Fraction，记录超界不是接受该值。

## 3. 固定资格的独立纸面核对

### 3.1 菜单与参考确有辨别力

完整249行已读；没有运行qualify。8个reduction、27个evaluation、3个difference=38正常返回；11个bad_atoms加R09/R10/R14/R15=15拒绝；总进入53。call在调用前附上fresh journal并增加entered，预期拒绝须精确ValueError消息和REFUSED；意外返回或错误类型/消息不同均失败。不是把任意抛错当拒绝成功。

direct_reference按原子直接求p、payoff、μ、q及Σp(y−μ)²，不调用候选的moment/evaluate；又对冻结字面参考。这是不同公式路径、同一Fraction实现的交叉检查，不是独立数值库证明。

纸面逐组核了所有27行：
- J01/J02：m=3/4、a=5/8、c0=1/8、d0=1/32相同；b分别1/16、1/8。v=-1时μ=-7/8相同，q为25/32、29/32，variance为1/64、9/64。v=0与-1/2的源字面也分别正确。
- J03/J04：count拆分后同一二状态各半law；四个continuation的(μ,q,var)为(-1/2,1/2,1/4)两次、(-1,1,0)、(0,0,0)。
- J05/J06：discount支持确实互斥，m=1/2、a=5/16相同；三个点分别(-1/2,5/16,1/16)、(-1/4,5/64,1/64)、零。TV=1仅指这两组有限合成γ分布。
- J07：零count atom不改变law；四点两两为(-1/8,1/32,1/64)和(-5/8,17/32,9/64)，但全部atom仍先验证。
- J08：三点分别(-23/32,157/256,99/1024)、(-5/32,9/256,11/1024)、(-15/32,81/256,99/1024)。对应m/a/b/c0/d0均与四原子一致。

### 3.2 七个解析risk参考与十个差比较

七个指定root均非负且平方恰为1+variance/delta；beta固定1/4。纸面核F字面依序为：
-561/640、-565/640、-73/144、-73/144、
-1483/2048、-1611/10240、-971/2048。
H=2u的root就是相应值/2。J01/J02 root差1/320成立；没有数值求根、logcosh或真实模型运行。

E01的(L,U,εμ,ε2,εvar,εF)=(-5/4,0,0,1/8,1/8,1/64)；
E02=(-1,0,0,0,0,0)；
E03=(-5/4,0,5/8,5/4,65/32,225/256)。
三个源字面与中心化公式吻合。交叉共同continuation数量3+3+4=10；其中只有有共同delta的现存risk行再作精确risk差检查，没有把全部10点冒称已计算平方根。

R09是PSD但违反支持的例子，不是代码执行了一般PSD检查；R10单点负方差拒绝。R01明确拒绝零count中的越界fee；bool count、零总量、支持、atom/dimension/bit/continuation/beta界各有独立既定拒绝消息。

### 3.3 三profile与失配证据范围

P01/P02/P03均δ=1、mH=2；contraction=1/2、1/2、0。相应βBP≤1及(mH−Γ)BV≥C+δR满足，P02后一个等号，P03两项等号。只检查充分代数条件，nonlinear_H_executed=False正确；没有执行非线性根、神经优化或STOP/NoOp策略模拟。

失败前缀限界：reduce的moments字面比较在row追加前；evaluate的observed字面/直接比较在evaluation追加前；difference的bound字面比较也在error_bounds追加前。若这些比较失败，candidate_calls journal和current_case仍能定位已进入/返回的API及运算，但不匹配的result未必在report中。当前SPEC承诺逐API journal可满足；“所有错误返回值原件均保存”则超出源码。强化时应在require前记录actual，再保持同一拒绝/失败与计数，不能把错误吞掉。

## 4. RUN_OWNER 的源码/生命周期闭合

完整311行与86行相对fixed12的diff均已读；未实际重建或执行旧owner。改动集中在两个模块、operation/schema/scope、固定计数和导入计数2；不借旧资格的实际结果。

main要求-I/-S/-B、精确freeze SHA和ROOT。CPU软/硬10/15秒、AS256MiB、FSIZE64MiB、NOFILE64、CORE0；选一个现有affinity CPU、nice至少15，注册TERM/XCPU/ALRM，alarm30。对不可用平台/权限会真实失败，不假装已经设置成功。ROOT的文件名过滤、leaf O_NOFOLLOW、regular-file和dev/inode/mode/nlink/size/mtime/ctime读前后检查提供当前受控目录的身份约束；不是对恶意同UID更换祖先目录的完整防护。

freeze最多24源、每源完整读取上限1MiB；解释器完整pin上限32MiB，freeze64KiB。before、再次读source_used缓冲、finally after都精确比pin。执行从已核缓冲compile，而非再次按路径import候选；模块一次加入sys.modules，按对象身份清除。导入前existing name拒绝。sources_used给出实际用字节，而不是仅启动时快照。标准库闭包没有固定，结果明确standard_library_closure_pinned=False，不能把interpreter单文件pin说成整个运行时闭包。

actual_v1目录create-only、同步该目录及父目录；已有结果目录拒绝，不覆写重跑。START在候选导入前保留。正常入口只加载2模块、调用一次qualify，复核8/53/38/15/27/7/3/3、first_error/current_case、外部调用零字段。静态完整源未含模型/provider/H调用；这些journal字段是声明与固定源码审阅的接合，不是独立系统调用审计。

首个qualification异常保primary；finally清模块并重读所有源/freeze/interpreter，after失败若已有primary则追加secondary，不覆盖原先错误。close_preserving对已有首错保留，把可记录的close异常追加IO_ERRORS。write_json采用O_EXCL/NOFOLLOW、完整short-write循环、fsync/close/parent fsync；不把partial file当完成。

result必须primary/secondary/IO_ERRORS全无、两导入完整、一次qualify完整、report PASS才计算PASS。RESULT限2MiB，最后retention错误或stdout摘要失败不能仅由磁盘内的PASS字样继承成功：必须完整outer exit/streams与result pin接合。JSON是在序列化后检查长度，2MiB是完整保留对象上限，不是该操作的分配前界；实际固定菜单及AS限界另列。finally/保留证据是合作执行路径，不保证SIGKILL、OOM或存储永久故障时仍能写完整结果。

## 5. RUN_ONCE 的启动与终态

完整232行launcher原文已读。先核freeze/root/owner+launcher源码pins，实查执行ROOT所在文件系统256MiB余量；新transport_v1 create-only。固定argv是指定解释器-I-S-B、RUN_OWNER和原freeze SHA，stdin DEVNULL，stdout/stderr为新0600原始文件，start_new_session=True。

launch_attempted与launch_returned独立。正常wait45秒；未确认终态的Python异常/Timeout路径进入finally，poll，必要时对child.pid的process group发SIGKILL，再wait最多5秒。不会换key、重新Popen或把超时当无启动。若Popen未返回child对象，记录attempted而不能声称已定位/已reap历史效果。外部不可捕获终止也不是finally必执行的保证；本受审owner本身不另spawn后代，并有自己的CPU/alarm资源限界，不能把本有限入口的结论泛化到任意daemon树。

在可回收路径，stdout/stderr分别fsync并close，任何错误保首错/次错；终态后read_pin分别完整读并绑定是否terminal_known。transport RESULT保留失败也使最终非零；只有exit0、known terminal、无任何first/secondary/IO errors才成功。readback遇变化/超cap会拒绝，不声称已收完整双流。严格接受仍需root验证owner摘要与完整RESULT，不以一个exit0或磁盘文件存在独立判断。

## 6. 最终准入边界

本次 SOURCE_REVIEW_ACCEPTED_FOR_FIXED_MENU，不是 ACTUAL_PASS。尚需root最终freeze中的完整files映射、实际execution_root、interpreter pin和原字argv与这六原文接合，使用唯一新目录/identity；任何实际失败保留原前缀，不静默改菜单重跑。

没有读/改现网owner、普通ref、Rust checkout或未知H作业。没有新增model/provider/HIA、费用/预算变更、神经权重、经验law准入；本批数学/实施审阅canonical信用=0。

同轮此前Session整文件审计已独立封cc2e861865812c4b7d29e494981d7d555c2ccff7，remaining1882为2edd16b3e12df9af93b91f0718561f809b6ba122；它与本SOURCE_ONLY评审分账。root已更新正式canonical2015/3898、remaining1883，本Session一条仍待接纳，不擅自加全局数。
