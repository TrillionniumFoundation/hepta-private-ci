# L3f：完整程序终态与真实 Observer 接收

本阶段仅 PRETEST；0 新任务、0 forward、0 抽样、0 科学样本。根端尚未冻结或运行这些新源码。

`execute_research_program_once` 把已经得到原 Decision ACK 的新动作接到实际 issuer/claim、预启动 stdin worker、L3e 联合权限派发与原进程终态。无论 live/source callback 是否进入，原 worker 都由同一 owned handle 收集；Registry、FinalUse、learning writer 已释放后才等待原进程。全部内核返回、原始输出、terminal、组清理、归档与 Dataset/Memory/Artifact/ModelUse 后检查均分别保留。返回错误从不产生第二个 worker、claim、签名或 draw。

完整执行事实与当前来源资格分开：`factual_original` 只允许真实联合派发、已确认终态且完整归档的原结果，后续来源撤回不改写已发生事件；`checked` 仍额外要求所有实际来源后检查。任何不确定终态、组消失未确认或原件归档失败保持 UNKNOWN。

新的 closed `LearnedResearch` origin 进入已有独立 Observer、实际 Outcome ACK、Memory 来源和 reception。该 origin 的名字、语义正文和观察域都与旧 fixed-left、prospective 和 qualified policy 分开；不补签历史派发，也不把新源作为旧 fixed-profile 的训练输入。

接收时完整六帧语义正文逐字绑定到实际 ledger Decision：冻结计划、完整 features、唯一原 u32、3/4–1/4–0 的实际 μ、完整含 abstain 支持和 native support digest 都核对。测试只使用明确 authored 描述性 row，检查错误 μ、遗漏 abstain、改原正文和帧边界必须拒绝；不把这种测试当 owner、模型或程序正例。实际运行 gate 与普通 CLI 正例仍由根端安排。
