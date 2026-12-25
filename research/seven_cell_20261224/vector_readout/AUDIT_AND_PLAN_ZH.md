# Hepta 细胞系统：架构判断、七谱系增量与 HIA 开发出口

2026-12-25。本轮固定 main 为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`，
七细胞研究基座为 `68d5180bbc9602e38489528eb76b3cc565b6a800`。
本轮新增实现、运行结果见 [README](README.md)；本文件讨论整体架构与研究出口。

## 一、结论与覆盖

Hepta 具备建立可恢复、有状态、可分化细胞系统的工程基础。建议保持
**一套共同执行规范、四类内核、七个职责谱系、按收益变化的实例数量**。
需要重构实际状态消费、调度和学习接线；已有 owner、journal、版本绑定及效果提交机制应继续复用。
当前记录支持有限机制和有限任务的自修改，不支持“通用强 RSI 已实现”或“全面超过所有 agent”。

本轮重新枚举 main 全部 18,326 个跟踪路径和当时的 5,920 个远端 heads。
由路径推导 2,468 个目录、23 个顶级目录；`codex-rs` 10,423、`research` 4,943、
`tools` 1,193、`qualification` 683、`docs` 244 个路径。
main 的 13 个 `.hia` 文件全部位于 research，未见 `.hepta` 后缀。
这里的 main 统计不代表其他 HIA 分支没有实现。
目录及引用清单完整枚举与关键调用链语义审阅是不同覆盖层级；本轮没有声称逐行复审所有分支。
上轮较广的树与语言扫描及其边界保存在[基座 README](../README.md#二仓库覆盖及版本边界)。
本轮未恢复 main 已撤回的敏感原件，也未读取旧研究的封存正式 E。

### 已有增量应复用

- [主线角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-types/src/cell_role.rs)
  是 11 个语义枚举值；运行时 `CellDefinitionV1` 没有按七谱系通用分派。
  HNMF 的七类记忆群体是另一套分类。
- [typed-owner 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f42e3301166abb982cf98653c71f2cee1fd436d9)
  已有 sealed `CellKernelV1`、泛型 checkpoint、第二种 Temporal 内核和冷恢复兼容。
  保存的历史 gate 为 330 passed；本轮未重跑该 Rust gate。
  production provider、异构 microbatch、分裂和迁移仍需接上泛型路径。
- [MEM next-use 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/77db76adc3fde321d5b21cd4d3daac2f619e5225)
  已有 append→sync→witness CAS、原锁内 currentness 检查、原 clock/owner 绑定及普通 reader 消费真实 head。
  保存的历史 gate 为 593 passed、10 skipped；这不是本轮执行结果，也不是断电或新任务泛化证据。
- 七谱系基座已经记录 43 个 HIA 数值核、50 个新进程恢复核对和真实迟到反馈。
  研究宿主与默认产品仍是两条路径。角色名、内核数量和单测数不能换算成完成率。

## 二、如何选择“干细胞”

基本单位定义为带谱系、版本、状态和受限端口的计算单元：

`Cell = (identity, lineage, role, kernel ABI, parameters, fast state, eligibility,
         time constants, typed ports, budget, generation)`。

共同 stem 包含共同执行契约与可共享的不可变 encoder。每个实例保留私有小头、状态、
资格迹及更新规则；按任务条件分化，而不是给每个实例复制完整大模型和工具进程。
同一 encoder 的缓存键至少包括输入内容、可用时点、缺失掩码、用途及 encoder/preprocess 版本。
不能仅凭文本相同复用跨时间或跨权限的观察。

四类初始内核是：小型数值头、显式时间的动态核、持久读写核、确定性服务核。
它们共享宿主生命周期，不要求拥有相同 checkpoint 字节布局。
具体 encoder 先采用当前实际可部署版本作为冻结基线，比较独立编码、共享编码、共享加私有适配器。
选择指标为任务质量、负迁移、冷启动、驻留内存、总延迟和训练成本；不能仅按参数量选择。
语音和图像前端可不同，时间/缺失/来源接口一致即可。

七是目前合适的职责划分，不是生物学或最优化定理。谱系内允许时间常数、容量、
私有秩、回放率连续变化；只有冲突长期状态或净收益值得时才产生新实例。
仓内 7..128 实例及默认最多两个可塑实例是研究配置，不能当成最优数量。
先比较一个通用单元加七端口、固定七实例、连续表型七谱系、再加分裂合并四组。

## 三、七类的实际进度与具体下一步

下表基于[已有逐角色源码映射](../ARCHITECTURE_ZH.md#3-七个职责的实际进度和下一次实验)
和上述两个未合并增量。每一行均须沿普通任务起点追踪到下一任务消费。

| 谱系 | 已有研究/工程实现 | 主要剩余缺口 | 下一项 HIA/集成工作与验收 |
|---|---|---|---|
| PERC 感知 | Q24 小头、掩码、共享编码研究、vote_encoder；部分序列配置仍仅标量投影 | 真实多模态 stem、完整特征和时间身份进入默认路径 | 批量 feature-window ABI；同输入共享/独立编码逐位核对，再测任务质量和负迁移；本轮 matrix readout 解决共享向量消费的一部分 |
| MEM 记忆 | MemPair/CJ04、版本信用、durable parameter journal、真实 reader next-use | 参数记忆尚无同路由 exact reader 优势；跨进程断电与迟到信用释放未全部验收 | 检索和写入分开计费；回放/撤销/迟到/重启注入；对比精确键、同成本检索、均匀回放；学习 schema 属后续候选 |
| PRED 预测 | GRU/BPTT、SSM、Temporal 隐式 Euler、gain_predict、时序研究 | 原头范围/表示限制；跨域和不规则时间的质量 | 先用本轮向量头解除旧盒并核对量化；再加多时域概率输出、显式 dt、校准；对比持久值、岭回归、GRU、SSM |
| CTRL 调控 | NDU 有限决策、WRITE/HOLD/RESET、view_gate、继续价值核 | 局部改进不保证总效用；路由、通信、等待成本可能反超 | 从真实 MEM/PRED 后果构造继续/停止/询问价值；与同信息阈值和动态规划比较；用完整费用后的动作遗憾验收 |
| ACT 执行 | 请求身份、结果读回、未决恢复；HIA claim_read 有限计费读取 | 研究模拟读取不等于真实工具效果闭环 | 在原宿主接可撤销任务；提交前后中断，确认重复交付不重复效果、未决可恢复、后果独立可读 |
| VERIFY 验证 | 转移、来源、冷读、loss 与错误变动检查；本轮全批预校验 | 错误拒绝率、评估污染与相关错误尚需实际流量测试 | 精确数值 checker 与训练评分员分开；正常边界+错误输入共同验收；锁定正式评估版本和相关性处理 |
| LEARN 学习 | 资格迹、局部训练、权重编辑、候选发布、合成改进器交换 | 112 次迁移选择全保持；改进器第三代并无稳定优势 | 先校准和向量头；MEM/PRED 四种更新组合；再让更新规则/记忆设计成为候选；固定底座交换改进器，计入搜索和验证成本 |

Communication 是所有谱系共有的传输能力；CTRL 合并 Value、Decision、Planner、Router，
其余分别映射 Representation、MemoryRead、Predictor、ActionProposal、Evaluator、Plasticity。

## 四、必须保留的反证与设计含义

[memory-v6 历史报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/qualification/memory-cell-v6/RESULTS.md)
记录 known language 128/192、OOD false accept 13/96，未过门；参数 reader 对同路由 exact reader
没有准确率增益，延迟约 1.80 倍。完整搜索成本下 split 两预算均 0/5 净收益，
learned routing 工作量比强固定路由高约 39.3%。这些是历史记录，不冒称本轮复跑。

[两代迁移](../TRANSFER112_ZH.md)的 112 次选择全部保留父代；96 个实际更新在同一后续
350 个窗口均更差。这 96 对不是 96 个独立数据域。
[改进器交换](../DISCOVERY_ZH.md)第三代对初始程序 1 胜 5 平 2 负。
更新成功、程序可编辑和净能力增长应分别衡量。

[SITE 下界](../SITE_THEORY_ZH.md)给出旧49参数头在曝光C区段的平方损失下界约0.09040789，
而同六通道趋势岭回归诊断值0.036989。信息投影秩与读出范围限制先于优化器。
因此本轮优先扩大明确数值域并提供真正向量输入，随后用新域检验；曝光C只作开发复算。

## 五、近期研究转为可检验干预

这些是软件实验假设，不把生物观察直接当成 Hepta 的性能证明。

| 原始研究 | 对 Hepta 的具体启发 | 必须保留的对照 |
|---|---|---|
| [Nature 2025：皮层细胞连续分化](https://www.nature.com/articles/s41586-025-09644-1) | 固定谱系中允许连续表型和阶段性分化 | 固定七类、连续配置、额外分裂同预算比较 |
| [Nature Communications 2026：GLE](https://www.nature.com/articles/s41467-025-66666-z) | PRED/LEARN 的局部时空信用、资格迹与在线动力学 | 同信息 BPTT/adjoint；局部学习不等于无需梯度或无需训练 |
| [Nature Communications 2026：iTDS](https://www.nature.com/articles/s41467-026-70920-3) | 慢输出统计调制可塑性，抑制更新震荡 | 同回放预算、普通衰减、固定学习率和 BP；慢调节不单独升格为新谱系 |
| [Nature Neuroscience 2026：星形胶质时序](https://www.nature.com/articles/s41593-026-02448-0) | MEM/CTRL 保存慢变量和跨事件状态 | 时间常数匹配的普通平滑器；相关观察不证明软件必须模拟胶质细胞 |
| [PNAS 2026-12-14：目标配置动作编码](https://knowledge.uchicago.edu/records/n4ydr-xzm14) | 固定观察改变目标/费用，测试CTRL动作是否按效用变化 | 目标打乱、普通条件策略、同信息最优阈值 |
| [Science Advances 2026-11-25：价值及不确定性](https://www.science.org/doi/10.1126/sciadv.aej2870) | 联合估计价值、置信与相关错误 | 单头校准、独立核验、同费用多头；相关头不能当独立投票 |
| [aNCA，NeurIPS 2026 作者实现](https://www.neural-cellular-automata.org/) | 输入依赖邻域与动态通信 | 固定图、普通图算法、长程连接，计入迭代和通信成本 |
| [HyperAgents，Meta 2026](https://ai.meta.com/research/publications/hyperagents/) 与 [ALMA，NeurIPS 2026](https://yimingxiong.me/alma) | 更新规则、搜索器和记忆布局也进入可编辑空间 | 同底座、同预算、固定档案与平面搜索；新名字不能替代跨代归因 |

## 六、可证明的局部性质与 RSI 的实验定义

**稳定性。** 若共同输入下某状态更新满足 Lipschitz 常数 rho<1，每步离散/量化误差不超过 eps，
则误差递推给出 `e_t <= rho^t e_0 + eps*(1-rho^t)/(1-rho)`。
这是有前提的稳定性保证。硬路由阈值、状态重置和分裂需要另证边界，不能直接套用。

**表示下界。** 若 q(x1)=q(x2) 而所需输出不同，任何只读q的后继f在两点中的最大误差
至少为两目标距离的一半（由三角不等式）。调权无法恢复已丢失的信息；要先改变观察/表示。

**分化收益。** 对亚群z和有限动作a，允许按亚群选动作的收益上界可写为
`E_z[max_a Q(z,a)] - max_a E_z[Q(z,a)] - C_full`。
所有亚群共享同一个最优动作时，前两项相消，新增实例只有成本。
而允许读取z的普通条件路由也能取得第一项，所以这个信息收益本身不能归因于“更多细胞”。
独立状态、不同更新时间或更高效执行还需单独消融；状态存储、通信、搜索和恢复都进入成本。

**批量头。** Q=2^24、d<=64、输入[-Q,Q]、权重与bias[-8Q,8Q]，
每一累加中间值绝对值<=8(d+1)Q²<=520Q²<2^58。
clip 为1-Lipschitz。输入、参数各一次最近舍入，加最终一次舍入，d维预测误差界为
`(9d+2)/(2Q)+d/(4Q²)`。已量化行再求特征时需重新累计误差，不能套单次舍入界。
这些只证明本数值域的性质，不证明通用编译器或全程序安全。

**采用保证的条件。** 对每轮在开发历史条件下重新独立采样的差值Delta∈[-1,1]，
可用 `mean(Delta)-sqrt(2*log(1/delta_t)/n_t)` 作保守下界，并令sum(delta_t)<=delta。
这是条件独立采样及预定预算下的Hoeffding/union-bound论证。
相关时间窗口、反复查看的holdout或事后挑选候选不自动满足前提；本轮时间序列不宣称该概率保证。

**RSI。** 将底座B与改进器I分开。固定原底座，比较I_old与I_new产生后代的未来质量与完整成本；
再在另一底座复核，交叉四组(B_old/B_new)×(I_old/I_new)。除任务得分，还测保持能力、
学习曲线、跨域迁移、候选/验证/路由/通信/恢复总费用。提高最终得分但搜索更久不自动是改进器变强。
用[NDU项目规范](../../../docs/learning/NDU_FBSDE_SPEC.md)统一单位；将计算、等待、记忆与保持损失
纳入效用时必须说明价格标度，不能任意拼成“全局最优”。

## 七、实现次序和退出条件

1. **本轮完成的数值切片：** 真正HIA向量多头、完整预校验、精确oracle、可复现构建、
   scalar/batch/NumPy成本。本轮结果以README中的实际运行记录为准。
2. **统一执行：** 复用typed-owner与next-use；引入显式role→kernel/state/model ABI/update objective映射。
   从普通Agentd任务到真实Worker、真实checkpoint再到下一任务，覆盖冷启动和恢复；不再停留于fixture。
3. **多时间尺度：** 动态核明确dt单位、事件时与可用时；MEM保持依赖至迟到反馈结清；
   兼容原Temporal的宽整数中间值，不能静默缩窄时间范围。
4. **联合学习：** 保留/仅改MEM/仅改PRED/两者都改分别选择，一次发布完整版本集合。
   同时比较固定小头、精确记忆、梯度训练、直接编辑和便宜条件规则；收益计入完整费用。
5. **分化与RSI：** 先通过四种组织消融，再把改进器代码与记忆schema作为可回滚候选。
   用新的任务域和新未来段检验多代净收益，既存曝光数据留在开发侧。

当前开放项是产品接线、真实共享多模态stem、跨故障状态恢复、稳定跨域学习净收益、
全成本分裂优势、改进器多代迁移。上述全部闭合之前，不把研究分支标记成生产完成。
