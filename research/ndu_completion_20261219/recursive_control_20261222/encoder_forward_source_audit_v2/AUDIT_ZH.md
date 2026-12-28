# 共享 encoder 具体前向实现复核与反向接缝

## 审计边界

本次在已保留的全仓 tracked manifest 中定位六件具体源码/设计文件，以各自 Git blob 全文读取并验证 byte/SHA256。它补充既有 affine VJP 的后端审计，不把文件清单覆盖等同于全仓语义审计。本文没有运行这些模型、下载权重或改变 owner 状态。

源清单及完整内容见 SOURCE_BUNDLE.json。该清单来自基线 f607f1d8464fac190aa1aae909edffc96a949dfd 的已保存 tracked manifest；较早文档内部标注的历史 ref 和日期保持原样，不当作新的部署证明。

## 具体实现结论

| 位置 | 实际源码行为 | 对原训练目标的含义 |
|---|---|---|
| hepta-neuron/shared_encoder.rs（已审 c609 包） | SharedEncoderDriver 只定义 encode；owner 校验身份、一次驱动调用和输出，私有 Arc 特征供 Cells 复用 | 有真实前向调用边界，尚无通用参数布局、tape 或 backward 合同 |
| hepta-neuron/multimodal_shared_encoder.rs（已审 c609 包） | 按原 stem 顺序将投影及 mask 提交 shared owner，保留私有 stem/batch 绑定 | 不证明具体 encoder 与该模态布局语义兼容；原源码明确要求 caller/driver 先一致 |
| hepta-cell-population/models.rs（已审 c609 包） | IdentityEncoder 逐字复制 Q24 输入，head 用实际仿射参数计算 | 这是可执行的 identity 前向，不是 learned multimodal encoder |
| hepta-infer-core/stem_feature_binding.rs | 最多512宽 Q24 Arc 缓冲；各次使用检查 principal/scope/epoch/generation/lease/head；必要时显式复制到原 wire | 复用的是特征存储。该模块不计算 encoder、核实外部身份或提供反传；digest 不替代 owner 准入 |
| hepta-infer-worker-host/model_worker_stem_v4.rs | 实际 CPU 冻结矩阵投影；按有效序列行运算，最多256行/512宽/2000000 MAC；RNE 后加 bias 再 clamp；然后多 head reader | 是另一条具体算术前向，具有序列/mask/坐标和实际计数；不是预训练 Transformer，没有 optimizer 或参数 backward |
| qualification/memory-cell-v6/v6/encoder.py | 验证固定权重/tokenizer/配置 bytes/SHA；ONNX Runtime CPU、batch1、最多128 tokens；masked mean pooling 后 L2 normalization | 明确 inference-only/frozen。真正的 pretrained 前向路径存在；该实现不暴露权重梯度或可训练参数 tape |
| SHARED_ENCODER_EXPERIMENT_ARMS.json / STEM_CELL_EXPERIMENT.md | no-change、421M 与三个候选，多个 revision 为 null；要求未来窗口、相同资源、独立 NDU、实际设备观测 | 是冻结 encoder＋轻量 head 实验方案，不是已完成对比或当前胜出模型 |
| shared-stem-multimodal-ndu-fastpath.md | 历史架构提出共用 stem、模态专门 decoder、cell heads、NDU/System2 和分阶段实验 | 保持研究设计身份；其中自定义加权评分示意不能替代当前 canonical NDU |

有限范围读到这些实现，不等于证明仓库任何角落都没有别的训练 backend；也不能把文档中模型名称和配置占位符写成实际训练完成。

## 三个容易接错的数值差异

1. c609 的 PresentModalityProjector / CellHead affine backward 对原 Q24 toward-zero 前向构造明确的锚定连续扩展，原 bias 加入累积后再除 Q24。新读到的 FrozenQ24ProjectionStemV4 使用 signed ties-to-even RNE，再加 bias 并 clamp。即使矩阵形状相同，也不能未经证明直接复用前者的 replay/profile。
2. V4 的 mask=0 行完全跳过计算，输出固定零，不应给该行 bias 或 weight credit。有效行共享权重，其参数 cotangent 要在全部有效行累加；单行 VJP 不等于整个 batch 梯度。坐标、mask 和实际 source 是固定离散合同，不能自动连续微分。
3. MiniLM 的 tokenizer、truncation、量化 ONNX、masked mean 与 norm-floor 是完整前向链的一部分。仅凭输出384维不能推断任意权重或原输入 VJP，也不能把冻结权重模型标注成端到端已训练。

## 与已完成数学推导的接合

已审 encoder BSDE 公式将 p0 送入 e_theta 的 VJP；drift、diffusion、driver、terminal 还分别需要 p、q、Gamma、Gamma_T。这指定了反向所需数值，不会自动生成缺失的后端。

可执行的下一接缝应从明确的前向实现出发，保留同一模型版本/请求/原输入和真实中间结果，定义相同舍入、clamp、mask、边界下的连续 profile或拒绝规则，再返回输入和参数 VJP。共享参数跨所有有效行、模态与事件的贡献必须汇总到同一个版本。任何更新都要重新运行候选完整前向及原全局 NDU、费用/资源和独立任务评价。

因此当前可确认的是：已有共享前向协议、数值投影、冻结预训练推理，以及已推进的局部 affine/native task-head 反向候选。完整 learned multimodal encoder 的反向、实际联合生成 law 参数化和真实独立任务收益仍分别保持开放，不用新增 trait 或成功字段代替实现。

## 本轮执行状态

六件目标文件全部全文阅读并核 pin；现有 c609 的四件相关源码全文复核。没有新 Python 模型执行、ONNX session、decoder、Rust test、native、HIA 或训练。当前 preferred Colab/Kaggle 可用性问题和执行环境问题仍沿既有原始证据记录，没有用本次源码审计宣称已恢复云训练。
