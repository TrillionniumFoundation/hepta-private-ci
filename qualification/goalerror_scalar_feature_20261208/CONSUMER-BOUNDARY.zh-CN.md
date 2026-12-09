# 新标量实际保留了什么，仍缺什么消费者

## 保留的、可直接验证的关系

`ObservedGoalErrorModelV1::semantic_goal_error_feature_v1` 先调用现行 source-bound scorer。原模型仍按完整 1024 个 FP32 坐标进行冻结归一化和 binary64 点积；decoder 不截断、不裁剪，也没有把原特征重贴为 14D、64D 或 512D。新对象借用同一模型、Observation 和该 candidate 的 activation，因此原 FP32 tensor、程序视图、原始 operation/source bytes、base/encoder/checkpoint、参数与 generation 均继续可查。

输出属于新域 `hepta.observed-program-goal-error.scalar-feature.q24.v1`：raw binary64 GoalError 与其 Q24 表示，而非原 embedding。descriptor 对完整模型 JSON digest 和原参数字节 digest 承诺；因此 generation、目标、归一化、模型身份的变化不能静默沿用同一 descriptor。每个派生实例另外承诺 source/tensor、带长度的 candidate ID、raw IEEE bits 和 Q24 整数。这个 commitment 不是主机签名，也不是注册模型或现行来源使用权。

对 p∈[0,1]，乘 2^24 为精确的二进制缩放，最近整数舍入给 q∈[0,2^24]。重新除以 2^24 可精确表示，所以编码误差不超过 2^-25（约 2.98×10^-8）。界只相对于已算出的 binary64 p；不覆盖点积浮点误差、预测误差、标签真实性或校准。接近 sigmoid 尾部的 p 仍可能已舍入至 0 或 1。

## 标量丢失的语义

logistic head 主要把完整特征映射到一个仿射分数再取 sigmoid。不同向量可以得到同一个 p；在非零权重下，实数近似中固定仿射分数具有至多 1023 维的自由变化。因此这一 scalar 不能恢复程序内容、错误类型、候选间的差异方向、动作成本或未来状态转移。Q24 又可能把接近的两个 p 合并成同一个整数。原始信息通过借用保留供合适消费者使用，但单独消费 Q24 的模型只看见这个有损统计量。

当前目标是实际执行程序的 observed GoalError。它不是未执行候选的独立结果、任务效用、测得的校准置信度、资源风险或动态预测状态。选择偏差、分布漂移与校准仍需各自研究。模型更新后分数相同也不意味着来源、参数或 feature-space identity 相同。

## 为什么目前不交给 NeuronInferenceControlPort

`neuron_feature.rs` 的合同可承诺 opaque encoder/head/runtime digest 和数值，但没有能自动认证本目标的新 feature-kind 登记。`InferenceControlModelPort` 本身只验证并投影收到的 typed receipt；真实 host 仍必须实现 `NeuronInferenceControlPort`。当前已查源码中的外部实现均为协议 fixture，内部 `ReceiptPort` 只消费既有 receipt。`model_worker.rs` 的 loaded-model/driver 接口是构建材料，也没有现成的本 GoalError 注册 composer。

更具体的语义约束来自 `sparse.rs`：runtime 用 max|drive−prediction| 作为预测误差，`runtime_types.rs::calibrate` 再由该误差生成 confidence 和 OOD。把 p 同时填作 drive 与 prediction 会制造零残差；单独把 p 当 confidence 则改变目标。两种捷径均未实现。既有 `CellReadoutModelPortV1` 是 x→diag(w)x 重建，4096D shared-head 是另一套 Q24 仿射 action/value/uncertainty ABI，它们均不是本 FP32 GoalError 模型的已部署后端。

## 合法生产 composer 的最小前置

1. Host 选择并登记明确的新 feature-space/模型描述，绑定 target、source-bound 模型、参数/归一化、量化方法与 generation；不能沿用旧 encoder descriptor。
2. 当前 source/evidence、model 使用与 dispatch owner 验证该调用在当下范围内的权限；研究来源 hash 只证明内容一致。
3. 对下游模型定义真实 drive 与 prediction 分别预测什么、何时可观察、如何测得残差。它们须来自实际 backend 调用和对应的任务身份，不能由 adapter 填充相同数值。
4. 新模型通过自身域内的独立 calibration/OOD/resource qualification；旧模型的误差阈值不能据名字复制过来。
5. 部署 host 由真实 inference owner 提供 runtime tuple 和观测 receipt，再经 seven 的 V2 binding、当前 NDU/RunStart/CanonicalSnapshot、owner prepare/commit、独立 witness 与 journal 提交路径消费。

这份 adapter 只关闭“完整原特征到明确有损标量之间没有受来源绑定的类型”这个工程缺口；生产 composer、注册/使用权、动态预测和校准仍是明确未闭合项。当前未调用其中任何 owner，也未把四个历史数值回放计为四个独立研究样本。
