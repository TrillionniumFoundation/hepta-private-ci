# 两项 WSP 新研究的协议核查与 Hepta 最小后续试验

## 结论和本轮边界

两项研究支持继续研究“Agent 读取模型结构、构造参数修改并用前向反馈验证”，但不能据此认定 GPT 已普遍理解任意网络电路，也不能把无梯度等同无训练信息、无搜索或低计算成本。本轮最有用的移植对象是可审查的编辑协议、信息隔离和失败记录，而不是直接复制排行榜分数。

这是文献与源码审查。没有运行作者脚本，没有下载或加载模型，没有前向、梯度、拟合、求解、随机采样、H 进程或新 Hepta 科学作业；没有读取作者的 keys/、keys/organisms/ 或隐藏评估答案文件。仅对下列固定作者仓库的 11 个 MIT 文本文件作阅读和字节身份保全，完整清单见 SOURCE_INDEX.json。未改任何 Git ref。

本次修订采用 Root 留存的本轮观察时点 2027-01-01 18:43 UTC，即 America/New_York 2027-01-01 13:43；20270101 同时是本研究已有归档批次标签。旧版把本轮日期写成 2026-12-31 的错误已在本修订更正，旧树保持可追溯。两项纳入材料均发表于 2026 年 11 月。UnWSP 搜索条目显示 April 30, 2027，页面路径也在 /2027/；它不作为本轮已发表成果。网页正文抽取没有返回该日期字段，因此只记录“搜索条目显示日期”，不伪造正文日期验证。

## 1. 原始研究和正确项目身份

| 材料 | 固定版本 | 作者代码固定提交 | 可公开复现的实际范围 |
| --- | --- | --- | --- |
| Weight-Space Programming Writes In-Context Learning and Matches Fine-Tuning in Language Models | arXiv:2611.26841v2，2026-11-23 | y3nk0/weight-space-programming-study，82a218c340b4ba32b5f224d552100090cd70a69e | README 明确是七个已存编辑的复核 notebook；不运行 Editor，完整 Editor harness 未发布 |
| How Much Weight Can Your LLM Bench? Benchmarking Weight-Space Programming on Open Language Models | arXiv:2611.36676v1，2026-11-26 | MoreiraP12/OpenWSP，e2e6ba0828730b006d80764fe922c226f7729013 | v8 公开练习集与部分节点/评分代码；README 明确 Agent harness 和 27 个作者微调 subject 的权重尚未发布 |

第一项论文报告：Editor 经常把示例引起的残差变化写入 MLP，且提示措辞变化会影响效果。标准条件允许 Editor 自造任务例子；更严格的信息限制会改变比较。附录保留未完成运行，并披露某 Editor 用自行实现的 CPU 前向绕过了模型 forward hook 的计数。因此完成者的成绩、全部启动运行的成绩和实际计算成本必须分开。[P1]

OpenWSP 把读取、修改和技能提升分开；原文给出 hand、one-step、search 三种更严格的编辑轨道。未完成或无效编辑与没有编辑不是同一状态；提供方拒绝计零。作者尚未发布的更大私有评估不能当成已完成的公开 v8 结果。[P2]

作者项目的 Code 链接指向 [MoreiraP12/OpenWSP](https://github.com/MoreiraP12/OpenWSP)，不是同名独立工具仓库 openwsp/openwsp。v8 README 写明 152 tasks、168 scored cells、包含 weights-withheld controls 时一轮 216 runs；项目页另说明 145 个计分任务和 7 个练习任务。它们不是 152 次独立重复试验。[O-README, P-PROJECT]

## 2. “前向预算”必须拆成实际可比较的单位

### 2.1 第一项研究的公开实现

固定 wsp/common.py 的 ForwardBudget 在调用原 forward 之前递增计数；默认一批最多 64 sequences 计一份，超出按 ceil(batch/64) 计，每个生成解码步进入 forward 都会再计。它记录 batch、seq、cost 和时间，但没有为实际 CPU/GPU 时间、激活处理、线性代数和参数读写统一计量。

同一个类还有 generate_as_one=True 模式：一整个生成请求按批数计，内部逐步 forward 不计；OOM 后拆批递归也仍处于这个请求内部。因此“50 passes”只有同时绑定该模式、批大小、序列长度和解码步口径才有意义。该源码事实不代表本轮确认了作者所有实验采用哪个模式；主论文的小任务描述对应默认逐步口径。[S-COMMON]

未来 Hepta 不能只给 model.forward 套 hook 后允许任意未计量的替代模型求值。缓存特征读出、手写网络、符号近似和外部执行都要单独记录；可允许其中某类，但须预先定义成本和结果用途。拒绝一次调用、已进入后失败、成功返回是三个计数阶段。

### 2.2 OpenWSP 的公开节点实现

forward.py 的 run["passes"] 在成功处理完整请求之后才写回。generate 请求可含 512 generations；内部按 64 一批，且每条可生成许多 token。logprobs、internals、practice evaluation 和 retention 也都使用同一个“请求”概念，而其内部执行量不同。某些 retention 请求还会额外加载未编辑模型并计算基线，却仍只增加一个请求计数。[O-FORWARD]

session.py 则可能排队等待 GPU，并对 OOM 返回做最多四次请求级尝试。其 Python kernel 的外层执行超时与 forward 子进程超时也不同。逻辑成功请求数并不是物理尝试数、样本数、解码步数或全流程墙钟。源码允许的上限不是本轮观测到的实际消耗。[O-SESSION]

论文所列的成功请求预算、回复数和代码调用数可以作为交互协议参考，不能直接转换成 Hepta 的等算力结论。推荐输出以下独立列，而不是一个合成的 forward_count：

| 计数 | 计费或记录点 | 失败情况 |
| --- | --- | --- |
| 请求 attempted / admitted / returned | 入口、通过准入、正常返回分别登记 | 不把未返回写为零计算 |
| 物理模型调用、批数、行数、输入 token、生成 token/步 | 真正调用者登记，子循环单列 | 完成下界和未知上界分开 |
| 固定缓存读出、替代/近似前向、矩阵分解/求解 | 与模型调用分开登记 | 不用“无梯度”免除费用 |
| 梯度、backward、optimizer update | BP 轨道单列 | 失败的已完成部分仍入账 |
| Editor tokens/API 费用和工具时间 | 与被编辑模型成本分开 | 不只报告成功候选的费用 |
| owner/worker/队列/环境准备墙钟与 CPU/GPU 时间 | 独立区间 | 不把等待计成训练，也不删除等待成本 |
| HIA compile、VM、native、lease、restore | 各实际入口 | 同实现 baseline/candidate 双执行不能只计一次 |

## 3. 数据暴露与“隐藏”评估的范围

作者仓库当前公开版本的 OpenWSP keys 本来就是 practice release 的一部分；不能下载公开 v8 keys 后把同一 v8 当新的盲测。作者称实验时 Agent 容器只挂 public subject，私有评估在容器外；公开 session.py 的 mount 布局与这一设计相符，但未发布的驱动器和容器镜像源码不能由当前文件替代验证。[O-README, O-SESSION]

forward.py 的 practice evaluation 会反馈练习成绩，并包含 unedited_heldout_score 基线。这不是隐藏答案，但也不是“完全没有任何评估摘要信息”。未来合同应分别列出：训练实例、训练标签、保护约束、选择反馈、基线摘要、最终隐藏实例及其标签，而不是笼统地写 train-only。[O-FORWARD]

第一项研究的公开 README 则清楚说明，它重新应用已经保存的七个变化，并在同一展示中复核测试成绩。这适合验证已知编辑的来源和作用，不足以证明一个新的 Agent 在封存条件下能重新发现它们。其原始 Editor harness、API 驱动和完整轨迹未公开，所以本轮不把“读完 demo”称为复现整个 Agent 实验。[S-README]

## 4. 参数选择、保留能力与失败口径

详细逐函数观察见 AUTHOR_CODE_AUDIT_ZH.md。需要带入 Hepta 的四个实质点是：

1. **参数域必须从提案到最终消费使用同一装载器。** OpenWSP forward.load_model 检查 min_layer；公开 score_write.merged_dir 没有同样的 min_layer 分支。由于 Agent 端 replace_tensor 实现未公开，不能判断外层是否已经保证该约束，更不能据此宣布历史结果违规；但移植时必须补足统一可验证的允许张量集合。
2. **数值相等、物理词相等和有效函数相等不同。** changed_fraction 使用数值不等比较；它不是 F32/BF16 原字变更数。第一项 apply_delta 通过相减保存增量、再相加应用，也不是原字替换与回滚的证明。Hepta 继续使用原字前置条件、固定 dtype/shape/offset 和原容器恢复。
3. **保留能力不能只作为漂亮的附加指标。** OpenWSP 的 retention 因子只有在该任务明确 scored 时才参与质量分数；其他情形可能只报告。Hepta 的保护样本、预算、ACT 与部署限制仍是独立门，不因某个代理分数提高就自动通过。
4. **失败不是单一零分。** 源码中 fail() 可用进程 exit 0 返回 ok:false；kernel 超时会重启并丢失变量但保留工作文件；final skill scoring 还可推迟或重试。未来必须同时保留进程终态、协议终态、完整性、模型是否恢复、模型最终身份，以及已完成计算下界。

这些是本次固定源码观察，不是针对未运行配置的新实测缺陷。当前公开代码还存在完整驱动未发布、动态容器标签和运行时身份未固定的复现缺口。不能把“一个 Python 文件看起来完整”视作已经有可准入的原生系统。

## 5. 对 Hepta 当前主线的最小可实施建议

先做一个目标清楚的研究任务：固定原 48 维消费合同及明确参考候选的 old24 原字，预算继续锚在原 parent；已有 old24 改动产生的 C_old 仍占预算，不能重置为零。仅让 Agent 在已审的 posterior 系数 family 中提出有限候选。受保护 α/关联参数 family 的正式定义由单独源码包冻结；本稿不给它新增方向、标签或阈值，也不以刚看过的 64 条流选参数。

最小对照为 identity、预定的解析/约束求解器、同域 Agent 单次提案、同域 BP。四者共享完全相同的输入状态、参数支持、parent 锚、F32 lowering、原 consumer 和保护集合。分别做等反馈查询与等科学墙钟比较；两种比较都披露真实计算，不能声称完全等算力。先不同时扩展到完整 encoder、未来 forecast 和金融价值任务。

Agent 的 inspect 输出应该是实际张量、坐标、因果依赖和约束；plan 输出目标类别和依据；patch 输出原字前置条件和替换词；evaluate 只能访问已授权的训练/保护数据；最终候选在隐藏评估前封存；失败路径强制恢复并验证原件。这里只定义宿主侧协议职责，不臆造 HIA opcode，也不声称已经接入生产。

建议把第一轮问题限定成两个：

- 与同域预定解析方法和 BP 相比，Agent 是否在固定反馈/时间预算内提出更好的、满足保护约束的最终参数？
- 如果仍失败，失败来自不可达目标、信息不足、求解失败、数值 lowering、保护冲突还是没有真实完成，而不是把所有失败都归因于“权重还没训好”？

当前二元 Z 代理分数不能直接作 ACT/ESCALATE、Call/Put、Continuation Q 或金融 NDU 的目标。当前 Z 的 Bayes 最优仅需要其边际；完整 joint 的作用必须由真正依赖 joint 的任务定义检验。未来价值试验需要冻结完整收益、费用、信息时点、动作对后续状态的作用、停止/Reset 和独立评估数据。已有暴露的 64 流只能用于诊断或回归，不能改名为新的 holdout。

机器可读的未执行建议见 MINIMAL_HEPTA_TRIAL_DRAFT.json。它保留缺失输入、实际 owner、合法资源路径和执行审批为未满足项，不授予新科学、生产采用或交易权限。

## 6. 本轮交付和仍未闭合的条件

本轮闭合的是项目身份、版本日期、公开实现范围、预算语义、参数与数据边界，以及下一轮最小对照的协议要求。没有证明新 Agent 优于传统训练，没有复现两项论文的完整 Agent 实验，没有把原生参数事务成功升级为模型质量成功。

11 个作者原文文件与其 MIT LICENSE 原字保全，SOURCE_INDEX.json 逐项给出固定 commit、blob、bytes、SHA256 和 URL。源码没有被本轮导入或执行。整个包作为现有 Git 研究项目的不可变对象交 Root，由 Root 决定是否挂接 ref；当前宿主 offline，本轮不声称另有 Library 上传或本地文件读回。

## Primary references

- [P1] https://arxiv.org/abs/2611.26841v2 ; https://arxiv.org/html/2611.26841v2 （原文方法与 Appendix A.5、I；本轮未执行其方法）
- [P2] https://arxiv.org/abs/2611.36676v1 ; https://arxiv.org/html/2611.36676v1 （原文协议 §2.3–2.5、限制 §4.1、Appendix B）
- [P-PROJECT] https://moreirap12.github.io/OpenWSP/
- [S-README] https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/README.md
- [S-COMMON] https://github.com/y3nk0/weight-space-programming-study/blob/82a218c340b4ba32b5f224d552100090cd70a69e/wsp/common.py
- [O-README] https://github.com/MoreiraP12/OpenWSP/blob/e2e6ba0828730b006d80764fe922c226f7729013/README.md
- [O-FORWARD] https://github.com/MoreiraP12/OpenWSP/blob/e2e6ba0828730b006d80764fe922c226f7729013/scoring/node/forward.py
- [O-SESSION] https://github.com/MoreiraP12/OpenWSP/blob/e2e6ba0828730b006d80764fe922c226f7729013/scoring/node/session.py
- [O-SCORE] https://github.com/MoreiraP12/OpenWSP/blob/e2e6ba0828730b006d80764fe922c226f7729013/scoring/node/score_write.py
- [FUTURE-EXCLUDED] https://iclr-blogposts.github.io/2027/blog/wsp-unlearning/ （未来日期条目，仅作排除记录）
