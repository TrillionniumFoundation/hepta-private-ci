# B50：输入、输出portfolio与实际产品消费者的边界

固定源码9b849；本轮零模型/科学/项目执行。研究Python来源沿B49 GOAL_INTERFACE_BOUNDARY（Git12c7fe66596a44a704e3dced2b78bddc0a82aa47）、model281650ab9c84f747bf87d44b771c5837e12ae51b、treeae8ae423f7811f6b896e9da2039fe07a426b9b0f的已封正文，不是新实验结果。

## 已有数值能力应准确保留

研究small model从bank的预编码embedding+mask形成初值并训练adapter/fullθ；这不等同基础encoder端到端联合训练。每叶已经产出文字/声音/图片/视频四输出，实际joint质量为mean/min组合，过程最多两次修订。不能把动作categorical概率与所有输出暴露混淆，也不能反过来否认已有四输出。旧固定catalog/global upper的数学类不能无条件套到fullθ变化后。

## B50实际消费映射

|环节|实际源证据|已经做到|仍未证明或未接通|
|---|---|---|---|
|本地媒体输入|ext/queue/src/service.rs55a7636525b629027396f1e53e66e9f6095ba428，1307–1345；queue tests b240797319b11a858614656b20f8b80bc58d0330，2585–2678|入队前读取合法本地image/audio并冻结data URL，之后经Core真实提交|此adapter不是学习encoder，也没有直接生成研究16维memory初值|
|当前会话运行态|core/src/codex_thread.rs017d71c84dc6d880864811b46eb7e095f11563e7|Session/IO、exact和persisted admission、history、config snapshot|model/provider字符串不等于827123数值参数；没有这里的tensor冷加载证明|
|上下文压缩|compact_remote_v2.rs476439f7ab55b446ca3755d98691b7ec898ec44f；attempt6b567801b189a2292180a44550a3328a168bc3c2|真实provider forward压缩；输入媒体与metadata保留|不是NDU forward process的跨模态portfolio优化；压缩token预算不等于动态生成资源预算|
|文件记忆|ext/memories/local/search.rs2a539aa7dc96950aa2ec18a9330302285c9efec6；extension0904604079d29e170e152fae2c062cd4178d7a0b|实际笔记读写、词片段搜索、工具输出|非Hepta neuron学习状态、非embedding召回训练、非weights checkpoint|
|成本|turn_cost_worker.rs08c9b82bf0f5229de1b487d83d2982132e32a329|150秒轮询后台账单并做响应数完整性判据，best-effort遥测|未进入即时stage cost r、资源影子价格/KKT或训练adjoint；不能把账单遥测名词当数学成本已接线|
|反馈|feedback_processor.rs8de82abdb0b781fef1af88a51488381f816ea6ea|指定真实turn/model/effort，诊断日志/附件上传|没有global NDU reward、共享θ梯度、heldout quality验收或optimizer更新|
|冷恢复展示|token_usage_replay.rse9b8c13adfaf56c2c14fd3ed420c03b83f566f00|只向新connection回放已有TokenCount，避免重复持久化|不是数值head/optimizer/checkpoint恢复|
|嵌入式Hepta绑定|in_process.rs4efbf17c895ca6411d720d97ad9e41cc12f0f01f，474–495|这个构造实际传HeptaExtensionBindings::absent()|需单独接入；不能由此推断别的host路径无Hepta|

## 可实施的最小统一合同

1. 明确输入边界：媒体原始字节/预处理版本/encoder版本/embedding shape和mask分开绑定。没有充分状态证明时保留history/belief，不能把任意embedding称Markov状态。
2. 使用当前真实四输出leaf codec与joint评分；先把resource、stop、revision和跳跃定义一致，不强行用Brownian取代离散token/reset跳跃。
3. 将端到端参数集合与冻结基础encoder分开；只有实际参与forward、梯度和保存/重载的参数才算训练。跨模态语义一致性与显式风险/协方差还需实际定义和验证。
4. 把质量/NDU数学、资源成本、F32舍入/离散law及typed contract写成能在Python与Hepta/HIA运行时核对的输入输出合同。HIA语言存在不自动提供F32/autograd/continuous inverse所有后端能力。
5. 用同一真实consumer做初值→四输出→NDU→update→checkpoint→新进程冷加载→重新forward闭环；UI通知、账单、诊断日志或历史replay不能代替其中任何数值步骤。

本批的F50三项功能缺口改善现有消费/资源责任的可靠性；它们不是完成上述模型链的替代物。F49-01已提供准确正常cancellation窗口，后继修复与原门仍需ROOT执行。所有科学负结果、未adopt候选和UNKNOWN历史保持，不在本报告填成成功。
