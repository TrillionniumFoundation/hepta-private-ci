# 固定 f1f2880：H36、矩形 TV 与控制架构增量审阅

审阅日期：2026-12-29（America/New_York）。源码中的 20261231、2027-01-01 等为仓库原时间标识，不换算为本次工作持续时间。

## 结论

固定提交 `f1f2880faee67f7d4d65aee897a35acc04cd9211` 新增的内容主要推进了**源码接线、原测试的执行准备和条件预算推导**。H36 I/S 原十二项标量测试与完整 P* 重估原八项测试在该快照中均为零次实际执行；两遍 inverse 路线只有经独审的方法和组件计数，尚无实现。当前不能把这些增量写成已获得真实模型质量提升、已闭合在线控制或已测得吞吐收益。

控制架构文档更新为 V8，补入 P*、I/S 和 leased Stem / ClockOrgan 的说明，但 §5.1 与 §6.1 两处旧 TV104 状态文字**未被同步修正**。完整文本比较确认这些句子在旧 8c4 与新 f1 中逐字存在；同一新文档 §5.2 已记录宽律入口及原十项普通测试通过。属于文档口径冲突，不能据此推断运行时故障。

## 1. 固定来源与审阅边界

当前提交根树为 `94292f90cac3d94e510ae9cf344a2cdf21b7e7a0`，父提交 `64a75ee1c8d8a486cdad1130bfffda71ec613bc6`。旧比较提交为 `8c4c8d6e303f4719ed45c0d0488b3c36fdcac799`。

本子任务完整读取固定 f1 的 **17 份文档/方法/接受记录，150,327 UTF-8 字节**，另取旧 CONTROL 原文 45,575 字节并阅读完整差分。18 个正文对象总计 195,902 字节，均独立重算 SHA-256 与 Git blob SHA-1，全部与 GitHub 固定 ref 返回的 blob 身份一致。完整逐件清单、正文副本及比较差分均留在本目录。

本次没有重新逐行审查 58/75/94 件包的所有生产源码，没有导入这些模块或运行其候选、参考、AST、测试、native、模型或 Provider。原 ROOT 接受记录中关于生产源码的检查，是**本次已读取的上游审查证据**；17 份全文的身份核对和这里列出的文档矛盾则由本次独立完成。父任务已有的 179 路径增量清单不被改称为本子任务 179 件全文语义审查。

全部来源前缀为 `research/ndu_portfolio_continuation_20261229/`。最初任务提示的 `research/cell_system_review_20261231/CONTROL_ARCHITECTURE_V2_ZH.md` 在固定 ref 返回 404，随后按固定树找到正确路径；一次整个 research 递归树请求遇 Transport closed，之后只读相关子树，没有改查可变 main 或启动任何任务。

## 2. CONTROL V8：新增内容与仍存在的矛盾

当前 CONTROL 为 **50,933 B**，Git blob `7fba48e45e8341c97dc18aeed37fc3064ba45215`，SHA-256 `b95254976663412b9b6de90b4ed025315317a272d499f6859d2da470b6bb58d7`。旧版为 45,575 B / blob `7fa9511936fd9d282ccd68db5b5cd32b7bc10482`；完整差分保留为 `CONTROL_ARCHITECTURE_8C4_TO_F1.diff`。

实质新增包括：§5.2 完整 P* 同点重估与误差递推；§6.1 I/S 内容终值；§6.2 最新 leased Stem 与 ClockOrgan 接口；四套 9/11/12/8 测试仍未执行的明确范围。它没有修复以下两处旧状态：

| 位置 | 固定 f1 中仍保留的文字/含义 | 与何处冲突 |
| --- | --- | --- |
| §5.1 | 固定律消费者“尚未提供 TV104 宽律接入” | §5.2 已明确宽律消费者完成，原十项集成普通测试实际通过 |
| §6.1 TV104→P256 行 | 将“宽律的完整 NDU value/gradient 消费”仍列为需完成 | §5.2 已有该消费接口；新稳健下界、P*、真实 producer 的状态应分别说明 |

建议将 §5.1 改为：固定律消费者本身不负责选择稳健最坏律；TV104 宽律完整值/梯度消费及原十项普通测试已完成，见 §5.2；新矩形稳健下界、同点 gap 与完整 P* 重估仍按各自源码/准备状态记录，真实后继 producer 继续开放。

建议将 §6.1 对应单元格区分“已完成的宽律消费”“已实现而未执行的新稳健入口”“仍缺少的真实 producer 与闭环接入”。若原表只描述某个旧主线安装点，应直接标明该固定版本及研究入口尚未安装的区别。这里仅提出精确修订，未修改上游文件。

来源：[固定 CONTROL](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md)。

## 3. H36 I/S：解决了目标缺少内容信号，但尚未形成实际闭环

旧 completion/holding 终值只依赖完成进度、费用和缺失罚值，固定进度时对 decoder 内容参数的导数为零。新方法把图像 784 个 F32 像素的精确 MSE、声音有效 PCM 前缀的 MSE/4 加入终值，保留原四模态权重 0.6/0.3/0.4/0.5 和 cleanup。完成标志仍决定内容损失是否生效，未完成模态不会因已有历史输出获得完成信用。

设连续终值为 G，整数尺度 S=10^10；两项加权内容损失合并后只取整一次，得到 G−1/S < G_S ≤ G。对于**相同完整条件模型、完全相同费用、原备份非扩张条件**，单策略与最优值的终值扰动不被放大；已有效的量化策略 gap 可另加 2/S 转到连续终值。这不能吸收新增 host 评分费用、native setup 成本、原规划器数值误差或真实条件律误差。

新方法允许的用途仅为离线回放监督。真实 capture 需要原 JointOwner / FourRegistry、原输入、已提交且尚未确认的 I/S outbox、完整票据和模型绑定；缺失时拒绝，不能自动重跑 decoder 补历史输出。新 adapter 设计要求实际调用原模型，再在 complete_batch 前核对输出字节；不能把旧输出直接当成新执行结果。现有历史定位核对不证明当前 outbox 仍保留。

固定来源给出的层次如下：

| 层次 | 固定 f1 状态 |
| --- | --- |
| 58 件源码包、38 件历史依赖、数学与源码接受 | 已保存；本次读方法、README、两份 ROOT 接受 |
| 原十二项 scalar codec 方法 | 已写入与准备，实际 0；只导入契约和标准库，不覆盖 Torch、owner、capture |
| 当前历史 outbox 可取性 | 未建立 |
| 新 capture / native / 模型 / 训练 | 各为 0 |
| 新的完整固定策略 P256 续值 producer | 未完成；原控制器导出仍是原 binary64 含义 |
| 在线完整费用和净收益 | 未完成；新主机工作未在原四轴 tariff 中定价 |
| 单输入四模态共同语义 | 未建立；仍是四个独立请求 |

准备接受还纠正了一个保管表述：原 58 行的 path/text/bytes/SHA/blob/lines 一致，但 staging 行省略 role 并加入 origin。因此是**正文与身份保留、来源字段显式投影**，不是完整 JSON 行对象逐字不变。准备包 61 个执行源、正常 70 个 pre-manifest 原件/71 个归档成员；原有限 CPU、内存、归档和时限保持，不把执行准备视为成功结果。

来源：[H36 方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/natural_inputs/h36_is_quality_replay_v1/source_v1/METHOD_V1_ZH.md)，7,066 B，blob `147c2518eca61c4cc522f7e3d7f3ce497c4466c4`；[准备接受](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/natural_inputs/h36_is_quality_replay_v1/ordinary_preparation_v1/ROOT_PREPARATION_ACCEPTANCE_V1.json)，4,655 B，blob `755f7ab129402f816ddf9ad4f30e41d5d1c7dcdd`。

## 4. 矩形 TV 与完整 P*：数学目标明确，实际执行仍分层

目标固定为同一图、完整固定策略、同一权重点、固定报告/费用、固定 paid face，以及**不随权重变化的逐节点 TV 球乘积**：

L(w) ≤ R(w)=inf_P J_P(w) ≤ J_P0(w) ≤ U0(w)。

每个节点的最坏行可以按拓扑顺序选择；共享子节点只求一次，保留零质量边和非等深路径。真实集合若被该乘积覆盖，下界仍保守，但逐行选出的模型未必满足跨行共享参数约束。对耦合真实集合使用上界或 gap，还需证明完整模型的可行性。

原 42 件下界实现复用原完整 P0、同次叶子及 TV24 CDF；原 75 件桥接再将 L 与**同一个完整 P0 的 U0/有号梯度**交给 Gap22。新 94 件 P* 实现从本次下界保存的所有行组成完整 P*，重新求同一点的完整值和梯度，再算第二份 Gap；原 P0/P* 两份成对记录都保留。

内部误差最小的模型与总 gap 最小的模型可能不同。原八项测试的设计锚甚至明确要求索引 (inner=1, gap=0)，以避免把新值与旧梯度拼接。代码方案保留完整 lower 包络，支持已有 D_leaf=δ_leaf、D_v=δ_v+C·max_child D_child 推论；没有实际数值计算 D 递推，也不保证新 U* 总低于旧 U0。

| 实现/方案 | 固定 f1 来源状态 | 当前原测试 |
| --- | --- | --- |
| TV104 完整固定律消费 | CONTROL 保存原通过记录 | 十项为历史已报告实际；本子任务未重跑 |
| 矩形稳健下界 42 件 | 源码接受、执行准备接受 | 九项 actual 0 |
| 同点 gap 桥接 75 件 | CONTROL 记录源码接受/准备 | 十一项 actual 0 |
| 完整 P* 重估 94 件 | 源码接受、执行准备接受 | 八项 actual 0，计划三返回/五预设拒绝 |
| 单端 inverse / 两遍方案 | 数学及条件组件预算接受 | 尚无新实现或测试执行 |

不能把八项测试计划中的 15/14 次完整 P0 尝试/返回、25 次 inverse 或 14/13 次 Gap 当作实测计数。当前准备记录也明确 AST/BUILD/测试/候选/模型/native/provider 各为 0。

所有这些推导都是固定目标下的控制/算术结果。对策略再取 max 通常不保持该权重问题的凹性；真实生成器权重更新又会改变模型律、报告、费用与输入表示。因此它们不提供全动态策略、全神经参数或自然任务训练的全局最优结论。

来源：[P* 方法/API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/rectangular_tv_p0_refinement_v1/source_v1/METHOD_AND_API_V1_ZH.md)，12,604 B，blob `d695a956534ffeb929407566d72656b9b859ac6e`；[源接受](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/rectangular_tv_p0_refinement_v1/source_v1/reviews/ROOT_SOURCE_ACCEPTANCE_V1.json)，5,507 B，blob `b4e4dc85f2267522272860f7168e725a277eb00d`；[八项准备接受](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/rectangular_tv_p0_refinement_v1/ordinary_preparation_v1/ROOT_PREPARATION_ACCEPTANCE_V1.json)，6,460 B，blob `b874e70f5b11942a1637f2a93607f96d18c05aa7`。

## 5. 两遍设计的实际价值、条件和代价

新方法保留原 h(u)=(1+ρ)u+λ logcosh u、[-9,0] 盒与 P256 向外算术。对完整合法 rhs=[a,b]，先核 b≤0，沿原 inverse 的像域门求 point(a)，若返回 [l,u]，则利用 g=h^−1 的单调性和 C=(1+ρ−λ)^−1 Lipschitz 界构造：

[l, min(0, u+C(b−a))]。

计算 C、乘宽度及上端必须向外；不能先裁剪非法 b>0 再通过准入。相同 point(a) 分支可保留旧 lower 下端；拓扑归纳在相同叶子、完整准入和稳定排序下保留下界 L 与所选完整行。该区间不保证比旧双端 inverse 更窄，也不保证每个合法 rhs 均在原 128 步帽内成功。

该设计减少的是重复工作组织：共同准入与每叶一次 → lower 选全部行 → 完整 P* 非叶值/梯度 → 一次 Gap。原三遍实现还提供本次名义 P0 的支持平面；新单 P* 路线省去它后，**不再具有原两模型取最小 gap 的同等输出能力**。不能把新路线写成所有输出等价且只提高性能。

原方法和独审使用显式有界原语/Interval 构造计数。单点公共 inverse 上界 84,112，完整双端上界 167,575；独立新命名单点预留 100,000 可覆盖前者，原 200,000 标签与历史计量保持。它们不是库观察计数的总和，也不是 CPU、内存、能耗或真实费用。

本文独立复核以下**整数公式相加**一致，没有重新读取计数依据的全部八份底层源码或执行 inverse：

| 项目 | 逻辑预算 |
| --- | ---: |
| 原完整 P0 组件上界 | 51,707,224 |
| 新单端 lower 组件上界 | 27,065,984 |
| 加上 16J+32，J≤256 | 78,777,336 |
| 假定新薄层 ≤4096+64N+32E，N≤257、E≤512 | 最多 36,928 |
| 条件总界 | **78,814,264** |
| 原三遍实现粗界 | **156,118,384** |
| 原 Work 硬帽 | **100,000,000** |

78,814,264 低于工作帽，前提是尚未实现的新薄层逐行证明并实际按其合同收费。原三遍粗界高于工作帽说明**现有证明不能保证全域形状返回**，不等于已经实测所有大图失败。即使新逻辑预算证明成立，墙钟期限、像域、输入、区间收敛和资源观察仍可能失败；没有测得 TPS、时延或加速比。

来源：[两遍方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/rectangular_tv_p0_refinement_v1/methods/point_inverse_two_pass_method_v1/METHOD_V1_ZH.md)，14,631 B，blob `b51456078f331751818ba8a317cba1aee011e107`；[独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/research/ndu_portfolio_continuation_20261229/rectangular_tv_p0_refinement_v1/methods/point_inverse_two_pass_method_v1/ROOT_INDEPENDENT_MATHEMATICAL_REVIEW_V1.json)，4,982 B，blob `33bfdf10e58344c1ddfb13f1053fdc036305f9db`。

## 6. 对父任务 blocker 状态的影响

- **文档一致性**：两处 TV104 旧状态仍在；可按 §2 精确修正文档，不重写历史接受记录。
- **质量目标**：I/S 已补内容损失定义和接线源码，解除“固定完成度下内容导数恒零”的目标设计缺口；真实输出保管、模型调用、费用和收益的 blocker 仍开放。
- **完整模型配对**：P* 源码提供完整行冻结、同点重估及双模型成对记录的设计；需原测试和实际后继 producer 才能升级验证层次。
- **可扩展性**：两遍条件设计值得实现，但须独立接口/schema，保留原三遍能力与历史；当前没有 throughput 实测。
- **执行准备**：新的十二项与八项均准备到可审状态。是否后来运行，应由父任务按原身份、原输入、实际终态核验；本子任务不启动、不补造、不覆盖固定快照中的零执行事实。
- **全链/Hepta 目标**：自然联合律、共同语义、跨任务收益、Owner 生命周期、P256 固定续值及完整费用均未因这些数学/源码增量自动闭合。

## 7. 交付与实际动作账

本目录保存本报告、完整源身份表、审阅范围 JSON、全部 18 份正文副本、CONTROL 完整差分和所读取连接器正文容器。实际本地操作仅为保存、SHA/Git blob 重算、文本差分和报告组装；未修改源仓库，未发起 Git 写入/PR/CI，未调用模型、native、Provider 或科学套件。所有来源均固定 ref，不把新的目录文件数或元数据检查数计作模型实验。

