# 固定隐藏 law：精确数值复用与完成后的选择索引

状态：独立新 profile 的候选源码与首次资格协议；首次科学执行须等待 root 完整发布。这里的覆盖数量是事前固定计划，不是通过结果。原 reference 的源、14 模型首轮结果与原 weighted driver 均保持原字。

## 1. 范围与不可改变的合同

本片实现已审 `vector_dominance_20261225` 第 7 节的第一步：保留完整逻辑枚举，缓存完全相同的纯数值 backup，在全部记录成功生成后才建立查询索引。它没有构建期删枝，没有代理模型、近似相等、降低配额、重新编号或丢弃失败候选。

旧完整 reference 固定在 commit `a83672d2114c7599eccb380174acea756edcc9cc`，manifest `5421ac5fd780467003adc8819ec1d907538a4aff31e810c290a32e907d3eb380`。唯一 driver 仍为 SHA `12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd`。同一请求的固定隐藏 law、共享可见策略、完整可能支持、精确 Fraction 风险与可能路径最大 work 语义完全沿用旧闭包。

新执行 profile 是 `hepta.ndu.fixed-hidden-law.exact-backup-reuse.completed-index.v1`。物理 model_id 保持旧定义；执行身份另外绑定新 source manifest、发布 commit、旧闭包、实际 CPython executable/version、libc 元数据和环境。旧模型身份不被拿来冒充新执行身份。

`compile_reused` 中嵌套的 `reserve` 与 `solve` 来自原始函数。静态比较只归一化四个 ledger/phase 名和一次精确 cache 调用，要求两段 AST 与原源完全一致；原 compile 失败 handler 亦相同。这是明确限定的结构证据，不是整程序或 F64 定理。新增 admission、cache、index、owner 与运行器仍须独立读审和资格。

原每个 child 遍历、每个笛卡尔组合、每次 reserve、每个有正质量的 Fraction 乘法/加法、4096-bit 检查、全部 box/work 检查及 20000 逻辑记录门均保留。风险值变小并不保证分母位长变小，因此本片不跳过这些操作。风险运算在任何 cache 查询之前完成。一个逻辑候选失败仍使整次编译失败，不返回部分最优策略。

## 2. 精确 backup key 与实际调用账

每个 cache 仅属于一次编译，没有进程间持久缓存或跨 owner 共享。key 包含：

- 新执行身份、完整 model_id、原 driver SHA/profile、history/path/action 身份。
- 两个原精确概率的分子/分母与支持位；不是只保存 `float(p)`。
- 八特征、实际 rho/cubic/amplitude、三个 raw 坐标、box 和当前 fee 的 F64 位字。
- 两个名义正概率 child utility 的 F64 位字；名义零槽固定 `None`。

`+0.0` 与 `-0.0` 不合并。两个舍入成同一 float 的稀有概率仍由原 Fraction 区分。whole-model 身份同时绑定所有风险概率、成本因子和完整可能支持；仅仅因为某 child 名义概率为零，不会删除该 child 的风险、work、对象或父组合。

第一次遇到某 history/action 时真实调用一次原 coefficient map，保存其冻结 Coefficients 对象及全部原字。miss 通过一个内部受限 adapter 调用原 `vector_kernel.backup`；adapter 只返回刚得到的同一 Coefficients，并在真正 `implicit_bernoulli` 调用前后分别记账。没有自写新的求根器或替换数值运算顺序。

cache value 保存原冻结 Step、不可变 diagnostic 键值 tuple 和扣费后的 F64 utility。只有原 kernel 返回且扣费后的值位于原 box 内才缓存；每个逻辑候选仍再次经过原 box 检查。hit 返回 diagnostic 的新 dict，无法通过这个返回值改写缓存。失败不缓存，也不自动换算法重试。

账本分开记录 logical backup requests/completed、actual backup attempts/completed、actual kernel attempts/completed、actual coefficient attempts/completed、cache hits/entries。每个 hit 原件明确指向首次成功 miss 的原 logical ordinal。没有发生的 kernel 不算实际调用。日志还保留完整 key、实际 Step、所有逻辑 diagnostic 和全部 Record。减少 actual kernel 次数不表示减少了风险运算、记录数、输出原件或整个程序耗时。

同一进程内的冻结纯 Python/libm 运算、默认舍入环境以及没有外部并发修改，是复用合同。`sys.float_info.rounds` 是被记录的实现元数据，不是对恶意原生代码修改 fenv 的证明。本片没有任意 callback，也没有跨机器复用缓存；普通 Python 对象身份检查不构成抵御任意反射/模块篡改的安全边界。

## 3. 完成后的查询索引

只有全 frontier 成功完成后才建立索引。按 `(-utility, original_ordinal)` 排序，若前面已保留的同 history 记录 s 满足

\[
M^s_k\le M^r_k\quad\forall k,\qquad W_s\le W_r,
\]

则可以从查询索引省略 r。排序已保证 s 的 utility 更大，或者 utility 数值相等且原 ordinal 更小。每项省略有一个实际保留代表的证书；所有原记录、父组合、对象注册和 child 引用仍然存在。

**查询等价。** 对任意逐 law 上界、整数 cap 和可选 minimum utility，若 r 可行，则其代表 s 也可行，并且在原 `_best` 次序中严格优先。因此原最优记录不可能被省略；新索引返回同一个 complete-owner Record 对象。这只优化已经计算完成的查询，不把任何 F64 单调性假设传播到祖先。

`ReusedCompiled` 是显式的新 wrapper，内部是原 `Compiled` 和全部原 `Record`。选择仍由这个唯一 complete owner 签发原 Selection。显式 baseline 即使被索引省略也可执行；`follow_visible` 与 `replace_child` 直接使用旧完整 owner 的现有检查。`replan` 用新索引找到原 winner，继承同一 parent/event、逐 law 承诺和剩余预算后再签发。复制 wrapper、复制 selection、外来 record、错误 parent/event 不被当成原 owner 签发的结果。

索引构建最坏仍是二次比较，完整 frontier 仍可能指数增长。实际比较次数单列；本片不声称已解除可扩展性缺口。由于完整 logical enumeration 没有缩减，原 20000 配额超限仍会失败。新增源/环境准入和构建索引也可能消耗额外时间；外层有限超时是运行失败，不是数学不可行。

## 4. 新资格固定范围

只使用五个新的机制 fixture；不调用旧 `fixtures()`、旧 14 模型入口或旧科学结果。每个新 fixture 在同一冻结进程分别运行原 compile 和新 compile，保存全部逻辑记录与 diagnostic，然后逐位比较。

| Fixture | root 记录 | 全记录 | 原 backup | 新实际 kernel | cache hit |
|---|---:|---:|---:|---:|---:|
| duplicates | 9 | 15 | 9 | 1 | 8 |
| nominal_zero | 9 | 15 | 9 | 2 | 7 |
| two_stage | 16 | 32 | 24 | 3 | 21 |
| costs | 4 | 8 | 4 | 1 | 3 |
| endpoint_one | 3 | 6 | 3 | 1 | 2 |
| 合计（预定） | 41 | 76 | 49 | 8 | 41 |

这些小模型故意具有重复 utility，适合检验 cache；不能外推真实模型 hit rate 或性能。对每个 history，查询资格遍历由各记录精确矩、一个较小正界及一个较大界诱导的完整有限格，再交叉全部合法整数余额以及各 utility、无 utility 下界和超过最大 utility 的下界。逐查询保存原/new ordinal，并要求实际对象 `is` 相同。每个 fixture 的查询原件门固定 20000，超出即失败，不能减少矩阵。

另外固定十个 key probe、十四个 owner/promise 拒绝和五对首次失败：逻辑配额、乘积位长、扣费后 box、whole-model support、正概率 underflow。乘积位长例必须在 coefficient/kernel 前失败；扣费后 box 例必须保留已经完成的实际 kernel 费用且 cache entries 为零。所有五对都要求原异常类别/文本、完整逻辑 counters 相同。两个不同编译的 Record 不作 `is` 比较；同 owner 的 full/index 查询才要求对象身份相同。

本资格只验证复用机制和完整 witness 接线。旧理论的实数单调性、hidden-law 模型准入以及此前 Decimal 参考并没有因此重新运行；不声称新的全域机器单调性、全局连续 NDU 解或自然数据收益。

## 5. 首次执行与原件

完整新源发布后，使用固定 CPython 3.12.16 的实际 executable，禁止 bytecode，四个数值线程变量为 1。运行器先逐 SHA 保存新全部源及旧 19 成员闭包；child 90 秒、外层独立控制 120 秒，唯一一次，不自动重试。输出和 journal create-only，每个原 kernel、逻辑候选及关键断言前均有持久前缀。

外层成功或失败均保存 stdout/stderr、过程 receipt、全目录 manifest 和完整 ZIP。32 MiB 是归档验收门，超限保留完整包并报告失败，不能删原件压缩资格范围。硬杀或磁盘写失败仍可能没有最终 manifest；保留下来的前缀不得标为成功。发生新源错误须保全首次原件、独立修订、重新发布，不能把新结果冒充第一次。
