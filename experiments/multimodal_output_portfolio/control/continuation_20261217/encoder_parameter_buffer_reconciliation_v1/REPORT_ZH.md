# Encoder 参数与 buffer 计数对账

固定模型 revision f9972ac22e696a105c482202646979e33e4b5a1e；固定 Transformers c4c4605f961877852b89b97478536bb3a26b6fd1。历史 first12 完整结果的 model.parameters() 为 744,371,488，API 的 safetensors total 为 744,371,512。现已取得可逐项复核的差额解释。

## 三种计数

| 对象 | 元素数 |
| --- | ---: |
| 实际 safetensors 1376 个 BF16 张量 | 744,371,992 |
| 120 个音频 linear 的四种 clipping scalar buffer | 480 |
| 24 个文本层的 layer_scalar buffer | 24 |
| 文件张量减以上504个 buffer | 744,371,488 |
| 历史 model.parameters() | 744,371,488 |
| API 报告（恰等于文件元素减480） | 744,371,512 |

实际头目录的每个层号、每个 clipping 四元组、shape 与 data_offsets 已逐项核对。所有数据区连续、不重叠，8 + 171,296 + 2×744,371,992 = 1,488,915,288 B，与文件长度一致。504个被分类的原始张量行全部列入对账JSON。

固定官方 modeling_embedding_gemma2.py 将每层 layer_scalar 定义为 nn.Buffer(torch.ones(1))，不是 nn.Parameter。gemma4/modeling_gemma4.py 中 input_min/input_max/output_min/output_max 同样使用 nn.Buffer。PyTorch v2.14.1 的 Buffer 类型默认 persistent=True；它属于模块状态而不属于 model.parameters()。模型 config 的 text_config.num_hidden_layers=24、audio_config.use_clipped_linears=true 与这份实际目录一致。

因此此前“API比实际参数多24”的差额，与24个持久 layer_scalar buffer 精确一致，参数元素账已经闭合；不存在由这项差额推导的24个缺失可训练参数。API何以计入layer_scalar却不计480个clipping buffer的上游统计实现，本次未验证，不能把算术吻合说成已审阅其实现。

## 原件和范围

头目录来自历史成功模型路径的正常只读H binary_read：先读8字节长度，再固定version读取171,296 B；四块SHA与完整头SHA核对。完整头SHA256为 e946873673d8849bb96c1c32e0ef01b6608cc2d5c4af56c487b26a4676c34294。JSON重复键拒绝、shape、全部区间、24层和120组四元组均由只处理数据的独立脚本检查。

历史first12结果原件已在运行前后核整个权重SHA256为197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79，且loading missing/unexpected/mismatched/error均空。本次没有重新hash全1.49GB文件、重新加载模型或执行forward。上游两个模块的固定源码和历史测量各自保留来源；新增gemma4源码定义不冒称已在旧first12十个运行时源针中测过。

这关闭参数计数解释问题，不改变encoder尚未端到端训练、四帧视频的时序能力、生成语义或NDU整体训练效果。
