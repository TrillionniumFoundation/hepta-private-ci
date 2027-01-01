# 同一 Work、有限原件与 ordinary 范围 V1

本表全部是源码可推导的预留/容量上界，不是运行计量。无 AST、输入实例化或科学调用。不能把逻辑单位解释为 CPU 指令或物理费用。

## A. 总预留：91,875,856，而不是旧 family 的70M

设 N=2478，E=7844，T=2415，C=ceil(N/80)=31；当前合法动作 k<=5，剩余路径 d<=36，当前TAIL标志 b<=1，当前READY历史 s<=35。
下表对互不同时达到的 s,d,k,b 分别取上界，因此是保守界。已有 Work 使用量须另外保留，绝不清零/重建。
入口沿原最大 limit=100,000,000、原 <=300s absolute deadline；若剩余额度不足，则逐步失败并保留 prefix。上界不保证任何 host 在期限内完成。

| 源码阶段 | 最大新增 Work units |
| --- | ---: |
| 原 Work/entry 快照预留 | 65536 |
| 新九源两遍：2(9·65536+9·4) | 1179720 |
| 原50源两遍：2(4MiB+16·4+8+26) | 8388804 |
| 两次 capture 外层各2MiB逻辑预留 | 4194304 |
| 两次旧 capture 的12+2k | 22 |
| 原 snapshot 准入 | 64 |
| 原 history +112N+graph+plan+quality 重核 | 3662069 |
| 固定数值 profile | 16 |
| 64N+16E+graph 重编码 | 808384 |
| 全部 raw gate：64N+16E | 284096 |
| scope 编码和身份预留 | 131072 |
| 8(2N+E)+8N | 122224 |
| 42+72·40 | 2922 |
| 4N+42E+84T+8T+2T+1024N+8N+2N+16 | 3128638 |
| 64+b(84+1024) | 1172 |
| 4MiB+128N | 4511488 |
| 64d+17+32768 | 35089 |
| 6144N | 15224832 |
| 524288C | 16252928 |
| 完整74行table记录 | 65536 |
| source 8 + owner 64 | 72 |
| 全部原件hash的32MiB预留 | 33554432 |
| 结果JSON预留 | 262144 |
| 整体返回预留 | 128 |
| 四次真实observe：4(s+6) | 164 |
| **合计** | **91875856** |

旧 read_inputs 的 112N 是每节点 header64+整行 edges48，不是每边48。quality.read_evidence 的4885来自4880个元素+2个score return+2个row+1个evidence return。
四次真实 controller.observe 每次有5个 take，加 quality_audit 的 s 次audit_slot和1次audit_return，共 s+6。其费用单独列出，没有被外层 reservation 吞掉。
原 source 的50文件=10 family源+6数字库+8 quality源+26 basis模块；4MiB是原source_bytes_reservation，每文件实际调用仍另行累计。
上述总额包括这些真实继承 take 的上界。原 Work.by_kind、calls、attempted_units 和本包 operation_attempts/returns 仍记录实际路径；没有把合计常数写成实际发生次数。
前置原类型/有限结构检查可以在第一次 take 之前拒绝。入口通过原 bounded snapshot 门后取65536单位；零额度此时原样 BudgetStop，已有消耗不退款。
capture/observe、源哈希、JSON及字节复制的逻辑预留不是其全部 Python/内核指令数；实际 host CPU、I/O、墙钟须由后续实际监督记录。原物理 quote/tick 账完全不改。

## B. 操作次数、位宽与失败前缀

新 Meter.step 的保守最大调用数为 101704，源码硬门 MAX_STEPS=160000。分组为raw gate10322、conversion15278、完整numeric73512、node/chunk/table记录2510，其余82。
numeric 的73512 = 3N + 11T + 5E + 293：每服务5个primitive，TAIL共9个step，非末另choice+Interval，全部node begin/version/commit，以及292个table step和1个numeric finish。
旧 trace 使用其既有5200门：graph/read_inputs为4959，source每次16，capture每次至多11，路径验证至多38；分别使用独立有界trace，但全部同一 Work/clock。
每组保留原primitive返回前缀至多16：实际constant4、table3、conversion最多6、service5、TAIL8及其node Interval至多9。不是保存无限逐步历史。
外层 Node/Edge/NodeValue 分配上限分别2478/7844/2478，P/S表总74行，当前完整路径最多36项。输出action总10259，政策行2478。
raw tick 先受原4*10^10整数界，后作交叉乘积。转换后的 G/fee 在原盒中，表P<=1、S_n<=36；raw affine值绝对值小于6，截盒值<=4。
所有node/action可序列化P256端点绝对值小于6·2^256，十进制连符号不超过80字节。表S端点<=36·2^256，十进制不超过79字节。
这些P256调用的乘/除中间整数低于2^523；远小于原4096-bit门。没有以放宽原门取得通过，也没有 sqrt、逆根循环或依赖长 horizon 的旧误差例程。
若最后 primitive 返回后 deadline 失败，其值已在 last_operation/partial_operations；numeric_provisional/整体provisional也都在末check之前留下。原异常对象和 traceback不替换，不把provisional标成功。
trace包含原输入/owner等对象引用，不能把下面原字节预算宣称为整个Python heap或任意异常字符串的序列化上界。原外部持久化与失败日志仍须另行受界。

## C. 完整原字容量

成功 intended originals 共50件，各项都有 retain 单件门，且全局硬门为50件/32MiB。原件明细的保守合计为 23659008 B，低于32MiB。

| 原件类别 | 件数 | 本类别上界 B |
| --- | ---: | ---: |
| source_before | 1 | 65536 |
| basis_before | 1 | 65536 |
| source_after | 1 | 65536 |
| basis_after | 1 | 65536 |
| snapshot | 1 | 65536 |
| owner_before | 1 | 524288 |
| owner_after | 1 | 524288 |
| graph | 1 | 524288 |
| plan | 1 | 2097152 |
| quality | 1 | 131072 |
| objective | 1 | 65536 |
| setup | 1 | 32768 |
| history | 1 | 655360 |
| scope | 1 | 65536 |
| full_policy | 1 | 2097152 |
| current_path | 1 | 32768 |
| node_chunks | 31 | 16252928 |
| tables | 1 | 65536 |
| result | 1 | 262144 |
| current_policy_version | 1 | 512 |
| **合计** | **50** | **23659008** |

node_bytes 每行6144 B硬门。每行至多5个action，每action8个有号P256端点、1个fee tick、child/slot/label/version，再加固定node字段；按80字节端点和原有限label逐字段上界小于6144 B。
每块最多80行，80*(6144+1)+4096=495696<524288；共31块。块直接拼接已保留canonical行，未再造独立数值结果。
每个 policy row<=512 B硬门，包壳每行<=608 B；2478*608+4096=1510720<2MiB。全表含固定meta，不带无界任意调用者字段。
两表74行，每行四个端点及n，按端点80字节给出小于30KiB，65536门有余量。完整当前路径只有36个原FrozenStep，32768门逐次检查。
result.json 含 source/scope、当前value、完整原件清单、两份 Work快照与闭集operation计数，262144门真实执行。入口 Work snapshot 单独<=65536；after snapshot没有单独65536门，随结果整体262144门约束。
after新增键来自闭集新stage/primitive和已列旧take，新增至多96项，固定ASCII键长度<=64；连19位整数及JSON标点每项<=96 B。入口已有键的转义字节保持原样，其至多256项数值各增加至多9位，再为其余固定计数字段留1024 B，增量<=96*96+256*9+1024=12544 B。原capture仍可能先因其256项门拒绝，这不被放松。
清单在result.json生成前取得，故列49件前件；result本身作为第50件直接留在返回originals，避免自引用hash。当前TAIL的版本原字为独立512 B记录，不只保存摘要。
失败时 originals 是已通过硬门的prefix，pending_original保留正在检查的一件；本入口固定集合中每个预定项只生成一次，完整预定容量仍由上表限制。未完成计算不会伪造空文件。
这些是内存中原字输出/保留要求。源码没有文件I/O、ZIP或Library执行，未宣称32MiB就是外部归档/heap/旧owner存储额度；完整真实监督必须单独保留环境/错误/收费收据。

## D. 八个普通测试的边界

原 ordinary launcher/supervisor 可后续用 MODULE_UNITTEST 运行 `test_full_graph.FullGraphTests`；本包只提供原始测试源和精确binding，不创建runner或执行它。
八个方法覆盖：负值包络方向和已花Work；实际TAIL槽/零剩余；共享DAG/原序；完整lower path/child版本；全部raw门先于数值；零预算；primitive后晚失败；numeric末检查晚失败。
这些低层小图是函数测试，绝不伪称2478完整真实owner输入或新自然模型实验。完整公开入口尚需INTERFACE列出的实际离线READY对象与原依赖。
