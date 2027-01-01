# core/src/lib.rs 全文语义审阅
固定85f；blob 3933dff6750ba15fbfeea04e4fb302ffb09dda4a；1–220 连续 EOF；fixed main 同 blob。

L01（3–18）：crate 禁止直接 print_stdout/print_stderr 的 clippy lint；并声明 client、realtime、metadata、session 等模块。这里未运行 clippy，也不把模块声明当模块源码已审。

L02（28、44–55、96–99、119–139、209）：确认 CodexResponsesMetadata、CodexThread、TurnContext、ThreadManager 等导出；prompt_debug 保持 crate 模块可见而 build_prompt_input 以 doc(hidden) 公开；event_mapping 私有模块的 parse_turn_item 公开。这两条接合把本批实际 helper 与生产 API 关联起来，仍不替代调用方状态机。

L03（76、117–118、147–148、193–220）：image_preparation、客户端/ResponseStream/Prompt、费用相关 rollout_budget 等仅声明或重导出；没有模型初始化、推理、训练或NDU费用计算体。已有模块名称不能成为真实媒体模型消费的证据。

信用边界：完整根 facade 计一件；未阅读的声明模块不给任何语义信用。部分模块仅 cfg(test)，不当作已跑测试。0 编译/0 H/0 ref。
