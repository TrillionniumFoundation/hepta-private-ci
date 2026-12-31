# main b342 合入后的最小 Rust 集成门

**两个请求的门均已闭合：Bellman 130/130 单元测试通过；agentd 的真实 lib-test target 编译与列表生成通过。agentd 在此阶段没有运行单元测试。**

固定合并 head 为 `42b63cadef56d2daf1ea12cbfdb1168d15951467`，tree 为 `e8cbea63b5465b52143710f80c3fc09b6f0e2d76`；upstream main 为 `b342ce4c1e2c0ec5611b2cbdd70e3f44d4b55f4c`。本轮由 HeptaRuntime ROG 使用既有编译缓存执行，项目锁定 Rust 1.96.0 和 ci-test profile。整个 codex-rs 的 10,525 个 tracked 路径均实际存在；Cargo.lock 的 SHA 未变。前后 exact head、六个新增上游 Rust 路径的 SHA 和干净 Git status 已核对。

## 为什么需要这次运行

六个 Bellman Rust 路径在 main `356845a9baea65caa182222b5b336be24eb5802c` 引入；从 356 到 b342 的 codex-rs 差异为空。原 solver 重构为借入共享 counter 的 helper，并新增显式 opt-in moment graph 研究入口。agentd 真实依赖该 crate，因此先前 2b5 的通过结果不能直接升级为本次合并头的结果。

固定 356 的 blocking-ci 和 postmerge-ci run 均 cancelled，未提供可采纳的完整成功门；UPSTREAM_CI.json 保留读取结果。它只描述返回的 job 页及 run 结论，不断言取消前没有执行过任何内部步骤。

## 执行与结果

| 门 | 实际结果 | 含构建耗时 |
|---|---|---:|
| Bellman lib unit suite | 130 PASS，0 skipped；包含新增七项 moment graph 测试 | 13.699 s |
| agentd lib-test 编译和列表 | 编译成功；1 binary，0 tests run，277 skipped | 65.048 s |

Bellman 命令：

```text
just test -p codex-hepta-bellman-operator --lib --locked --retries 0 --cargo-profile ci-test
```

首次 agentd 命令使用 nextest 支持的 --no-run，但项目 scripts/run-nextest.py 固定注入 --no-fail-fast，二者组合在编译前被 CLI 拒绝，exit 2。01_bellman_and_no_run_attempt.json 和原始日志完整保留；其中总 passed=false 指这个首次组合流程，不能抹掉该拒绝，也不否定已经成功的 130 项 Bellman 测试。

未修改源码或 wrapper；第二次使用现成 test-name filter 让真实目标构建、列出所有测试后选择零项：

```text
just test -p codex-hepta-agentd --lib --locked --cargo-profile ci-test --no-tests pass -E 'test(=__hepta_compile_only_gate_42b63cadef56_no_test_selected__)'
```

日志真实记录 Compiling codex-hepta-agentd、完成 ci-test 构建，以及 0 tests across 1 binary / 277 skipped。02_agentd_compile.json 的 exit 0 与成功 durable terminal 回执证明编译门通过；**不能将零个运行测试计作 agentd 测试 PASS**。选择这个入口是为了完成明确要求的编译门并遵守项目 just wrapper，不是替代应运行的 Bellman 测试。

## 证据与边界

- SOURCE.json、两个阶段 JSON：exact source、命令、耗时、退出码和原始日志 SHA。
- DURABLE_JOBS.json：首次组合流程 failed、随后编译恢复 succeeded 的权威终态。
- SUMMARY.json：组合后的结论，区分实际测试与 compile-only。
- logs/：完整原始 stdout/stderr 字节，以固定 mtime gzip 封装；包含首次参数拒绝，空 stdout 也保留。
- MANIFEST.json：本目录发布文件逐 SHA 校验。

没有新增源代码或 wrapper 修改，没有重复已通过的 HCSN 数值测试，也没有在本轮重复 Bellman 已通过的 130 项。此结果证明指定合并头上的单元行为和消费者编译兼容性，不扩大为在线部署、运行时路由 cutover 或 RSI 成立的证据。

