# 主分支 165ac3ef 与本轮 WSP 结果的接合

固定读取 `165ac3ef22db5f4d60fed6b3eede3c0c153dc70e`。相对上一轮 main `8455623b`，Git compare 返回 28 个后继提交、191 个变化路径，低于接口 300 文件上限。本轮完整读取并核 Git blob 原字的重点材料为 11 件、89,552 字节，包含四份主报告、四份原结果和三份核心源码。范围与出处分别记录在 [INITIAL_INDEX.json](INITIAL_INDEX.json)、[SOURCE_INDEX.json](SOURCE_INDEX.json)。没有声称再次执行了主分支的科学事件或重新读取其所有私有数组。

## B49 已有一个更接近最小改动的 F64 实现

主分支新增一次精确活动面投影。它复用原父、原 23 个活动行和全部 1,977 条约束，按预定存储余量求唯一有理点，再执行一次 F64 序列化与原 producer 检查。正文 `471acc6f…9f33` 在 1,236 个教师支持动作上全部通过，147 个保护字和 Q0–Q3 保持。该正文不同于本支 V94 的 `f00327fe…7bd`，也不同于 V95 的 RN32 `97e6c135…fdd9`，应保留各自方法、成本与身份。[固定原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/165ac3ef22db5f4d60fed6b3eede3c0c153dc70e/research/wsp_b49_exact_active_repair_20261222_0b80/README.zh.md)

三者的教师动作摘要均为 `9b06166b8dcc8cde00269f50e6d27a8c4fe09cf1c0d478cca4246db99bae36ae`；主分支保存的 parent Q6、H48、系统和父正文身份，也与本支原件一致。这是同一已曝光轴上的不同修复实现，不增加独立泛化样本。

主分支保存的 23 个非负乘子、精确构造与全行可行性给出强化连续问题的 KKT 最优性。对原未额外加 guard 的问题，F64 实际点的目标差距小于 `9.780894e-14`，到连续最优点的距离不超过 `4.42288e-7`。目标是原父中心的二分之一平方修改范数，不是 NDU。[原下界与推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/165ac3ef22db5f4d60fed6b3eede3c0c153dc70e/research/wsp_b49_saved_optimality_bound_20261222_0b80/README.zh.md)

本支再利用匹配输入身份的同一下界，为当前已实际通过的 RN32 点算得目标差距小于 `1.145055e-6`、距离不超过 `0.001513310570`。C32⊂C 还使该目标差距上界适用于原约束内最优 RN32 点。此接合只作保存结果算术，不重复模型、QP、梯度或矩阵资格。[本轮完整界](../b49_storage32/STORAGE32_OPTIMALITY_ZH.md)

## 一阶对照已有结果，比较口径需保持

主分支两臂以相同原父、49 字支持、全部原约束与原球为问题，分别使用原右端和统一存储 guard 右端，从零对偶变量运行固定 8,192 步全批 FISTA 型投影梯度。步长来自 `L=49×1977` 上界，没有学习率搜索、活动行筛选或中途端点选择。两臂全部结束，精确原行均失败 11 条，实际教师动作均失败 11/1,236；保护字和原球通过。[固定对照报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/165ac3ef22db5f4d60fed6b3eede3c0c153dc70e/research/wsp_b49_matched_dual_gradient_20261222_0b80/README.zh.md)

| 路径 | 参数精度 | 实际教师错误 | 计时范围 |
|---|---|---:|---|
| 主分支精确活动面修复 | F64 | 0/1,236 | 修复＋producer 总 CPU 3.049370 秒 |
| 主分支原右端梯度 8,192 步 | F64 | 11/1,236 | 两梯度臂＋prepare/exact/actual 共同总 CPU 2.538783 秒 |
| 主分支 guarded 梯度 8,192 步 | F64 | 11/1,236 | 同一共同事件，不能给每臂各记一次总成本 |
| 本支 V95 直接量化 | RN32 值扩大到 F64 | 11/1,236 | 与解析量化共用本轮 A/B 事件 |
| 本支 V95 解析量化 | RN32 值扩大到 F64 | 0/1,236 | A/B 边际 CPU 合计约 11.560143 秒 |

这些不是等总 CPU 的四种优化器赛跑。直接方法还使用此前 QP 识别的活动集合，梯度基线刻意未读取该集合；活动信息取得成本属于直接路径的历史。两臂梯度使用整个原投影目标而非代理 MSE，但它仍是末层解析对偶优化，不是整个神经网络 BP。当前有限步数、保守步长的失败不排除其它合法一阶调度成功，也不证明其 NDU 变差。

两个梯度臂的动作 SHA 相同，但它与本支直接量化的动作 SHA 不同；同为 11 个错误不能当作同一种数值故障。梯度候选未产生新 PMF，不能继承教师的收益和 stop-loss 结论。原梯度点的负 `P−D` 来自其不可行性，不是有效的最优性差距。

因此，本轮的方法结论是：解析结构能够给出已实现教师的可存储点、可核预算及明确的停止界；传统训练的质量比较仍保留 Q147/Adam 与 GPT/Adam 的原任务对照。继续为同一最小改动目标增加训练步数，须与剩余可改进上界和实际计算成本一起判断。

## Pocket4：输入故障发生在模型之前

主分支保存的新现场诊断将采集源与实际服务配置接合：原片段 278 次失败、后继片段 184 次失败，均为 0 条 QUOTE。两个片段不能相减推断失败速率。Execution 的原日志显示 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`、退出 6；Gateway 等待执行事件通道后出现 readiness timeout、退出 7。它们支持“执行恢复检查阻断下游输入”的解释，但没有定位不合法的具体历史记录或字段。[固定现场诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/165ac3ef22db5f4d60fed6b3eede3c0c153dc70e/research/wsp_pocket_capture_live_diagnosis_20261222_0b80/README.zh.md)

该报告的采集观察晚于其引用的完整模型观察；后者仍是 114 个完成 job、2 失败、0 运行。不能将较晚采集记录写成同时间重新核对 checkpoint，也不能把采集循环 RUNNING 写成模型正在训练。本次只读取这些固定仓库原报告，没有对 Pocket4 新发报价、订单、训练或服务修改。

修复输入链路需要针对真实恢复数据找出错误并保留恢复语义；权重改变不能使缺失的行情数据成为新的验证集。运行安全检查和订单历史不属于本轮权重实验的可编辑参数。

全部设备日期保留为 producer 元数据；客户端日历继续使用 2026-12-20 America/New_York，不把 source 自报的 12-22 日期倒填成客户端当天的新现场读取。
