# 研究范围与接入判断 · 2026-12-10

**结论。** 输入和最终文本可作为新学生模型的监督边界。它们不能一般地唯一确定历史权重、优化器轨迹或训练成本场。若另有本地可计算表示，可以直接求出满足特定面板约束的新参数。能分散求解，不代表一个连续训练服务已完成生产接入。

## 固定范围

| 研究对象 | 核对基准与覆盖边界 |
|---|---|
| [hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7b19b2269f57776d464d0f5364dd601a2765ba2b) | 主树索引 13,186 项，11,653 个 blob，6,567 个 Rust 路径。研究链路重点覆盖 461 个相关 Rust 文件及六个研究分支。按路径清点不等于逐行证明所有源文件。|
| [hepta-papers](https://github.com/TrillionniumFoundation/hepta-papers/tree/0b0deb48727defd62aab2221b1f4b7396758a675) | 另核对 [PFT 工作修订](https://github.com/TrillionniumFoundation/hepta-papers/tree/baf46dbfe1288ebdbb1e335d70e50cdc426b898c/papers/LLM_theory)。402 页工作版，105 项形式陈述与 113 个证明体的登记；本目录重新推导与反演相关的命题。|
| [Trillionnium-Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88) | 主树索引 41,834 路径、1,829 Rust 路径。未取得训练贡献与跨主机原子采用、奖励和回滚的闭环执行记录。|
| [hepta-runtime](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4cecfc3a5d3e1ab227b663751a3057ee30cdd10a) | 核对实际运行入口、配额与返回结果。没有把远端运行时等同于模型训练的去中心化协议。|

## 已取得的证据

- Kaggle 上的五逻辑节点异步试验 150931357/v1：18 轮、144 次更新、1,470 条逻辑消息，最终目标二范数约 1.72e-17。单个进程中的逻辑参与者。
- 两台 Linux 主机 ai395 与 ROG 运行小型六参数问题，三个案例共六次更新、十二次本地求解，最大最终残差约 2.81e-17；108 次发送、164,132 字节。同步可信环境。它不包含真实 70M 输出头、开放网络的掉线恢复或生产采用。
- [Native24 代码和合并验证记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/721cf6c4d980d12531bd4e3fab45b11a78222dea/qualification/pft-native24-agentd-ci-20261210/ACTUAL_AI395_COMBINED_VALIDATION.json)：ai395 原测试 319 通过、0 失败、6 个配置跳过。测试后两个无关自动格式/检查改动已恢复，核对撤销后的受测字节。不是一条 GitHub Actions 全绿记录。
- Kaggle 首次真实头尝试 150941149/v1 在模型下载阶段失败。后续基于现有固定模型资产在 ai395 的原生实验与精确误差分解见 [profile.json](profile.json)。135 次前向、零反向。三条目标和 EOS、六条保护贪心通过，全保护分数门失败。保存数据复算与本目录的替代求值不是重跑后成功。
- [原始 70M 树离线再分析](H3_INVERSE.zh-CN.md) 使用另一模型修订；[逻辑编码实验](DIRECT_SYNTHESIS.zh-CN.md) 使用符号学生；[新选择器](NATIVE_ROUTER.zh-CN.md) 使用合成面板。三者的证据不可互换。原始实测摘要中的作业号与聚合值是研究记录，完整外部检查点和远端原始归档未随此目录发布。

## 从研究代码到在役训练的断点

[启动入口](../../codex-rs/hepta-agentd/src/main.rs) 的 plasticity bootstrap 与共享终端模型族不是同一个入口。[共享运行时](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 初始化 native24 为 None，只有 with_native24_family 同时提供合格 Replay 与选择验证者才构造该族。[加载路径](../../codex-rs/hepta-agentd/src/shared_terminal_native24_runtime.rs) 在未配置时拒绝请求。[模型描述](../../codex-rs/hepta-agentd/src/hcsn_native24_model.rs) 固定了 cyclic、双所有者、五边界上下文和六个 F64 参数。不能用这个现有作用域装入 512 维大模型选择器。

需要分别验收以下工作：

1. 使用原生受测的 49 列及 checkpoint 身份，不从中央替换参数反推局部解。两端各自固定输入、求局部量、双方交换一致的结果，再独立检查所有者范围、序号、候选字节和复现结果。实际双机大模型分片求解未完成。
2. 按预先冻结的选择器与原生推理后端做一次新的独立冷启动。完整核对 13 个编辑前缀、36 个保护前缀的全部分数、完整序列和 12 条留出记录，开放任务另设新盲测。仍需同质量条件下比较 BP 的端到端时间、峰值内存和字节数。
3. 由真实进程所有者提供一致的训练记忆、实际 Replay 使用、独立选择和撤回路径、可用的类型化调用句柄。对新模型另设版本和数值语义。单靠库入口或测试构件无法证明进程已接入。
4. 独立测试版本冲突、重复贡献、掉线重入、非合作参与者以及链上采用与撤销。本文的纠错假设正确数据源和已固定成员，无法证明训练数据真实或贡献有独立价值。

原始失败、条件结论与待验收项目均保留。
