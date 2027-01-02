# R5 候选协议：实际 dominance owner 与已输出前缀恢复

## 当前状态与输入

本文件为冻结前候选，尚未执行。须先完成源码审读、原依赖及根代理数值 backend 的最终 hash 核对，再由根代理批准独立 source freeze 和一次实际运行。R4 源码/结果及根代理独立纯数值资格不修改、不接续为本轮运行。

沿用 R4 17 个精确输入，共 859,559 B：policy manifest、模型资产、各 split 已知 image/past 和 21 行 train bank。保持原两个 request。policy 可读输入中没有 query future terminal，test 文件没有新增请求。固定原 image/video checkpoint，不做训练或参数编辑。两模型实际生成，controller/decision 为持久事务成员，不称四模态训练。

## 新合同与成功准则

1. 新 source、objective、version、predictor、response、decision state 和资格 schema。原 task/profile/原量化/配对 law/八槽价格保持。所有旧 R4 响应及旧 DB 均不能作为本轮新绑定结果。
2. 从真实 pending 的 controller+decision 两票取得合法 paid query；两次读取 past 及完整 owner freshness 检查保持。完整银行 SHA/bytes/canonical/全部 21 行先通过，才提取有序 atom witness；每 capture 原始五个 loss words 保持配对。
3. 使用原 `dominant_plan/evaluate/validate_evaluation`。仅选中计划计算八个 generation inverse 和一个 setup inverse，固定 Decimal 90 位、每根 280 次二分及 3 次其他 residual evaluation。全部 root residual 在 1e-70 内，数值值有限且属于 [-4,0]。discarded 值不计算、不补零；完整 feasible key 集和有理严格 margin 必须成立。失败不能回退 81 根扫描。
4. 内层评价仍无 owner capability。只有新适配器在真实 admission 后完成版本、witness、目标、费用及 freshness 校验，并通过同一 joint transaction 提交模型外 decision 和 controller，后续 slot 才可执行。每槽核当前 owner progress、余额、operations、版本及实际观测成本。
5. 两次 paid past 读取的完成记录及逐次 host 时长随 plan controller 一起原子提交；另写 create-only/fsync 的公共元数据回执，供 crash/resume 核对，禁止补造未知时长。
6. 两个正常请求跑完八槽。第三条在 slot1 已提交 image+首 video 后、JointForward 局部状态更新前只读导出 15,424 B 前缀，再退出 77。记录 DB slot2/内存 slot1、真实 owner 状态、4 次神经根/1,271,296 MAC/284 events 的前缀、未 ack 输出及原响应。
7. 新 OS 进程仅以 policy/model restore inputs 和同一 owner DB 恢复；四 epoch 全部 +1，其余语义保持。前缀先重放并逐项一致，0 新模型/原始数据读取/预测/预算变化。再执行 slot2..7，最终与同 request 正常路径的数值策略语义、image/video 状态、输出、费用、operations 和余额相等。
8. 对恢复自身原完整响应要求精确相等。独立两次预测含不同 measured host_seconds，比较时只去除 `evaluation.host_seconds` 并重绑定其 response digest；其他字段全部保留。不能把此投影用于 owner freshness 或执行授权。
9. 两次完整 outbox 重放不新增生产；本地 ack true 后 false。外部 acknowledgement 仍 false。旧 epoch 的实际 admission/metadata 响应均拒绝且 ledger 不变。各正常路径执行预声明合同篡改拒绝集合；所有失败和异常原件保留。

## 预算与实际观测

每请求 setup `1,000,000 + 3×100,000 + 9×283 = 1,302,547` ticks；其自身 setup 逆根已预付。三个成功路径共 27 根、7,641 residual evaluations；没有诊断额外求根。全轨迹神经上限继续 30 roots、7,518,720 dense MAC、1,428 block events、156,864 B 新输出，owner 32 operations/运行、4 MiB retained 上限保持。witness canonical 上限 12,288 B、完整 value 65,536 B，JSON 工件继续原 4 MiB 上限。

记录完整银行读取、两次 past paid 读取、初始化输入读取、所有 model admission hooks、每槽账、predictor/history、response validation 调用与 host time、序列化/恢复/重放等真实总时间。验证函数只做有理运算与已保留 root 的代数链接，不额外调用 inverse 或 H residual。fixed setup 规则声明覆盖有界 bank/支持集/dominance/校验工作；它不是硬件账单、指令数或普遍真实价格。dense MAC 也不包含全部标量与 IO。额外 prefix 文件写入和恢复重放是实际 IO，应进入观测时间。

固定 CPU1、线程1/1、AS16 GiB、整组内存2 GiB、CPUQuota100。只接受两个先前实测精确 CPU 环境元组：Python3.12.3/Torch2.9.1+cpu/NumPy2.3.5 或 Python3.13.18/Torch2.14.1+cpu/NumPy2.4.6；记录实际元组，不继承跨版本数值资格。科学入口240 s、crash/resume子入口各120 s且受父剩余时间约束，整树监督300 s。无自动科学重试。整树静止且全部新冻结源（含102个原依赖）、17原位及复制输入前后核对后再读包。

若 dominance 不成立、零输出合法计划未满足覆盖、值/根验证失败、存储或时间超限、未知提交、未来输入暴露等任一条件发生，保存失败并停止；不能强制换一个能通过的动作。若 backend 在中间异常且没有暴露部分 roots，记录未知工作，不能用成功27根总数描述该失败。

## 结果解释

这是有限经验 selector 与实际 owner/生成/恢复接线资格。相同 known-past cell 内有 self-exclusion 差异仍不证明跨 cell 行为；同一有限目录的 dominance 也不提供新内容反馈信息。本轮不测自然语义质量或新的统计校准，不做音频/文本，不证明外部投递 exactly-once，不宣称普通生产任务自动采用。若比 R4 少付声明 scalar-work ticks，其收益须称相同 generation 策略下的求值工作费用差；不得写成更好媒体质量或未经实测的硬件加速。
