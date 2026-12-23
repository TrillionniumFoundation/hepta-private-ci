# 保留已完成区间，再按余款尝试固定 HOLD

## 范围与当前状态

本版本只组合既有的有限被动模型参考：最多 8 个 tag、64 条边、h∈{0,1,2}，以及一个合法的“当前根动作后永远 HOLD”策略。没有新增策略搜索、一般规划求解、训练、D/E 读取、原生调用或生产动作权限。

实现和 20 项小资格当前仅完成源码准备、静态语法检查及旧文件身份检查，**尚未运行本版本数值资格**。原有 HOLD、generic、finite/moment 和 bounded-action 文件保持原字节。成功与失败结论须等本版本独立冻结后的首次执行。

## 已有负结果与改变

保留的旧云记录来自 request `cell-fcf2-hold-policy-tail-20261223-v1`，原压缩记录 SHA-256 为 `b20a4febecc72a4a6a1094d6e880d78caa21469610d52a24f57b10d10703bcdb`。本目录 BASELINE_RECORDS.json 原样保存 7 行，行号为 3204、3205、3206、3210、3211、3215、3220；没有重新运行其参考计算。

在原四个固定小例的 B=256 下，generic 各以 g=212 返回完整但未决的区间，action=None；HOLD 先算的旧组合均因后续工作预算不足而没有返回。B=512 时旧组合在两个被保留的小例上分别返回 exact_action/HOLD 和 unresolved，实际工作为 345、348。B=128 的原例没有完整 generic。

新流程先调用旧 generic 一次，**B、epsilon 和所有参数原样传入**。完成值立即保存在本地拥有的 CompletedGeneric；可选阶段不再调用 generic。外层 status 为 exact_action 或 formal_zero 时跳过；不能把 finite 子结果的 exact_action 当作外层已决定。

CompletedGeneric 绑定原完整数学上下文、epsilon、资源上限、源版本和实际工作 g。构造入口不接受外部已完成 JSON，且禁止反序列化恢复这一局部所有权；同一对象只允许一次可选尝试。这用于诚实宿主中的生命周期，不是对能任意修改 Python 对象的恶意宿主的安全边界，也不是持久化 owner journal。

## 固定费用定义

原 numeric 单位继续按旧 checkpoint 计量。额外 κ 来自以下六个明确准入检查，每完成或拒绝一个检查都计 1 单位：

| 顺序 | 检查 |
|---:|---|
| 1 | 正质量状态与原 root_mass 相符 |
| 2–4 | 三个原动作区间分别满足 0≤lower≤upper |
| 5 | 原 candidate/status/action 相符，未决无 action |
| 6 | 可选 cap 与原预算的整数分配恒等式 |

完整准入 κ=6；内部错误时保留实际检查前缀。完整 generic 已交付后，所有权、输入绑定、预算门、日志、对象构造等宿主开销单独列出，不伪称为零 CPU。若准入门关闭，不进行上述可选数值检查，κ_used=0；已完成 G 仍可取回。numeric 单位不包括全部真实宿主成本。

保留后处理预留 P=64 和一次失败触发预留 F=1。令 B 为原请求预算：

\[
m=B-g-6-64-1.
\]

只有 B−g≥6+64+1+1 时才开始可选计算，保证 m≥1。旧 generic 自己的未用 post reserve 40 不再次扣费，它的实际已用部分已经在 g 中。

counted_hold.py 的矩方程、消元/遍历顺序和成功 counter 与旧函数相同，只把 counter 所有权移到可捕获的外层，增加阶段/checkpoint 标签与失败记录。旧 charge 是“先加 1 再检查 cap”，因此失败部分工作包括触发的一次：

- HOLD 成功 h≤m，merge 成功 p≤64：g+6+h+p≤B−1。
- HOLD 工作拒绝 h=m+1，随后不 merge：g+6+h≤B−64。
- HOLD 成功后 merge 工作拒绝 p=65：g+6+h+65≤B。这个失败可使用同一个 F，因为此前 HOLD 已正常完成。
- checked-bit 拒绝保留实际工作和峰值；若先触发工作上限，原因按实际先发生的 work_limit 记录。

只有 work_limit 和 checked_bits_limit 是声明的正常资源退化。上下文、epsilon、源合同、区间包含、质量守恒、奇异性或其他不变量错误单列 internal_error；不会伪装为普通预算不足。实现不捕获取消/进程终止等 BaseException。资格层捕获终止异常只为了保留失败文件并以失败结束，不继续算法或重试。

4096 位限制仅覆盖显式 checked 的值；Fraction 内部和传入 checked 前的临时计算可能更宽。HOLD、merge 计时、可选调用计时和实际外层调用计时均保留。可选 host_wall_ns/host_cpu_ns 包括整个可选调用至最终结果构造前的时间，并非纯编排耗时；资格器另记录包含结果返回的外层 wall。它们不构成全 CPU/墙钟/内存硬界，也不支持同总物理成本普遍支配旧方法的结论。

## 区间性质与完整替换

在同一已完成上下文下，旧结果满足 L_a≤Q_a≤U_a。完整固定 HOLD 评价给出合法策略成本 H_a，因此 Q_a≤H_a。成功合并只做

\[
L'_a=L_a,\qquad U'_a=\min(U_a,H_a).
\]

于是有效区间保留、逐动作 upper 不增，gap=min U−min L 不增。W>0 时，gap/W 及条件性的 gap/[W(1−γ)] 也不增。按原 HOLD、WRITE、RESET 顺序重新做候选与严格 tie 判定，epsilon 使用原值。比较对象是同一个已完成 G，而非花费不同的 generic 子调用。

merge 在局部变量中构造结果，全部完成且再次通过上下文和包含检查后才一次替换 selected。HOLD 不完整、merge 不完整或 internal_error 时，selected 仍与原 base 为同一个对象；不发布部分 upper 或半更新 action。未决仍为 action=None。原 epsilon_action 可在完整细化后换候选，但仍须满足原 epsilon 条件。

W=0 先经过旧 generic 的完整输入检查；γ=1 即便 W=0 仍拒绝。本片不采用 HOLD 先输出粗区间的另一条方案，也不放宽生产 currentness、scorer、V3 或 effect 门。

## 固定小资格与预期

20 项 roster 已写入 PROTOCOL.json，全部参数在执行前固定。计划调用原 generic 18 次，其中 16 次应完成、2 次应拒绝；计划只有 8 次可选 HOLD 尝试和 6 次 merge。这些是待检验计划，不是运行结果。

1. 原四例 B=256：完整 G 须逐字段等于保留记录；余款 44 不能通过 72 单位准入门，故保持四个未决结果。
2. 原前两例 B=512：原 g=212，m=229；待验证完整 HOLD 的全部矩、成本和成功 counters 与旧记录一致。完成合并语义应相同；新的 κ 与额外宿主耗时单列，不把旧 345/348 冒称新总费用。
3. 原第一个 B=128：仍没有 G，保持原异常类型/消息。旧函数不提供部分 counter，因此记录 unknown/null，不填 0，不尝试 HOLD。
4. 三 tag 按 0→1→2→0、所有边为 HOLD、概率 1、payload/observation 为 0，初始 tag0 ideal/actual 均空：h=0、max_expansions=0、cost=0、γ=1/2、B=256。纸面 generic 工作为 42，m=143，可选应在第 144 个 checkpoint 拒绝并保留 G。
5. 同一三 tag 机制，γ=1/2^2045、B=1,000,000。generic checked 值最多 4093 位；第一套 I−γT 消元的 γ³ 分母有 6136 位，故应发生 checked-bit 拒绝。这是合法数学输入在有界精确表示中的拒绝，不是策略非法或系统发散。参数不依据运行结果改变。
6. 已决定、formal_zero、γ=1/W=0、原 epsilon=1，以及同一完成对象再次使用/外部对象拒绝。
7. 明示宿主故障：原 context 或 epsilon 被替换；真实 merge 已完成两个 upper 后注入一次过宽检查；单独内部异常；65 次比较触发 merge 工作上限。故障仅验证失败分类、计数和完整替换，不算自然数值机制的新成功证据。

资格在每次可选调用前将完整 G 和原请求写入独立 create-only 文件并关闭。所有返回、异常、部分 counter、活跃阶段、原参数和 traceback 保存为 JSONL.gz。这个保存次序是资格证据，不声称跨进程崩溃恢复的生产持久性。所有旧/新源运行前后身份保留；任何首次失败都保留，不在同一运行内调参或重试。


