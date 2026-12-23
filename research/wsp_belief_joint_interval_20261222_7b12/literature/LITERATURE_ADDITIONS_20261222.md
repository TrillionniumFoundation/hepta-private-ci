# 2026-12-22 WSP 新增一手证据

本次在已有 Hepta WeightCode / WeightLoop / ALTER / Twig 研究基础上补充，避免重复原仓库已经完成的复现。论文报告数字和本次自行执行的诊断结果严格分开。

## 最直接影响实验设计的新比较

[Can Weight-Space Programming Replace GRPO for LLM Post-Training?](https://arxiv.org/abs/2612.25872v1)，2026-12-16；[官方代码](https://github.com/Day333/wsp-vs-grpo)，MIT。

作者比较五个小语言模型、四个任务，分离格式/终止恢复和答案内容变化。对基线已经可解析的子集，报告 WSP 显著提高 1/20、GRPO 12/20。该结果是特定编辑器、非 thinking 贪心协议和有限预算下的经验结论，不能推出所有 WSP 无效。作者宽松判分的抽样审查存在分歧，因此应优先关注固定基线已可解析组的配对结果。GPU 节省也不等于总成本节省。

已固定官方 commit `a9cfdb72605d3ad4230113fa683582ed620ce9b9`，保存 MIT 源码并执行聚合表算术复算。公共 tree 没有原始生成预测，未重新运行论文模型。详见 `SOURCE_PROVENANCE.json`、`results/reproduction_receipt.json`。

## 更接近 Hepta 控制链路的修复

[Sim-to-Real Policy Repair using Weight-Space Programming](https://arxiv.org/abs/2612.17806v1)，2026-12-11；[官方会话记录](https://github.com/MinahilRaza/sim2realwsp_logs)。

编辑器收到 100 条训练环境和 20 条部署环境轨迹，修改已有策略参数；不新增环境交互或梯度更新。首层观测尺度、末层动作尺度及相应 previous-action 输入的一致修改尤其相关。论文也展示：定位正确但幅度不合适仍会降低表现。仓库只公布各设置首轮会话，没有完整 checkpoint/rollout 实验包，无法直接当作完整可复现训练仓库。

[AstraForge: Continual Learning Capability Evolution by Efficient Weight Space Programming](https://arxiv.org/abs/2612.21586v2)，2026-12-14，v2 为 12-16。

框架先按任务描述和语义输入构造共享策略，再用每任务一条诊断轨迹和有限前向查询修复；只保留 selection panel 整体分数提高的版本。它提供保持支持集但打乱增量、不同状态表示和预算的消融。这里所有任务在构造时已可访问，不能把其多任务结果解释为严格顺序到达且无法回访旧任务的持续学习。已检查全文，未发现作者代码链接；实现可借鉴协议，但不能声称官方代码复现。

## 已有条目的日期与可获取性复核

[WISP: Dexterous Manipulation Policies from Scratch via Weight Space Programming](https://arxiv.org/abs/2612.29333v1) 原始提交为 **2026-12-17**，而不是搜索引擎所显示项目网页发布/抓取日期；[项目页](https://um-arm-lab.github.io/wisp/) 当前标明 Code Coming Soon。它支持 agent 在 rollout 之间编辑、冻结小网络在 rollout 内执行的架构，但未公开代码时不能宣称完整复现。

[$R^3$ = RSI Freedom?](https://arxiv.org/abs/2612.35479v1)，2026-12-21。正文搜索未发现可下载官方代码/参数的链接，已有 source-artifact 缺失结论未被本次检索推翻。selection panel 和 fresh-seed 增益不同，后续 Hepta 编辑器进化应明确区分候选选择结果与未参与选择的评估。

## REA 的正确位置

[REA: Reverse Engineer Anything](https://github.com/morluto/rea) 是软件调查与证据工具平台，官方主文档围绕应用、二进制、运行时行为和 MCP。借鉴它的“问题—证据—工具—验证”流程是合理工程设计；不能因为 REA 可读模型元数据，就推断它已经具备完整权重语义分析、有效编辑与因果验证能力。

## 背景线索，避免误计“无训练”

[MIT Sparks 原始官方说明](https://rikiyat.github.io/blog/weight-space-programming/) 的 Qwen 案例允许 Python 和有限前向反馈；“无梯度”不等于“无数据、无模型调用、无选择过程”。

[Program-as-Weights](https://arxiv.org/abs/2607.02512) 的部署期快速生成参数依赖事先训练的编译器；[官方实现](https://github.com/programasweights/compiler) 还明确区分快速编译与 Compile by Training。不能把预训练编译器或离线拟合成本从总成本账本抹去。

[WeightCode 官方仓库](https://github.com/Gen-Verse/WeightCode) 当前重定向到 `Gen-Verse/Weight-Intelligence`；toy walkthrough 有人为植入的修正任务，只验证工作流。Hepta 原仓库已经完成的真实官方 SCAN 回放与强 BP 比较，应继续作为此前证据保留，不应被重复的 toy 演示取代。

## 对六模块系统的研究判断

解析结构使 Hepta 比一般黑箱大模型更适合做有语义的局部修复，但只应把识别出来的结构错误映射为参数编辑。前向激活、受控替换和回滚是定位证据；仅凭权重幅度异常或 tensor 名称不能确认因果。运行时 reset 错误、状态缺失或 NDU 定义错配可能需要接口/结构修复，不能强迫所有问题都表现成权重增量。

优先采用小而明确的可写参数组、固定状态语义、预登记测试与成本预算，让候选计划成为可执行且可重放的参数程序。生成可重用修改程序比跨不同训练种子直接复制同一数值增量更符合参数置换与表征变化的现实。所有候选的升级仍由完整端到端收益和保留能力验证决定。

## 2026-12-20 新增：ModelRx 的方法边界

一手来源：[ModelRx v1 全文](https://arxiv.org/html/2612.32829v1)，重点见 §3.2、§5.1 与 Appendix E。论文用开发集激活拟合 ridge failure probe，将条件干预编译进 gated MLP，另做能力底线与导出后磁盘复验；可复用 acceptance 与真正排除选择的 external test 明确分开。对 SiLU，设 `s=wᵀx`，覆盖 gate/up/down 槽位后响应为 `0.5 s² sigmoid(κs)`。其对照覆盖 2B/8B，论文披露 acceptance 重用、历史拆分重叠和部分导出 caveat；这些限制不能省略。

截至本次核验，论文全文没有可识别的官方代码/权重链接；两种 Web 搜索及 GitHub repository search `ModelRx` 均未找到与该论文对应的官方仓库。后者仅返回两个无关的 modelrxiv 仓库。因此目前可做方法与公式复核，不能标为官方源码或 checkpoint 复现；代码许可、固定 commit 与原始逐样本数据尚无可核来源。

### 对 Hepta 的独立判断

这项工作比通用 REA 更贴近模型修复流程，但它不证明只观察权重即可定位语义缺陷：failure/healthy activation 数据是信息输入。原 E6 是 `85→48 tanh→4`，缺少对应的 gate×up 乘法结构，不能直接复用其编译公式。若需要相同条件算子，应另证明当前架构的可实现性，或明确接受架构/运行时改变。

对当前 hia 子系统可采用的工程关系是：先把症状关联到可观测状态，验证候选可写支持集，保留未编辑能力，落盘重载再复验，失败时恢复准确父参数。对状态混叠、未覆盖 posterior 或条件函数不可由49维共享head表示的情况，应记录不能直接编辑的具体原因，而不是把反复训练或空编辑称为闭合。当前 LP / Adam / controller 比较是 Hepta 自有实验，和 ModelRx 官方能力复现分别记账。
