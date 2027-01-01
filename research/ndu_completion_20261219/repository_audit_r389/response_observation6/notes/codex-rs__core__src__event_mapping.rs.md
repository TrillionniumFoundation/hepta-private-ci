# event_mapping.rs 全文语义审阅
固定85f；blob 7682c219eb8ba0ce66b304a72ae6aca864915dcd；1–259 连续 EOF；本轮 fixed main 同 blob。

E01（40–95）：contextual developer 判别按已列 wrapper 前缀，并用 str::get(..prefix.len()) 后再 ASCII 忽略大小写比较；非字符边界返回 None，不构成直接 UTF-8 切片 panic。user contextual 判别是任意 fragment 为真即整体为 contextual，不能脱离实际 caller 把该策略宣告内容丢失。

E02（97–146）：parse_user_message 遇 contextual 整体返回 None；其余 InputText 原样克隆，只有与 InputImage/InputAudio 相邻的已识别开闭标签被省略。InputImage 的 URL/detail、InputAudio 的 URL 转为相应 UserInput；OutputText 仅 warn。此代码映射已存 typed 内容，没有读取图片/音频文件、解码像素/波形、运行 encoder、HCSN 或 NDU。

E03（148–177）：assistant 的 InputText/OutputText 合为 AgentMessageContent::Text，其余内容 warn；已有 id 保留，缺失时新 UUID。memory_citation/delivery 置 None。不能由此推导实际图像/音频生成或跨重放稳定 ID 保证。

E04（179–255）：parse_turn_item 对 user 先尝试可见 hook prompt，再 user message；assistant、reasoning、web-search、image-generation 分支各产生明确 TurnItem，system/其他类型返回 None。Reasoning summary 与 raw content 分别收集；WebSearch action 缺失时为 Other 且结果 None；ImageGeneration 需要 Some(id)，克隆 status/revised_prompt/result，并令 saved_path=None。它保留已有生成结果字段，不负责生成或写文件。

E05（core/src/lib.rs 119、209）：该实现经 codex_core::parse_turn_item 公开导出，确有生产可调用入口；本文件本身未包含 app-server 发送/完成状态机，后续需全文接 bespoke_event_handling/turn_processor。不能把“有导出”替代真实发送链证明。

资格范围：257–259 只声明外置 event_mapping_tests.rs；本批没有读取/执行该测试文件。全文包含媒体 URL 与类型的真实消费，但不构成自然媒体字节→NN 初态的证据，与研究初态 adapter 的资格分开。
