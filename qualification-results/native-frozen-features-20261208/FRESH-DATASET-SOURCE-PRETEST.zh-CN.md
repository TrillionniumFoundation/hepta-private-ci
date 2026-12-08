# 新读出来源阶段一：完整原件解码（PRETEST）

本阶段没有运行 Rust 测试、Qwen、软件程序或任何训练。实际原生门由父线统一执行。

新 `fresh_goal_error` 类型限定为 `hepta.fresh-readout.actual-selected-software-failure.dev-fit.v1`。它只接受原生 Memory 的完整三来源：features-only 原始 FP32 源、明确独立软件执行源、原 Observer 双签名 envelope。features 必须与新 authored-zero root 的完整冻结基座身份一致；不接收旧已训练 readout、旧标准化统计或旧风险输出。

程序源严格重建六个长度帧与末尾 plan/workload 两个 digest，检查完整原始 terminal、选定 action、结果、原始 witness/grant 字节摘要和有限软件套件的二元事实。UNKNOWN、null、另一候选、另一 profile、错误 workload 均不能产生训练行。未执行的候选只有特征，没有反事实标签。

`Original` 保存完整 Memory/index/citation 正文及元数据，独立重建现有 Memory owner 的 citations commitment（同一逐部件大端长度前缀）。这个 commitment 将在后续真实 live Replay entry 中与 owner 实际读取的证据匹配；它自身不是权限。

此阶段仅内容解码，尚不代表原签名通过、原账本 ACK、当前 Dataset 资格、Replay、ModelUpdate 或采用。后续阶段必须补齐这些门。新增内容负例测试使用明确人工字节，不冒称真实执行或权限。
