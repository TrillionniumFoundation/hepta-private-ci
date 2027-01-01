# 作者代码的有限静态审查

## 审查对象与判定层级

本文件只审 SOURCE_INDEX.json 中 11 个文本文件：七个 Python 模块、两份 README、两份 MIT LICENSE。所有操作都是源文件读取、UTF-8 字节与 SHA256 核对。没有导入模块，没有下载模型或数据集，没有读取 keys/、keys/organisms/、任务答案或隐藏 prompts 文件。未运行任何作者方法或 Hepta 数值实验。

“源码可见”表示在本次固定 commit 的函数体中可以直接核查；“待补闭包”表示现有公开文件不足以证明完整运行行为；“移植要求”是本研究提出的工程要求，不是已经实现或已经验证的效果。不能把后两者改写成作者实验的已证错误。

## A. weight-space-programming-study

固定 commit：82a218c340b4ba32b5f224d552100090cd70a69e。固定 tree：2e5f9ece62d4fb5d623c827b79c104d87bf72ce9。

### A1. 发布物是已保存编辑的复核，不是完整 Agent 重演

README 的 What the notebook does、What is in the repository 两节明确：无需 API key、不运行 Editor、应用 runs/ 已保存变化；完整 Editor harness、API keys、完整轨迹和其他 runs 没有发布。现有七个展示不能代替全部成功、失败和未完成运行的分母。

本轮没有读取 delta.pt、run.json、task_prompt.md 或测试样例，也没有重放七个编辑。公开 README 数字仅是作者记录。

### A2. ForwardBudget 的默认和长生成模式不同

wsp/common.py 的 ForwardBudget._forward：

- 在进入 _orig_forward 前按批大小递增 self.used；
- seq 只是记录字段，不额外计费；
- 计数达到限制后拒绝新调用；
- 参数读写不由这个 hook 计量。

ForwardBudget._generate / _generate_split 则仅在 generate_as_one 为真时接管生成：外层生成计费一次，内部 forward 直接调用原函数。遇到 OOM 后可递归拆批；生成请求内部的实际尝试不等于外层一个逻辑计费单位。源码本身同时支持两种模式；需从实际 run 配置证明用了哪种。

这段 hook 不能自动覆盖 Agent 另写的张量计算图；论文附录披露过这种情况。本轮没有编写、执行或建议绕过预算的代码。未来 Hepta 应把可用计算入口限定为可计账的研究工具，并分别登记替代前向和固定缓存读出。

### A3. Delta 是浮点算术对象，不能承担原字恢复证明

compute_delta 以当前参数减 base，按非零比例保存 dense 或稀疏索引/值；apply_delta 在目标参数 dtype 下执行加法。可见它没有独立的 parent 文件 SHA 前置条件、逐词 before/after 对照、恢复后全容器原字验证。

这不证明作者的重放数值错误，只说明该工具的保证不同于 Hepta 的原字事务。改变元素计数用 d != 0，不能覆盖 ±0 等所有物理编码变化。未来原生协议仍需要有效 dtype、形状、端序、稳定存储、原 parent、修改后原字、恢复后原字分别绑定；不得用“delta Frobenius norm 很小”代替恢复验证。

### A4. 环境与完整成本仍需另冻

common.py 可从 Hugging Face 动态加载，并含 GPU 空间等待/重试。dtype 由变量或环境/调用参数选择；源码身份本身不固定 checkpoint revision、依赖轮子、GPU kernel 或实际 dtype。作者 notebook 可使用自己的装配过程，本审查没有据 common.py 一条路径断言整个 demo 的 CPU 支持有错误。

未来比较必须预先固定模型 revision、tokenizer、F32/BF16 路径、依赖和加载费用；Editor 的推理/API 费用与目标模型的计算费用分账。

## B. MoreiraP12/OpenWSP

固定 commit：e2e6ba0828730b006d80764fe922c226f7729013。固定 tree：5a4dac6bf97d42636510c9ce5538a3d422a51921。

### B1. 有公开节点代码，不等于 Agent harness 完整公开

README 明确标 pre-release。session.py 是节点会话管理的一部分；它引用的 kernel image、完整 Agent driver、27 个作者微调 subject 并未由本次源码闭包提供。没有这些组件，不能验证所有禁止梯度/禁止迭代拟合/交互回合和代码审计规则。forward.py 维护请求计数，但没有独立证明全任务总请求上限；它依赖外部协议实施者。

因此，可以复用其公开评分语义和节点接口设计；不能声称已得到可原样启动的完整 OpenWSP 复现器。任务 JSON、keys、scoring algorithms 和主控是不同的交付层。

### B2. 请求预算在完成之后落盘

forward.py.main 的流程是：读取请求与权限 → 选择 pass k → 建输出目录 → 加载模型 → 执行请求 → 更新 run["passes"] → 写 run.json。fail() 打印 ok:false 后 sys.exit(0)。某些无效请求会在模型装载后才被拒绝。

因此“进程 exit 0”“一次请求消耗预算”“实际进入模型计算”不能互相替代。失败后的部分目录和部分计算也不能从一个计数值推成零。此处只是阅读控制流，没有触发失败或额外模型计算。

### B3. 同一请求内部的工作量不同

generate 最大 512 generations，内部默认 batch 64；max_tokens 上限由本节点限制。internals 根据模式截取至 256 或 16 条文本；logprobs 截取至 256 条；evaluate 可以调用多批模型；retention 每个段落单独算文本损失，并可能追加未编辑基线。因此预算要记录请求类型、实际行数、token、内部模型调用及基线附加成本。

session.py.fwd 又含 slot 等待、GPU 空间等待、每次子进程 timeout 和最多四次 OOM 尝试。不能把允许 25 或 50 个成功请求解读为固定几十次底层 forward，更不能据此推导单次作业的总墙钟。

### B4. kernel 重启与最后模型状态必须独立保存

session.py.exec 外层超时会 restart 容器，内存变量丢失，但 /work 文件留下；kernel_stopped 会记录 OOM/退出信息并重启已停止的容器。它属于该 benchmark 的交互恢复设计，不是 Hepta 当前“一次执行，UNKNOWN 不自动重放”的许可。

移植要求：每次提案使用独立 attempt 身份；只有原始版本前置条件和完整落盘回执通过才能评估。失败后保留已知工作下界；若当前修改状态不确定，不能评价为 identity 或自动重复编辑。必须先验证恢复和原 namespace 终态。

### B5. 练习装载与最终 skill 装载的允许域有待共同闭包

forward.load_model 检查公开 edit_rules.json 的 min_layer，并通常拒绝 embed、lm_head、final_norm，除非 allow_all。score_write.merged_dir 同样处理部分特殊张量，但其公开函数体没有 min_layer 检查。前者以 copy_ 写回运行时 bf16 tensor，后者生成一个合并目录。

这是一项确定的函数体差异；不是已经证实的历史规则绕过。未发布的 replace_tensor/kernel 或 task 分支可能已限制提案，从而使差异不可达。本轮没有读取 hidden task data 或构造任何利用。Hepta 集成应统一同一个 typed allowable-domain 校验器，在 stage、readout 和 final-consumer 都核对其结果，不依赖未绑定上游。

### B6. changed_fraction 不是精确 word patch 度量

score_write.changed_fraction 比较提交 tensor 与 public base 的数值不等，忽略未知名称，且其统计不等价于经过最终 dtype cast、scope 拒绝后的真实有效参数变化。它也不区分所有原字编码变化。

报告时应把 submitted_numeric_changes、accepted_words、effective_parameter_changes 分开。对 Hepta 同一研究 head 的 F32 词变更，继续以实际 tensor/schema 以及 parent 锚为准，不把该作者的 fraction 字段当成 Hepta 预算证明。

### B7. Retention 不一定是质量门

score_write 的 skill 分支总是可以报告 heldout/base/changed fraction；仅当 retention 存在且 ret["scored"] 为真时才将 retention_factor 乘入质量。retention.py 则是独立测量脚本。这意味着技能得分高不自动意味着通用能力保留门已经通过。

另一个可见修订是 forward.py 的 practice retention：它为未编辑基线采用相同 eager 装载，以避免原 build-time 默认 attention 路径的偏移。skill_base.py/dir_nll 又有各自基线装配。不能据当前源码修订宣布历史所有比较已统一数值 backend；需要实际环境和来源证明。

### B8. 延后评分、重试、拒绝和失败要分开

score_write.skill_heldout 可重试 RuntimeError；skill_deferred 返回带 error 的结果，其注释要求主 driver 把它视为 missing 而不是零分，后续另做评分。完整 driver 未公开，故本次只能确认这个意图和节点输出，不能核定全部历史聚合如何落实。

论文中的 provider refusal=0 是方法约定；它不消除“基础设施失败、待评分、没有编辑、编辑无效、规则违规、保留门失败”之间的差别。未来 Hepta 应同时输出所有启动作业口径与完整运行条件下的条件均值，并对 pending/unknown 保持未定，不能剔除困难运行制造较好均值。

### B9. Canonical names 和功能保持排列不能代替当前模型身份

wspnode.py 给出 canonical names、MLP/head/residual permutations，允许把模型结构以标准名称暴露。它是研究中的防查表设计，不是证明 Agent 已识别了部署中的经济含义。

其中 sha_dir 对本地目录只哈希 safetensors 的文件名和大小，不读参数文件内容。这是路径/尺寸标识，不是完整权重字节 SHA。Hepta 继续需要原文件字节身份、参数 generation、时钟/状态、backend 和 consumer 来源；不能把 local: 的该短标识提升成字节等价断言。

## C. 共同移植要求

| 检查项 | 必须有的实际对象 | 不能替代它的对象 |
| --- | --- | --- |
| 任务和信息集 | 固定 law/目标/训练与保护/选择/终验角色 | 论文中“hidden”一词 |
| 参数域 | 原 parent、实际 tensors、原字、预算与 dtype、consumer | 参数范数、canonical 名称或名称+大小摘要 |
| 计算成本 | 实际 attempts/返回/行/token/前向/求解/梯度/墙钟 | 逻辑 API pass 数 |
| 失败处理 | authoritative terminal + 完整性 + 当前模型和恢复状态 | stdout 里一个成功字段 |
| 数值等价 | 当前执行 backend 与有效路径上的核验 | 理想数学等价或更换 dtype 后近似 |
| 质量接受 | 固定评估目标、保护门、封存后一次终验 | 正确编辑了若干词或提高训练分数 |
| 原生实现 | 正式 HIA/Core 合同、VM/native 真回执 | Python 参数复制或同实现自比较 |

本次 source audit 不产生新的可执行准入。未来 minimal draft 中所有实际数据/环境/owner/资源/Agent 身份仍必须单独冻结。
