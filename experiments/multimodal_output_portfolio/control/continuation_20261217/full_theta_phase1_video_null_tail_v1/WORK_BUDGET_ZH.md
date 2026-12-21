# video-null tail：固定工作与资源合同

本文件定义未来一次新 producer 与单独三点 cold 的有限工作。作者仅编写源码、读不可变原件和计算文本身份；没有 import、AST、模型、VJP、LP、codec、H 或 ref 执行。资源上限是停止条件，不是运行时保证。

## 一、三种原点与固定科学问题

原始总距离中心为 677ddee8…，原半径仍为 1/8，原四保护块共 291920 词，原32κ逐 law 形成96坐标。full93/acac6818…是 cold 证实的被拒绝提议点，既不是 H/S 参照，也不是 θF。全部 fresh graph、原 b=κ−Q、16 private views、G、B 与 A 使用该 full93。ROOT 5bf03036…保留的 quarter/129e5fc1…提供唯一 Hbar、Sbar。原 H/S 公式、三 λ、排序及无合格候选出口都保持。

新 family 不是旧 UNKNOWN 请求的重放，也不借 full93 的较高 H 放宽接受。只有真实全96、域、文本、原始范数及 cold/ROOT 接收可以产生 θF；当前 θF 仍为 null。

## 二、producer 有限工作

|阶段|完整计费菜单|说明|
|---|---:|---|
|新 quality 图|8|同一 full93、76 heads/context，总608；无额外 reference forward|
|初始/flow/policy|8 / 64 / 72|同一共享16块与原 canonical alias；零 encoder 基础模型调用|
|native F64 VJP|48×16 blocks|共39701904个 F64 词，317615232 B；不导出再升精度，不复用旧梯度|
|原始前向容器|8×3647856 B|共29182848 B、1696 segments；承诺核验与完整保存分开|
|首次 video private 输入|16×16 F32|已计费 quality 图的 head58/67 的实际 linear 输入；追加 bias1 得16×17 X|
|精确 RREF|1|最左非零 pivot、最小 free column、单个固定 null 向量；无多方向重试|
|输出 row 评分|12288×2×17|417792个分开 F64 乘项，按固定顺序相加；两行仅 c2/video C 与 legacy|
|选择与排序|固定12288项一次|最大绝对斜率降序、pixel升序；排除活跃 null 坐标无对称 box 余量的 row；只取48|
|稀疏列规范化|48×最多33次17词范数|shift0..32，逐列统一二次幂，实际 represented norm/box 与 residual 都保存；不存在按结果扩菜单|
|全矩阵|48×48×17|2304新收缩、39168 F64乘项；全部48原生文件参与，禁止旧 A|
|native 文件读取|评分2次+收缩48次|50次完整读取、330849200 B，并检查完整词 finite/布局/身份|
|native postimage|另48次|只核完整字节/SHA；合计98次文件读取648464432 B，不称4遍完整数值接收|
|child|一次 HiGHS-ds|同 cgroup，97变量/195行；10,000 pivots与4秒 solver limit保持，整个child另有下述硬预算|
|系数组成|48×17|816个 F64乘项，支持互斥；不需要重读原g|
|实际候选|同一D的3λ|1、1/2、1/4，先冻结全部3份完整 checkpoint，再进入第一个实际树|
|真实树/codec|24树|1824个 head/emit/decode/feedback/quality，192flow，216policy；原菜单不减少|
|质量/评估|288位置|3点×3law×8context×4模态；每点全部域/公开分组/文本/action/范数均报告|
|辅助不变性|3份完整报告|24context、1824payload、1368非video、192首次反馈向量、216state/actor、5256叶质量概率对照位置；不加模型调用|

48文件写入时与 postimage 的 SHA、逐block SHA、模型检查等实际成本还计入整体 CPU/wall。上述乘项计数不是全部浮点加法、分配、哈希、排序或 GCD 的成本估计。

## 三、精确算术边界

core 的 ExactWork 计数器上限为200000次乘法/除法，分子分母最多32768bit；每个点调用 check。T 的纯纸面细化上界44897仅针对 RREF、两次 null residual、48×33 norm 和48 residual 的该显式循环。8 fixtures另136次平方；compose另816次 Fraction 平方不经过 ExactWork。二者仍完整计入母进程时间，不用前一计数器冒充全程序算术总量。

8 fixtures固定为 zero、first_one、last_negative_one、two_halves、seventeen_quarters、alternating、least_subnormal、maximum_finite，每例17词。未执行，不预填通过。有限 norm 菜单耗尽、少于48可选 row、无正剩余半径、非法零除数、nonfinite 或过大有理数均给明确失败前缀；不会增加列或再解一次。全部 target row 得分为零不是隐式成功，也不被另造候选替代：原菜单仍可生成零改善/零方向并按全部实际门报告。

child 精确乘项上限33747：旧参考4608、原数值primal18915、cleanup后primal4608、weakdual4800，加48×17 represented sparse norm816。candidate不存在时按真实分支保留较少计数，不能伪造成功证书。parent另4608次原单位 primal检查。正 row scale、γ换元、small_matrix_value小项名单与 exact signed d/dbar 两证书保持；solver optimal不等于 exact零残差或实际可行。

full93的精确 cold norm决定 n=ceil(1024||θfull−θ0||)，ρ=(127−n)/1024。每列实数 represented范数≤ρ，L1(c)≤1；互斥支持给 ||Bc||²=Σc_j²||B_j||²≤ρ²。实际F64组成另核816词精确平方和。1/1024余量覆盖所声明F64/F32舍入上界，最终仍以整个827123词相对θ0的实际整数平方和验1/8，不能以纸面三角界替代。

Xz=0只属于精确实数仿射层。z64、缩放列和参数写入可舍入，必须保留实际 Xz64 与 XB residual、全部下溢及 F32 端点不变性报告。shift22的纸面足够性需已有≥48合格 row 与ρ≥1/1024等条件，不是新的提前退出或运行保证。

## 四、资源和产物

producer 原预算：work whole-cgroup CPU180秒、wall240秒；publication whole-cgroup CPU189秒、wall250秒；H supervisor255秒。父母/唯一LP child共享实际1GiB、单CPU5、nice15、swap0，同组 usage 一直采样到child终态，不能只看 RUSAGE_SELF。仅bootstrap调自己新H unit的MemorySwapMax；不改旧unit、不设置不受支持的RuntimeMaxUSec。

child work CPU12/wall20、publication15/25、RLIMIT_CPU15/16、AS1GiB；这些包含于母预算，绝不是额外可加预算。每个child产物与最终stdout/stderr均≤1MiB、总child输出≤4MiB，完整正常8件与真实失败前缀分开接收。parent输出每件≤8MiB，总512MiB，8MiB出版保留量。

basis report仅两个完整hex数组就有1019904字符，再加48列与有理残差；因此使用原8MiB报告上限，不能误用1MiB child文件帽。整个科学报告目录、模型原件与外部transport另列，不以一个文件帽混称磁盘总量。任何报告/算术/时间帽耗尽都保留 incomplete，不删内容凑限。

阶段日志169个scope、338个boundary；另origin/publication两次snapshot，共340。它们是含子嵌套的累计观察，进程rusage不代替共cgroup CPU，ru_maxrss不是阶段独占峰值。异常中断可留下未闭scope；不强填正常计数。

## 五、cold独立合同

原三个候选全部重载，24个完整实际树/codec与3份完整assessment、endpoint、selection逐字比较。新增三份 invariance报告也完整重建比较。只将saved sparse basis/组成清单作为数据绑定，重查全部未写参数词与full93原字相等，含所有未选head3词及−0。不重新构造g、RREF、B、A、D、weakdual；该限制在RESULT中明确。

cold保持work90CPU/140wall、publication99/150、H155、1GiB/CPU5/swap0、128MiB输出、8MiB单件、instrumented读取256MiB/1024次。原R3 cold正常报告40ab626…记204586018 B/275读；新包额外读basis/组成与3报告，去掉旧216cell sidecar，不能据旧时长保证新包成功。真实新输入可变字段仅11处，producer正常终态/完整manifest/result到达后ROOT绑定；本模板绝不预填成功。

## 六、文案边界

METHOD中“无候选”意指作者静态阶段没有生成候选、也没有追加搜索；真正执行仍明确生成同D的原3λ。composition的816精确平方在本合同单列，未计入core的ExactWork。first head的完整张量并未在候选阶段重新存全词；只有head SHA对照，不可称完整head字节已双向读取。payload/feedback/state/policy和参数的完整字节比对分别按代码记录。
