# Belief 联合约束的冻结实验与独立验证

本研究针对 Hepta Neuron 的具体失败路径：Belief 校准改善会改变 Call/Put 分数，进而改变停止时间、调用费用或终端符号，导致端到端收益与尾部风险退化。

核心实现把 robust Brier 区间、首个合法 argmax 的严格 margin 和安全 Call/Put 切换条件联合起来。独立的 49 维 LP 和同目标 Adam 用真实 E6 checkpoint 做比较；外部 guard 与纯权重编辑分开报告。

## 当前发布状态

64 开发世界、128 确认世界、12 比较臂、两个评价 law 的正式 Colab 实验已完成，唯一 request 为 `belief-joint-dev64-confirm128-7b12-v1`，科学提交次数为1，32项声明产物全部回收，3735个归档成员核验完成。

完整结论见 [RESULTS_ZH.md](RESULTS_ZH.md)。新 LP 与固定配置 Adam 的整体混合收益和尾部风险均改善，但各有真实世界退化，且开发 producer 合同失败；没有直接编辑全面优于训练的证据。LP 对冻结凸目标的精确最优 gap 上界为4.84e−16；教师固定分支的共享49参数硬约束有严格正违反量下界。该不可行结论不覆盖完整安全动作 union，也不覆盖所有参数域。

独立复核、完整有理数 FOSD、负例与科学图见 `literature/results/actual_confirmation/` 和 `analysis/visuals/`。开发专用的完整安全 union 研究见 [DEVELOPMENT_UNION_THEORY_ZH.md](literature/DEVELOPMENT_UNION_THEORY_ZH.md)，明确属于确认结果曝光后的探索，不能混入原确认结论。

HIA区间核与可逆参数owner的新r2源码和真实资格已在 [Runtime PR558](https://github.com/TrillionniumFoundation/hepta-runtime/pull/558) 发布；Pocket4实际checkpoint、训练状态与行情源阻塞见 [HeptaTrader PR546](https://github.com/TrillionniumFoundation/heptatrader/pull/546)。三者分别报告工程功能、研究模型质量和生产数据状态；没有生产模型采用。

科学代码/方案在新 entropy 之前冻结。原始 E6、历史 6032 个语义签名、旧 B49 和历史 gradient 的身份都有明确 pin；Fresh512 已曝光，不能复用为 unseen confirmation。开发完成后先封存候选，再抽确认世界；全部确认动作先封存，之后才评价两种 law。

## 文件

- `program/`：冻结科学代码、11 项协议测试和完整冻结方案。
- `analysis/`：精确后验凸界分析器、3 项闭式/不可行/坏 dual 测试及中文方法推导。
- `QUALIFICATION_SEEN.json`：旧 278-state 历史 fixture 的完整原 Actor 与两个 law 的集成资格；没有新世界或 entropy。
- `PRE_FREEZE_QUALIFICATION.json`：执行前测试结果及一次已修复的 solver 精度问题。
- `SOURCE_CLOSURE_PINS.json`：私有原始闭包的元数据身份，不含其完整内容。
- `INPUT_RESTORE.md`：私有输入恢复、精确证据 replay 和新实验的区别。
- `RESULTS_ZH.md`、`results/`：全部12臂、两law、168条汇总与3072个逐世界指标，以及失败机制和精确界。
- `literature/`：一手论文、外部指标代码复算、独立确认审阅与明确分离的后续开发研究。
- `analysis/visuals/`：可重建科学图、显示值和来源。

## 判断边界

联合 guard 的随机占优结论要求条件后验被 supplied q 区间覆盖、状态/费用/mask 不变，且继续/停止决策保持。bank[7]±1e−10 是数值 margin，不是统计置信区间。独立 law 的覆盖与结果必须实测。

逐行 controller 可行不代表共享 49 权重能实现。浮点 LP 状态也不是原始 Actor 可实现性证明。实际 producer 验证、有限拟合目标的精确最优性 gap、完整收益分布与 pooled CVaR 是不同证据。

LP 和固定配置 Adam 共享参数域和目标，但不是 compute-matched。当前 OOD 是相对原 E6 训练域；本轮开发包含 32 个该域的世界，不是编辑器的零样本迁移。物理算力价格未绑定，研究风险效用不冒充生产 NDU。没有自动部署或 production model 改动。


## 后续开发结果：完整 union 与实数方向约束

`union_r2/` 保存128个安全分支组合、8次数值诊断和全部失败谱系。136次LP只有一份与父参数逐字节相同的候选。`union_r2/original_actor_validation/` 完成父/候选各466次完整Actor前向：同producer合同466/466通过，概率、动作与收益改进为0；原确认集读取0。跨producer的ULP差异单独记录，不作为编辑效果。

`tangent_cone_r2/` 另含1次开发LP、精确有理证明与独立核验器。在固定保存特征、实数仿射头、实数sigmoid且相对同一实数父预测的模型中，466个Brier必要方向具有严格正依赖且满列秩49，因此逐状态Brier不退化的唯一49参数改动为0。这不依赖原box或动作分支；不推广为硬件F64唯一性或全局NDU最优性。需要改变表示/可写域，或预先登记允许局部权衡的全局NDU预算，才能研究新的有效方向。

该精确结论由独立程序从父body与保存特征重新推导方向，未读取LP数值解/缓存概率，精确验证正依赖和秩。r2目录保存完整固定输入、源、精确系数与独立核验入口；独立核验不运行LP、模型或确认数据。环境被重建后，未完整取回的v1数学工件不冒称已恢复；r2在ROG以新冻结源追加1次LP并重新精确验证，v1仅保留已有持久历史记录。

CCF固定官方代码和独立NumPy数学资格见Runtime PR558的 `experiments/weight/ccf_core_math_20261222_7b12/`。这不是官方Torch路径或真实Pocket4质量复现；实际masked adapter还需要绑定层输入统计与显式参数桥接。


完整中文整合报告：[Hepta_Weight_Space_Research_20261222_7b12_ZH.md](Hepta_Weight_Space_Research_20261222_7b12_ZH.md)。它将Pocket4实际模型、最新论文复核、12臂实验、完整union/精确实数证明、HIA功能与资源诊断分开说明，包含固定提交及真实未闭合事项。
