# 真实 forward process 的共同接口草案

本阶段连接已训练的自然文本、图像、语音和视频 adapters，不重新训练模型。四个输入来自独立任务，不代表同一个跨模态 context。视频 checkpoint 必须来自已冻结视频阶段的真实训练结果；如果训练失败，保留该缺口，不用替代模型填上。最终源、权重、输入、预算与有限执行资格在源码复核后共同冻结。

## 实例与合法操作

实例绑定唯一源码／配置／checkpoint SHA、一个真实输入身份、一个私有 RNG 和有限输出上限。API 为 `initialize(raw_input)`、`legal_actions()`、`readout()`、`advance()`、`stop(reason)`、`observe()`、`snapshot()`、`restore(snapshot)`、`terminal()`。`advance` 不接受外部提供的 token、frame 或 target，只消费实例刚才实际产生的 pending emission。

状态为 `NEW → READOUT_READY → ADVANCE_READY → READOUT_READY`，可进入不可逆的 `TERMINAL` 或失败终止。initialize 只允许一次；readout 每次产生一次真实新输出，重复调用不能回显同一内容并记作新一步。多步模型的下次 readout 必须先做一次合法 advance。最后一次 readout 达到预定上限就终止，不再运行一个无用 forward。stop 提前结束时仅保留已实际产生的输出，不补齐未来内容。observe/terminal 不运行模型、不消耗 RNG、不改变状态。

| 分支 | initialize | readout | advance | 固定结束 |
|---|---|---|---|---|
| 文本 HCSN | 原模型消费真实 prefix bytes；保留实际各层 state 与最后 logits | 温度 0.8，私有 CPU Generator 的 multinomial，发出一个 byte | 刚采样的 byte 连同实际 state 进入同一原模型，更新 state/logits | 16 bytes；byte 不等于汉字或有效 UTF-8 |
| 图像 HCSN | 原 stem 的实际最终 b/ready，按原模型拼接 latent | 原 learned decoder 得到 28×28 图像 | 无 | 唯一一次 readout 后终止 |
| 语音 HCSN V2 | 原 mask、64 PCM frames、canonical layer key、末有效 frame 的实际 b/ready | 原 learned decoder 得到 4,096 samples | 无 | 唯一一次 readout 后终止，保留历史截断限制 |
| 视频 HCSN | 原 encode 消费四个真实 context frames，得到四个实际 b/ready | 原 decode(state) 产生一个 RGB32 frame | 原 advance(state,pending_frame)，32 row events 进入同一 stem | 四次 readout、三次 advance，无 future frame 输入 |

图像/语音 initialize 只运行 encoder 与主体，不先调用完整 forward 偷算 decoder，再将 readout 记成免费。文本原 forward 同时计算 logits，这部分 head 成本属于 initialize/advance；readout 的 softmax/采样另计。视频保持原模型的真实 free-running 依赖，不添加未训练过的反复重建。

## 实际状态与在线可用信息

容器包括 modality、模型/输入身份、phase、已发输出数、输出上限、实际神经状态、文本 pending logits、需要推进时的上一真实输出、RNG state、合法动作、剩余预算和追加式历史。图像/语音 decoder 仅收原 latent，视频 decoder 仅收原 state；不增加原输入、encoder hidden、真实长度或 future target 旁路。

语音真实长度只在输入 mask/末有效状态提取时使用；完成 initialize 后，原 PCM、完整 edit cache 和长度不进入生成状态。输入 SHA/索引/长度可保留在私有审计证据，但不是 decoder 参数。文本最后 logits 是真实必要缓存，不能删除后声称仅凭神经 state 就能免费恢复分布。各 modality 不需要同形 state。

observe 给调度器神经状态的只读副本、phase、剩余预算、已发输出身份和实际进度；目标图像、目标 waveform、未来帧、正确下一 token、离线 loss 与未来评价分数均不进入观测。原 context 仅在 initialize 时给模型，后续推进与恢复不再提供它。

## RNG、恢复与历史

文本独占 `torch.Generator(device='cpu')`，固定资格 seed；readout 前后记录 RNG state SHA，完整 bytes 仅入私有 snapshot。确定性分支不消耗该 RNG；不同实例不共享全局采样状态。

snapshot 保存继续执行所需的实际 tensors、pending emission/logits、完整 RNG、phase、计数、账本与模型/输入身份。私有序列化仅含 tensor/number/string/list/dict，采用 `weights_only=True` 加载并核验完整 SHA、shape、dtype、有限性与模型身份。只存 hash 不能算可恢复状态。恢复不重消费 context、不重新采样已发 byte、不重跑未记账 decoder、不重置已用预算。

历史逐项追加：序号、动作、前后 state/RNG/output 身份、合法性、是否调用模型、成功或原错误、实际成本、剩余预算。raw 输出、snapshot、权重均私有；公开聚合、形状、身份、数值差与失败证据。

## 成本和预扣

记录显式成本向量：原模型 forward 次数、token/row events、decoder 次数、输出值数/bytes、实际 dense matrix MAC、墙钟、峰值资源、序列化 I/O。冻结无梯度的末层 gate/out 仍被执行，不能删去其成本。dense MAC 不含 scan、非线性、softmax、采样或 I/O，完整墙钟另报。

只读 `nn.Linear` hook 记录实际 shape 与 `in_features × out_features × batch_positions`，与预先声明的结构值逐操作核对。当前原源给出的候选值：image initialize 254,464/readout 58,368；speech initialize 655,360/readout 270,336；video initialize 1,441,792/advance 360,448/readout 204,800。文本计数在精确 upstream language head 路径审查后冻结。hook 与声明不一致是资格失败，不事后改账。

每个合法动作在模型调用前按冻结上限预扣预算；不足时在 forward 和 RNG 消耗之前拒绝。已进入模型调用却失败仍保留预扣和实际成本，不 refund 后免费重试。若另设整数调度 ticket，它是明示的工程预算，不叫 FLOP 或语义效用。模型加载、hash 检查、checkpoint I/O、输出写入、snapshot 费用另列，端到端成本不得因预加载而消失。

该接口为现有 NDU/Bellman/HIA 层提供真实状态、动作、停止与成本。接口资格本身不证明效用与用户偏好一致、不证明调度策略最优、不建立共享全模态主干，也不证明四份独立数据具备配对语义。在线可用的效用估计与实际 NDU 调度实验需要后续明确冻结。
