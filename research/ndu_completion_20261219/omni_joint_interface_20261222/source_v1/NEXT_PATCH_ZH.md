# 下一补丁：直接暴露现有联合初始 embedding

## 固定输入与交付状态

- 原件：/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-google-namespace-v1/stage_v1/inputs/model_code/modeling_dream.py
- 原件 49966 B，SHA256 5c7d77b42d71f889b734997d1dc67a47291effd81eaaf6f3c883336939b6efde；原模型修订2233ee1ae2aa2b63e00466197afdeea0ca9e0901，当前实际安装／适配源码身份仍由父 freeze 另绑定。
- INITIAL_ENCODER_SOURCE_ONLY.patch 是对 modeling_dream.py 的未应用差分：新增27行 helper、原编码体移出17行、原位置新增1行调用，共45行增删。
- 本轮仅在 JavaScript 字符串上核完整 hunk、前文／后文相同、反向恢复原完整字节文本相等。没有 import、AST、compile、模型或任何资格运行；原 frozen 文件保持不动。

## 确切修改

新增 DreamModel.encode_generation_initial_v1(self, input_ids, audios=None, audio_indices=None)，返回原 inputs_embeds。其内部原样保留以下既有顺序：

1. 有音频时调用同一个 self.model.audio_model，再调用同一个 audio_projection；保留原长度截取和 device 转换。
2. 调同一个 embed_tokens(input_ids)。有音频时 clone embedding，再按相同 audio_indices 做同一赋值。
3. 返回该 tensor。原 generate 在同一位置调用 helper，继续原 diffusion_generate(None, inputs_embeds=..., ...)。原 generate 的 @torch.no_grad、参数、配置传递、sampler及返回类型不改。

新增方法不自行设置 autograd 模式：原 generate 调它仍无梯度；训练调用者若需要 encoder/embedding 参数链，必须从可微调用上下文进入。它不提供任意离散 token／量化路径的导数、不生成 loss，也不把现有无梯度采样变为全局 NDU 训练。

## 为什么这一处是实际接线点

当前 generate 显式拒绝 inputs_embeds，编码和采样在单一函数中。外层若为了构造 NDU 初态先重跑 encoder，再调用 generate，会重复真实声学编码和投影；只取 sampler 返回的 canvas 又丢失原 token 前缀身份。这个 helper 允许同一次实际编码结果被控制接线和原 diffusion_generate 消费。

生产路径只能二选一：调用完整 generate；或在相同原准入以后调用 helper，再将同一 tensor 一次交给原 diffusion_generate。不得先 helper、再 generate。成功后复用只是 tensor 共享，不宣称少算已有 sampler/backbone，也不隐去任何 cache/复制/验证费用。

该 tensor 的内容可能是 text 与离散 image token embedding，加上真实音频投影；没有注册 video 时不能补造第四个 encoder。输入域沿原合同，由已冻结音频适配核 audios/audio_indices 数量、形状、唯一位置、范围和所需完整模型身份。此次仅提取原函数体，不把旧 zip 对截断风险变成已修复声明。

## 与现有 NDU 和 worker 的连接边界

外层保留完整公开状态：输入与 task 绑定、模型/codec/generation、共同 canvas 和 step 位置、completion mask、剩余预算、偏好/联合律/continuation身份。该 state 的有损 Q24 表示需另行训练与资格；不直接将 [sequence,3584] tensor 填入 worker 的512特征上限。

后继最小 caller 接线应复用研究 GenerationExecutionSessionV1 和主干 InferenceWorker/ModelDriver：plan得到同一原动作和snapshot；原运行资源owner准入；begin扣一次声明费用；实际返回的WorkerRequest/InferenceExecutionObservation与同一task、model、payload、session/version绑定。这里只命名现有合同，不新增通用owner或伪造可执行授权。

整段生成是 Refine 宏动作，原先 incomplete 的状态不能把它直接写成免费或已完成 Emit。实际产物经原 validator 检查后，才可报告已支持的完成后继；序列化/decoder的付费 Emit 单独保留。若尚未取得真实支持联合律／可完成模型，就保持该模型准入未闭合，而不是写一个概率1的假成功分支。

终态映射保持原逻辑：Succeeded且terminal_observed且完整输出validator通过，才可继续；真实失败调用原stop(Failed)，未确认终态调用stop(Indeterminate)，费用与原操作身份保留。缺失、过期、错误context、错误输出集合或codec未执行均不能提供GenerationCompletionEvidenceV1。

Final Native V3 完整保护，不改 MP1 固定费用、不把共享 Dream canvas 冒充“只改选中一个latent”。如采用MP1，必须另证明该更强合同；否则使用已经支持一般有限动作的完成感知研究profile。

## 后继最小验收（尚未执行）

| 检查 | 必须看到的实际结果 | 不能据此声称 |
| --- | --- | --- |
| 原完整 source/runtime/checkpoint 准入 | 补丁形成新的明确源身份；旧源码及ba1f失败原件保持 | 改过的本地源码仍等于未改HF修订 |
| 固定 text-only 与已有 audio→text 资格 profile | 原／新 tensor、模块调用顺序、音频长度／scatter位置一致；无额外 encoder或projection；mode/RNG/buffer/observer状态绑定 | stub或静态源码核对已证明真实GPU bit等价 |
| 同一已固定 sampler 参数 | canvas/history、completion判定和所有失败出口按实际对照保留；全部新调用单列费用 | wall一定更短；新增资格工作免费 |
| 仅新增 helper 的梯度资格 | 在预声明可微路径上比较同一个原编码体与helper的梯度；不经过未证明的离散codec | 已获得一般recursive NDU的训练梯度或全局最优 |
| 原 owner 的窄接线资格 | 同snapshot/version/task；错误／未知不重派；不完成不Emit；实际decoder/序列化收费 | 单个宏动作已经实现连续HJB／BSDE控制 |

这组验收应由Root按实际冻结源决定一次正式任务。本审计不启动它，也不重复旧Rust、旧自然encoder或原科学实验。缺失完整checkpoint/runtime时，源码补丁仍可审阅，运行状态保持未开始。
