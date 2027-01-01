# prompt_debug.rs 全文语义审阅
固定85f；blob 7e91ee81ad861e680b2064b84ca7e60e97e5dc3f；1–109 连续 EOF；fixed main 同 blob。

P01（24–73）：build_prompt_input 将 config.ephemeral 置 true，创建 AuthManager、运行路径、thread store、installation id、EnvironmentManager、ThreadManager 后 start_thread。虽然目标为调试 prompt，这些步骤有 await、配置/环境/安装身份读取，不能称纯函数或保证无外部初始化 I/O。

P02（83–109）：helper 取得默认 turn、捕获 step context、记录上下文；非空 UserInput 转 ResponseItem 并记入对话；history 按 model input_modalities 投影，结合 base instructions 调 build_prompt 后返回 prompt.input。该 helper 没有进入 run_turn/模型采样调用；此范围结论不等于上游 ThreadManager 初始化无副作用。

P03（75–80）：顺序保存 prompt 结果，再 await shutdown_and_wait，再 remove_thread，随后 shutdown?，最后返回 prompt 结果。初看可能是 cleanup 覆盖原错，补读真实 SessionIo 后，本批不认定为成立 P1，反证如下。

P04（支持源 a5782b3b：cli/src/main.rs 259–306、1760–1772、1905–1922、2267–2363）：真实 debug prompt-input 子命令禁止 remote 模式，建立 profile/config、LocalImage 与规范化文本、extensions，调用 codex_core::build_prompt_input 并打印 JSON。该工具确有实际 CLI caller；此为支持范围阅读，177KB main.rs 其余内容不记全文信用。

P05（支持源 CodexThread 280–282；session/mod.rs 824–861、928–937）：CodexThread 委托 SessionIo；此固定实现的 submit→submit_with_trace→submit_with_id 只把 channel send 失败映射为 InternalAgentDied。shutdown_and_wait 明确吸收该错误，等待 Shared<BoxFuture<Output=()>> 完成后 Ok。不能仅从 prompt_debug 的 shutdown? 声称当前调用链可产生第二个 cleanup Err 并覆盖原错。泛型签名保留 Err 分支不等于该分支已在此闭包可达。本批撤销该初始怀疑，不改代码。

未证明事项：未证明调用被取消时自动 remove_thread，也未证明关闭时间硬界或无运行时 panic；这些需要独立调用合同，不从本文件推导。0 运行、0新增测试。
