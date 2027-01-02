# a613 六路径源码增量独审

固定比较：387b242aa86ea8a43f9c0dc779db48c00d7fb461 → a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4。

限定源码审查通过，未见新增阻断；不授予实际科学或生产采用。

| 路径 | 已核变化 | 范围 |
|---|---|---|
| phase_pair_program.rs | 新完整 16 状态后验＋持久目标，同一 checkpoint/frontier | 显式 Rust P32；不是 HIA 内核 |
| phase_pair_numeric.rs | 两个 C4 轴作用于完整联合状态，不逐切片归一化 | 保留相关性，law 来自声明参数 |
| phase_belief_cell.rs | propagate 仅改 pub(crate) 与排版 | 数值体不变，新增 5/删除 1 行 |
| multimodal_stem_native.rs | 固定 8 字节数组替换 try_into 提取 | 原 ABI 与语义门不变，新增 8/删除 2 行 |
| gaussian_pairwise_frame.rs | 新 decode_transport，重建后全字节比较 | 新增 31 行，不授予模型/owner 权限 |
| CURRENT_CELL_SYSTEM_STATUS_ZH.md | 开头范围更新，第 10/11 节历史结果 | 新增 98/删除 1 行；历史产物未由本审重核 |

## Belief 与程序选择

两个物理 C4 轴可以因 fast-sign、same-sign 观测产生相关后验。新实现保留完整 16 状态，当前目标事件先更新持久位，再选择 fast/slow 读出；后验被保存，未来预测不覆盖它。参数、selector 完整字节、runtime、clock、generation 和 frontier 均有绑定。首事件从均匀后验、零 elapsed 开始，后续要求严格正且有界时间差。

公开导出与 generic typed journal 测试源码存在，但 cell_mixed.rs 前后同一 blob，仍只有 Sparse、Temporal、TemporalV2、Program、PhaseBelief 五变体。该测试用 fixture transport、宽松 fixture calibration 与 DENY_ALL，不能写成真实 Pocket 应用。selector 只选两个已知读出；ndu_digest 仅绑定身份；min(plus,Q-plus) 是歧义量，不是观测误差或金融 NDU。

## 首达、重置与数值界

新 pair 计算未来终点符号概率，没有新增吸收首达状态、survival mass、停止事件、reset operator 或 reset cost。这只是六路径结论，不是全仓缺失判断。

P32 复用原 32 阶正项 Taylor、缩放平方和大参数均匀近似，Q24 使用 Rust round。本审不把它写成精确实数半群、全域正确舍入或新 HIA 精化。

Gaussian decoder 仅接受 1872 字节 seed / 19456 字节 step，保留完整 17584 字节 frame 及 2178 个 F64 mass 字。全字节重建保留 reserved、控制字与前状态。cursor 64、sequence 溢出拒绝不变。完整 1712 模型字节和规则仍需认证，opaque label 不替代；offset136 仍是最近观察前预测，不是下一动作前预测。

## 与现有 WSP 工作的关系

没有建立 16 状态到旧 48-feature/96-word 字段、scorer3 A 或 Gaussian law 的精确映射。Guard48 生成、Core 审查、有限原生资格与真实 708 行输入域继续独立。没有实际 Pocket 编辑、原 owner 采用、下一任务使用或收益提升证据。

状态文档保留 full-cost、owner adoption 和 causal forecast 的缺口。current134 的 2383 PASS/12 FAIL 与后续 12 PASS 是分层资格，不是一次新 2395 全绿运行。第 1—10 节保留措辞相对文档自身上次发布；相对此审旧 pin，第 10/11 节均新增。

本审 target parse、compile/test、actor/model/score/RNG、SDK/Core/VM/native、H 调用、ref 修改均为 0。完整源码身份见 SOURCE_IDENTITIES.json。旧本地临时盘随重连丢失，最终 Git 原字为权威；不据传输故障改变任何科学状态。
