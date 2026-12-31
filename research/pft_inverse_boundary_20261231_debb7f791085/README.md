# PFT / HCSN 端点反演与权重编辑：2026-12-31

本目录保存本轮新推导、解析图数值执行、后续真实模型特征提取、独立复核、当前源码和 checkpoint 审计。**充分观测和明确参数合同下的局部编辑可以直接求解；一般输入/输出端点不唯一确定全权重。** 新结果关闭固定解析七观察图的误差前提、实际逆解和同条件成本核验；真实模型独立收益、物理去中心化净收益及全图HIA仍按各自状态记录。


## 新增实际结果：原目标的精确剩余空间

[两个真实父模型的原始物理目标界](real_checkpoint_edit_v2/real_source_zero_bound_v1/OBSERVED_RESULTS_ZH.md)已经实际完成并精确复核：保留原 λ=1、零先验及112个硬保护等式，两个问题的最大相对二次目标改善均严格小于1.5×10^-7。结果直接使用原始H/K/r/w物理源，无需B或M缓存；两次QR只提议乘子，最终界由精确有理内积给出。新增完整模型forward为0，OS child CPU为7.923747秒。这界定了固定目标的剩余空间；模型质量、物理先验实现、HIA成本和多运营商净收益仍分别验收。

## 全权重推广与去中心化合并的参数条件

[Attention参数等价推导](theory/attention_parameter_equivalence_v1/THEORY_ZH.md)给出含RoPE时仍存在的连续参数等价族、全参数端点迭代不能严格收缩的切向量，以及两个函数相同模型逐张量平均却改变函数的明确反例。它把共同父权重、参数坐标和编辑度量的要求落实到标准attention；此项为自含理论推导，新增模型执行为0。

原物理目标界另有[独立源码与保存标量复核](real_checkpoint_edit_v2/real_source_zero_bound_v1/independent_peer/INDEPENDENT_ZERO_BOUND_REVIEW_ZH.md)：13个固定原件及两个父模型的有理关系一致，没有重复QR或原始源内积。

## R7综合进度快照

当前综合状态见[R7研究进度](real_checkpoint_edit_v2/RESEARCH_PROGRESS_R7_ZH.md)。本次新增结果包括：完整HIA Gram的48项合成资格与4项实际调用、两父原物理基B精确恢复、源级物理最优性界的2132项精确断言、锐logit振幅KL界与安全反解，以及正常Colab部署和SDK固定session修复。相关源码与有限资格已分批推送。

两父原模型共98次完整forward继续复用。真实B需要124位整数表示，旧62位HIA算子不能直接接纳；保持原值的三Gram桥正在独立验证。完整q224数据组成、4批物理先验、在线Colab终态核对、真实候选严格可行性和独立质量收益仍各自保留未完成状态。

| 本轮材料 | 内容 |
|---|---|
| [完整原生HIA Gram](real_checkpoint_edit_v2/decentral_bridge/hia_full_gram_native_v1/FULL_GRAM_NATIVE_RESULTS_ZH.md) | 固定编译器、ABI、48+4实际调用与全阶段成本 |
| [物理源级最优性下界](real_checkpoint_edit_v2/source_dual_gap_v1/OBSERVED_RESULTS_ZH.md) | 独立KKT、严格可行性、472组候选/乘子与2132断言 |
| [锐KL振幅界](real_checkpoint_edit_v2/sharp_oscillation_kl_v1/) | 精确向外包围、双向KL与安全反解 |
| [原预算理想后缀](real_checkpoint_edit_v2/ideal_suffix_enclosure_v1/OBSERVED_RESULTS_ZH.md) | 固定输入、完整首层与读出的严格不可达结论 |
| [实际特征核验](real_checkpoint_edit_v2/live_checkpoint/ACTUAL_V3_CONTENT_VERIFICATION_ZH.md) | 32构造、16保护、1开发输入/父；独立holdout状态 |
| [新增WSP资料](real_checkpoint_edit_v2/WEIGHT_SPACE_RESEARCH_UPDATE_20261231_ZH.md) | 程序编译、拟合、编辑规则迁移与端点逆问题 |

原小预算否定结论、科学请求UNKNOWN、独立质量失败与有限成功均保留。当前main已有真实两机实验，其三个组都慢于单机；不能把它写成纯逻辑分片，也不能写成去中心化效率已证明。具体固定来源和后续阻塞见R7。

## 已完成的解析图科学结果

共同条件为原ClosedHX七观察、clean_d2、标准化盒半径1e-5、原稠密A、2^-48存储网格、q=0.3与根距离容限1e-10。每种求解方法执行一次；所有终态、错误字段、源码和资源身份保留。

| 方法 | 严格完整观察 | 完整child CPU秒 | 完整child wall秒 | 最终标准化根距离上界 |
|---|---:|---:|---:|---:|
| 本地部分异步复核 | 29 | 21.556816 | 26.447008529 | 2.2009087678650662e-14 |
| 同步固定A | 2 | **0.905547** | **0.918913223** | 1.3529693199936147e-14 |
| 结构化候选与严格验收 | 1 | 1.102200 | 1.131408780 | 2.2562517192767865e-15 |

结构法减少严格观察次数，但本例完整CPU比同步法高约21.7%。其内部还有616次标量CDF；G/R根恰在原中心，没有非平凡G Newton更新。额外精度没有替代共同效率指标。一次执行支持这张结果表，不能据此给出统计速度倍数。

新增原始二进制全盒计算独立得到q上界约0.28724331064719402558<0.3，关闭旧显示十进制加宽假设；全部定义域检查、21项正裕量通过。设置成本另计CPU5.378357秒、wall5.777305095秒；同步与结构法复用同一中心区间。完整成本比较保留共享设置、parent成本及全部内部求解工作。

## 目录

| 材料 | 内容 |
|---|---|
| [binary_q](binary_q/README.md) | 原始二进制区间、精确有理数q、全盒核验、纯Fraction同行复核及稀疏A扰动界 |
| [local_async](local_async/README.md) | 独立local-v2冻结、资格、26坐标事件、29观察、精确轨迹复核、完整portable源包 |
| [structured_inverse](structured_inverse/README.md) | 3D F逆、1D G/R、线性消元与1D r；已执行源码、原始结果和严格验收 |
| [synchronous_comparison](synchronous_comparison/README.md) | 匹配同步基线、完整比较、双方法纯Fraction端点审查 |
| [端点反演数学](theory/inverse_theory_ZH.md) | 非唯一反例、受保护最小范数写入、事件时间导数、分布式统计量等价条件 |
| [真实权重实验协议](theory/WEIGHT_EDITING_PROTOCOL_V1_ZH.md) | 绑定实际父/最新adapter、冻结特征、保护、直接写入与BP/LoRA对照；后续执行状态见R7 |
| [PFT源文审计](audit/pft_source_audit.md) | 当前JMLR分支完整状态、终端价值、伴随/微分成本及真实模型实验范围 |
| [最新WSP研究](audit/editing_literature.md) | 已核primary来源、可重放编辑、目标构造与保护成本 |
| [main Neuron/Cell](audit/main_neuron_audit.md) | 实际stem/原生子算子、时间规范、历史运行与明确的剩余目标 |
| [当前main接口](audit/current_main_interface_addendum_ZH.md) | 本次直接读取的mixed kernel、决策入口、PFT候选及分片实现 |
| [实际checkpoint](audit/checkpoint_audit_ZH.md) | loaded配置、源码、母header、父/最新adapter、116同父job和未评价状态 |
| [Runtime/HIA与计算入口](audit/runtime_audit_public_ZH.md) | 真实连接器、hosted-python边界、云计划与独立执行来源 |

## 与并发工作及当前论文的关系

原Colab HCSN成功已由另一工作流发布于`2da669945b4c58f18825242166d84dc0fb23ea94`，本轮local-v2是独立复核。并发Pythia metadata preflight在`28004097f06c0914a2fc12a5ca17bb153a1dd967`完成，但模型初始化/权重打开/forward为零。并发端点与观察一致性理论包由`5b62ef98451d809948b9cb8844b3e9df99b565a4`合入，保留本目录已有结果。本轮在当前分支之上逐批追加，未覆盖这些工作。

PFT当前手稿固定为`hepta-papers@b7d754cd9549595dda77432accbc3c9d0a62b87b`。其X含参数、优化器记忆和训练上下文，V_T是已定义的终端成本；不是自然语言答案直接给出未知权重边界。旧concept_only导航已经在[39c49f5](https://github.com/TrillionniumFoundation/hepta-papers/commit/39c49f5c3447ec9ccb5c2b550a933e07820cc571)更新，并保留旧版本范围。

## 执行与覆盖口径

本轮先走正常HeptaRuntime云计划；Colab容量冲突与Kaggle认证失败没有被重标为云执行。独立local-v2仅变更两处provider-policy对应文本，31/33冻结源不变，重新资格通过后执行一次。其他成功的云请求属于各自独立记录。没有跨硬件比较速度。

七个owner是单物理worker内的逻辑坐标owner。原七观察是静态解析金融特征，不能自动当作实际神经元reset轨迹、真实LLM张量或NDU收益。当前Pocket4最新候选未有未来forward trial；现存116个job都从同一配置父候选启动。普通Cell mixed kernel仍不含HCSNStem，当前入口仍为合法activation选择。具体证据和限定范围见审计文件。

组织级目录盘点覆盖37个可访问仓库；内容审查集中本问题相关的PFT、HCSN、Cell/NDU、runtime/HIA、Trader与Chain接口。固定来源、关键源码、历史实验和本轮新执行分别标识。未把目录盘点计作37仓全部文件语义复核，未把这些局部结果计作全部原始目标完成。

## 复现与工件

各阶段MANIFEST逐文件绑定字节数与SHA-256。已执行源和原始JSON保持字节身份；公开审计文字的编辑不改变执行来源。原始结果ZIP保留记录时的相对布局。执行脚本的恢复路径由各README明确说明，复现应使用独立环境和新输出位置，保留完整新回执。

母模型header读取不等于母权重整文件新校验；已核验的小adapter完整身份另列。公开投影不含账号、设备地址、生产安装路径或原始权重值。私有运行回执单独保存。
