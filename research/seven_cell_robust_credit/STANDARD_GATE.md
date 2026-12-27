# 五进程重启测试的同名用例与不同候选

[标准门任务](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52124931418/job/161178170618) · [归档](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52124931418/artifacts/17999448875) · [复核](standard_gate.py) · [摘要](standard_gate.json)

**原标准门仍失败。** GitHub 的控制提交 03adb4ae 在 9f1ae428 上组装候选，归档带有 17 个最终 Rust 文件。准备与结束时的补丁摘要相同，受保护文件未改变。CLI 构建成功，Agentd 包测试退出码 100。按测试二进制及完整函数名关联 JUnit 与 nextest 标准错误记录，331 个实际执行用例中 330 通过、1 失败，另跳过 6 项。归档中 THIRD_GATE_OBSERVATIONS 描述早先候选，不能用它的 35 项失败替换本次结果。

失败函数为 `five_real_agents_survive_daemon_restart_and_isolate_one_agent_release_changes`。五个进程中，第四个经历停止和重启。程序已等到它报告健康，并且直连获得相同进程号。之后为其他操作取同伴基线时，该进程的监督快照显示 Running、active、healthy=false，启动代号 5，运行代号 6。紧接着的独立请求读到同一进程号，promotion_ready 与 ready 为真，fenced 为假。诊断记录可以确认同一进程在相邻读取中的差异，不能重建先前健康探测的返回值。

## 为什么保留失败

在[签名准入树](SIGNED_RUN.md)中复核以下位置。这里描述本研究树的实现，不能从同名测试推出上游代码逐字一致。

- [集成测试](../../codex-rs/hepta-agentd/tests/supervisord_product_e2e.rs)的 wait_for_release 与 peer_baseline 是两个观测。后者逐个读快照，第一次不健康立即失败。[诊断](../../codex-rs/hepta-agentd/tests/support/supervisord_health_diagnostics.rs)另发请求，单独给出一秒上限。
- [Unix 探测](../../codex-rs/hepta-supervisor/src/unix.rs)每次完成后间隔 50 毫秒，读、写超时各 200 毫秒。通信失败、响应不完整、身份字段不符、就绪字段不符均可能得到 false。Running 的当前代号需等于启动代号加一。这里的 5 与 6 本身符合该关系。
- [监督周期](../../codex-rs/hepta-supervisor/src/tick.rs)在检查前清除旧的健康值，[运行态](../../codex-rs/hepta-supervisor/src/unix_process.rs)从异步探测缓存取值。先前超时与真实短暂无响应都能产生现有两次读数。原始记录不足以区分。保留首次失败，不延长时限、不重试改分，也不沿用旧的健康位。

## 与本分支的关系

用 Pocket4 从 GitHub 归档读取失败证据，ROG 按同一份索引和 [872e2ba4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/872e2ba46054a1bb16c5161ac213467579e8a903) 的实际源码与运行日志比较。上游全部 331 个名字都在研究树的 462 个通过用例中，另有 131 个。相同名称不能保证相同测试语义。上游 17 个归档文件中有 10 个与研究树不同，另有构建配置和运行环境差异。研究树通过不能覆盖原门的失败。下一项验证要保存每次探测的开始与结束、响应类别、对应监督周期和进程身份，复现同一时间关系，同时保留对租约、隔离与状态变更的原有断言。

复核时向脚本传入未解压的原始归档。ROG 额外提供本地签名树的完整测试日志，脚本按提交读出各源文件。只核对归档时省略第二个选项。

~~~bash
python3 -B standard_gate.py "$ZIP" --signed-log "$LOGDIR/signed21Full.txt"
~~~
