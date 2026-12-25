# 保存 forward 的完整 P*/q+ 路径评价协议 v2

## 1. 研究问题与不可改变的对象

V1（freeze a87ac94c…、仅字节stage实际0，未执行science）原件保持。V2仅补失败隔离和计时快照范围：每批先独立完成并持久化P*；首次q+编译/资格错误后不再尝试q+，在同一绝对截止前继续其余固定P*；根输入/解码/归一/取消/超时错误仍停止。本候选仅对已经观察过的 MNIST 10,000 条测试域输入作事后新采样 profile 评价。固定 seed 7103/8207/9301 的 STEP600，baseline c=0 与既定 edited c=-10/-8/-8，原编辑限 alpha[90,2]、beta[2]。不加载 checkpoint、不运行 forward、不训练、不调 c、不择样、不调用旧 compiler、不采 RNG。原 P、旧 q52、旧99网格 c_accept=0 与缺失记录保持原件；新 q+ 完整不能写成旧 q 缺失已被回填或旧接受规则已通过。

已有 export 的原来源是 commit 1bd6cd40ac4b806d381322673e2866a484a55ec1。原 export H1a2a2813231-d253-124aa 与准备数据 H1a2a26d40e4-d253-1223d 的完整保存 request/start/terminal/read 由旧 exact eval_evidence 校验真实0、双EOF、原身份；本轮不查询或重新执行这些 job。原960文件 export 与4文件 prepared 数据在新运行首末完整哈希；939个 batch NPZ 各解码一次，targets NPZ 解码一次，模型输入 NPZ只哈希不解码。

## 2. 可执行来源闭包

SOURCE_FREEZE 固定11件文件：5个新 Python、本文、INPUT_BINDINGS 和4个原字节 reference；目录只能另含 SOURCE_FREEZE。references/positive_midpoint.py 为4051B、SHA5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8，已独立资格315 cases/4548 checks/4863 records及真实H0闭合。消费固定资格 freeze、RESULT、根派生实际退出回执，不把派生回执冒充原H输出。

references/score_math.py 为旧a278cc06完整字节，仅调用 terminal_quality、metrics、leaf_mass及常量；不调用其中 node/masses/below 等旧量化或旧律重评入口。references/eval_evidence.py 为旧4b998a49，references/local_io.py 为已审653dd75e，只复用IO/身份/成本工具。profile_tables.py 沿用旧 cd7843c9 的完整配对和严格F64符号，新增标签及 qplus_profile_complete 全局门。首次q+失败后，所有q+组/配对均值均为None；已算出的q+单行与available计数仍留存，不拿交集重新定义总体。

固定 CPython3.14.4 与 NumPy2.3.5，检查解释器、NumPy入口、fractions入口的首末 bytes/SHA；不声称这三入口就是整个stdlib/native/发行包闭包。-I -B、optimize=0、__debug__、little-endian；保留 venv 的 site（不加 -S），fresh pycache_prefix，结束缓存仍为空。源及实际publication回执在科学模块导入前核对，真实H终态另收。

## 3. 九个保存节点族及完整320叶

每个 seed×input 有21个physical核（p0一个10槽、pt/pit各10个10槽）和两臂各120个actor核（a0为10×3、at为100×3、ai为10×3），共261核/930槽。共30,000 seed×input、7,830,000逻辑核、27,900,000槽。完整成功时，所有核包括零概率历史下的核均处理，不按有利/可达子集删行。P*从原F64独立归一，不调用新compiler；q+首次失败后，后续q+明确标未尝试，不能把-1哨兵说成成功counts。

对每个原F64整向量，以精确二进制 ratio 得到 w/sum(w)，定义新 P*。它与原已保存 F64 P 不作逐位或数学等价声明。q+ 是该原整向量经 qualified reserve-one compiler 得到 count/Q，Q=2^52。每个访问节点有独立新cell；缓存仅复用编译表，不复用随机cell，不构成LHS或selected-only law。这里是逐节点抽cell，不是对320个终端质量另作浮点平面CDF；后者不在本profile资格范围。

| 叶族 | 叶数 | 真实条件因子 | q+在共同 Q^4 分母下的补因子 | 最终文本/图像 |
|---|---:|---|---|---|
| S(i) | 10 | p0[i] a0[i,S] | Q^2 | i / image0 |
| T(i,j) | 100 | p0[i] a0[i,T] pt[i,j] at[i,j,S] | 1 | j / image0 |
| TI(i,j) | 100 | p0[i] a0[i,T] pt[i,j] at[i,j,I] | 1 | j / image_ti[j] |
| I(i) | 10 | p0[i] a0[i,I] ai[i,S] | Q | i / image_i[i] |
| IT(i,j) | 100 | p0[i] a0[i,I] ai[i,T] pit[i,j] | 1 | j / image_i[i] |

at 的T槽、ai 的I槽必须原为零，新counts也为零。TI图像省略旧i的语义由已冻结export压缩门给出；at概率仍按完整(i,j)保留。相同公开前缀始终引用同一节点对象；不会拼接不同上下文的叶概率。每臂、每input独立建立全部320叶；q+整数分子求和必须恰等Q^4，正支持与P*逐叶相同。P*总质量用独立条件因子式 exact Fraction 核为1，不通过累加巨大扁平分母偷换节点。旧纯向量叶公式只作F64索引交叉核对（固定2e-13），不调用旧compiler。

## 4. 支配界和浮点评分边界

每核有K正槽，qualified构造给出 q_j≥alpha p*_j，其中K=1时alpha=1，否则alpha=max(1,Q-K)/Q。所有0槽保持0。新程序对每个缓存未命中的原向量独立做4个复合检查：Fraction归一、整数总量/支持、支配/精确dyadic质量/F64累计正宽、schema/Q/槽数。命中依赖相同原F64所有字节及Q；即使+0/-0数值相同也不擅共用。

沿叶乘支配因子，a=min_positive_leaf product(alpha)，则 q_path≥a P*_path，TV(P*,q+)≤1-a。最长链10+3+10+2=25（续actor已核非法槽为0），故≤25/Q；若不使用此合法槽条件只能取26/Q。K=1或K=Q的组件一般边界沿用已通过315资格；本保存10/3槽、Q=2^52不宣称重新出现K=Q。程序保存逐臂input的精确a及TV上界，不声称测出完整路径实际TV。

理想 G∈[0,1]，C在6080至14496，R=G-5e-6 C的范围≤6513/6250。相同固定叶R、gamma=5时，TV耦合和指数矩下界给 |CE5(q+)-CE5(P*)|≤(728/5) TV，因为5 range<6且e^6<729。程序另核实际F64叶R当作精确常数表的跨度满足5 span<6；该界只比较同一叶表上理想exp/log CE，不是原F64 P的误差界，不是库exp/log或原模型质量误差界。

每叶精确P*及q+质量转F64，记录两法最大精确转换误差、320倍最大值的L1上界、fsum质量残差、与旧向量索引公式差异。正P*极小叶若转F64为0单列次数；不把该数值下溢说成精确P*丢支持。q+最小正路径≥Q^-4，可表示为正F64并逐叶核验。最终CE/期望仍含F64质量、乘法、fsum、np.exp、math.log误差；本候选不提供其完整区间认证，也不强迫观察CE差满足只针对理想函数的微小界。

## 5. 评分与配对

G沿用原逐叶联合质量 hit(text=label)×(1-weighted_pixel_MSE)，像素权重1+3 target；相同叶图像和目标供所有臂/律。原纯metrics按每input先算 -log(E exp(-5R))/5，再汇总，不把跨input或跨seed混合后的CE冒充均值。另列G、期望逻辑MAC、E[R]、文本正确率、像素误差。

完整16组/8配对/160类组/80类配对。pooled是每input三个seed指标平均，再作edited-baseline及类别统计。所有F64负、零、正差按严格符号保存，无epsilon择优；没有必须胜出的通过门。原q52 availability另存：7103 edited9904，其余各10000；3批96条仍为旧法缺失，不把93条整批受影响者称逐个失败。P*始终独立于q+形成和评分，每批PSTAR文件在任何该批q+尝试前已写出、fsync并核文件身份。首次q+失败锁存全局首错，停止后续所有q+尝试，不重试，继续固定余批P*。q+总体失败时均值/配对全部不生成；已完成P*和此前q+单行保持，未尝试与已尝试但未完成批评分分别记录。根输入/解码/归一或时限失败停止全部，已有PSTAR文件仍有效；不能使用交集制造完整配对。

## 6. 缓存、工作账和成本范围

两类缓存都严格在一个seed×input内创建销毁：P*独立归一key=完整原binary64向量bytes，q+编译key=(Q,同一完整bytes)。不假定baseline/edited、不同i/j或不同输入相同，也不让P*依赖q+缓存或编译成功。全部7.83M逻辑请求仍有counts、cache_hit和cache_index；真实miss、hit、compiler尝试/返回和3项组件工作计数留存，miss≤logical，返回成功前不能计为完成。compile_only窗口仅包原函数调用，不含准备、独立Fraction核查或索引。

两律完整成功时固定工作量：939+1次NPZ解码、7,830,000独立P*节点访问、7,830,000逻辑q+核、19,200,000独立P*叶、19,200,000 q+/P*支持路径对、120,000臂input律、120,000浮点布局比较、120,000指标行、939完整q+批、60,000路径审计行、9,600,000共享叶质量值。另核30,000已完成P*输入、939已持久化P*批/60,000 P*指标行、30,000 q+尝试输入及7,830,000已完成q+节点。若首个q+错误出现，P*工作门仍须完整，q+实际完成量原样低于成功计划、总profile失败，不因这种不足重试或丢弃P*。compiler三类槽计数相等且≤27,900,000；命中率不预填，不用旧19,200个三槽核的时间线性宣称本次性能。

wall/CPU分别记录源bootstrap、首末全hash、原件读/解码、compile_only、新核检查、精确路径、布局比对、质量、F64评分、统计、压缩写出、close/fsync、最终manifest。整体elapsed覆盖这些窗口，不能再和分项相加；outside_closed_phase_windows包含循环/JSON组织等开销。计时到最终seal的完整账在stdout；RESULT的 cost_at_result_snapshot 是seal阶段内部、IDENTITIES及可能FIRST_FAILURE写后取得的即时快照，含已发生的部分seal elapsed，不含其后RESULT/manifest完成开销。不能称为严格seal开始前或完整seal账。H真实总服务时间、队列、传输另列，不塞入MAC或擅改5e-6费用系数。

## 7. 完整输出与预先容量账

每seed313个自然批分卷，各有先写的PSTAR_<start>.npz和随后BATCH_<start>.npz，共939对文件。PSTAR保存id、两臂P*指标/valid、原q可用性；BATCH保存9族完整新counts槽、9族cache_hit/cache_index、id、compiled_input、qplus_attempted_input、原q可用性及新2×2×n×6指标/valid。compiler每个已完成逻辑节点立即写入批缓冲，首错前的部分counts不会因函数未返回而丢失。counts用8字节int64，完整值0..Q；-1仅为partial未完成行哨兵。27.9M counts为223,200,000B原数组；含cache/ID/flags/新指标全部BATCH原数组合计252,930,000B（n=32时269,792B；末16为134,896B）。939份PSTAR原数组另3,240,000B（n=32时3,456B）；全PER_INPUT含q+尝试mask另6,130,000B。三者共262,300,000B，counts仍为223,200,000B。以上不含NPY/ZIP头、压缩效果、JSON或audit；不能以压缩预计值冒充真实文件容量。

PATH_AUDIT.jsonl.gz完整60,000行，含seed/臂/c/input/旧mask、缓存数、精确总质量/支配与CE界、F64转换误差/下溢、两法6指标；其变量长度和实际文件SHA/size均由manifest记录。为节约重复保存，19.2M叶的巨大整数分子不另存矩阵：原固定概率、所有新nodecounts、共同Q^4和确定叶索引足以逐叶精确恢复，不能称已输出完整leaf-numerator文件。

还保留START/IDENTITIES/RESULT/SCORE_RESULT、四组完整表、PER_INPUT及MANIFEST；失败时尽可能FIRST_FAILURE与partial batch，原始H双流始终由调用者收取。QPLUS_FIRST_FAILURE单独保存原首错及具体seed/input/node。q+首次失败后P*仍继续，SCORE_RESULT可明确Pstar_complete=true而qplus_complete=false、complete=false，实际总退出1。根错误中止时，全局PER_INPUT只确认此前已返回的批；刚已持久化的PSTAR文件可能比全局mask更完整，必须保留并按文件证据说明，不能抹去或冒称全局已纳入。partial新counts和未尝试哨兵都留原批文件。

全部原件留ROG，不把一件>100MiB归档推Git。后续只可作字节后处理，按939批自然分卷、逐成员SHA并保留总清单；不为归档重新跑science。Git可发紧凑说明、精确表、manifest和小分卷索引。禁止为体积删节点、负项、失败或成本。

## 8. 有界执行与失败语义

候选执行范围为H直接拥有唯一Python进程，不创建科学子进程。固定内部1800s合作截止、外部H1920s硬超时、CPU100%、1GiB内存、nice10。输出/cache必须新建、与所有输入不相交，开始可用空间≥1GiB，每input和封存后保留≥64MiB；这不是保证所有异常都可在磁盘耗尽后成功写盘。外部监督器原样保留终态/完整双EOF，unknown只能观察原identity，不自动新key重跑。

闭包/导入前失败可能尚无内层FIRST_FAILURE，外部实际H1/异常流是权威；进入输出后锁存异常与日志失败，close失败也不能passed。read/write/hash/过时源、超时、输入形状或P*归一等根错误停止；q+编译/支持/总质量/评分资格错误锁存总体失败并停止全部后续q+，但继续剩余固定P*。绝不改容差、删输入、重试q+或延长截止。源码freeze与实际Git全文/blob/ref退出回执固定后才执行本请求；当前SOURCE ONLY无数值运行。

## 9. 单次故障注入回归（另行SOURCE ONLY）

validation/check_qplus_failure.py固定一次人工q+ ValueError，调用实际batch协调器939次合成单行批；归一/路径/metrics数学回调显式mock，不读MNIST、不调原compiler、不forward。预声明1case/15checks，检查先持久化P*、仅1次q+尝试、后续938批P*继续、1878份合成NPZ实际回读、原mask和未编译哨兵保持，以及全局失败时不生成任何q+组/配对均值。它只验证失败控制流/持久化，不冒充10,000输入评分或数学资格。固定源freeze/自身SHA/同runtime首末核对；内部60s、外部H90s，仍须真实H0/完整双流。root发布后独立执行，不混入正式评分的work/cost。

## 10. 结论允许范围

通过仅说明固定保存forward足以构造和评价完整新P*/q+ profile，并给出其数学与实际后处理费用记录。它不证明原P/q52/selected-only/LHS等价，不修复旧sampling实现，不给新holdout泛化、梯度无偏、部署接受或全局NDU最优结论。所有baseline/edited负结果完整保留，后继真实生成训练需单列其执行律及资源合同。
