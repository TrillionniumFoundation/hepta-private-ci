# 四模态 encoder 实际输入：保存证据核对

**结论：该固定 bank 的保存执行证据与绑定源码支持四种模态的数值输入真实进入对应 encoder 分支，不支持“把图像、音频、视频先改写成文字再统一喂文本 encoder”的解释。下游小模型则读取四个已计算的768维向量；它没有在每棵生成树中重跑大 encoder。**

本次正常 Git 全文读取原 tree `e3cf61930c200cbbda16619fea94a682c48d0d35`（315项，未截断）中的64份forward JSON，合153949 B，并读BANK、encoder result、源码闭包、runtime lock、model API原件及实际359行生产源 `07ba1c6ca18c173835879fe355edb44ce5f7bd21`。原件位置为固定提交fe669324…的 `experiments/multimodal_output_portfolio/control/continuation_20261217/epic16_encode_e11_actual_v1/originals/`。独立555项字节/JSON/源码字面核全过；没有运行encoder、processor、codec、模型或AST。

## packet 00 的直接记录

| 模态 | 原 forward JSON blob | 实际 processor 数值输入 | 保存 hidden 形状 | 保存塔调用 |
|---|---|---|---|---|
| text | 973368d15f7d5bf46edb78538d2bd0ca80d9f9de | input_ids及attention_mask，20 tokens | 1×20×768 | language 1 |
| image | da8757ccf45bec4bae3cf39f84cca105349cfc2e | pixel_values float32 1×630×768；image_position_ids 1×630×2 | 1×68×768 | vision 1、language 1 |
| audio | 60d636ab19262a5077c250952e937d8c31ec1a26 | input_features float32 1×99×128；bool mask 1×99 | 1×29×768 | audio 1、language 1 |
| video | dd2ea5260ded1943a823cdf722c77f9c6be6879e | pixel_values_videos float32 4×630×768；video positions 4×630×2；num_frames | 1×266×768 | vision 1、language 1 |

四份原件SHA分别是88606bc5…、b51706c4…、a39da1a0…、ffd600c2…；完整SHA与形状/hash字段在REPORT。不是仅凭模态token作上述判断：SOURCE中的processor_arguments直接从固定输入媒体解码值构造RGB图像、PCM浮点数组、四帧uint8数组；one_forward强制相应特殊tensor字段存在且恰一个数值媒体分支，然后将全部 `inputs` 转至CPU并调用 `model(**moved)`。前置hook分别计vision/audio/language，返回后检查该模态的精确调用增量。

全部64个记录的输入SHA、模态序号、source/runtime/model revision、special tensor字段、hidden长度、unit vector链接和塔增量均核合BANK与最终result。总计vision32、audio16、language64；保存result记录64次尝试/64次完成、16packet、exit0/complete。API原件绑定模型 `google/embeddinggemma-2` 的固定revision `f9972ac22e696a105c482202646979e33e4b5a1e`；这里是该历史锁定运行的身份说明，不是当前在线版本调查。

## 实际链路及范围

一次大encoder调用只处理一种模态：16个packet各做text/image/audio/video四次。图像为32×32 RGB；音频是16kHz单声道1秒；视频为四个32×32帧、fps4。它们是固定自然片段的规范化、预先损坏输入。文本是已有部分caption，图像中心块被遮挡，音频中间8000样本置零，视频中间两帧置灰；因此任务仍不是“无caption、仅video生成文字”。四模态分支不是一次联合多模态forward，四个结果是在下游才合并。

encoder将每次last_hidden_state按attention_mask平均并L2 normalize，保存768个raw F32与768个unit F32；四份unit words按text/image/audio/video顺序组成12288 B的4×768 bank。下游固定 `worker_helpers.py` SHA069d7118…的load_bank完整核各unit分块与输入SHA，执行源码表达式 `torch.tensor(values,dtype=torch.float32,device="cpu").reshape(4,768)`。固定 `legacy_model.py` SHA4a171e85…的initial对每个768向量各做768→4 affine+tanh，再拼为16维状态；所有四个mask均为1。这里的textual proxy疑问与表示瓶颈是不同问题：前者有上述数值路径证据，后者仍受四个768向量压缩为16维、固定损坏任务与小样本范围限制。

**证据没有覆盖的部分：**64份记录都明确 `hidden_and_processor_tensor_words_saved=false`。完整processor张量和hidden原词只留shape/dtype/SHA，没有逐词保存；本轮不能独立重放它们或证明每个模态对语义效果具有因果贡献。塔hook与原源码提供已保存执行证据，但不是重新执行、语义质量、自然总体泛化或端到端训练证明。大encoder权重在该bank生产中未更新；当前生成器实验也不据此声称重新训练了encoder。保存result中的natural_semantic_quality_established和portfolio_improvement_established仍为false。

复核仅保存数据：chunk9ba78e，555核，0.0135秒；0模型/codec/processor/AST/采样/优化/远程执行/ref。完整normal Git原件针、64记录检查和下游source SHA列于REPORT；没有新科学结果。
