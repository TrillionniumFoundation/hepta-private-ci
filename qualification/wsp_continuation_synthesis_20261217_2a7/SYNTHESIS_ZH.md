# Hepta Weight-Space Programming：实际 Checkpoint、解析修复、训练对照与原生执行

日期：2026-12-17（America/New_York）。本文接续已有审计，分别标明现场观测、历史证据和本轮新增实验。

## 当前结论

**Hepta Neuron 的解析结构能够支持可验证的局部权重修复；现有证据尚不支持直接编辑普遍胜过训练，也不支持未知环境中的收益问题已经闭合。** 本轮把数学候选落实到完整参数文件、原 Actor、HIA 写入和失败回滚，并完成真实 autograd 与新世界比较。负结果与成功结果全部保留。

| 问题 | 本轮实际结果 | 适用范围 |
|---|---|---|
| 减少反复训练 | 共享 196 维解析求解将 head 修改范数 0.105918 降到 0.086396，两 law 保住设计集全状态 reference 价值 | 固定表示、witness、约束上的凸问题 |
| 参数量化 | 发现一个 F32 动作翻转损害一个根，随后按真实 F32 hidden 和舍入界修复 | F32 存储 + 原 FP64 Actor |
| 真实 BP | 设计集多改善两个根，但修改量较大，被事前最小修改门拒绝 | 修改量失败不能叫作质量失败 |
| 新世界 | 新 128 世界中 robust F32 仍损害 11 个父模型起点；BP 在 IID 均值较好，在 OOD 较差 | 泛化安全未成立，alpha=0 |
| HIA 执行 | 初次完整 Fit53 编辑零提升；追加原生 MCP 规划链修改98个F32词，在固定128对轨迹上观察提升，但原门控仍拒绝并逐字恢复 | 软件链通过，固定曝光轨迹不构成统计准入 |
| 最新方法复现 | 20 个官方权重程序、640 次结构置换、Colab 同架构 80 次训练完成 | 正例领域结构有效，FX 负对照无稳定优势 |

本轮解析候选没有采用神经反向传播训练，但约束求解器使用精确导数。因此不称整个算法从不使用梯度。发现、约束编译、原 forward 验证和推理成本均需单独报告。

## 目标、参数格式与全局收益

当前 pocket4 Laya PRICE+ACT、历史 Current100k、166 参数 HCSN 和 4,324 参数 Fit53 是不同计算图。后续 Fit53 修复不能直接作为 pocket4 当前模型的质量证据。

当前原生 NDU 已连接 PRICE Brier。固定 PRICE、数据与效用合同，ACT-only 有限编辑不会改变该 NDU 数值。PRICE 又通过置信特征影响 ACT；detach 仅截断梯度，不消除前向依赖。修改 scorer 后须重新计算 ACT 特征。ACT/ESCALATE 不等于 Call/Put 或 BUY/SELL。

同一计算图中还要区分 F64 解、F32 存储、HIA 写入、原 FP64 Actor 和端侧 F32 推理。连续凸问题最优性不自动延伸到 F32 网格；小参数变化也不能保证 argmax 行为不变。

对固定 BP/v2 两候选，以最差 law 的设计集平均根收益减去 lambda/2 倍 head 修改平方范数作为目标，精确差为 0.007890719585347388 − 0.01546444233560648 lambda，切换点约 0.5102492165。它解释收益与改动量的取舍，没有事后改门或证明全局最优。

## pocket4 当前来源故障

19:11 EST 的现场读取显示 WAITING_FOR_NEW_MATURE_LABELS，114 完成、2 失败、0 运行、0 准入；无新成熟行。最新有效报价仍是 2026-11-03 23:59:12.990 EST，source readiness 的 24 个 probe 可用数为 0。114 个 job 逐个从 configured parent 开始，optimizer 逐 job 重置，不能称累计 114 轮升级。

20:05–20:07 EST 的新 execution journal 仍报 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID，exit 6，重启计数升至 38,651。此前同日未修改 C++ 纯函数重放已定位到已接受提交缺少绑定的完成证据；此前 gateway timeout、缺失 socket 和采集 FAILURE 记录进一步连接了无新报价的依赖链。新日志确认同一拒绝码仍存在，未逐日重放过去 43 天的日志。

恢复需要可绑定原命令的真实 reconciliation 证据；修改权重、删接受记录、移动恢复起点或放宽数据门不能补出这些事实。缺证据也不等于原订单仍有效或从未成交。19:11的checkpoint读取没有broker请求、模型forward或生产写入。

20:25的追加只读检查确认PAPER API端口监听，并运行仓库原有、SHA绑定的EUR/USD报价探针。出站仅有各一次startAPI、设置行情类型、行情订阅和取消该行情订阅；订单消息为0。连接先收到CASH farm连接确认，随后收到2119，结果为CASH_FARM_LOST，0 tick、0有效bid/ask、无live_quote，exit2；约6.839秒结束，没有重试。该结果表明本次短时检查未获得新行情，不能推断所有外部市场不可用，也没有修复历史执行绑定或补足未来成熟标签。

## 证据与阅读顺序

详细章节依次包含现场身份和模块诊断、共享 196 求解、F32 失败与修复、真实 autograd、新 128 世界、论文和 Colab 复现、HIA owner 与完整 Fit53、独立审阅和追加机制/接口结果。原始私有权重、数据、负结果和执行回执保存在 Library；公开源与结果持续推送 [hepta-private-ci PR 8604](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8604) 和 [hepta-runtime PR 477](https://github.com/TrillionniumFoundation/hepta-runtime/pull/477)。

所有新实验实际结束后才计数。状态数不等于独立样本数，程序重放耗时不等于 GPT 发现成本，并行计算时长也不相加为连续研究时长。未完成的泛化、真实数据、完整生产接口和 CI 要求保留为未闭合事项。

## 文献补充：同架构与编辑器训练

[CoreTab/CoreWSP（2026-12-01）](https://arxiv.org/html/2612.01168v1)在30个表格任务上报告稀疏规则网络与精度/推理成本的取舍，非零权重中位数238；作者同架构梯度对照在22/30任务更差。其程序由单个LLM在开发fold上迭代后锁定测试，并非零搜索成本。本轮未复现该全套任务。

[Scaler 1官方结果](https://github.com/WeightLabs/Scaler-1)中总solved由112增至151，但dynamics_control由10降至7，提示总均值不能替代控制任务保留。该编辑器本身经LoRA/SFT训练；本轮没有运行其模型。
