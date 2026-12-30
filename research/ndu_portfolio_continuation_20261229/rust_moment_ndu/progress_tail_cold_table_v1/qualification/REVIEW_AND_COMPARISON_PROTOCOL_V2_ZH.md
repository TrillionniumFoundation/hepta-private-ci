# 新冷表核源审与后继比较协议 V1

## 当前许可

本候选只做源码、逐字依赖核验和静态审阅；0 imports / 0 compile / 0 native / 0 model / 0 reference roots。未经 root 对完整独立资格和执行包装再批准，不运行以下预声明项目。源码与旧实际原件隔离，runtime 保持唯一 Cargo/原生执行者和 Git writer。

源分组：
1. solver 类型、共享计数、域扫描与完整 DP（208行）。
2. cold cubic、向外算术与尾系数缓存（240行）。
3. 原 probe 的机械适配和固定诊断（140行），显式新 stdout schema；旧消费者不直接兼容。
数学稿、协议、依赖身份为独立文档组。每组少于500行。

## 原件与集成

原 qualified `progress_tail_input.rs`、`progress_tail_numeric.rs`、`moment_ndu.rs`、`moment_ndu_range_v2.rs`、`work_control.rs`、crate manifest/lib 与原实际A输入/输出必须按独立清单逐字冻结。原文件不修改；两个 path module 在新父模块下复用。仅新 candidate 的 lib 增加 `mod progress_tail_table_ndu;` 和该模块四公开项导出：
ProgressTailTableStatsV1、ProgressTailTableErrorV1、ProgressTailTablePlanV1、
solve_progress_tail_table_ndu_tsv_controlled_v1。
实际集成 diff 与最终完整依赖 freeze 在 just fmt 后另审；当前不声明已编译。

新 example 无参数、stdin≤2MiB、stdout≤8MiB、内部30s/1e7，全部执行权DENY_ALL。返回 HEPTA_PROGRESS_TAIL_TABLE_NDU_RESULT_V1 完整数值 TSV；TABLE 和 stderr COLD_TABLE_V1 按顺序为 enabled/grid_roots/exact_zero_nodes/coefficient_windows/interpolated/fallback/window_rejections/geometric_rows/cached_tail_lookups/cold_started/cold_operations/domain/grid_first/remainder_bound。成功的两项 cold 计数来自同 counter；失败未完成为 None。独立新 codec 必须核所有新统计恒等式，禁止改旧 NUMERIC 以骗过旧 codec。失败包含原 kind、共享 completed、原 numeric stats 与新 table stats。诊断计数在相关 primitive 尝试前增加，失败时可能包含未完成的根/项；它不是成功操作计数。成功返回但 root_gate=0 仍是科学失败。

## 后继源码必须实现的资格

后继 Rust tests/独立 qualifier 均须另写、冻结、源审后才允许执行。固定科学集合不依据结果改变：
- 沿原 macro 39 有效+24拒绝输入的精确 bytes；原核不重跑，原85 Fraction/87 Decimal参考及源身份保留。新的所选策略必须用独立完整目标参考核，不仅比较旧最优值；新参考计数若因选择变更须在执行前冻结。
- 专门覆盖新冷表：λ=0退化、horizon0、网格不足4点、余项profile门、四节点中央/外侧、exact-zero节点、窗口越界/宽区间回退、带负差商、较高负域、每种预算拒绝、显式预取消、cold run之间不能复用表。
- 区间含义检查要覆盖原子真实根、整个rhs区间和全policy传播；既有非线性根参考独立于本插值式。根残差诊断不能代替严格包围。Decimal高精参考仅是独立数值风险验证，不重新命名为全浮点证明。
- 同一个 counter 的小 cap 失败须实际保留 triggered tick 与部分 cold stats；不返回部分计划。超时/失败原 stdout/stderr/回执都先保存。
- 所有源输入前后 hash；cold table stats、fallback、root gap、完整原始 TSV 全保存。旧39+24结果不能改写为本新核通过。

## 固定模型比较与完整费用

同一资格中旧三 holding 图的唯一新调用结果供比较复用，不再重调；另预声明一次新核处理原完整 actual four-modal 图，来源 bytes/hash 必须先 seal；不重跑旧核或模型。四图都保留，不只选择有收益者；全部是已观察 development 模型。原限制仍30s/1e7/原graph caps，外层整树硬限由新wrapper再审，不在本协议推定云沙箱。

记录：冷 table construction 工作、查询/回退工作诊断、总W、root与所选policy区间、完整policy选择、四轴可行性、真实 wall/RSS、宿主 source/input校验与构图/解析/序列化时间。W=0只表示无此原生工作单位，不表示没有其他规划成本。table节点/系数/cache从本次输入和profile冷建；不读取旧最优解或参考根作部署oracle。

完整声明目标按本次J区间与本次W，保留 c0=10000000/1e10、W/1e10 规则及原单次outer g。与已冻结实际 baseline 的同目标区间比较，所有扣费的先后/边界一致。可用已审逆函数导数界做外层比较，或另审离线独立审计；不能免费重用未声明的求解成本。报告数值包围与全费用优势两个独立结果，不把减少W当作保证净优势。

416211只是旧同目标精确整数门槛的开发观察；不以 W≤416211 或正收益作为“资格通过”条件。完整精度、身份和可行性是科学正确性门；收益可能为负。若新所选路径与旧A不同，不能将旧decoder轨迹或旧A较窄价值区间冒称新路径实证。真实新控制器/模型执行须另行 source+identity+resource gate。

## 固定不改项

h=1/64，local remainder admission≤1e−10，完整root gap≤1e−8，30s/1e7，37层原full图/H36/2478状态/10259含宏边，原四预算/损失/holding/setup定义不变。不提高门限救失败，不删除慢例/不利结果，不在本阶段训练，不把 β在确定性图中无效的结果推广至随机组合。第一次真实失败也属于原件，修订需新版本而非覆盖。
