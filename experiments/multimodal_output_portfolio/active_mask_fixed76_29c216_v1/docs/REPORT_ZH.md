# Active-mask：真实执行分配的固定父状态资格
## 1. 本交付的实际状态
这是独立新 profile 的完整可执行候选源码；目前只完成静态作者检查和不可变 Git blob 保存。
本机离线后新增源码尚未由本机 SHA/AST/封包工具验收；最终 SOURCE_MANIFEST 与全部实际绑定均待 root 的独立 source-only 组装。
没有执行候选导入、forward、VJP、有限差分、模型、codec、reader、H 或新科学。
继承 Joint R1 的 241 个原字成员，原 MF 为 a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4。
其中 paired V2 的 MF aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe 保持原字。
旧 Joint 的全候选执行、失败原件、旧返回和阈值不被替换。
本包不声称性能、质量、泛化或端到端联合训练成功。

## 2. 精确改动：执行存在性与连续增益分开
离散控制是四位 mask M；S(M) 是 active 模态集合。
只有 m∈S 时才调用原 candidate、exp、expm1、raw blend 和相应 candidate PB。
inactive gain 必须是 None，不能用数值零伪装未执行。
active gain 限定 [1/64,63/64]，持续量 τ 限定 [3/4,5/4]；全选集内没有跳过边界。
M=0 返回父状态的原始 raw/output 对象，不调用 candidate 或 readout PB。
M=0 不是整条任务的免费 Stop：此前真实 parent/公共前缀仍已付费；本片没有执行终端 emit。
对于 active 集，g→0 的连续极限依然属于“执行整个块”的策略，仍付块费。
mask 切换是离散问题，不做跨 mask FD，不使用 straight-through，不把 skip 声称为同一全域可微图。

## 3. 一步状态与完整固定集合反向
父状态为 x=(s,R,O)，s 含完整 400 物理词；R/O 是四模态完整当前 raw 与 post-tanh 输出。
缓存 K(s) 由原真实 readout/head 前向产生，不能用 caller 自拟 feature 或新 base owner 代替。
active candidate c_m=F_m(K(s),θ_m,public) 原字复用旧 candidate；实际父 raw 单独保留。
在原 selected support 上，α_m=1−exp(−g_m τ)，Δ_m=c_m−R_m，
R'_m=R_m+α_m Δ_m；文本 O'_m=R'_m，数值 O'_m=tanh(R'_m)。
非 selected 位置及所有 inactive 模态都分别原字 carry R 和 O。
s 本步不重新演化；本片只资格化 fixed-parent raw-flow primitive，不把物理 warmup 的 VJP 冒充已联训。

对 active selected 位置，令 λ_m=R̄'_m+χ'_m(R'_m) Ō'_m，文本 χ'=1。
候选种子 c̄_m=α_m λ_m，父 raw 种子为 (1−α_m)λ_m，父 output selected 种子为 0。
inactive 和非 selected raw/output 的两条 cotangent 分别 carry；已经 raw 的种子不再次穿过 tanh。
ḡ_m=τ exp(−g_mτ)〈λ_m,Δ_m〉，
τ̄=Σ_m g_m exp(−g_mτ)〈λ_m,Δ_m〉。
每个 active candidate 的原 raw PB 给出本模态 generator 条与 feature 条。
feature 条按原模式序累加后，只调用一次公共 readout PB；其 state 条与直接物理 seed 相加。
空 mask 的 readout PB 次数为 0；非空 mask 恰为 1。
固定 readout 参数梯度只作为已保存诊断；base/kernel/旧三控制块原词不训练。
完整物理 400 条、raw 条、output 条、八 generator 块、active gain 与 τ 均有明确端口。
共享参数的贡献相加，不按分支覆盖；同一 cache 不重复执行 readout PB。

## 4. 身份、别名、预算
forward identity 绑定 profile、实际 owner/base/packet/parent/cache、mask、g、τ、选中 indices、
candidate 身份和实际收据，以及完整输出/flow 数组。
reverse 只接受当前对象本身、初发 identity 与 reservation，不能接任意重造同字段 tape。
每条 flow 的 indices 必须逐 tuple 等于原 selected_positions；候选 receipt 也逐项绑定。
原 parent 被包含在完整 typed forward 图内，inactive R/O 和物理 state 的对象别名可独立检查。
相同原字可以 CAS 共存；不同对象不因相同内容被合并为同一原别名。
完整 stencil 单独存储；跨 stencil 子对象别名若当前表示无法无损表达即拒绝。
每逻辑捕获的完整文件、目录同步、读回与原对象比较完成后才发 ACK。
没有把之前实际 candidate 的结果当作本次执行：CAS 复用仍要求本次全返回先完成逐字比较。
在调用前登记 durable request/dispatch intent；若进程在入函数瞬间死亡，保留 UNKNOWN，不捏造零次调用。
失败保留已完成 named call 返回、实际序号和 primary exception。
flow 内逐坐标保留已赋值的 zero-initialized buffers、操作位置与 completed count；
未赋值零尾明确是 placeholder，不作为计算结果。

## 5. 两种费用与资源账
原两行 P18_08/P31_06 已曝光；本资格不选择新行，也不访问新目标。
公共输入实际读取含 8 次旧公开 decoder；不执行最终 hard emit/codec，不运行 encoder 或 native worker。
parent 每行确实运行原 common root、一次原 decision、一次 mode0/+ 分支：
5 candidate、16 个 q ticks、2 次 composition，原 Recorder 44 个命名调用。
现金前缀严格为原 per_row 的 dynamic_root+critic+current[0]+P，P=1/2000。
其中原 copy/setup/refine 的保存 F64 字按 Fraction.from_float 沿原合同继承；不替换为名义十进制。
新局部增量 tariff 是 |S|P，整块收费；此数额是新 profile 的明确规范费，不声称经过硬件标定。
每次 actual active candidate 的临时 initial-output 全块复制也包含在该整块 tariff 和保存字节模型内。
连续 gain 不乘减块费；inactive 没有 candidate 或块费；失败保留 dispatch/reservation，禁止自动退款后假称未执行。
对于未来 NDU 接线，当前前缀只在根外一次扣；新的局部 fee 在对应子 NDU inverse 后一次扣。
本资格没有运行新的质量目标，不能把这个 tariff 说成与旧 B2 固定目标数值相同。
每个 case 的 paid_total 是条件路径账；研究枚举共享父生成，不把所有 case 的前缀和称为真实总计费。
真实研究工作另列：76 forward、32 reverse、全部 PB、probe、FD、输入加载和 warmup。
反向保留在工作预算，不伪装为免费训练；当前 tariff 只定义部署动作，未对训练 CPU 估计货币价格。
work 向量记录数学操作和完整调用，而非 CPU 指令、墙时或 GPU 占比。
进入前同时检查 whole-mask 工作 reservation 和 Fraction cash；成功后 forward/reverse 预留维度归零。
未执行 finish_compose/serialize/decode/visible_check，其工作维度显式为 0，不凭空扣除。

## 6. 不可变资格矩阵
| 组 | 固定范围 | Forward | Reverse | Candidate | Candidate PB | Readout PB |
|---|---|---:|---:|---:|---:|---:|
| A | 16 mask × 2 行，每项完整中心 |32|32|64|64|30|
| B | mask 5/10 × 2 行 × 5 方向组 × 正负两点 |40|0|80|0|0|
| C | mask 5/10 × 2 行，仅 inactive owner 扰动 |4|0|8|0|0|
| 合计 | 76 个实际完整前向 |76|32|152|64|30|

5 个方向组为八 generator、active gain、τ、完整 physical boundary、独立 raw/output。
每行/每 mask 的方向均从原固定输入按预声明构造，不由结果择向。
固定 ε=2^-15；固定 abs tol=2^-18、rel tol=2^-8；中心 seed=1。
B 共 20 次中心差分比较，全部先保存再比较，失败不追加方向、改步长或替换样本。
C 生成 4 个不同 owner，active 块原字不变，只改 inactive 块；所有 R/O 原词应一致。
另外独立记输入 Recorder 65、checkpoint Recorder 61、warmup 2×44，
10 个 warmup candidate、32 q ticks、4 warmup composition、8 physical endpoint composition。
每模态 candidate 38 次，PB 16 次；exp 与 expm1 各 152 次。
原 actor/critic/driver 的三控制块原词固定；mask 未学习，encoder 与公共前缀不在本片反向范围。
FD 只验证这些有限点/方向的真实程序经验吻合，不是通用导数证明或机器误差证书。
返回源及阈值全部不变；任何 FD/身份/费用失败都会让本次整体资格非成功，原完整矩阵仍保留。

## 7. 按真实 shape 推导的保存上界
四个完整数组长度 16448、3072、16000、12288，合计 47808 个 F64 词。
一份 R/O 双状态为 764,928 B；4 个 selected raw 长度为 376、768、8000、6144。
六组完整 selected flow 数组最多 733,824 B。
numeric candidate 的 design/products/partial 约 3×18n，加 retained affine/flow/输出保守 6n，
再加全四模态 output-state 和 actuator owner，单个最大完整新 binary contribution 按 5 MiB 预算。
152 个 actual candidate 最坏 760 MiB；不借助压缩或数值相等来证明此项。
完整 flow/probe/输出增量留 256 MiB；反向、split、各 PB 与种子留 384 MiB；
方向、12 个 owner endpoint、8 个 physical endpoint 留 128 MiB；
原输入/NPZ/公共父状态/warmup/所有固定 scalar-word pool 留 256 MiB。
以上约 1.8 GiB，统一 binary/byte pool 保守包络定为 3 GiB。
这是对已固定 shape/循环的静态储存界，不是对任意模型或任意图的承诺。

固定成功捕获路径静态分解上界：
76 forward 外层固定捕获 456，text/numeric 候选与 flow/exp 捕获 1482，合计 1938；
32 reverse/64 PB/30 readout/directional 附加约 412；
输入/checkpoint/parent/directions/endpoint/FD/conclusion 预留不超过 1000。
因此成功逻辑捕获门固定为 4096，不以作者估算 3259 代替实际独立计数。
失败额外 prefix 允许到 8192 条，但不能带失败标志进入成功。
每个 projected skeleton 的完整 node 字节门 2 MiB、parts≤8、array/immutable pool≤32 MiB；
每图 dense tuple≤128 个、总 scalar words≤2^20、stencil 引用≤16。
完整 graph 先保存，超过 shape envelope 后留 oversized graph 并拒绝 ACK。
4096×2 MiB 给 node 上界 8 GiB；6 个完整 stencil 的 node 另限 64 MiB。
统一 unique raw CAS 限 11.5 GiB；metadata/entry/index 留足后 evidence 限 12 GiB。
ZIP_STORED 限 13 GiB；运行前必须真实空闲 ≥32 GiB，覆盖 evidence、完整 archive 与读回余量。
大包留 ROG；不得称适配 32/96 MiB 云 artifact 上限。
单文件 64 MiB、文件数 100000、INDEX 留 64 MiB 写入预算；实际失败也不自动放大这些门。
完整归档按 member CRC/SHA/EOF 和整包 SHA 读回；不只检查 ZIP directory。

## 8. 内存与时间模型
producer 每次只保留一个 live case，完成后 release；两个 fixed parents 和原 base/kernel 常驻。
真实 composed HeadTape 只有 owner_identity，没有 6.1 MB 的 head weights 副本。
因此先前“380 份 head weights”的临时估算被排除，不能作为资源扩张依据。
dense scalar tuple 保留全部原 F64/int64 字，每 logical instance 单独标识，避免 Python node 膨胀。
producer 与 reader 均限 3 GiB AS；导入后要求 VmSize≤1 GiB。
reader 对每个原图先全验证，再仅留关系检查需要的字段，舍去不再需要的 composed/raw cache 副本。
保留的 parent/output 数组及 aliases 不合并；case/候选请求只保留已验证的 identity 小投影。
76 份 parent+output+flow 数组静态 ≤180 MiB；seed/reverse/PB/directions 的保留对象留 192 MiB；
关系 metadata/indices/字典留 128 MiB，总投影按 512 MiB heap 包络。
另有 ≤2^21 retained object identity 上限；计数包括 ndarray backing buffer，不把 view 的 header 当全内存。
每图 materialization/JSON/dense 展开有独立 shape 门；INDEX、CAS 元数据、流缓冲与 allocator 另留约 1 GiB。
加上 1 GiB runtime baseline 后，3 GiB 是有界资格限额，不是已测得的峰值或保证完成。
若实际 VmSize/heap/文件超过门，保留失败前缀；不偷偷改为 lazy 漏读或丢完整字。
工作墙时 3600s，closing 最多 600s，总绝对上限 4200s，normal 4500s、1 CPU、nice15。
工作超时先锁存 expired，武装 min(entry+4200,timeout+600) 的不可捕获 _exit，再抛非 OSError。
正常数学结束也用 min(entry+4200,math_end+600)；finally 不能重新授予 600s。
归档、receipt、stdout 共用该截止；截止只保留此前 durable prefix，绝不输出成功。
CPU soft/hard 3900/4200；reader 独立 3300/3500、墙时 3600；两者没有自动重试。
这是保守容量/硬上限，不假设 ROG 的最低 I/O 带宽，不能据此保证限时内跑完。

## 9. 独立保存数据读回
reader 不导入 am_step、am_experiment 或原 forward/PB 函数。
先核 actual canonical START.job.id、完整 request 的 args/cwd/executable/host/key，再核 status/full streams。
完整 source、原 binding、publication、preflight、PROCESS、receipt、all disk members 和 ZIP 逐项闭合。
全部 CAS blob、所有 stencil、dense tuple、每个完整 typed graph、原 ACK 和别名均检查。
小投影发生在这些完整检查之后，不替代原图。
严格匹配 76 case 的输入、当前 owner、父状态/packet/cache、mask/gain/τ、candidate 收据和活跃支持。
32 reverse 的实际事件必须是同 case 的反向子序列，并指向同一个 forward receipt。
candidate PB 原输入/原返回/flow seeds 逐项 join；readout 原 return.weights 逐数组 join 到最终 diagnostic。
feature、八参数条及 state carry 的检查只按保存数组的原模式顺序相加，不调用数值模型或重求 VJP。
20 FD 原请求/返回与保存的 plus/minus probe、中心 directional 和阈值关联；不再求 FD。
全部 named 和 logical counts 用实际 INDEX 得到；4096 是上界，不能拿上界充当实测数量。
reader 自己的完整 CHECKS/RESULT/receipt/archive 可小包下载；科学 13 GiB 上限原档留 ROG。

## 10. 后续生产训练与下一小步
当前全图/别名资格成本必须如实付出，本次不减少矩阵或保全。
后续应另立训练模式：可复现输入/种子、owner 参数快照、完整终端/梯度/约束返回、
实际 mask/调用数/资源与费账、拒绝理由全部保存；按预声明周期用冻结严格模式复验完整图。
训练模式不能冒充“每一步 typed/alias 全验收”；两类证据在报告中独立命名和统计。
下一最小可实施研究步可固定一个已资格化 active set，联合更新八 generator 与 active g/τ，
接入同一冻结 NDU、完整 child adjoint 与逐模态硬质量约束 H_m≥h_m、跨模态一致性和真实预算。
只预声明一个更新、最多两个训练侧候选；实际终端/费用/共同域门拒绝时 HOLD，不按评价集改方向。
这比先引入 16-mask 自适应选模更小；本片并未实现或运行该更新。
以后若学习离散 mask，可用完整枚举或 distribution-score 梯度；枚举训练要付所有实际候选的计算费，
不能把其成本写成部署时只执行选中 mask 的成本，也不能用 inactive 的未计算输出充当 oracle。
固定 mask 内的本片 VJP不能代替该离散分布梯度、encoder 或 first-passage 全导数。
真正训练/评价质量仍要固定偏好、足够状态与未用于选模的新 cohort；两行旧 development 不是 untouched 泛化。
