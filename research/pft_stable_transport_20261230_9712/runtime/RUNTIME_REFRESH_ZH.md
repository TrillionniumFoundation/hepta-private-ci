# HeptaRuntime、HIA 与真实 Laya 共享读出层审计

本次审计固定在 2026-12-30 15:25:53 UTC 观察到的三个 main 提交：HeptaRuntime `41091c355af0eb91dc3d9eff1bc72ef3944e4ac2`，Hepta `809f3523b585a33f2229db941de052cce9b35be8`，hepta-private-ci `82165fa95b6b703256419d9e8ec070bcde0c8c90`。这些是观察时点的提交，不代表之后的 main 不会变化。全部定点源码摘要见 `SOURCE_SNAPSHOTS.json`。

## 目前可以执行什么

真实 Laya 的末层是一个共享的 `scorer.3` 标量读出层，权重形状为 `1 × 768`，同一行权重分别作用于每组七个选项的 768 维表示。七个选项属于一个 softmax 组，不能将它们解释成七个彼此独立的输出头。

本次正常只读取得了上轮实际完整前向产生的小型特征文件、真实 child adapter，以及原始 base 文件中该末层的权重和偏置。对原始 base 通过 `file_info` 验证完整 SHA-256；回传的 base 内容只有 64 KiB 文件头读取和 1,538 字节的指定张量切片，没有下载 643,835,514 字节完整模型。原 base 的存储张量是 F16；原始模型构造后载入 F32 参数，因而切片转换到 F32 可精确恢复这些存储值。

保留的最小私有输入有六组 `child_h3`、`parent_h3` 和对应原始 logits，以及真实 base weight/bias、child LoRA A/B。每组 h3 是 `[1,7,768]`，六组来自三个历史 TRAIN 样本各两种选项顺序。分组、目标语义类别和 slot→semantic 映射从同一原始结果绑定；所有 child logits 与原 NPZ 逐元素一致。

原 `RowLoRALinear` 的末层运算是 F32 base linear 加两次嵌套 linear 的低秩结果，没有额外 alpha 系数。NumPy 嵌套 F32 对原 Torch logits 的最大绝对差为 `1.430511474609375e-6`；将权重合并后用 F64 计算的最大绝对差为 `1.7423207907540927e-6`。这些误差必须在后续数值回放资格中保留；合并后的单次矩阵乘法不能被宣称为原 Torch 操作顺序的逐位替代。

上述输入适合检验真实 768 维共享头的分组中心化、约束可达性和表示运输。三个历史训练样本早已用于选择，不构成新的独立留出集，也不支持泛化提升声明。

## 宽度、数值接口和 MCP 暴露的差距

| 接口 | 固定源码约束或当前暴露状态 | 对真实 768 维对象的影响 |
|---|---|---|
| HeptaNeuron affine weight edit | 特征宽度最多 256，输出最多 16，行数最多 512 | 真实 Laya 768 维仍超限；本次没有提高常量或声称已经接通 |
| HeptaRuntime weighted ridge | 特征最多 64（显式截距也占一列），输出最多 8，行数最多 2048；80,000,000 工作量、4 MiB 请求、30 秒协作式期限 | 仓库有求解器，不等于能直接接受该真实全宽输入 |
| HeptaRuntime linear-forward | F32 safetensors；单维最多 4096、权重元素最多 1,048,576、输入行最多 64、MAC 最多 16,777,216、输出元素最多 16,384 | 单个 `1 × 768` 仿射读出在尺寸上可以容纳；此事实不覆盖完整 encoder、LoRA 操作顺序或语义门控 |
| 当前对话 MCP | 实际目录只暴露 weight artifact patch、restore、linear-forward | ridge-plan 和 semantic-replay 未在当前对话目录暴露；这不是对所有已安装主机的断言 |

HeptaRuntime 相对上轮固定提交的相关 weight 源码没有变化。云 router 增加了有类型的 provider 失败诊断；本次活跃部署仍报告较早的 `0.1.11-private-owned-encoder-v1+adoption-v1`，不能把 main 中的新诊断能力直接归给现场部署。

参考固定源码：[HeptaNeuron weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82165fa95b6b703256419d9e8ec070bcde0c8c90/codex-rs/hepta-neuron/src/weight_edit.rs)、[Runtime weight_ridge.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/weight_ridge.rs)、[Runtime weight_forward.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/src/mcp/weight_forward.rs)。

## HIA 的数值能力没有被错误缩窄

当前 HIA manifest 目录摘要仍为 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`，语言版本 8，backend `hia-backend-v1`。新 Hepta main 的相关变更是支持清单、源门控及 AArch64 word-memory 优化，没有新增本次需要的数值 profile 实现。

默认 direct profile 的某个具体审计未提供通用 f32/f64 类型或运算，不能据此认定 HIA 语言不支持浮点。前轮已经在真实 Colab CPU 执行了完整软件 binary64 保守下降门控；Hepta 源码另有显式 SSE2 binary64 add/mul profile。这两条证据都绑定各自的源码、profile 和 ABI。它们不自动赋予任意 HIA 图以通用浮点编译能力，也不替调用方证明误差界。

`weight-semantic-replay` 文档的固定 renewal/Bellman 语义仍不等于通用 first-passage 定理或任意 latent reset。源码、工具暴露、远端实际执行和模型质量必须分别给出证据。[固定语义文档](https://github.com/TrillionniumFoundation/hepta-runtime/blob/41091c355af0eb91dc3d9eff1bc72ef3944e4ac2/docs/weight-semantic-replay.md)。

## 最新完整前向确实推进了边界，但没有提升质量证据

本次对最新已提交完整 CPU 前向结果重新聚合：6 次 encoder、6 次原 child 完整图、30 次共享上游缓存后的下游执行，总计 PRICE 36 次、ACT 36 次。六个配置乘两种顺序的 12 个汇总，各有 3 个历史样本，全部为 0/3 正确。24 个 A3 编辑回放均改变 ACT 输入的四个标量，其中 8 个改变 ACT logits，0 个改变 ACT 最终类别；36 个 ACT 输出全部选第 0 类。

原完整运行记录墙钟 `17.193313630996272` 秒、CPU `15.210053232` 秒。170 个固定状态张量的前后指纹一致，原 child factors 已恢复。这里重新核对既有执行证据，并没有将本次只读取回文件算作新增完整模型前向。

原生 artifact patch/restore 对实际 adapter 的字节链已经存在，但现有原生 quality gate 仍只计算自己的单张量 linear 预测，不能接受并验证任意外部完整 Torch 图、logits 与执行回执。最新状态明确为 `BLOCKED_EXISTING_NATIVE_GATE_DOES_NOT_ACCEPT_EXTERNAL_MODEL_EVALUATION`。完整图回放证据不能自动升级成这个门控接口已经闭合。

参考：[固定完整前向结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82165fa95b6b703256419d9e8ec070bcde0c8c90/research/wsp_checkpoint_bridge_20261229_c072/full_forward_cpu_v2/RESULT.public.json)、[原生质量入口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82165fa95b6b703256419d9e8ec070bcde0c8c90/research/wsp_checkpoint_bridge_20261229_c072/native_quality_route_audit/RESULT.json)。

## 本轮云资源发现

2026-12-30 15:27:19 UTC 的正常 provider 发现确认一个已授权、零 active runtime 的 Colab CPU 账户可规划新任务；另外两个账户分别处于忙状态和已有运行时状态，未接管它们。三个 Kaggle 账户均返回 `HTTP_ERROR`，本次没有宣称 Kaggle 已执行。

发现时尚未分配新资源。后续 Fashion-MNIST 两阶段实验使用独立请求身份和既有 `public-ml-600s-work1g-art32m-v1`，每个科学任务上限 600 秒、源码上限 256 KiB。阶段一封存选择及数值产物后，阶段二才读取官方 test 文件。实际申请、运行、成本、文件哈希和释放结果应引用各自后续回执，不能由本份可用性快照推断。
