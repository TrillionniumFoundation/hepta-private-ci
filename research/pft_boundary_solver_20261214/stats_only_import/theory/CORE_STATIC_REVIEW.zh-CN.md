# 新 SDD 类型与共享 ridge 核心：执行前独立数值审阅

审阅阶段：尚未执行本次新原生 binary。具体源 SHA 见 `CORE_STATIC_REVIEW_SOURCE.json`，仅代表该静态源状态；后续执行/格式化阶段需要自己的 source identity。本审阅未改实现代码、未运行或扩展测试。

## 审阅结论

逐行检查 `head_sdd_moments.rs`、`head_ridge.rs` 的共享私有 view 改动、显式 exports、新 example 和 7 项单测源码，未发现阻止当前受限数值语义采用的实质问题。完整一般 PSD、联合整数样本存在性、source truth 和 owner allocation 不在该类型的证明范围内；源码文档明确保留这些区分。

### 接收门

contract 先经过已有 digest 验证，feature 数不超过 64、动作数不超过 16。sample ID 数限制为 1..65536，内部非零且去重。matrix/RHS 长度分别必须是 r² 和 r×actions，RHS 保持 action-major。

所有矩阵值先使用 `unsigned_abs` 对正幅度 cap 比较，因此 `i128::MIN` 先被拒绝，之后 off-diagonal 的 `checked_abs` 不会把最小有符号值转成负数。一般 feature cap 是 nM²，任何 bias-cross 的 cap 是 nMQ；bias/bias 另有精确 nQ² 检查，所以该项使用较松 nMQ 上限不会产生缺口。bias-cross 与 bias RHS 的 Q 整除条件正确。

精确对称性和逐行 nonnegative margin 对应 THEORY 的平方和证明。weak SDD 的零 margin 被允许，这是 PSD 退化的正确语义；正 d 保证后续强凸。先验幅度限制给 off-diagonal sum ≤2^76；入门后 sum-abs row ≤2^71。residual 与其 numerator 的 i128 上界分别严格小于 2^101、2^108，d×prior 的未单独 checked 乘法也在此域内安全。即使保留 checked arithmetic 返回错误，证明不依赖某次实包数据恰好较小。

### 合并与类型边界

新类型字段全部私有，getter 返回共享引用。`merge_exact` 要求 contract 完全相同、ID 集不相交、合并 n 不超上限，逐项 checked-add 后再次调用完整接收门。相同 canonical 坐标下的 SDD cone、逐坐标幅度 cap、bias equality 和整除均对这种合并闭合。它没有悄悄执行一般换基、action 重排或 regularizer 调整。

新的 `hepta.head-moments.sdd-declared.q48.v1` domain 将数值声明身份与 `from_rows` 统计身份区分。两个 public compile wrapper 只把各自 checked 类型接入私有 `RidgeMoments` view；没有开放一个让任意 slice 绕过 PSD 前提的 public trait 或 unchecked constructor。共享因子分解、候选舍入、精确残差、prior/objective binding、参数范围与变化预算的逻辑保持同一条路径。

本类型有意不检查 rank≤n、range(B)⊆range(G)、整数 row realization。因此它接受某些无法对应同一有限样本集的强凸二次型声明；这与文档一致。它不能作为 `HeadStatisticsV1::from_rows` 的替代证明，也不能让调用者把“declared sample IDs”说成已认证真实采样。

### 新 example

6 个 Deserialize struct 均拒绝未知字段，输入有限制为 16 MiB，shard 数为 1..256 且 packet 摘要个数必须一致。sample IDs、moments 和已有 CellHead/contract 验证被复用；moment decimal 要求 canonical 表示。每片先构造新类型，再 merge，再进入共享 compiler，未接收 sample rows、generator seed 或 probes，未自动采用候选。

provenance 的 Rust 层只检查摘要格式、非零、packet 唯一并回显；它不读原始 packet。这是受限 research example 的明示范围。原包 SHA、source/common/candidate/affine 关系由另行冻结的 Python prepare 核验，并通过 request SHA 绑定本次输入。不能把这条分层关联写成 Rust 自己认证了 source。

### 固定单测的数值含义

两行源为 feature (-Q,Q)，target (-Q,3Q)，prior (Q/2,-Q/2)，lambda=1 时，精确 action 参数为 (5Q/4,Q/4)，原/新路径完整候选应一致且 statistics digest 不同。把 feature Gram 增加 4Q² 后，参数变为 (5Q/8,Q/4)：新矩阵仍可通过数值门，但不应再被认为是原样本的真实统计，这个反例体现来源边界。

另外的测试覆盖 weak-SDD 单片合并、duplicate/contract mismatch、幅度/形状/bias/MIN/非对称/非 SDD 拒绝、真实 PSD 而非 SDD 的合法样本拒绝，以及 n=1 但 rank=2 的无法实现声明仍可作为数值二次型接受。上述手算与断言一致；本文件不声称测试已运行成功。

## 后续执行所需证据

新 fixed fixture 已在 `stats_only_import/` 中单独生成：只有真实两片 canonical stats/IDs 和同一 prior/budget。实际 native 记录应绑定 commit、编译源、binary、输入 SHA，保存 baseline 与两个新 gate 拒绝的完整输出。需要返回候选全对象等于此前实际 row-witness native 输出，并独立复核新声明摘要、每片/合并 margin、整数残差和 Fraction 参数误差。上述实际执行结果在本静态审阅时尚未收到。
