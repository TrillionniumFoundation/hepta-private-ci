# 实际 owner-fit 工作回执：第二阶段候选

## 1. 身份与当前状态

- 基线：`2bc2d45fb1d138c76a51160e2e8d8b911242f66b`。第一阶段 controlled fit 与 ROOT 的 numeric observer 原始源保留。
- 本阶段只新增真实拟合期间的观测与失败回执；不实现完整 `CellUpdatePortV1`，不接受调用者预训练 artifact 或自填资源成本。
- 八个 Rust 路径的精确 SHA/bytes、五个既有文件前像、三个新路径的正常 404、补丁与独立审阅单独保存。
- 仅源码阅读、文本差分、文件 IO 与摘要计算。没有 AST、导入、编译、测试、格式化、训练或远端执行；工程验收尚未完成。

## 2. 实际调用及失败语义

入口是已由真实 owner 数据冻结的 `FrozenTerminalCellV1::fit_observed_v3`。
它消费私有 plan，并返回私有构造的 `TerminalCellFitAttemptV1`；`into_parts()` 同时取回原始 `Result<Artifact, TerminalCellError>` 和工作回执。
正常错误不被替换成新的成功标记；原 `Ledger / Unsupported / Fit` 错误及其内层信息全部保留。
没有为了回执重试拟合、替换 owner、生成证据 digest 或在失败时交付部分 artifact。

顺序为：启动 Instant → 捕获实际 plan 身份与所需结构单位 → 原控制与时间准入 → 当前 owner 重验 → 原 strict fit 的同一核心 → owner 再重验 → 最后 checkpoint → 捕获 Result → 读取 elapsed。
新 private tracked strict 入口与原 controlled strict 一样先拒绝重复 evidence；随后进入原 tabular 核心，使用相同 qualified sample cap。
已有公开不带观测的两个拟合入口仍走同一核心并传入 None，原算术、验证、排序、摘要、synthetic 与 DENY_ALL 字段未改。
取消和 deadline 仍由同一 `WorkControlV1` 控制；此处不重置 deadline，也没有把多次调用的 max_operations 变成累计扣额。

## 3. “已完成单位”的可验收定义

| 字段 | 只在何时增加 | 不包含什么 |
| --- | --- | --- |
| completed_sample_units | 当前样本的验证、累计值更新和 canonical sample binding 追加全部成功后 | 未完成的当前样本、排序比较、owner IO、字节数、CPU 指令 |
| completed_cell_units | 当前 canonical sensor/action cell 的验证、摘要及输出 Vec push 全部成功后 | 缺失/不足样本的当前 cell、最终整体 artifact hash、发布工作 |
| required_units | 私有实际 plan 的 checked `N + S*A`，溢出保留 None 并拒绝 | 进程总工作量或 CPU 时间 |
| elapsed | 从该入口 Instant 建立到捕获原 Result 的实际 Duration | 之前的数据冻结、Memory await、source acquisition，之后的回执发布 |

两个 counter 在每次真实完整单位结束时更新，不以每 1024/256 单位的稀疏 checkpoint 冒充失败时的精确完成量。
原 core 的有界准入和 private tracker 重置保证 counter 增量不会超过 admitted 样本与 cell 数。
普通错误可能已经完成所有 loop units，例如后置 owner 重验或最后 deadline 失败；此时仍是原错误，不将计数等于 required 判成成功。
当前单元中途已做的部分内部操作不称为“完成单位”，但其耗时仍进入 elapsed。
`elapsed_micros_ceil` 对真实 Duration 向上取整，并以 checked u64 转换拒绝溢出；不把微秒下取整用于预算比较。
不要求耗时严格大于零：钟分辨率可产生零 Duration；这不等于内存已观测为零。
panic、allocator abort、进程强杀不能通过普通 Rust Result 返回该回执；此类失败仍需要外部 owner supervisor 的真实原件。

## 4. working_bytes 保留未知并明确拒绝

现有 `CellUpdateCandidateV1.peak_working_bytes` / `CellUpdateBudgetV1.maximum_working_bytes` 只有数值比较，已读合同没有将它们完整定义为 RSS 或某一种 logical bytes。
本阶段不改既有 public 预算含义，不追加未经来源支持的 RSS 要求，也不把定义缩成单个样本 Vec。

当前源码的完整工作集至少涉及：

- 已持有的 private plan、dataset receipt、每个 StableId/String 的容量；
- strict evidence Vec、stable sample sort 的比较键克隆及实现 scratch；
- BTreeSet/BTreeMap 的节点、索引键和每组 evidence Vec 的容量；
- sample binding、cell digest 临时字节、输出 cells 以及最终 artifact bytes 的同时存活；
- 入口身份克隆和 owner revalidation 可能使用的内部对象。

只统计 `size_of`、元素数量或 payload 长度，不能据此覆盖 opaque 标准库容器节点、allocator 布局、容量与上述重叠阶段。
因此没有写入一个猜测的全量 working-set bound，没有借用 inference-only meter，也没有把进程全局峰值直接归给这次 fit。
回执的私有 `peak_working_bytes` 由当前唯一 producer 固定为 None。
`require_cell_update_memory()` 必须返回 `MemoryUnobserved`；外部不能通过该类型的公共字段构造零值成功回执。
这是该回执成本就绪检查的明确拒绝，不能把该方法存在当成完整 CellUpdatePort 已接通，也不声称已封堵其他调用者自行构造的旧 public Candidate。
未来需先冻结兼容的 working-set 口径及真正覆盖该 fit 区间的观测/保守界，再增加独立受审的 producer；不能把当前 None 回填为零。

## 5. 四个必要集成行为，均待首次工程执行

所有新测试只复用 Bellman 的真实签名、durable ledger、evaluator freeze fixture；不额外编译 Agentd，不新造 owner 权限。
现 crate 没有 pretty_assertions dev dependency；保留其现有 assert_eq 风格，不为偏好扩大依赖。

1. `observed_owner_fit_records_success_without_inventing_memory`：
   两个真实动作样本拟合出的整个 artifact 等于原公开 owner fit，计数为 (2,2)，实际 dataset/generation/artifact 身份一致，ledger 未变、DENY_ALL 保留；用外层 Instant 包含关系核内部耗时，核微秒向上取整及 MemoryUnobserved。
2. `observed_owner_fit_retains_partial_units_and_original_missing_cell_error`：
   只有 canonical abstain 的真实完成 episode，实际 fit 完成一条样本和一个 cell 后遇缺失 read。须保留原 MissingCell 全部错误文本，回执为 (1,1)，而非伪造 (0,0) 或 required=3，ledger 不变。
3. `observed_owner_fit_does_not_count_an_unfinished_cell`：
   两个实际样本但每动作 minimum=2，所有样本完成后首 cell 因不足样本失败。须为 (2,0)，不得把已尝试 cell 计成完成。
4. `observed_owner_fit_reports_zero_completed_units_for_preflight_failures`：
   预算不足、预取消以及真实 owner correction 后的原错误均保留，loop 完成量为 (0,0)；前两次不改 ledger，最后只保留 fixture 主动写入的 correction。

未模拟 fit 中途取消/deadline、OOM、panic 或进程强杀；这四项不能被报告成此类测试已通过。
完整生产源码需 ROOT 单独固定新 source，运行真实 Bellman crate gate；旧 59 pass、当前第一阶段 gate 或源码发表都不覆盖本阶段。
格式化/Clippy 若产生实际 patch，须保留前后原件和 postprocessed 未重新测试的身份边界。

## 6. 仍未闭合的 B1 工作

当前 receipt 来自实际 fit 路径，但不是签名、capability、frontier 消费凭证或完整 CellUpdate proposal。
实际 owner generation、dataset identity 保留，不等于 neuron 更新请求与 owner 的 frontier/credit/mask 检查已完成。
Tabular artifact 的参数语义尚不能任意映射为现有 CellDefinition 的 weights/head mask。
真实 publish/load/use 链已存在；下一步应连接上述真实回执、兼容 memory observer 和 owner 生成的 update binding，保持原授权检查，不引入 caller 自报 artifact/cost 的捷径。
本阶段未改变自然任务质量、NDU 目标、训练收敛、全模态编码解码或 HIA/GPU 资格。
