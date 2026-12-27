# CJ04 V11 后的实际资格边界

最后一次 combined full 原 job `1a2a5cf24ef-d253-175ae` 实际 cancelled=true、exit=-15、timed_out=false，完整/durable 输出；创建至终态的原时间间隔 851.473 秒。没有重启、续期或改源。

原分段定向链仍为 Neuron 5 + Worker 2 + Agentd 5 = 12 项真实通过，绑定各自原命令/源码/JUnit。V7/V9/V11 三次 combined full 取消均未观测到新 Nextest run 或测试结果。V11完整stderr为88,201B，SHA256 `63f9c36c6118d98a462c83d579eead5a6f133942e43335a4b4129bcaa549b0fe`；配置JUnit、本stage COMMAND/JUnit/GATE/RESULT均不存在。不能用缓存、编译warning或旧定向报告代替full通过。

本CJ04切片的原生HIA/MEM gate、scoped fix、最终fmt都未启动。当前结论是完整ordinary资格未闭合，不是测试已证明生产缺陷，也不是完整验收通过。

只读诊断 `ORDINARY_FULL_CANCEL_DIAGNOSIS_V11/RESULT.json` 为12543B，SHA256 `603a4185d41852bf10c63b71847e417f65b8c2b17d5830341494da336722a3f7`：观测时原PID/PGID无残留，36候选/95guard/11137materialized源及工具同原，source snapshot仍 `cffd7e25c6113ee1d2fdf53e1a9e06e72f52404199a51f03bf5908e063b13f6d`。这是artifact/source检查，不是新测试通过。

exact-unit journal 原显示 CPU14min24.185s、wall14min15.173s、8G memory peak、1.5M swap peak，保留原单位与精度，不与runtime interval偷换。cancel-request只含job_id、launch_nonce、at_unix_ms。进一步唯一system-journal查询限1798078145–1798079058秒及exact job/PID1543637/1543638；job `1a2a5df433f-d253-17742` 实际exit1、stdout0/stderr0、complete/durable，未返回匹配记录。没有进一步扩日志、权限或查询。取消者/资源机制仍UNKNOWN，不能由8G显示值推断OOM，也不能由无返回记录排除未观测事件。

原deadline仍为CLOCK_MONOTONIC `1606249480746203`，SESSION字节/哈希不变。诊断采样余448.945258117秒仅为原读数；遵守最后一次约定，不再重启或添加预算。

所有取消原目录、V9首次诊断FAIL、V9 R2、V11诊断均保留。增量归档只复用已逐字节核对的旧包成员，并提供明确内容来源映射；映射是字节复用，不是复用旧执行归属或旧测试结果。没有补写原作业PASS/JUnit，没有本代理Git commit/ref更新。
