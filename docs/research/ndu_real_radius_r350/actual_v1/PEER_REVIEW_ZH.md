# R350 Colab 实际：独立保存数据审计

## 结论与范围

最终保存数据审计 **14,653 / 14,653 PASS**。未发现需要把本次 R350 实际判为未完成、改变菜单、改写原结果或重新运行科学入口的证据。

原作业完整保留两 seed × 两方向 × 四半径的 16 个提案、每提案四个公开 context 的 64 个区间网络／保存控制评价，以及 32 个 context 和 16 个 split 的有符号比较。独立有理接合得到：

- 32 / 32 个 context 的完整控制最优值差区间下端严格大于零。
- 16 / 16 个 split 等权差区间下端严格大于零。
- 新菜单没有负差、精确同值或未决项。这是完整集合重新分类的结果，不是过滤负例后的结论。
- 64 个完整 20 维支持 gap 的所有上端均不超过约 9.8534362703372630113e−9。
- 本次没有 adoption、新优化器、根搜索、Torch 前反向、训练或抽样。

“高于”指固定解析 NDU 任务、完整 law、固定费用／时钟／目标、同 seed 初态、同精确实数半径下，joint 点的完整控制最优值高于 omitted_denominator 点。它不证明自然生成质量、部署 binary64 输出、任意半径／seed 或神经参数全局最优，也不改写此前四步训练中 joint 的最终 eval 低于遗漏分母对照的实际负排序。

本审计未重算网络、exp/log/tanh、质量曲线、P160 评价器或任何根；没有 import 候选、H、native、F/B、FD、PRNG、旧科学重放或普通 Git ref 写入。只用标准库对已有字节、JSON 整数、binary64 words 和保存端点作有界身份／Fraction 核对。

## 1. 原件与冻结接合

| 对象 | 完整身份 |
|---|---|
| 正常请求 | ndu-real-radius-r350-282018-v1 |
| 实际 Colab job | 5a975511-210b-44c7-b3bf-f7e0ce9da6a0 |
| SOURCE_ONLY owner | Git blob 20a76f24b8f3f6c3c31488d62ed16727ff215017；598394 B；SHA256 8b3c18f1dbf35bdea2d0519a2b20b9b10a6755e86ea77b7291540d228e1b11c5 |
| 科学父包 | Git blob f3781414f900c683e45c37f4552b8e8d5af18237；254741 B；SHA256 d5f7734e36bea7effa585f9339691a53cb4ac7d642ad37bc7d3a8b62d941a969 |
| 旧保存输入 | R350_SAVED_INPUTS.original.tar.gz；3499785 B；SHA256 e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb |
| 新完整实际 | R350_EVIDENCE.original.tar.gz；921536 B；SHA256 9fa3eefd5cf7ad8e6f0b5cf6fca3298eb692c54a24e878e964253dd250d6ec41 |
| RESULT | 317352 B；SHA256 bc4087c96dedc57858a6ed6a879572c3f6e222202e9a75f843f3df53fd440810 |
| stdout | 5131 B；SHA256 eebfd55e1ffa8910a5ac6e448ae89a34c04e79a7ffb67ec00e2184b1b0bc2909 |
| stderr | 0 B；SHA256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| 九原件运输容器 | TRANSPORT_COMPLETE.json；1427620 B；SHA256 ae297d1617e8f0a9189201549c6fd4575973859d47ecdada9269b1c1def02da6 |
| 先前完整源审 peer | Git blob 930aa2d8ec43bfa8be154ec77b13ced30f82d8e3；1661263 B；SHA256 98a90b4b0d347409a383fe673e171fdff3d3fff1310662689091b6112c446250 |

TRANSPORT_COMPLETE 的九份完整嵌入原件均与独立本地文件逐字匹配：两 attestation、完整 stdout/stderr、plan/execution/collection、运输历史、新归档。完整旧保存输入和 owner 原包也随本 peer 交付。没有把外部未回收运行时 ELF、媒体或其他任务数据写成已回收。

新归档完整 gzip CRC／EOF、常规成员类型、唯一安全名字和所有 index pins 均核过：

- 130 成员，原内容共 4,381,067 B；完整 tar 流 4,485,120 B。
- ARCHIVE_INDEX 自身 79,332 B，列其余 129 件、4,301,735 B，自身不自哈希。
- 24 managed 件：18 运行模块、两个冻结 JSON、SOURCE_FREEZE 自身、私有 source payload、launcher、BOOTSTRAP。
- 105 output 件，共 3,923,093 B：index、MENU、ROOT_AUDIT、16 radial、16 ray、64 case、两 comparison、两 block、COMPARISONS、RESULT。

SOURCE_FREEZE 内恰为 20 件：18 Python 加 PROTOCOL／预期 input index；部署加 freeze 自身为 21。private payload、launcher、BOOTSTRAP 另列，最后 managed24。18 运行源逐一接回原 owner；10 科学核逐字继承其父包。AST 是辅助结构检查；全文语义复用上述已封 owner peer，并重点重读本次 binding、root、完整支持函数和费用链，不以 AST 代替全文阅读。

旧输入有 164 件：163 数据 20,943,307 B 加 index，共 20,968,207 B；旧 tar 流 21,094,400 B。新预期 index、output index、旧包 index 三者原字相等。164 成员 bytes/SHA、实验保存的 before/after 清单、两次 archive read 的 metadata/whole pin 均核对。审计开始和结束的本地输入身份也完全相同。

## 2. 真实等半径证书

每个旧提案含初态和候选的完整 80 个 binary64 words。审计用整数解码这些 words，逐坐标核

d_i = theta_saved,i − theta0,i，

与原 actual_delta_exact、construction delta、每一步 norm_squared_prefix 一致。16 × 80 坐标全部接合，640 B 参数原文件亦与全部 little-endian words 和两个原 pin 一致。

R 是原 common_nominal_radius_word 的精确 dyadic 正数，N = Σd_i² > 0。该提案的唯一实数点为

theta_star = theta0 + R d / sqrt(N)。

独立核保存 scale_squared = R²/N；保存 l,u 满足 0≤l≤u、l²≤R²/N≤u²、u−l≤2^−160。审计只验证平方有理不等式，没有调用 sqrt/isqrt 或重构尺度。每个参数 box 向外包围 theta0,i+d_i[l,u]，且端点舍入各不足一个 P160 格点。

故该点有严格实数恒等式 Σ(theta_star−theta0)²=R²。同 seed／同半径的两 arm 共享相同初始 words、R、comparison binding；四 context 消费同一个 parameter binding。每 seed 四 R 等于原 r0 的 1、1/2、1/4、1/8。

必须保留：

1. box 包含该点，不意味着 box 内所有点等半径。
2. d 取每个旧提案的精确端点差，不是 F64 subtraction words，也不自动是精确梯度。不同半径提案的舍入可使 d 不严格共线。本实验不证明四提案是完全同一条精确射线。

construction、comparison、parameter-box、encoder 的内容哈希从完整保存字段重建；64 case 与 ray consume 顺序一致，没有混接别的参数点。

## 3. 网络、公共输入、law 和费用

原网络的实数扩展为完整 3→6 tanh trunk 加双四维 sigmoid head，共 80 参数。每 case 保存14 node、66 affine乘项、14 bias、6 tanh、8 sigmoid。本审计核其形状、顺序、范围、端口、参数及输入哈希、消费链，未再算 NN 值。

唯一输入为三个 public_observation words，id/split/未来 realized event 不进入网络。四 context 的 targets、整数事件权重、费用、时钟和风险系数逐项接回 PUBLIC_INPUT。这是已观察合成公开任务，eval 不称新 holdout。

z=sigmoid/2；alpha=(c+2c sigmoid)/(3/2)，其中 c=3602879701896397/2^54，是冻结 binary64 0.2 的精确 dyadic，未改成十进制 1/5。保存区间全满足 0≤z≤L−1、alpha>0、alpha L≤5/8、L=3/2，所有可行 late 状态仍在 [0,L]。

八个正整数事件权重除以 **20**，没有混用其他 full20 HIA 实验的 /16。保存 probability 都包含精确 w/20；严格正风险边际通过其保存端点的平方不等式核对。风险使用完整八事件。

费用位置按原源：

- late j RHS = quality(z+x+y_j) − price·y_j；
- outer RHS = 完整 law 的均值／风险项 − price·x；
- z 不扣剩余控制预算；
- initialization 明示在本 normalized remaining-budget 模型之外。

因此可核控制费各进入一次，不能把这里的 price 当已覆盖真实 encoder／生成／部署／云分配总成本；物理运行时和效用费用不是同一单位。

同 forward 的 alpha 偏导保留归一化分母项：

∂alpha C(s)=s C'(s)/alpha−L exp(−alpha L) C(s)/(1−exp(−alpha L))。

这项及 late/outer implicit slope 链在 frozen source 原字存在；gx=gz−price/H'(V) 的保存区间接合逐坐标通过。本审计不额外跑 alpha FD。

## 4. Root 证书与完整 20 维支持函数

每个 q 是旧保存可行控制，五行四列；精确可行域

Q={x≥0,y_j≥0,Σx+Σy_j≤1，j=1..4}。

控制以原 binary64 words 的精确有理数解释，所有非负性／四 slack 都核过，没有 tolerance 放宽；q 没有重新优化。

H(v)=a v+b logcosh(v)，a=1+Δρ、b=Δλ、c=a−b>0。原科学源已经计算 residual interval；本审计仅核五个旧 center words，以及保存 radius 包含 max(|residual端点|)/c、root 恰等于 [center−radius_upper,min(0,center+radius_upper)]、slope 在 [c,a]、outer root 等于 value。320 根记录全过。

风险 scale 的平方包含 1+variance/Δ；旧参考梯度差的范数也核平方包围。没有重新评价 logcosh、residual、导数或根。该项是独立证书代数接合，不冒充重新生成全部非线性 enclosure。

完整梯度 g=(gx,gy1..gy4) 的支持函数是

h_Q(g)=max(max_i gx_i,Σ_j max(0,max_i gyj_i))。

审计从保存20个梯度区间与精确 q 独立计算该支持 box 和 g·q box，核保存 Γ 包围 max(0,h_Q(g)−g·q)。未使用 reduced gradient、late-only proxy 或局部 KKT residual，也未省公共 x 的预算耦合。

固定 theta/law/profile 的全局凹性给

V*(theta)∈[V(q)_lower,V(q)_upper+Γ_upper]。

其条件来自 alpha L≤5/8<ln2、targets≥0 下的质量凹性，H inverse 的单调凹性，以及完整风险函数的凹性／全域正边际。逐层组合保持对 q 凹。该上界针对固定 theta 的完整控制优化，不针对 theta 全局凹性。

64 个 optimal_value_interval 恰等于此 lower 和 upper+Γ。最大 Γ 上端约9.8534362703372630113e−9；最小 Γ 下端约1.8843283002477449363e−9。旧参考梯度差字段保留 reference difference 含义，不称新点的纯数值梯度误差证书。

## 5. 全部有符号比较

context 比较为 D_lower=L_joint−U_omitted，D_upper=U_joint−L_omitted；各 U 已包含完整 Γ_upper。每对的两端和分类均以保存整数／Fraction 重建，并与 per-seed、COMPARISONS、RESULT 三层全文接合。另存 feasible-q value 差也核过，但没有替代最优值差。

32 context 最小严格 lower 约 **7.1911260443183602376e−6**，最大 upper 约 **2.3340923090952044084e−4**。精确原分子分母在 DETAILS 和原件；显示小数不参与符号门。

每个 split 固定两个 context 等权，分母从2^160变为2^161。16行完整结果如下：

|Seed|半径幂k|Split|joint−omitted 最优值差区间（近似显示）|
|---:|---:|---|---|
|34101|0|train|[0.00012281619263789122326,0.00012282592309321224794]|
|34101|0|eval|[0.000080840315817142847108,0.000080849769271773800349]|
|34101|1|train|[0.000061551432542861448214,0.000061561894873062715134]|
|34101|1|eval|[0.000040484608000436057908,0.000040494985287953380605]|
|34101|2|train|[0.000030809230520286924142,0.000030820077309065885236]|
|34101|2|eval|[0.000020256266724326557188,0.000020267138011518880305]|
|34101|3|train|[0.000015410858973604367657,0.000015421902624581050591]|
|34101|3|eval|[0.000010129487001883214024,0.000010140613845819144071]|
|34102|0|train|[0.00021622634619665990268,0.00021623667114913432751]|
|34102|0|eval|[0.00022246966643833891713,0.00022247618705253843463]|
|34102|1|train|[0.00010817557624323914780,0.00010818769466506759872]|
|34102|1|eval|[0.00011133561283561824972,0.00011134340371436758409]|
|34102|2|train|[0.000054100185472048417789,0.000054113288570387792032]|
|34102|2|eval|[0.000055691157642767034925,0.000055699430456274678010]|
|34102|3|train|[0.000027053699611122600363,0.000027060908826241349185]|
|34102|3|eval|[0.000027849692752127047272,0.000027858215675516465588]|

k 对应同 seed 原 r0/2^k。未依据结果选择半径、seed 或 split，没有重新训练／标定 evaluator，没有 adoption。旧四步训练负排序、radius V1 tuple/list 首败和旧 eval 已观察的地位都保留。

## 6. 实际菜单、预算和发布

|项目|实际与原帽|
|---|---:|
|radial attempts/returns|16/16|
|interval NN attempts/returns|64/64|
|saved-forward attempts/returns|64/64|
|返回 root enclosures|320|
|context/split 比较|32/16|
|新控制求解/根搜索|0/0|
|Torch F/B/训练/抽样|0/0/0|
|seed34101 Work|1,925,370/2,000,000|
|seed34102 Work|1,880,166/2,000,000|
|总 Work|3,805,536/4,000,000|
|最大保存 integer bits|435/4096|
|最终科学摘要 elapsed|10.106043064000005s|
|input logical read|90,973,691/100,663,296B|
|105 output 内容|3,923,093/33,554,432B|
|最终 gzip archive|921,536/4,194,303B|

Work 是原 interval/series 显式 checkpoint，不是所有机器指令／完整MAC／云计费。每 seed by_kind 独立求和等于总数；两block的完成顺序、calls和66行 ROOT_AUDIT（两seed_open+64case_attempt）均核对。两seed共用单一绝对deadline，没有给第二seed重新计480s，没有失败block替换／retry。

外层正常 child attestation 是CPU600/AS16GiB；launcher随后确实收紧AS为1GiB，CPU550/560s、文件4MiB。不能混成外层一开始就是1GiB。affinity=[0]，cgroup_enforced=false，完整运行时传递文件闭包明确false。实际Python /usr/bin/python3、3.13.18，math为built-in；未借旧ROG Torch运行时冒名。

正常状态序列 PLANNED→REMOTE_TERMINAL→COLLECTED；同一job compute_succeeded=true、provider succeeded、release confirmed，末事件complete_and_resources_reconciled。它支持已收集释放，不把ready当所有权。

RESULT是写自身之前的快照，evidence_snapshot不列RESULT自身；最终stdout接上RESULT bytes/SHA/metadata、完整archive/index、gzip CRC到EOF、逐件roundtrip。科学first_error=null、late_errors=[]，成功和cleanup记录都保留，没有仅凭H0判成功。

## 7. 原失败及 auditor 自身错误均保留

运输历史原字含Root一次状态解释失败：actual_state=COLLECTED、checks_assumed_state=COMPLETE、error=collection incomplete、prior_collection_not_replayed=true、scientific_calls=0。它没有触发科学重派。

旧radius V1 fixed vector shape首败也由原输入保留；不能写成本次新失败。可选原失败字段在其他旧case中缺席时，后继正确保存null。

本独立审计自身有两次未完成运行和一次完整运行，代码、最小diff、全部stdout/stderr、tool receipt、CHECKS、DETAILS、AUDIT_RESULT全部保留：

1. V1：5849项中5848通过；直接索引可选original_failure_retained产生KeyError。另一个false check错误期待持久化BOOTSTRAP与RESULT内BOOTSTRAP全等；原launcher是持久化后向内存列表追加自身descriptor。V2改为精确核self-append及dict.get。
2. V2：14641项中14640通过；错误在resource根层读job_id，实际在identity内。false check则错误要求每条append attempt自带close，真实66条close-trace独立存在cleanup。V3逐项核append sequence/fsync/字节、66个对应close和identity.job_id。
3. V3：完整14653/14653 PASS，审计elapsed3.2167740110016894s；输入前后metadata/SHA和auditor源不变。

这些是审计器的记录结构假设修正，不是给科学数据补值、放宽科学门或改源。另一次只读schema探查使用archive而原stdout字段为artifact的KeyError也记在维护说明。partial不算complete；没有隐藏失败。

## 8. 可复用进展与未闭合对象

这次实际闭合一个具体问题：固定公开解析任务下，完整80维共享encoder的真实等半径点，经区间NN到z/alpha、完整law NDU、20维控制支持上界，可以严格比较joint与遗漏分母方向；不是仅看旧solver点值或不公平步幅。

本作业仍未提供真实自然输出、外部质量／偏好标定、一般条件law学习、全paid compute效用单位、长期训练效率、神经参数全局最优、部署binary64同值或线上adoption。它们不能从14,653 PASS、H0或48个正差推出。

交付保留完整实际原件、旧保存输入、owner原字、所有保存检查及两次auditor未完成前缀。大检查表若在peer JSON中使用确定性gzip，仅为无损储存；每件同时记录解压后的原字bytes/SHA和物理gzip bytes/SHA，完整原始本地JSON仍保留。本审计没有重跑科学来生成任何压缩内容。



