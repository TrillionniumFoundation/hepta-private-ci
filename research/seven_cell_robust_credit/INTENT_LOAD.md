# 限额下的完整受控 Agentd 处理时间

[冻结计时方式](INTENT_LOAD_PLAN.md) · [测试程序](../../codex-rs/hepta-agentd/tests/mixed_policy.rs) · [受控研究任务](INTENT.md) · [计时](intent_load.py) · [构建比较](intent_compare.json) · [调度预案](INTENT_CPU_PLAN.md) · [调度比较](intent_schedule.json)

最接近四秒目标的是保留检查的二级优化程序，只绑定一个逻辑 CPU。6 批有 5 批按时，1 批为 4.122 秒。不能将 5/6 说成 6/6。这里既没有不可信任务，也没有完整的生产服务验收。每批 16 个连续签收请求，重开进程，初始登记另算一次工作量，全部回执一次性交付。原生数值工作进程[曾能及时响应](STACK.md)，不能替代这个结果。

## 观测

同一组 96 条固定输入，6 种程序和调度条件分别在两种资源范围运行。共 72 批 1,152 次观测，唯一任务仍是 96 个。每组 75 个整组命中。按原始输入和选中策略重构整数记录与 Q32 回执，每批检查内容摘要、顺序和得分。均有 6 个有效批次，常规范围均 6/6 按时。表中每个时间单位为秒。点击限额或常规列查看对应批次。

| 状态 | 限额最短至最长 | 限额中位 | 限额子进程 CPU 中位 | 按时 | 常规中位 |
|---|---|---:|---:|---:|---:|
| 原测试构建 | [14.301–15.200](intent_strict.json) | 14.743 | 3.538 | 0/6 | [2.509](intent_standard.json) |
| 单一依赖优化 | [11.800–12.604](intent_strict_opt.json) | 12.101 | 2.900 | 0/6 | [2.139](intent_standard_opt.json) |
| 整体二级优化 | [5.113–6.801](intent_strict_fullopt.json) | 5.405 | 1.276 | 0/6 | [0.921](intent_standard_fullopt.json) |
| 加线程池设置 | [5.109–5.992](intent_strict_pool.json) | 5.598 | 1.298 | 0/6 | [0.903](intent_standard_pool.json) |
| 加单核亲和性 | [3.777–4.122](intent_strict_affinity.json) | 3.804 | 0.932 | 5/6 | [0.973](intent_standard_affinity.json) |
| 同时设置两者 | [3.700–4.200](intent_strict_both.json) | 4.037 | 0.969 | 3/6 | [0.989](intent_standard_both.json) |

每次限额实读 `cpu.max=25000 100000`、内存上限 2,147,483,648 字节、无交换、256 任务。所有这些组都没有记录到 CPU 突发。最高内存峰值 514,850,816 字节，最高任务数 69。常规范围为 5.5 CPU、13 GiB，也有上限。组间按固定次序执行，后台负载、频率和缓存均可能改变结果。程序摘要能说明对象是否相同，无法单独识别调度的因果效果。

令配额为 $q=25$ 毫秒，周期 $P=100$ 毫秒。在没有累积信用、周期内最多给 $q$ 的理想模型中，任意长度 $T$ 的区间至多接触 $\lceil T/P\rceil+1$ 个周期。因此 4 秒至多分得 1.025 CPU 秒，按周期平均为 1 秒。Linux 可能残留每核带宽片段，真实延迟还包括父进程、I/O、阻塞和计时开销。这个算式是容量诊断，不把 1.025 当作真实内核的精确硬界。最初程序即便只按最便宜的一批算，子进程也消耗 3.465 秒。整体优化相对原程序的逐批限额加速比中位为 2.722。再限定单核时，最慢批子进程 CPU 为 1.016，接近名义容量。只靠工作量平均值无法保证每批尾部。

## 复查与重新测量

用[原环境](INTENT.md)和 Rust 1.96.0，设 `CARGO_PROFILE_DEV_DEBUG=0`、`CARGO_PROFILE_TEST_DEBUG=0` 和 `CARGO_INCREMENTAL=0`。单一依赖构建只设置 `profile.test.package.curve25519-dalek` 的 `opt-level=3`，显式保留调试断言与溢出检查。整体构建从 dev 继承，保留默认功能和测试代码。使用同一个已构建的开发版 Codex 可执行文件作为入口。没有更改签收算法或账本检查。对所有测试均保留完整的 Rust 原测试夹具。

```bash
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/debug/codex"
cargo --config 'profile.signedcheck.inherits="dev"' \
  --config profile.signedcheck.opt-level=2 \
  --config profile.signedcheck.debug-assertions=true \
  --config profile.signedcheck.overflow-checks=true \
  --config profile.signedcheck.incremental=false \
  --config profile.signedcheck.debug=0 \
  --config profile.signedcheck.codegen-units=16 \
  test --profile signedcheck --locked -p codex-hepta-agentd --test mixed_policy --no-run
```

将 `BIN` 设为构建输出的测试程序，`SRC` 指向相同版本的 Rust 测试源，进入本研究目录。`PANEL` 由[输入打包](INTENT.md)产生。下面使用新文件记录亲和性条件。去掉 `taskset` 和其参数得到默认调度。线程池比较另设 `TOKIO_WORKER_THREADS=2 RAYON_NUM_THREADS=1`。常规比较去掉 `systemd-run` 及其范围参数，最后一个参数改为 `standard`。当前耗时应保存在新报告，已有记录只读复核。

```bash
first=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
systemd-run --user --scope --quiet -p CPUQuota=25% -p MemoryMax=2147483648 \
  -p MemorySwapMax=0 -p TasksMax=256 -- taskset --cpu-list "$first" \
  /usr/bin/python3 -B -S intent_load.py "$BIN" "$SRC" "$PANEL" "$NEW" strict
python3 -B -S intent_compare.py "$PANEL" | cmp - intent_compare.json
python3 -B -S intent_schedule.py "$PANEL" | cmp - intent_schedule.json
```
