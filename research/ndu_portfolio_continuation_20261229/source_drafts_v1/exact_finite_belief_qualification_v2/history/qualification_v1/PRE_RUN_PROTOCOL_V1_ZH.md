# 精确有限 belief：固定 28 例资格协议 V1

状态：SOURCE_ONLY。作者只写源码、读原文、核字节与 AST；没有导入候选、构造任何案例 Fraction、调用 update、执行整数参考或资格。实际仅在源码、运输、环境与 RUN 末审后由 Runtime 唯一执行。

## 1. 固定任务与既有核心

逐字复用 exact_finite_belief_v1 的三件执行源码；全部原协议、28 例手工计划、冻结器和源身份另作 basis 保留。ROOT 的 23 项源码审阅及六件数学依据亦逐字绑定。源码门不是实际 28/28，也不是真实 encoder 或自然后验已校准。

本任务只验证已声明的精确有限联合核 K[a][x][x′][(s′,o)] 的一次更新。每例只调用一次原 update；不改其 Fraction、归一化、未知先拒或零支持合同。上限仍 N≤8、A≤8、Y≤16、输入概率分子/分母≤64 bits。没有 NDU、critic、模型、native、根、媒体、权重更新或 owner 调用。

## 2. 28 个案例不可变

完整案例描述为原 core_basis/MANUAL_CASE_PLAN_V1.json，次序 P01–P08、R01–R20；不替换、不重试、不因结果改样本。

| 功能或合同结果案例 | 固定核验 |
|---|---|
| P01 | 单隐藏状态、单动作、单观察，q 与 posterior 为 1 |
| P02 | 隐状态确定翻转，prior=(1/3,2/3)，posterior=(2/3,1/3) |
| P03 | 四份复制只算一个联合观察；观察 joint1111 的 posterior=(1/4,3/4)，不计算四份独立似然 |
| P04 | 未观察模式；q=(1,0)，零分支 posterior=None；无新状态 |
| P05 | 实际观察声明内零支持分支；SUPPORT_MISMATCH，绝不补 epsilon/均匀 belief 或推进状态 |
| P06 | 精确小概率 1/2^63；无阈值截断，观察后 posterior=(1,0) |
| P07 | 与 P03 相同；唯一一次调用后替换外部 prior/kernel，修改 context/origins；结果所有字段和原始 bytes 不变 |
| P08 | N8/A8/Y16，prior=1/8，所有核系数=1/128；选末动作/末观察，q=1/16、posterior=1/8 |

20 个拒绝是原计划的未知字段/动作/观察、float prior、bool kernel、负值、两种归一失败、ragged、N9/Y17/A9、重复观察、65-bit、缺失/大写来源、无观察却有来源、bool step、list prior、实际观察无来源。每例都调用一次原 update。预期 BeliefContractError 必须精确到原 code；其他异常或错误 code 停止后续科学。

P07 不再调用 update；外部 mutation 自己也是一份保留原文的 synthetic 来源，不用占位 SHA。returned object 不尝试恶意私有属性修改或 monkeypatch；此案验证正常可变容器隔离。

## 3. 先输入封存，再候选，再独立参考

执行顺序严格为：

1. 计时与源 preflight：核冻结及全部相对源身份。进入隔离 Python，核实际模块 file/spec/package path/code origin，禁止混包或清缓存重试。
2. 按固定描述构造全部 28 份 bounded synthetic 输入。每份 INPUT.json 保留原描述、完整 typed request 和七份 canonical 来源 preimage；每份 SHA 来自实际保留的完整 bytes。来源为人造案例，明确不认证自然数据。
3. 每份输入先 fsync，全部身份再写 INPUT_SEAL.json，update_calls=0；随后才准入 core 模块和第一次 update。
4. 按固定次序每例一次调用。结果保存原 CORE_INPUT.json、CORE_RESULT.json、完整结果字段和实际 work；拒绝保存类型/code/work/可用 request SHA/有界 traceback。CANDIDATE_PARTIAL.jsonl 每条 fsync，持久条数只在成功写入后增加。
5. 全部 28 原始结果与拒绝先逐字复核并封 CANDIDATE_OUTPUT_SEAL.json，之后才开始 8 个独立整数参考和 28 个比较门。
6. 最后核固定计数、前后所有源码、持久 deadline、资源与包含 manifest 自身的输出容量。

完整 typed 输入保留 tuple/list、Fraction/float/bool/int、None 的区别。无效输入并不伪装成可输入 core 的 canonical request。R15/R16/R19/R20 有意破坏来源字段，但保留该例原来源 preimage及变异后的完整输入，不冒称 core 已认证来源。

## 4. 真正独立的参考与完整字段

qb_reference.py 不导入 core、Fraction、NDU 或浮点数值库。对八个功能案例，用 prior 与选定核的整数公共分母分别转为整数权重，以整数乘积/加和取得所有联合质量，再以 gcd 约分 q/posterior。零质量分支不作除法。

这份整数结果必须同时等于手工固定的完整 q/所有 branch posterior，并与候选全部分支相等。不是以原 update 的返回作为 oracle；候选结果先封存，参考后执行。八个参考只覆盖当前冻结合成案例，不是自然联合律估计。

比较还包括：观察键、q、posterior、新可见状态/步号、三种 status、所有五个内容摘要、context/origins、raw result 内容与 dataclass 字段的对应、final encoding 前后 work 之差、未知字段保持 null、未实现范围保持 false。原 source SHA 与输入来源内容 SHA 是不同层次，两者分别核验。

## 5. 固定调用与直接操作

成功完成时必须为 28 update、8 独立整数参考、20 精确拒绝、0 额外 P07 update。没有数值根、AD、模型、native 或训练。候选与参考的算法工作分别记录，来源/序列化/文件身份是资格额外费用，不混成免费 core 工作。

| core 成功完成全 28 例的预声明计数 | 值 |
|---|---:|
| coefficient_checks | 8270 |
| canonical_gcd_calls / fraction_copies | 各8266 |
| zero_constructions | 295 |
| fraction_additions | 9629 |
| fraction_multiplications | 1057 |
| fraction_divisions | 145 |
| normalization_checks | 120 |
| support_checks | 28 |
| serializations / hash_calls | 各58 |

纸面分解：8 功能的 adds=9621、mul=1057、div=145；R07/R08 的归一检查另加2+6次加法，其余拒绝不增加 Bayes 算术。所有20拒绝均要求 prediction 的 mul/div/support 为0。P04/P05 每次只对一个正分支除法，零分支不除。P08 单例核9496/1024/128、82次归一、226个零构造；不能只拿全局上界当实际计数。

原 core 每次全部硬帽仍逐项核验；最大形状的“全部核行验证先于预测”同时由源码门与实际计数覆盖。原28案不包含额外的坏未选动作案例，不把该未执行负例写成实际覆盖。

资格额外硬帽在 qb_limits.py：fixture Fraction 构造10000、float构造1、typed节点100000；reference cases8、整数读取8192、整数parse5000、加4096/乘8192/整除8192/gcd4096/比较32768/约分512，reference返回整数256bits；检查8192。固定参考实际使用的最大输入分母为2^63，不包含R14无效输入参考。每个资格科学边界先查 deadline，并在操作发生前计数。wire序列化/哈希分别≤1024次、各≤16MiB。文件系统身份和源读回另有输出/源容量上界，不冒充库内部 limb 指令或物理收费；physical_cost、integer_limb_work仍null。

这些是直接 Python 层工作和表达式边界，不能解释为 CPU指令精确数。Decimal/root调用均为0；不存在以 preflight 名义额外求值参考或候选。

## 6. 资源、容量与执行命令

唯一资格进程：Linux、Python≥3.12，启动必须 -I -B；实际版本/解释器由后续运输另冻。1个实际 affinity CPU，AS soft=hard=256MiB，CPU秒soft60/hard65，FSIZE2MiB。内部 persistent monotonic deadline60秒，外层整树90秒、provider120秒，由运输实际强制；本入口不声称创建了 aggregate cgroup。没有 child 进程或 shell/网络调用。

入口示意仅用于后续固定 argv，当前不执行：

python -I -B SOURCE_ROOT/science_repo/exact_finite_belief_qualification_v1/qualify_belief.py --output NEW_OUTPUT --source-freeze SOURCE_ROOT/SOURCE_FREEZE_V1.json --freeze-sha256 ACTUAL_FROZEN_SHA

输出必须全新且位于 source root 外。每件≤2MiB、最多128文件、总≤32MiB，包括manifest自身；正常写入只准用前30MiB，末2MiB为最终报告/失败保留。正常固定文件数为111以内，意外/保留失败另留3件余量；硬门128不绕过。输入和原始输出都只包含合成数值与源码身份，无媒体/PT/秘密令牌。后续运输仍须按实际输出明确公开清单。

源freeze最多80件，每件2MiB、合8MiB；前后读回完整文件，原始数学basis和SOURCE_ONLY记录不重贴实际标签。源码门只比较字节，不运行原 freezer。最终接收必须同时要求进程 exit0、QUALIFICATION 顶层 passed、完整 artifact manifest 的逐项身份及自身容量；任何最后保存/manifest失败都使进程失败，不能单凭较早写出的科学检查字段当完整交付成功。

## 7. 失败保留及有限范围

single deadline 类型只由入口 Clock 产生；到期标志持久，后续 charge/check 不得继续科学。预期的20拒绝可继续固定次序；任何非预期异常、code不符、原始证据保存失败、计数/比较不符即停止后续科学，不重试或补第29次 update。

文件读写/close、source_after、disarm、最终报告/manifest各自保留首个 primary及原 traceback，次要保留错误附 secondary。普通失败保存已有 inputs、raw results、拒绝与partial；source_after仍best-effort进行。若在最终manifest写失败后新增RETENTION_FAILURE，明确manifest_complete=false，不把旧manifest视为完整交付。硬杀、OOM、磁盘与输出同时不可写不保证最后JSON；无实际故障注入声明。

q=0 的 P05 是正确报告模型支持不匹配，不是自然模型成功。功能性通过不推出实际encoder、跨模态独立性、自然后验/核校准、NDU最优策略、owner权限或物理费用已闭合。旧数据/旧质量负结果完全不改。
