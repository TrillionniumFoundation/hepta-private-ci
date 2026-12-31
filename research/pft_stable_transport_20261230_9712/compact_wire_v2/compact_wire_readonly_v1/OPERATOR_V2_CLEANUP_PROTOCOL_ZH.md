# Operator V2 终态补项与继承资格

根代理对 V1 独立静态复核发现：child_once 的异常路径只尝试 kill，没有有界 reap；
正常 wall 路径的 killpg 若发生 ProcessLookupError，也可能跳过终态收取。
这是实际执行前阻断项。V1 源、16 项 binding 资格和 V1 actual freeze 保持原字节，
它们不提供这条未覆盖 cleanup 路径的资格。实际运行必须使用 run_wire_operator_v2.py。

V2 新增 wire_process_cleanup_v2.py，所有拥有 process handle 的退出都从 finally
先观察 terminal；若仍未观察到，尝试一次 SIGKILL，再在 5 秒 / 1000 poll 上限
内通过 wait4(WNOHANG) 收取终态。ProcessLookupError 不等于 terminal 已确认，
仍进入有界 reap。正常 wait loop 已收取终态时不重复等待或发送信号。

wait4 返回调用数与真正 terminal reap 分别计数。child_wait_completed_normally
只在原监控 loop 实际收取终态时置 true，cleanup 不能设置它。
即使异常后 cleanup 得到 exit 0，也不能使 operator 报告科学成功或读取其 public
作为成功结果。仍须原 normal-completion gate 和全部 source/public 检查。
未知终态的完整 child CPU 与 RSS 必须为 JSON null，而非 0；已观察到的
RUSAGE_CHILDREN 差量与累计 RSS 单独保留，不当作未知子树的完整成本。
whole-child wall 包含有界 cleanup。所有输出仍 exclusive，禁止重试实际任务。

只补一次、六项 full-main synthetic mocks：
Popen failure；正常 terminal；monitor exception 后 live kill/reap；
monitor exception 后发现已退出；wall timeout + killpg ProcessLookupError race；
kill refused + bounded reap 仍 unknown。
每个场景的假 child/process/usage 都明确标记为 mock；不运行 runner/codec/NPZ/model，
不重跑旧 16、codec 14 或 ledger 10。normal 场景只验证 operator 的既有成功路径
与新 finally 相容；错误场景验证 public 不被当作已完成科学结果读取。

本补项 qualifier 仅启动一个真实有界“测试进程”，测试内部没有真实科学 child。
完整 CPU/wall/RSS 来自该测试子进程的 wait4，不把六组 mock usage 当作测量。
资格 source 前后必须与 cleanup freeze 完全一致。
V2 combined freeze 同时绑定旧 16 项与此次 6 项，旧文件仅作为继承证据。
