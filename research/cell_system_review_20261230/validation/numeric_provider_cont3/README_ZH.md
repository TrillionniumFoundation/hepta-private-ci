# numeric32 affine provider：真实 Rust 验证

固定基线 `995b8928f27d51a05ace1cfd6d0f97861e640618` 加 16 文件候选包，首次 4 项 affine + 5 项真实桥接测试全部通过。源码、首次规范化 ENOSPC、资源处理及最终 fix/fmt 均有独立记录。

## 已执行的门

| 范围 | 真实结果 |
| --- | --- |
| neuron `test(hcsn_numeric_projected::tests::)` | 4 passed、393 skipped，11.123 秒 |
| worker-host `test(hcsn_numeric_cell::tests::)` | 5 passed、178 skipped，66.296 秒 |
| 首次 scoped fix | 等待共享 Cargo cache 锁后，依赖构建 ENOSPC；exit 101，509.502 秒；16 源 SHA 仍等于被测包 |
| 恢复 scoped fix | 清理本任务已终态作业的 incremental 缓存，`CARGO_INCREMENTAL=0`；exit 0，147.008 秒 |
| 最终 fmt | exit 0，0.519 秒；按 AGENTS 未重跑测试 |

实际测试均经 `just test -p <crate> --lib --locked --retries 0 --cargo-profile ci-test --success-output immediate -E <selector>`。规范化完整命令为 `just fix -p codex-hepta-neuron -p codex-hepta-infer-worker-host --locked --profile ci-test`，然后 `just fmt`。首次被测与规范化字节版本分别留档；不能称它们是相同源码字节。

## 可观察行为与范围

4 项数值测试覆盖完整含 bias 累加和的正负 half-tie、1024 非零权重下 box 边界、非法 shape/极端整数/行 L1 超限拒绝及完整参数和两种 registry profile 的身份绑定。构造器保证每行 abs(bias)+sum(abs(weight))≤Q，Q=2^24；输入处于 [-Q,Q] 时，完整 numerator 和任一部分和绝对值≤Q²=2^48。i128 累加安全，一次 nearest-even 舍入后仍处于 [-Q,Q]。

5 项桥接测试经过真实 Unix grant 请求、既有 FinalUse claim、Assigned owner、control/worker 双 WAL、Cell pending、非恒等 affine、HCSN recurrence 与 witnessed commit。覆盖完成后的精确冷重开重试、错误来源/实际不同权重 provider/缺少普通 owner 的早拒绝、已有双 WAL 结果的迟到恢复与保留成本、真实 issuer 等待中的取消、真实 grant 后 Cell 到期而保留未解决 pending。迟到 pending 恢复仍会执行本地 HCSN decide/commit，只是不重复 affine provider。

issuer、selection、source admission、校准及单调时钟仍是明确 fixture。冷重开在同一测试进程中完成；本轮没有新增子进程恢复资格。HCSN fixture 为 width 4 / one block；此前 width-64 独立 oracle 未重复计数。测试中的 checkpoint 对照来自同一模型直接计算，独立数值 oracle 属于此前单独资格。

## 单次成本观测

正负输入分别记录 provider latency 167/83 µs、process RSS 73,674,752/75,968,512 B、numeric Vec payload 512 B。完整 stdout 保留两个观测。它们不是服务 p95/p99 或性能 SLO；latency 不含完整本地 HCSN/Cell 服务时间，RSS 是进程样本，512 B 是已知数值 payload，均不是峰值 allocator 统计。原始 queue 差为确定性单调时钟 fixture 的 10 µs。外部 prediction 明确固定为零，尚无 learned head 结论。

本轮没有证明生产 Agentd 路由/采用、live Cell split/route CAS、完整 RSI 或整个模型的 HIA 实现。没有重跑此前 HCSN/ingress 测试。

## 证据完整性

3 份阶段结果保留真实命令、退出码和日志身份；DURABLE_JOBS 保留全部终态；CACHE_EVICTION 记录仅清理本任务可重建缓存。首轮 ENOSPC 未被成功重试覆盖。logs/ 保存全部原始 stdout/stderr 的确定性 gzip（包括空日志和基线同步日志），其原始字节数/SHA 单独记录。sources/ 保存两个完整 16 文件包及全部逐文件身份。完整规范化 diff 与词级静态比较另存；静态比较不替代测试。MANIFEST 覆盖自身以外的全部归档文件，并逐文件重新核验。
