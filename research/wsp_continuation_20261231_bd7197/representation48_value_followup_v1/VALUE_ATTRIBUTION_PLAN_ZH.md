# 固定 48 维读出后的价值归因计划

## 范围与时点

本稿在本次五设计数值结果之前完成，只审已经冻结的源码和历史聚合。未读取本次预测、评价标签或结果，未生成候选，未执行模型、过滤器、消费者、优化器或求解器。下文是待真实结果触发的条件分支，不是已观察结论或科学准入。

本轮 64 个 T=64 历史属于已暴露的两族、32 个独立镜像 seed 对；更换表示不会让旧历史重新成为盲测。旧 85 条 Pocket 评价、原 32 开发/40 保护行也不自动取得新终验身份。来源的原字、SHA、函数和 immutable tree 见 SOURCE_BINDINGS.json。新的 Pocket 文件观察独立记为 CURRENT_POCKET_METADATA.public.json。

## 当前字段的真实目标

ObservationBank.prior 只给旧特征第 0 项设置中心对称两行权重，以快时标单元在恒正输入下的平衡方向归一化；EWMA 分母为 1。加入 posterior 的原父字段后 24 列全零。它是人工符号读出，不是金融收益训练的价值头。其 24 个 P(h,z) 联合质量已包含 regime posterior，不能称其不存在。[C1–C2]

历史 joint_positive.py 对每种表示各做一次 60 变量 LP：旧 24 维增量由 u-v 表示，12 个 posterior 系数非负。它使用原 384 条 TRAIN、原 354 条约束与符号，保留两个父错误符号的保护；目标是 RMS 加权 L1 成本。浮点求解用 1.1 倍边际缓冲，实际 F32 再过原读出误差界、边际和预算 4。[H1–H5]

原存档资格记录两种 primary 各有 10 个旧 24 维物理词改变。因此 primary 相对父字段同时改变旧特征与 posterior 权重。本次只有同一个 96 词字段内的五设计比较固定了权重。混合符号控制仅按原字身份使用，本稿不凭名称猜完整训练目标。[C3–C4]

历史目标不是 Brier、NLL、真实收益或全局 NDU。原可行性只覆盖指定存储特征和保护约束；换为 Gaussian 表示，原 354 条旧特征资格不自动迁移。

## Z、PRICE、ACT 与完整收益

| 路径 | 已核的实际含义 | 缺少的连接 |
|---|---|---|
| 本次 Z probe | 观察后当前隐状态符号；固定终点分类 payoff | 未绑定价格分箱、仓位、执行和费用 |
| Pocket PRICE | 七个未来价格变化分箱及原固定消费者 | Z、时钟与真实 PRICE 标签未证明等价 |
| ACT/ESCALATE | 冻结父 PRICE 预测正确性；ACT=0、ESCALATE=1 | 不是 BUY/SELL、新候选自身正确性或金融收益 |
| predictive_utility | 负 Brier 按行数及时间折扣送入 utility；proposal 绑定 digest | 不是逐动作 continuation Q，也未完成金融均值–方差目标 |
| financial_episodes | 有行为/结算来源的平仓净现金减报告中的 USD 佣金 | 未覆盖所有融资、税费、未报告费用；未证明当前 Laya 生成轨迹 |

ACT v2 使用训练期固定温度、固定研究阈值和 OOD 拒绝；温度不证明未来概率校准。单类支持不能冒充双类 ACT 训练。把目标改成新候选正确性须另立标签/profile。旧 PRICE profile 用于新权重仅是显式 source-profile adapter / evaluated-adapter 的隔离函数比较器。[C5–C8]

已核 PhaseBelief HiaP32B3 计算 forecast 正负质量与 ambiguity，绝对时钟在 host；ndu_digest 是输入绑定。它不等于 Call/Put、continuation Q 或全局 NDU 已闭合。[C11–C12]

固定完整初始联合 law（含累计收益/费用与历史）、信息/随机化核、策略、转移和完整支付映射时，编辑未被动作消费者使用的价值估计不会改变真实收益分布。改变 law 时，代理接纳需要实际路径耦合和完整收益 error bound；不能用 logit/Brier 差替代。

## 五设计的可辨识边界

记 t=Σq>0、r=q/t、w_h=r(h,+)+r(h,-)、m=Σ_h[r(h,+)-r(h,-)]。固定非负系数 a 的理想 posterior 部分为：

t m Σ_h a_h w_h + t Σ_h a_h[r(h,+)-r(h,-)-w_h m]。

第二项是关联贡献；常数 a 时严格消去。当前二元 Z 的 Bayes 0–1/proper-score 最优只需 q(Z)。joint 可以改善受限或失配的固定 head，不代表该 Bayes 任务需要额外联合信息。

两种独立 Gaussian lift 共用 m，改变 w 只改变非负增益。旧部分 b=0、增益严格正且 m≠0 时理想动作相同；增益零是并列边界。b≠0 时增益可能跨越其阈值。实际一次 F64 物化和两行 F64 dot 必须结合冻结的点误差界，不把理想式当位相等。[C2、C9–C10]

## 尚未触发的八个结果分支

1. **分数变而动作不变：** 只说明 margin/分数变化。raw score 未资格为概率，不能宣布 Brier/NDU 改善或事后挑阈值。
2. **规范 Gaussian 边际较好、固定 head 无改善：** 先查旧贡献 b 与 posterior 增益。最小后续族是一维非负总增益，再考虑 12 系数；不据此断言必须改 encoder。
3. **删除关联较好：** 可检验常数非负 a 或受保护 12 系数，不能推论 joint/历史普遍无用。
4. **同 m 的独立 lift 改变分类：** 按 b 与增益阈值解释，不称新增 Z 信息。
5. **完整 joint 优于匹配独立 lift：** 只归因于当前 head 的关联项；下一步检查原训练/保护角色，不推出金融或停止收益。
6. **规范边际与固定 head 都无优势：** 不自动续训；先核 law、初态、信息集及观察/预测时点。
7. **固定 head 理想区间排除目标符号：** 仅返回 FIXED_HEAD_IDEAL_EXCLUSION。无完整权重域、原父预算及统一 F32 后端界时不得晋级 ACTUAL_DOMAIN。
8. **Z 改善但 actual consumer 没有输入边：** 先做 typed state/time/law/profile/evaluated-adapter 接线与接口测试，不把 probe 增益填进交易报告。

当前所有分支 condition_observed=false。后续可编辑域和必要输入见 PROTECTED_POSTERIOR_FAMILY_ZH.md。

## 到真实价值路径的最小接线

PRICE 先保持真实共享 scorer/LoRA/原嵌套 F32 路径，绑定 state 到其输入的映射。五类 argmax 排除只约束指定类目标，不拒绝 Brier 微调；旧固定 profile 不冒称新候选已重新校准。

ACT 先确定原父正确性还是新候选正确性。前者需要冻结父输出、真实 pooled/raw PRICE 派生 ACT 特征、成熟标签与双类独立支持；后者是新目标/profile。不能用二元 Z 标签替代，也不授订单权限。

Call/Put、First-Passage/Reset 需要真实时钟、触发后转移、终止和代价定义。原单元 boundary/ready 不自动等于交易的 Call/Put/止损事件。先验证受控路径上状态与支付函数一致性。

Continuation Q/NDU 需要每个合法动作后的收益、全路径费用、终止/重置与初始累计收益状态。负 Brier 摘要按真实单位保留。代理下界到真实 NDU 的转移须同概率空间完整收益差的统一 error bound；两个无关联样本的 logit 差不满足这一条件。当前输出 DESIGN_ONLY/MISSING_PREREQUISITE，不声称已接入生产 Agent。

## 新 Pocket 文件观察

2027-01-01 17:24:30–17:24:48 UTC 正常文件 API 读到 HOLD_NEW_TRAINING_FORWARD_WINDOW，114 完成、2 失败、0 RUNNING，候选未变。父/子 candidate.json 完整 SHA 与原绑定相同。未读取 adapter/base 数组、标签或 quote，未启动 H job、刷新或变更服务。

mature_rows/new_mature_rows 在 status 缺失，记录 null/UNKNOWN。旧 registration 的 future_observations=0 带自己的旧 checked_at，不是本次成熟池计数。file_info 与后续内容读取非原子，status 已改变；两个 SHA 不合并。status mtime 不是业务行情时刻。

控制器仍声明每 job 从配置父起步，optimizer 在 job 间重置、episode 内连续。114 次完成不是同一 child 的 114 次累计更新。PRICE 最多 32 行/64 steps；独立辅助 ACT 最多 40 行/80 steps，不更新 encoder/PRICE。规范 owner 未连接与窗口不足保留，不以启动服务假闭合质量。

