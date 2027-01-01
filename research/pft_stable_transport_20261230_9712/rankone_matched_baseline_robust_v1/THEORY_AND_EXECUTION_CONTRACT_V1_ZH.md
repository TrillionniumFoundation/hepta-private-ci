# 同进程父锚点与稳健 target-only rank-one 候选：预执行证明 V1

状态：SOURCE_ONLY。只保存源码、做 AST/字节身份检查和已完成 V5 的 JSON/JSONL 元数据审阅；本包没有执行模型、候选构造、RNE、NPZ 数值解码、资格、云调用或 Git ref 更新。旧 V5 与旧 12-patch 候选均不修改。

## 1. 新实验要回答的问题

V5 已完成 88 次真实前向，但 3 个 teacher 的原生单位 margin 未达到 1，且同软件字典下当前 hidden/未编辑 logits 与历史环境全部逐位不相等。历史保护检查以 outside mismatch 提前退出，不能把它解释成已算出 64 个最大差均超过 1/5000。

新实验同时保留两种可独立证伪的结论：

1. 同一进程、同一模型、同一输入和设备的父输出与新候选输出，是否满足实际 margin、保护和递归门。
2. 新输出与原历史捕获是否仍逐位一致。该门原样保留；matched 通过不能把历史失败改成通过。

新的候选只由 12 个当前父 teacher 锚点、当前父权重与原固定 target 标签构造。64 个已暴露开发前缀不参与构造，既定门控中心/半径也不调整。它是一次新的参数场实验，不是旧候选的重跑、同一全局线性头的定理或新留出测试。

## 2. 一般可检查的存储、hidden 与原生求和误差分解

固定 target y 和竞争行 j。理想权重为 W*，保存后的 F32 权重为 Wbar，锚点 h0 与实际 hidden h 满足 ||h-h0||∞≤epsilon。令每个原生行分数相对精确点积的误差绝对值≤nu_y、nu_j，则

native_gap(y,j)
≥ (W*_y-W*_j)·h0
 − |[(Wbar-W*)_y-(Wbar-W*)_j]·h0|
 − ||Wbar_y-Wbar_j||1 epsilon
 − nu_y − nu_j。

这是加减同一项及三角不等式，既不需要 IID，也不预设误差互相抵消。若有多个竞争者，必须对全部 50303 个 j 成立。V5 已观测的最大缺口不能充当未来 epsilon 或 nu 的上界。若采用 gamma_n 型界，须另行绑定实际算术图、舍入、下溢和 overflow 条件；固定 Torch 版本本身并未完成这项证明。

本实验在配对结果中直接要求父/候选 raw hidden 相等，并逐位检查所有未修改的竞争 logits。若这些检查不成立，实际 matched 科学门失败，不用理论替它开脱。该固定 fixture 的检查不外推未来请求。

## 3. 当前父锚点的 target-only 闭式构造

每个 Cell 只修改当前目标行 t。用当前父的真实 hidden h∈F32^128，父目标行 p，定义

s=||h||²>0，a=p·h，A=Σ_k |p_k h_k|，H=Σ_k |h_k|。

所有这些值以精确有理数计算。M 是本次当前父前向的所有非 t 原生 logits 的最大值，保留完整 50304 logits 和其 SHA；M 不是历史候选值或隐藏的 target 答案。

对 d≥0，理想目标行

w*=p+(d/s)h

给出精确目标分数 a+d，并满足

Σ_k |w*_k h_k|≤A+d。

整个理想矩阵更新为 e_t(d/s)hᵀ，是 rank≤1；只在约束“仅改 target 行且提升精确锚点分数 d”内有最小 Euclidean 范数。本文不声称它是 softmax、多前缀或参数场总体的最优编辑。

预声明 tau=1/64。它是新的构造参数，不是由 V5 失败幅度拟合的经验误差界，原测量门仍为 margin≥1。

### 3.1 条件算术合同

设 u=2^-24，eta_w=2^-150，eta=2^-126，路径舍入深度最多 128，单 dot 误差节点最多 255：

gamma=128u/(1-128u)，beta=255 eta/(1-128u)，
alpha=u+gamma(1+u)=129u/(1-128u)<1。

逐坐标 exact RNE 存储有限时，|wbar_k-w*_k|≤u|w*_k|+eta_w。因此锚点存储误差 sigma≤u(A+d)+eta_w H，且保存后绝对乘积和 Sbar≤(1+u)(A+d)+eta_w H。

条件原生 dot 界为 nu≤gamma Sbar+beta，于是

sigma+nu≤alpha(A+d)+(1+gamma)eta_w H+beta。

该 dot 合同要求单个真实乘积到根的路径≤128、总误差节点≤255、每项一次参与、没有额外重用/截断/不受控的预处理；FMA 只在同一舍入计数上界内允许。输入 hidden 和保存后目标权重不得含非零 subnormal。内部 FTZ/DAZ 必须能表示为已计入节点的绝对误差≤2^-126。必须排除首次 overflow；源码另检查 Sbar+nu<2^127。这些是条件，不是对未知 Torch CPU 内核的已验证事实。所有 native_arithmetic_contract_verified 字段恒为 false。

### 3.2 一次闭式提升，不做试探搜索

定义

d=max(0, [M+1+tau-a+alpha A+(1+gamma)eta_w H+beta]/(1-alpha))。

若分子正，移项即得 a+d−alpha(A+d)−(1+gamma)eta_w H−beta=M+1+tau；若分子非正，d=0 同样满足≥。所以在上述条件合同及所有未改竞争 logits 等于当前父的条件下，保存后目标原生分数足以大于 M+1+tau。

源码随后用保存后 exact score、exact storage error 和 Sbar 再核条件下界；这不是第二次调 d，没有 adaptive retry、搜索或重新舍入。只得到一次候选。任一域/有限性/分数位长/条件界检查失败，保留已生成前缀并终止，不放宽门或重做。

## 4. 精确组装和所保存的证据

robust_rankone.py 接口只收三个父行的 1536 原字节、12 个当前父 hidden/logits、12 个原固定 target、空工作账本和空进度对象。它不收保护标签或保护输出。

- 每个 Cell 的 norm、a/A/H、M及竞争者、d、d/s、理想和保存后分数、精确存储误差、Sbar、条件 nu 和下界均保存为 numerator/denominator 字符串。
- 1536 个目标权重调用原发布 exact_binary32_rne.py；保留每个输入有理数、RNE status/u32 word/value/error。其它 3072 个父权重词原字节复制。
- 结果按 u32 little-endian pack，不先变为 F64 再 cast；随后 NumPy/Torch 组装必须逐字等于冻结 18432 B。原 RNE 文件逐字复用，不重新运行旧资格。
- 全 12 patch 的 base64/完整 bytes/SHA 与逐 Cell 身份均写入 ROBUST_CONSTRUCTION.json，在第一候选 forward 前冻结。
- 若某次 RNE/后续门失败，进度记录已正常返回的 RNE 对象和完成的 Cell，写 ROBUST_CONSTRUCTION.partial.json。进程被杀、磁盘/输出 cap 故障仍可能使留存不完整；receipt 如实标失败，绝不预称持久化成功。

精确 Fraction 主要操作 cap=50000、canonical 分子/分母 bit cap=4096；完整路径的显式加减乘除为 17144（8 个共享操作，12×1428）。605568 F32 输入词解码、1536 RNE、3072 原词复制分别计数。gcd、整数内核操作和模型指令不是这一个算术计数，整个 child 的 wait4 CPU/wall/RSS 包含它们。

## 5. 真实图、门控和同进程反事实

仍加载一次同固定 checkpoint、同 exact 软件字典、CPU F32/eager/单线程的 50304×128 untied 原生 Linear head。读取完整 76-field 父状态后先执行 12 个没有路由 hook 的父 teacher 前向，保存完整 hidden/logits，并再次核父状态。

冻结新候选后安装一次 hook。每个调用事前仅指定 parent 或 candidate 角色：
- parent 角色在真实 head pre-hook 复制父三个行，不做 Cell query；
- candidate 角色从当次真实最后 token hidden 计算原冻结 Q16/12 距离，选父或对应的新 patch；
- 两种角色都继续原完整 head.forward，不替换为三行 matmul；只评估最后 token 输出。body 与 head untied，父角色的 head 切换不会回写输入 embedding。
- candidate 路由没有 prompt 标签、gold 或 target 参数。target 只在先前的构造与后验评估使用。

执行顺序是12父 teacher、构造、12候选 teacher、64即时父→候选保护对、最多12即时父→候选递归对。首次12父 capture与后续候选逐行配对；其它76个父 forward紧邻其候选。所有输入prefix原字节绑定，递归只把候选真实argmax加入下一个prefix；提前EOS即停，不能填满计数假作完成。

完整正面路径176 forwards、2272提交positions（每侧120+438+458+120）。最短四条都首步EOS时160次；负结果仍正常完成但不能通过完整目标门。源中 evaluator 全局152旧门明确换为新176门、八个capture各有stage cap，NPZ/owner/receipt也同时更新；旧88文件不修改。

## 6. 三层结果语义

matched gates 包含12单位margin/对应Cell、所有配对raw hidden相等、全部未修改竞争logits逐位相同、64父route、64完整父logits逐位相同及原1/5000+argmax、4递归目标/EOS及每步单位margin。

历史 gate 保持原约束：teacher/free 的历史 hidden和50301未编辑坐标逐位，保护的完整历史父logits逐位。若递归prefix偏离到没有历史capture，标 unavailable 且历史门失败，不能套错误teacher gold。

数值比较无 outside 提前退出：全部50304 F32词以2^-149整数单位计算最大差、signed range、变化词数、第一argmax和1/5000门；±0数值同但逐位差保留。完整logit差振幅 osc 给 KL(parent||candidate)≤osc²/8（温度1），这是全坐标有限 logits 的严格数学界。另64对 stabilized binary64 full-KL只作测量，不作验收，也不把 near-zero KL 说成全球知识保持。

状态 completed_matched_pass_historical_drift 明确表示历史门仍失败；combined_gates_passed 只在两层都通过时为真。基础设施“正常完成/exit0”不等于所有科学门通过。

## 7. 留存与成本

八个 NPZ 最多176行、35505536 raw payload B；同原保存格式正常总计35509968 B（保守文件 cap合计35511120 B）。新48MiB owned输出目录、12MiB metadata子cap，含完整日志/进度/所有原始捕获；未来运输必须独立采用64MiB artifact合同，不能沿用旧32MiB profile名称。

child CPU450/460s、wall480s、AS8GiB、1CPU/nice≥15；outer CPU500/510s、alarm550s、cleanup5s，整个执行窗口600s。单文件kernel32MiB仍大于最大NPZ。每次Popen只有一次；无handle或late/未知终态按原cleanup合同保留 UNKNOWN、不重派。outer复用原完整wait4/RUSAGE_CHILDREN核对，候选构造和全部setup都在该child成本内；不能把child、science phase、父阶段的包含式CPU再相加。

完整父恢复/final source/input/module/software身份核在finally，七次76-field观察（初始、锚点后、四stage、恢复）独立记录。已知结束且完整inventory/成本/元数据链通过才叫正常收取。模型或tensor长期并发lease、跨运营商、生产部署与未知原生算术图均不由这一次源包宣称解决。

## 8. 当前准入状态

只准备了 source、精确协议、输入身份和有界 outer。Root 尚须全文/独立数值构造审阅、确定新的运输/供应 namespace、64MiB artifact资源合同，然后才可触发一次新实验。原 V5、旧H UNKNOWN、旧cloud请求均不重放。这个 prepared tree 本身没有取得任何新模型或量化数值结果。
