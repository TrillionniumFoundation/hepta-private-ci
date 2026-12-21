# top8 系数族：最终独立源码、数学与执行合同审阅

## 1. 结论与权限边界

结论：在以下精确版本和已读调用闭包内，未发现新的静态阻断项。可以把本审阅作为 ROOT 完成自身准入后唯一执行 producer 的独立参考；这不是运行回执，也不保证新端点可行、资源足够或未来 cold 成功。未来 cold 合同仍有 11 个列明的实际字段未绑定，当前不能直接执行。共同 θF 仍为 null，原 96 个 κ、文本等式、原 θ0 球和 quarter 参照的 H/S 门均没有被新系数几何取代。

作者包：df1a26ab2a302a0722b2c7563af23f4ace2240cd，49 payload，共 913881 B。T 已取得全部原字并独立核 bytes/SHA256/Git；四个新的科学/冷验源均已全文静态阅读，另外核完整差分及原上下游语境。没有执行作者源，没有 Python AST、import、compile，没有 Torch、VJP、LP、codec、H、进程、工作树或 ref 操作。本文作者 T 不是该 top8 包作者；N 的 224 项自查与 T 的独立检查分别记录，不相加冒充实际科学验证。

本轮保持一次有限假设：同一 48 个不交视频 null 列，把系数域从 L1 单位球扩大到最大的 8 个绝对值之和不超过 1。它改变优化子问题，有限 solver 轨迹也可能改变；它没有扩大原 θ0 半径或放宽真实验收。

## 2. 精确阅读对象

| 对象 | 正常不可变 Git blob | 内容行 |
|---|---|---:|
| child solve_anchored_lp.py | b514efcdc2047c500930561bba2615b2ad1da4d9 | 853 |
| norm/matrix/compose | 4bfbafa44a4554bb430ad4c7147e1828bf826837 | 511 |
| parent run_anchored_restoration.py | 36b867586c2614941f0caee894985cfa49bfe7cf | 1848 |
| cold verify_cold_endpoints.py | 64a56e64e59de545866ac020e0a4a07e8085556d | 1258 |
| producer INPUT | 623fd7c432c362a28dd60fb17f60f9668a85ec99 | 全文 |
| producer PROCESS | b793e3083039e0d5d7683f1dcdd91719fece5f93 | 全文 |
| cold INPUT template | 896cf50a188587cc472f008d2b3aa8aa72ae445a | 全文 |
| cold PROCESS | c073fe865fafe66614f9d92f1b08d916b4fb4da3 | 全文 |
| WORK_BUDGET | 8c97fa86f65cee470936d25b7d170049cc16376f | 全文 |
| METHOD / 独立勘误 | f1215c5b1dee2038eb5eb6ecf9241b45f0ac7f37 / e935cf9a9f9dc81522002a826a6dd2bcf6a0662c | 全文 |
| science / cold bootstrap | 1e96368efb4f9720f81501d5d8e3e4d817fe6aca / f60fa4c7f8653e94f7891722879103863c0c8098 | 36 / 39 |
| stager / plan / PROCESS | 8836408e8747b11e73f817a282883312163099bf / 249df59423bd78515d9e4ada90a6d933121139f0 / 63f724dee074b6a209a119abb43d021db10dd2f5 | 全文 |

四对完整差分分别是 child 36、norm 7、parent 9、cold 5 hunks；T 独立前向、反向完整文本重建相等。两个 bootstrap 是 4、3 hunks，stager 是 8 hunks，也独立双向全字核对。新 INPUT 与旧 4a6d0ad7… 的全部 80 个结构差异、RoundContext 与旧 8c48dbe4… 的全部 11 个差异都与声明逐字段相等；旧预算、选择、bank、三个 checkpoint 角色、原 bundle、原训练/评估集合等 15 个指定字段不变。

20 个 producer 源共 544042 B，其中 17 个原字复用；cold 12 源共 308586 B，其中 11 个 actual helper 与 producer 原字相同。复用源在本轮做精确身份与调用边界检查，不宣称本轮重新全文审阅所有历史 helper。新 four-source 全文、完整变更语义与历史已读语境，是本次结论的范围。

## 3. 系数域和原球保证

定义 T8(c) 为 48 个 |c_j| 中最大的 8 个之和，K8={c:T8(c)≤1}。令 s 为第 8 大的绝对值，v_j=sign(c_j) min(|c_j|,s)，u=c-v，则

    ||u||1 + 8 ||v||∞ = T8(c).

反向由 T8 的三角不等式，以及 T8(u)≤||u||1、T8(v)≤8||v||∞ 成立。因此 K8 正好是 L1 单位球和半径 1/8 的 L∞ 球的凸包，不只是一个未经检查的近似集合。其支持函数是

    h8(a) = max(||a||∞, ||a||1/8).

旧 L1 球完整包含在新域中；该扩充不会使旧真实 checkpoint 或目标门自动变好。

48 列的支持不交，且每列真实 represented F64 范数不超过 ρ 时，有
||Bu||2≤ρ||u||1、||Bv||2≤ρ√48||v||∞≤8ρ||v||∞，所以 ||Bc||2≤ρ。也可从两个生成集合都在系数 L2 单位球内得出 ||c||2≤1。这里 √48≤8 是足够的二进制上界；ceil(√48)=7，METHOD 原措辞错误已由独立勘误明确纠正，数值 8 本身不需改变。

这些是 represented 稀疏列的实数几何。norm 422–458 仍另外精确重读 48 个实际 F64 系数、T8、48 个系数平方及 816 个实际方向词平方，限制实际 D 的范数不超过 ρ+2^-40。parent 随后还对最终 F32 checkpoint 作原 θ0 的精确总距离、盒和保护词检查。不能把理想列的几何推导替代这些机器端点门。

child 354–378 独立检查半径分子为真正 int 且在 1..127，用内部 F(n,1024) 正规化，核 48×17 支持的原索引、不交性和实际列范数。先前把内部 120/1024 交给外部 canonical-pair parser 的接口缺口没有复活；严格外部规范有理数验证保持原字。n=120 是既有原件的事实，本轮仍须按原半径规则实际重算，不能把它硬填作成功。

## 4. 244×98 LP、缩放和完整原行

child 280–386 从新保存的 2304 个 A 词和完整 96 行重建模型。每行的 law/context/modality、κ、anchor quality、signed d=κ−Q(full93) 和最小向上 F64 dbar 都核对。text 行仍保留且须 q0=κ=1；A=0、正 d 的不可满足行不会被筛掉。

对 c∈K8、t≥0，若 dbar≤−h8(A_i)，则 A_i c+t≥dbar 对整个系数域恒真。源码 325–333 采用新的 h8 精确重算这一筛零条件，并核 parent 保存的标记；不沿用旧 L1 的 infinity-only 筛零判断。只在数值系统中替换冗余槽，原 96 个科学坐标、d/dbar 和后验原单位残差全部保留。

变量顺序是 c[48]、r[48]、s、τ，共 98 维；244 行顺序完整固定：

1. 96 个质量行；
2. 48 个 r_j≥0；
3. 96 个 r_j+s≥±c_j；
4. 一个 s≥0；
5. 一个 Σr+8s≤1；
6. τ≥0 和 τ≤τ0 两行。

因此存在辅助 r,s 当且仅当 T8(c)≤1。代码 408–422 的正负号、索引 48+j/96/97 与 Gx≥h，转交 SciPy 时取 −Gx≤−h 一致，未把 signed c 当非负系数。所有 98 个数值 bounds 都是自由，域由完整行显式表达。

γ=ceil_pow2(tbar0)，零映射 1；t=γτ。源码 389–445 对每个 A/γ、dbar/γ 和正 dyadic 行尺度作 exact-float 回验，并显式验证零 c 的完整可行数值锚。244×98=23912 double，矩阵 191296 B；tau 列也纳入所有 small_matrix_value 扫描。Python warning 的保存不是 C++ 未删小项的证明；真正的原模型结论只来自保存 A/d 的精确回读。

一次 HiGHS-ds 保持 4 秒、10000 iterations、单线程、parallel=false、原 1e-10 primal/dual tolerance 与 small_matrix_value=1e-12。它只提出系数，不直接宣布实际质量可行。

## 5. 清理、原单位证书与弱 dual

child 564–614 只取返回向量的前 48 个 signed c。先用精确 T8 算 D=max(1,T8)，再把各 target=c_j/D 的绝对值转换为 F64；若 RNE 超过 target，则一次 nextafter 向零。copysign 保留符号，含零符号；非零下溢单独记录。每词实际绝对值都不超过 target，所以 T8 不增加。随后精确重算 T8≤1、||c||2²≤1，并以第 8 大绝对值为 s、r_j=max(0,|c_j|−s) 回验完整辅助域。L1 仅是诊断，不再错误充当可行门。

清理不保证质量约束仍成立；child 631–650 和 parent 1368–1452 都使用全部原 96 行再次算 4608 个原单位乘项。d 与 dbar 的 t_required、各自 t0 比较和是否为零分开保存。t_required≤t0 只表示弹性模型未比零锚更坏，不能称 κ 可行。

对任意 w≥0、Σw≤1，原弹性问题满足

    t ≥ w·d − h8(Aᵀw),
    L = max(0, w·d − max(||Aᵀw||∞, ||Aᵀw||1/8)).

推导只用 Ac+t1≥d、t≥0 和 K8 的支持函数；不依赖数值 dual optimal。child 651–682 从质量 marginals 构造 max(−y_i,0)/row_divisor，筛零位置置零，再除 max(1,Σraw)。没有遗漏 γ：数值 objective τ 的量纲和恢复原 t 的 γ 抵消。tau upper 与其它辅助行 marginals 没被冒充最优原 dual。对 d 和 dbar 各算合法下界；上界取零锚和实际清理候选的最小原单位 t，候选若超出旧 t0 不会取代零锚。

新的 h8 同时用于筛零和弱下界，旧 infinity-only 公式没有遗留在这两个关键消费者。parent 再验自己的 primal 和域；它不重算 child 的全部弱 dual，cold 更不重证优化器/VJP/Gram。因此只能按这些各自范围引用证书。

## 6. 父链、三个角色及实际门

以下角色始终分开：

- θ0：677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，原总半径 1/8 的中心。
- full93：acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6，proposal、fresh G/X/A、signed d、候选复制与 invariance 的来源。
- quarter：129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38，只提供 ROOT 保留的 H/S filter 参照。
- 历史 d082 功能点仍只是旧 F64 链功能证据，不是本轮 primal 或范数中心。

parent 669–778 从当前 full93 全档案绑定 76 head、9 policy、8 分支和完整 literal cohort，公共组按 73 叶中的真实索引核，不再混成 branch classes。旧 forward 容器没有替代本轮状态/反馈链。fresh 48 个全 16-block F64 VJP、16 个首次私有 view、一次 RREF、48 个所选不交支持、50 次完整 native 读取和全部 2304 新收缩保留；并未把旧 A 复制为本轮矩阵。

parent 1248–1367 只启动一个隔离 SciPy child；收到终态、完整 stdout/stderr、全部原八个 child artifact 和 manifest 后再接受系数。child 的 98/244/23912、新 schema、GEOMETRY 和 complete model 被 parent 实际消费，非仅 INPUT 声明。

parent 1453–1542 先冻结全部三 λ F32 checkpoint：仅 selected 支持中 D 真非零的词写入，其余从 full93 原字复制；包含未选 head3 词、D=0 词与 −0，绝无 add-zero 代替原字 copy。四保护块同时按原 θ0 对照。完整 827123 词的实际 F32 编辑距离独立核，随后才进入真实评估。

parent 1543–1780 对三 λ=1、1/2、1/4 全部实际生成 24 树，保存全部 288 质量位置、不可用位置、全模型/codec 状态及原 96 门。proxy flag、cell/partition/invariance 诊断不短路实际评估或取代原选择。选择仍是原 domain/text/actions/protected/norm 与 quarter 参照 H/S，按 H、S、实际 θ0 编辑距离和固定 λ 顺序排列。可以存在某一点全可行；从未要求三点同时可行，也没有只验胜出点的后门。

## 7. 总预算和出版责任

producer 工作 180 CPU/240 wall，出版 189/250，H255；子进程 12/20 工作、15/25 出版，消耗包含在父总额里，不额外获配。parent whole_cpu_seconds 取 self+已回收子进程与当前完整 cgroup usage 的最大值；不减去 bootstrap 开始前的已用 cgroup CPU。child 同 cgroup/同 CPU5，父在等待期间轮询，异常时 terminate/kill/wait，终态后的 stdout/stderr 仍各核 1 MiB。单 LP 不因错误自动再开。

1 GiB、CPU100%、nice15、固定 CPU5；bootstrap 只把自己新 H unit 的 swap 收紧到 0，读回验证，然后 exec 原 argv。没有再次尝试不可变 RuntimeMaxUSec；合同中的 255/155 是 H 外层时限，不声称 systemd RuntimeMaxSec 已设置。两个 PROCESS 的 args[3] 与各自完整 bootstrap 原字一致，且新 source/INPUT pins 全相符。

新增有理乘项上限 38792 的拆分闭合：
4608 原零锚 + 816 基列平方 + 23912 raw matrix primal + 48 系数平方 + 4608 新候选 primal + 4800 weak-dual 乘项。
48 次 cleanup 除法另列。parent 与 compose 各增加 48 系数平方，compose 另有 816 个 D 平方。原 ExactWork≤200000 产品/除法、136 fixture 平方、GCD/排序/IO/时钟消耗没有被这些计数抹掉。169 scopes/338 boundaries 仍完整；嵌套时钟和进程峰值不作独占分段成本相加。

parent 8 MiB 单报告/512 MiB 总输出、child 1 MiB/4 MiB，basis 报告允许大于 1 MiB。新矩阵文件自身小于 child 单件帽，但 JSON、内存和实际时长仍由原运行门控制，静态大小推理不是未来资源成功承诺。既有 cold ROOT 回执 be30f6a9… 给出 68.280789 CPU、80.68643562076613 wall；它只说明先前实际工作，不能当这轮已经通过。

## 8. 冷验的完整身份与范围

新 cold 第42行单一 PRODUCER_INPUT_PIN 是 38543 B / SHA256 205ed7f914e2e513f615923f4dd7b1e0de3625b92717bb5359990650531960f8。两个不同消费者都已核：

1. 819–824：输入 path/bytes/SHA 和完整读取的 producer INPUT；
2. 877–879：实际 RESULT.input_sha256。

这修正检查吸取了上一 cold 实际失败的教训；不能只核模板或 root。COLD_INPUT、COLD_PROCESS、COLD_SOURCE_CLOSURE 同时绑定 Git623fd7…；parent 四源 GEOMETRY 与 cold 第43/1048–1050 行三份保存对象的 GEOMETRY 一致。20 源和新 cold 全文扫描没有遗留旧 video-null-tail v1/v2/v3 工作根。历史源的无关旧数据路径不被笼统替换。

cold 793–997 绑定真实正常终态、完整 manifest/result 与所有文件；随后 998–1200 对三个实际 checkpoint 重新装载，独立进程生成全部 24 树、76 payload/context，完整 ZIP/CALLS/TREE、assessment、endpoint、invariance 和 decision 原字比较。原 θ0 距离、四保护块、全部未更新词的原字身份和所有 288 质量位置保持。它没有导入 child/norm/proxy，不声称 independently 重算 VJP、A、null 或弱 dual；它执行同一 pinned actual model/codec 算法的干净进程重复。

冷验预算仍 90/140，出版99/150，H155，1GiB；读取≤256MiB/1024 次另列 bank helper 上界。模板当前 execution_binding_complete=false，实际 job/terminal/manifest/result 的10个身份字段都是 null；允许绑定项合计11个。必须从未来真实 producer 正常原件填针，另封 concrete INPUT/PROCESS 后 ROOT 唯一执行，不得直接拿模板跑或复用旧 v2 结果。

## 9. 运输与普通元数据核验

最终49件已独立完整hash；20 producer源544042B、12 cold源308586B与各自 INPUT/closure/源码硬针一致。最终 stage 40件创建1165222B，另21件只读26693549B、145 bank1789527B；计入 plan 全文后453次声明完整读、60486736B，在原1024/128MiB帽内。六个完整新对象加 plan 共七个 transport；34件原对象按原字复制，不把片段当独立source。stage SOURCE/PLAN/PROCESS 的 schema、两处字节总数和实际 stdin 均相符。

cold stage 是未来有限15件清单：11原 helper、new cold、bootstrap、实际 INPUT、真实原 terminal；已知312468B，上界443540B。它还不是一次 stage 回执。

T 的四阶段普通文本核验分别487、31、379、302项，共1199项；没有数值数据科学计算。这些数目只描述所做的字符串/JSON/hash关系检查，不证明运行或科学真值。T 本次一项自写元数据检查初版误把所有 stage 来源都视为 read_only_origin，实际6项是 preuploaded_input；已保留该普通检查失败，按已冻结源码的互斥字段重新检查成功，作者任何源/合同均未改。N 另一个未执行 stager 草稿的 schema/总字节修正也由作者历史原件保留。两者都不是科学运行或科学失败。

## 10. 最终保留边界

本轮没有 unresolved 静态 blocker；METHOD 的 ceil√48 文字问题已由独立勘误闭合。以下都仍是后续真实准入/结果责任：

- ROOT 实际 stage、内核资源和 installed Python/Torch/SciPy 身份；
- 一次真实 fresh48/2304/LP/D/三λ完整 producer；
- 11字段真实绑定后的全三点 cold；
- ROOT 对全部原门与独立原件的最终接收；
- 若原96共同不可行，保持 θF null；不得把 numerical optimal、弹性 t≤t0 或 invariant=true 改叫恢复成功。

旧 parser 失败、focused成功、cold准入失败、cold-v3成功及 UNKNOWN 原记录保持。T 不重新认证旧运行，也不把旧正常结果扩写成 top8 结果。本文与作者冻结包分别发布，不要求循环改写任何已冻源或 INPUT。
