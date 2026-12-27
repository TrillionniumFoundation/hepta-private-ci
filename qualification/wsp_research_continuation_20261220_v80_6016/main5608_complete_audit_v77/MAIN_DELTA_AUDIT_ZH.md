# main 6134c56 → 5608567 研究增量审计

固定仓库：TrillionniumFoundation/hepta-private-ci。基点为6134c56f77601ed72253dc75ff39f902f8b0bf6d，终点为5608567cfa5573dd4b2efc1a6eab602385aace55。本轮客户端日期为2026-12-20（America/New_York）；原报告中的12月21日与设备原UTC时间戳原样保留，不将不同时间来源强行换为同一时钟。

## 已完成的覆盖与证据范围

完整读取100条commit列表，沿第一父链核对本区间69次提交，无合并、无断链。为避开单次compare的300文件截断，分为7段，提交数依次10、10、10、10、10、10、9；返回文件数95、44、137、100、133、51、47，全部低于300。合并得到595个不同变更路径。

全部原compare内容、父链、路径清单和核对结果保存在本目录。8份选定报告的本地副本逐份核对Git blob身份；另结合此前已读的HCSN、第二批64、hidden-alias与REA固定报告。这里完成的是完整变更清单及主题源审，不声称本轮独立重跑595个路径对应的全部科学计算。其他事件的模型调用和成本不计成本轮新运行。

主要来源：[综合审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_integrated_audit_20261221_a467/REPORT.zh.md)、[研究与实施](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_research_and_implementation_20261221_0b80/README.zh.md)。

## 六模块的实质结论

| 模块 | 新增证据 | 本轮方法应怎样使用 |
|---|---|---|
| 状态表示 | 固定241 own-law图的X85重复类未见最优值冲突；6组H48冲突来自charges零权重，共同行动regret仅约10^-17 | 不能用微小alias解释约0.74根损失；V78五tap应按增加可读出空间审查，不自动称为恢复缺失信息 |
| First-Passage/Reset | 物理reset、GRU reset、策略首次分歧和终点sign不是同一事件；反射HCSN有新的解析、梯度及小型训练记录 | 根据真实调用语义定位；不拿另一事件公式给当前核心定性为bug |
| Call/Put与Belief | 当前两终端分数互补；修正概率会改变停止时机，Continuation偏低时可降低价值 | 联合保护终端/继续的相对间隔，不能任意独立编辑两个互补通道 |
| Continuation Q | 相同196维凸目标接近全局最优，端到端仍退化；关键可达边界被破坏 | 更精确求解相同MSE不是主要剩余原因，目标必须包含root可达行为 |
| NDU | 逐世界CVaR平均与混合CVaR可异号；固定C、单law标量目标有确定性终端最优特例 | 固定分布、价格、风险、允许参数族后才能使用解析构造 |
| 原生编辑 | F64实际196字回滚、v8整数准入及v9缓冲核均有原执行记录，live ABI与owner桥接仍不同 | 3072存储事务不等于完整HIA价值验证已闭合 |

## 同目标求解已经排除一个错误归因

联合196参数直接解与PGD500/2000在134,211状态上动作相同。保存的精确QP审计将直接解距受限最优的上界约束到5.15×10^-15，PGD2000约6.55×10^-19；平均根收益仍为负。development174/state18首次分歧概率为1，根损失主要来自Continuation，终端贡献为0。

因此“直接编辑替代BP”不能仅证明更快达到相同代理目标。根节点新增保护响应—预算球解析法，只为固定二次问题提供最优性基准；它必须另过策略质量门，不能把数学最优称为NDU最优。

## 组件协同和第二次确认

完整2^3交叉替换表示、Continuation、Belief后，单组和双组平均效用都下降，三组共同替换才在首批64出现正均值。随后16模型先冻结，再取得第二批32 IID+32 OOD：4个BP与8个闭式表示传输相对E6的两law平均效用全部为负；两个READ49根指标为零。

BP A2的independent均值从首批约+0.03301变为第二批−0.02134。8个传输在开发177上也全部降低根效用，故失败不只是域偏移。传输依赖已经训练的teacher，新增0 BP不代表能力来源没有训练成本。

这与本轮Qwen九臂“三切片联合才有效”的观察相容，但不是同一模型、任务或因果实验。公开首都任务正例不能代替Hepta稳定收益。

来源：[八组消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_factorial_components_20261221_a467/README.zh.md)、[第二批64](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_e6_transport_confirm64_20261221_a467/REPORT.zh.md)。

## SCAN与CoreTab的正例和比较边界

公开SCAN 257字编辑为2563/2568新组合、996/1000旧组合；same257短程BP为0/2568与996/1000。但L2改动约9.7396与0.07428，监督和探测信息不同，不能把差距单独归因于有无梯度。三种其他训练支持按冻结CE选回父模型；大网格中断、未知部分步数及缩短后的80次真实更新全部保留。

CoreTab churn round02已通过正式Colab重放，五折AUC、34个网络F64字及预处理与作者保存内容相同。作者从零构造网络的LLM搜索费用没有在该重放中重现，原逐行OOF输出也不可供逐字比较。

这些结果补足方法复现库；新GPT程序发现仍需真实胶囊、实际新调用和唯一候选。重复重放已成功程序不能冒充新发现。

来源：[SCAN训练对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_scan_backprop_comparison_20261221_a467/README.zh-CN.md)、[CoreTab](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5608567cfa5573dd4b2efc1a6eab602385aace55/research/hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1)。

## Pocket4未来行情评价没有证明能力提升

另一路evaluation-only WATCH自然成熟后取得226行，时间窗口有重叠，不能当作226次独立市场试验。16个固定对象没有增加正确答案；current与直接ridge均10/226。无保护ridge有205行ACT原字变化，保护版本保持ACT但没有新增正确答案。

静态检查226行的收益单位、七类边界、期限、marker与标签，未发现简单错位。七选项分别取得marker hidden后通过同一个共享标量scorer；末层不是七条可命名为涨跌类别的权重行。cls元数据与tokenizer差异应追溯来源，不能据此直接修改首token。

本轮未重新前向226行，也不把它们回填为拟合/权重规划输入。它们与本轮32训练行、40保护行的rank和预算分析互补，数据角色不合并。研究WATCH成功仍不表示生产collector、订单restart追账和成熟标签链闭合；没有删除journal、跳过catch-up或券商操作。

## NDU解析结构与未完成的机器证明

固定混合世界权重、信息收集路径C、终端到达概率、提交方向、调用价格及风险系数后，对平均收益减线性调用成本再减非负CVaR项，可枚举有限损失原子阈值，再按各终端仿射系数的符号选择提交/STOP，至少存在一个确定性全局最优控制。

该结论不覆盖硬均值/风险门、多law minimax、任意共享网络、候选相关路径或隐藏world-ID查表。原305实验没有因此改门；160项完整构造封存还不能代替全305与independent-law质量评价。

风险hinge三版代码的独立机器返回等价最后义务在固定时间内均为UNKNOWN，尚无native/VM评价。本轮不重投旧未知请求，也不以参数存储事务成功替代风险算子证明。

来源：[全局NDU数学](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_global_ndu_risk_construction_20261221_0b80/MATHEMATICS_REVIEWED.zh.md)、[固定C续接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/resource_continuation_v4/README_ZH.md)、[hinge状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5608567cfa5573dd4b2efc1a6eab602385aace55/research/wsp_risk_hinge_compiler_20261221_0b80/Hepta_Risk_Hinge_Native_Proof_Status_20261221_0b80_ZH.md)。

## 本轮剩余任务的验收依据

V78五tap诊断、新GPT发现、3072原生cohort及真实父预算数学分别对应不同缺口。需要的结果依次是：语义方向实际证据及完整约束延伸；真实新程序与唯一候选评价；源绑定的全3072字往返；预算内可实现且有效的编辑。相同支持不表示相同范数，相同loss不表示相同动作，局部动作修复不表示root收益。原失败、负结果与资源未知均保留；完整路径清单不代替全部科学目标闭合。
