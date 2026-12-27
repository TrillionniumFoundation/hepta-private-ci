# 综合报告独立事实与证据边界审阅

审阅对象：`Hepta_WSP_Research_And_Execution_Report_20261225_ZH.md`，303 行、27,749 字节，SHA256 `7c86a1c4a0012b4f05b67f34b2320074efd30fc261fc1cf8f79ed9645ca747a9`。这是审阅时快照；后续正文修订需另行绑定身份。

本次仅阅读已有报告、冻结源和既有结果。没有重新训练、采样世界、调用 Actor、执行原生核、连接 broker 或访问网络；没有修改综合报告。

## 结论

未发现改变本轮主要科学结论或生产状态判断的错误。现场状态时点、源码未部署、实际前向计数、F64 字与神经算术的区别、v1 历史资源回执缺口、α 候选原件与可重建 recipe 的区别，以及未完成 20 小时/全部 blocker 的声明均保留。建议在发布前收紧下面三处表述，并明确 Sparks 的计量基准。

## 建议的具体替换

1. **E6 实际编辑范围。** 原句“这些实验物化真实 E6 checkpoint 并调用原 Actor”容易把 v1/v2 的新增残差读出理解成原权重写回。建议替换为：

   > v1/v2 复用真实 E6 编码器并评价新增残差策略；v3–v5 将候选写回原 checkpoint 并调用原 Actor。这些实验评价有限解析模型的行为质量，不是 Pocket4 当前大基座的未来市场测试。

   依据：v1/v2 `worlds.actions` 调用 `policy.action`，使用缓存的原输出及新增残差 decoder；原 Actor 调用用于基线/资格。147 或三偏置真实写回从 v3 起。

2. **启动中的 adapter 身份。** “再加载 adapter 和发布 IPC”中的 adapter 是 broker adapter，并非 LoRA 模型。建议替换为：

   > 启动先做订单 catchup，再启动 broker adapter、构建快照并发布 IPC。

   依据：当前部署源 `PrepareExecutionFoundation` 中调用 catchup；`Start` 在此成功后才进入 `StartAdapterAndBuildSnapshots`，随后 `StartIpcAndPublishReady`。

3. **v1/v2 归档的 selectedδ 条件。** 原句“v1/v2 同样保存 raw/selectedδ”应替换为：

   > v1/v2 保存 rawδ、全部 α 评分与门；选中非 E6 候选时另存 selectedδ。v1 双方回退 E6，原 seal 没有非零 selectedδ 文件。

   依据：两版源只在 `selected != 'e6'` 时落盘 selected 文件；v1 原 seal 仅列 `adam_raw.f64le`、`direct_raw.f64le`、`direct49_raw.f64le`。这不会改变已有质量结论，但能避免把不存在的原件计入归档。

4. **Sparks 计量基准补全。** 当前正文 `25.65607918` 没有百分号，单位已正确。建议将该句写成：

   > 相对 prompt 展示的舍入 actor，改变 171,664 个坐标中的 6,073 个，约 3.5377%；相对 Frobenius 范数比为 25.65607918。14 个 tensor 与官方发布值逐数值一致，但 3,145 个零值的符号位不同。

   依据：源码计算 `sqrt(sum((edited-base)^2)/sum(base^2))`，基准 `base` 来自 prompt；结果为 25.656079180584385，并非 25.656%。它不是原始未舍入 PPO 权重的完整修改计数。没有复跑作者 1,024 个控制 rollout 的边界已经正确。

## 已核对且未见问题的范围

| 项目 | 审阅结论 |
| --- | --- |
| 20:55 训练快照 | RUNNING/ADMITTED 为 0；114 完成 job 不被称作 114 次累积更新；缺测计划不被计为质量失败。 |
| 基座与 adapter | 新鲜完整 SHA 与既有身份一致；adapter 为 9,988 字节。170 张量和参数分解继承相同 SHA 的既有数值审计，本次审阅未重新扫描基座。 |
| 当前 E5 | 21:38 绑定输入的只读投影表明 accepted 生命周期缺少合格终态。execution 集合为空，E1–E4 的执行记录分支未进入；E6 位于后续流程。没有把未执行分支写成通过。 |
| PAPER API | 22:07 单次已发生握手和三组 End，不再沿用旧端口失败；空返回不被写成旧订单已取消、零成交或可重发。 |
| 源码交付 | `a30c4dc` 源码修复与 `51bb798` 只读取证分别记账，未部署/无完整 SDK 构建边界明确。 |
| v3 计数 | 342,396 prediction 包含 2,304 不复用表示缓存的资格调用；64 个世界仍是统计单位，没有扩大为独立样本或完整表示前向。 |
| v3 质量 | Direct−Adam ΔJ 点值、跨零区间、对 E6 风险/调用失败与 Adam 三门失败与既有独立完整审计一致。 |
| v4/v5 | 零拟合不被称作零反馈；两种 law 不被称作真实市场真值；同一选中 checkpoint 导致 v5 主差精确为零，不推断选择算法一般等价。 |
| α 与资源 | v3 的 24 个 selection recipe/评分与 12 份实际 checkpoint 分开；v1 缺外层 RLIMIT/RSS 回执明确，没有补造历史记录。 |
| Rust 组合 | 原 public audit 支持 218 owned、4 native/4 Core 准入、387 artifact、459 生命周期、123 MCP 调用、651 源文件、2 lease 关闭与完整 9,988 字节恢复。 |
| F64 | P641 字级校验/替换与 host Actor、PMF、gzip 分工明确；没有把 F64 编码字写回称作 HIA F64 矩阵算术。 |
| 文献与进度 | 没有宣称最新方法全部完整复现；ALTER 先梯度阶段、CoreWSP 禁闭式拟合、Sparks 工件而非 rollout 的区别明确。没有宣称持续满 20 小时或全部 blocker 已闭合。 |

本审阅不为已冻结数据新增选择依据，不把只读重新计算或源码审阅计作新的科学实验。
