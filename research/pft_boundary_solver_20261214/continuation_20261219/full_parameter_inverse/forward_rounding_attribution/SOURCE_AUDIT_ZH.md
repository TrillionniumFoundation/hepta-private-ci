# 实际 GPTNeoX 前向源码审阅

本记录只包含只读源码检查。没有因此触发模型运行、云任务、安装或环境修改。两个文件分别读取，不声称跨文件原子快照；每个文件完整读回并核验长度与 SHA，启动门重新核对并绑定实际导入模块。

## 固定来源

安装环境为本任务的 forward_venv，Python 3.12 的 site-packages/transformers。两个绝对路径已逐字固定在 PROTOCOL.json。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| models/gpt_neox/modeling_gpt_neox.py | 34,516 | 340a7b5beabde6b5531c3557a3340289f584966d99c6bf6df1a06409b66b0d98 |
| modeling_rope_utils.py | 43,192 | 55cc0c8cb76f592ab178b4662adcbdf4ad5012bb0b4249c0a96603141f18e9ac |

只读工具回执和原字节副本位于本任务 audit/promoted_forward_source，回执为 READBACK.json。协议固定 Torch 2.13.0+cpu / Transformers 4.57.3；版本字符串与源码 SHA 分别验证，不能以版本号替代实际导入来源。

## 已确认的内部 F32 运算

1. **Eager attention softmax。** eager_attention_forward 显式给 softmax 传 dtype=torch.float32，随后转回 query.dtype。即使 query/key/value 与参数都是 F64，softmax 仍经过 F32。
2. **RoPE 频率和三角函数。** GPTNeoXRotaryEmbedding.forward 将 inv_freq 与 position_ids 转 F32；在关闭 autocast 的区域执行 F32 频率乘法及 sin/cos，再转回隐藏状态 dtype。提升已注册 inv_freq buffer 不会绕开这次显式 cast。
3. **Plain tensor 属性。** Rotary 构造时将 original_inv_freq 指向当时的 inv_freq。它不是额外的已注册 buffer；Module.to 提升已注册 buffer 后，plain 属性可能保留 F32 值。本实现另外审计 clone 所有直接 tensor 属性的对象身份、dtype、shape、完整词值摘要及不同词数，并在 finally 恢复，不假定其 dtype 已提升。
4. **Default RoPE 分支。** dynamic_rope_update 只在 dynamic 或 longrope 类型进入重算/缓存更新分支。实验严格要求 default；不外推动态缓存路径。

## 源文件中其他类不能当作执行证据

同一 modeling 文件包含显式 F32 variance 的 GPTNeoXRMSNorm 与另一 decoder 类。实际 GPTNeoXModel 构造使用 GPTNeoXLayer，该路径是标准 LayerNorm。本轮在模型实例层面核对每层类名，不能把仅出现在文件中的 RMSNorm 当作本模型实际执行的算子，也不能忽略已确认的 attention/RoPE F32 cast。

## 绑定和比较范围

launcher 在启动 ML 解释器前检查 bundle 全源与两份安装源；harness 在导入后校验 module.__file__、长度与 SHA，结束时再次校验。只读源码检查不保证 CPU 内核的所有中间量均为 F64，也未审阅全部底层 Torch/C++ 算子的实现。

clone 参数与已注册浮点缓冲要求实际 F64，输出 logits 必须实际 F64；original 控制输出要求 F32。A/B 共用同一 clone、推理入口和缓冲词值，因此其差用于固定路径下的安装舍入归因。全文称 **promoted-parameter/logits path**，不称 all-F64 forward。

本地 mock 检查不验证这些真实框架运算。安装源门、模型 schema、dtype、完整词值和各次前向，必须在主任务首次派发后才形成真实运行证据。

