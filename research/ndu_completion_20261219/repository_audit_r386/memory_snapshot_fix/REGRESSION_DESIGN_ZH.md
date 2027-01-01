# 回归交错与正常门义务（未执行）

## R1：rank / OFFSET 跨页变化

真实前置：独占 StateRuntime；三条非空 stage1_outputs 经真实 claim/success 写入，usage 经实际 API 变为 X4/A3/B2；X 经 mark_thread_memory_mode_polluted 设为不可选；全局 Phase2 job 成功 claim。静止 selector 先取得完整 expected [A,B]（输出按 thread id 排序）。

reader 使用两条独立 pool 指向同一现存 memory/state 文件；state pool 为 min0/max1、保留 SqliteConfig 正常 WAL/foreign key/full synchronous 配置。首次 state after_connect 发 blocked 并等待 release。实际控制流在此之前已 fetch_all 第一页 X,A，因此这个握手固定的是源码实际读点，非独立算法模型或 sleep 猜测。

观察 blocked 后，同一真实 runtime 完成 B,B,B 的 record_stage1_output_usage 并检查 rows=3，再 release。父源码下一页读取当前排序 OFFSET2=A，最终重复 A；候选的 memory snapshot 下一页为 B。用 Stage1Output 的既有 PartialEq/Eq 比较整个 Vec 和每个对象。

## R2：候选 key 与 payload 处于不同版本

沿同一真实握手，在 stage1 job 上重新 claim A 的 source+1 并以 mark_stage1_job_succeeded 写入 replacement。并发写必须在 release 前真正返回成功。候选旧 SELECT snapshot 的 A source/raw/summary 应完整保留；原源码旧 key 的 payload SELECT 找不到旧 source，因此丢 A。另做一次新 selector，检查新 watermark、raw、summary 以及其余完整 B 对象。这还区分“page queries 修了、payload query 未修”。

## R3：future cancellation / 单连接 pool

blocked 后先完成真实 B 增量。abort 正在执行实际 selector 的 Tokio task，await cancelled JoinError，检查测试 gate 的 release.send 已因 receiver drop 失败。随后在同一 max1 memory pool 的 10 秒界内 begin_with("BEGIN IMMEDIATE") 并 rollback；再读 n1 应精确得到旧完整 B 对象。若 memory snapshot 仍被遗忘的 checked-out future 持有，这个 pool 不能增加第二条连接来掩盖泄漏。

本项不判断 rollback 必须通过同一个底层 connection 完成；SQLx 可在错误/取消时关闭连接并建立后继。它只要求 checked-out lease 可恢复、不能把 open transaction 当可用池连接复用。正常运行时生命周期是前件。

## API / scope 接合

- Stage1Output 既有 Debug/Clone/PartialEq/Eq；new sibling 是 memories 子模块，可访问其私有 pool 和 pub(crate) constructor；test_thread_metadata 为 runtime 的 pub(super) 支持，子孙模块合法。
- 本仓 SqliteConfig::open_existing_lazy_durable_evidence_url 接受原 SqlitePoolOptions、保留 after_connect，不新增 disallowed constructor 例外。
- std MutexGuard 在 take() 语句结束即析构；BoxFuture 只捕获 owned oneshot pair，不持有 guard 跨 await。
- SQLx v0.9.0 PoolInner::acquire → connect → callback.await 同一调用 future；min0 不主动建 minimum connection。取消真实 task 因而丢弃该次 callback receiver。
- 每个新增等待/并发写/任务 join 使用10秒测试上限；没有改变生产 deadline 或正常 nextest profile。
- 原40测试完全保留；包括禁用/清理/旧选择baseline/零输入等现有功能。新增源码不把测试定义计作通过。

根代理执行全 codex-state normal test，不以只跑3过滤来替代正常crate门。若编译或实际交错不满足，应保存首轮完整负结果，再做最小源码后继；不得删测试/延长等待追绿。FIX/FMT 后只收最终源差，不再测试。
