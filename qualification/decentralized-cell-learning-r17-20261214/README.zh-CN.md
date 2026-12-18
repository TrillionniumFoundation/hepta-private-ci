# R17：从轨迹学习到可核验 Cell 协作

本轮基于固定 R16 提交
`4740b5d39213ee9e807586de92b5119c446a5e18`，继续推进精确编辑、原生消费、
连接收益、通信核验和 HIA 执行。研究结果、负结果、失败与未知请求一起保留。

**主要结论：** 授权轨迹旁路学习与可核验局部 Cell 协作有明确实现路径；本轮已
完成数值部件和限定原生运行。用户数增加、自发组织、新 foundation model、
普遍免 BP 提速及真实有用功结算仍需要对应的系统证据。

先读 [系统评估与推导](SYSTEM_REVIEW.zh-CN.md)，再按
[原义务的本轮增量](QUALIFICATION_DELTA.zh-CN.md) 检查每项结论的适用范围。
机器可读的 [状态记录](CURRENT_STATE.json) 保留原云请求身份及未完成边界。

## 已完成的工作

| 部件 | 实际完成内容 | 证据入口 |
|---|---|---|
| 精确 Q24 证书 | 原接受/拒绝规则保持；Kaggle 全量数组对照；完整成本分项 | [fast](fast/README.md) |
| Direct 候选 | Colab 原工作量与独立本地各18次；完整36运行和原始归档 | [direct](direct/README.md) |
| Rust 原生头 | 16+11两块，256查询、6912 logits联合核对，控制拒绝保留 | [native](native/RESULTS.zh-CN.md) |
| 范数通信 | 精确差残差、三角、两范数接受域；432 B仅为裸范数载荷 | [norm_bridge](norm_bridge/README.md) |
| 残差核验 | 固定承诺后两条新鲜挑战；独立范围界与条件误接上界 | [witness](witness/README.zh-CN.md) |
| Circuit 收益 | 未知经验耦合紧界、成本敏感性和选择失败 | [circuit](circuit/README.zh-CN.md) |
| 总体统计 | 有限观察到总体界的前提与限制 | [population](population/README.zh-CN.md) |
| 事件过程 | 条件空假设、可预测押注和观察不可辨识反例 | [event_process](event_process/README.zh-CN.md) |
| 增长与运输 | 统计合并、特征变换、当前父版本增益和逐域保护边界 | [growth](growth/README.zh-CN.md) |
| HIA 精确门 | 真实256 MiB工作量完成；128输入、512四轨检查、256native调用 | [hia_gate](hia_gate/README.zh-CN.md) |
| HIA 保守门 | 数学子域和旧覆盖完成；原context未知，native阶段未执行 | [math](hia_conservative/README.zh-CN.md) / [native状态](hia_conservative/NATIVE_STATUS.md) |

Direct 的 Colab 批量256 CPU中位数比值为 RLS/Direct=2.1440；批量8约0.9922，
没有稳定改善。Direct仍比无精确证书的浮点重解贵，浮点重解也不是BP训练臂。
HIA精确门的独立lowering证明不支持乘法；有限执行成功没有改变该结论。

## 原始性与复现

每个包保留原协议、源码身份及结果。用组件文档的命令选择独立输出路径，不覆盖
已发布的结果。原始档案内的所有运行都计入，不只选最好一次。主要计时限定为
各环境内的同口径比较；外层资格、重建、序列化和完整流程成本另有记录。

历史开发面板没有被重新标成未来用户数据。数学条件证明、局部数值枚举、真实
机器执行与正式业务采用分别记录。`CURRENT_STATE.json` 的提交字段指向状态
文件写入之前已经发布的证据树，不声称文件包含自身所在提交的哈希。

原始工作区的少量 sibling 名称与发布目录不同；使用组件文档中的 GitHub 目录
命令。[残差核验发布复核](WITNESS_REVIEW.zh-CN.md) 明确说明了对应关系。
冻结资格源码按运行时字节原样保存，包括其已有的 Python future import；不为
后续样式整理改写已绑定的证据。新代码应遵守当前仓库规则。

## 文献与继续推进

[首批原文复核](LITERATURE_UPDATE.zh-CN.md) 与
[截至12月14日补充](LITERATURE_DECEMBER_UPDATE.zh-CN.md) 分开保留。补充覆盖
可执行权重程序、重复编辑可靠性、修复和强规则基线；没有把外部作者结果记作
本仓库的独立复现。

下一轮 R18 正在按已测状态更新与决策成本优化。第一版稀疏更新在目标批量上
较慢，原结果保留；后续变体使用新协议和新身份。Chain 对应研究在
[PR1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103)，
Hepta 研究在 [PR8569](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8569)。
分支发布与生产合并、部署、用户收益结算是不同状态。
