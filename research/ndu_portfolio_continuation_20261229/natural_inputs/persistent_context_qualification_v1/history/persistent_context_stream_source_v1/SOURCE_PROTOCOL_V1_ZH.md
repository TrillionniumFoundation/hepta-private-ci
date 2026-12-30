# 常量 C stream 原型：源码审阅合同 V1

本目录仅新建 context_stream.py，不改原 HCSN、decoder、checkpoint、初态 V2 或原内容梯度源。无导入/模型/原生/训练执行。原3文件的字节身份在candidate绑定。

## API 与限定

ContextHead(kind, seed) 是新增 nn.Linear(T×32,32)+tanh；kind为image/speech，seed必须由后续资格显式冻结，fork_rng保留全局RNG。ContextStream(model, head, kind, generation) 接收调用方从原checkpoint加载的FP64模型；源码SHA、配置、原allocated/active集合在构造时核对。generation 是调用方已冻结的来源标识，不能只靠传入64位十六进制字符串推定实际权重来源；资格还必须将实际模型逐值绑定原checkpoint。构造/加载/源码检查的wall time与I/O由外层记录，尚无资源owner。

encode_once(inputs, valid_samples=None) 只编码一次。图像[B,28,28]取值[0,1]；语音[B,4096]取值[-1,1)，valid_samples为CPU int64且1..4096。支持B=1..8；语音先逐sample mask再分64帧，最后部分帧仍合法，event mask只清除完全无效帧。C保留训练计算图，快态明确初始化为原.5/.5。返回C便于资格审查导数，调用方不得修改。

advance_one() 读取C而不读raw，每次用原_forward_blocks进行真实单事件续接。返回实际block cache/hidden/state；已过last-valid的样本状态保持，但该行已执行的block运算仍收费。decode()显式调用原model.decode；可以在已编码的中间state上读出，这属于新候选的收费行动，不能称原完整输入重建效果已经保持。reset_fast_preserving_context()只重置快态与位置，保留C，不重编码；它仍有Tensor分配/宿主成本。

采用受信、单线程Python API。普通PyTorch参数requires_grad/dtype/device/对象与原位version、C/快态/长度metadata的对象与version逐调用检查。禁止torch.inference_mode，推理用no_grad保留版本计数；训练不detach，不在episode内更新参数。任意.data写入、任意Python内部字段篡改、并发及跨进程owner安全不是本原型的保证；持久化/恢复/HIA均未实现。

## 费用与失败

每个encode/advance/decode/reset在检查和模型调用前记录attempt。真实模型计算前置kernel_started；失败后stream poison，禁止重试/继续；未观测失败kernel工作保持unknown。declared_dense_macs_for_completed_call明确是完成调用对应的源公式，后续真实hooks要独立核验，不能把这个字段冒充已测hook。context_read_elements/bytes是逻辑读取量，不是硬件带宽测量。host_seconds含该调用的验证、Tensor和kernel时间；构造/反向/外层owner/存储开销另列。零dense MAC不表示零成本。

一次完整image/speech流程仅encode一次、advance28/64次、decode一次时，预期每样本341504/991232 dense MAC；head新增28704/65568参数。C及快态payload字节只是部分常驻量，训练图/allocator/临时cache峰值另测。外层必须先真实准入，stream trace不替代预算扣账。

## 后续资格须另冻

本候选不包含资格执行器。至少需核原source/weights/generation、一次编码计数、合法逐步与长块续接的实数等价及明确浮点容差、last-valid/partial-frame、无外部raw重读、reset与poison拒绝、参数/RNG完整性、实际Linear/block/context读计数。输入projection、新context head、原body、原readout四组梯度分别报告，不能把新head并入旧body后声称原三组资格已覆盖它。长期弱/零梯度及无质量收益均保留；训练/评测数据和预算另行冻结，不重跑已完成原28forward。
