# HCSNO001：真实 QVI 双输出模型的 F64 原生封装

本切片加载训练导出的输入 encoder、76 个真实 HCSNQ001 body 参数、48 个冷启动
boundary 参数、两个输出头和 observed-only normalizer。原生执行仍调用主线
`hcsn_qvi::Model::step`，不会用一个普通 tanh recurrent body 代替 QVI。
tanh 只属于 64→5 输入 encoder。所有权归 `neuron.runtime` 的纯模型运算；权限为
`DENY_ALL`，没有修改 inference.control、MP1、Q24 reader 或生产 admission。

## 封装与内容身份

`HcsnQviOutputModelV1::decode` 接收严格 7176 字节的 `HCSNO001`：

| 字节偏移 | 字段 | 编码/元素数 |
|---:|---|---|
| 0 | magic | `HCSNO001`，8 bytes |
| 8 | version | big-endian u32，1 |
| 12 | arm | big-endian u32，0=fixed，1=conditioned |
| 16 | checkpoint SHA-256 | 原 NPZ 文件的 32 digest bytes |
| 48 | observed_fit_mean | 64 F64LE |
| 560 | encoder_w | 64×5 F64LE，row-major |
| 3120 | encoder_b | 5 F64LE |
| 3160 | body | 76 F64LE，原 HCSNQ001 body 顺序 |
| 3768 | initial_boundary | 8×6 F64LE，五个权重后接 bias |
| 4152 | head_w | 8×42 F64LE，row-major |
| 6840 | head_b | 42 F64LE |

固定 profile 隐含原 QVI grid、phase、moving-boundary transport、B3 new-frame reset、
FIFO 和 readout 合同；其他数值定律需要新版本。此格式与原 1526-byte `HCSNQ001`
或 Q24 格式不是同一种序列化。body 的其余 90 个旧 readout 参数在内部明确补零，
输出使用上述独立双头。fixed 模式要求 48 个 initial 参数全零；conditioned 模式可以
具有非零参数。二者模式身份不同，conditioned 的零参数能逐点复现 fixed 初态。

conditioned 模式的初态 logit 是 `body[68+c] + adapter[c,5] + adapter[c,:5]·x`。
因此 base 初态参数与 adapter bias 有 8 个冗余平移自由度：同时加减同一个 cell 的
常数不改变精确实数下的初态。当前冻结训练保留了这些参数，没有事后消除冗余或重训；
48 个新增存储参数不能全部解释成独立增加的初态表达自由度。封装仍逐字保存训练结果，
不会在导出时擅自重参数化。

导出工具直接读取原 NPZ 的 F64 字，不经 JSON、小数文本或 F32/Q24。它对全部 891
个字进行字节 roundtrip，并记录各字段 F64LE hash、原 checkpoint hash 和 envelope
hash。Rust 再对完整 envelope 做 decode→encode 检查。envelope 内容身份绑定实际
参数；内嵌 checkpoint digest 本身是来源声明，只有与导出回执核对才建立 NPZ→参数
关系，不能把一个非零 hash 当成来源证明。

## 输入、真实退出和双输出

输入是 8×8 行优先图像的 64 个 [0,1] F64 值。`(row+column)%2==0` 的 32 个位置
可见；其他位置必须为零。normalizer 同样只含可见位置的训练均值。输入结构不接受
label、缺失像素答案、reward 或候选未来状态；source digest 和实际输入字 digest
分别保留。

`infer_at_exit(input, depth)` 只接受 0、16、32、64 四个冻结退出点，恰好执行对应数目
的真实 QVI ticks。depth=0 完全不运行 tick；四个 mean-readout 槽复制初态上层四个
normalized boundaries。其他退出点使用已执行 ticks 的累计均值和最终 boundary。
返回完整 400-state law、readout memory、expected renewal event counts 和实际 tick
数，不把 event count 错标为 first-ever-event probability。

42 个头输出中，前 10 个经 softmax 构成随机 token law，后 32 个经 sigmoid 按缺失
像素的行优先顺序填图。可见像素在连续图像中逐字保留。最终 64 个像素全部采用
`round_ties_even(255*x)` 量化为 u8，包含可见部分；这与实验的 `np.rint` 一致。
原生回传 mode-L、8×8 的真实像素字节；PNG 容器封装由上层负责，不伪造原生 PNG
编码能力。token 可以用调用者提供的独立 U[0,1) 随机数做真实 categorical 采样，
不偷偷改成 argmax；采样器不读取目标。

静态费用明确是 `1 encoder/initialization + depth ticks + 2 heads` 的抽象单位，
单价 .0005，controller_calls=0。它不是硬件 MAC 数、wall time、能耗或 MP1 的既有
budget profile。动态 critic 的实际调用和其费用由后续独立封装承担。

## 原生比对入口

`hcsn_qvi_output_probe` 的唯一命令行参数是 model envelope 文件，stdin 为严格 564
字节 `HCSNI001`：magic8、depth BE-u32、source digest32、64 个 F64LE 像素、1 个
F64LE unit-uniform。模型权重和输入都经二进制传输，避免前一 JSON probe 的输入
1-ULP 解析差异。stdout 为可审计 JSON：完整输出、模型/输入身份、真实 tick 和费用、
8-bit 像素及随机 token 样本；它没有生产 runtime grant/receipt。

```bash
python export_qvi_output_model.py --checkpoint checkpoint.npz --arm conditioned --output exported
cargo build --locked -p codex-hepta-neuron --example hcsn_qvi_output_probe
target/debug/examples/hcsn_qvi_output_probe exported/model.hcsno < exported/requests/case00_depth00.hcsni
```

exporter 另生成四张不含任何 dataset 行或 target 的合成可见图像，在四个退出点形成
16 个 qualification 请求。这是序列化和算子一致性检查，不是新的独立确认集，也不
是训练效果证据。正式实验的训练源码、选择规则、确认协议与结果不由此工具修改。

本文件记录实现合同；测试和跨语言数值结论必须引用实际运行回执，不能从设计推定。
