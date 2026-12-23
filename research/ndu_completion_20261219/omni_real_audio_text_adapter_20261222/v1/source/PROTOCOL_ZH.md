# 一个真实 PCM 音频到文本请求：待执行接口资格

## 1. 固定目标和当前状态

本组只有源码、公开素材字节和头信息。未 import Torch/FunASR，未解 PCM 数值，未执行 resample、fbank、音频编码器或 Dream。
复用 HF lijiang/Omni-Diffusion revision 2233ee1ae2aa2b63e00466197afdeea0ca9e0901 对应的已冻结本地模型代码及完整 4 分片原检查点。
验收目标是：合法真实 PCM → 既有 SenseVoice 连续特征 → 既有 audio_projection → 原 diffusion_generate → 可读取文本 token 载荷。
这不证明转写准确率、图片/声音/视频输出完成、NDU 改善、训练效果或加速。

这是独立的 one-audio profile，不改原 4 个文本请求 / 80 次 backbone 合同，不把此前所有失败改写成功。
当前三文件是入口组件，尚未装入完整 worker/source freeze/bootstrap；原 full-text worker 不会自动调用它们。

## 2. 唯一素材

上游 Git c4f4625f84197a72d556ea00f10e5b2775524252 的 asset/svqa_0.wav，48078 B。
SHA256 504c3f2eeb5d25fc7a846aefd7f33b093d3aaf4a5f8dbcd01ee75bd8fe44860f；Git blob 4c09f3a8d20ee0f42847621b330cdc8dc4207276。
原件 mono / PCM signed 16-bit little-endian / 24000 Hz / 24000 frames，固定整段 [0,24000)，恰好 1 秒。
data 块 48000 B，SHA256 ac8fa95aa43cd70d947a7f7acdf729e85b5074abb8b88800ff35574b3d47eeea。
原件保留；SEGMENT.json 固定块和帧索引。元数据准备仅复制 data bytes，不解码或运行声学前端。
官方示例用该样本询问关联图片；本资格没有图片，只检验音频输入/文本输出接口，不把回答是否猜中图片视为通过条件。

## 3. 实际输入路线

唯一 PCM decode 为 int16 → float32 / 32768；单声道不作额外平均。
复用官方连续输入分支采用的 torchaudio.transforms.Resample(24000,16000) 默认实现，一次 1D 波形转为 16000 samples。
构造 resampler 与 kernel、fbank、SHA 的费用进入实际整请求时间。这里未证明它与任意版本 torchaudio.load 的浮点程序逐位相等。
仅调用已加载 model.model.audio_model.kwargs["frontend"]，要求 WavFrontend 与 16000 Hz；不调用官方包装器 load_model，不新增 WhisperVQ、SenseVoice 或 flow 权重。
调用实际 extract_fbank(signal,data_type="sound",frontend=frontend) 一次，结果限定 [1,L,560]、1≤L≤32、长度一致且有限。
原 AudioEncoder.inference_encode 增加 1 个 ITN 与 3 个 language/event/emotion 查询，所以用 L+4 个 context token。
按冻结 add_audio_input_contiguous 的顺序插入 begin/context/end，indices 为 [2,1,L+4]；实际 ids、features SHA、indices 全保存。
固定 literal ChatML 采用官方 SQA 文本 “Please response the input audio.”；不声称对任意模板自动等价。

## 4. 模型和输出

入口要求 TensorInstaller.ready、同 model object、完整 1260 keys / 921 audio keys、原 16075690238 B 分片承诺及全冻结 eval 参数。
未来外层仍须完成原 source/official wheel/RECORD/native/device/ABI/完整检查点门；本组件不能替代这些门。
只调用一次 model.generate(audios=[真实特征],audio_indices=[真实位置])。
固定 seed 20261220；max_new_tokens=32、steps=8、block_size=32、temperature=0、alg=entropy、alg_temp=0、cfg=0、add_boa_token=False。
音频编码器与投影各一次；原采样器可提前填满，实际 backbone calls 必须 1..8，不能预填 8 为实际值。
不改变 token sampling、不增加分支、不截成另一种语言模型。原 sampler 强制保存 history，所有真实 canvas/token/history 保留。
冻结 generation_utils 不消费 output_text_only；本适配器不借该无效 flag 声称强制文本。
验收需 32 槽无 MASK、无 audio/image/video 码或媒体标记、decoded text 非空；不满足则保存真实负结果。
这只证明文本载荷完成，未要求或冒充 ASR 语义正确。实际 dummy-zero canvas prefix 与原输入 ids 分开记录。

## 5. 固定费用与界

预先限定 1 个真实请求、1 frontend、1 audio encoder、1 projection、至多 8 backbone；0 backward、0 optimizer。
观察实际 nn.Linear（包括 Linear4bit）和 nn.Conv1d 的 input/output shape，成功调用按形状累加 MAC，失败调用留 incomplete。
限 1858 Linear calls、70 Conv1d calls、每 backbone 197 个原 decoder/head Linear；超限失败，不能放宽后重跑。
这些是声明上限，不是已测次数。按冻结源码 70 个 SenseVoice SANM block 各 4 个 Linear / 1 个 Conv1d，projection 再 2 个 Linear；成功需严格等于 282+197×实际body 次 Linear 和 70 次 Conv1d。
逐层 MAC 不含 attention matmul、norm、softmax、量化、resample、fbank 等；这些仍计入实际 wall/CPU/资源，不能把未列 MAC 记为免费。
请求协作 deadline 为 min(parent_deadline,admission+60s)，pre/post guards；完整 worker/Owner 的外部硬上限另保持原值。
request_wall 从准入前到 observer cleanup 后、最终证据编码写出前。最终写出 wall/CPU 在 journal 的结束事件另记，外层总时长包含全流程。
原资源上限仍 CPU RSS/peak≤8 GiB、CUDA reserved peak≤13 GiB；本组件复用 resources() 前后观测，不宣称隐藏 provider 限额完整可见。
AUDIO_REQUEST.json 最大 2 MiB；完整真实输出优先保存，超限失败；不得截断输出伪装通过。

## 6. 收尾和失败边界

try 内的数值失败写原 type/message/traceback；观察器逐项移除 hook，按原实例/类方法关系恢复 forward_dream。
没有自动 retry、换素材、改步数、切 decoder 或借其他样本补阳性。
mkdir/准入事件可发生在数值 try 前；JSON 编码、fsync、原 journal 仍可能失败。此时实际 worker 退出/stderr/可得 partial 文件是证据，不保证所有错误都有完整 JSON。
外层需要记录实际 child wait/双 EOF/完整 manifest、source 和输入前后身份；没有这些不能从此模块返回字典推定整作业通过。

## 7. 后续装配的固定增量

在独立新 profile 中，full_common.SOURCES 增加这 3 个源码名，source freeze 逐字绑定；inputs 增加原 WAV 与 SEGMENT 身份，同时把原固定 30 input 声明明确改为新 profile 的 32 件，并逐项全量核验；不容许任意新增输入。
worker 顶层只导入这 3 个纯 stdlib 入口模块；已验证 Torch/torchaudio/FunASR 导入后从原 load_utils 取 extract_fbank。
完整 READY 后移除原 pre-ready hook，进入原 generate phase，调用本入口并保存 result["audio"]；不调用旧 run_text_loop。
保持完整 import policy、loaded closure 的实际 generation 观测、native/官方来源/ABI、Owner、内存与完整权重门，不跳过任何已加载成员。
新闭包应逐字绑定 sample 和实际 source；完整 launcher/build/bootstrap 的新统计和最终请求还需单独形成可审稿。
本组没有作业提交请求，不伪装已执行；下一正式请求由根基于源审、实际出版和正常 allocation 提交。
