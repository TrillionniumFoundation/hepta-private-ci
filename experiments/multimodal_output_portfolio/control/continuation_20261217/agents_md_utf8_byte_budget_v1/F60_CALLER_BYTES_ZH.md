# F60-01补充：实际消费者与字节单位

## 已证实的代码链

所有源码均固定于9b849ab60cb26677831b3fcac409317093e9585e，属于本批或已接受旧源；无项目执行。

|阶段|确切源与范围|实际语义|
|---|---|---|
|会话启动|session/session.rs，c96cadf1d2300b2bffe807e5f4f89acece375e4e，1286–1319|建立AgentsMdManager，针对resolved environments调用refresh，并传播该返回错误。|
|每个step捕获|session/mod.rs，5bdd0b54c0ac7c1ca98edbfaf901630df7528545，3617–3711|刷新选定环境的指令，再get_loaded放入同一StepContext；不是仅供UI展示的副本。|
|发现及缓存|agents_md_manager.rs，7117fd8f6dac68ab7fe68a56339c15eb61f7cb1f，1–85|缓存键含环境selection/trust/windows sandbox；调用load_project_instructions，成功后存Arc。|
|预算分配|agents_md.rs，1cbbc5bfcf1f4d0af5a26661a16cce85e6bc7609，55–129|project_doc_max_bytes按环境共享；每条实际entry.contents.len()扣剩余。host user instructions先单独进入LoadedAgentsMd。|
|正文产生|同源137–199|先截原Vec到remaining，再from_utf8_lossy，push字符串后只扣data.len()；此处raw bytes与emitted UTF-8 bytes可能不同。|
|组装正文|同源359–454|text()附加legacy分隔或环境标签，contextual_user_fragment保留最终text和可选directory。|
|step world state|session/world_state.rs，af01e0da3e551c0fede5584ddf352ab5b698fcb0，145|实际加入AgentsMdState::new(step_context.loaded_agents_md)。|
|上下文差分|context/world_state/agents_md.rs，1b9a1680106fe2bbf88ab1bb7d74eccb0c2bac25，1–84|按snapshot差分呈现，必要时另加替换/移除说明。|
|消息包装|context/user_instructions.rs，f75cb24d577c2fc46f4c9a16fa1fe65f3715eac8，1–35|user角色、agents_md.instructions kind、directory与INSTRUCTIONS标记和换行。|
|进入历史|session/mod.rs，3522–3554|同一step生成world state和diff，merge_contextual_fragments后record_conversation_items，并保存对应world-state patch。|

上述调用链证明该内容预算直接影响模型可见上下文，不只是报告字段。它仍然不是整个prompt的字节上限：host instructions、分隔符、环境标签、replacement notice和消息包装均有各自位置。更不能直接把UTF-8字节换成模型token数、媒体tensor字节或设备内存。

## 对最小修复的约束

F60原设计8920a9b46c92f81dc85c3f193d73ec904c578b2a仍不覆盖：应在read_agents_md产生最终字符串后按UTF-8完整字符边界限制其内容字节，并扣实际加入的text.len()；上层已经在entry加入后再扣账，不能补救该次超额。保持host文本、分隔符、搜索顺序、信任/环境读取规则和原cap，不把修复扩大成整个prompt重写。

当前追加证据没有确认ExecutorFileSystem::read_file默认I/O读取上限，故不附带I/O内存上限结论。原正文修复可用普通合法Unicode边界、多环境共享预算与既有有损兼容fixture验证；不需恶意输入、资源耗尽或网络复现。

本批复用6件已接受上下文源、读9个指定范围，新增覆盖信用0；全部范围及全文身份见REUSED_CONTEXT_READSET。原B60源码与报告均保持不变。
