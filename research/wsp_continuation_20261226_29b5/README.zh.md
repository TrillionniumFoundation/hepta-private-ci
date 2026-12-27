# Hepta WSP：2026-12-26 新增研究

**第十一批，纽约时间2026-12-27。** [综合报告](ELEVENTH_BATCH_FINDINGS.zh.md)补齐[HIA初始终端控制与共享前向接线](native_root_control/NATIVE_CONTROL_RESULTS.zh.md)：127,458次原生规则调用全部相同，另80旧输入的248完整预测与248原生调用组合资格及独立复核通过。[两个既有开发世界的共同策略](common_policy_attainment/COMMON_POLICY_FINDINGS.zh.md)在两种law下保住四项预算，并精确达到相对各自父策略最坏NDU增益的继承上界；绝对NDU目标另行继续。[真实Laya前置审计](laya_lineage_dependency/FINDINGS_ZH.md)落实样本暴露缺口和PRICE改变后不得复用旧ACT hidden的依赖检查。未新增质量样本或部署生产候选。

**此前工程增量：完整共享前向复放已完成。** [实际结果与成本](shared_root_forward/SHARED_FORWARD_RESULTS.zh.md)报告32,768个已保存世界的126,264组完整预测、6,313,200个F64字全部一致，整进程CPU57.615649秒。解析表示调用从对应未共享路径的126,264次降至32,768次，encoder降至56,142次。同任务固定ABBA的四候选CPU时间比为1.4464，B17单候选0.8443的减速也完整保留；该测量不是普遍速度定理，也未新增质量样本。新HIA初始终端控制核另行验证，尚未混入本冻结复放。

**第十批质量研究，纽约时间 2026-12-27。** [第十批报告](TENTH_BATCH_FINDINGS.zh.md)及[完整 32,768 OOD 结果](root_terminal_32768/ROOT_TERMINAL_RESULTS.zh.md)已保存原始证据并完成两路独立复核。BallDirect、BallAdam、FullMLP 三个带公开范围和初始终端保护的新计算图通过本轮条件模型质量门；B17 失败。原九臂 216 项质量门仍全部未通过，新图结论不改变旧门，也不包含直接编辑对 Adam 的统计优胜结论。

本批新增的 [Laya 末层可行性检查](laya_last_layer_feasibility/FEASIBILITY_ZH.md)绑定真实基础末层和 LoRA 源码，指出冻结偏置、F32 因子可表示性及 PRICE→ACT 值依赖。完整成本、共享计算位置与控制开销边界见[成本报告](root_terminal_32768/AUXILIARY_COST.zh.md)。下方保留各批当时的结果与明确范围。

**第九批结构复核及来源校正。** [Belief、STOP 与风险公共偏移](belief_stop_structure/BELIEF_STOP_AND_RISK_OFFSET.zh.md)补充了 5,620 条保存前向记录的实际检查与仿射刚性命题整理；[来源承接表](belief_stop_structure/PRIOR_WORK_ALIGNMENT.zh.md)明确 STOP 几何、风险公共偏置与全局阈值分解已见 12 月 21 日研究，完整 DP 和四约束优化已在 12 月 22 日执行。自身 Belief 与 STOP 输出次数不用于推断实际遗憾，原算术与记录结果保持。

E6 的 raw→physical→generator→tables 数值依赖检查已在 Runtime [ba4ff924efcf02d166394bf6da010631de2f4eac](https://github.com/TrillionniumFoundation/hepta-runtime/commit/ba4ff924efcf02d166394bf6da010631de2f4eac) 推送并读回。元数据单改、继承不变 core 与实际完整重建的角色分别记录。

**第八批记录。** [第八批报告](EIGHTH_BATCH_FINDINGS.zh.md)汇总全世界校准的实际 E6 状态图接入、尾部保护与旧样本开发结果、环境律歧义的严格数值例、Laya 配对评估准备及第六次资源预检。Runtime 已推送可调用研究 CLI、原生正逆写和独立回执关联核验。旧九臂 216 项严格质量条件仍全部未通过；新的 32,768 OOD 固定末点研究另行冻结和报告，不能追溯改变旧门。此前各批保留当时证据与范围。

**第七批记录，纽约时间 2026-12-27。** 九臂新留出完成 68,515 次完整 Actor 前向、18,432 个条件分布，216 项严格质量条件全部未通过。新精确软目标上界说明，求解该目标近乎最优仍不能保证动作保持。最新结果、真实 Laya 捕获准入与工作区重置后的证据状态见[第七批报告](SEVENTH_BATCH_FINDINGS.zh.md)和[六模块清单](SIX_MODULE_STATUS_20261227_ZH.md)。下方各批次保留当时的记录。

本目录与前一轮 `wsp_continuation_20261225_3b67` 分开，记录新增实验、实际模型身份与实际成本。Pocket4 Laya 与本轮 E6 研究 Actor 是两个不同模型。

## 已完成的结果

- Pocket4 当前 Laya checkpoint 的版本绑定读取、完整文件哈希核对、170 个张量元数据、2,379 个适配器参数数值检查，以及三个实际编辑层的低秩几何诊断。调度快照为 RUNNING=0 / ADMITTED=0，当前候选创建字段为 2026-11-04。
- WSP4VLA 官方固定 commit 的 20 次机制实验，含配对错误、软保护冲突、联合求解和正交变换消融。这里只报告机制复现；官方源码未复制入本目录。
- E6 原完整单时刻目标的 shared147 线性不可行性，用原始 binary64 特征构造精确有理对偶并独立重建检查。结论只针对固定锚定线性问题。
- 六个可实现安全停止子集的 LP 提案，与同数据、同 49 维方向、同目标、同菜单的 6,144 步 Adam 对照。两者在 TRAIN 上改变同两个动作，四个完整 PMF 指标精确一致。
- 第一次新留出：128 对 IID/OOD 世界、3 个完整 Actor、2 种环境律，实际完成 1,536 个完整条件 PMF 和 5,620 次模型前向。Direct 和 Adam 的 pooled mean 都下降；Direct 的 J 增加来自较少调用和较低尾部风险。18 个有限样本联合门全部未通过。
- 标准库独立检查器重算全部 9,090 个浓缩界坐标及 72 个汇总下界。宽置信界表示总体证据不足，不等于证明总体退化。没有部署候选。

## 第二轮机制消融已完成

原生HIA时钟门在512对新样本中完成15,390次真实选择，全部完整预测字检查通过。1,024个世界、5臂、2种law共10,240个完整PMF；38,118次策略前向另加66次参考前向。Gated Direct与Gated Adam的pooled mean和J在两个law下仍下降，30组总体联合门全部未通过。独立标准库检查器重算15,150个浓缩界坐标。原生质量核也实际拒绝全部30组下界。

执行作用域正确与价值改善是两个验收条件。动作审计还发现1次Direct/gated Direct把原本终止改成继续；只限制tick并不能禁止这种反转。下一机制据此明确要求只允许父继续→候选终止，并用完整条件收益分布比较收益。

## 第三轮与第四批结果已完成

第三轮七臂研究完成 1,024 个新世界、14,336 个完整条件分布和 63,400 次完整 Actor 前向。FOSD + Direct、FOSD + Adam 在两个 law 的 pooled mean、CVaR、调用和 J 上均取得经验改善；42 个原定总体联合门仍全部未通过。完整结果与同样本对照图见 [第四批研究报告](FOURTH_BATCH_FINDINGS.zh.md)。

新模型条件统计利用解析守卫的非负结构，在原样本上得到额外抽样为零的尾积分下界：Direct 的 J 下界为 12431/157286400，Adam 为 743/31457280。其全世界模型律与抽样假设保留，不改变旧经验门结论。

固定 TRAIN0000 的有限模型三分量受约束最优策略已完成精确全局上下界相等验证。9 字权重候选没有实现这个世界的最优策略；新的独立 46 字候选已通过 2,772 次完整 Actor 前向与 256 个 TRAIN PMF 验证，只改变预定状态。成功、失败和 Unknown 求解状态全部保留。

工程增量包括已测三输出共享表示的约 2.34 倍接口 CPU 加速、实际 F64 参数写入与逆写、13 项故障恢复资格。数值执行、统计范围和机器证明支持分别记录。

## 第五批：实际 Belief 修复与 Laya 同预算对照

新的17字Belief候选已通过完整Actor与128个TRAIN联合分布检查；46字候选也已精确实现固定世界的受约束全局最优分布。真实Laya的原历史源码、父子同输入校准与实际LoRA增量已经重放核对。HIA参数正写、数值拒绝、逆写与宿主持久恢复已连接并推送运行时仓库。详见[第五批研究报告](FIFTH_BATCH_FINDINGS.zh.md)。这些新增事实不改变先前三轮总体质量门未通过的结果。

## 第六批：匹配训练比较与组合反例

球约束直接编辑、末层 Adam 与新增全 MLP Adam 均已通过原完整 Actor 测量，保留代理拟合改善但策略退化的负面结果。Q46 与 Belief17 的直接组合也出现额外决策交互。详见[第六批研究报告](SIXTH_BATCH_FINDINGS.zh.md)。第六批记录时新留出候选仍在冻结准备；第七批保持该冻结候选执行。

## 阅读入口

- [Pocket4 当前 checkpoint 去敏诊断](CHECKPOINT_AUDIT.public.json)
- [WSP4VLA 与最新方法](official_solver/NEW_MECHANISM_AUDIT.zh.md)
- [E6 数学与机制定位](math/E6_Weight_Editing_Findings_20261226_ZH.md)
- [Direct 与 Adam 完整比较](comparison/E6_Direct_Adam_Comparison_20261226_ZH.md)
- [实际留出经验包络](holdout/EMPIRICAL_POOLED_ENCLOSURES.json)
- [总体统计下界](holdout/PAIRED_STATISTICS.json)
- [独立统计复核](holdout/INDEPENDENT_BOUND_REVIEW.public.json)
- [原生时钟门完整消融](clock_scope/audit/E6_Native_Clock_Ablation_Audit_20261226_ZH.md)
- [六模块实际源码审计](SIX_MODULE_AUDIT_20261226_ZH.md)
- [第三轮冻结设计](model_fosd/FOSD_HOLDOUT_DESIGN.json)
- [第四批结果、精确规划与结构统计](FOURTH_BATCH_FINDINGS.zh.md)
- [最新 Pocket4 状态](POCKET4_LATE_STATUS.public.json)

本仓库为公开仓库。公开文件包括原创方法代码、协议、汇总和身份哈希；完整权重、逐状态激活、私有世界与 entropy 保存在独立私有证据包中。复现完整模型实验需要对应私有资产和原 TRAIN 输入索引，不能将公开汇总冒充完整数据包。代码使用既有环境；未修改生产交易、模型晋级或训练保护条件。
