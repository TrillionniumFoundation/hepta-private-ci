# 固定 CPU28 的真实编码语义

这是冻结源码事实说明。实际成功的调用数量必须由另附 actual normal 和完整归档证明，不能用请求合同代替执行事实，也不能由 28 次 forward 推断全模态理解或端到端训练已成立。

## 模型与统一输出

模型为 `google/embeddinggemma-2`，revision `f9972ac22e696a105c482202646979e33e4b5a1e`，`EmbeddingGemma2Model`。固定参数数 744,371,488；CPU torch.float32、eager attention、eval/inference_mode、确定性算法、batch=1，padding=true、truncation=false、最大输入 token 检查为 1024。

每个窗口按 text/image/audio/video 顺序各做独立一次 processor、model_forward、pooling。模型 hidden shape 必须是 [1, input_token_count, 768]。按 attention_mask 做 token 均值，然后 L2 normalize。每个输出文件保留原始 pooled 768 F32 和 unit 768 F32，共 6144 字节。四个模态的输出在下游再组织；这一步没有联合四模态训练或权重更新。

## 原始公开观察进入处理器的方式

| 模态 | 上游固定观察 | 真正传入模型处理器的表示 |
|---|---|---|
| text | 发布者 narration 为 1–63 UTF-8 字节；保留空白和偶数索引字符，奇数索引非空白字符替换为下划线 | strict UTF-8 解码后的 Python text 列表，由 tokenizer 处理 |
| image | 原视频 RGB24 以中心最近邻坐标降为 32×32；中央 16×16 像素置灰 RGB=(128,128,128)，封为规范 PNG | codec 解码得到真实 uint8 RGB 像素，PIL Image.frombytes('RGB',(32,32),...)；image processor max_soft_tokens=70 |
| audio | 原媒体通道 F64 算术均值；原采样率 32–192 kHz，按 16 kHz 单元中点用相邻采样线性插值；clamp 后 ties-even PCM16，1 秒共 16000 样点；中央 0.5 秒置零 | 解码 WAV 的 16000 个 int16，转 F32 并除以 32768，audio=[array]、sampling_rate=16000；Gemma4 audio feature extractor，无 dither |
| video | 同一 1 秒窗口在 1/8、3/8、5/8、7/8 秒查询覆盖该时刻的原帧；每帧 32×32，四帧中间两帧置灰，封为规范 DIB AVI | uint8 数组 [4,32,32,3]；VideoMetadata 4 帧、4 fps、1 秒；do_sample_frames=false、max_soft_tokens=70、add_timestamps=false |

音视频通路读取实际像素和波形，并非把统计量转为文字后仅调用语言编码器。音频处理器进一步产生 input_features/input_features_mask，图像产生 pixel_values/image_position_ids，视频产生 pixel_values_videos/video_position_ids/num_frames_per_video。源码要求 text 只触发 language tower；image/video 各触发 vision+language；audio 触发 audio+language。完整 28 次计划要求 vision=14、audio=7、language=28，须由实际返回验证。

## 解释边界

这是分辨率 32×32、1 秒音频、四帧视频及短遮损 narration 的有限损伤恢复实验，不是原始高分辨率或任意长多模态生成任务。源查询时刻与序列化视频帧时间不同；音频插值不是带限重采样；发布者 caption 的语义真实性没有另行验证。源媒体只做固定 HTTPS Range/强 ETag 身份固定，完整源视频 SHA 和发布者 MD5 未验证。七个视频只有两个参与者簇，不能当作七个独立人群样本。

## 完整源码身份

| 冻结文件 | 字节 | SHA256 |
|---|---:|---|
| prior_encode_epic64.py | 21015 | 02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79 |
| cpu_encode_calls.py | 6723 | 01d6db8b28536843dd8039782597e5f7a1963fb81b452bf1648506b9d642bda0 |
| fresh_model_admission.py | 7951 | 2a46ef1936dc8cf34eadddc67acfc856e4c3ab9ba369f5e55a02562398816576 |
| MODEL_API.original.json | 6684 | b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b |
| neural_media_codecs.py | 7793 | 434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f |
| range_window_once.py | 12716 | 6276064685082df089d01b5059f503297438152a4229b6e36eef120efa6be1b7 |
| epic_media_windows.py | 14647 | abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0 |

前五份属于完整 CPU 源包。后两份来自 window recovery 源包 ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf 的 vendor_window；CPU 源包的 21 个非接口文件与旧 CPU 源逐字一致。

