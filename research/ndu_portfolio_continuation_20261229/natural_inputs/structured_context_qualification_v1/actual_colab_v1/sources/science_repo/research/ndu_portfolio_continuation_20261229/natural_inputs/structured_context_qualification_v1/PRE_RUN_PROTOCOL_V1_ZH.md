# 结构化编码记忆 E_t + C 的最小功能与一阶资格 V1

状态：SOURCE_ONLY，尚未导入候选、读取私有 Tensor、运行模型或反向。运行许可另由根代理审阅源码、实际环境先决、私有输入与运输绑定后给出。固定方案不根据结果更换样本、方向、步长或门。

## 1. 要验证的改变

原先 ContextStream 的每个事件只收到 C；将旧 head 置零不能恢复原模型。本资格使用冻结 structured_context_stream.py（0af5e31569a2201604955670763cc9d2197362270e77210195ed8cd623b9c6a3），保留全部原始投影 E，并逐事件输入 E_t+C。C=tanh(A vec(mask E)+a)，A/a 全零且可训练。原 HCSN 的两层、原 .5/.5 初态、原 decoder 与原 checkpoint 都保持。比较的是这个新 API 与原真实模型，不是与旧 C-only 流比较。

零 head 给出的等价是实数语义结论；单事件顺序扫描与原整序列计算的浮点执行顺序可能不同。因此本资格用预先固定容差，不宣称 CPU bitwise 等价适用于所有路径。所有模型、head、输入、cache 都为 CPU float64。原 checkpoint 的 22 个 float32 Tensor 按原 qualified loader 严格核对后构建 double 副本，原件不改。末层 gate/out 的四个 inactive 参数仍不参加梯度，前向矩阵乘法仍计费。

## 2. 输入和样本

只使用已经实际准备和核验的 content-ndu-batch4-20261229-v1 八文件，INPUT_MANIFEST SHA 为 3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b。仍通过原 model_data.py 完整核对七 payload、manifest、checkpoint/config 和原数据身份，再固定取每个 batch 的位置 0；不读取标签用于选择。

- image：Fashion 原 train row 0，官方 index 31757，28×28，28 个事件。
- speech：FSDD 原 train row 0，4_george_13.wav，4096 样本固定容器，其中 3942 有效样本；ceil(3942/64)=62 有效事件，仍执行全部 64 个已声明事件。末两个事件真实计算但状态冻结，费用保留。

原 FP32 归一化再转 FP64 的规则逐字复用。两个样本是独立训练样本，不是共同语义 context、确认集或质量比较；本次不重新 prepare、不获取任何新数据。原四项 checkpoint/config 及完整两数据来源的已知不利质量结论不变。

## 3. 原模型参考与所有前缀

每模态只调用一次原 model.forward(trace=True)，用实际 stem forward hook 取 canonical cache。原图像 cache 按事件顺序取两层 b/ready；原语音取每个有效前缀，达到 62 后固定使用第 62 个事件状态。

前缀 0 是两层四个状态分量的 .5 初态。参考 decoder 只额外调用 prefix 0..L−1（L=28/62），达到 L 后直接复用该次原 model.forward 已产生的终端输出。新结构流 encode 一次，在 prefix 0 和每个已声明事件后都调用真实原 decoder：image 29 次、speech 65 次。每个状态和输出都保存私有 Tensor，公开 shape/dtype/有限性、max absolute difference、L2 difference 与固定 allclose 门。新 E 与原 cache.embedding 比较；C 和 head 的实际零值独立检查。

真实第一层 block 的 pre-hook 验证它收到 E[:,slot:slot+1]+C[:,None]，记录真实与期望 Tensor 摘要。检查器重新相加和散列属于诊断主机工作，单列于神经 dense MAC 之外；不把它当新模型调用或隐去其墙钟。

## 4. 原 theta 梯度和新 head

原样本和新样本是两个独立 requires_grad 输入副本，模型参数相同。图像损失是 mean squared reconstruction error；语音损失只在原 valid_samples 掩码内求 mean squared reconstruction error。两种损失单位独立，不相加成效用。本最小资格不调用 NDU 根，不做 optimizer/update。

每模态两次真实 torch.autograd.grad：

1. 原损失对 18 个原 active theta、原输入、原 cache.embedding。
2. 新损失对相同 18 个 theta、新 head 的 weight/bias、新输入、实际 C、实际 E。

比较原 theta 的逐 Tensor 和三组 max absolute/L2 difference，以及 input/E 梯度；语音无效样本梯度必须精确为零。零 head 时的链式恒等式另验：bias gradient=g_C，weight gradient=g_C outer vec(mask E)，B 固定为 1。新 head weight/bias 和 g_C 的 L2 必须分别大于 1e−12 才标为信号已解析；数学恒等式本身不保证这个门。参数 grad buffers 应保持 None。

所有数值等价门预先固定 atol=2e−12、rtol=2e−10。这个门是有限 CPU 诊断，不能取代实数/完整舍入证明。每模态都在 finally 恢复原参数值、flags、grad buffers、训练模式与全局 RNG，并比较字节值；参数 _version 的变化不被称为恢复。

## 5. 新 head 的固定有限差分

每模态仅 head.weight 与 head.bias 两个方向，独立 CPU Generator 的固定种子 image3411/speech3421；head 构造种子 image3401/speech3402。每个方向 Gaussian 后按 L2 归一化，步长固定 2^-10 与 2^-12，正负各一次，共 8 个完整结构流端点。每个端点重新 encode、真实执行全部 T 事件、一次 decode，并保存被改 head 参数、方向、输出、状态、C、损失和 generation。原 theta 不改变；每个端点 finally 恢复该 head 参数。

导数误差门同时要求：
abs(FD−AD) ≤ 2e−8 + 2e−4 max(abs(FD),abs(AD))；
相对误差（分母同上，双方为零时记 0）≤.002；
且两侧原始损失差 abs(L+−L−) > 64 eps64 max(1,abs(L+),abs(L−))。

最后一项仅是预声明的消减诊断底线，不是完整 IEEE 误差包围。报告同时给 raw loss-difference 单位的底线和除以 2h 后的 derivative 单位底线。本次无标量求根，不借用旧 NDU 残差阈值作为实数误差证明。任何弱信号仍完成全部固定端点和后续 case，保留 FAILED_FIXED_GATES；不再采样更好方向。

## 6. 不重读 caller raw 的续推和带费用 reset

每模态另建一个 no_grad stream：从 caller clone encode，之后将 caller raw 清零、caller length 改为 1，再删除它们；weakref 必须显示两个 caller Tensor 已释放（image 无 length）。原始文件和其他基准 Tensor 仍可存在，不能扩大成进程完全没有原数据。续推 API 本身没有 raw 参数，只从已保留 E/C/fast state/valid metadata 继续。

执行 T 个事件及一次 decoder 后，调用一次 reset_fast_preserving_context：要求 E/C 的对象、版本和值都保留，fast state 回到 .5，slot 回 0，重置自身不新增任何 Linear/Block/Decoder hook。之后第二次完整执行 T 个事件和 decode，两个 no_grad 周期的输出与状态须 bitwise 相同，并各与原终端输出按同固定容差比较。两次循环的实际费用全部计入；reset 的零 dense MAC 不代表零内存分配或零主机开销。

范围仅为同一受信进程内的版本化 API，不验证新 OS 进程持久恢复、owner fencing、跨线程或任意反序列化安全。

## 7. 两类定点拒绝

每模态再建两个独立 encode-only stream，分别对实际 E 或实际 C 的第一个元素原位加 2^-10。advance_one 必须在模型 kernel_started 之前，以精确 ValueError 守卫拒绝；再调用 decode 必须因 poisoned 状态以 RuntimeError 拒绝，不新增 stream attempt row。

每次保存实际 meter/advance-check 计数前后、slot/fast-state、注入后的 E/C、原参数/flags/grad/RNG。不把注入本身算成未发生。每模态 2 个首次拒绝 +2 个 poison retry，共 8 个拒绝调用、4 条真实 FAILED attempt，其他神经计数不增。此处只验证新 E/C 语义，不重复旧 45 项通用拒绝套件。

## 8. 固定实际调用与费用

每模态 12 个新 stream：main1、FD8、续推/reset1、E/C mutation2。只有两个原模型整 forward（每模态一次）；没有额外原模型参考重跑。

| 计量 | image | speech | 合计 |
|---|---:|---:|---:|
| 原 model/stem forward | 1/1 | 1/1 | 2/2 |
| 原 input projection | 13 | 13 | 26 |
| 实际新 head Linear | 12 | 12 | 24 |
| Block 入口/完成 | 618 | 1410 | 2028 |
| Block events | 672 | 1536 | 2208 |
| 原 decoder | 68 | 138 | 206 |
| dense forward MAC | 7391744 | 46088192 | 53479936 |
| 逻辑 decoder Tensor bytes | 426496 | 4521984 | 4948480 |
| 实际 E_t+C pre-hook 检查 | 308 | 704 | 1012 |
| backward | 2 | 2 | 4 |
| FD 端点/配对 | 8/4 | 8/4 | 16/8 |
| stream attempt rows | 362 | 794 | 1156 |

令 P=T I 32、H=T 1024、D=8192+64 O，每模态 dense MAC=13P+12H+12T8192+(L+T+12)D。Block events=24T，Block calls=2+22T，decoder calls=L+T+12。所有零 head、末层 inactive gate/out、无效语音 suffix、reset 后重新生成都照实际执行计入。反传、非线性、加法、参数/状态扫描、IO/散列、内存复制与 Python 主机时间不包含于该 dense MAC，实际墙钟和 hooks 另保留。若失败，只报告已观察入口/完成和未知内部工作，不能套完整成功预算冒充已执行。

逻辑 retained tensor state 不含 parameters/autograd：image E+C=7424B，加四状态和 length 后8456B；speech E+C=16640B，加状态和 length 后17672B。训练图可能保留原 raw，因此只有 no_grad case 做 caller 释放主张。

## 9. 环境与运行上限

固定 1 CPU affinity，Torch threads1/interop1，CPU float64，逐进程 RLIMIT_AS16GiB；内部180s、整科学树240s、外层600s。未来 RUN 必须显式绑定确切 Python/Torch/git-version/build SHA/cuda=None 和支持该环境的实际先决资格。不能因为源码允许核对一个 manifest 就声称未执行的 Torch2.14迁移通过；环境选择与实际门由 root/runtime 冻结。

H 请求2GiB只属于 ROG 路由外层证据，不写成 Cloud H请求，也不把 AS16GiB 当 aggregate2GiB。源码记录实际 affinity/AS/torch线程和可见 cgroup 文件，但真实成员与整树上限由独立运输证据说明。

## 10. 原件、部分失败与报告

每模态固定 8 个私有 PT：baseline、reference_prefixes、structured_prefixes、original_gradients、structured_gradients、finite_differences、continuation_reset、mutation_rejections。共16。每件4MiB、总48MiB；写前保守估算，实际 writer 按 buffer.nbytes 限制。prefix Tensor 堆叠保存，避免重复多层列表；timing/config/数值 metadata 以显式 finite JSON 字符串保存，原私有 codec 不接隐式 Python float。

私有 stage 在执行前登记，异常时尽力保留所有已产生 Tensor；容量或磁盘错误原件留存并记录，不盖原异常，不宣称 hard kill 自动恢复。公开 PARTIAL.jsonl 每阶段 fsync，HOOK_ROWS.jsonl 的真实 hook 持续记录；成功/弱失败均有两模态完整报告及总报告。普通异常有 FAILURE、后置身份检查与已完成/部分计量，不能用预期总调用数填空。

输入/source/environment 前后逐字核验。公开只包含 source、协议、有限数值/身份/计量/错误；私有输入、checkpoint、输出、state 与 gradient Tensor 留私有。功能/梯度信号门分别给出，总门要求二者。0 updates、0 native、0 scalar NDU roots；不宣布新质量优势、泛化、共同语义收益或 production readiness。
