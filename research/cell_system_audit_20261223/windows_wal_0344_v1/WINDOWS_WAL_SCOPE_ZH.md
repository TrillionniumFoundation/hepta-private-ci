# 0344 的原生 Windows WAL 范围与平台状态

2026-12-24 09:13:25 UTC，run 51529838132全部33个job（jobs?per_page=100）为3 success、28 queued、2 skipped。Windows WAL job159275637588成功，其余7个显式Windows作业queued；native-main skipped。此快照不外推后续终态。

完整解码日志明确checkout提交0344d651807de6ec41f0d91bec474e8bea93b807。原命令：

```text
just test --locked --target x86_64-pc-windows-msvc --lib -p codex-hepta-control-plane scope_lane_wal --test-threads 1 --retries 0 --no-tests fail
```

Nextest UUID3ee880f5-c971-4dfa-ab0e-d20cb854ae89；1 binary，7执行/7通过，189按选择范围skip，0retry。报告0.123秒嵌于编译及整个job，不能当整个作业时间或CPU。格式检查与checkout未改动检查均成功。

范围仅为ControlPlane scope_lane_wal恢复。此前修复的Worker/Neuron文件锁回归由其他Windows作业覆盖，不能从WAL七项通过推出它们或整个跨平台CI通过。Linux545带--lib；Stage A583无--lib；各原门独立。

本目录保留工具返回的完整解码日志、全部33 job响应、step原响应及相关原日志行。日志是API解码文本，不冒充原下载zip二进制。没有重新派发或重跑CI。

来源：[run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51529838132)，[job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51529838132/job/159275637588)。
