# 完整 HIA Gram 实际产物独立复核

本次只读核对通过：两父各 28 行及补四个零权行后的 32 行，共四份已保存 workspace，其前 3,927 words（31,416 bytes）全部等于原冻结 lifted payload 的 561 个有符号六 limb 上三角条目。每父 28/32 行的规范输出前缀完全相同。没有调用 native，没有重新计算 Gram，也没有模型前向。

## 证据与方法

读取实际阶段归档 69,910 bytes，SHA-256 为 `e417e8626c84d6e28034afae4d3ebaea7f0675cd557b6288c3b5786dee7c260b`；逐项核对内部清单的 16 个文件。原 payload 保持 111,267 bytes、SHA-256 `7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b`。

独立程序直接将既有上三角 sign 和六个 radix-\(2^{31}\) digits 按公开布局编码；没有使用生成器的 Gram 算法。四份完整 workspace 的 SHA、规范前缀 SHA、成功的高 32 位 ABI / 低 32 位 Core 返回码、原结果和终态身份均一致。结果 `d4e2134c8a6d565f1e625a0c8648068038a0c3eee7d2db5c7a01f74abd7ce967` 与终态所绑定的结果文件相同，exit 0、无超时、没有剩余活跃 owned 成员。

同时按冻结输入与初始 canary 布局重建完整 allocation 的预期字节；其 SHA 与记录中的 input/output allocation SHA 一致。原件只保留完整 workspace，没有另存完整 allocation 原始字节，因此这是一项已保存 hash 的一致性复核，不冒充第二次直接观察进程内存。

## 源码与范围

实际 driver 为 `086802974c3c61b1ef1e988de4d11b2bf0d2def19d48a74b9840629d6f57e808`。静态读取了实际入口的原 payload 绑定、规范输出编码、held-FD 加载、u64 返回值拆分、整块 input 不变与 output 声明范围外保护，以及 wrapper owner 快照路径。保存的 fixture / observer 源也与冻结协议的 SHA 一致。

scratch 共 283 words（2,264 bytes）没有被当成 Gram 输出，也未要求 28/32 两份完整 workspace 相同。本次独立复核读取的是 actual 阶段归档，没有重新读取全部 48 个合成用例的原始产物，更没有重复这些执行。address-wrap 与 partial-overlap 仍是原 48 项协议明确未覆盖的 ABI 用例。

这四次原运行属于两个既有科学记录的执行观察。它不替代原 Typed 来源准入，不证明 backend refinement 或完整语言内存安全，也不证明去中心化多物理 worker 效率。原 observer 记录实际阶段总 child CPU 为 0.353053 秒；本次纯字节复核 CPU 为 0.029268 秒，两种成本不得混合为 native 加速结论。
