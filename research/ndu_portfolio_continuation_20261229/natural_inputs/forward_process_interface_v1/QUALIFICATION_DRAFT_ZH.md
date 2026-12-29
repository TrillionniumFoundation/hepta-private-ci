# 共同真实过程接口的有限执行资格草案

配合 `INTERFACE_DRAFT_ZH.md`。本阶段不训练、不更新 checkpoint、不以新评价选择模型。最终 run freeze 必须先绑定精确实现、原 checkpoint/config/source SHA、私有输入 archive/样本身份、生成 seed、所有成本公式与资源预算；当前草案不冒称已执行或已闭合。

## 固定原件和参照

使用已实际训练的文本 `hcsn_mean`、image `hcsn_state`、speech V2 `hcsn_state`、video `hcsn_state`。每个模型都严格按原参数形状和配置加载，仅 `eval`，无 optimizer。视频须等待既定运行产生原始合格权重，不能用随机初始化权重充数。所有历史不利质量结果保持原样。

真实输入取各已冻结训练来源的明示固定位置：PG11 第一个训练章节的固定连续 prefix、Fashion subset 首个 train image、FSDD subset 首个 train WAV prefix及长度、DAVIS subset 首个 train context window。资格 freeze 在运行前列出实际源索引、原始样本字节 SHA 与输入 tensor SHA。训练位置用于接线检验，不称新持出质量证据；四者无配对语义。

原完整模型与 adapter 使用同一输入、权重、推理环境及 seed 各运行一次。文本采用原 `decode.continuation` 的温度 0.8 与 16 bytes；video 采用原 rollout 四次 readout／三次反馈；image/speech 用原 reconstruction。对照初始化实际 state、各步 state/logits、最终输出、RNG、phase、动作历史和成本。float32 最大绝对误差门固定 1e-6；文本每 byte 与最终 RNG 必须逐字相等。当前环境内匹配不能冒称不同 Torch 版本产生完全相同历史随机序列。

## 必须保留的资格项目

1. **真实分段推进。** 逐步接口输出与原完整 forward/rollout/continuation 对齐；每次模型调用、decoder、token/row event、输出值数和 dense MAC 都由实际 hook 与账本交叉核验。不能只比较 shape 或 wrapper 名字。
2. **独立进程恢复。** 文本第 5 个 byte 后、video 第 2 帧后保存完整私有 snapshot；新进程只加载相同权重和 snapshot，不再提供 raw context，续行到原上限。剩余输出、最终实际 state、RNG、历史和余额与不中断执行一致。image/speech 在 initialize 后恢复，再做唯一 readout；完成后拒绝 advance。
3. **因果与输入隔离。** evaluator 的 future target 替换不改变 adapter 的任何可见输入，故 state、输出、RNG、动作路径必须不变。检查 target tensors 从未传入 adapter。外部 target 帧作为 advance 参数的 API 不存在；推进只能使用实例自身的 pending emission。
4. **合法性与预算拒绝。** readout-before-init、重复 readout、one-shot advance、超 horizon、重复 initialize、终止后动作及不足预算均明确拒绝。hook、RNG、state 与余额证据区分零模型执行的拒绝和已准入后失败，不能静默 echo、隐式重编码或把一次readout伪装成多次。
5. **失败成本。** 在一个已准入动作的模型调用边界注入明示异常，原错误和预扣保留、不能 refund，实例失败终止。该工程故障仅测试账本，不与自然质量结果混合，不引发重训或更换模型。完整失败及其 stderr 一并归档。
6. **输入状态有用性的边界。** 仍保留已有 zero/swap 与 baseline 结果；尤其 speech V2 输 silence/mean、swap不伤害重建的事实。接口功能资格不能把它重新解释为有用语义编码。video 的早帧信息与末帧复制比较亦保持原结论。

## 输出与下一阶段边界

公开源码、完整配置、输入／权重身份、各项通过或失败、数值误差、真实成本、RNG/hash 变化、全部日志和限定说明。raw 输入、生成内容、checkpoint、snapshot 和逐样本张量只保留在授权私有目录。恢复包必须含实际 tensor/RNG bytes，只有 SHA 的文件不算可恢复快照。

对共享调度器，仅开放已经通过上述资格的合法动作集合，原模型能力外的 advance 始终不可行。一次重建模型可以成为 portfolio 的一次性生成 action，却不能因此得到未训练过的时间演化。后续 NDU 调度还需定义在线可计算的 bounded utility、随机转移 law、预算单位与优化准则；不得使用 confirmation targets 或未来评价分数作为当前策略观测。这个资格阶段不预先承诺 NDU 优势或四模态全目标闭合。
