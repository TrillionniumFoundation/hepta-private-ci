# R18 缓存两范数门：完整 Q24 域的独立审阅

**结论：**已读冻结协议、六份源文件、原 Engine A 实现和既有资格材料。在原状态生产的 Q24 witness、私有对象未被篡改、查询保持原二值校验规则的范围内，新增粗门的两个算术分支都实现同一个严格充分条件；粗门接受行与原完整 Decision 相同，未通过行的原方法回退保留 action、proposed、reason 和拒绝集合。未发现该受限契约内的实质算术或委托错误。

本次是独立数学、源码和回执审阅，没有重新执行 gate、state 流、求解器、witness、原生程序或云任务。`audit_receipts.py` 只读取并核对 62 个文件身份、原回执中的整数账目及少量解析范围常量。原执行计数始终归属于作者的已冻结资格运行。

## 1. 固定身份与范围

| 对象 | SHA-256 |
|---|---|
| gate 源冻结 manifest | `8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3` |
| PROTOCOL.md | `f78f29881f059df31ada3dd9295e7d0cb77e96f8b21b98c74d89b5ba0980ba9d` |
| norm_gate.py | `ed89dd3c43a335b9507da5e2000c21b36145361fa2e0adf80ee91ce1d665863e` |
| 作者 PROOF.md | `9484b108899d49cfc8d551f2c3ff17bcf32fed25233430a8c6f0406449acc727` |
| 最终资格 manifest | `f8c6b28d8387c23825f1a9a25b5a66e18cd2df79784d390ad02187443056147f` |
| 作者归档分析 | `dfedaec69b2d44fa0fc7165a4984dca93642a0b4531fefb9ccf828799393adb7` |

审阅的主路径是 `IntegerRidgeState.witness`：先调用未改的 super witness；只有 `profile==q24_exact` 且 `base.use_blas==False` 才包上新缓存。其它数值 profile 和原条件性 BLAS 路径直接返回原对象，未被扩大成新门覆盖的域。

原 profile 为 d∈[1,128]、k∈[2,64]、λ∈[1,10⁶]、活跃行数 N≤10⁶、D=2²⁴、|Qᵢⱼ|≤8D=2²⁷，以及整数二值查询 x。它没有 HIA 小核的 λ=16、每个输出在 ±8D 内或 gap≤2²⁸ 的额外限制。

## 2. 两范数条件为何足够

对已由原状态建立的快照，令

\[
R=GQ-DT,\qquad u_j=\|R_j\|_2^2,\qquad
h=\|x\|_2^2=\sum_i x_i,\qquad m=s_a-s_b,
\]

其中 s=xᵀQ，a 是同一原评分函数的 first-index argmax。对任意实数 v,w，

\[
2(v^2+w^2)-(v-w)^2=(v+w)^2\ge0.
\]

逐坐标相加得到 \(\delta_{ab}=\|R_a-R_b\|_2^2\le2(u_a+u_b)\)。因此

\[
m>0,\quad \lambda^2m^2>2h(u_a+u_b)
\quad\Longrightarrow\quad
m>0,\quad\lambda^2m^2>h\delta_{ab},
\]

正是原门的正间隔条件。等号不能通过；当残差两列互为相反数时，这个平方三角界可以取等号，严格比较不能被容差或非严格比较替代。

它与原精确岭目标的联系也不改变。由于 G≥λI、W=G⁻¹T，有 Q−DW=G⁻¹R，故

\[
|x^T[(Q_a-DW_a)-(Q_b-DW_b)]|
\le\sqrt h\,\sqrt{\delta_{ab}}/\lambda.
\]

正间隔严格越过该误差界时，真实岭分数的对应差仍为正。Q 分数与 R 使用同一 Q24 单位，D 已包含在 R 中，不应在新粗门另添或遗漏一次 D。

这只是原固定特征、受信统计量的数值证书关系；不证明训练样本来源、远端 norm 真实性或真实任务效用。

## 3. 完整 Q24 整数范围

对二值查询，|sⱼ|≤d·2²⁷≤2³⁴，因此任意 gap 的绝对值≤2³⁵，原 int64 减法安全。h≤128。

原 G/T 来源还给出 |Gᵢₗ|≤N+λ、|Tᵢⱼ|≤N。保守地逐项界定真残差：

\[
|R_{ij}|\le d(N+\lambda)2^{27}+ND
\le34,376,515,584,000,000<2^{55}.
\]

故真实 R 仍可存在 int64 中，差残差的绝对值小于 2⁵⁶；但列平方范数可能接近 117 bit，粗门右侧可能需要约 126 bit。**不能把整个 Q24 域的范数、m²λ² 或阈值普遍塞进 u64/i64。**本实现只在证明安全的子分支使用 i64，其余用 Python 任意精度整数。

### 精确建立列范数

令 M=max|Rᵢⱼ|。仅当 `d*M*M≤i64MAX` 时，`_column_norms` 将 R 精确转为 int64 后平方并求和。d≥1 保证每个元素可转入 int64；每个平方及非负部分和都≤dM²≤i64MAX，因此没有乘法或求和溢出。

若这个保守界不通过，逐项 `int(v)*int(v)` 与 Python `sum` 给出精确 u。随后只有实际 max(u)≤i64MAX 才精确转回 int64；所有 u 非负，所以上界检查也覆盖整个值域。保守 dM² 超界、实际列平方和仍可容纳的情形是合法分支，不应直接拒绝或截断。

负残差正确按平方处理；object 残差明确排除浮点/布尔条目。这里的 private helper 接受整数存储类型，并不把任意伪造的 ResidualWitness 扩大为受认证的完整对象。主证明使用原 state 实际生产的带范围和类型不变量的 witness。

## 4. 向量快路径与 isqrt 的严格证明

对非空查询批次，代码先用 Python 整数算

\[
H=\max(1,\max h),\quad U=\max_j u_j,\quad B=4HU.
\]

只有 B≤I=i64MAX 时进入向量路径。H≥1 给出 U≤I/4，所以每个 u 可精确转为 int64，且 `u_a+u_b≤2U` 的加法不会先行溢出。表达式按实际顺序计算的 `2h≤256` 也安全，最终

\[
2h(u_a+u_b)\le4HU=B\le I.
\]

`max(1,hmax)` 不能随意删除：若全部查询为零，而 U 很大，仅用 hmax=0 会把 B 算为 0，错误地允许巨大 norm 的 i64 cast/加法。当前代码没有这个漏洞。

令 r=isqrt(B)，t=r//λ。因为 λ 为正整数，r=λt+q，其中 0≤q<λ。

1. 对整数正 gap m>t，有 mλ≥(t+1)λ≥r+1，而 B<(r+1)²，因此 (mλ)²>B。该分支无需真的计算可能巨大的乘积或平方，就足以通过任一实际 pair bound。
2. 剩余正 gap 满足 1≤m≤t，故 mλ≤tλ≤r≤isqrt(I)=3,037,000,499。此时 NumPy int64 的乘积和平方都安全，再与 pair bound 做严格 `>` 比较即可。
3. 非正 gap 从不被粗门接受；唯一例外是代码最后强制置真的 winner 自身 pair，与原算法跳过自身一致。

这同时覆盖 B=0、λ大于 isqrt(B)、阈值恰取整和严格等号。在大 gap 分支不执行大平方，是证明的一部分，而不是未经验证的溢出优化。

B>I 时，代码把 gap、h、u 都转成 Python int，逐 pair 使用相同的严格不等式。已经计算的 scores/gaps 仍受完整 Q24 的 2³⁴/2³⁵ 界保护。没有截断、浮点 norm、epsilon 或临时借用 HIA 小域。

## 5. 为什么完整 Decision 列表保持不变

| 路径 | 实际行为与必要理由 |
|---|---|
| zero_rhs | 构造时不建 norm；decide 一开始完整委托原对象，保留其 action=0 覆盖、可能非零的 proposed 和原 reason。 |
| 正 gap 全部通过粗门 | 两范数蕴含原每一 pair 条件，直接构造同一个 `Decision(a,a,residual_certified)`。 |
| 任一粗 pair 失败 | 把整行交给原 `base.decide`；没有把粗门失败变成新的最终拒绝。 |
| 非自身 tie | m=0 在两分支都不通过粗门，完全委托原 first-index 与零差残差政策。 |
| h=0 | 二值零行的所有 scores 为 0，k≥2 保证至少一个非自身 tie，因而一定回退；原零查询行为保留。 |
| 空批次 | 在访问 h.max() 之前委托原方法，返回相同空列表。 |
| 无效查询 | zero_rhs 原委托或同一 `_binary_rows` 校验先执行，保留原异常种类和消息。 |

粗门有意不使用原方法所有的 tie 接受条件。例如两个大残差列完全相同，原差残差可为 0，但 2(u_a+u_b) 仍很大；这个松弛会增加回退成本，不会丢失原来的接受。

`unresolved=np.flatnonzero(~accepted)` 按原行序收集失败行；原方法返回的完整 Decision 被逐项放回对应原位置。subset 执行能改变原 cache 的建立次序和采用的整数分支，却不改变数学谓词：原 winner-keyed cache 仅存该快照的精确差范数；原按组 hmax 选择的快/慢分支都是同一逐行判据的等价实现。

因此相同快照与查询的 action、proposed、reason、拒绝集合全部保持。外围原 RLS 不确定行的再次求解/回退也据此保持。该结论不声称 Direct 与 RLS 对所有数据都天然相等；它比较的是新门与同一原 witness/候选路径，历史 R16 数组一致是这次既有面板上的额外核验。

## 6. 缓存的对象、版本与信任范围

u 直接取自该 base 的实际 residual，建立为只读数组，与该 wrapper 持有的 base 对象同寿命。没有按裸 version 整数建立跨对象公共 cache；不同状态更新、候选、D 或 refit 会生产不同 base。原 witness 的 Q/R 是独立复制、只读的快照；公开诊断副本与后续 state.add/remove 不改变它们。

所以保留旧 wrapper 仍表示旧 Q/R/version 的数学计算，不代表当前部署权限。该绑定依赖正常 private-object 使用：任意重写 wrapper 的 `_base/_u/_u_max`、修改私有数组或直接伪造内部对象，不在原数值接口契约内。Python 只读标记和私有命名不是恶意 Cell 隔离、签名、owner currentness 或 withdrawal 授权边界。

先前残差/范数认证组件如果将来被接入，需要自己的可信 G/T、承诺、随机性、完整风险账本与 owner 生命周期；本地缓存没有自动完成该跨 Cell 接入。

## 7. 完整成本和已有执行的解释

每个非 zero_rhs witness 预建所有列范数，可能使只查询很少行或大量 fallback 的快照更贵。所有 ties、大 common-mode 残差及空批次也可能无法摊销新增缓存。粗门失败后，原 decide 再次验证和计算 scores；这是实际重复成本，不能从账目删除。

源码将 norm 建立、精确 cast 和分配留在 witness 外层计时内；validation、scores、粗门、subset 分配及原 fallback 留在 decision 外层计时内。DETAIL_CPU_NS 是嵌套子计时，不能再次加进总成本。资格中的 ShadowWitness 又完整调用一次原方法，既多做工作，也可能建立原内部 cache；因此本次带 shadow 的时钟不能成为性能 arm。

`norm_cache_python_storage_bytes_peak` 在源码中取最大的单个新缓存估计，并非所有同时活跃 cache 总量或 RSS。作者 README/analysis 已明确这一点；416 B 是此面板最大单缓存估计，其中 norm 数据区为 27×8=216 B。对象估计也不是唯一可达对象的精确堆测量。

下列数来自已冻结的作者资格记录，本审阅对源/归档 SHA 和记录间的对应关系做了只读核对，没有重新执行其样本或逐元素 NPZ 比较：

- 521 个合成快照、29,605 个查询、60,517 次 pair 蕴含核验，0 个完整 Decision 分歧。合成 R 不保证来自真实拟合状态，这部分检查数值方法的蕴含/等价。
- 原 108 个 Fraction 系统：2,996 个决定，2,806 接受、190 拒绝，0 错误接受；该独立精确有理数 oracle 仍是有限系统核验。
- 四条完整流，124,877 个 shadow 决定一致；12 数组共 374,568 个元素的原作者归档核验为 0 差异，352 次原状态重建保留。batch8 的原 15 个拒绝、batch256 的原 6 个拒绝都保留。
- 作者外层完整 child CPU 54.520452 秒、wall 55.978157372 秒，包含上述额外正确性工作；没有性能比较。

源、协议、qualification 和作者归档分析均保持旧开发面板的身份，没有新增真实用户数据、泛化样本或 useful-work 净效用。数学等价性与历史一致性支持这个局部优化进入另行冻结的完整性能对照；它们不直接证明提速、降低总体训练成本或自发形成 foundation model。

## 8. 本次独立交付

`AUDIT.json` 绑定所有读到的文件 SHA、作者计数交叉核对和完整 Q24 标量上界；reviewer gate/state/solve/native/cloud 调用计数均为 0。`SOURCE_MANIFEST.json` 固定审阅协议与只读核验脚本。v2 新源码的逐项证明单列在 `VECTOR_V2_APPENDIX.zh-CN.md`，没有覆盖或改写原 v1 审阅。
