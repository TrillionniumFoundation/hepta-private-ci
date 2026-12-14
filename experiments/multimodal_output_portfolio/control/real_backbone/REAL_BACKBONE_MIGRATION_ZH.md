# 真实生成器接入：MUNI 逐步接口与剩余缺口

本说明对应 2026-12-14 的源代码审查与实际接口实验。本轮交付的是保持上游数值轨迹的逐步推理接口。没有加载 MUNI 预训练权重，没有生成自然图片、声音或视频，没有把接口通过写成模型质量通过。

## 1. 四路输出的候选系统

| 项目 | 本轮直接核读的范围 | 用途与限制 |
|---|---|---|
| MUNI | 768 维预提取特征、共享随机 latent、PoE、特征 flow、MMSE 音频特征和 Gemma 文本分支 | 可先接共享 latent 与逐步 flow；公开配置只有文字/图片/音频三路，没有视频输出 |
| NExT-GPT | 文本生成信号、图片/视频/音频 decoder 构造、完整 generate 尾部 | 有四路输出接口；现有辅助方法调用完整 pipeline，没有提供本项目的逐步状态和费用账本 |
| CoDi | 官方四模态说明、代码 README、权重目录 | 候选四路对照；本轮没有运行权重，尚未完成其采样器实现审查 |

多模态输入不能自动推成四种输出。项目能调用视频生成器，也不能证明它已学得四路联合效用。

固定版本来源：

- [MUNI 581bcab](https://github.com/KAIST-Visual-AI-Group/MUNI/tree/581bcab7921f2046342c294dc4559c806d5e301c)：本轮直接读取 base.yaml、muni_poe.yaml、eval_benchmark.yaml、aggregation.py、完整 flow.py、core.py 及相关 ops.py 定义。
- [NExT-GPT 60d618b](https://github.com/NExT-GPT/NExT-GPT/tree/60d618b067ee4cb0d70e7075ae79852780b34fc2)：nextgpt_llama.py 的生成尾部与 decoder builder。
- [CoDi README，9b16730](https://github.com/microsoft/i-Code/blob/9b16730b7e0254f02a833281335c91ee382552e6/i-Code-V3/README.md)。

MUNI 完整论文页面在本轮未成功获取；实现结论依据固定源码与官方项目资料，不声称全文审读。

## 2. Encoder 输出应怎样进入初始状态

MUNI 的共享 latent 是 decoder 的条件信息；flow decoder 仍从自己的随机初值开始积分。两者需要分别保存。一个明确的多生成器控制状态是

\[
S=(c,\{z_m,u_m,k_m,\mathcal G_m,\xi_m,\nu_m\}_{m=1}^M,
b,\tau,\mathcal I,\widehat{\mathcal B}).
\]

\(c\) 是共享条件；\(z_m\) 是当前生成状态；\(u_m,k_m,\mathcal G_m\) 是连续积分坐标、步数和网格；\(\xi_m\) 是随机源契约；\(\nu_m\) 是模型/条件/缓存版本；\(b,\tau\) 是资源余量和物理时间；\(\mathcal I\) 是可见信息；\(\widehat{\mathcal B}\) 是需要时使用的 belief。

本轮游标只实现固定条件、固定模型的确定性 feature-flow 子过程。文本 KV cache、视频跨帧状态、随机 SDE 的 generator state、音视频时间同步和最终渲染状态都需要自己的适配器。不能据此宣称上式已经是所有大模型的充分 Markov 状态。

## 3. 实际闭合的 feature-flow 接口

[flow_cursor.py](muni_flow_cursor/flow_cursor.py) 包装原 FlowSampler.step，不重新实现向量场。上游实现的三个规则决定预算：

- FlowDecoderAdapter 最后一步固定为 Euler，包括只有一步的配置。
- CFG=1 时一次斜率求值调用 backbone 一次，CFG!=1 时调用两次。
- Heun 的非末步需要两个斜率；noise_scale 与 CFG rescale 还影响坐标/预测转换，不能擅自简化。

因此完整 decoder 的调用数为

\[
N_{\rm call}=
\begin{cases}K,&\text{Euler},\\2K-1,&\text{Heun with terminal Euler}\end{cases}
\cdot
\begin{cases}1,&\mathrm{CFG}=1,\\2,&\mathrm{CFG}\ne1.\end{cases}
\]

NFE 是整个 batch 的一次调用，样本调用数另乘 batch size。它不是通用 MAC、GPU 秒数，也不是不同 backbone 之间可互换的价格。

实际测试执行未改写的上游 AST 定义和真实 Torch/einops；测试 backbone 是确定性小型非线性 fixture。没有把随机权重称为预训练模型。

| 核验项 | 实际结果 |
|---|---:|
| 预冻结配置 | 384 / 384 |
| 配置维度 | float32/64、x0/v、Euler/Heun、CFG1/4、noise0.5/1/2、rescale0/0.5、1/7步、linear/cosine |
| checkpoint/restore | 1,536 次 |
| 上游 denoiser 调用 | 3,168 |
| 游标 denoiser 调用 | 3,168 |
| 两样本调用数 | 6,336 |
| 最终张量 | 全部配置逐位一致 |
| 科学程序耗时 | 1.241174285 秒，ROG 单 CPU 线程 |

证据：[冻结协议](muni_flow_cursor/PROTOCOL.md)、[summary](muni_flow_cursor/results/summary.json)、[manifest](muni_flow_cursor/results/artifact-manifest.json)。完整账本和数组随 manifest 保存。

预算不足时在模型调用前拒绝，保持已接受状态。身份不符或账本损坏不能恢复；第二个斜率抛错时已尝试的两次网络调用照常计费，并进入失败终态。STOP 返回中间 latent，不能直接冒充已渲染图片。snapshot 的一致性检查依赖受信调用方，不是认证序列化或内存隔离。

## 4. 交错调度的充分条件

令 \(T_m\) 只更新第 \(m\) 个生成器的状态、时钟与局部账本。若共享条件固定、随机源固定且互相独立、不存在跨生成器可变缓存，则对 \(m\ne n\)，

\[
T_mT_n(S)=T_nT_m(S).
\]

证明：两个变换读取相同的不变条件，写入互不相交的状态块。这允许暂停一个生成器、推进另一个、再恢复，并在相同局部步数下保留结果。

最优调度仍可能影响效用：预算不足时局部步数不同，全局效用也可以耦合多个输出。该等式还不涉及完成时间折扣和硬件竞争。

如果新输出反馈到共享条件，后执行的变换读取了新条件，上式通常失效。必须明确条件版本跳变与缓存失效，不能继续旧 snapshot 后仍宣称等价于原条件生成。

## 5. 接入 NDU 训练与推理

先固定 pretrained encoders/decoders，学习 continuation value 与预算策略，验证部署净收益。输入编码、生成步骤、value 查询、预览、最终渲染和通信都要计费；只比较 NFE 会漏项。

随后对明确的参数组训练：固定数据/偏好/belief 定义，由实际轨迹效用和递归 NDU 伴随回传。仓库中已验证的 H2 最后 5,200 参数链式导数属于合成 Hepta 模型，不是 MUNI/Gemma/视频模型已训练成功的证据。

MUNI FlowPrior 的 scale_grad 明确定义了训练梯度缩放。forward 相同并不让它自动成为新 NDU 目标的精确梯度；移植时必须区分目标数学导数与人为梯度估计器。

Merton 类比适合表达“推进哪个输出、消耗多少资源、何时停止”的随机控制。采样坐标 \(u_m\) 不是物理时间，NFE 不是财富。必须先定义风险来源、资源单位和可行控制，不能直接套用金融资产权重与收益协方差。

## 6. HIA 的具体位置

已有 HIA query guard 为 u64 多项预算的可支付性提供了独立验证过的机器码实现，可用于一步资源预留与确定性准入。语言本身不会产生更好的 decoder 或正确的人类效用。

已有原生query guard随后实际接入该游标：16个冻结配置、128次native调用、64拒绝/64准入，132次网络调用后输出与上游保留数组仍逐位一致；见[桥接结果](muni_flow_cursor/HIA_BUDGET_RESULTS_ZH.md)。这不是新编译或质量/速度收益实验。

当前 Python 游标不是 HIA 原生采样器。完整接入还需要 tensor ABI、设备流/事件、动态形状、随机状态、内存所有权与算子接口；应在真实负载上测控制开销。小整数核的机器码证明不能推广为整个 GPU 图的证明。

## 7. 剩余可证伪门槛

1. 用实际、有权访问的预训练权重及自然媒体数据跑通输出链，保留 encoder、latent decoder、final renderer 的全部成本。
2. 在同输入、同初始随机源、同预算下比较固定调度、廉价状态策略和 NDU 策略，预冻结训练/选择/测试与停止规则。
3. 同时报各模态质量、跨模态一致性、目标正确性、失败率和总延迟。agreement 不能替代 correctness；IID proxy 提升不能替代 OOD 质量。
4. 视频接入后核验同一事件的时间对应关系和四路联合支持。低阶配对数据不能独自标定任意四路效用；参见 [coupling 反例](../recursive_ndu/COUPLING_IDENTIFIABILITY_ZH.md)。
5. 只有测得真实参数更新或推理策略的净收益后才进入 adoption。接口准备和测试工作负载成功不等于 adoption 已完成。
