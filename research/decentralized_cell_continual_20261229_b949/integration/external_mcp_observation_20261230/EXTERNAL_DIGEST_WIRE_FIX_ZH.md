# 外部 MCP digest wire 的实际编译修复

唯一原运行：source 403ef008873aa0f728e5ba6f09f5d4c7a6066481 / run52900804993 / job163774846522。原日志的首个E0277位于 trajectory_external_mcp.rs 的Document两个Digest32字段；该核心类型没有Serde。parser单元JSON也直接调用了其Serialize。真实Agentd writer的同名Document有同一问题，被前置Neuron错误遮蔽，故一并修正实际写入端。

本补丁父3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707，只改Neuron parser、其已有测试、Agentd external_mcp_replay serializer三个文件。只在此JSON边界使用String；写入调用原Digest32 Display，读取调用原FromStr并将失败映射InvalidWire。固定hepta-types/src/digest.rs blob c85e530f710878c4e0bcaaf58b3e0908a19e5b06已完整核验：恰64字节、仅0–9/a–f，拒绝长度与非规范字符。

不修改Digest32核心、不加Serde实现/feature/依赖，不给opaque capture/Replay增加反序列化构造，不放松原source/owner/Memory purpose/FinalUse/WAL/Cell门。原payload仍先受64KiB总界限；zero digest/错误namespace按原SourceBindingMismatch拒绝，合法格式并不授予权限。

原4顶层parser controls保留。在原格式/容量控制内增加两个字段各9种非法JSON类型/短长/大写/非hex拒绝，保持decode_attempts=1、lifecycle_records_checked=0并保留输入字节费用；原identity控制内另核两字段zero拒绝。测试JSON使用与真实writer相同的原Display。顶层数量仍4，不将内部断言数量记成独立通过数。真实ordinary集成仍须未来固定source实际跑，不以合成JSON制造opaque观察。

原403实际状态：Python编排12/12通过；同源CLI build exit0；parser/external owner/full Native三条Rust命令均编译exit101，没有Rust case执行或通过。最终fix/fmt未执行，源/两锁未变，原POSTPROCESS.patch为0B。原失败与原ZIP/日志另行原文封存，未重跑/未改结论；已知slow-summary后继解析修正不是这次编译错误的原因。

本修复仅源码、静态对照与完整字节/blob读回，0Rust/0新CI。下一批由根代理在统一新源执行原31范围与最终fix/fmt；不能将本提交提前记为通过。
