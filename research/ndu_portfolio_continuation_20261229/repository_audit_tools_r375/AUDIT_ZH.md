# 固定源码审计：媒体与工具输出的完整性

本批固定85f378d4738b655294ff3b31647a2817ba87232c，全文6文件、21548字节、659行。固定覆盖 **1361/3898**，剩余2537。不代表最新main全量完成。

| 文件 | 结论 |
|---|---|
| codex-rs/tools/src/image_detail.rs | 全文读取actual image detail实现：Original仅由model_info.supports_image_detail_original准入；unsupported Original/None在normalize中返回None，sanitize将不支持的Original改DEFAULT。该文件不读取/缩放图像像素，不证明encoder保持分辨率或语义；外置tests未读未跑。 |
| codex-rs/tools/src/tool_output.rs | 全文读取ToolOutput及转换。log_output明确有损，MCP日志省略media/encrypted；MCP trait自身code_mode_result删除_meta，通用ResponseInputItem转换分支直接序列化McpToolCallOutput，未在该分支另删_meta。本批未确定其它实现是否可达该通用分支，故仅登记契约差异，不宣称已发生泄漏。通用content→string还丢失媒体类型/detail及encrypted项；不能把log/code-mode字符串当完整训练轨迹。 |
| codex-rs/tools/src/response_history.rs | 全文读取history尾保留和assistant token裁剪及两项内联测试源码；未执行。last-N用户窗口丢弃startup及最后用户之后条目，n=0或无用户清空；assistant OutputText共享approx_token_count预算，其他内容不裁。派生视图不能代替完整conditional-state或完整同次trajectory。 |
| codex-rs/tools/src/mcp_tool.rs | 全文读取MCP spec适配。缺/null properties补空对象；agent-plugin描述截到1000 UTF8边界字节，普通MCP入口不限；输出schema包装content/structuredContent/isError/_meta且required仅content。它不执行返回payload验证或费用/质量校准；外置tests未读未跑。 |
| codex-rs/tools/src/tool_config.rs | 全文读取tool config，request-input模式与功能旗标决定可用性；ZshFork需Unix、四功能旗标、Zsh与两绝对路径均满足，否则Direct；环境数量映射None/Single/Multiple。本文件不实施权限提升或算力配额；外置tests未读未跑。 |
| codex-rs/tools/src/tool_payload.rs | 全文读取Function/ToolSearch/Custom payload枚举。log_payload对Function/Custom保原字符串，对ToolSearch只保query。日志不包含完整search参数状态，不能据此重建完整执行输入。 |

完整原文和各项身份见SOURCE_PACKET.original.json。日志、code-mode投影、UI history和原始权威结果保持各自用途；本批不改模型输入、权限或生产实现，新增测试执行为0。MCP通用转换分支的_meta处理差异需继续核对真实调用可达性后才能评估影响。
