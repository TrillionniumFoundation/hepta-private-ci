# 官方 codec 来源与真实音频入口：新增证据

## 已观察到的代码合同

本补充接在已发表 omni_modality_interface_20261222/v1 后；旧五件快照不改。
Omni HF revision 固定 2233ee1ae2aa2b63e00466197afdeea0ca9e0901；官方项目 Git 固定 c4f4625f84197a72d556ea00f10e5b2775524252。
以下来自已保存源码、配置和官方文件元数据；未下载输出 codec 大权重，未运行解码器。

1. tokenizer_sensevoice_glm4voice.py 的输入连续分支使用 SenseVoice fbank 和编码器；离散语音分支另用 WhisperVQ。
2. 语音输出调用 GLM-4-Voice AudioDecoder.token2wav，flow 与 HiFT 权重不等于 SenseVoice frontend，也不包含在“原 Dream 921 audio keys”这一承诺中。
3. tools/inference.py 把 token 按 audio_i（16384）和 image_i（8192）分出，再交专用 decoder。统一 lm_head 产生这些 token 不等于已生成 WAV/RGB。
4. 图像路线是 MAGVIT-v2 的13-bit ±1 LF码与factor16 decoder；256 codes对应16×16 latent并解256×256 RGB，512×512输入分支对应1024 codes。不能只由8192这个数字选另一套codec。
5. 官方例会对不足256个图像码重复最后码，并 clamp/truncate 后 decode；严格完成资格必须声明这种修改，不能隐去。
6. 所读固定源码没有展示独立视频输出 codec 和完整视频文件验证。视频输入/逐帧图像不自动证明视频输出完成。

## 具体权重候选与缺失绑定

图像官方路线 showlab/magvitv2，已保存 HF 候选 revision：
5c3fa78f8b3523347c5cd1a4c97f3c4e96f33d5d，weight 382013656 B，SHA256 79656bf974d99c215465a61df5e93b97e03282b0941f62f6294719527873b778。
语音离散输入 zai-org/glm-4-voice-tokenizer 候选 revision：
a5f2404e63c84e92f5238908e1706316324ebafa，weight 1458374480 B，SHA256 2800bd503f52b51e45f0c53cfd5c31dcfe8ef7f13d22b396aa3d53e0280dd1e4。
语音输出 zai-org/glm-4-voice-decoder 候选 revision：
81ed541f0350d0b81728681afb628acee62772c2；flow 445171500 B / 450f52ba9cbea63757914e72b42ac5af21509a2767de0b18b4694546fd1d30ed；
HiFT 81896716 B / 91e679b6ca1eff71187ffb4f3ab0444935594cdcc20a9bd12afad111ef8d6012。
以上是已固定官方元数据中的 prospective pins。所读训练说明使用名称/本地路径，没有给出“本 Omni checkpoint 训练时恰用这些 revision”的可核绑定。
因此不能称已证明训练 codec 身份；真正输出还需要上游确认或另一个明确命名的兼容性资格。codebook 大小相同并不能填补此缺口。

## 最小可调用真实音频输入

新增 audio_input.py、audio_observer.py、audio_text_request.py 是具体 callable，仍 SOURCE ONLY。
原完整模型 READY 后，读取固定 PCM，一次24k→16k resample、一次已有 fbank，构造 [2,1,L+4] 对齐索引。
原 AudioEncoder 和 audio_projection 各一次，然后一次原 model.generate、1..8个实际 Dream body；无输出 codec 大权重。
不调用官方 wrapper.load_model，因为它顺带构造本资格不需要的 WhisperVQ/flow；从已经通过原完整 closure 的 worker 显式注入前端、模型、Tokenizer、torchaudio 与 extract_fbank。
这不绕过 FunASR 导入：所有真实导入、RECORD、native、ABI和部署限制仍由原外层核验。
PROTOCOL 固定素材、计数、费用、原始输出与失败保留。源码交付不等于真实音频成功。

## 后续真实输出接口

音频输出需严格0≤code<16384的整数序列、固定首末媒体标记及最大长度。原 AudioDecoder.token2wav 用空prompt token [1,0]、空prompt feature [1,0,80]、零speaker embedding [1,192]、10 Euler steps、finalize=True。
每次独立 decoder 或唯一受控cache身份；上游示例硬编码"abc"不可当并发隔离保证。显式eval/inference，记录真实调用/时间/内存，验证有限非空22050Hz waveform及实际WAV往返头/长度。
图像输出需合法8192码、确切256码/16×16行优先布局（本小profile），固定MAGVIT实例，验证实际[1,3,256,256]有限输出及RGB文件往返；不能只存token。
这些大权重尚未下载，暂无输出decoder运行freeze或云请求。音频输入资格不依赖它们。
视频输出仍缺明确codec、时间轴、音轨与最终容器合同，不能套一张图或MP1结构恢复补齐。

## 一手来源与保存身份

- [官方固定项目树](https://github.com/MiG-NJU/Omni-Diffusion/tree/c4f4625f84197a72d556ea00f10e5b2775524252)：tokenizer_sensevoice_glm4voice.py、data/processor/audio_processor.py、tools/inference.py、MAGVIT实现。
- [固定 HF 主模型](https://huggingface.co/lijiang/Omni-Diffusion/tree/2233ee1ae2aa2b63e00466197afdeea0ca9e0901)；实际本地 model_code 适配另由完整父 freeze 逐字绑定。
- [官方样本](https://raw.githubusercontent.com/MiG-NJU/Omni-Diffusion/c4f4625f84197a72d556ea00f10e5b2775524252/asset/svqa_0.wav)，48078 B，Git blob 4c09f3a8d20ee0f42847621b330cdc8dc4207276。
- [MAGVIT元数据候选](https://huggingface.co/showlab/magvitv2/tree/5c3fa78f8b3523347c5cd1a4c97f3c4e96f33d5d)；[GLM tokenizer候选](https://huggingface.co/zai-org/glm-4-voice-tokenizer/tree/a5f2404e63c84e92f5238908e1706316324ebafa)；[GLM decoder候选](https://huggingface.co/zai-org/glm-4-voice-decoder/tree/81ed541f0350d0b81728681afb628acee62772c2)。
- ROG根 /home/qian-qi/.cache/ndu-omni-output-codec-source-audit-282018167c22-v1/；source_evidence_v1/MANIFEST SHA b2b6a864…、hf_metadata_v1/MANIFEST e12bd1d8…、codec_configs_v1/MANIFEST fe0370e1…；完整成员SHA在相应manifest。
- sample_v1/SEGMENT.json 951 B / c1afaf38016097e3ebd633c47f871235f33baf2eca30f42baf6c1b83981d4d77，准备 H1a2a46f186d-d253-15521 实际0，只检查字节/头，0数值前端/模型。
