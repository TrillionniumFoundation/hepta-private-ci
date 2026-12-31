# WSP V6：实际目标、状态消融与全局 NDU

这份增量接续同一研究分支中的 V1–V5 原始记录。最实质的新结果是：在真实 HCSN PenDigits checkpoint 的同一读出支持上，解析平方目标编辑把正确数从 2909 提升到 2987，但真实 CE/NDU 目标训练分别达到 3353/3354；进一步固定头消融表明，原模板头没有充分利用现有解析状态。实际 Pocket4 adapter 也已取回并完成一次固定因子审计。所有结果保留对象、预算、负结果与恢复记录。

## 1. 实际质量与目标错位

对象是已有 HCSN V5 的 `pen_heads.npz`，430 个模板检测器、13 个张量，SHA-256 `fc4fe4804d7440392b988fe2ca2fc288e7baeb9203ee418f716fdb7189f23fbb`。它并不是 Pocket4 HeptaTrader，也不是 speech CURRENT。1000 TRAIN / 495 validation 与四个预定正则项下选定候选，随后只做一次冻结的 3498 条官方测试重放。开发与测试数据在项目历史上已暴露。

| 方法 | 正确数 / 3498 | CE | Brier | NDU |
|---|---:|---:|---:|---:|
| 原模板头 | 2909 | 0.563202 | 0.244395 | -0.739325 |
| 解析 Direct | 2987 | 0.573266 | 0.251107 | -0.699510 |
| CE 目标训练 | 3353 | 0.168744 | 0.065279 | -0.316133 |
| NDU 目标训练 | 3354 | 0.167560 | 0.065409 | -0.313733 |

Direct 的 NDU 增益来自标准差惩罚下降超过平均 log-score 的退化。其准确率与尾部损失改善，平均 CE/Brier 则恶化。梯度方法整体更好，但最差单例损失更大。NDU 与 CE 只差一例，不构成普遍优越性的证据。

三方法共享 161×10 独立参数支持、四候选和每家族 20 亿主要稠密 MAC 上限，实际花费不同。所有候选均物化到原 430×160 权重及 430 偏置；比较中的梯度是冻结特征的读出训练，并非全 backbone BP。拟合 5.239109 秒 wall，冻结重放 5.624055 秒 wall。完整指标、置乱/零/常量对照、参数支持、成本与审计见 [pen_objective/RESULTS_ZH.md](pen_objective/RESULTS_ZH.md)。

![Quality tradeoffs](figures/Hepta_WSP_Quality_Tradeoffs_20261230.png)

## 2. 实际权重消融定位到了什么

三组干预直接修改原参数：`W[:,C]=0`，`b += W_old[:,C] mu_TRAIN`。另外四组是源程序动态反事实，分别标注，不能称为原 checkpoint 中不存在的权重已经修复。

| 干预 | 原头 | Direct | CE | NDU |
|---|---:|---:|---:|---:|
| 完整基准 | 2909 | 2987 | 3353 | 3354 |
| z 均值权重编辑 | 365 | 306 | 2333 | 2308 |
| a 均值权重编辑 | 2938 | 208 | 3337 | 3333 |
| b 均值权重编辑 | 2950 | 996 | 3309 | 3309 |
| 每帧重置 | 2944 | 918 | 2693 | 2725 |
| 无补充项 | 2926 | 355 | 1572 | 1886 |
| 合并正反驱动 | 2910 | 676 | 1622 | 1636 |
| 中性常量驱动 | 2844 | 614 | 1730 | 1741 |

原头的 a/b 均值编辑同时改善准确率、CE、Brier、NDU；它们是预先固定的依赖诊断，全部恢复，未按测试结果选为新模型。CE/NDU 在失去 z 后仍保留明显能力，说明 a/b 含有原头未充分利用的信息。Direct 的大范数增量与消融脆弱性同时出现，是相关特征抵消和目标错配的线索。

本轮保留全部 32 组完整十类 logits、四组基准 detector 输出及实际编辑参数。独立标量审计补齐原头/Direct/CE/NDU 的完整 Brier 证据；旧三组 null control 仍保留前轮审计范围。共 60 次完整读出、12 次部分参照乘积、28 次完整恢复，原始文件不变。详见 [pen_ablation/ABLATION_RESULTS_ZH.md](pen_ablation/ABLATION_RESULTS_ZH.md) 与 [机制映射](pen_ablation/MECHANISM_MAP_ZH.md)。

![State ablations](figures/Hepta_WSP_State_Ablations_20261230.png)

## 3. Pocket4 的真实权重与运行状态

本轮正常只读接口恢复后，取回 9988 字节真实 adapter，SHA-256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。末层是共享标量评分器 A[1,768]、B[1,1]。rank=1 对单行有效权重没有额外表达限制，不能套用“七分类仅有一条方向”的解释。

预先固定 A/8、8B 的 769 个 F32 缩放/往返及 768 个有效乘积均精确保持。普通 SGD 的局部有效度量条件数从约 1937.764 变为 1.473；部署使用 AdamW，且嵌套浮点线性运算尚未获得实际隐藏特征验证，因此这不是推理等价、收敛加速或收益提升。零模型调用、零 candidate/checkpoint 写入。详见 [pocket4_factor/README_ZH.md](pocket4_factor/README_ZH.md)。

2026-12-30 19:36:59.979 America/New_York 的控制器快照为 114 completed / 2 failed / 0 running / 0 admitted，仍保持 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`。可用内存约 6.47 GB，低于 8 GiB 门槛；PSI full avg10 已为 0，不能继续将旧 PSI 压力描述为当前原因。HIA job-start index 的 owner 不可用与正常 SSH 可达是不同状态。快照是该时刻的事实，不承诺以后状态不变。

## 4. 两项数学推进

固定外部结果 `F(y)=E[y]-beta sqrt(epsilon+Var(y))`，概率 p_i>0。至少两个结果时，其全域坐标单调性的充要条件是 `beta <= min_i sqrt(p_i/(1-p_i))`。均匀 n 个结果对应 `1/sqrt(n-1)`。β=0.1 在 1000/3498 个无界 log-score 上不具有普遍单调性；附带精确有理数反例和有理区间曲率证明。

满足单调条件后，冻结 affine logits 的 CE 复合 NDU 风险再加正 L2 是强凸目标，可用残差/梯度误差界验证全局最优近似。使用导数的优化仍明确称为使用导数，不能因为不反传 backbone 就改称完全无梯度。现有 β=0.1 试验不回改目标。

另一个精确有限反例证明：物理状态 reset 相同而累计财富不同，最优 continuation 动作可以不同。仅编辑末层不能从已经碰撞的表征恢复历史；保留财富/折现/适当 belief 后，NDU 可嵌入二次终值效用的外层优化。四策略枚举覆盖该有限模型的随机策略，结果有严格有理区间差。它不构成实际交易收益实验。

数学原文、一次执行的 checker、结果及两位独立审阅意见保留在 [theory](theory/)。须一并阅读 [适用条件补充](theory/CONSOLIDATED_SCOPE_ADDENDUM_ZH.md)，尤其归一化 ridge 目标的反缩放因子及有限二阶矩条件。

## 5. 原生子系统与生产边界

HIA 原生 65×4 Q28 LDLT 已完成 48 个有限资格例和一次真实 TRAIN 子问题桥接，具有独立精确残差/误差界。新 packed161×10 版本已在同样 64 KiB 单 buffer、六 loan、原主元和范围门槛下完成 30 个冻结合成例及独立输出审计；完整真实 161×10 TRAIN 桥仍需保持原正规方程的数值缩放协议。真实完整参数支持需要 69,230 个物化项，超过当前 artifact patch 的 1024 元素上限，也未通过正式安装 owner 采用。

运行时来源与新 F64 事务代码见 [hepta-runtime PR 763](https://github.com/TrillionniumFoundation/hepta-runtime/pull/763)。独立 288 例精确 Fraction/F64 范数审计与 9 个 Rust 数值测试已通过，完整 CI 状态应以具体 commit 的 GitHub 结果为准。Resident spool 的不可变发布修复、并发/崩溃测试见 [HeptaTrader PR 547](https://github.com/TrillionniumFoundation/heptatrader/pull/547)；尚未部署到实时控制器。

状态表示、First-Passage/Reset、Call/Put、Belief、Continuation Q、NDU 必须分别绑定实际执行路径。PenDigits 的有向 first-passage 代理和连续补给状态，不能替代不存在的 Bayesian posterior、事件 reset 或金融价值控制。最新论文的结论与本次复现范围见 [LITERATURE_UPDATE_ZH.md](LITERATURE_UPDATE_ZH.md)。

## 6. 文件与复现范围

公开包保留全部预定对照和负结果、原执行源、聚合结果、协议公开投影及原始 SHA。实际权重、逐样本输入/输出、设备路径与传输凭据不随此公开包发布；已有授权的原始证据通过用户的私有文件保存。公开投影与可执行原协议分别标识。不能用删改后的公开投影伪装原始结果字节。

本次工作是连续推导、代码审阅、实际实验和提交，没有创建每小时续研任务。现有结果不表示原目标全部闭合，也没有以一个长时间空跑替代研究。剩余实际 owner、完整模型事务、独立新数据及金融终值控制均保持明确状态。
