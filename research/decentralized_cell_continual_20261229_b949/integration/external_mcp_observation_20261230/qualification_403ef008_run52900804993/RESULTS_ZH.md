# 403ef008 唯一外部 MCP 资格：原始失败归档

Source403ef008873aa0f728e5ba6f09f5d4c7a6066481，tree0386fc8fcef0e790f3a600db5624821a6f9ee01c，唯一父3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707。真实push run52900804993 / job163774846522 / attempt1，最终completed/failure，2026-12-31T04:48:48Z更新；没有rerun。

原artifact18304781546 ZIP51,212B，SHA256 7fb1e790429843266ede73d53542e4a027f28a0157c2af9b59e442c92f6b2eb6与GitHub原digest一致。27成员全保留并保留ZIP。JOB_LOG.decoded.txt是连接器完整解码joblog，不冒称未解码字节。API终态、source/锁/CLI及全部阶段原回执一并保存。

| 阶段 | 实际结果 | 实际Rust case | 耗时秒 |
| --- | --- | --- | --- |
| Python控制 | 12/12通过、exit0 | 不属于Rust | 0.368173033 |
| 01 parser | 编译exit101 | 0执行 | 20.660145077 |
| 02 同源CLI | build exit0 | build不是case通过 | 511.111792147 |
| 03 external owner | 编译exit101 | 0执行 | 282.658304756 |
| 04 完整Native | 编译exit101 | 0执行 | 4.753243118 |

计划4+4+18=26 Rust cases没有执行，不能用CLI/Python成功替代。三条Rust命令均实际调用，未开始的cases不计failed/skipped或通过。

首错04:35:20Z：Neuron trajectory_external_mcp.rs:76/77 的Document两个Digest32字段derive Deserialize，但核心类型无Serde；单元JSON也依赖Serialize。parser报告7编译错误，后两条各5个同类生产错误。错误日志完整保留。Agentd writer同类问题是后续静态核查确认，不能称本次编译已到该writer。

最终just fix/just fmt未执行；原POSTPROCESS_NOT_STARTED保留all_named_components_and_build_must_pass门，POSTPROCESS.patch为0B。两锁及源前后不变。同源CLI563,576,608B / SHA256 f6bccc0e095941cceb084868bdd6b092c4965921b5de90300084f959dba4e28d，两个后验binary记录一致。保留身份回执，不包含大型可执行本体。

最小wire修复9d8e62511fc930a7f88da7ac15273ad2d3ae48f8仍待Rust资格；model-only测试修复d801和slow-summary解析修复均为独立后继，未写回本source。本次尚无完整nextest run，未触发已知slow-summary门；旧CI11失败不被覆盖。后继需新固定source资格。本目录只原文保存attempt1，未创建新执行/科学工作。
