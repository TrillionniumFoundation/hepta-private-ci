# Gaussian dyadic reference 首次固定功能运行规格 v1（审计修订 2）

## 状态与冻结对象

本文件与 runner、fixture 源文件共同冻结；当前交付不包含任何目标模块执行结果。
审计修订 2 仅补充观测器的独立计数和完整性检查；目标算法、37 个 fixture 和精度/预算不变。
唯一首次执行由父代理审阅、发布源版本后另行安排，不在准备阶段导入或调用目标模块。
全部输入、比较精度、断言、拒绝门和执行预算均预先规定，不根据运行结果选择或调整。

目标仓库：TrillionniumFoundation/hepta-private-ci。
目标固定提交：518e1e99783b8d4770d27a8b5b3647bbdd71316d。

| 目标文件 | SHA256 |
|---|---|
| gaussian_dyadic_reference.py | 8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c |
| PFT_GAUSSIAN_DYADIC_REFERENCE_ZH.md | 0cd93e8365944bc6a8e74ca11593de730c6fbfcd2914e6a3b79a4b8a15c25f39 |

执行包包含 run_gaussian_dyadic_reference.py、gaussian_dyadic_first_run_fixtures.py、
本规格及 SOURCE_MANIFEST.json。manifest 固定上述目标文件及两个本次 Python 文件、本规格的真实 SHA256。
目标目录由 --source-dir 指定，必须同时包含两个目标文件；实际字节先校验再编译。
runner、fixture 和目标全部在开始前、worker 内及结束后核对相应源摘要。
--frozen-commit 记录发布方声明的本次完整运行源提交；runner 不把该字符串当作远端提交真实性证明。

## 1. 比较对象与解释

目标返回有理包围区间。精确有理 fixture 检查真实手算值属于返回区间；
Decimal fixture 检查预定的 120 位 Decimal 点值属于返回区间，不加入结果相关容差。
Decimal 点值可能有舍入误差，该一致性检查不替代全域包含证明，也不产生严格 exp 误差区间。

Decimal 上下文固定为 prec=120、ROUND_HALF_EVEN、Emin=-999999、Emax=999999。
指数比较直接调用该上下文的 Decimal.exp；Gaussian 比较使用未平移的精确平方距离，
转入 Decimal 后求 exp，再按质量、系数和分母直接计算。
该路径不复用目标的正 Taylor、倒数、平方或最小距离平移算法。
Decimal 结果以科学记数法字符串保存；比较时将其精确解释为 Fraction。
比较用 Fraction 最高 131072 位，以容纳 exp(-65536) 的极小正点值；
该临时比较对象不传入目标模块，也不伪称目标允许这么大的输入。

本次只使用手写功能 fixture，没有 digits、新模型质量数据、encoder、训练、网络或模型载入。
非 unit 正系数行检查的是实际归一化条件 decoder，不声称保留原 raw FBSDE 控制场。

## 2. 第一阶段：指数及拒绝路径，16 个 case

固定比较参数依次为：

1. 0；
2. 1/2 - 2^-200；
3. 1/2；
4. 1/2 + 2^-200；
5. 1/3；
6. 1；
7. 17/3；
8. 64；
9. 65536。

每个参数使用 120 位 Decimal 对照；0 额外要求精确返回 [1,1]。
没有根据误差大小追加参数或改变精度。

固定拒绝参数为 -1、65537、整数 1、binary64 0.5、布尔 True、
Fraction(1,2^8192)。前三类分别覆盖参数域及非 Fraction，后者覆盖 8193 位分母拒绝。
这六次均要求原 ReferenceRefusal、预定原因子串，且真实消耗 Budget.used=1。
另对参数 1 给定 Budget(limit=5)，要求原 work-limit 拒绝且真实 used=5。
非法输入在执行账本中保留原始类型，浮点以 hex 保存，Fraction 以完整分子/分母保存。

阶段结束时批量持久化账本和状态；不对每个指数调用同步 fsync。

## 3. 第二阶段：场、计数和记录转换，7 个 case

### 3.1 重复中心的有理真值

二维数组形状为 K=2、d=1、V=2：
centers=((0,),(0,))，masses=(1,2)，width=1/2，
B=((3/4,1/4),(1/4,3/4))，查询 x=(1/2,)，标签为 0。

真实 gates=(1/3,2/3)，概率=(5/12,7/12)，标签 posterior=(3/5,2/5)。
检查各区间包含上述真值、向量形状、行质量=(1,1)及 exact_simplex_rows=True。

### 3.2 非 unit 行

保持中心、质量、width 和查询不变，B=((1,1/2),(1/4,1))，标签为 1。
行质量=(3/2,5/4)，真实归一化概率=(3/8,5/8)，posterior=(1/5,4/5)。
检查 exact_simplex_rows=False；不把按 sum(q) 相除的 raw 值当作这里的概率。

### 3.3 固定混合 Gaussian

K=3、d=2、V=3，centers=((0,0),(1,-1/2),(-1/2,1))，
masses=(1,2,1/2)，width=3/4，
B=((1/2,1/4,1/4),(1/4,1/2,1/4),(1/4,1/4,1/2))。
x0=(1/4,-1/2)，标签 2。
所有 gates、归一化类别概率及 posterior 与独立 120 位 Decimal 路径比较。

### 3.4 有理 counts

使用 3.1 的重复中心场，xs=((0,),(1/2,))，labels=(0,1)，raw weights=(2,1)。
真实 raw counts=((6/5,1/7),(4/5,6/7))，总权重为 3；
逐项检查 raw 区间及除以 3 的 mean 区间包含真值。

### 3.5 两分片的同一个全局目标

使用 3.3 的场，xs=(x0,x1)，x1=(-1/4,1/2)，labels=(0,2)，raw weights=(2,1)。
分别调用一次完整两样本 counts、两次单样本 shard counts。
完整 raw 区间的每个端点须等于两分片 raw 端点的精确和。
完整 mean 端点须等于合并 raw 端点除以同一全局 W=3。
同时与各样本 posterior 的 120 位 Decimal 加权统计比较。
不独立归一化局部模型，不声明多机加速或样本来源真实性。

### 3.6 零权重

同一个混合场、两样本和标签，权重改为 (0,0)。
要求 raw 全零、mean=None、status=zero_weight、W=0。
输入校验应有真实正工作量，而 positive_taylor_term 类别不应出现。
这不构成训练下降或有用工作结果。

### 3.7 公共无损转换

调用 to_record 处理 {"q":3/2,"b":Bounds(1/3,2/3)}，
逐项核对分子/分母字符串结构。递归调用也进入 API 账本。
阶段结束再批量持久化账本和状态。

## 4. 第三阶段：字段及统计拒绝，14 个 case

依次固定为：零 mass、负 mass、非 dyadic mass=1/3、257 位 mass、
零 coefficient、不一致的 center 行长、空 basis、空 query、
越界 label、布尔 label，以及混合 Gaussian 行 Budget(limit=50)。
最后一个要求真实 used=50；其拒绝应在内部 exp 调用中发生并向外传播。

另检查负 raw weight、不匹配的样本数组长度及空样本数组。
每个 case 要求原 ReferenceRefusal 和预定原因子串，记录当时真实 Budget。
某些形状拒绝发生在第一次数值 charge 之前，实际 used=0 合法；
不得用零替代已经产生的工作量，也不得把预计次数填成实测次数。
阶段结束持久化，然后保存终态。

## 5. 调用图、成本与完整性

公开数值 API 只指 exp_negative_bounds、reference_row、reference_counts、to_record。
原类构造器、内部有理辅助函数不单独冒充公开 API 调用；
其声明工作量通过实际 Budget 状态记录，不等于所有 Python 指令数。

预先手算的正常完成调用图为：

| API | 尝试 | 返回 | 原异常 |
|---|---:|---:|---:|
| exp_negative_bounds | 41 | 33 | 8 |
| reference_row | 14 | 3 | 11 |
| reference_counts | 8 | 5 | 3 |
| to_record | 5 | 5 | 0 |

共 37 个 case、68 次 API 尝试。嵌套异常会在内外两层各有记录，
因此不能把表中异常总数直接当作独立失败样本数。
本表是原函数调用的冻结预期图；结果文件另保存真实统计，二者必须吻合才通过。
每个 API 的内存计数独立区分 attempts、original_invocations、original_returns、original_raises、
wrapper_returns、wrapper_raises、blocked_before_original、evidence_failures。
original_returns/raises 在原函数完成后立即增加，先于 post-event 的编码和缓冲；
后续证据失败不会抹去已经发生的原完成计数。预期表比较的是原调用计数投影，而不是 wrapper 终态。
输入证据失败会阻止原调用，并同时记录 blocked_before_original 与 evidence_failures；
原函数已完成但终态证据失败时，保留原完成计数并记录 evidence_failures，整个运行不得通过。
检查点核对 attempts=original_invocations+blocked_before_original、
original_invocations=original_returns+original_raises、attempts=wrapper_returns+wrapper_raises，
并核对调用栈清空及 wrapper_returns≤original_returns。任何证据失败都使完整性门失败。
异步中断仍可能发生在两个边界记账指令之间；不能借这些计数推断未知尾部已经完整持久化。

源码字节不改；仅在独立 worker 内安装透明记录 wrapper，实际调用原函数。
每次尝试记录完整输入类型、值、Budget 前状态和父调用 ID；
返回记录完整原返回，异常记录原类型、消息、完整 traceback 及 Budget 后状态。
内部 exp 和 to_record 递归自然经过同一 wrapper。
所有被测数值调用都显式传入 Budget；同一个 Budget 的嵌套消耗不重复加总。

时间以真实计时器记录。API 时长是包含嵌套调用的时长，不能相加当独立总成本。
suite wall/CPU 包含比较 oracle、审计及检查点；整个 child 的 CPU/RSS 另取系统资源统计。
账本编码、批量写入/fsync、状态检查点成本分开记录。
最后一个 STATE 写入后的成本由 worker.stdout 的最终测量行补齐，再由 controller 收入 FINAL。
controller 自身的最后 FINAL 写入不包含在其写入前计时中；不把该范围冒称外部启动端到端总时长。

## 6. 固定执行预算与中断语义

Linux/POSIX 独立 python -I worker；wall timeout=120 秒，CPU soft=60 秒、hard=65 秒，
地址空间上限 512 MiB，单文件上限 16 MiB。
全 suite 的不同 Budget.used 总和至多 2,000,000；
新 Budget 的 limit 是预定上限与尚未消耗全局额度的较小者，未动用额度不算已消耗工作。
单个事件至多 1 MiB、完整账本至多 16 MiB；receipt 预留 128 KiB，启动前要求至少 24 MiB 空间。

事件先完整编码进有界内存缓冲，在三个固定阶段末及退出时写入并 fsync。
不会每个辅助事件各自同步 fsync。
若进程硬中断，上次检查点之后的未持久化 suffix 为 unknown；
账本前缀不能证明后续调用没有发生。正常终态要求完整调用图、完整返回/异常及无审计故障。
普通断言失败会保留该失败并继续剩余固定 case；没有重试、替代 fixture 或调参。
信号中断直接退出，预算拒绝只按预先声明的拒绝 case 验收；
其他预算、存储、完整性问题均不能记为 suite 通过。

## 7. 执行与输出

运行前必须先将本包发布到冻结提交，再把实际完整提交作为 --frozen-commit。
SOURCE_MANIFEST.json 的实际 SHA256 作为 --manifest-sha256。
调用形式为：

python run_gaussian_dyadic_reference.py --source-dir TARGET_DIRECTORY --output-dir NEW_DIRECTORY --manifest-sha256 MANIFEST_SHA256 --frozen-commit FULL_FREEZE_COMMIT

NEW_DIRECTORY 必须不存在，不覆盖旧运行。
输出为 FINAL.json、STATE.json、CALLS.jsonl、worker.stdout、worker.stderr。
FINAL 的 passed_fixed_suite 同时要求 worker 正常返回、37 个 case 全通过、
原调用投影与预期图吻合、没有 blocked 调用或证据故障、计数配平且源摘要前后一致。
本功能通过不授予 native 执行、跨运营商等值、真实数据来源、生产低成本验证、
PoN 经济计价、训练质量或一般 LLM 能力方面的结论。
