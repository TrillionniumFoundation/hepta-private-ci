# HIA Q24 小增益判别核：独立审阅

日期：2026-12-30。审阅者：cell_neuroscience。范围：prepare.py、source.core.json、WORKLOAD.json、PREPARATION.json，并检查 OBJECTIVE.json / COST_POLICY.json 的声明边界。未修改生成器、Core、workload 或测试；没有执行 prepare.py，没有运行 Core interpreter、native binary、模型或 HIA import/emit/verify。只读内容检查使用了 Python 精确整数；不与 root 的实际 HIA 执行重复。

## 1. 结论

**未发现该判别核的整数规格、Core 生成结构或冻结 expected 有阻断性错误。** 在 HIA 的 u64 运算与比较遵守声明的类型/操作语义的前提下，该无 effect、19-op 单函数对四个 u64 的整个输入域都有确定返回值：域内返回严格小增益条件的 0/1 分类，域外返回 2。它无需依赖 select 的短路执行来避免溢出陷阱。

该结论是源码/算术审阅，不是 native lowering 或某个安装 profile 的验证收据。具体安装是否接受 Core v8、这组 opcodes、四参数 scalar ABI，及 native 是否保留 unsigned 比较，仍由 root 的真实 import、Core admission、lowering refinement、encoding check 和 execution 收据证明。

向上取整的 Q24 增益可以构成保守充分条件，但本目录没有真实增益测量或“实数增益→向上取整 raw”的生产器。核通过不证明模型满足比较不等式、不证明已 adopt，也不证明 RSI 或实际任务改善。

## 2. 审阅版本与文件身份

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| prepare.py | 5662 | 47fad938caa7d747ff2472b22443471517c836be8d9a1298442c39dfe4598108 |
| source.core.json | 2384 | 588cfcad44fec646ad901f1b1e07ee54b1b078ed8112d32d6a2f95172d4a3ceb |
| WORKLOAD.json | 57995 | 3c4dda2d9d6d0ced4057a4d7d183c9971f59ec4041466b6eb13d04b5c8a707df |
| PREPARATION.json | 1050 | 6048dd9dc41b0f4b9dca154cabbf64740dae8c2e1b10d559fb44bca0cb965b51 |
| OBJECTIVE.json | 221 | 697ec210b521d6a6485d85a263ab7856d80e8bbe72c834ca6aa83ffaa74d6896 |
| COST_POLICY.json | 190 | 7e7a3510f86eb3408e703b5736cca8bc2d8c461b39487050d5670af606543cd7 |

PREPARATION 列出的 4 个生成文件的长度与 SHA-256 均与读取到的原始字节一致。它是准备阶段清单，不是执行完成收据；后续 native_calls 等应在另行保存的实际执行记录中说明，不能倒改准备阶段事实。

## 3. 精确规格、合法域与全 u64 域 totality

令 S=2^24、C=2^32−1、U=2^64−1。函数 cell_small_gain_guard_q24 的四参数 q、p、alpha、beta 都是 u64，合法计算域为：

    0 ≤ q,p < S，0 ≤ alpha,beta ≤ C。

域内结果为 1 当且仅当 (S−q)(S−p) > alpha·beta，否则为 0；其他仍属于 u64 ABI 的输入返回 2。负数、非整数或超出 u64 的值不属于“全 u64 域 total”这项承诺；Python reference 对这些输入抛出 ValueError，与 ABI 边界一致。type(x) is int 还明确拒绝把 Python bool 当整数。

合法域中有 1 ≤ S−q,S−p ≤ S，因此左乘积属于 [1,2^48]。右乘积最大为：

    (2^32−1)^2 = 2^64−2^33+1 < 2^64。

所以 int.sub.wrap / int.mul.wrap 在合法域的实际结果与无界整数算术完全相同。域外可能发生减法下溢或乘法回绕，但 wrap 运算仍有确定的模 2^64 结果，四个比较和 bool/select 也不产生算术 trap。最终 result=select(valid,classification,2) 覆盖所有域外输入。即使之前的 classification 任意，最终结果也必为 2。

若把这些 wrap op 换成 checked op，仅靠最终 select 并不能防止域外提前 trap；当前源码没有这个问题。

## 4. Core 结构、比较与边界

source.core.json 只有一个函数和一个 block，4 个 u64 参数、1 个 u64 返回值，effects=[]。它含 5 个 const、4 个域比较、3 个 bool.and、2 个 sub.wrap、2 个 mul.wrap、1 个严格 product compare.gt、2 个 select，共 19 ops。所有中间名字唯一；integer op 的输入/输出均为 u64，布尔值只用于 bool.and 与 select 条件；ret 指向最终 result。

q/p 使用 compare.lt，而 alpha/beta 使用 compare.le，正好对应 q,p<S 与 cross≤C。乘积使用严格 compare.gt，等号必须返回 0。zero、one、invalid 都是 u64 常量，select 两分支类型一致。没有内存、资源、外部调用、写入或 adoption effect。

**unsigned 比较是必要语义，不是可省略的 backend 细节。** cross_product 可能超过 2^63−1，不能按 i64 比较。冻结 workload 的 case 405（从 0 开始）为 (0,0,C,C)，预期 0：左积=2^48，右积=2^64−2^33+1。若错误地做 signed product 比较，右积会被当成负数，这个案例会发现该错误。

域检查也必须遵循 u64：U64_MAX 不能被当作 −1 从而通过 q<S 或 alpha≤C。workload 已分别覆盖 q/p/alpha/beta 单独为 U64_MAX 以及四者同时为 U64_MAX；这些均预期 2。

已有边界包括：q=p=S−1、cross=0；左积=右积=1；一条交叉通路为零；q 或 p 恰为 S；alpha 或 beta 恰为 C+1；以及 q=p=S/2 时令 alpha=S/2+1、beta=S/2−1 得到仅 1 个 raw product 单位的正裕量。这些能识别严格/非严格比较和边界 off-by-one 错误。它们仍不是全域 native 正确性的替代品。

## 5. expected 的独立性和只读核对结果

prepare.py 的 reference 使用 Python 无界整数、先做域检查，再计算两项数学乘积；它没有执行、解释或读取 program() 生成的 op 列表。因此 expected 不是运行待测 HIA 核后抄回的输出，亦不依赖 native 编译结果。

独立性要准确表述：reference 与 program 同处一个文件，并共享 SCALE、MAX_CROSS_GAIN、ENTRY 等常量，是两个计算路径，不是完全独立作者/独立规格。它们可能共享规格或常量错误。为降低这一关联，本审阅没有 import prepare.py；直接读取冻结 JSON，并以题定的字面常量及另一个代数形式：

    margin = S^2 + q·p − S·q − S·p − alpha·beta

重算域内 expected，检查 margin>0。这只是只读整数内容核对，不是 HIA/native 执行。

| 检查 | 结果 |
|---|---:|
| 冻结案例数 | 448 |
| 独立展开式与冻结 expected 不一致 | 0 |
| return 0 | 168 |
| return 1 | 271 |
| return 2 | 9 |
| 重复 argument tuple | 0 |
| 合法域中恰好等号的案例 | 33 |
| 合法域中 cross_product ≥ 2^63 的案例 | 1（case 405） |

前 400 个 tuple 与声明的 4×4×5×5 网格完全一致；随后 18 个显式边界，最后 30 个来自固定种子的合法域补充输入。随机补充没有覆盖所有 u64 或所有接近 2^32 的 cross 值；不能称 exhaustive。两项独立事实应分别保留：本次全部 frozen expected 的精确整数核对，以及 root 后续针对所选后端的独立 refinement / 448-case native execution。

### 传输必须保留宽整数

WORKLOAD.json 包含大于 2^53 的 JSON 整数，特别是 18446744073709551615。必须以原始 UTF-8 字节/字符串上传 artifact，或用明确保留大整数的编码路径。不要经 JavaScript JSON.parse → Number → JSON.stringify 往返后再提交；那会舍入 U64_MAX，使实际导入输入不再等于本次审核的冻结文件。应以 artifact 收据中的 byte length/content digest 与上述冻结 pin 核对。这是材料完整性条件，不是要求另跑 native。

## 6. Q24 向上取整的保守充分性

设真实比较系统的非负增益矩阵为 M=[[q_r,a_r],[b_r,p_r]]，并且这些增益确实是所声明状态域/时间范围内有效的逐项上界。固定同一个 S，向上取整：

    Q=ceil(S·q_r)，P=ceil(S·p_r)，A=ceil(S·a_r)，B=ceil(S·b_r)。

核输入为这些 raw 整数。记 q_bar=Q/S，p_bar=P/S，a_bar=A/S，b_bar=B/S。若整数输入合法且核返回 1，则：

    (1−q_bar)(1−p_bar) > a_bar·b_bar。

由于 q_r≤q_bar<1、p_r≤p_bar<1、a_r≤a_bar、b_r≤b_bar，且所有项非负，有：

    (1−q_r)(1−p_r)
      ≥ (1−q_bar)(1−p_bar)
      > a_bar·b_bar
      ≥ a_r·b_r。

因此真实比较矩阵满足严格小增益条件；等价地，非负 2×2 比较矩阵的谱半径小于 1。若每一步增益矩阵都逐项不大于同一个已认证的 M_bar，这个共同上界也足够。仅分别观测到某几个时间点矩阵稳定，不能替代这个共同约束。[derivation][prior-review]

必须同时满足以下限定：

- q/p、a/b 都应朝保守方向向上取整；不能只向上取整交叉项而把对角项四舍五入或向下取整。
- 测量误差、统计不确定性、数值误差和状态域覆盖不足，不会因为用了 ceil 就消失。应先获得有效上界，再做严格 outward rounding；binary float 的近似值上直接 ceil 不自动证明相对于真实值的上界。
- q_r 虽小于 1，若离 1 太近使 Q=S，核仍返回 2。这是保守拒绝，不是将真实稳定系统证明为不稳定；不能把 Q clamp 到 S−1。
- cross 的 raw cap 等价于最大可表示增益 256−2^−24。超过 cap 或取整后超过 cap，须拒绝或显式采用另一已证明 profile；不能向下截断来强行进入合法域。
- return 0 只说明该整数上界未满足严格条件，return 2 只说明超出此 profile。两者都不证明真实网络必不稳定。

prepare.py 接受的已经是整数 raw 值，没有实现这个实数到保守 raw 上界的生产步骤；以上为条件证明，不能记成该步骤已有实测或实现。

## 7. 科学、采用与性能声明边界

本核不检查 q/p/alpha/beta 的模型来源、任务、generation、作用域、Jacobian/范数取法、迁移或更新顺序。它也不接受扰动 r/s，不计算稳态误差界。非零扰动下原比较推导保证的是相应 limsup 上界，不是任意真实系统必收敛到单点；真实网络与比较系统之间的关系仍需证明或有效测量。[derivation][prior-review]

因此即使 root 的 HIA 流程全部通过，也只能增加以下证据：这个具体 pure integer predicate 在指定 HIA profile 下被接纳、正确 lowering/编码，并通过相应执行检查。它不是 HCSN gain 已测定、trainable head 已生成、runtime bundle 已发布/采用、下一任务已使用或多代 RSI 改进证据。

PREPARATION 的 model_gains_measured=false、native_calls=0、candidate_adopted=false 正确地描述准备阶段；HIA compiler candidate 的存在也不等于 ML/runtime candidate adoption。

OBJECTIVE 允许 unchanged、min_improvement_ratio=0、require_net_benefit=false，metric=artifact_bytes；COST_POLICY 的外部成本为 null 且 external_costs_complete=false。这样的目标可用于正确性与证据流程闭合，但通过不能声称已得到更小工件、更快 kernel、端到端收益或完整算力成本。WORKLOAD 的 warmup=0、repetitions=1 也不是性能基准设计。

## 8. 审阅决定

可以继续 root 已安排的真实 HIA import/verify/emit/独立 refinement 和 448-case execution；无需为了本次静态审阅重新运行 native。发布时将本报告与实际安装/profile、导入 artifact pin 和后续真实收据一起保留，维持“整数条件核资格验证”与“真实模型增益/采用”两类结论的边界。

[derivation]: ../COUPLED_PLASTICITY_DERIVATION.md
[prior-review]: ../COUPLED_PLASTICITY_REVIEW.md
