# Joint v4：由守恒恢复完整精确分配

## 1. 本次修复对象与实际历史

原 v1 在输出 JSON 超过 64 KiB 时失败；v2 的首次 staging 因 incoming 中存在四个基础设施锁文件失败，没有 LP。
v3 staging 成功，计算完成 prompt00、01，随后在 prompt02 的 ExactWords.put 触发原 32 KiB 字典门。
三个失败记录与两个完整原始 prompt 都保留，不以本候选回填成功状态。
v3 完整原件已经归档到研究提交 6190c73d41e4650ba056dc200798deb05914d660。

本候选只改变原分配的可逆表示，不改变原树、LP、输入、网格、区间精度、候选策略或交集。
全部 448 棵树、896 个极值、19 个原数学输入仍固定。
未执行本候选 Python、AST、LP、CDF、指数计算、模型、RNG 或 native。

## 2. 固定精确约束与证书

每棵 prepared tree 有节点集合 V、叶集合 E，且 |V|<=128、|E|<=80。
原 prepare 产生精确 Fraction 边界 L_v<=x_v<=U_v，0<=L_v<=U_v<=1。
每个内部节点满足 x_v=Σ_child x_child；每叶有原非负端点权重 w_e^-<=w_e^+。
所有节点按原 preorder 排列，名称唯一；constraint_sha256 仍覆盖原边界、子节点序和权重。

每个极值保存完整 node_codes 字符串，每个节点恰一个 L、U 或 I。
L 代表 x_v=L_v；否则 U 代表 x_v=U_v；否则 I 代表严格内部值。
L_v=U_v 时规范选择 L，不把一个区间当成已知数。

继续保存原 complete_allocation_sha256，承诺原有序 [node_name,str(Fraction mass)] 全列表。
另保存 objective_sha256，承诺 str(Fraction exact_objective) 的原规范 JSON 字节。
hash 使用 sort_keys、紧凑 separators、ASCII、不含末尾换行，与原 helper digest 定义一致。
约束、分配和目标的三个哈希分别绑定不同对象，不能互相代替。

## 3. 只用守恒的独立恢复

恢复器不调用 greedy、consume、limit 或任何 LP。
先把 L/U 节点赋为对应精确端点，其余为未知；为每个内部节点建立
x_parent-Σ_child x_child=0，系数仅为 +1/-1。

若一个等式只剩一个未知量，其值由其余已知量的精确和唯一决定。
队列逐项赋值；每次立即检查原节点边界，并对已闭合等式检查精确残差等于零。
因为每次只赋值一个此前未知节点，此过程有限且不会更改任何已知值。

唯一性归纳：任意两个满足同一原约束、同一已知边界和已给锚点的分配，
在每个唯一未知量步骤必相同。因此所有节点恢复完毕时，所得完整分配唯一。

若全部叶已经已知，内部质量可按树从底向上唯一求和。
所以队列停滞且仍有未知节点时，必有未知叶。
此时只允许按 preorder 选第一个未知叶，保存其原求解器分配的精确锚点。
每个锚点消除至少一个未知叶，至多 |E|<=80 个；没有隐藏中点或默认零填充。

反例：根固定为 1、两叶各在 [0,1] 且均标 I，仅凭守恒有连续多解。
不能声称任意证书都零锚点。需要时必须通过显式 bounded anchor 门。

## 4. 数值完整性与最优性分工

恢复结束后再次核每个节点边界、规范 L/U/I、每个 parent-child 等式、
根的原极值端点、全部叶的精确目标 Σ x_e w_e，以及完整 allocation 和 objective 哈希。
writer 再把独立恢复的全部质量与原求解器的原 Fraction 分配逐项相等比较。
因此任何错误分配、未闭合等式、错目标或错哈希都 fail closed。

这些检查证明分配可行且与原求解器产物完全一致。
最优性仍来自既有 laminar greedy 定理及其实现，不能仅凭哈希或可行证书宣称最优。
原 prepare/consume/limit/visit/validate、CachedRow 与全部数值表达式保持原字节。
min/max 的原目标顺序检查、非负权重、exact Fraction 求解也保留。

锚点仍用原有限十进制规范表示：分母只含 2、5，scale<=384，Fraction 回读精确相等。
每个 derived I mass、根端点和目标仍调用同一有限十进制域检查，不借“未存储”放宽数值域。
只有独立锚点进入共享 ExactWords 字典；字典去重且总字符数仍 <=32768。
不会另开未计费数组，把所有 interior 数字换名绕过该上限。
所有 derived 值由已经保留的约束和守恒恢复；目标由全部恢复叶精确求和。

## 5. 文件范围与验证层级

新 prompt 是完整逻辑 JSON 加 schema、logical_bytes、logical_sha256 的紧凑 envelope。
所有原非证书字段原样保留：原身份、区间、系数、物理行、交集、尾界和工作计数。
证书字段改为节点码、必要锚点索引和三类承诺；不重复保存可由守恒得到的完整十进制值。
pack/unpack 逐字核 canonical JSON 和全部逻辑身份，wire 仍 <=65536 B。
沿用 v2 的 logical<=262144 B，只是已有内存对象的界，不提高 wire/磁盘界。

这里的无损是相对于固定 prepared exact constraints 的完整 primal 恢复，
不是声称新文件独自包含所有原 prepared 数值。
原输入、原源版本、constraint_sha256 和完整旧原件继续归档；不能只凭一个哈希推断约束真实性。

子进程中的独立 Fraction 恢复器实际重验全部节点和目标。
父进程不重做 LP 或指数计算；它验证同一原源闭包、schema、所有码/锚点形状、commitments 和输出身份。
父 coverage 明写“child Fraction checks; parent shape and commitment checks”，不冒称第二次独立数值重算。

## 6. 已完成的原件只读比较

原 prompt00 blob 4baa962a93c96e7e56d8273abb6bc47d90f539e5：
wire51210 B，原 logical75584 B，原字典26639 B。
原 prompt01 blob e59e306e82db3d5290798bd409b10dd854f5d036：
wire51211 B，原 logical75601 B，原字典26659 B。

独立 Node 只读解析原 JSON/base64、原精确 decimal 词和固定树拓扑：
两个原件各56证书、各354个 I 节点均能由已有 L/U 和守恒唯一确定，无额外锚点。
所有原码、约束/分配哈希、原精确目标的承诺以及其余报告字段都保留。
只读格式投影的 wire 分别44490 B、44487 B，锚点字典均0 B。

这次比较没有求 prepared 数值边界、重新计算分配、LP 目标、CDF 或 exp。
因此它证明现有两原件的结构唯一性和格式可容纳性，不是 v4 实际运行成功。
其余14 prompt 未观测，未来锚点/字节/时间门依旧可能失败；任何失败均保留完整成功前缀。
投影文件明确命名 projection_only，不替换原件，也不充当科学结果。

## 7. 原资源上限与源传输

普通 Mac Python3.9.6 -I -B；原 child CPU30/31、nice15、CORE0；
父 whole wall60 s、共享 cleanup2 s、父子峰值 RSS 合计观测256 MiB；没有 AS/cgroup/affinity 承诺。
原 64 KiB 单文件、1 MiB child payload、2 MiB 新 TASK、19原输入单独保留的合同都不变。
没有自动重跑、扩 mesh、调精度、缩证据或放宽门槛。
新 TASK 是 ndu-teacher-joint-subtree-tightening-20261217-v4；原 v1/v2/v3 目录不写。

新 codec/独立恢复增加源体积，直接保留原 base64 机械包会浪费源封装空间。
因此四个 source bundle 改为 UTF-8 JSON string；全部12份 source 原字节仍逐个核 bytes/SHA256/Git blob。
stager 仅将 encoding 检查改 utf-8，并以 content.encode("utf-8") 恢复源字节；
固定 namespace、create-only、身份、单文件和聚合门全部保留。
全部源必须实际通过 UTF-8 无损 round trip；没有移除任何数学源、原 proof 或旧 evaluator。

当前12源172913 B，incoming185922 B，stager7662 B。
含 staged+source_snapshot 两份源和成功 stage receipt 的保守8192 B：
2*172913+185922+7662+8192=547602 <589824，余42222 B。
成功 stage receipt 的固定字段形状另以只读字节核对；失败 receipt 不准许启动计算。
四包均<64 KiB，所有 actual 输出仍由原实时计数/末端复核把关，理论上限不等于已预约磁盘。

## 8. 执行状态

截至本稿，只有源码创建、Git blob、字节闭包、已存在原件的只读结构/格式比较。
本候选未 AST/import/LP/CDF/exp/训练/VM/native/H 执行。
必须在独立源码审查、root 正常准入和唯一真实终态后，才记录任何 v4 完成事实。
