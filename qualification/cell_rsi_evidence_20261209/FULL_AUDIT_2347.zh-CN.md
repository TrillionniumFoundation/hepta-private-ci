# Hepta 全仓、七类细胞与递归自我改进审计

**2026 年 12 月 8 日 23:47（纽约）研究进度版。** 主干在本次更新时仍指向 `494689d10dde0883f9140b9ed6c42f1c97833fac`。以下分列已经运行的系统、测到的收益和仍须证明的主张。后半保留此前完整审计，包含模块级代码、数据来源、资格测试与历史证据。新增成果均在独立草稿分支。

## 对三个项目决策的回答

**可以构建以 cell 为基本执行单位的系统。Hepta 已做出可运行的研究原型，也已让固定研究读出跨两个独立原生工作进程完成装载、交接与撤回。具有跨任务净收益的 RSI 尚待证明。** 递归的结构已经在有限环境里实际发生过。被选中子代确实生成了下一次提案。要证明递归能力改善，还需让子代和祖先编辑同一批此前未见的目标，互换执行顺序，固定观测、预算和普通优化器，再由独立评价者计入失败及成本。仓库里的三代曲线和新增确认试验目前不足以通过这项判断。[实际三代](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8255) · [独立早停](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8263)

“完全超越现存范式”若解释为对所有任务、所有普通实现都严格更优，则有一个直接的反例。设一个普通控制程序保存每个 cell 的状态、消息队列、路由和伪随机流。本轮、下一轮依次调用相同转移函数，归纳可得对任何输入历史，两者动作分布相同。在任务仅按动作及结果计分时，两者价值相等。部署可改变延迟、故障隔离、并行吞吐和维护代价，结论应当写成在哪个任务分布、资源上限与故障模型之下测得何种优势。若两个策略在某历史给出不同动作，定义一个给其中一种动作奖励的任务，还能令优劣次序翻转。此论证没有给任何实现假定相同硬件耗时。

**干细胞建议采用一种生命周期合同、两类可训练计算模板和独立的确定性组件。** 语义模板使用冻结且可识别的编码器，随后接特定任务读出、低秩适配或共享系数。时序模板拥有每个实例单独的可持久化状态，并对候选动作给出条件预测。确定性检索、数值运算、工具权限与独立评估保持显式接口。生产和研究必须能区分状态所有者、共享的权重、特定任务参数、有效版本与单次副作用。已有 population 能登记七个职责，实例数允许 7–128。配置对最小实例数的约束只说明实现接受什么输入。

**在路线图上保留七个职责，对训练参数分组的数量按证据选择。** 六种真实特征的同一批字符允许穷尽 203 种硬划分。若每增加一组的代价定为开发平方误差的 0.002，每类 4、16、50 个样本分别选中 1、3、3 组。若代价为零，分别选中 5、6、6 组；代价 0.01 时全选一组。有独立偏差项的普通部分共享在三档留出误差上都更低。六个观测通道和七个执行职责有不同的含义。这个例子给出如何测数量的办法，不能将三个参数组直接移作整机细胞数。[六视图固定源、模型及价格分界](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8266)

**保留现有框架骨干，重构实际交接链。** 保留运行身份、日志、回放、撤回、独立最终使用权限和受限动作 owner。优先补装载、可观测状态、成本账单、成组读取以及跨进程冷开。现有数据支持对这些接缝逐项替换。一次交接已经在原先的 20 秒约束下，由两个真实工作进程、零重试完成六项资格检验。对七个职责各接一套不可观测神经网络，没有同等证据。49 个 crate 的一次原始 4,070 项全量运行留下 4,064 项通过、6 项失败。失败涉及共享回放、五进程升级、控制读取、两个持久终端路径和带围栏的重启。六项交接资格通过与整套测试结果同时保留。[原生交接](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8259)

## 七类职责，当前实物和下一次判决

| 职责 | 已经实际运行 | 尚需解决的问题与判决标准 |
|---|---|---|
| PERC 感知编码 | 主机冻结编码器与原生局部读出可冷开。六特征分类的共享头、普通部分共享与原始特征基线完成配对。 | 按对象/受试者隔离，在保留等信息的条件下测表征丢失。首选可解释的测量是换路由、换输入顺序、固定点积和语义字段后能否保持同一结论。额外融合视图必须单列输入成本。 |
| MEM 记忆联想 | 精确检索缓存修复后，2,048 项的冷构建变慢，单次查询从约 3.54 ms 降至 12.36 µs。有限四位世界中已联合优化编码和读取，得到可复核下界与实现。 | 测真实读频/失效/重开，按实际构建次数与查询次数之比计算收支。把“另存一位”和“付费再查一次”放入同一目标。推广边界需给可实现的编码，不能把各簇分别最佳的集合直接拼成一组互补消息。 |
| PRED 预测模拟 | GRU、对角状态模型、条件 head、显式 BPTT、Adam 以及状态/版本绑定已有研究原件。真实 Colab 的锚定 HMM 平均优势幅度 0.004963，对照 EWMA 为 0.004645，两者类别错误均为 0.3125。 | 用迟延后果和未见干预检验概率校准与实际动作收益。每个动作在相同信息集和成本下与简单滤波、持久性与观察者基线比较；有差异的样本需保留全概率。 |
| CTRL 决策协调 | 一对有限政策实际决定是否继续修改。完整价格扫描显示开发任务与确认任务在相同调用价格上的选择不同。国家对比任务的普通区间控制加 12 次必要查询得 24/24。 | 将读取的可得信息、价格和后续动作后果显式传给控制器。对端点已能判定、边际信息真会改变动作的两类病例分别测。保留同预算普通搜索、零步与祖先对照。 |
| ACT 动作生成 | 已有带预算、意图日志与重放的工具适配。在受控原生链完成资格交接、重复派送抑制和冷恢复。 | 在真实可观测任务中绑定获准动作、资源、返回的实际对象和随后状态，记录终端确定性及撤回。以两次请求是否确实只产生一次副作用和不同权限何时拒绝作为闭合证据。 |
| VERIFY 校验与元认知 | 恢复 108 条实轨迹、1,966 次操作。确认阶段 324 次模型前向。研究的四个授权终端均有强制检查。只改变风险或读取价格，六个配对案例可以诱发六次额外可选检查。 | 用独立真值与损失测可选检查的净效益。十二例冻结观察中，三种昂贵方案都可与常量路由给出相同动作。两个候选次序都须评估，合法回执本身不包含所有潜在错误的证据。 |
| LEARN 学习与发育 | 真实候选生成、父/子接管、三代与 0–3 步早停均已执行。原生共享/私有程序已支持可继承的正则强度，最终 9/9 通过。 | 衡量子代在同一目标、数据和费用下提出比祖先更好改动的能力，单独报告普通优化器能否复现。按预先固定的停止判断和对象隔离的盲测决定是否保留后代。正则改动还须在新的受试者上量出收益。 |

[PERC/参数分化](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8266) · [MEM 缓存](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8252) · [MEM 编码与读取](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8257) · [PRED](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8253) · [CTRL/ACT 原生交接](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8259) · [VERIFY](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8261) · [LEARN 正则机制](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8267)

## 哪些实验改变了研究方向

1. **强迫递归会消耗超过收益的资源。** 在 8 个谱系、每个 3 代的固定条件下，G3 平均目标 0.451917，祖先 0.447291，直接执行 0.404040，越小越好。随后精确枚举，在相同提案集合、严格采用规则和价格下，知道未来的三步最优调度仍只能到约 0.415838。允许只走一步的事后下界约 0.393588。这个结论只覆盖原模型、48 个任务/起点组合和计价方式。跨设备有一次两 ULP 差异，复算保留了这次严格不一致。[三代原件](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8255) · [机会界](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8258)
2. **将停止权交给开发学习仍可能选不中部署机会。** 新的 16 个开发任务在原价格选择零步。32 个独立确认任务上，递归门与冻结祖先门的目标差为零。之后对已使用数据做所有非负价格的事后分析，原价格下确认集存在一项只在特定条件提一次案的固定程序，相对直接执行降低损失 0.025967。开发与确认同时更改任务族和随机种子，尚未识别哪个导致机会差异。这个事后方案未获晋级。[新确认](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8263) · [全域价格复算](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8264)
3. **少样本下私有头也会受病态方向影响。** 光学数字官方划分为 30 位训练者、13 位新的测试者。8 个样本时，原生选中的头错误率 7.82%，普通原始岭回归 3.48%。16 个样本时分别为 19.16% 和 2.28%。新增真实 L2 更新能分别控制各奇异方向；默认程序身份和旧行为通过回归。此前实验提示选型方向，其本身不能证明病态是所有差距的原因。[真实书写者](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8260) · [原生修复与增益上界](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8267)
4. **工具给出正确数字，语言模型仍可能选错。** 一项企鹅 SQLite 研究在固定 Qwen 权重上执行 240 次真实前向，保护集上的几个方案均为 7/32。第二项改用 72 个国家对象、完整国名条件似然、双显示顺序和正式 108 次 SQL，Kaggle 上真实完成 288 次前向。24 道确认题中，普通区间初选答对 18 题，付费读取 12 个未定对后答对 24 题；裸模型初答 15 题，读取全量原值后仍为 15 题，有两题纠正、两题变错。校准后给带符号差值时，24 题都跟随首个显示国；翻转顺序逐题更换了选择。应让数值字段到动作有显式、可测试的路径。[企鹅](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8262) · [独立国家对照](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8265)
5. **精确模型个数可以从价格与观测求出。** 六视图留出集发现三个与先前样本全六视图相同的字符。原始 600 字符和剔除后的 597 字符分别报告。普通部分共享在后者比定价硬共享低 3.43、2.93、2.37 个百分点，字符配对区间均未跨零。能同时看到六种特征的普通回归有额外信息，单列结果。此研究未按书写人隔离，对新的作者群体仍需验证。[源代码与全价格阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8266)

## 最新计算神经科学怎样进入实验

Korte 等在顺序 A–B–A 学习中改变权重尺度，观察到模块化的作用随表征维数和任务相似度变化。Hepta 对应的检验是固定状态维度、头参数和样本，系统改变共享信息，再做 A→B→A 回读、子空间主角度和代价测量。我们的六视图试验给出了不同样本量下的分组，但还没有单独识别维数的因果作用。[作者原文](https://arxiv.org/abs/2606.17889)

针对电鱼小脑样感觉预测回路的连接组与生理研究，把具体误差信号、教学通路和可塑位置联系起来。可移植的实验问题是某路误差在什么时刻、经哪条连接，能否提高下一次预测。Hepta 应保存当时输入、真实后果、教学信号身份和更新前状态，在相同误差序列下比较局部与全局更新。对人的信息搜索研究同时操纵读取成本与决策收益。对应到 VERIFY/CTRL，只有被读取的独立内容确实改变了有价动作，额外查询才构成可测收益。[连接组原研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC13784113/) · [信息搜索代价原研究](https://doi.org/10.1017/jdm.2026.10043)

12 月 3 日公开的 Waiting for Gödel 将编辑器和目标互换，跨 5 个模型、3 项基准观察到任务质量提升，但后代提出的修改未呈现一致更高质量，部分节约了 token。Daice 的 SAT 研究在 20 个谱系中有 7 个等预算超越种子，预登记确认中为 5/14，平均谱系优势仍不确定。Hepta 应分别报告采用发生、后继执行、改进器迁移、资源和置信区间。[编辑器互换研究](https://arxiv.org/abs/2612.06167) · [SAT 有证书的等预算对照](https://huggingface.co/blog/daicelabs/ri-is-not-rsi)

## 审计范围与当下仍待判定的项目

主干 11,575 个 Git 文件、122,456,598 字节均按实际内容核对。已发布 cell 研究树共 14,222 个文件、347,162,559 字节，约定范围内 14,192 个文件、346,799,581 字节已完成内容核实。此前约定排除范围的 30 个文件共 362,978 字节，只清点路径。49 个 Rust crate、40 个正式模块与七个研究职责另有逐项清单。字节核实、静态调用检查、人工阅读和行为验证分别有独立记录。后半早期覆盖数字是历史检查点，以本节为本次更新。[40 模块附录](https://chatgpt.com/library?file_id=libfile_fde3_f-876c00f83394819189a7a1f5c2efd227_0c5cbe419dbc8191a3e79946102f6674&account_id=personal) · [七职责实现附录](https://chatgpt.com/library?file_id=libfile_fde3_f-77a4ff347848191bc0f8ccd80432f39_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)

未决项包括全套六个失败点的根因与新全绿收据、原生正则处理在新受试者的净效用、按公开确认盐隔离的离散搜索强普通器对照、公开数值结果经类型化 owner 形成完整动作的实际结果、较高维记忆边界，以及七职责在同一运行中相对普通实现的可重复收益。研究进度可以因反例而前进，未取得的阳性结果仍须如实保留。此前的架构图、定理、阴性对照与完整审计如下。

---


# Hepta 全仓架构、七类 Cell 与递归自我改进审计

日期：2026-12-08（America/New_York），本次更新检查点 19:57。本文区分固定主干、已发布研究分支、历史研究、本轮实际运行及尚未执行的方案。工作环境重建曾清空临时草稿；本版依据已经发布的源码/证据、已保存的 125 条来源阅读清单与本轮审计记录重建，不声称保留丢失草稿的原字节。既有实验没有因此重跑。

详细附录：[40 个 framework 模块逐项源码与调用审计](https://chatgpt.com/library?file_id=libfile_fde3_f-876c00f83394819189a7a1f5c2efd227_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)、[七类 Cell 实现、优化器与状态边界](https://chatgpt.com/library?file_id=libfile_fde3_f-77a46ff347848191bc0f8ccd80432f39_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。恢复后另按固定主干重新获取并核验 117 份源文件，共 2,065,451 字节，覆盖 40 TECH、40 dossier、18 全文状态文档及关键调用文件。这与原 125 条清单有重叠，不相加为 242 个独立覆盖对象，更不宣称全部 11,575 文件逐行阅读。

## 一、直接回答三个核心问题

**Hepta 可以继续发展成以 cell 为基本单元、有私有状态、可局部学习、能重组的 AI 系统。当前证据尚未证明真正的递归自我改进，也没有证明全面超越现有 agent 范式。** 研究分支已经有真实模型前向、数值训练、状态持久化、候选发布、冷加载和后继决策变化，不能说只有命名。但“这些部件存在”“七类共同提高任务效用”“改进器自身跨代变强”是三个不同命题。

**基本干细胞应先选一种共同的可执行契约，承载两类可训练模板，另保留确定性执行组件。** 两类可训练起点是共享 frozen encoder 加私有 head/adapter，以及有私有 recurrent state 的时序内核。七类继续作为功能职责；类型数、参数共享组数、执行模板数和运行实例数分别选择，不把七当作自然常数。

**现有 framework 应进行有边界的架构重构，保留真实的所有权、执行、恢复和数据来源基础。** 首要改造是计算数据流、持久状态及真实学习后继消费，而不是重写所有基础设施。固定主干的 canonical runner 预装阶段输入、神经 checkpoint 只传摘要；本轮 #8204 已让后继输入来自真实前驱产物，并把 checkpoint 带到 Ready。持久 neuron owner 的 prepare/commit、一次性 Ready 提交与原 witness/segment 恢复已在独立草稿 #8215 实现并验证；实际生产模型登记、host 装配和完整 daemon 启动链仍未闭合。只加一个启动 setter 不能完成动态仿生系统。

以上“可以”是工程和研究方向判断，不是对未完成实验的成功保证。资料入口包括固定[主干开发定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/DEVELOPMENT.md)、[研究 population](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba31fbf3e0e0f63bb123a686159cf2077d76e068/scripts/hepta_cells/POPULATION.md)及后文逐项证据。

## 二、审计范围与版本边界

本轮盘点主干完整 Git 文件树：11,575 个跟踪文件、49 个 Hepta Rust crate、40 个正式模块；Hepta 范围有 1,551 个文件，Rust 源码约 542,223 行，其中测试相关约 193,678 行。全仓目录、依赖、40 模块的源码落点和文档声明、七类研究分支、关键非测试调用链及历史实验原件均进入审计；发现的具体问题继续修复和验证。

这些数量不表示逐行独立审阅了全部 54 万行，也不表示整个 Rust workspace 已重新编译。40 份 TECHNICAL 的完整选定章节、40 份 implementation map 的实际字段、8 份 CURRENT_IMPLEMENTATION 全文、10 份 README 全文、26 个源码块及有针对性的全仓调用搜索，都记录在[来源阅读清单](https://chatgpt.com/library?file_id=libfile_fde3_f-713364c586648191a9ba6f78483b79d5_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。清单共有 125 个文件阅读记录，固定源码/内容摘要及阅读范围。未逐条审阅观察到的全部 7,475 个远端分支。

| 对象 | 固定身份 | 证据用途 |
|---|---|---|
| main | `494689d10dde0883f9140b9ed6c42f1c97833fac` | 全仓架构、owner、普通入口和正式模块 |
| 已发布 cell research | `ba31fbf3e0e0f63bb123a686159cf2077d76e068` | 七类 Python population 与较新 native learning |
| 本地延续快照 | `3eb6f8766ffae2aedd638e813f3761ec3b74b05d` | 历史本地延续结果；本轮 GitHub 未查到该 commit，不能称已发布 |
| PRED-1 原始依赖 | `3959aac6829a345ef674b7901cbdd62316305d89` | 数值模型、原测试与原确认结果 |
| F/L/R 原研究 | `27c48ebcffa4c2413adb6be0156a0af6891c048d`，PR #6169 | 三代原对照和本轮 horizon 诊断来源 |
| 原生受控研究 consumer | PR #8192，观察 head `bcbd86ac95faff72728d7753c0a15d2485f1d990` | 冷加载后真实 forward，仍非默认采用 |
| owner successor stack | PR #8159，观察 head `8b8ce87ef016121808853ac8ec1c441f36bee3b6` | 已知有限控制的原生后继使用 |

`ba31...` 与上述本地延续快照的 cell、Agentd、Neuron 相关树一致，但新增本地结果不能被写成远端已交付。main 不含完整的当前 Python cell package；不能据此说整个项目没有七类实现。相反，研究分支有某项能力也不能自动算成 main 默认产品已经使用它。

本轮已执行的主干 development 文档检查通过；readiness self-test 为 15 项通过，readiness verify 通过。它们证明文档/协议/绑定的结构一致性，不证明真实产品闭环。54 个文档缺口闭合不能换算成 54 个实现或科学缺口闭合；registry 的 production 标记也不能直接解释为项目完成百分比。

### 2.1 全仓逐文件范围证据的更新

新建立了两个版本的完整、无截断路径清单，独立按Git tree二进制编码重建全部子树/root，再逐个匹配实际字节。main全部 **11,575/11,575文件、122,456,598B** 核实；已发表细胞研究版本 **13,925/14,222文件、149,889,109/347,162,559B** 核实，所有非qualification源代码/脚本/配置均已有精确内容。本次另补取207个源码文件与1,830个qualification文本；未用修补后版本顶替原版本。研究版本尚有267个二进制qualification、196,910,472B未取回，另30个此前排除的HIA文件仅保留路径清点；这些仍留在分母中，文件覆盖97.9117%不能掩盖字节覆盖43.1755%。

两份原阅读登记按相同内容去重后，main有171个、研究版本有162个文件具有明确登记的阅读范围；登记保留选定章节/实际字段/全文的区别。后续独立PR的阅读记录另列，不能把哈希扫描称为逐行语义审阅，也不能用新组合的测试覆盖两个旧版本的每一个文件。main→研究版本为2,647新增、73改变、0删除路径。完整方法、三次清点、失败的tree传输、字节缺口和每文件scope已交付：

- [全仓文件与审阅范围说明](https://chatgpt.com/library?file_id=libfile_fde3_f-f18532c648a88191ab32aa169f4bf8a0_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。
- [main 逐文件 CSV](https://chatgpt.com/library?file_id=libfile_fde3_f-f9ca5f03983081919d95e81c58eadc10_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。
- [细胞研究逐文件 CSV](https://chatgpt.com/library?file_id=libfile_fde3_f-e78fe560fc488191a241dea252c55a3b_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。
- [完整元数据、范围与重建脚本证据包](https://chatgpt.com/library?file_id=libfile_fde3_f-e3397a23d32081918cf04f71d6b647ca_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)：8,920,531B，SHA256 `b7cd9e3f20c9cb7ca23ac1fc9fa756490da1b34ff72c8470521f91795a5a5343`。

### 2.2 追加的二进制内容核对（19:57）
上述 v3 CSV 和八百九十二万字节证据包保留原状，并不代表本次追加核验后的终态。固定研究资格子树 `1e87046d38c63bc5dba45c8e5a7f1650bbbb5e30` 中再次按不可变 Git 路径读取 270 个二进制文件，合计 154,266,576B，逐件实际解码并重算含 Git blob 头的 SHA‑1 和原字节 SHA‑256；其中 7 件/408,322B 与前次已核内容重合。新增覆盖 263 件。研究版本当前为 **14,188/14,222 文件（99.7609%），303,747,363/347,162,559B（87.4943%）**。剩余三份 HCSN 大件（6,868,832、13,249,741、20,209,164B）因传输关闭未取得完整字节；另有一份 Mac 主机资格归档（2,724,481B）维持边界、不读内容，30 个 HIA 文件维持排除。没有接触暂停的 eval-seal 或重跑 HCSN 远端作业。本次 SHA 核对不是对压缩档中每个模型或函数的语义审阅。追加清单 SHA256 `e4d7b5cf82f9cb940d45e49647a26a496d4b48ca4e1796741de278cc1c25cf2f`。

## 三、真正 RSI 应怎样被识别

任务学习会改变权重或记忆，使下次任务表现不同；改进流程优化会改变 prompt、工具、学习率、重放、搜索或代码，得到更好的 solver；递归改进还要证明产生后继的 improver 本身变得更有效，而且该能力能被下一代实际继承。

令初始 solver 为 M0，新旧 improver 为 I_new/I_old，任务族为 T，总预算为 B。关键比较是同一起点上的：

\[
\Delta_{meta}=E_T[J(I_{new}(M_0,T;B))-J(I_{old}(M_0,T;B))].
\]

T 必须包含未用于生成/选择改进器的新任务族；两侧可见经验、编辑接口和完整费用要明确。否则更强的起始 solver、更大搜索次数或反复使用同一确认集，都可制造“改进器变强”的表象。行动改变环境时，每个策略必须执行自己的轨迹；一条历史轨迹不能补出未发生策略的真实终局。

当前 F/L/R 的 R 调整八种策略的提议概率，外层规则固定。固定外层代码本身不排除参数化 improver 发生递归改进；自修改源代码也不是唯一标准。真正缺的是独立新任务上更好的后继生成效率、保持和继承证据。必须与 [DGM](https://arxiv.org/abs/2505.22954)、[HGM](https://arxiv.org/abs/2510.21614)、[HyperAgents v2](https://arxiv.org/abs/2603.19461v2)以及强普通搜索/检索/条件策略比较，不能只胜过固定 prompt。

若固定评分 J 在 [0,1]，每代要求至少增加 δ>0，则这种增益最多出现 floor((1−J0)/δ) 次。无限时长、固定有限面板上的单调涨分不是合理的无限 RSI 定义。任务范围扩大或效率改变时，需要重新说明测量对象和可比性。

## 四、干细胞、分化类型与数量

### 4.1 共同单位是执行契约

一个 cell 至少要有输入/输出语义和维度、私有状态及时间含义、共享/私有参数、可更新部分、学习规则、连接许可、资源成本、模型/状态版本及评价端口。同一 ABI 不要求同一个网络，也不要求每个 cell 复制完整 LLM 或占一个独立进程。

共享不可变 encoder 与隔离可变 working state 可以同时成立。缓存还必须绑定问题、输入、候选顺序、历史、tokenizer、模型/量化、代际和权限范围；只按一段文本缓存会漏掉条件。真实 allocation、copy、queue、吞吐和尾延迟要测量，不能由 `Arc` 或 shared 的名字推出全链零拷贝。[既有执行契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/learning/CELL_EXECUTION_IMPLEMENTATION.md)。

### 4.2 当前实际路由

| family | 当前允许的职责 | kernel | 可训练部分 |
|---|---|---|---|
| shared_semantic | PERC、MEM、VERIFY | shared_head | frozen 或 heads |
| stateful_temporal | PRED、CTRL、ACT | GRU、diag_ssm | frozen 或 kernel_and_heads |
| deterministic | 全部七类 | retrieval、rule_verifier、numerical、tool_wrapper | frozen |

这是 [CellSpec 的硬规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba31fbf3e0e0f63bb123a686159cf2077d76e068/scripts/hepta_cells/population.py)，不是仅供参考的默认图。PopulationPlan 要求覆盖七个标签、7–128 个实例；plastic cap 默认 2，可配置 0–3，默认学习 MEM/PRED。它约束一个 pilot 的采用范围，不限制并行研究只许做两项。CfC 在模型研究中已有实现和梯度检查，但不在当前 registry 的同等准入范围；HCSN 亦未准入。

建议维持“一种共同契约、两类可训练起点、确定性支撑、七个起始职责、可变实例数”。GRU 是清楚的时序参照，diagonal recurrence 是有价值的对照；CfC、HCSN、Laya 和不同 encoder 由任务效用、保持与完整服务成本决定是否升级。不能因为更像生物便整体替换。

当前 encoder 方案中的 mmbert-small、granite-embedding-97m-r2、modernbert-base、实际 deployed-421m 和 no-change 都是待比较候选，不是本轮确认的冠军。固定 revision、预处理、投影和数值配置后，再在同一任务信息和预算下比较。主干 512 维合同、较新 1024 维研究特征、旧 14 维 Q24 imitation、64 维研究 consumer 必须分别处理，不能只因都叫 feature 就互接。[既有 stem 实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md)。

### 4.3 七不是已证明的最优数

职责标签数、独立参数函数数、计算模板数和实例数不同。把七个独立头装入一个条件 bank，仍然是七份可独立变化的函数。要减少参数共享组，必须真实绑定参数；要减少功能角色，必须在能测机制的任务上检验非劣。六标签计划被 V1 拒绝，只证明配置规则，不证明六类智能系统不可能完成任务。

新增类型应由可复现的负迁移、不同时间尺度、不兼容状态或连接需求支持，并证明相同信息/容量/预算的普通条件化模型不能充分处理。固定表征若把 x1/x2 压成同一 q(x)，只看到 q 的下游再多也无法区分；至少一项目标误差不小于目标差的一半。新增查询或回读原始来源可以改变限制，但要计信息和费用。

## 五、七类具体进度与下一验收

| 类别 | 已有实现和研究进展 | 尚不能声称 | 下一步直接验收 |
|---|---|---|---|
| PERC | frozen feature provider、共享批次、私有 readout、固定多模态投影与缺失掩码，研究路径有真实模型 subprocess | 固定投影已有通用多模态语义；共享接口等于零拷贝 | 普通任务消费可追溯特征；检验问题条件、时间、缺失和失效；与同 encoder 普通 head 对照 |
| MEM | exact retrieval、semantic association、MSE/CE 私有学习；HMCELL3 参数记忆与冷恢复 | reconstruction 就是未来预测；比 literal/retrieval/ridge 更好 | 分开 episodic、参数关联、规则记忆；A→B→A 保留、新任务迁移、来源撤回；先比较强普通检索 |
| PRED | action-conditioned GRU/diagonal、episode BPTT/Adam；CfC 数值代码；state/optimizer checkpoint | 已有稳健长期世界模型或通用 imagination | 同末端观测但不同历史的任务；reset、删 action、时间打乱；同时测预测损失和真实控制效用 |
| CTRL | 时序 policy 模板；原生 14D 两候选 imitation；训练后可改变 read/wait | 14D imitation 已是完整语义决策；一次动作改变证明长期协调 | 接真实成功/失败/超时/取消；对比 scheduler、planner、bandit 和同 DAG 单 controller 的终局效用/成本 |
| ACT | tool capability、执行/回读、effect 与 receipt 身份；时序 skill 模板 | 小 head 能独立生成任意代码和文本；调用数等于学习 | 使用实际 decoder/tool host，验证 partial effect、重复请求与重启；比较相同工具/decoder 普通 agent |
| VERIFY | logistic head、规则/性质/readback 检查，有真实训练与前向 | mandatory checker 无错就证明 learned selector 有贡献 | 实际 selection support 上的校准，错接受/错拒绝、节约 checker 成本与任务损失；未来独立确认 |
| LEARN | host 训练/评价/采用组织；FP64 parent-regularized ridge→Q24；有限策略/程序搜索、部分真实后继使用 | 多次训练、两轮 mutation 或 best-so-far 上升就是 RSI | 完整语义匹配的观测→训练→独立选择→冷后继；共同 M0、新任务族、全费用下比较新旧 improver |

EVAL 是独立评价权威，不是第八种 trainable lineage。VERIFY 可以学习风险和检查策略，但不能给自己生成独立真值、改变确认集或授予采用资格。出处为固定 [population 文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba31fbf3e0e0f63bb123a686159cf2077d76e068/scripts/hepta_cells/POPULATION.md)及上述研究分支实际模块。

### 5.1 保留历史负结果

以下是本轮审查的历史原件，不是本轮新增训练量。

| 研究 | 原始观察 | 解释 |
|---|---|---|
| PRED-1 | 48 fits、5 个确认 seed；GRU utility gain 0.01913140196，低于冻结门槛 0.020；91.4% 增益来自一个 seed | 真实训练存在，稳定实用收益门未过；接近门槛不是调低门槛的理由 |
| VERIFY-1 | 108 轨迹、652 forwards、88,151 tokens、3 heads；七个主臂均接受 4/12，均无 accepted-wrong、均有 mandatory readback | 原件/真实模型执行成立，learned selector 的额外收益未成立 |
| masked credit | 同信息 masked 与普通 SVD 参数差约 1.28e−15；DEV chosen errors 均从 2/12 升为 4/12 | MSE 降低可以伴随决策恶化；同算法改名不会解决目标/因果识别 |
| continual software | 本地延续中强 ordinary memory 在 16 个任务全成功，4 个 transfer 各臂全成功 | 相对收益 NULL，面板不足以区分机制 |
| 三代 F/L/R | R−L 最终 D 为 −0.0390625、+0.01171875、−0.01171875，平均 −0.0130208333 | R 已运行不等于稳定获益或 RSI 成功 |
| HCSN | 六确认 seed 仅五份已收集，第六 UNKNOWN；已有五 seed 九臂描述中 HCSN 排第八 | 不补造缺失结果，也不据不完整 cohort 优先替换现有时序内核 |

来源：[PRED-1 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3959aac6829a345ef674b7901cbdd62316305d89/qualification/pred1/evidence/RESULTS.zh-CN.md)、[VERIFY-1 原件索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f25124815a9832af9b00652a4741d794a744df06/qualification/cell-research-stages-20261108/followthrough-20261108/README.zh-CN.md)、[集成研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba31fbf3e0e0f63bb123a686159cf2077d76e068/qualification/cell-integrated-research-20261207/README.md)、[F/L/R #6169](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6169)。16/4 结果只属于前述本地延续版本。

### 5.2 原生闭环的真实位置

历史 native 研究经过真实 AuthBus/Memory source、ModelUpdate、训练 journal、ridge、独立 keyed selector、发布/激活/冷加载。在拟合之后创建的第四任务中，parent 的 wait 变为 candidate 的 read。但训练和 retention 各仅一个样本，目标是 14D imitation；candidate forward 约 0.227ms、完整 activated use 约 1.223s，完整 pipeline 约 11.429s且教师费用未包括。局部 forward 不代表全任务时延。

较新 1024D signed-FP32 observed-program GoalError 模型的特征、目标和数值制度不同，仍为 ResearchCandidateOnly/NO_ADOPTION。#8192 的 64D research head contract 及旧 14D Q24 路径不能自动成为它的 adapter。#8159 的有限控制任务、拒绝重复输入和本地冷进程工具调用是真实工程证据，不是新语义任务族上的递归改进。[PR #8192](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8192)、[PR #8159](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8159)。


HCSN clock-sensitivity 的原始五分片报告和 JSON 已重新从固定源码核对，不能与其他 HCSN 阶段混用。已收集 seed 为 860201、860203、860209、860213、860221，缺失 seed 为 **860239**；协议 SHA256 为 `0eb6bf046f51488da5fc015ddeb598fa080dce391335b178584ad29651e33720`。五 seed 中 HCSN 平均 NMSE 为 **0.0280706129**、九臂排第八；generic_financial 为 **0.0050319343**。五份共3,570次历史encoder调用，不是本轮新调用；同一任务/种群的七个view也不是七个独立样本。六seed的总门禁、成本置信区间和确认性检验仍为空。[原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba31fbf3e0e0f63bb123a686159cf2077d76e068/qualification/hcsn_continuation_20261207/clock_sensitivity/remote_v2/confirmation/FIVE_SHARD_REPORT.zh-CN.md)、[描述统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba31fbf3e0e0f63bb123a686159cf2077d76e068/qualification/hcsn_continuation_20261207/clock_sensitivity/remote_v2/confirmation/DESCRIPTIVE_5OF6.json)。

本轮14:19:29 America/New_York对**同一原请求** `hepta-cells-ca1a-clock-v2-confirm-860239`执行只读inspect，实际job `1a25718a233-e37d-1db91`正常结束；状态仍为 **RECONCILIATION_REQUIRED**，原submit outcome未知、receipts为空、观察错误HTTP_ERROR。历史记录有kernels.get 403，本次不能改写成一次新的403。没有重新提交、换seed、取消或清空ledger；读取失败不证明原任务没运行，也不把它记成零成本。

## 六、最新研究对路线的影响

生物学提供机制假说，不能把细胞命名直接当作人工系统性能证明。

| 一手研究 | 对 Hepta 的具体启发 | 不能据此推导 |
|---|---|---|
| [2026 cell-type-specific plasticity](https://www.nature.com/articles/s41467-026-74869-1) | 研究不同学习规则和状态机制，而不是只换角色标签 | 生物某细胞类型天然对应 Hepta 某 lineage |
| [2025 连续细胞类型表征](https://www.nature.com/articles/s41586-025-09644-1) | 将职责、连接、时间尺度和状态作为可连续变化的属性 | 人工系统恰好需要七个固定离散类型 |
| [2026 prediction/connectome 研究](https://www.nature.com/articles/s41586-026-10690-6) | 让功能和连接提出可检验预测，做真实干预 | 模仿局部连接图必然产生通用智能 |
| [MESU 贝叶斯持续学习](https://www.nature.com/articles/s41467-025-64601-w) | 把保持—可塑性权衡、参数不确定性和更新机制作为实验因素 | 某个正则项或重放比例可普遍解决灾难遗忘 |
| [Nested Learning](https://proceedings.neurips.cc/paper_files/paper/2025/hash/4309616aaed8e848009bc4a7ef73b493-Abstract-Conference.html) | 显式区分状态、参数、记忆、结构的更新频率 | 多个时间尺度已经证明 improver 递归获益 |
| [Spectral Collapse，ICML 2026](https://proceedings.mlr.press/v306/prakash26b.html) | 持续记录有效秩、梯度和可塑性衰减，而非只看当前 loss | 一个秩指标足以保证未来学习或泛化 |
| [ALMA](https://arxiv.org/html/2602.07755v1) | 将记忆更新/存储/检索程序纳入强基线 | 一次设计搜索改善等于新 improver 跨代更强 |
| [最新多 Agent 作者材料](https://multi-agent-eval.github.io/) | 比较同工具/公式/上下文和同 DAG 的强简单系统 | 更多节点、更复杂 topology 就有独立收益 |

ALMA 的公开 v1 在每个 benchmark 上搜索 43 个设计，部署重复不等于重新独立搜索；其 memory cost 口径不含设计搜索和完整 task solver。某个 Baba/GPT-5-mini 表格中 ALMA 为 33.3±2.4，而 Dynamic Cheatsheet 为 38.0±6.3，不能写成全部单元格都赢。Hepta 的 MEM 对照应至少包含无记忆、原日志检索、摘要、冻结 ALMA 设计或明确标注的适配、Hepta 方法，先匹配可见经验再做在线反事实。

多 Agent 论文旧 v2 的五样本协议与最新 slides 的三样本协议、adapter 修正后数字不可混算；最新官方资料中的 latency 是关键路径输出 token，不是实测墙钟。所谓 topology ceiling 是经验参照，不是数学上界。终稿入口受验证页阻挡，本轮没有声称读到其完整 camera-ready。两项接受状态由 [UBC 2026-12-04 清单](https://www.cs.ubc.ca/news/2026/12/neurips2026)核验；方法引用仍按本轮实际读到的公开版本。[官方 slides](https://neurips.cc/media/neurips-2026/Slides/139826.pdf)。

### 6.1 Mamba-3、KDA、RWKV-7 与 Titans/MIRAS 应怎样进入研究

进一步核对了这些序列模型的原论文和作者指向的固定实现。结论是按缺口选择机制，先验收局部内核；大型预训练模型的整模表现不直接决定 Hepta 小型 cell 的选择。[完整比较协议与固定源码](https://chatgpt.com/library?file_id=libfile_fde3_f-f9fe4fb10b94819186f611e6693b25e5_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)明确记录这四个新协议尚未执行。

| 候选机制 | 从原文核准的适用边界 | 建议最小区分实验与强对照 |
|---|---|---|
| [Mamba-3 v1](https://arxiv.org/html/2603.15569v1)的旋转/离散状态 | 二阶输入积分误差需λ=1/2+O(Δ)等条件，作者实证未强制；MIMO相近延迟使用更多FLOPs和特定H100/batch条件 | 带空事件的模7状态追踪；当前GRU、允许旋转的线性递推和确切计数器 |
| [Kimi Linear v2](https://arxiv.org/html/2510.26692v2)中的KDA | 逐坐标保留和delta写入；Kimi整模是KDA/MLA混合，不能当成小型纯KDA结论 | 多实体异质寿命关联；标量/多头GDN、GRU、有界字典；各臂获得同样失效信息 |
| [RWKV-7 v2](https://arxiv.org/html/2503.14456v2)的动态状态 | 乘积有界证明要求a_t不随时间变化；正则语言构造与实际门范围、GroupNorm epsilon及有限精度须分层 | 五寄存器swap/copy；GRU、具状态追踪能力的GDN、Transformer加等预算寄存器、确定性解释器 |
| [Titans](https://arxiv.org/html/2501.00663v1)/[MIRAS](https://arxiv.org/html/2504.13173v1)的快速学习记忆 | 上下文快速权重不自动成为跨任务可继承改进器；persistent prefix也不是磁盘持久化；chunk梯度取点属于算法 | 有污染的A→B→A；同MLP普通优化器、只改变内部损失的消融、检索/GDN/KDA |

这些是本审计提出的对照设计，并非论文已经在Hepta证明的结果。共同预算同时限制有效状态、参数、训练工作与每事件计算；缓存、动量、卷积历史、复制和冷恢复都须计入。不能补零、空转或遗漏状态来制造等容量。不能同时严格匹配时，比较共同可行预算内的质量—成本前沿，再把单机制消融与整架构选择分开。

本轮也核到RWKV-7的一处理论到实现的连接限制：附录将c=2构造改成c=1时还把w=1缩为1/2，而正文和所读官方实现的门范围下界约为0.5452；实际GroupNorm含epsilon，亦不具有理想的精确缩放不变性。因此不能逐字用这段构造证明发布实现无限长正确；这个观察同样不能反证该实现无法解决有关有限任务。选型仍需实际dtype、允许参数域、序列长度和强基线测量。

目前registry不接受这四种新内核，MEM也未获准接入当前stateful_temporal族。若确有任务收益，迁移必须版本化全部状态、缓存、数值配置和update rule，声明跨任务retain/reset与继承范围，并让实际owner提交和后继读取。这一层要求与新增模型论文无关，不能省略。

### 6.2 计算神经科学还改变哪些实验问题

最新生物研究更有价值的启发，是把细胞的前向功能、可塑性规则、局部信用与记忆分配分开干预。以下是据一手来源提出的 Hepta 推论，不是宣称生物实验已证明软件系统有效。

| 一手研究 | 已观察或建模的有限结果 | 对七类研究的具体改变 |
|---|---|---|
| [2026 cell-type-specific plasticity](https://www.nature.com/articles/s41467-026-74869-1) | 小鼠动作定时学习中，不同细胞群的可塑性对学习和群体动力学有不同作用 | 对MEM/PRED/CTRL分开冻结学习规则与前向计算；删除整个cell不能隔离“这类学习规则”的作用 |
| [2026 vectorized dendritic teaching](https://www.nature.com/articles/s41586-026-10190-7) | BCI任务中的细胞特异信号与因果角色、后续学习相关，定向扰动影响学习；不是大脑已被证明执行完整反传 | 逐参数/逐组信用信号要有真实结果来源；比较正确路由、符号反转和保持边际分布的错配，分别看终局效用与更新方向 |
| [2026 heterosynaptic calcium model](https://pmc.ncbi.nlm.nih.gov/articles/PMC12993064/) | 计算模型中，输入时序、空间位置和扩散改变相邻未刺激突触；部分序列选择性由该机制产生 | “未激活块不变”只是本轮布局等价控制的条件，不是所有学习规则的公理；若引入跨cell邻域更新，应显式声明邻接与更新算子，并同样提供给条件bank基线 |
| [2026 plateau-gated recognition preprint](https://www.janelia.org/publication/plateau-gated-one-shot-plasticity-supports-continual-recognition-memory) | 作者发布摘要提出把稳定的指导路径与可塑存储部分分离，研究写入分配和重复间隔下的干扰 | MEM可比较固定分配器与随存储漂移的分配器；匹配容量、写入次数和改写幅度，单独测新信息吸收与旧信息保留。该预印本本轮只取得作者公开摘要，未复现完整方法 |
| [2026-10-27 NEST多室神经元](https://pmc.ncbi.nlm.nih.gov/articles/PMC13714284/) | NESTML生成可配置子细胞动力学，并把运行时树突结构、数值积分和网络分配分开；双室Ca²⁺模型演示上下文/感觉一次关联。精细机制和仿真加速均有具体模型范围 | 将forward state、local plasticity和teaching signal分开作为机制干预；先与同信息/预算的普通内核比较，再决定是否引入更精细子细胞状态。仿真扩展性不是agent效用或RSI证明 |

对当前代码也要准确：[`ParameterPlasticitySignalV3`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd2442cc15755eb5c79178181706693a638e3a9d/codex-rs/hepta-plasticity/src/generator_v3.rs)已经逐参数携带eligibility、modulator、learning_rate、边界与evidence；profile明确不隐式广播。因此不需要为“向量化信用”重新发明字段。真实缺口是由哪个已认证owner从因果事件产生这些量，以及它们何时能带来任务改进。候选的确定性可重建，不等于这个学习信号就是梯度或有效信用。

一个直接的数学边界有助于验收：在没有clamp或量化改变方向时，冻结profile沿既定向量d只搜索缩放sd。对局部二次目标，若真正下降方向与d正交，任何非零正scale都可能比no-change更差，即使另一同范数、同权限的方向能改善。完整枚举31个scale只能证明这个有限profile内没有遗漏，不能证明已搜索全部有益改动。反过来，这也不是generator实现错误：其源码已经限定了complete的含义。LEARN下一步需要可区分的信号生成和候选机制，EVAL负责判定收益，不能把“生成器完整”升级成“学习已闭合”。

### 6.3 局部重放和中央调度应当正面对照

[2026 年 Nature Neuroscience 原研究](https://www.nature.com/articles/s41593-026-02362-5)观察到小鼠程序性任务中纹状体的离线序列重放不依赖完整海马体，部分内容特征与次日表现相关；重放速率本身未与次日改善呈正关联。[2025 年 Nature Communications 原研究](https://doi.org/10.1038/s41467-025-65354-2)在另一种大鼠任务中分开奖励与奖励预测误差；按预测误差偏置重放的模型比无重放、随机重放及按奖励偏置更符合该任务的行为。两者均未验证 Hepta，也不支持某一种普适组织方式。

工程推论：MEM 保管可重放经验及来源，但无需成为所有技能更新的唯一调度器。让 ACT/CTRL 在相同授权与预算下申请局部重放；比较共享 FIFO、均匀随机、误差优先、任务收益优先和局部技能重放。训练时只用已经发生的结果；独立 EVAL 在下一段未见轨迹上评价回报、稀有错误、旧技能遗忘和计算开销。把重复次数、被采样轨迹数、独立任务数分别计量。它与前述延迟监督及 Adam 状态绑定是兼容条件：重放一次旧误差，不等于在新参数、更换目标或新优化器状态下仍可直接执行同一更新。

## 七、framework 应怎样重构

### 7.1 保留已有地基

主干存在真实 SQLite operation/outbox/claim owner、Memory 读集和当前性复验、FinalUse、真实 App Server TurnStart 接线。CNS runtime 也确实 start/dispatch/status，但当前 ordinary live-shell composition 是两个只读 status organ，不能将计划中的 24 个 cognition organs 或七类 learning cells 算成已部署。

Browser 有实际 Rust→Node→FinalUse→durable journal→driver 的独立组合；默认 daemon 的完整 Servo/导航资格还未证明。UI 有真实 Rust/WASM DOM/fetch；未找到相应写控制后端路由，native gateway 当前主要为 GET 状态/健康。AgentdNeuronOwner、IterationLedger 与 topology 类型不等于普通 daemon 已持续学习；plasticity 的长存 owner 和具名生产者存在，但上游 frozen evaluated IterationEnvelope coordinator 仍有缺口。

这些结论来自固定主干的 40 模块清单和关键调用源码，不从文档的 planned/complete 字样推导产品状态。已发现的四处文档漂移在 #8197 修正。

### 7.2 普通入口与动态数据流

真实配置路径为 ObjectiveStart→objective_runtime::submit→AgentdState::start_canonical_intelligence→provider.build→runner.prepare_for_run_start→run/context admission。默认 CLI 仍没有构造完整 invocation provider。全仓检索只找到 trait、导出、字段、setter/getter 和使用点，未找到仓内具体 provider impl/bootstrap setter caller。

对固定主干的进一步核对发现，AgentdIntelligenceOwnerInputsV1 预装 15 个输入字段。NDU 阶段实际计算后只返回 digest；神经阶段要求预装 tick.ndu_digest 与新 predecessor 一致，`let (_, receipt)=sparse_tick(...)` 丢弃实际 checkpoint；intuition 才选出 candidate，evaluation request 却已预装 candidate ID。它能验证预制材料一致或消费已存在证据，但没有自动提供新观测下的在线阶段数据流。合法预计算可以实现部分结果，不能偷偷重复有状态或随机阶段再称一次真实执行。该段描述原实现；#8204 的已验证改动见 8.7，持久 owner 的新桥接另行验证。

必须区分两套“七”：canonical owners 是 objective.compiler、utility.ndu、neuron.runtime、prompt.optimizer、intuition.policy、context.compiler、learning.eval；它们不是 PERC/MEM/PRED/CTRL/ACT/VERIFY/LEARN。一 owner 可以消费多个 cell，也可以完全确定性执行。[实际 owner ports](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_product.rs)、[runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_product_runner.rs)。

### 7.3 四个重构边界

1. **共享计算与私有状态。** 版本绑定的 feature、批量激活、typed numerical message，明确 private recurrent state。一次底座前向服务多个兼容 head，并测实际成本。
2. **按实际阶段产物构造后继。** Provider 供当前 owner 和冻结配置；NDU 实际结果生成 SparseTick，实际 checkpoint 交持久 neuron owner，实际选择生成对应 EVAL 请求。需要新评价时等待真实证据。
3. **三个变化时间尺度。** 快 h/state、慢参数/replay/calibration、更慢 split/merge/router/improver。每类都有自己的时钟、切换及恢复语义；新权重不能直接配不兼容旧 hidden。
4. **采用与收益链。** 真实观测→dataset→候选→独立效用/保持/校准→版本切换→新任务冷消费。保留 no-change；改变目标不能借旧 profile 获得资格。

```mermaid
flowchart TB
    A["真实任务与工具观察"] --> B["共享表征与私有状态"]
    B --> C["cell 计算与实际阶段产物"]
    C --> D["既有执行器与资源 owner"]
    D --> A
    A --> E["学习与结构候选"]
    E --> F["独立评价：效用、保持、全成本"]
    F --> G["状态迁移与冷后继使用"]
    G --> B
```

图是要接通的反馈关系，不表示所有箭头当前已在普通产品运行。外部 effect 继续经过已有 owner；同 executor 内数值 cell 不必各占一个 App Server turn。

### 7.4 49个crate的实际装配面复核

以#8215完整codex-rs树另核49个Cargo manifest、49个根模块与导出面、97份关键源身份及实际caller。普通timer scheduler确实由Agentd `spawn_automation_service`启动，并恢复occurrence后调用原scheduler.tick。NeuralCircuit V2有真实SQLite register/start/claim/complete/reconciliation，但本次固定树排除tests后未找到普通调用者；taskflow二进制明确exit64提示effect dispatch未配置。SharedWorkerPool/FairCellQueue又是第三层，当前非测试caller仅在本crate，drain时的committed计数不能当作模型执行或WAL commit成功。

这三层必须分别接线。当前独立C1补丁把原 `CellReadoutModelPortV1` 的真实Q24 diagonal reconstruction接入原 `NeuronMicrobatchWorkerV1::run_authorized`，只在原FinalUse/fence/dispatch intent/terminal fsync完成后返回同次完整feature receipt。真实完整worker crate编译与15个限定测试（6新+9原）通过，124个其他测试明确过滤；原just fix/fmt退出0。该补丁现已发布为[草稿#8220](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8220)，head `c54a7787103a01af897c686005d5b313951b710d`，10个差异文件逐远端Git blob核对；完整原件347384B、42个archive成员。它不替代普通daemon注册、artifact CURRENT/selection/withdrawal或外部issuer。C2现已复用原artifact owner完成当前性检查并发布#8225；C3外部FinalUse client发布#8228，C4真实CPU观测已过限定gate并发布#8232，17个路径全部逐远端字节核验。三者均不自动构成普通daemon默认注册或完整端到端资格。实际native gate wrapper46.619016秒、nextest19.454秒，嵌套范围；fix18.7445秒、fmt0.1592秒。初次大cache复制超时发生在Rust前；一次launch_unknown在确认原job目录不存在且两个service unit均不存在后才恢复提交，原控制失败也保留。

若diag权重等于单位映射，任何输入都可有drive=prediction、零重建残差；因此残差为零不能推出任务预测正确或分布内。为此，C1保持明确的reconstruction语义，不将其receipt标作PRED收益或独立VERIFY/calibration。完整49表已随[#8220固定审计表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c54a7787103a01af897c686005d5b313951b710d/qualification/cell_reconstruction_worker_20261208/ASSEMBLY_AUDIT.zh-CN.md)保存；上述审计层次也不等于54万行逐行审阅或49crate全workspace测试。

## 八、本轮实际修复

### 8.1 依赖、真实 owner 与 CI

[PR #8195](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8195) 修复缺失的 `hepta_pred1.models`。population 类型描述无条件导入 Temporal，原树没有依赖，连纯 semantic/deterministic population 创建也会失败。本轮复现后，从实现自己固定的 3959... 恢复三份精确上游文件和 provenance。

实际 SQLite owner 的 semantic/numeric/temporal 创建、执行、落盘、关闭重开及相同请求重放均验证成功；检查的是 committed、state_applied、实际 logits、dot=23、temporal cursor 和完整状态，不只检查失败回执能重放。原六项数值/梯度/恢复测试加三项集成测试，单次 9/9。

现有 architecture workflow 增加 22 行，固定 Python 3.12 和原 NumPy 2.3.5，触发只看 cell 源码，并强制至少九项通过。正控 9/9；只跑六项旧测试即使 unittest 返回 0，wrapper 仍拒绝；缺依赖副本 0 passed/4 errors，guard 不会跳过；20 个既有 scope tests 通过。它补的是实际漏检路径，没有改 CI 规则来放行失败。

### 8.2 GoalError 数值尾部

原 loss 在 z=40、真实 GoalError 标签为真时，先加极小尾项再减 logit，残差又用 sigmoid(z)−1，两个仍可表示的量都消减为零。改为 signed-margin softplus 与 −sigmoid(−z)，没有把 error 标签偷换成 success。

真实原源码隔离 Rust 构建旧版为 5 pass/1 fail，独立新 target 修复版 8/8。一次拟合 loss 恢复为 4.248354255291589e−18，系数更新恢复为 +4.248354255291589e−9，更新后 loss 为 1.506095883283224e−36；负标签/负 logit 对称。第一次错误复用旧 ELF 的中间结果已标无效并保留，没有计成功。

### 8.3 完整特征与来源绑定

新增 `estimate_semantic_candidate_v1(observation,candidate_id)`，在算数值前核 encoder/base/original checkpoint，从同一已验证 Observation 取候选完整 1024D signed-FP32 tensor。原 parser 已检查 base 但未保留；现在保留该私有身份，原 framing 不变。

最终隔离 native 构建编译 12 个完整 Agentd 源文件（9 个生产、3 个测试）和原 hepta-types，真实 parser/process/fit/model/storage。12/12 通过，0 ignored、0 filtered：包括坐标 1023、候选重排/缺失、同宽异源身份、14/64D 错投影、身份先于数值、目标改变、真实参数落盘/冷恢复和既有数值/wire。该 12 项包含此前 8 项，不能相加成 20 个独立测试。

构建约 7.329937s，测试约 0.093428s，ELF SHA256 `ec5826ea878ab873d0a3fc1f017548264cca0922b4196c2b9b387101b4eec8dc`。最终五份源码在 Rog 使用 pinned rustfmt 1.96.0 format/check，均 0；本地缺 rustfmt 的失败尝试另记，格式化后未重跑。中间遗漏 sha2、临时目录 quota、harness 额外 pretty_assertions 遮蔽 crate 依赖的问题均保留；最终去掉多余依赖后独立构建，生产 Cargo/lock 未改。

此阶段使用 transport/numerical fixtures，未启动真实 encoder subprocess；输出仍为未校准 research GoalError，不能当 confidence/utility/adoption。真实 encoder 到该原生接口及独立冷进程的后续探针已完成，详见 8.9；其成功不改变本阶段的 fixture 性质。[固定源码与完整 scope](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bd2442cc15755eb5c79178181706693a638e3a9d/qualification/cell_repairs_20261208)。

### 8.4 四处状态文档

[PR #8197](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8197) 当前修改四份已有文档，56 行新增/15 行删除，head 为 `80e902427efc1b270278ca9dd6fc0ac95c519675`。AuthBus 不再误称 operation 仅为内存参考；intelligence.control 不再把已存在的配置式 ObjectiveStart 路由写成无 daemon caller。第二个提交补记实际 `hepta-agentd-browser` Rust 单次入口及 Rust/WebAssembly 控制界面的 DOM/HTTP transport。仍保留默认 writer/provider 为 None、当前 Servo worker、长期 daemon/current-revocation 组合、配套 UI 后端、目标主机和生产资格缺口，未放开 production 或 activation。

原先两处 operations/intelligence 修改在独立完整 checkout 中通过 maps/module-docs/readiness development 的修改前后检查，diff check 和实际 just fmt --base 返回 0。后续两份 browser/UI 文档另行逐源码核对，真实主干 formatter 在独立文档 checkout 中返回 0、字节未变；Markdown 没有选中格式化组，未重跑前三项开发检查，也没有把文档改动当行为测试。历史 map 锚点对象缺失的尝试在写入前失败，未替换历史身份。两次验证都不代替 Rust 构建或产品启用。[四文件改动与逐次验证](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8197)。

### 8.5 实际时序训练目标的数值正确性

[PR #8202](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8202) 先修复 PRED-1 和 CfC 两份实际实现，首提交为 `1aab1dd728135447561a6ee218a0a87b446aee95`；新增 semantic 修复后的当前 head 为 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`。原代码在 logits `[40,0]`、第一个类正确时返回零 loss，且丢失应为 `−4.248354255291589e−18` 的正确类梯度；给 `[4,0]` 同加可表示公共偏置 `1e16`，又把应为 `0.018149927917809738` 的 loss 算成零；两个有限样本权重 `1e308` 求和溢出后，把本应为 `log(2)` 的整批目标和梯度归零。这三个固定反例都先在原 Model 复现，调用链审查又发现 CfC 覆盖同名方法、复制了相同错误，再在原 CfC 复现。[原始输入与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1aab1dd728135447561a6ee218a0a87b446aee95/qualification/cell_temporal_numerics_20261208)。

修复不改变数学目标：把允许类别 A 和其余类别 B 的 log mass 记为 a、b，使用 `L=softplus(b−a)`，A 上梯度为 `−P(B)softmax_A`，B 上为 `+P(B)softmax_B`；先减共同最大 logit，样本权重先除其有限正最大值，再归一化。两个实际 recurrent 实现共用私有 loss helper，递归方程、BPTT 和 Adam 规则保留。A 包含全部类别时，loss/梯度仍精确为零。极端相反有限 float 的差仍可能溢出、微小相对权重仍可能下溢，不能因此宣称全浮点域都可训练。

原代码的四项新增回归为 4/4 失败；最终原有与新增共 14/14 通过，包含真实 Cell/SQLite 混合种群执行、逐参数时序梯度、checkpoint/optimizer 后继和 replay。最终测试体 0.673 秒，实际计数为 426 次 Model 加 6 次 CfC `fit_step` 调用且均返回；这是调用数，不等于 432 次非零更新，更不是独立任务收益样本。先前中间版本的 10 项测试和 414 次 fit 调用另留原件。真实 `just fmt` 返回 0，四份实现/测试文件字节未改，未在最终格式化后重测。52 项原件归档 68,880 字节，SHA-256 `b398513ad9465be39b7fab4a94adb8d0ccbebd89d771ad024f2c83caa307ebe6`；17 个发布 blob 全部回读匹配。[数学推导、计数及局限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1aab1dd728135447561a6ee218a0a87b446aee95/qualification/cell_temporal_numerics_20261208/README.md)。


### 8.6 Semantic LocalObjective 的同类数值错误

同一 #8202 的后续提交还修复实际 LocalObjective 交叉熵：二分类和三分类在正确类logit=40时，原实现把可表示的loss与梯度舍入为零。修复使用与概率分组等价的稳定形式；对原整数logits先做原整数差再转浮点，避免新helper把整数掩码容器当浮点缓冲。整数回归是在发布前审查中追加，未把早期七项结果冒充最终结果。

最终 **8/8** 通过，测试体0.042436540s、命令0.129772171s，共32次objective调用、0次head更新；其中一次真实非时序SQLite owner集成使用三次明确的identity callback，未启动语言模型。真实just fmt返回0，审阅字节未变。48个原件归档73,764B，SHA256 `af73a85ba3973a196ad74ad5fc5052263b6dcdf779b4a2a57c5fa46d3596bc74`。前述时序14项与这里8项来自不同gate/源码阶段，不能宣称同一个最终命令跑了22项。[当前修复与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/qualification)。

### 8.7 普通调用者的实际阶段数据流

[#8204](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8204) 已发布到 `99e6f229866c6291dd63bb34fa30d5ffb23a5ea5`。普通ObjectiveStart的build_plan现在可使用typed staged builder：实际NDU产物生成后续neural输入，实际选择和context生成对应evaluation请求；通过最终有效性检查后，Ready持有完整config/tick/receipt/checkpoint。旧provider默认行为保持兼容，默认配置没有自动启用新provider。

实际编译完整Agentd crate后，目标范围 **19/19** 通过，其中8项新增、11项既有；302个其他lib tests被过滤，不称全crate测试。命令394.203s，其中测试2.227s；随后真实just fix 207.269s、just fmt 0.265s均返回0，两个无关旧代码格式修正已记录后恢复，格式后没有重跑行为测试。原件归档126,745B，SHA256 `648a14ac60b928334a4bdab6db6195a458b49e0e3c8061c23589cfa84b8d31b5`。[精确源码与证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/99e6f229866c6291dd63bb34fa30d5ffb23a5ea5/qualification/canonical_staged_inputs_20261208)。

它仍不把worker内的checkpoint当作inference.control feature receipt，也不在Ready前提交持久neuron owner。独立实现正在增加opaque preparation、owner incarnation绑定、Ready的一次性消费与原journal/witness提交。首轮编译错误和一个预期过晚错误分类的失败断言均保留；正在审查并发竞争、deadline、已提交后admission失败的receipt保留，以及pending witness/分段续写的生命周期，尚不预支这条桥接的成功。

### 8.8 冻结 cohort 与实际释放集合的绑定

[#8206](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8206) 固定head `85808534ebf56850357d33a278fe2398cdd14af5`。原实现允许六类冻结/释放集合发生偏移仍被接受；现在封存train/held-out两侧各自的principal、episode、window六个规范化ID集合，并限制当前V1为单一最终window，因为原结构没有可表示多window联合roster的字段。

原五项检查为4 pass/1 fail，自动重试确实又执行一次，14次调用没有改写为七次。修复后的evaluation非ignored范围共 **163项得到passing结果，但来自两次命令**：首次139 pass/24 fail是共享临时目录quota错误；确认独立TMPDIR后，只重跑原24项并全部通过。随后三下游crate的指定lib范围18/18；此前一次all-target编译在780.9668s超时、尚未开始测试，同样保留。真实四crate just fix和最终just fmt已完成，没有把分开的运行汇成一次全绿。[精确源码及证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/85808534ebf56850357d33a278fe2398cdd14af5/qualification/learning_eval_cohort_20261208)。

**六个marginal ID集合相等不证明联合tuple、重复次数、行内容真实性、custody或统计独立性。** 回执语义审查还复现另一个独立问题：原ProductQualificationReceipt摘要未覆盖嵌套decision的disposition、failed metrics和若干评估身份，五种单独修改仍能通过原校验。后续自动内容审查中断该分支执行，工具没有给出更具体的规则位置；未经后态验证的草稿已保留并排除于#8206。该问题仍开放，不以已签名V2或已关闭cohort集合问题代替。

### 8.9 真实 encoder、完整1024D、原生GoalError与冷进程

[#8208](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8208) 固定head `d6536c7976af2e99c4bd4483892f4f8d64e7ae39`，15个发布文件全部回读匹配。使用原Qwen3-0.6B revision `c1899de289a04d12100db370d81485cdf75e47ca`、原SmolLM2-360M-Instruct revision `a10cc1512eabd3dde888204e902eca88bddb4951`和两个历史已训练head。18个公开资产共2,246,266,895B，完整逐文件SHA校验；没有随机替换模型、重训head或以投影小向量冒充原特征。

Rog完成两次Qwen forward，共 **309 tokens**，得到两份完整1024D FP32特征；它们同时有正负值，范围分别约−18.318…82.053和−18.404…81.641。Smol只加载、forward为0。七个实际operation均记录start/completion；两次assessment交给编译原生产源码的native GoalError接口。随后**另起原生冷进程**，从原checkpoint与完整feature恢复；两个head×两个candidate的四个分数及64位表示逐位相同，原25个attempt文件保持不变。

主线程独立检查19项通过，逐坐标顺序折叠也逐位复现四个分数；80位Decimal诊断差约4.69e−18至1.388e−16，属于描述性复核，没有事后改阈值。live native命令wall 8.782875108s，cold命令0.043293956s；两个feature operation wall 2.008520377s、CPU 4.125424728s，均有明确嵌套范围，不能重复相加。171文件原件归档953,306B，SHA256 `c9f6fe82d19ef357801cda2c13d2dfaa7c2af44c133ed991edbf7d2019806cd4`。[完整方法、结果和成本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d6536c7976af2e99c4bd4483892f4f8d64e7ae39/qualification/cell_real_encoder_continuity_20261208)。

这关闭“该native接口只吃合成transport fixture”的具体缺口；新训练0、真实任务执行0、模型采用0、独立科学任务N=0。它没有证明GoalError已校准，也没有提供daemon的生产descriptor/composer。现有neuron V1允许1…512维、各Q24值在±8内，不能直接容纳这两份完整1024D FP32；每份有29个坐标超界。正在构造明确命名为raw GoalError的单标量研究适配器，先消费全特征，再保留原模型/来源和量化误差。它不签发owner receipt、witness或Ready，也不能把同一p复制到drive/prediction制造零残差。

### 8.10 具来源的 GoalError 研究标量

[PR #8213](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8213)，固定head `113a07f8fa95b9136e0580c6a0ce69757071a65c`，给完整1024D Observation及原已训练读出增加显式派生特征。`ObservedGoalErrorFeatureV1`保留不可变模型、Observation和candidate activation的借用，不提供外部score或反序列化构造。descriptor绑定完整model与数值参数身份，实例再绑定原source/tensor/candidate/raw f64 bits/Q24。它是新研究特征空间，有损且未经独立校准。[固定接口与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/113a07f8fa95b9136e0580c6a0ce69757071a65c/qualification/goalerror_scalar_feature_20261208)。

对p∈[0,1]，q=round(2²⁴p)，最近整数、平局远离零，可直接证明|q/2²⁴−p|≤2⁻²⁵；这只是编码界。两个原tensor均有29坐标超出Neuron V1的±8，并且1024D超过512D上限，不能裁剪/截断后仍沿用原身份。四个旧head/candidate组合冷读的raw bits完全不变，Q24编码误差约9.6675e−9至1.88809e−8，另用整数/Fraction独立核准。32个原件前后SHA不变；0新encoder、0训练，新增四次logistic readout。

两项新增原生检查2/2，12项旧检查被明确过滤；这是实际模块的隔离workspace，不是完整Agentd crate gate。完整wrapper16.126508秒，初次因PATH缺nextest在编译/评分前失败的0.055520秒也保留。原just fmt与check均通过；格式后未重跑。原已训练readout来源是历史Python训练checkpoint，经`from_frozen_readout`导入，并非本轮已执行native ModelUpdate completion。下一条真实研究制品登记链正在明确保留这个差别。

### 8.11 原 Neuron owner 与普通 Ready 的持久化连接

[PR #8215](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8215)，固定head `3f3c9fa1280d7b4f85617678f495a3241a0a3ee1`，在#8204上增加26个源码/测试文件与12个证据文件。原owner tick在推理后立即写journal/witness；直接放入早期staged builder会让后续abstain、slow path或失败之前就发表状态。现拆为同一owner的prepare和commit，保留原InferenceControlModelPort完整receipt、原journal及witness协议。[固定说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f3c9fa1280d7b4f85617678f495a3241a0a3ee1/qualification/neuron_owner_ready_20261208/README.md)。

私有、不可Clone/反序列化的prepared token绑定owner incarnation、完整config/input/model receipt与前驱。prepare做真实model调用和纯kernel预览，不发表journal/witness；普通Ready在原owner锁内复核实时snapshot/RunStart后消费一次，commit重算确定性kernel，不再调用model。Ready克隆共享单次消费能力；try_lock避免一个超时后仍运行的model worker阻塞Ready线程。原V1执行计时定义保留，并另测witness CAS/commit wall，不能把这些不同区间相加。

journal已写而witness CAS未完成时，typed error保留原anchor和不可Clone pending ticket；显式reconcile仅处理原pending CAS，不运行model、不追加frame、不重建Ready。再次失败保留ticket，成功后拒绝第二次消费；过期Ready可以结清既有见证，但当前owner/snapshot撤回仍拒绝。原segment rollover/recover入口继续验证真实文件、frontier/witness；pending时不允许rollover。提交之后run/context admission失败会保留已承认的Neuron receipt，不伪装跨owner原子回滚。

真实验证保留v1–v5：早期编译/测试断言问题、一次104选例中103过1失败及其后单例修正均未删；最终相关runtime5/5、Agentd10/10通过，另有此前7项新增runtime覆盖。10项Agentd测试本体2.932秒、wrapper27.847秒；just fix261.498秒与fmt0.757秒退出0，两个无关改动恢复。全部最终26个源码字节经Git subtree核对。正控使用实际build_plan/准备/普通Ready同一提交helper，但最终RunStart closure和model输出为明确fixture，并非完整签名ObjectiveStart/Fleet启动。尚无默认登记的生产NeuronInferenceControlPort，也未新增自动daemon恢复循环；host必须保留未结清ticket，不能将它当跨进程可序列化能力。

### 8.12 原 artifact owner 的真实研究登记、选择、冷读与撤回

[PR #8218](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8218)，head `e2bffa69fc647a39c0cfdbd3f87c5b3ed346a039`，叠在#8213。新增的 `FrozenObservedGoalErrorArtifactV1` 保存原 checkpoint、readout ID 和原 f64le 参数；`RegisteredObservedGoalErrorResearchV1` 复用原 `LearningArtifactOwnerService`、独立 selector、`load_selected_candidate` 和 `RevalidatingCandidate`，每次数值读取重验完整 V2 manifest、CURRENT、selection、owner trust 和当时已安装的 withdrawal frontier。没有复制一套 registry。[固定说明与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e2bffa69fc647a39c0cfdbd3f87c5b3ed346a039/qualification/goalerror_research_registration_20261208)。

实际反例是：原 owner 安装 dataset withdrawal 不改变 compatibility registry 的 CURRENT。只比 CURRENT 的缓存会漏掉撤回。新 reader 用现有 `withdrawal_registry().admit_manifest` 单独核对；CURRENT head 未变时仍拒绝 `WithdrawnDataset`，失败后 reader 永久关闭。V1 registry 的 support_digest 是完整 V2 manifest digest，不能冒充 dataset digest。

新增3个原生测试通过、14个旧测试明确过滤。首轮计划误把真实 candidate `program.left` 写成 `left`，真实 owner fixture 已完成发布后在候选 lookup 拒绝；错误、计划、已产生的 store 均保留，0新数值调用。修订ID后复用同一ELF，一次live和一次新进程cold读取原1024D输入、原3073参数，raw bits均为 `3fea8fd77acf4f32`，Q24为13926076。没有重新调用encoder或fit；两次历史readout不是两个独立任务。

首轮wrapper25.795328秒；ID修订后的两进程wrapper0.140210秒，live0.092399/cold0.037668属于其内部，不能重复相加。原just fix14.4386秒、fmt0.13579秒、check0.08670秒均退出0；格式后无行为重测。最终16个文件逐Git blob和远端内容回读一致，完整无损归档1,041,071字节、SHA256 `fe314eb4c7134ea53e3b8d78df4f25bdef70ee2feb3c377604b1309f035a44c5`，仅其确切路径加入原blob-size例外。

研究登记保持 `ResearchCandidateOnly`／`DENY_ALL`。签名材料、producer/runtime/device facts是明确fixture，原训练数据真实性/custody、source-use授权与生产issuer没有因此闭合。撤回是在cold进程重开后才安装并验证，不能说已证明跨重启撤回分发。事后GoalError不能替换 `p_before_dispatch`，也不能通过 `drive=prediction=p` 制造零残差。

### 8.13 已发布的优化器范数与裁剪修复

在#8216精确源码上又确认4类真实数值错误：平方范数会将约exp(−400)的非零梯度算成0；有限大梯度在clip前平方溢出；clip/norm先下溢导致可表示的裁剪结果被抹成0；旧max(norm,1e−12)对小梯度额外缩小。令M=max|g_i|，M>0时s=√Σ(g_i/M)²；比较M>clip/s，触发时直接构造(g_i/M)(clip/s)，避免先构造溢出的完整norm或下溢的乘法系数。原梯度全部为零时仍不消耗Adam动量。

冻结计划后，HeptaRuntime Colab CPU真实执行baseline和candidate。diag-SSM/GRU/CfC的4×3个旧坏案例全部复现；5×3个candidate场景（含热Adam后未知标签正控）全部通过。整个候选26-method门禁首轮为25过1导入错误：云端fixture漏带仓库原 `temporal_qualification.py`。补入该文件原Git blob后，只执行此前受阻的1个旧方法，真实18次fit及原梯度/恢复检查通过；25个已通过方法不重跑。两轮合计有26个唯一测试通过记录，不冒称一次全绿26-method运行。

根独立读取并核准44个冻结输入、13个首轮结果文件及36份before/after数组记录。首轮实际450次fit尝试、447次非空返回、437个递归Adam步；补验另18/18，合计468次尝试、465次非空返回、455个Model/CfC递归Adam步（不是所有模块优化器的全局总数）。许多调用来自原unit tests，科学独立N=0、外部encoder=0。首轮科学wrapper8.745656秒/含启动8.872833秒，补验1.507530/1.579707秒，属于嵌套范围。

完整原件SHA分别为 `d8adc5c6150492958e1b810a4d268d3cc92bd59044233cb98bf4db6bcfce719f`（273091B）和 `7b3bd04354e1d0d5fa251f5c7f8eb34389ed875e353b45a5046fd0e00156c66d`（124957B）。两次自有Colab runtime均已COLLECTED并由原控制器确认释放。源码与CI最低覆盖21→26已发布为[草稿#8223](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8223)，head `eb22bd412a654c31e5037ce669291dec370dff1c`、tree `635e26164d9a4208c6518849d1f17e138f57b3ed`，26/26远端文件逐字回读一致。真实原just fmt与fmt --check分别0.167548/0.114106秒并exit0；Ruff0.15.13的wheel与原lock SHA一致。模型仍为实验原字节 `bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b`；仅新测试格式变化，AST相同，无格式后行为重跑。缺uv、150秒pip安装超时、240秒下载supervisor超时及一次direct-file来源匹配失败均保留；pip timeout时尚未写盘的stdout/stderr缓冲未能保留，未伪造补录。精确续传和原lock校验后，按命名requirement从本地已验wheel安装解决环境问题；未改lock、formatter规则或封存豁免。[完整结果、成本与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/eb22bd412a654c31e5037ce669291dec370dff1c/qualification/cell_optimizer_norm_20261208)。该修复不保证任意巨大lr/clip的Adam矩运算安全，也不消除subnormal量化；CellOwner对JSON数值的界与直接Model接口不同，1e200案例仅属于后者。

### 8.14 C2：真实 cell 读出接原 artifact owner

[草稿#8225](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8225) 的固定head为 `e7fdcf9c930e6077222d5995abb316236be648ee`，base为#8220 `c54a7787103a01af897c686005d5b313951b710d`。19个发布路径均逐字节/远端Git SHA核验，包括1,222,072B完整原件，SHA256 `a6682509c47a7c8ac59c76e437d007207e1e55b2058d3960ef1b282bf322a878`。超出512,000B的唯一归档按原blob checker增加精确路径例外，先保存原拒绝、再以原门通过；未抬全局大小阈值。[源码、契约与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e7fdcf9c930e6077222d5995abb316236be648ee/qualification)。

实现复用原ArtifactOwner的CURRENT、selector、canonical load、RevalidatingCandidate与withdrawal.admit_manifest，未建立第二份registry。cell profile绑定完整CellDefinition、runtime、objective/schema/normalization及V2 manifest；保留provenance_mode与外部dataset要求，genesis不冒充独立数据。父代闭包要求generation严格递减、拒绝环且深度最多32；检查的是已登记声明闭包与CURRENT投影，没有重载每一祖先的完整训练payload或证明训练真实性。

读取先在FinalUse claim前检查；私有before_model hook又在原worker已完成FinalUse/fence/持久dispatch intent之后、实际kernel之前，使用新读时钟重新检查CURRENT/selector/withdrawal。terminal后再检查时若资格已失效，返回保留historical_execution的CompletedUnavailable；已经真实完成并持久确认的执行不能伪写成从未发生。artifact秒级到期沿用原接口的now_ms/1000和包含端点语义，FinalUse仍用毫秒。单owner借用不是分布式撤回事务。

首次gate因原just wrapper已自带--no-fail-fast而重复传参，在0.1553秒内、编译前退出2；0模型调用。只去掉重复flag后，原完整worker crate的6个新案例和6个受影响C1案例 **12/12通过、retries=0、133项明确过滤**。7次真实Q24计算（新3、原C1四次），0外部encoder/fit/独立任务。实际过期跨秒案例在kernel前拒绝且保留dispatch intent；terminal后失效案例保留真实ACK。wrapper49.6674秒，编译24.76秒、Nextest24.585秒为嵌套范围。just fix最初因副本无VCS拒绝且源码diff为空；按原支持的--allow-no-vcs参数后通过。原just fmt/check、Bazel lock入口均通过，锁文件未变化，完整源清单无范围外改动，无格式后行为重跑。仍未安装普通host或外部issuer。

### 8.15 C3：强信任边界的 microbatch FinalUse client

[草稿#8228](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8228)，固定head `622e9da65069b907aafc041970cf836812d4151a`，base同为#8220；14个发布文件逐字回读一致，6个审阅commit，86件原始输入/失败/输出已核验，完整归档396,261B。根另读取远端确认draft/open/unmerged与相同head。[源码和全部验证记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/622e9da65069b907aafc041970cf836812d4151a/qualification/neuron_final_use_client_20261208)。

microbatch请求固定operation为neuron.microbatch.worker.v1，复用原plan的完整FinalUse binding；turn-start仍是runtime.codex.turn_start。新client复用原Unix peer UID、socket权限、Linux进程固定、framing和deadline，不在客户端持签名钥匙。配置必须有issuer keyring和进程固定。authority通过原open_state_dir_with_issuer_keys接可信host clock和外部frontier；request_grant只运送grant，真正claim仍唯一发生在原worker。被拒绝的issuer响应也推进撤销frontier，使旧head后续被拒绝。原turn-start的运输逻辑经机械提取复核保留。

v1的14个唯一案例8过6失败，失败的原默认自动重试也完整保留。直接把约498MB的libtest二进制作为进程固定对象，每次完整哈希约6.3秒，两次身份核验可超过冻结的10秒请求预算；不是签名门本身放行失败。v2在原有小型test_final_use_issuer添加私有无签名proxy模式，固定实际629,144B peer，转发原帧至独立受控测试signer；没有放宽生产deadline或信任门。唯一v2运行 **15/15通过、retries=0、133项过滤**，含8新、6原unit、1原process回归。wrapper25.3117秒/Nextest5.472秒；18次实际request_grant的普通调用约16.8–22.5ms，真实5秒timeout为5.00117秒。这是小型受控peer测量，不代表生产issuer性能。

原just fix退出0、12.116秒；只有测试日志closure的等价Clippy替换。原just fmt/check为0.359/0.291秒，8个最终源码路径固定，无格式后行为测试。测试signer不构成生产custody部署；HostAnchoredClock仍依赖OS与独立保留floor，FileFrontier检测单侧回滚而非两个信任域一起回滚。新client需要真实外部policy socket服务、密钥/审批运营及普通host接线，不能凭本次测试关闭这些条件。

### 8.16 C4：已执行的真实 CPU 观测与范围限制

C4在#8220精确codex-rs树 `ac56ef43eee0d787d55b220da69555accb68164f` 上新增5个源路径。准备阶段逐Git blob/mode核对10,490个baseline文件和5份原构建工具；这是完整字节身份核验，不是新增逐行审阅，也不是宣称本地具有完整上游root tree。冻结PLAN SHA256 `0b61df0a99bec2c37cea4475f74b1acf19ad656664f1e28b2b8b6995d5697ff7`。真实gate/fix/fmt与独立原件核验均完成，现已发布[草稿#8232](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8232)，固定head `94d6ea6f82241a0104d54d6ab2bb3d3e7eaa3ad6`，17/17路径逐字/Git blob回读。最终codex tree为 `c886f5849c597bbf319133c961de9ca7c4a6837d`，完整归档1,834,308B、106成员，SHA256 `cd072939eb52aeb33ca86dfa201763941e545de6701f7b45759bb5fa34422bfb`；原blob门只新增该档案的精确路径例外。[原件和独立资源范围审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/94d6ea6f82241a0104d54d6ab2bb3d3e7eaa3ad6/qualification/cell_cpu_observer_20261208)。

实际Linux host描述读取/proc/self/exe的完整ELF SHA、boot ID和/proc/self/stat的进程起始字段，并将明确的观测profile绑定runtime。device表示当前boot/架构域，不是假称具体物理核心证明，也未证明加载库、内核或硬件身份。新observer构造时与完整CellDefinition的runtime/device/quantization逐项匹配。实际RSS取自有界读取/proc/self/smaps_rollup的Rss字段，保存原读值、正文digest和采样时长；begin/finish两样本的最大值只代表两次采样，绝不叫真实峰值或单模型RSS。[Linux proc官方说明](https://docs.kernel.org/filesystems/proc.html)。

GlobalAlloc计数器测当前进程Rust全局分配器中成功alloc/alloc_zeroed的请求大小及成功realloc的新大小；单调epoch/PID绑定，永久overflow标志，拒绝窗口内及跨窗口回退。它包含其它线程的分配，排除栈、预先分配/借用buffer、FFI/mmap和分配器开销。此profile仅限定当前同步纯Rust Q24路径；trait本身不是调用者自证可信的机制。原库的forbid(unsafe_code)未改，测试可执行文件在应用层安装System allocator计数。优化器可能消除分配等约束沿用[Rust GlobalAlloc官方契约](https://doc.rust-lang.org/std/alloc/trait.GlobalAlloc.html)。

原CellReadoutModelPort在begin和finish之间真实evaluate。较早的请求/配置/hash工作，较晚的drive clone、输出digest/输出校验，以及外层owner/worker和RSS-after读取均不在该分配窗口内。last measurement只是一份有界内存旁证，不是新ledger、durable成本账本或资格authority。即使64Q真实算术输出随后被原8Q端口界拒绝，实际已付的计算仍有测量记录。

唯一native gate **5/5通过、零重试**：7次真实Q24 evaluate、2次正常输出、4次计算后的注入counter故障、1次64Q输出界拒绝；另有构造身份不匹配、窗口重叠/错请求和跨窗口reset拒绝。原5测试保留21个counter snapshot、21次RSS读取和11份measurement记录。wrapper18.939972秒、Nextest4.069秒；测试ELF为62,464,776B，SHA256 `314e5f5484353ff7b168f695be72f6636578b9437f4724f3ebacb824663e1cd9`，已冻结。

两次正常调用的原算术latency分别 **4/2微秒**，包含校验、采样和回执构造的整次port为 **307/172微秒**；两者不能替代完整tick成本。counter窗口各为280B成功请求，RSS样本max分别10,809,344/10,825,728B，只有两个样本，不提供置信区间或吞吐结论。测试保留原未资格化calibration与16KB resident envelope；这些RSS明显不能证明完整CellOwner准入，应继续测量真实应用并重新定义/资格化资源合同，不能静默放宽旧门。

原just fix为9.195237秒退出0，just fmt/check为0.129232/0.101214秒且退出0；最后差异仅参数注释和等价格式，范围外源改动0，没有格式后行为重跑。两次H文本读取因66,823B stderr超过65,536B上限而被拒绝，后按固定version分两段读回并核SHA `563e662bda8aa0f59feb50882c1dcb583dc334eb773d911c5b9601e9cac80b47`；这是证据收集失败，不是native测试失败。C4没有默认host部署、真实校准、EVAL或RSI声明。

### 8.17 授权服务、独立审批与异步 continuation 的新源码缺口

对#8228固定源重新核对发现，原signer/approver/revocation-signer CLI真实存在，且由production-authority feature显式启用，但普通supervisor main没有运行Neuron microbatch Unix issuer。signer验证grant形状后签名，不承担任务策略或独立人类批准。C3 V1 wire返回grant与裸撤销head，**没有携带或强制independent SignedFinalUseApproval和有时效的signed revocation feed**；强clock/frontier与issuer keyring不能被描述成独立三角色已部署。源码入口：[supervisor main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/622e9da65069b907aafc041970cf836812d4151a/codex-rs/hepta-supervisor/src/main.rs)、[原授权owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/622e9da65069b907aafc041970cf836812d4151a/codex-rs/hepta-contracts/src/final_use.rs)。

已有Bao host确实组合独立approval和signed feed verifier。approval覆盖完整grant signing bytes摘要、issuer/approver/epoch与key window；feed检查issued_at≤now<expires_at及最长300秒，原authority负责head单调。但它是host层组合，普通daemon的该三角色caller仍未找到。C5正在同一个原FinalUseAuthority内实现显式controlled profile：旧claim/raw head入口拒绝降级、同锁检查当前head及feed/grant窗口、保留原CAS→nonce append→再读时钟、四个effect-entry复用重验、local store/external frontier固定profile；不用第二nonce ledger。只在消费端真实成立后，再接预签且独立批准的bounded delivery服务。当前是正在写源码的候选，尚无C5新增行为通过或生产部署。[原独立控制实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/622e9da65069b907aafc041970cf836812d4151a/codex-rs/hepta-contracts/src/final_use_control.rs)、[Bao组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/622e9da65069b907aafc041970cf836812d4151a/codex-rs/hepta-bao-adapter/src/final_use_host.rs)。

普通数据流还需要两个明确暂停点：canonical在真实Objective/NDU产出后保留原前缀；原Neuron owner在完整preflight后生成私有、不可复制的待计算凭据。公开model_request只是构造请求，不能代替owner准入。await后必须在同owner incarnation重验当前checkpoint/input/witness/完整request，且原owner活状态限制同一attempt不能重复派发；NonClone本身不能阻止两个begin。等待授权、线程排队、模型执行都占原总窗口，不能在resume重新计时。原canonical budget此前只有正数/总和校验，新真实clock门是要单独验证的行为改变。

现worker durable日志记录plan/execution digest和计量，但没有完整drive/prediction/runtime tuple。活进程可以保留原唯一执行的handle和实际返回值，超时后仅按原ID收尾；冷进程若只剩摘要不能重建数值，也不能再跑一次称只读恢复。新continuation必须保留已执行成本和终端/UNKNOWN，原线程持有permit直到真正结束。资源不足时神经Abstained仍按现有canonical产生UnexpectedDecision，不为了happy path改为Continue；C4真实RSS也不允许静默抬原16KB fixture预算。这些新接线在独立目录实施，正在运行的49包冻结源没有被改动。

### 8.18 C5-A 已验证的范围，和仍欠缺的普通调用链

[草稿 #8238](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8238) 以 #8228 的实际 owner 为基础；最终 head `2c0aac935ecff41212e3bd6f6359c24e5abb388b`，24 个文件、1,572,154B 逐字回读。请求必需同时携带发行方 grant、独立批准和有时效的签名撤销 feed；固定角色与密钥来自 owner。签名 feed 进入原 owner 的同一锁，合法新 head 即使否决本次 grant 也持久保留；不发 token、不记 nonce。相反，nonce 已持久化而授权随后过期时保留已消费状态。进程重开、外部 frontier、本地 journal 与四处 effect entry 都有明确检查。它证明的是**进入副作用边界时**的有效性，不是计算完成时的新授权。役内是否由三个独立的人或安全域实际持钥仍是外部事实。

第一次编译因仓库根 docs/modules/MODULES.json 漏入材料而失败，第二次因旧测试 fixture 对新增枚举不穷尽而失败；两次均零行为，无 JUnit。v3 的原 just test 为 43/43（24 新、19 原，372 过滤，零重试），14.78784 秒；后续 Clippy 去掉了 clone，遂使测试不能再证明双 handle 同享一次消费。最终将用例改成两个有可观察用途的 handle，独立 1/1 后 fix/format 保留该源码；这是**不同版本的 43 项与后续 1 项**，并非最终文件集一次 44/44。没有生产种子，没有默认部署；C5-B 固定来源、受保护对端的一次性递送仍在开发。

另一条 continuation 候选在原 neuron owner 预留一次尝试，并把实际 Objective/NDU 前缀及其原端口带到恢复点；原 owner 通过自己的 P 读回，不接受外部自报 receipt。其独立门先因同一根目录输入不全、再因新增测试的宏导入冲突两次失败，均零行为。修正后 **45/45（6 新、39 原）**。其后原 Clippy 有跨源码树缓存歧义，原 formatter 发现稀疏 fixture 缺输入，均保留后继续处理。当前不是已发表的普通 Agentd 配置：DTO 类型本身不能证明来源，等待期间的 CURRENT/撤回必须由同一存活登记 owner 再验；冷丢失完整结果不得重新派发冒充读回。

## 九、本轮实际研究与证明

### 9.1 从个体稳定到回路、切换稳定

[PR #8196](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8196) 的 Fraction 检查器验证非负增益矩阵 A、正向量 v、κ<1 满足 Av≤κv。在各组件增益成立、同一非空完备不变域、固定输入/参数/拓扑/版本下，整体在加权最大范数收缩。统一算子扰动 ε 给固定点偏移界 ε/(1−κ)。检查器不自动证明实际神经内核的增益。

反例显示两个自增益均为 1/2 的 cell，交叉反馈后整体可为 5/4；普通最大行和不合格的非正规矩阵也可在加权范数得到 3/4 证书。10 条公平/有界陈旧的有限异步轨迹在 128 事件后接近固定点，但都不满足同步逐事件速率；它们不是一般异步收敛证明。6 项本地及 Colab 检查通过。

进一步的 A1=[[1/2,2],[0,1/2]]、A2=[[1/2,0],[2,1/2]] 各有 κ=3/4 但使用不同范数；交替两步对全一向量至少扩大 5/4，从非负性可归纳发散。每个版本分别稳定不能保证学习/切换过程稳定。

在统一范数、不变域和 κ_t≤κ<1 下，移动固定点 p_t 的误差满足 e_(t+1)≤κ_t e_t+d_t。若 d_t≤d，极限上界 d/(1−κ)；若每步统一算子变动 ε，则可得 ε/(1−κ)^2。标量例可达到该跟踪界，但绝对状态可无界。每步 κ_t<1 却没有统一余量的另一例，误差趋向 1/2 而非 0。变范数还需转换因子、乘积衰减与一致范数等价；某例八步驻留时间不是通用八 tick 规则。

新增六项 switching 检查本地与 Colab 通过，精确 JSON 逐字一致；云端测试约 0.13103s、诊断约 0.06700s。原件 SHA256 `df9496b3bdd3ea61d6b44a1e1d97c52a80ec1842d8625246b51ba3c31cbc8a46`。[固定研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d8d5a486f7953472b2e6e2e785022ade8b0b4f44/qualification/cell_circuit_stability_20261208)、[证明图](https://chatgpt.com/library?file_id=libfile_fde3_f-c431347a292c81919ebce833f281dd86_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。图是精确线性诊断，不是神经任务成绩。

hard top-k 在 tie 面有不连续：输入只相差 ε，保留获胜坐标的输出可相差 1+ε；Q24 格点增益可到 2^24+1。局部 Jacobian 小不能提供跨切换面的全局界。真实 GRU 权重的增益抽取已完成一轮，详见 9.4；该结果仍不替代实际 router、状态迁移和完整回路的证明。

### 9.2 F/L/R 短程 proxy

固定原始数值源、原三 seed 41/67/101、共同零权重 parent，比较 uniform、R16、R64、R16x4。R64/R16x4 都做 512 个 proxy 更新，但验证次数不同，不能称完整成本相等。所有候选和选择先冻结再打开历史 D；D 已被使用，属于诊断复用，不是新确认集或独立 custody。

| seed | R16 赢家在 64 步 proxy 的 regret | R16 D | R64 D | R16x4 D |
|---|---:|---:|---:|---:|
| 41 | 1.5625 个百分点 | 0.95703125 | 0.95703125 | 0.94531250 |
| 67 | 0.78125 个百分点 | 0.96093750 | 0.96093750 | 0.96093750 |
| 101 | 4.6875 个百分点 | 0.96484375 | 0.97656250 | 0.96484375 |

前两次是严格排序反转；第三次是短程平分后 tie-break 不同。R16x4 只修掉一个 seed 的分歧。原算法按 softmax 抽样，不是 argmax，所以头名变了未必改变最终 checkpoint。R64−R16 平均 +0.390625 个百分点，R64−R16x4 +0.78125；单一合成生成器、三个复用 seed、零真实新任务族，不能逆转原多代负结果或宣称 RSI。

本轮 Colab 实际 5 项 horizon 检查通过；horizon 主体 wall 0.44092s，含 wrapper/import/tests/两个研究共 1.29246s，不含资源分配/回收。共 3,456 proxy updates、2,304 candidate updates、144 A-eval、48 B-eval（36 candidate+12 baseline）、12 D-eval。父进程 CPU 不包括子进程 CPU，能耗和账单未测。[已发布方法及原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d8d5a486f7953472b2e6e2e785022ade8b0b4f44/qualification/cell_rsi_horizon_20261208)。

### 9.3 独立头与条件 bank 的真实配对执行

固定 ba31 的真实 Python/NumPy LocalHead/LocalObjective/SemanticComponent.propose 和原依赖。三 seed×dense/rank-1/rank-2 共九 case，七个合成任务、四维输入、两输出。756 个配对事件、1,512 次真实 propose 中，每一步参数、预测、loss、bundle digest 均逐位一致，非活动块不变。它检验布局等价，未训练七个真实职责；底座为明确的数值 identity encoder。16 点 panel 也用于训练，不是 held-out。

独立 NumPy AdamW 参照在三种日程×三 seed 的 1,890 个配对事件同样一致，条件是逐块 moment、local step、衰减匹配。该参照不是 Hepta 生产 AdamW。三个破坏等价的规则给不同方向结果：global bias clock 相对 MSE −40.87%至−19.00%；inactive global decay +6.69%至+10.82%；dense-zero 全局优化 −47.06%至−30.93%。负对照不是必须更差，改善也不能归因于布局。

解析对照中，加法 `[feature, task_one_hot]` MSE=4，填充到35名义参数仍为4；正确交互bank同35参数解析误差0，数值约1.70e−31。另200次无关更新的全局衰减，把旧任务斜率3降至2.010154841、MSE升至0.979793438，而公平仅更新活动块保持3及零误差。弱基线、不同优化规则会制造所谓分化优势。

13 项检查在本地和 Colab 均通过，NumPy固定2.3.5；分化主体约7.613s，含安装/检查/另项switching的整个云任务约16.78607s，不含资源申请和传输。合法七类 owner（三semantic、四deterministic）验证真实提交/状态/输出；同一OS进程内重开SQLite连接的重放不多调provider，不称为新进程模型采用。

结果JSON为167,092B、SHA256 `2fea660d7cef438edb44a862c17f14a6c2942f1c08e956b8cf532108792d4520`；完整云原件7,622,313B、SHA256 `4ce3d056a1254a67890df30ead059f6566e744269972ce8dca2b7d642a359a25`。已发布 [draft PR #8199](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8199)，原七个提交的32个声明文件blob全部回读吻合，另附完整manifest；后续只补下述发布门禁修正。重建环境后的只读复核核对81对完整NPY轨迹、2,664个状态快照、1,512训练收据、45个重算MSE及owner回执，没有重训或增加科学样本。全原件及递归成员的模式扫描覆盖590路径、333独立内容，声明凭证模式0匹配；这不是排除一切潜在秘密的形式证明。


后续主线程发现：完整Colab原件大于仓库默认512,000B blob限额，最初遗漏精确路径allowlist。原件仍为完整7,622,313B单一档案，新增一个对应精确路径，不放宽默认阈值或扩为目录豁免。使用未修改的原check_blob_size.py和全部SHA/Git blob匹配的独立fixture，修正前仅该档案触发失败，修正后通过；真实scoped just fmt返回0、18个输入未变。新增五个文件逐字回读验证，当前head为 **b005f6a7e22727a13fc0014f22b3d0341760aff6**。没有新模型调用或科学样本。[门禁证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b005f6a7e22727a13fc0014f22b3d0341760aff6/qualification/cell_differentiation_identifiability_20261208)。

### 9.4 从真实权重抽取增益：收缩、记忆与浮点边界

这项新增研究实际执行 `bd2442cc...` 的原 `scripts/hepta_pred1/models.py`，其 SHA256 为 `d39e2b2aac855d256c2f0071932b89ce43df4b5a73054a7d9290dfb42ebb41f7`。预冻结 PLAN 为 `1712822b0d90b9489aa4a22368dff67b81bf7cf00993fd19347d1e17eb8b2c31`，完整执行源清单在第一个模型构造前核验。结果已进入 [#8196 的实际内核目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fe3e8f3dab744aec9e9a2f7f6b45a93708cc1c79/qualification/cell_actual_kernel_gain_20261208)。

原实现用 row-vector `h @ U`。固定共同输入时，GRU 在 D=[−1,1]^H 内的更新是 `(1−z)h+z*tanh(xWn+(r*h)Un+bn)`，因此 D 是不变域。在 z/r 的六组权重与偏置全零、两门精确等于 1/2 的特例，非负增益矩阵为 **A=I/2+|Un|ᵀ/4**。用 `Fraction.from_float` 将已存浮点系数解释成精确有理数后，可以检验 Av≤κv。证明针对这些系数定义的实数映射，不宣称舍入浮点函数处处具有同一 Lipschitz 常数。

| 预声明案例 | 证明或资格结论 | 实际原内核运行 |
|---|---|---|
| 一维 GRU，Un=1 | κ=3/4 的收缩证书 | ±1 各64步后约±9.5240e−9 |
| 二维 GRU，Un=[[0,4],[0,0]] | A=[[1/2,0],[1,1/2]]；普通最大行和3/2，v=(1,4)却有κ=3/4证书 | 两条轨迹64步后相应坐标约±5.4210e−20、±6.8999e−18 |
| 一维 GRU，Un=4 | F(h)=h/2+tanh(2h)/2；零点导数3/2，另有±a稳定点，a∈(3/4,1) | 从±0.1、0各128步后约±0.9575040241、0；有界但不全局收缩 |
| diagonal，decay=0与50 | 理想有限 sigmoid<1，实际 binary64 可舍入为1 | α=.5时32步状态差约2.3283e−10；α=1时不同状态保持差1 |
| 未修改的二维 GRU 初始化 | 通用保守界包含I，未取得κ<1，标为INCONCLUSIVE | 未为此调参或追加轨迹；不能解释为不稳定 |

六项检查执行一次且全部通过；五案例 campaign 执行一次，尝试、正常返回、验证通过的状态更新各 **768 次**，构造六个模型，训练步数为0。测试另有三次 observe 调用、四行输入，由源码调用计数单列，不加成独立任务。66份原始参数数组共1,024字节、每步轨迹、输入/source、原stdout/stderr和计时都在 `evidence.tar.gz`；SHA256 `714a0c85e06b7cd2de50b3196ba2e708021aeaa0f3544954987cb38bd123bad8`。16个已发表源/数据blob及manifest已回读核验。

该微型诊断在本地Python3.12.16/NumPy2.3.5运行，测试和campaign子进程wall分别0.266763s、0.186150s；嵌套计时不能相加，CPU线程总时间可大于wall。没有调用decoder、训练checkpoint或测真实任务，也没有RSI/采用收益样本。真实`just fmt`完成且审阅字节不变；该recipe不选择qualification Python，因此不冒充Ruff或全仓门禁。记录器保留正常异常前缀与分开的调用计数，但未故障注入证明进程骤停或磁盘写失败下的原子性。

这将选型问题具体化：MEM可能需要积分或多稳态保持，CTRL局部反馈可能需要收缩，二者不能共享一个“所有内核必须κ<1”的验收。diagonal α=1也不能直接当免费长期记忆：在原公式中输入通道系数1−α同时为0，此参数下无法吸收新输入。稳定、保持与可写入是三项不同指标。

真实内核五案例的可视化仅重画已归档轨迹，不增加训练或observe调用：[PNG图](https://chatgpt.com/library?file_id=libfile_fde3_f-3c8d8e50d8a88191a7ac72272a2adc67_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)、[可缩放SVG](https://chatgpt.com/library?file_id=libfile_fde3_f-8623959ec0008191a4631b8bb0ba0106_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。


### 9.5 参数eligibility、精确RTRL与局部近似

对#8202固定源码的diagonal SSM、GRU和CfC，完成一次 **Colab CPU的11-case campaign**。首次构造任何模型前冻结PLAN SHA256 `c706e6158a728198e4aa46c714d1fd4ba096b0bd02c49a6f0b76ca63b20ede4d`和15文件清单；没有依赖下载、重选seed、改阈值或优化器更新。11项尝试均正常完成且通过预先声明的门。原结果JSON SHA256 `c71244a91a2ab3e86539278d80c24dbb0373618227b574b20a37bdca4bbec21d`；已发布[PR #8211](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8211)，固定head `feccc43536ffe5e78a7faf88cf70d3caa6c9c286`。根独立核对15个源输入、69个artifact、117个参数数组及全部差分阈值，重算解析反例的Gram/SVD；未将这些研究算子加入生产registry。

固定参数θ、固定外部输入/action、E₀=0时，状态Jacobian Jₜ与对参数的即时偏导Bₜ给出精确递推 **Eₜ=JₜEₜ₋₁+Bₜ**，终端encoder梯度为E_Tᵀλ；head直接参数梯度另算。独立解析full sensitivity与原源码BPTT最大绝对差 **2.220446049250313e−16**。每个encoder/head坐标均做三个预定步长的中心差分，全部网格逐坐标通过；共696坐标、2,088个导数估计，最大绝对差 **3.9075125357612706e−9**，没有挑最好的差分网格。

| 原内核/对照 | 只把时间传递J改为diag(J)，仍保留完整即时B与真实终端λ |
|---|---|
| diagonal SSM，两seed | 与精确梯度相符；可按参数所属状态压缩为精确迹 |
| 普通GRU，两seed | encoder梯度相对L2误差约0.29048、0.27955 |
| 普通CfC，两seed | 相对误差约0.13731、0.54134 |
| diagonal recurrent GRU正控 | 与精确梯度相符 |
| 两步跨状态GRU解析反例 | 一个bn梯度真实−0.25，局部近似为0 |
| 同一GRU仅一步正控 | 无跨步信用传递丢失，近似相符 |

这里的局部近似仍存H×P迹，不是省内存e-prop。dense RTRL状态O(HP)，稠密每步通常O(H²P)；P≈H²的GRU为O(H³)状态、O(H⁴)计算。只有相应结构的diagonal内核，才可把每个参数的支持压缩到一个状态维度。BPTT与在线前向迹有不同的状态/时间代价，在线并不免费。

两个同参数、输入、eligibility但标签不同的解析diagonal case产生正交encoder梯度，Gram=(9/16)I。允许任意共同更新方向、允许两个正负标量，最佳rank-one仍有 **1/√2≈0.70710678** 相对Frobenius残差。这反驳的是固定label-independent eligibility/固定方向配全局标量精确表示两个目标梯度，不反驳随机扰动、期望估计、标签依赖向量教学信号或所有奖励学习。Hepta V3已有逐坐标eligibility/modulator/rate Vec；现有activity eligibility不自动等于参数Jacobian，应明确导数语义、参数布局、checkpoint及版本绑定。

实际 **4,198 forward、18,456 _step、4,209 _head、11 loss_and_grads、0 optimizer steps**。4,176 forward属于差分，另11来自原BPTT、11来自独立baseline；RTRL直接调用_step，未重复记作forward。主体wall 2.305577341s、子进程CPU约2.475665s、bootstrap wall 2.530907130s；NumPy2.4.6/Python3.13.18。实际sigmoid没有hard clip；预登记数值包络内所有调用无饱和，sigmoid/tanh/logit span最小余量约16.108、6.358、18.583。有限域数值验证不代表全浮点域可微。

原始数组的[导数信用图PNG](https://chatgpt.com/library?file_id=libfile_fde3_f-96d31457edf08191a69f345e18ef1739_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)、[可缩放SVG](https://chatgpt.com/library?file_id=libfile_fde3_f-08edea7ab1ec8191a06ef290eef5e4fc_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)只重绘已存在NPZ，没有再次运行模型或改变统计口径。

### 9.6 固定参数迹的快照、延迟教学和行身份

[PR #8217](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8217)，head `21cc4a4bfd69f7f761ebfad69e4a3a4f4d5fedb2`，在原#8202模型、#8211两例已归档输入与oracle上新增版本化diagonal derivative trace。h/e一起绑定完整参数与source/layout、stream/row IDs、连续ordinal、输入prefix；pending ticket冻结终点h/e/action与标签正文承诺。活动状态推进到第7步仍只能对原第5步终点教学，不能把当前隐状态偷换成当时状态。[实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/21cc4a4bfd69f7f761ebfad69e4a3a4f4d5fedb2/qualification/cell_diag_derivative_lifecycle_20261208/RESULTS.zh-CN.md)。

唯一一次Colab campaign两例通过。每例从第2步快照在新Python进程继续到第5步，三个后缀状态逐字节相同；pending落盘后的重载发生在同一子进程的新对象中，不冒称第二次进程重启。即时/延迟proposal逐字节相同。92个全参数坐标对旧BPTT最大误差1.1102230246251565e−16，对全部三档旧FD最大误差3.24573001808659e−9；17个前置拒绝及3个pending检查均不增加原数值调用。

本轮真实源码调用为4次构造、20次_step、4次_head与4次loss；0新forward/BPTT/fit，0optimizer步、0新科学任务。科学墙钟0.778605546秒、bootstrap0.976346286秒；99,182B完整归档SHA256 `4674e9f50b4749bb2aff8f2c5e8292ff4049b7f7920ac231adc828b9016e23a1`。根另外只读核验45个输出摘要、2组proposal、6个跨进程后缀状态及冻结ticket，未重跑模型。

压缩e本例192B、h48B，对照dense encoder sensitivity576B只是数学数组大小，不是完整API性能结论。每步重新哈希源文件及全参数、pending副本和日志也有成本。snapshot hash只固定字节，不提供外部custody、新鲜性或反回滚；旧pending快照仍可再次产生同一proposal。该研究adapter尚未接真实owner的durable stream/Outcome授权与全局去重。

### 9.7 参数改变后必须明确学习目标

已推导一个真实diag递推的解析反例。取α=1/2、x₁=x₂=1、w旧=ln3/2、b=0、h₀=0，则h₁=1/4，E_w=3/8。将w改为0并保留旧h后，第二步h₂=1/8。继续旧E得到11/16；把旧h视为固定外部初态的正确条件导数是1/2；用新w从零完整重放得到h₂=0、E_w=3/4。这是三个不同数学对象。

后续接口因此区分完整历史replay、保留旧状态且显式stop-gradient、以及逐字节确认encoder未变时的readout-only rebind。后者可以保留精确旧E；仅凭本次encoder gradient为0还不够，旧Adam动量也可能修改encoder。若对真实更新算子本身求元梯度，还需对optimizer/旧轨迹求导，不能把上述局部新参数导数当该元梯度。方案已在唯一Colab CPU campaign真实完成，发布为[草稿#8221](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8221)，最终head `94cdb50b7589d1c850d8f3052c226227ea32d53c`。三个案例是解析encoder切换、真实readout-only fit、真实全参数fit；原参数/矩数组与每次更新后数组全部保存。真实readout-only更新的encoder字节未变，保留h/E与完整重放逐位相同；全参数更新后readout-only路径明确拒绝。完整replay对原BPTT最大误差1.3878e−17；replay/detached各自正确目标的10个全参数、3档有限差分全部通过，最大差分误差3.9064e−9。错误沿用旧E相对full BPTT的最大误差，解析例0.1568707351、真实全fit例0.00142595079；这是具体反例，不把误差恒等式扩大到不同状态路径。

实际预算严格匹配：3案例、2次真实fit、360次FD正负目标求值、6次Model构造、195次initial_state、564次_step、375次_head/原loss、185次forward、5次loss_and_grads。9项错误身份/历史/模式/pending边界拒绝都发生在新增源调用前。科学wrapper0.705268秒、bootstrap0.8749秒，独立N=0；控制器确认21:40:32.588769 UTC释放。原件95855B、100成员，SHA `97471bd6668744b20047de2fdcd3cdbdb5d0439a9fd2cf837f31dc3e1493134f`。根另独立核准15源/79输出文件、全部180对FD记录，并按闭式teacher核对三个encoder的stale−detached偏差恒等式，最大误差2.78e−17，0新增Model调用。[方法、真实结果及独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/94cdb50b7589d1c850d8f3052c226227ea32d53c/qualification/cell_diag_parameter_boundary_20261208)。

这里仍只验证单次cutover与已记录固定输入，不含链式边界、多版本生产owner、反回滚或策略改变后的反事实环境轨迹。梯度proposal的优化器消费现已实际推进到下节#8227；研究候选不等于生产参数owner。

### 9.8 梯度消费必须绑定完整优化器状态

[草稿#8227](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8227)，固定head `1aea7317af7a4ce6b69422fabc5758b6e18f5a23`，base#8223，28/28发布文件逐远端字节/Git SHA回读。生产Model仅将原fit尾部机械提取为共享_apply_gradients，原fit依旧调用同一尾部；原模型 `bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b`保留为独立oracle，候选源码 `b7cad5906b9ef808c300b5477bdddacc56730e898226722f41384aa467deb57e`。[固定计划、源码与全部原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1aea7317af7a4ce6b69422fabc5758b6e18f5a23/qualification/cell_diag_optimizer_transition_20261208)。

导数依赖参数和目标，普通Adam下一状态还依赖m、v、step。因此新研究consumer额外绑定全部p/m/v/steps、参数顺序、实际源码、target/ticket/proposal、lr/clip和输出checkpoint。它只在深拷贝上执行原共享尾部，创建全新候选路径，父对象不变；原fit接受域不变。新consumer自己的显式域是有限float64、v≥0、非bool的Python int steps且在signed-i64内、最多4096参数和正有限float控制量；这不是任意浮点输入的稳定性证明。

首次任何Model构造前冻结PLAN SHA256 `2e3b00fa6b5de6d951eee08fbe3932b7f2c0dca375091114177927dc232d8226`、17源清单，唯一Colab CPU运行 **3/3案例通过**。普通非零矩案例中，原fit与机械提取后的fit全p/m/v/steps逐位相同；trace消费候选对原fit最大误差0，实际梯度范数0.9244864003083288、cap0.25，确实发生裁剪。原/重构两个零信号控制均完整保留参数、矩和step。

迟到反馈案例先保留旧pending，真实执行一次原fit改变参数，再拒绝旧proposal作为当前梯度；按已记录完整历史在新参数下重放，候选对原当前目标fit的全状态最大误差0。旧/新梯度最大差0.00996191783655942。另一个明确声明的stale算法在独立副本更新，事后目标loss为0.41553437441527125，重放为0.41550203798865937；计划没有规定两者排序，不能把这个单例扩成“stale总会有害”或真实任务收益。

矩状态反例保持参数和steps相同，令by[0]旧m分别+0.25和−0.25、旧v=0.125，真实同一梯度为−0.3329556022478289。下一参数增量分别为 **−0.0003828033950765701** 与 **+0.0005157753127845604**，确实异号。导数identity完全相同而transition identity不同，独立标量Adam表达式与实际输出完全一致。这直接说明不能拿梯度身份代替更新身份，不需要新造优化器来证明它。

14种错误目标/ticket/proposal/重复使用/状态类型/矩/旧参数拒绝均符合预定错误码，所观测父对象不变，新增source调用0。6次fit（原4、候选2）与7次共享尾部调用合计 **9次物理optimizer step**，计算方式是原inline3+共享尾部6，不能再把候选fit内的尾部重复相加。构造共11次（含冷读4），4次实际save与第二个Python进程中的4次load；冷进程0forward/fit。0有限差分、0外部encoder、0新增独立任务。

科学wrapper0.785214071秒、含启动1.129295475秒，实际Python3.13.18/NumPy2.4.6 CPU；全wrapper子进程CPU user/system 0.938103/0.088363秒、peak40,728KiB。科学主体与冷子进程的分别计量范围另存，不把嵌套wall相加。完整归档106,137B、133成员，SHA256 `3ab4028fada7174ac9865a8a468a17cdbc699f61cf43ecc69afc14063b63ae42`；runtime于22:52:44.637382 UTC确认释放。真实原just fmt/check首末均通过，模型原字节不变，无格式后行为测试。

根又独立读取17源、110输出及133归档成员，机械AST核原fit尾部及其余源码不变，逐坐标重新计算7个helper观测和4个原inline观测（含各自zero），scalar最大误差2.168404344971009e−19、原inline为0；核4候选完整checkpoint/transition记录与冷读身份、9次物理step计数。此复核仅读取原数组/JSON/AST并算标量，0Model import/forward/fit，14拒绝核原记录而不冒称重执行。研究consumer仍没有跨进程exactly-once、crash-atomic多文件提交、独立custody、安装、生产EVAL或RSI资格。

### 9.9 真实未来目标：解析Bayes结构与首次延迟学习运行

任务固定为二状态HMM：状态切换q=1/8、观测翻转η=1/4、独立episode以平稳Bernoulli(1/2)开始，看到Y1…Y8后预测尚未观察的Z9，不生成Y9。输入为2Y−1，h/E每episode清零，只有θ/m/v/steps延续；原3维diag_ssm共有32参数，lr=.003、clip=5。两个初始化、各32个训练episode、三arm共192次更新：原BPTT当前θ完整重放、trace当前θ重放并消费同一optimizer、明确的旧θ梯度/current optimizer异步算法。前两臂的等价是机械门，预期不会凭表示方式产生收益。

根先用Fraction枚举全部256个长度8历史，未导入Model或使用数据RNG。精确未来分类Bayes error为4930985/16777216≈.2939096093，最后观测参照为5/16=.3125；理论改善仅1.859个百分点。Bayes NLL约.5787123363，memoryless约.6210863746，差.0423740383 nats。理想配对差在64个独立样本下的均值标准差约.0359583，在512样本下约.0127132。因此**在首个Model/RNG执行之前**，把原草案64评估episode改成每重复512，固定全部种子，未搜索q/η/T/lr或模型结果。实际learner差值方差仍要按其原件计算。

该任务还给出可解释的干细胞结构。令ℓ为隐状态后验log-odds，f_q(ℓ)=log[(q+(1−q)e^ℓ)/((1−q)+qe^ℓ)]，则ℓ_t=f_q(ℓ_(t−1))+(2Y_t−1)log[(1−η)/η]，未来概率为sigmoid(f_q(ℓ_8))。对于当前q，0≤f′≤3/4；同输入的初始log-odds扰动对t步后未来概率影响至多(3/4)^(t+1)|Δℓ0|/4。这证明该已知HMM存在一维有界、可过滤的充分统计；**不证明通用Hepta diag-SSM等于该filter，也不证明七种角色不可减少**。参数改变后旧belief不自动等于新模型对旧历史的后验，仍需区分重放与条件状态目标。

冻结前已修正三个真实信息边界：预测时不保存二元未来标签body/hash（其hash会泄漏答案）；release后绑定完整canonical ReleasedLabel，修改value/tick会拒绝；forecast commit重算真实history字节而不相信可被替换的只读数组标记。全部五个predictor的当期预测先落档，再释放四tick前标签；评估也先封存所有logits后评分。它仍是同一进程实验协议，不是对恶意learner建立的独立custody。旧梯度年龄按更新数为0/1/2/3各一次、4共28次，每重复固定。

唯一Colab CPU request为 `hepta-hmm-delayed-forecast-043f-20261208-colab-v1`，PLAN SHA256 `f6bb29bfd4464c6f7de21d671b349d99d37d1e0f71cf71f2e6aa54d7880406cb`，源清单SHA256 `71099cda2480ec1923edc23a14c4faee8dfe57959d68745ec53e1f237d668b58`。该首次运行**失败，未重跑**。已取回的原bootstrap日志报告两次重复都完成且各自通过训练/预测/等价检查，192物理step已发生，冷进程load返回成功；总验收在experiment.py第318行的source_exceptions列表断言失败。按实际代码顺序，primary source attempted/returned/count循环在此之前，之后aux预算/拒绝总门还未执行；`source_calls_total`在结果中仍为null，不能预填所有总门通过。

实际child wall18.694074秒，user/system CPU9.594625/.908604秒，原RSS55784KiB；含打包wrapper19.882387秒，均为本次真实成本。原件声明1,522,816B、SHA256 `c930f2825896287ff34b561920dc518f16de48dc9361988dbc8e04a01318f155`；本检查点大包尚在只读取回诊断，第一次collect控制进程90秒超时，第二次返回COLAB_ADAPTER_OPERATION_FAILED，均不构成新模型运行。未取得具体异常与原数组前，不将该门失败说成算法失败，也不改成通过。学习收益、配对SE及任何优劣结论保持未判；即便原件验证后机制成立，它仍是一种合成任务族、两个初始化，不是独立生产EVAL或RSI证据。

### 9.10 延迟预测失败的保全与测量根因边界

[#8235](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8235) 已单独发表失败研究：39/39 精确 head 回读，全部在 qualification。1841B 原摘要成功回收，完整 1,522,816B tar 仍不可获取；历史缓存先出现 OSError，任务专属临时目录探针证实原系统 /tmp 在约 320KiB 即可能因用户配额失败；改用充足本地目录的原账号只读取件仍报 FileNotFound。原归档哈希说明远端当时实际打包了什么，但不能用哈希反演指标。旧资源释放未确认，不重提该旧 request、不认定当时异常就是记录器误判。

纯 stdlib 的独立诊断证明旧 sys.settrace 记账会把内部已处理异常错当失败，并把生成器暂停混作函数返回。使用 CPython 官方 [sys.monitoring](https://docs.python.org/3.13/library/sys.monitoring.html) 后分别登记 RETURN、UNWIND、YIELD、RESUME、RAISE、已处理与重抛。3.12.3 和 3.14.4 在生成器 close 上行为不同；3.12.3 将未观察到的终态保留为 UNKNOWN。正式 HeptaRuntime Colab 对预先钉住的 CPython 3.13.18 另行执行：8 个 stdlib fixture、10 个函数情形、41 个实际事件与冻结期望一致；901B 控制和 15,118B 原事件经正式 collect 取回核哈希，自有资源释放已确认。该成功没有模型、没有训练，**没有改判原 HMM FAIL**。小原件可回收已证，多分片真实传递及新模型方案仍另验。

### 9.11 LEARN：比“跳过一次拟合”更精确的收益与风险

[研究草稿 #8236](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8236) 精确 head `ef21f34e703f8c2d7a71da9489bc6051996c5ed1`，11 件共 42,202B 全部逐字回读。原固定两代 DSL 共 12 个实际候选，普通有限搜索重做同一候选集并用等价次序选择。历史适配由 45,435 降至 16,511 MAC，固定确认任务错误逐对等同；完整开发花 81,947,620 MAC，按同一分布要 2,834 个后继任务才摊平，实际 24 个后仍差 81,253,444。不能用训练算子节省替代整机耗时或证明 improver 自身进步。

额外推导：固定秩二共享子空间、独立中心高斯新行（相关坐标允许）、线性目标与独立同方差高斯噪声下，设 n 行共享拟合后训练均方误差 T，已拟合头未来总体含噪 MSE 为 R。对事先固定的绝对预算 C 和 cutoff t，有 **sup P(T≤t, R>C)=Fχ²(n−2)(nt/C)**；这是同时“采用且超预算”的概率，不是给已采用任务的条件保证。n=16 时老 t=0.2 对 C=0.5 的最坏联合概率为 4.46%，对 C=0.25 为 45.77%。65 位十进制 CDF、84 个固定网格、7 个独立积分检查，最大积分差约 1.22×10⁻¹⁵，零模型、零 RNG。已独立核验证明：固定数值设计、未知截距、非高斯输入、看过同批标签后选基、改成秩三或以上都不能直接套用。七个职责与预测基的七个维度没有对应关系。原理论基础参照 [Belkin、Hsu、Xu 的有限样本定理](https://arxiv.org/html/1903.07571v2)。

## 十、从等价证明到有价值的分化

固定特征、任务编号、每任务头 W_r，拼接bank B=[W1…WT]并按 S_r=e_r⊗I 选块，得到完全相同函数。若初始化、因子参数化、数据/RNG/损失、优化器状态/局部时钟/衰减及停止规则也匹配，更新映射可交换，因此训练轨迹也相同。低秩只要求AB相同还不够：A→2A、B→B/2保持函数，却一般改变因子SGD。

这不等于所有分化无用。值得检验的是共享可塑表征干扰、不同时间尺度、状态隔离、连接、有效容量和真实资源变化。只有存储布局变更时，公平条件bank应能复现；只拼one-hot的共享线性头不能冒充同一假设类。

对有限动作集，若所有动作的真实价值Q与估计统一误差≤ε，贪心选择的regret≤2ε。只在已选动作上MSE下降不提供这一反事实统一界；策略改变还会改变未来数据。需要完整独立执行、具有support的探索/适当离策略估计或真实配对回合，不能给未观察行动填标签。

还可从本轮收缩结果推导一个记忆选择约束。假设两段历史只改变初始状态，之后输入完全相同；参数固定，每步在同一范数下收缩系数至多κ<1，读出为固定L-Lipschitz函数。初始状态距离d₀的输出差至多Lκ^t d₀。如果两类记忆要在同一阈值两侧各保留至少m的鲁棒裕量，则必须有2m≤Lκ^t d₀。例如κ=3/4、d₀=2、L=1、m=.1时，第9步已不可能满足该裕量。这是给定假设下的直接数学推论，不是新增模型实验，也不是“所有RNN都会遗忘”的一般断言；不连续读出、增大读出增益、外部重写、更新参数或另存离散状态都改变假设。它说明为反馈控制选择统一收缩，与为MEM选择可长期稳健分离的状态，需要不同合同。

下一步按证据依赖并行推进：真实encoder/原生来源链、owner动态组合、独立EVAL与可区分任务可同时做；随后MEM保持/撤回、PRED多步行动效用、VERIFY选择后校准、CTRL/ACT终局效率；再选择真实参数共享组与结构变化；最后比较同M0、新任务族、全费用的新旧improver。详细逐类baseline、停止条件、迁移和恢复要求见[完整下一阶段协议](https://chatgpt.com/library?file_id=libfile_fde3_f-bb933d5ef6e8819192d1ca464d836ea3_0c5cbe419dbc8191a3e79946102f6674&account_id=personal)。这不是两项每小时的续研安排。

## 十一、blocker 账本

| 问题 | 本轮准确状态 | 仍须满足 |
|---|---|---|
| 缺失固定Temporal依赖 | 已复现/修复/真实9测试并发布 #8195 | 下游集成与对应托管CI |
| CI漏跑cell路径及取消尾部 | #8195/#8216/#8223补漏检；#8221旧run主体取消而always汇总queued已核；两种取消补丁因门/时序反例未发表 | 精确head hosted结果；保留门的调度处理，不把排队当通过 |
| 可表示GoalError loss/gradient消减 | 真实旧失败、新8通过；后续12项保留 | full-workspace gate及下游集成，不等于校准/效用 |
| 时序训练目标损失/梯度与权重归一化失真 | 原 Model/CfC 反例、稳定等价修复，最终14/14并发布 #8202 | 下游更广集成与对应托管CI；不等于新任务收益 |
| 来源与完整1024D推理脱节风险 | #8195原生接口与12项检查；#8208真实encoder两次forward、完整1024D与独立冷进程四分数逐位复现 | 生产composer/descriptor、合法feature语义及真实任务采用 |
| 文档与源码实际调用漂移 | 四份已有文档修正 #8197 | 不自动取得产品资格 |
| 个体/回路/切换稳定混淆 | 条件证明、精确反例；真实原GRU/diagonal五案例与六检查已发表 #8196 | 实际训练权重、router、域、动态迁移及完整回路适用性 |
| 短proxy与真实训练时域失配 | 已发现具体排序反转 | 新任务族、完整预算的多代确认 |
| 私有头被误当必然分化收益 | 真实配对等价和优化器反例已执行并发表 #8199 | 真实状态/共享/学习信号/连接机制的因果收益 |
| 普通调用者阶段产物 | #8204阶段产物、#8216组合四crate验证、#8215原owner持久化/恢复接口均已发布 | 组合新bridge后的更广gate；并发Replay期限可靠性及生产host装配 |
| 默认普通学习闭环 | #8215完成owner prepare/commit、pending witness恢复/分段维护、一次性Ready；#8213具来源raw scalar | 生产descriptor/composer、合法动态预测双方、独立评价、完整feature receipt、冷后继与效用 |
| 冻结数据与评估回执完整性 | #8206绑定六个marginal集合；163项跨两次运行及18项下游通过；decision摘要另一个缺口已复现、后态未验证 | 联合roster/内容/custody、真实独立性及开放回执语义缺口 |
| 参数级信用分配 | #8211/#8217/#8221导数及状态边界；#8227真实共享optimizer consumer、完整m-v身份、3案例与9步原件 | 生产Outcome/参数owner/反回滚、真实未来目标收益及完整成本；研究consumer不是生产闭环 |
| 实际细胞计算与准入/授权装配 | #8220真实kernel；#8225原CURRENT/selector/withdrawal；#8228强信任client；#8232真实CPU观测5/5及17路径出版核验 | 同一组合源gate、真实issuer服务/host注册与资源资格；重构残差不代表forecast/calibration |
| 优化器极端但有限梯度丢失 | #8223三kernel15场景修复；#8227完整transition identity与原fit机械等价 | 真实任务有用学习与下游集成；未证明任意有限lr/clip安全 |
| 同一 owner 的独立审批与撤销时效 | #8238 C5-A 43 项门全过，后续双 handle 回归 1/1，三证据与持久化时序已核 | 固定来源的外部递送 C5-B、真实独立密钥管理、普通装配 |
| NDU 后异步模型与恢复 | 原 owner 唯一在途尝试、实际 prefix、原 readback 和原绝对时间窗候选 45/45 | C2 跨等待撤回复验、实际服务、独立编译与全部冷恢复边界；不能用 DTO 或重算顶替来源 |
| 延迟未来目标学习 | #8235 保留 192 个更新后的 FAIL；正式原版本 3.13.18 的新事件诊断及小件正式收集成功 | 旧异常限定名及原指标未取回；多片资格、新受控测量及跨任务收益待证 |
| 长期可塑性与保持 | 有局部实现、HOLD/NULL和负结果 | 持续任务/来源组独立、旧能力回归、塑性/秩诊断 |
| improver递归改进 | 尚未建立 | 同solver起点、新任务族下更好的后继生成且实际继承 |
| 全面超越全部现有范式 | 无支持，且不是可穷尽的有限验收范围 | 指定任务分布和预算，与强系统逐项比较 |

将无效假说反证、保留NULL、关闭伪优势解释是研究进展，但不能把仍开放的系统与科学条件改标为“所有blocker闭合”。


## 十二、交付、CI与时间

| 已发布交付 | 当前固定head | 范围 |
|---|---|---|
| [#8195](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8195) | bd2442cc15755eb5c79178181706693a638e3a9d | 依赖、CI、GoalError数值、完整特征来源 |
| [#8196](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8196) | fe3e8f3dab744aec9e9a2f7f6b45a93708cc1c79 | 固定/切换稳定、真实内核增益、horizon |
| [#8197](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8197) | 80e902427efc1b270278ca9dd6fc0ac95c519675 | 四份主干状态文档 |
| [#8199](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8199) | b005f6a7e22727a13fc0014f22b3d0341760aff6 | 分化等价、优化器负控、完整原件及blob门禁 |
| [#8202](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8202) | 60f4d38498221be8083edd5e7ab19b8c7fcc8de8 | PRED-1/CfC/semantic目标数值修复 |
| [#8204](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8204) | 99e6f229866c6291dd63bb34fa30d5ffb23a5ea5 | 普通ObjectiveStart真实阶段数据流 |
| [#8206](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8206) | 85808534ebf56850357d33a278fe2398cdd14af5 | 冻结/释放六个cohort ID集合 |
| [#8208](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8208) | d6536c7976af2e99c4bd4483892f4f8d64e7ae39 | 真实encoder、完整1024D及原生冷进程 |
| [#8211](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8211) | feccc43536ffe5e78a7faf88cf70d3caa6c9c286 | 原kernel精确导数、局部信用反例、完整Colab原件 |
| [#8213](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8213) | 113a07f8fa95b9136e0580c6a0ce69757071a65c | 具完整来源的研究GoalError标量与Q24界 |
| [#8215](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8215) | 3f3c9fa1280d7b4f85617678f495a3241a0a3ee1 | 原Neuron owner prepare/commit、Ready与恢复维护 |
| [#8216](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8216) | 3ade4c445f1994baae54ef4988320e32a5e3a98a | 三分支组合验证、真实失败与CI最低21负控 |
| [#8217](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8217) | 21cc4a4bfd69f7f761ebfad69e4a3a4f4d5fedb2 | 固定参数迹、联合状态、延迟教学与原始Colab记录 |
| [#8218](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8218) | e2bffa69fc647a39c0cfdbd3f87c5b3ed346a039 | 原artifact owner研究登记/选择/冷读/数据撤回拒绝 |
| [#8220](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8220) | c54a7787103a01af897c686005d5b313951b710d | 真实Q24重构kernel接原微批授权/持久终端，49crate装配审计 |
| [#8221](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8221) | 94cdb50b7589d1c850d8f3052c226227ea32d53c | 跨参数replay/detach/readout边界、两次真实Adam与独立复核 |
| [#8223](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8223) | eb22bd412a654c31e5037ce669291dec370dff1c | 梯度范数/裁剪数值修复、三kernel负控及原CI最低26 |
| [#8225](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8225) | e7fdcf9c930e6077222d5995abb316236be648ee | 原artifact owner接真实cell、前后当前性与撤回检查、12测试原件 |
| [#8227](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8227) | 1aea7317af7a4ce6b69422fabc5758b6e18f5a23 | 原共享optimizer尾部、完整transition identity、3案例9步及冷候选 |
| [#8228](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8228) | 622e9da65069b907aafc041970cf836812d4151a | microbatch外部FinalUse client、15测试与完整失败封存 |
| [#8232](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8232) | 94d6ea6f82241a0104d54d6ab2bb3d3e7eaa3ad6 | 实际CPU ELF/RSS/allocator窗口、5测试7次Q24及独立范围复核 |

均为draft，未合并或部署。14:19 America/New_York按当时#8195/#8196/#8197/#8199/#8202/#8204六个精确head查询，17个pull_request runs均queued/pending、conclusion为空。14:38又查询#8199新b005和#8206的8580，分别三项仍queued/pending；#8208在该检查点没有托管CI读数。最新又按#8211/#8213/#8215/#8216四个精确head查询12个pull_request runs，均queued/pending、conclusion为空；#8216两个architecture job已建立，ubuntu-24.04-arm、runner_id=0。另一个原有整合分支实际已有arm job成功及正在运行，不能据此断言整个平台不可用或仓库无runner。旧同分支run排队、新head pending也仍在原状态中；具体容量/排队根因未确认。本地通过不代替hosted通过。17:04 America/New_York又按#8220/#8221/#8223最新精确head读取9项run：#8220和#8223均queued，#8221均pending，conclusion全部null；未增加重跑或改变runner设置。

23:00:21 UTC进一步回查#8221：旧head `2c9a305427d51b3585254ba2f36cad083e251213` 的architecture run 48169111357与blocking run 48169111682主体均已取消/结束，只剩always required汇总queued（job 147846129198/147846130532，runner_id=0、steps为空）；当前94cd head对应workflow pending、0 jobs。旧工作流源blob与当前main一致。这与取消后always尾部继续、workflow并发组待整个run结束的机制吻合，但API未暴露服务端锁持有日志，机制解释须与直接观察分开。v8无相同尾部而仍排队，说明不能用一个原因解释全部CI。

近期#8216/#8220/#8221/#8223/#8225五精确head共16run仍有queued/pending；#8227在23:02的architecture/v8也queued、conclusion null。同仓其它Ubuntu/ARM job真实等候4小时或18小时后获runner并成功，不能称平台完全不可用、缺某runner标签；官方Actions operational同样不能证明本仓根因。

两行always→!cancelled候选已否定：GitHub把skipped required check视为可满足门的状态，取消当前head可能弱化原门。下移至计算job的四YAML方案保持原gate，却出现旧run下游晚进入group可能取消新run的时序反例，仍只保留审阅候选。按run_id/run_attempt隔离可避免这种抢占，但失去跨run裁剪、增加重复计算与队列成本，也没有发表为闭合。11项原gate脚本本地检查不能充当Hosted调度验证。当前工具无cancel/force-cancel mutation；没有实际取消、手动重跑、改权限、另造认证通道或放宽branch门。源码补丁也不会追溯清除旧定义run。[GitHub取消机制](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-cancellation)、[条件与skipped检查](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions)、[并发语义](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)。

### 12.1 组合源码 gate

[PR #8216](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8216)叠在#8204，最终head `3ade4c445f1994baae54ef4988320e32a5e3a98a`，tree `75d9f4a911799852b7fe84ce5f350e6cb4f703de`。执行前冻结commit `eff311c053e49480a69bd58cbfbc5a3299b5d599`逐字组合#8204阶段输入、#8206 cohort、#8202数值；45个导入路径及8个既有cohort preimage均核对，不包含seal草稿、#8215新owner桥或#8213研究adapter。最终58个差异文件逐Git blob回读一致。

Rog独立副本的完整codex-rs tree为`0fb60596bd4294c262b9c0ab18bebbb6725c2684`，260个scripts tree为`a1bb962c15cae305b5e992d44c9e55e6be657d1f`，最终提交仍为这两棵树。准备阶段相对路径错误和四个旧/缺失脚本均在测试前拒绝，固定blob补齐后才执行。

| 原生执行 | 实际结果 | Nextest测试本体 / wrapper 秒 |
|---|---|---|
| 原四crate完整lib | 581运行：573过、8失败、1 skipped；8个SUN_LEN路径错误 | 85.678 / 496.334453 |
| 短TMPDIR，仅Agentd的8例 | 8/8；包选择更窄，不能单独覆盖原Cargo feature unification | 4.548 / 43.539957 |
| 短TMPDIR，恢复原四crate的8例 | 7过1失败；原cell-learning链10秒Replay期限失败 | 41.179 / 165.261599 |
| 原四crate、同源码/期限，单例串行诊断 | 1/1；保留原失败，未证明并发负载可靠性 | 6.337 / 8.644758 |

原四crate为Agentd、intelligence-eval、intelligence、shadow-qualification，均实际通过`just test`、retries=0。根从原stderr逐名称核验：581个原唯一名称在原四包选择下均有保留的通过观察；总598次测试执行不是598个独立案例。**没有一次全量并行全通过。** v5的后续host pressure不能倒推v4因果，期限可靠性仍保留为限制。v2准备阶段发现唯一新增Nextest JUnit文件误入临时index，保全后移出源码身份；没有产品字节变更。

同一实际CI wrapper与精确scripts在干净fixture下，完整Python两模块21/21、wrapper0；仅Model模块10/10、底层命令0但wrapper1。CI最低数9→21，旧9的弱点仅是10≥9静态推论；31次执行对应21个唯一测试。wrapper分别0.984511768/0.851602890秒。fixture commit与真实GitHub提交分开报告。

真实just fix四crate退出0、wrapper248.121407秒；三处无关Clippy改动保全后精确恢复。最终just fmt退出0，含后续身份核验的wrapper6.281914秒；仅YAML差异，无语言格式器被选择，13个原Rust格式封存条目逐SHA验证。没有格式后行为重测。原blob checker对59个最终fixture路径通过，未增豁免。完整原生包169,991字节、58成员，SHA256 `456d4d0119824164a94bd4e51e8490a5efa78a50539feb579413bb40997ad3ad`，保留所有准备/行为失败、fix、fmt及日志。[完整原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3ade4c445f1994baae54ef4988320e32a5e3a98a/qualification/cell_audit_integration_20261208)。既有unit tests包含实际toy训练，未全面计量；没有新外部encoder、独立任务族或RSI结果。

第二轮组合已固定#8216、#8215、#8218、#8220、#8225、#8228、#8232及#8223/#8227的实际source。10,509个codex文件独立重建tree `5c376849449b492ed264e5fe6324c39d4acaa004`，261个scripts文件tree `901ed32bfabb3bf61f82d48c068085926f2c4ea8`；唯一重叠的Agentd lib.rs按真实共同base三路合并，0冲突。暂停的eval-seal及未采用CI并发候选明确排除。

49 包首次组合门现已完成，job `1a25810be18-e37d-1ea94`、PLAN SHA256 `14536036743540141b8323f9b42db39f4377b66daea040613204d59e73b9edf1`。完整 49 包、默认 features 和默认测试 target；实际编译/ELF list 499.437516 秒通过，CPU user 920.022756/system 146.337720 秒。随后原 just test 724.322385 秒，nextest 本体 721.129 秒：**4,070 执行、4,056 通过、13 失败、1 超时、另 31 skipped**。单线程零重试。独立封存原 147 个 ELF（9,111,229,608B），原 JUnit 848,659B、SHA256 `e53b2a244adc96ed63a75424c69f8f6730b54716832f1b46e747f366e0a47f27`。首次 wrapper 错查 CARGO_TARGET_DIR 里的 JUnit；真实 JUnit 位于 source/codex-rs/target/nextest/local，并按运行时窗、case 数及 stderr 匹配。有 63 个文件的无损证据包共 3,099,600B，SHA256 `910e835ce47db17a059aacd099bde4b5638065240df204133f61d33d675e54d8`。组合源码已生成可检出的 Git 父提交 `31932cc3398f709b028aef4127f94fdfb36a92ff`，根树 `7c25dea08dbc2f50b13817ddf58f753a9a28d5e9`，59 个源码/策略叠加与 9 个既有资格子树逐一弥合；这不是主干合并。

14 个未过项：三项 Agentd SQLite 778 写失败（不等同于已证明配额耗尽）；四项 worker-host 明确缺 CLI；另三项只观察到 mock 请求零次，缺 CLI 为相关推断；一项 matrixd 只报 Unavailable；两项 supervisor 明确 EDQUOT；一项 matrix-store 在原 60 秒预算到期。新准备的 13 项修复源只改测试临时目录选择，在全新 target 用精确源码构建 CLI，不冒充完整重验。单独的 SQLite stdlib 诊断对真实 13 个 migration 和原生同一条选择 SQL 验证：384 个 WAL/FULL 轻量事务中位 0.705ms；累计 9,984 个固定单字节片段、39 个分组全满时，原查询走 61,523 个 SQLite VM 指令；下一组只有一条时走 84 指令。原 10,000 次 Rust enqueue 的超时原因尚未由此唯一确定。

此前纯source-freeze控制job一度launch_unknown，原idempotency对账仍未知；随后用工具已有的retire_unobserved owner API获得真实future-execution fence，保留历史执行/成本UNKNOWN，再建立有明确关联的freeze-v2并取得succeeded0。未把目录缺失直接当从未运行，也没有触碰暂停实验或历史Kaggle/HCSN未知作业。实际compile/test只启动了上述一个job，不将多个限定测试相加冒充端到端成功。

### 12.2 计算资源与时间

研究优先使用HeptaRuntime Colab/Kaggle，原生Rust构建在Rog；最近信用分配campaign在Colab CPU一次完成，owned kernel/runtime释放已确认。真实encoder最初Kaggle提交仍UNKNOWN，原请求读取曾kernels.get 403，不能当原任务没运行。Colab v3在venv ensurepip失败，v4修正bootstrap后下载190.3MB CPU torch wheel触发正式profile文件大小限制；两次均证实encoder前失败、0新forward，原件和释放记录保留。

正式Colab runner将RLIMIT_FSIZE绑定32MiB/128MiB的max_artifact_bytes，无法容纳原wheel与模型资产。未修改guard或抬限制；转至授权Rog CPU，固定依赖及原资产完整验证后成功运行，详见8.9。慢Xet/HTTP、分块资产传输及准备原件均保留；live/cold推理与依赖、分配、传输分开计。已确认新forward为2；Kaggle原任务可能0…2，潜在总上界4，未知成本仍未知。

未创建两项每小时续研、提醒或空转 20 小时实验。本轮约 10:26 America/New_York 开始，此检查点 19:57，约 9 小时 31 分；未达 20 小时，没有把编译、队列或外层超时限抵作持续研究时长。主干采用、组合门、真实任务增益和递归改进器均按上表保持开放。
