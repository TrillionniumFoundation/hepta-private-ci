# Hepta：基于 NDU 的联合多模态生成与输出组合控制审计

**开始日期：2026-12-07；本次更新：2026-12-09（America/New_York）**  
**工作快照：456586；本报告随本轮实际结果更新。**  
**截至纽约时间 2026 年 12 月 9 日的判断。** Hepta 可以把多模态输入编码成联合生成初态，在生成中选择合法动作，并在条件分布风险和逐路径预算下最大化递归 NDU。本研究已在完整的 560 条件基准上训练出可执行的概率头，求出输入条件化的输出组合，并用独立读审为两项风险上限给出全局证书。完整开发记录见第 1–43 节，最新结果、负结果及证书范围见第 40–43 节。

| 在同一 560 条件总体上的部署 | 可验证的结论 |
|---|---|
| 原生 Hepta 输出头及冻结 encoder 程序 | 风险 95% 区间 [0.679455, 0.686651]，平均费用 131.4825；相对原固定程序同时减少风险、减少费用、提高 NDU |
| FIT 训练的条件概率码本头覆盖 410 个配置隔离的输入，原生程序覆盖另 150 个 | 风险 95% 区间 [0.601679, 0.612261]，费用 136.4925，满足 0.65 |
| 在两个已训练头间按输入配置概率，150 个后备保持相同 | 风险上限 0.65 时，NDU 至少 1.576445，距这个连续族的最优小于 0.00007829；上限 0.70 时 NDU 至少 1.576546，达到同类精确最优 |
| 动态反馈与生成器训练 | 512 对独立路径尚未确认中途反馈胜过强固定策略；正式训练的 32 个端点在联合、边际风险两项上均劣于各自未训练祖先 |

四折严格留出预测只用 FIT 学习。后续 410 项概率配置使用已知目标律离线定价，其证书覆盖两个冻结头的连续概率组合。平均成本和 190 的逐路径预算采用逻辑服务额度。开放语义全模态预训练仍需在真实联合目标、规模化生成头和独立自然数据上建立收益。

**可直接复核的入口**　[训练与推理接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/TRAINING-AND-INFERENCE.zh-CN.md) · [两种输出头、全部冻结映射和最优性证书](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/learned-template-head) · [绝对风险、连续混合与步骤偏好](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/ABSOLUTE-RISK-AND-PREFERENCES.zh-CN.md) · [全 136 块独立统计和梯度诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/formal/independent-136)

**560 个输入的正式前瞻确认。** 登记后完成 3,186 个新独立种子簇、12,744 条 Hepta 路径和 50,976 件四模态媒体。在指定总体和原独立创新假设下，冻结 encoder 程序相对固定原程序的条件分布风险差 95% 同时区间为 [−0.028653,−0.018089]，总体递归 NDU 改善区间为 [+0.001287,+0.010804]，平均服务费精确减少 8.5175。第 40 节给出与强静态中途反馈对照的区别、连续公开根概率的最优性、已有 560 条件上物理音频头与同一 encoder 的交叉试验。

**纽约时间 12 月 9 日数值核验。** 同一组根输出组合满足两个已知经验律任意隐藏混合的风险约束，最差 NDU 分别为 1.813549 和 1.863513。严格留出加入逐输入预算后，两种策略的成本均低于 140，留出联合风险的点估计均上升。正式学习第 111 块已用同一父点及原种子修复，全 60 例齐全。第 39 节给出数值证明、独立复算以及我造成的四个缓存文件对原执行的影响。

**12 月 9 日纽约时间更新。** 四个原生输出头与全历史控制已在有限参数族中完成联合求解。560 个公开条件上，冻结 encoder 的 4,480 条新种子路径使解析文字 NDU 提高 0.003661、联合风险下降 0.024061、平均额度减少 8.5175。换成潜在配置互不重合的 410 个条件，效用点值提高，风险和成本均越过基准。两个已知场景可以用同一根组合同时满足两套风险约束。第 37–38 节给出适用范围、原始文件和正式学习中遇到的数值错误。

**给研究决策者的摘要。** 这一架构在指定输入分布、联合交付目标、动力学、资源预算和可观察信息后，可以训练并部署。四种模态编码进入共同状态，Hepta 核按选定动作得出新状态，停止后同时解码四种媒体。对于固定、有限的生成模型，读取事件反馈并动态配置资源已有条件最优解、全局误差证书和真实部署。对于自然语义、外部效用和神经参数的共同最优，目前证据只支持有限任务。

| 用户原问题 | 最有判别力的实测 |
|---|---|
| 是否能从编码初态走到全部输出 | 原张量独立复算，512 次真实策略部署按期交付 2,048 件媒体 |
| 能否求动态最优配置 | 前三步均能动态选择或停止；在一项固定输入上，连续文字头增益与全部控制表的联合最优值获得独立复算 |
| 动态配置是否普遍胜过固定配置 | 两折模型内各自有严格优势。冻结后的 512 对新种子上，动态比分散静态的 NDU 点估计低 0.01119，总体差的有限样本区间跨零 |
| 是否可学习真实模态的语义 | 两个给定片段的留出编辑达 50/66；公开语法达到 66/66，未给片段的真实音视频次序仍未获改善 |
| 是否已有自然全模态基础模型 | 11 句自然转录留出的 22 个条件结果为零句命中，系统端到端通路和开放能力需分别评价 |

第 2 节给出全仓范围和源码，第 32～36 节给出递归组合、真实部署、五种动作的预算曲线、自然输入研究和全三步求解。第 35 节包含全部 3,539,808 个实际标量梯度的独立数学核验，以及原 Kaggle 600 路径的完整回读。第 36 节验证生成器与策略的联合求解，记录 512 对强静态盲测和 560 个公共输入上的实际迁移。下列早期记录按发生次序保留。


原 NDU 的 32 个训练端点及完整 DEV、新媒体控制变量的八个训练端点及 56,320 个独立 TEST 请求均已全量归档和独立复核；两项研究中动态端点全部低于各自强固定策略。多步 proper-fitting v1 的 40 个分块全部留存，其中 39 个成功、936 次完整更新，一个有效极小概率的浮点舍入失败已定位并修复为独立数值核。Temporal v2 的原第 000 步已实际通过新源数值资格，511 个文件的完整归档已验收；第 001 步原作业仍是 unknown，只有一次提交，后续步骤未启动，正在沿原作业只读诊断。

Action-CV 的完整同源对照已封存并发布独立研究分支；其正式16训练端点、全部选择集与32批TEST已经完成，共43,840请求。8组动作条件控制变量主比较4正4负，16个训练后动态策略有14个低于选择集预先冻结的固定策略；独立原始reader已完整通过TRAIN、注册表、SELECTION与TEST及最终统计，完整链条闭合。原 qiqian 输入查询被拒绝、独立 sunfo 首次上传未知均保持原样。递归 Hepta 的原 Kaggle 提交仍未知、精确查询被拒绝；独立 ROG CPU 的完整14块、72树、5,272媒体资格和第二独立科学审查曾全部通过，但本次新资格预检发现其858,702,716字节原归档与原输入目录当前缺失；历史审计成功与当前可取性分开记录，原因尚未确定。六个原 Ordinary K4端点的全原始科学审计通过，其余14端点未知。HJB及其误差扩展、输入条件化组合证书已独立复核并发布；新增分布状态Bellman／凸占用流全局间隙证明及学生样本耦合反例亦获独立精确复核。新proper joint的116文件源e1c已实际完成完整资格与collector：120任务、480生成路径、1,920媒体、360自动微分、8次Adam更新和16个模型实例，1,491,979,866字节归档全员读回；独立科学reader实际入场即发现该原树和原大档缺失，0样本审查，失败已保全。完整梯度向量Rao–Blackwell证明和1024事件精确参考已通过并发布；新da35完整资格、collector和2.416GB归档已实际通过，当前原档与第二副本均全SHA可取。新增有限soft控制已取得严格全局间隙、未正则精确最优及反馈严格优于静态混合的独立证书，详见第27节。原生v5三个原60秒检查首轮46.094/15.431/.004秒通过，修复及证据已发布审查分支；稳健性能仍未由单次计时证明。本文不把准备、启动或时长记作科学成功，也没有宣称全部原目标 blocker 已闭合。

## 1. 判断与具体方向

方向在思想上可行，而且仓库已有相关实现。准确的研究对象是：由 encoder 将给定的文字、声音、图片、视频映射到联合生成过程的初态与条件；由 Hepta 核心推进持续状态；由策略控制共同语义计算、各模态推进、验证、交付和停止；用同一个外部任务目标评价完整联合输出及全部费用；训练同时改变生成分布与控制策略。

这里的 portfolio 应当是同一任务的联合交付与计算配置。仅在几个固定生成器之间随机路由，并不会自动获得 Merton 式分散化收益。文字、声音、图片和视频也不能像可替代财富那样直接相加。真正有用的组合对象，是共享计算、互补内容、同步关系、不同生成路径的条件风险，以及有限预算如何分配。

Merton 提供的是“动态状态、资源约束、风险和控制共同决定最优配置”的结构。一般的非线性联合 decoder、离散 STOP/VERIFY、非凸神经网络训练和跨模态互补，不继承金融特例的逆协方差闭式解。严格说，应实现并评价一个明确的受控生成问题；先证明有限、可执行 profile 的性质，再逐步扩展。

本轮已经闭合的具体问题包括：

- 固定主线全部 11,575 个文件的内容身份，逐文件计算 Git blob 并重建整棵 tree，全部一致。
- 对相关研究链区分主线、未合并研究原型、数值资格、真实训练与真实收益。
- 复现并修复文字动作 forecast 支持集错误；独立分支已有可审阅提交。
- 证明并用真实 Colab 梯度实验验证：原单步 proper fitting 不能训练 Hepta 的若干时序参数；两步与三步分别接通哪些路径已有明确证据。
- 修复并独立复核整策略 CE 置信比较的风险/目标绑定与数值边界漏洞。
- 在干净固定主线运行四个核心包的 447 项测试和 worker 的 126 项测试，均全部通过。
- 完成四个原始祖先模型的 proper-fitting 云资格：真实更新、四媒体交付、37 项测试和完整归档均有回执。
- 实现真实多步 NDU 训练 worker，完成 160 请求训练资格和 16 次严格 checkpoint 恢复；全部 32 个正式端点实际完成 1,024 次更新、5,120 请求与 20,480 个四模态文件，8 份完整档案逐文件验收。
- 完成独立评估链的 248 请求实际资格及全部正式评价。强固定选择只用 SELECTION；DEV 的实际 46,080 行、完整 CE 与全部名义区间已经独立复算，负结果完整保留。
- 实现有限 entropic Bellman 与全策略枚举参考，并以独立的有理数算术核验全部 81 个微型策略、52 个联合交付静态计划。它提供有限模型的可检查最优性证据，不替代神经网络的效果证明。

这些结果还不能证明自然语义的全模态 foundation model 已训练成功。新的完整 DEV 进一步确认动态策略尚未超越强固定策略；第 12 节给出量化差距、诊断与后续实现。

## 2. 全仓审计的范围、身份与成熟度

### 2.1 固定版本与覆盖

| 项目 | 本轮实测 |
|---|---|
| 主线提交 | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| 实际根 tree | `33e293f02f9cceb339ffeb8aea77832d1cd924f5` |
| 完整 tree 项数 | 13,096，未截断 |
| 主线文件 | 11,575 blobs，122,456,598 字节 |
| 完整 archive | 23,908,984 字节；SHA256 `4f99bb421fb839258e3f7a7cf0d2e9d455b48f3f7405b3eee25b72a42eb01142` |
| 整树验证 | 从实际取回文件逐 blob、逐 tree 重建，一致 |
| 分支发现 | 74 页、7,362 个分支引用；分页观察非原子快照 |
| 深入研究链 | 实时核查 12 条直接相关研究分支；具体源码核对与历史证据另列 |
| 顶层 Hepta Rust 包 | 49 个；1,295 个 Rust 文件、19,637,672 字节 |
| 全部 49 包入口 | 读取模块、公开接口与包依赖；保留结构索引 |

分支清单不是 7,362 份独立实验。完整取回、内容校验、结构清点，也不能改名为所有历史分支及所有文件已逐行完成语义/安全审计。本轮对研究问题的关键路径做了深入源码审阅，其余部分用完整索引、依赖图、接口和默认测试扩展覆盖。界限在 `audit/REPOSITORY_COVERAGE.json`、`MAIN_INTERFACES.json` 和各测试回执中明确记录。

主线仓库大部分是 Codex/Hepta 的执行平台，而非一个独立的多模态预训练项目。49 包包括：NDU/Neuron/Bellman/Plasticity、学习记录与 artifact、目标与评估、认知记忆与检索、context/prompt 管线、owner/worker/control-plane、授权与证据、运行时和通信。执行治理的成熟度不能直接换算成模型能力成熟度。

### 2.2 主线真正实现了什么

| 部分 | 源码中可确认的实现 | 对本题的边界 |
|---|---|---|
| `multimodal_stem` | 有界数值特征投影、缺失 mask、模态拼接与身份校验 | 输入已是 feature vectors；不等于原始媒体学习型 encoder |
| `shared_encoder` | 共享具体 encoder driver 的一次输出与同一特征身份 | 提供运行接口；具体神经网络仍由 adapter 实现 |
| `cell_head` | 小型有界 affine action/value/uncertainty 头 | 不等于大词表/连续媒体联合 decoder |
| HCSN PenDigits | 实际 24-cell 状态计算、8 个二维点到 10 类 | 每次零初态、10,664 字节固定模型；是分类核 |
| `hepta-ndu` | 有界偏好、可行性、递归评价、协方差与条件矩等机制 | 不能直接宣称主线已实现端到端联合生成训练 |
| `hepta-bellman-operator` | 目标构建、tabular 学习、transition model、owner terminal 学习 | 有真实学习入口，但部分 profile 是 terminal constant-state baseline |
| `world_model` | next-state 频数与 mean outcome | 一般风险敏感控制还需要联合回报/费用/时间分布或条件指数矩 |
| `hepta-objective` | typed 目标、硬约束、成功谓词、合法支持 | 不自动提供四模态终局质量的外部测量函数 |
| Plasticity | 候选、信号、参数/拓扑治理与评价边界 | 不等于已完成大规模 foundation-model optimizer |

追加逐字节核查还确认：主线 `evaluate_recursive_utility` 实际执行零噪声、给定路径的 FixedQ32 有界回推，没有动作最大化或条件风险分布；MP1 `modality_portfolio` 接收五个外部给定动作效用并管理固定成本与后继确认，没有计算这些Q值或执行生成kernel。`conditional_moments` 则对外部给定的同一条件分层估计中心化population矩，条件身份标签并不构成条件分布已识别的证明。详见补充源码身份表 `audit/MAIN_NDU_EXTRA_SOURCE.json`；再次读取main仍是本报告固定提交。

主线 49 个包的入口与依赖清楚地表明：已有的 owner、证据、状态与部署接口可以承接后续模型工作，但不能用计划回执、候选注册、规格关闭替代真实生成和收益证据。文档中 40 modules、205 contracts、91 work packages 的规格状态，也与实现/外部证据状态不同。

### 2.3 研究分支已经走到哪里

| 研究线 | 固定 HEAD | 已有进展 |
|---|---|---|
| Merton P11 | `1d10041ac58801832debc98ca4e114faf2079be0` | 有限已知律控制、协方差 surrogate、真实 action 数据与 loader 处理 |
| Joint V3 | `18dac3ccd30317893ad922792c12400390522f00` | 联合内容/策略训练、真实四媒体、持续状态和 STOP |
| Generation V4 | `9c6c18cec8c56260d633de5a6adf321de2a4e3d4` | UTF-8 byte 输出、持续 Hepta 核、有限 NDU 规划、Python/Rust 数值资格 |
| 组合研究候选 | `d13761500aba28634238ec23fb1d62eae5cf81ec` | 动作支持、无信息 VERIFY、单粒子风险语义、完整任务分母等修订 |

V4 的真实输出为小型 PPM、WAV、Y4M 和文字文件；这比预填 action-value 的玩具控制表更进一步，但仍是小型合成机制任务。相关 V4 生成路径中所选 28 个代码/测试路径全部不在当前 main。该候选与 main 已显著分叉，不能为制造“闭合”而直接整支合并。

尤其不能混淆两条模型实现：

- `scripts/JointGeneratorV4` 的 actor/critic 读取均值 slot，存在已发现的状态遗漏。
- 当前 sampled V3 的 `full_public` 表征读取 ordered slots、完整 core 和 context。V4 的遗漏不能被拿来解释 V3 历史负结果，更不能声称本轮给 V3 补上了它已经有的特征。

## 3. 实际证据：哪些结论已经成立

### 3.1 旧有 10,240 次真实在线请求仍未胜过强固定策略

本轮取回完整保留结果，并独立重算指数矩、CE 和成对差异，最大复算误差为 `1.11e-16`。这是旧实验的数值审计，新增真实生成请求为 0；没有把复算冒称新训练。

原实验为 32 个独立任务源 ×4 prefix draws×4 future draws×4 祖先×5 策略，共 10,240 请求、40,960 媒体文件。风险参数为 2，horizon 为 2，service budget 为 140；完整 invocation 的查询/生成/交付费用已经计入。重复 draw 不增加独立任务源数。

| 原祖先 | 强固定策略净 CE | 动态 innovation Q5 净 CE | 动态减强固定 | 原名义 95% 来源 bootstrap 区间 |
|---|---:|---:|---:|---|
| Hepta 17 | 0.800043 | 0.796339 | −0.003704 | [−0.007923, +0.000501] |
| Hepta 29 | 0.841437 | 0.835412 | −0.006025 | [−0.009786, −0.002745] |
| Ordinary 17 | 0.775741 | 0.767336 | −0.008405 | [−0.012260, −0.004707] |
| Ordinary 29 | 0.832174 | 0.828241 | −0.003933 | [−0.007683, −0.000758] |

Hepta 的动态策略比较弱的 initial Q41 好，并不等于它超过了独立选出的强固定 schedule。四个祖先在不扣费用的质量 CE 上也低于强固定，因此不能把问题主要归因于约 1.91 ms 的查询时间。不同 CE 的差不能作简单的可加因果成本分解。

这些区间是原报告的名义来源 bootstrap，未覆盖多重比较或重新训练随机性，不能称 population global optimum 的证明。

### 3.2 单步 Hepta 训练的结构限制已经证明并实测

原 proper-fitting schedule 只有一个 `shared` 内容步。初态 voltage、adaptation、event 均为零；本步输出只读取更新后的 content/shared/slots。记：

```text
mu_t = bias + tanh(W signal_t)
       - recovery_t * V_(t-1) + regeneration_t * H_(t-1) - A_(t-1)
A_t  = A_(t-1) exp(-decay * Delta) + adaptation * H_t
```

第一步的 drift 不依赖 recovery/regeneration；adaptation 只写进尚未被交付读取的 A1；decay 乘 A0=0。因此这些参数不仅普通反传为零，完整 global-hit likelihood-ratio 贡献也为零。整个单步交付分布沿这些参数方向不变，输出 Fisher 信息对应方向为零。增加同样的单步训练次数不能补出缺失的时间信息。

两步使 V1/H1/A1 进入后续 drift，开始接通 recovery、regeneration、adaptation 和相关 gates；decay 必须等 A2 被第三步使用。此结论限定于该 fixed shared-only 输出读出；动态 actor 若直接读取 A/V，作用路径需要按其实际信息流另算。

本轮真实 Colab assay 覆盖两个原始 Hepta 祖先，每个 15 masks×2 固定种子×3 horizons=90 cases，总计 180 cases；无 optimizer 更新，无改核、无挑种子，保留完整 global-H score。

| 参数块 | 1 步 | 2 步 | 3 步 |
|---|---|---|---|
| recovery / regeneration / adaptation | 60/60 精确零 | 60/60 有路径支持且非零 | 60/60 有路径支持且非零 |
| recovery / regeneration gates | 60/60 精确零 | 60/60 有路径支持且非零 | 60/60 有路径支持且非零 |
| adaptation decay | 60/60 精确零 | 60/60 精确零 | 60/60 有路径支持且非零 |
| 未使用的 feedback weight / 非 shared embedding 行 | 精确零 | 精确零 | 精确零 |

所有汇总梯度有限，所有解析应零检查均一致。非零梯度证明了时间信用路径接通；它不证明更新后效果提升，更不证明所有参数均可统计辨识。

### 3.3 forecast 支持集错误已有实际修复

原 `WRITE_TEXT` forecast 会把“已经写完文字”的状态交给下一步，却保留再次 `WRITE_TEXT` 的合法支持；真实执行则拒绝重复写。这让 planner 评价了一条实际不可执行的后继路径。

修复仅在 forecast 完成文字动作后从后继支持中删除该动作，保留 STOP 和其他合法动作。两种 planner、两种 memory mode 的回归在 Colab 复现：原版 5 项测试中 2 个失败；修复后 5 项全部通过、无跳过。仓库要求的 `just fmt` 通过，比较完整源码快照只改变两个预期 Python 文件，格式前后 AST 一致。

- 分支：`fix/ndu-write-text-support-20261207-456586`
- 提交：`00af0e243e66a46dba12f0095eeb618d608671c2`
- 基底：`d13761500aba28634238ec23fb1d62eae5cf81ec`
- 未合并 main；未改动旧任务的工作树。

### 3.4 V4 状态遗漏被实证，但还不是收益结论

令 image slot 加 delta、audio slot 减 delta，均值 slot 不变。旧 V4 actor/critic 输入、输出概率和合法 mask 可以完全相同，而独立输出头的内容改变。Colab 中真实读回的 image/audio 外部损失也改变；修改 core voltage 时，同一旧 inspect 仍可给相同结果，下一内容步却不同。

这证明旧表征丢失了会影响后继生成的状态。它还没有证明这对状态对一定在指定真实任务策略下可达；实验中的最优测试动作也未翻转。因此不能把它宣称为历史失败的已证根因。

新增完整状态 controller 保持零初始化附加输入时与旧头逐 bit 一致；原有输入 137 维，追加 327 维 ordered slots/context/text hidden/core/counters。一次 SGD 接线验证显示附加特征有梯度、generator 不变。与等参数 Fourier 对照的一步损失差不具备公平性能结论，因为特征尺度和同一学习率的优化条件不同，delivery critic 的无关差异也提示仍需校准。

### 3.5 proper fitting：真实资格已完成，完整训练不偷换

新 Colab 资格使用固定 49 文件源包与冻结协议。37 项测试全部通过；四个原始祖先各完成一次覆盖 15 masks 的更新与完整资格评价。共 1,048 实际媒体文件，归档 142,532,913 字节，1,898 个文件逐 SHA256 验证通过，完整人口一致，资源已回收。

该资格没有消耗正式 TRAIN/DEV，也不证明模型已拟合真实联合分布。最初的 wrapper 128 MiB 归档上限导致保留失败；修复后重新运行并完整取回，不能把第一次缺失尾部的 archive 当作完整成功。

原先所谓“20 complete_runs”实际是 20 个 entry 包准备好。旧路径只有 4 个 ordinary 完成训练端点，另一个 Hepta 任务在权重下载阶段失败；不能说 20 组已训练完成。新补全矩阵仍按真实 provider 状态逐项追踪。

proper kernel fitting 与 NDU 风险效用训练是不同目标。有限粒子 likelihood bound 改善也不能替代 proper joint score 或任务质量。旧 ordinary29 的 joint-bound K1 提高 log-mean 指标，却稍微降低 joint kernel 指标，正是必须同时保留完整评价的例子。

## 4. 数学上的可行实现

### 4.1 定义完整状态与联合交付

建议状态至少为：

```text
S = (input condition, joint semantic/modal state, Hepta memory,
     preference, remaining resources, actual time, delivered prefix,
     received feedback, pending work, frozen model identity, objective identity)
```

输入 encoder 产生的是生成初态 X0；仓库中的 P 是偏好状态，二者不能混用。已交付 prefix、跨模态同步、已花费用和已到达反馈都影响未来决策；不能只用四个质量均值代替充分状态。

确定 encoder 初态并不排除后续生成随机性。如果 encoder、动力学、decoder 全部确定，则只能产生一条确定输出；风险敏感性需要实际非退化条件分布。单粒子 CE 对任意 eta 都等于该粒子的值，所以把 risk 字段设为正数不足以实现风险控制。

联合效用应由外部任务固定，例如任务完成、跨模态一致性、可读/可听质量及全费用。若效用 U 是向量而没有固定标量化/序，最优对象通常是 Pareto 集；“唯一 optimal portfolio”尚未被定义。

### 4.2 最小严格离散 NDU profile

固定 eta>0、gamma=1、可加实际费用，定义：

```text
CE_eta(R | s,a) = -log E[exp(-eta R) | s,a] / eta
Q_h(s,a) = CE_eta(r(s,a,xi) + V_(h-1)(S') | s,a)
V_h(s) = max over legal, affordable a of Q_h(s,a)
```

终局收益为独立读回观察的 G；中间动作通常只计负费用，不能把未兑现的 critic 预测反复记作收益。STOP 仍包括最终发射、codec、写入和验证成本。固定 eta、无贴现的条件指数矩 tower identity 使上述递归与完整回报 CE 一致。改变 eta 的状态依赖或引入 discount 后，必须重新定义并证明递归与总回报的关系。

动作需要控制 shared semantic work、单模态推进、信息获取、等待/取消和 STOP。联合条件核必须保留同一次轨迹中的后继状态、质量、实际费用与耗时；仅有 mean outcome 不够。例如 G、C 各自均为 Bernoulli(1/2)，G=C 时净回报恒零，G=1−C 时净回报为 ±1；边缘分布相同，净 CE 不同。

逻辑服务 credits 可以给出严格离散可行性，但不能自动给出物理时间上界。当前 sampled runtime 明确 `physical_time_hard_bound=false`。要保证 deadline，需可执行的预留、取消和完成机制，或明确声明 chance constraint，不能拿平均耗时当硬保证。

### 4.3 Merton 的位置

Merton 财富模型中特定的无约束、正定协方差、凹 value 条件给出：

```text
pi* = - V_W / (W V_WW) * Sigma^(-1) (mu - r 1)
```

CRRA 的特殊分离结构进一步简化；随机投资机会还会增加对冲项。联合内容生成一般没有可替代财富、相同回报结构和凹性。若某一局部 Hamiltonian 确实是凹二次式，可以求受约束 QP；该子问题的最优不能被扩展成整个神经网络和所有生成轨迹的全局最优。

组合风险的协方差应对应条件效用增量/预测误差。它与 neuron 噪声协方差、NDU 驱动协方差是三个不同对象。语义一致性是目标，不能把语义 embedding 正相关直接作为应该压低的风险。n 个中心化粒子的经验协方差秩最多 n−1；四粒子不能识别四维 full-rank 协方差，更不能识别 32 维驱动。

若只是以权重 w 随机选一个固定生成律 P_i，记 C_i=CE(P_i)，则：

```text
CE(sum_i w_i P_i)
 = -log(sum_i w_i exp(-eta C_i))/eta
 <= max_i C_i.
```

因此无额外约束/正则时最优可取顶点。要得到有意义的组合收益，需要共同交付互补输出、真实共享工作或反馈后的条件控制。

### 4.4 可解的路径控制特例与边界

对参考轨迹律 Q，优化 E_P[G]−lambda KL(P||Q) 的放宽问题，可得 Gibbs tilt：

```text
dP*/dQ proportional to exp(G/lambda).
```

只有该倾斜律满足实际控制、初始分布、预算和架构约束时，它才是原问题精确解；否则只是放宽上界。随机初态若必须固定，需要逐初态条件归一，不能无条件 tilt 后偷偷改变 encoder 初始分布。

lambda 是偏离参考律的温度，eta 是回报风险厌恶。CE_eta(P,G)−lambda KL(P||Q) 一般没有上述同一个 Gibbs 闭式。其内点必要条件带有依赖 P 的自洽归一因子，且整体不自动凹。不能通过改参数名称，把期望加 KL 的结果当作通用 NDU 的解。

同样，求出 U/Z 不是求出参数梯度。训练仍需要合法的反传、adjoint、likelihood ratio 或 transport。若允许直接优化 utility driver 系数而没有外部锚定，例如 f_phi=phi 常数，则 U0 可随 phi 增长而上升，交付能力完全不变。学习目标必须固定外部任务并防止这种自评分通道。

## 5. 真正训练什么，怎样避免只训练“自评分”

### 5.1 当前 32-run 实验的确切目标

沿用已经存在、在本轮结果之前冻结的计划：四个 trained 祖先 ×两个训练 seed×四个 arm，共 32 个训练端点。每端点 32 次更新，每次完整五种预算 65/90/115/140/190，每请求最多三个控制动作。TRAIN、SELECTION、DEV、GRADIENT、QUALIFICATION 使用独立 namespace。

记 alpha 为 actor 参数，beta 为全部 generator 参数：

```text
M(alpha,beta) = E[(exp(-2 R_service)-1)/2]
A(alpha,beta) = E[pre-emission supervised anchor]

g_actor = grad_alpha [w_actor M + 0.05 A]
g_gen   = grad_beta  [w_gen   M + 0.05 A]
```

| arm | actor 风险权重 | generator 风险权重 | 含义 |
|---|---:|---:|---|
| joint_score_anchor | 1 | 1 | 同一完整 moment+anchor 目标，score 估计 |
| joint_text_rb_anchor | 1 | 1 | 同一目标，文字精确 Rao–Blackwell 估计 |
| anchor_only | 0 | 0 | 共同监督锚定对照 |
| actor_risk_text_rb_anchor | 1 | 0 | actor 有风险信用、generator 只有 anchor 的分组更新对照 |

最后一行一般不是一个共同标量目标的全参数梯度。它是有意义的消融，但不能称“联合 NDU 的精确梯度”。共同参数的混合偏导通常不对称。

无 anchor 时，最小化 M 与最大化同一总体 CE 等价。加入固定 anchor 系数后，M+0.05A 不等于 −CE+0.05A。令 Z=E exp(−2R)=1+2M，后者梯度为 grad M/Z+0.05 grad A。单纯对经验分母 stop-gradient 只能防止多余链式求导，不会消除比率估计偏差。当前实验保持原 moment 目标，不事后改成更容易描述的另一个目标。

### 5.2 完整轨迹梯度与执行顺序

worker 的实际顺序是：

1. 从严格绑定的原始 checkpoint 恢复 generator；按固定配置建立 actor，冻结两个 critics。
2. 在整批请求开始前冻结历史 residual baseline。
3. 用实际动态 categorical 动作与随机 Hepta core，在 no-grad 部署路径生成四种媒体并读回，记录所有费用和失败。
4. 核验完整五预算人口，没有失败行过滤、没有补抽有利 seed。
5. 对原轨迹做 source-bound、model-bound differentiable replay。
6. 用同一计算图分别求 actor/gen 目标梯度，保存原始 core 梯度，各组独立 clip L2=5，再一次 Adam 更新。
7. 完整更新成功后才提交历史基线和 checkpoint；失败状态与缺失请求保留，受影响 run 停止。

generator 必须收到经过后续 actor 输入的信用：

```text
grad_beta log pi_alpha(a | s_beta)
  = grad_s log pi_alpha(a | s_beta) * grad_beta s_beta.
```

不能为“分开训练 actor”而 detach 这一条路径。global-hit score、条件存活电压 transport、离散媒体/文字发射也要按其真实概率表示处理。当前采样 backward 是同分布表示下的分布梯度，不是原固定 Gaussian/uniform 路径的普通导数；单条固定噪声 finite difference 不能代替分布梯度验证。

文字 RB 精确积分已注册文字头的可能结果，保留媒体观察和完整前缀 score；不是简单删除文字 log probability。pre-emission anchor 不依赖最终 emission draw，其 score 只包括能改变终局生成状态的动作和 core 事件。

原始 actor/gen 学习率分别为 1e-3 和 1e-5，critic 冻结，Adam 无 weight decay，完整 0/8/16/24/32 导出及每次提交后的恢复 checkpoint 保留。保存 checkpoint、资格恢复一致与提供跨任务自动 resume 是不同能力；当前 worker 只运行完整新 run，不冒称已有自动续跑入口。

### 5.3 什么评估才足以支持这轮结论

冻结计划要求 36 个模型：4 个祖先加 32 个训练端点，完整保留，不能只选最优 seed。其独立评价包括：

| 角色 | 固定人口 | 回答的问题 |
|---|---:|---|
| 正式 TRAIN | 5,120 实际请求 | 各参数组是否在真实轨迹上更新 |
| SELECTION | 28,224 实际请求 | 独立选择每模型的强固定 schedule |
| DEV | 46,080 实际请求 | 动态、greedy、所选固定、STOP0 在五预算下的效果 |
| GRADIENT | 2,880 实际请求 | score/RB 梯度结构和方差诊断，0 更新 |
| QUALIFICATION | 160 实际请求，另运行组件测试 | 同源执行/重放/梯度/恢复是否接通 |

主指标是在五预算等权指数矩上计算 service CE；完整物理与 audit-close 净 CE 为次指标，两者不能互换。DEV 有 16 个独立任务源，成对 bootstrap 以完整 source 为单位。两组训练 seed 和名义 source bootstrap 仍不足以证明大模型泛化或普遍优势。

若 dynamic 没超过固定 schedule，应如实保留负结果并定位：是否根本没有足够内容步、哪些 temporal 参数实际收到信用、actor 是否更偏向 STOP、proper law 是否改进、质量收益是否覆盖服务与物理费用。不能靠删除失败端点、改变基准或增加有利 seed 关闭 blocker。

## 6. 推理应如何实现，以及“optimal”怎样给出证据

### 6.1 先决定要不要购买信息和搜索

如果动态策略类包含每条完整 static 策略，且允许在查询前直接执行它，那么真实最优动态值必不低于最佳 static，这是集合包含的结果。实际有限搜索算法、未校准 critic 和付费 VERIFY 不自动满足这个保证。

先付查询费用，再把 static 加进树里，已经失去原 baseline 的预算和时间，不能据此声称“动态至少不会更差”。应把查询本身放进动作集，并在请求开始前比较完整策略的价值。

本轮参考实现提供一个离线整策略 gate：预先冻结完整候选 policy，候选包含自己的查询、fallback、生成与所有费用；在独立校准 source 上比较，未来请求开始前选择是否启用。它不提供每个状态的实时全局保证，也不能自动抵抗部署分布变化。

### 6.2 有限样本 CE 比较必须绑定同一个目标

对于预声明回报界 l≤R≤u、固定 eta、K 个冻结策略、n 个独立 source 簇，先在每个簇内平均 exp(−eta(R−l))，再在簇间平均。不要先求各源 CE 再平均，也不要把同源重复 draw 当独立样本。

本轮实现保留 objective/design 身份、risk、bounds、alpha、候选家族和方法，拒绝不同风险或不同目标区间之间的比较。独立审查用一个明确反例发现：混用 risk=0 的候选和 risk=2 的 baseline 会错误接纳实际更差的策略；该漏洞及有限端点导致 width 溢出、极小正风险下溢的问题均已修复并复核。

若要直接验证候选 a 相对 baseline b 至少提高 m，等价于：

```text
E exp(-eta(R_a-l))
 - exp(-eta m) E exp(-eta(R_b-l)) <= 0.
```

配对指数矩利用同源相关性，比把两个宽区间简单相减更有效。经验 Bernstein 方法仍有其 iid 簇前提，不能只因为 source_id 不同就声称前提成立。已知收益界必须在观察数据前确定；当前物理时间未硬限时，不能拿样本最小值充当总体净回报下界。

### 6.3 有限期最优性证书

在明确的有限控制类上，假设对全部相关状态与动作，有：

```text
|Qhat_h - T_h Vhat_(h-1)| <= delta_h
|Vhat_h - max_a Qhat_h| <= fit_h
Qhat_h(s,pi_h) >= max_a Qhat_h(s,a) - zeta_h
terminal error <= e0
```

条件 CE 对 sup norm 是 1-Lipschitz，故可以反向归纳得到：

```text
0 <= V*_H - V^pi_H
   <= 2 e0 + 2 sum_h(delta_h + fit_h) + sum_h zeta_h.
```

delta 必须包含转换到相同价值单位的采样、条件模型、外部观察、费用、状态简化、数值和遗漏搜索误差。缺少某项界时，状态是“未认证”，不是零。若只展开有限 beam，V* 也只能指相应受限类；要比较全部 admissible action，需要未展开分支的有效上界。

这个证书给出可以逐项推进的研究目标。它不要求先证明整个非凸神经网络训练达到全局参数最优，也不把有限开发集上的最高分冒称全局最优。

## 7. 从当前小模型到全模态大模型还差什么

第一层是联合生成律。当前实现真实写出媒体，但语音长度、图片/视频分辨率和文字头规模都很小，主要是程序化任务。必须引入真实成对/部分观测的多模态数据、可扩展的 codec/latent 表示、自然文字序列目标、时间对齐以及跨模态一致性评价。已有自由文字试验未给出通过证据；不能把小媒体容器有效等同于语言/音视频语义有效。

第二层是 Hepta 的时序贡献。单步试验不识别很多时序参数；多步之后仍要比较相同计算预算下的 ordinary、无 adaptation、reset memory、单通道等对照。可以有非零梯度而没有任务收益，也可以因参数混合产生不可辨识。必须用真实长程依赖任务与配对介入来检验。

第三层是训练与控制的联合稳定性。encoder、core、decoder、actor 和 value 共同更新会改变 latent 坐标及其分布。旧 critic 即使冻结参数，也可能给漂移表征错误估值。需要外部结果校准、proper model-fitting、分阶段更新或兼容约束，以及完整真实效用反馈；不能只最大化内部 scalar。

第四层是可扩展数值实现。当前认证采样路径明确限定 CPU float64，近 barrier 的稳定 transport 还有逐坐标数值处理。Colab 有 T4 不代表这份科学代码已在 GPU 运行，也不代表吞吐可扩展到大模型。GPU/batched/mixed-precision profile 必须独立检验事件概率、条件 transport、极端域、梯度和精度/费用，而不能删除 CPU/float64 检查后继承旧资格。

第五层是部署与证据完整性。研究生成代码尚未进入 main 的生产执行链。需要使模型状态、输出进度、费用和 owner 终结一致，证明中断/恢复不会重复交付、回滚已交付 prefix 或漏计成本。新干净 main worker 默认测试通过，不能自动追认旧未提交 continuation overlay 全链已合格。

这些问题中的一部分可以通过实现、测试和有限证书闭合；自然语义泛化、优于竞争架构以及大规模资源优势需要真实训练与独立比较。把这些研究命题标成已完成，既不提供模型，也会破坏后续判断。

## 8. 本轮证据索引与复现身份

| 证据 | 相对路径 |
|---|---|
| 全主线/分支覆盖与整树身份 | `audit/REPOSITORY_COVERAGE.json`、`TREE_RECONSTRUCTION.json`、`MAIN_ARCHIVE.json` |
| 49 包入口、模块与依赖 | `audit/MAIN_INTERFACES.json`、`MAIN_HEPTA_DEPENDENCIES.json` |
| 447 核心默认测试 | `audit/MAIN_CORE_TEST_RESULTS.json` |
| 126 worker 默认测试与失败诊断 | `audit/MAIN_WORKER_TEST_RESULTS.json`、`MAIN_WORKER_V1_DIAGNOSTIC.json`、`MAIN_WORKER_V2_DIAGNOSTIC.json` |
| 已提交 forecast 修复 | `audit/REPAIR_COMMIT.json` |
| 源码研究链审阅 | `source_audit/SOURCE_AUDIT.zh-CN.md` |
| 完整控制推导与有限规范 | `portfolio_math/CONTROL_AND_SAFE_IMPROVEMENT.md`、`FINITE_NDU_PORTFOLIO_SPEC.md` |
| 时间信用证明与真实梯度回执 | `portfolio_math/TEMPORAL_CREDIT_IDENTIFIABILITY.md`、`TEMPORAL_CREDIT_RESULT_REVIEW.json` |
| CE 参考实现、测试与独立漏洞复核 | `portfolio_math/ce_confidence_reference.py`、`test_ce_confidence_reference.py`；`source_audit/CE_REFERENCE_REVIEW_AFTER_FIX.json` |
| 旧 10,240 请求的独立数值复算 | `research/portfolio_control_v5/results/online_reanalysis.json`、同名 CSV/PNG |
| 实际 Colab structural 结果 | `runtime/STRUCTURAL_V2_RESULT.json` |
| 完整 proper 云资格 | `runtime/PROPER_COLAB_QUALIFICATION_V2_VERIFIED.json` |
| 新 NDU training source | `experiments/sampled_ndu_training/source_v2/SOURCE_MANIFEST.json` |
| 新 NDU worker 独立审查 | `portfolio_math/SAMPLED_NDU_WORKER_CODE_REVIEW.json` |

本报告中的“通过”只指对应范围实际运行或证明完成。provider 外层状态成功不代表内部实验成功；必须检查科学结果、退出码、完整人口和归档。提交状态不明的云任务只按原身份核实，不换 key 重复投递。没有创建每小时续研任务，也没有用计划列表替代本轮实际工作。

## 9. 原始资料

- [固定主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)
- [主线 multimodal stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/multimodal_stem.rs)
- [主线 Bellman world model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-bellman-operator/src/world_model.rs)
- [Joint V3 原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18dac3ccd30317893ad922792c12400390522f00/experiments/multimodal_output_portfolio/joint_hepta_20261029/v3/RESULTS.zh-CN.md)
- [Generation V4 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6c18cec8c56260d633de5a6adf321de2a4e3d4/qualification/ndu-generation-v4-20261108/README.zh.md)
- [本轮 forecast 修复提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/00af0e243e66a46dba12f0095eeb618d608671c2)
- Merton (1971), [Optimum Consumption and Portfolio Rules in a Continuous-Time Model](https://www.sfu.ca/~kkasa/Merton_71.pdf)：动态财富配置的特定模型。
- Duffie and Epstein (1992), [Stochastic Differential Utility](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)：递归效用的连续时间基础。
- Maurer and Pontil (2009), [Empirical Bernstein Bounds and Sample Variance Penalization](https://www.learningtheory.org/colt2009/papers/012.pdf)：本报告明确前提下的经验方差界来源。
- [Transfusion, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html)：离散语言与连续模态目标在同一生成模型中结合的相关实现，不能替代 Hepta 的实证。
- [Score as Action, ICML 2025](https://proceedings.mlr.press/v267/zhao25f.html)、[相关生成控制研究, ICML 2025](https://proceedings.mlr.press/v267/han25g.html)：将生成过程视为控制对象的相关原始研究；它们的假设与结果不自动覆盖本仓 NDU。



## 10. 历史未闭合项与外部阻塞（02:58 UTC 快照，后续进展见第 11 节）

新的训练 worker 首版保存了 PyTorch 的 `TorchVersion` 版本对象，严格 `weights_only=True` 恢复器会拒绝。根审计已在真实 Torch 2.10 环境复现；修订版将三种版本字段规范为普通字符串，保留严格加载。新源清单为 `c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55`，85 个被清单声明文件及清单自身；全部文件再次逐 SHA 核对一致。旧 `6f33707e…` 源保持原样，不能用它的资格替代新版本。新版本仍需完整 160 请求与 16 次 checkpoint 恢复回执。

同时观察到 ROG 的 USB4、Wi-Fi、Tailscale 三条 SSH 连接失联；Kaggle 两个原始提交的查询权限返回 `kernels.get` 403。未将不可见认定为未执行，也没有换 request key 重投。其余已提交任务继续按原身份核查，备用已配置主机入口正在检查。49 包扩大测试尚无完整回执；本报告只确认四核心 447 项和 worker 126 项通过。

完整 blocker 台账位于 `BLOCKERS.json`。当前最直接的完成依赖是：恢复原任务查询/收集能力；完成新源的全量资格；执行 32 个完整训练端点；再完成 28,224 selection、46,080 DEV 和 2,880 gradient 诊断。只有之后才能讨论这轮训练是否真正改善动态控制。全模态自然语义、规模效率和一般全局最优仍有独立的证明与实证义务。

这个工作快照未达到连续 20 小时，也未宣称所有原目标 blocker 已关闭。已完成工作保留为具体推导、代码、提交、真实实验与完整结果身份；没有创建每小时续研任务。

## 11. 实际训练、精确控制参考与历史推进快照（03:40 UTC，后续见第 12 节）

本节时间为 2026-12-07 22:40 America/New_York。ROG 已恢复可访问；Colab/Kaggle 的部分原任务仍有权限或结果观察问题。云计算优先的实际尝试与失败记录保留，新的 NDU 资格和训练使用 ROG 上的 CPU float64、单进程单线程配置，并非 GPU 训练。

### 11.1 已完成的真实执行与档案验收

| 工作 | 实际完成 | 独立核查和范围 |
|---|---:|---|
| NDU 训练资格 | 63 项组件测试、160 请求、32 更新、16 次严格恢复 | 24 次联合标量/分组梯度比较；32 个批次的 generator→actor 动作路径非零；640 个媒体逐 SHA 核验 |
| NDU 全部正式训练 | 32 runs、1,024 更新、5,120 成功请求 | 8 份完整档案共 2,889,633,139 字节；53,031 个常规文件；20,480 个媒体全部与轨迹对应 |
| 评估资格 | 196 SELECTION + 32 DEV + 20 GRADIENT = 248 请求 | 6 项分析合同测试、4 个安全模型恢复、真实 raw-core Gram 重建；49,698,341 字节档案、2,344 文件、992 媒体完整验证 |
| 正式模型注册表 | 4 个初始模型 + 32 个训练后模型 | 完整有序人口和 checkpoint 身份已绑定；注册表 SHA256 `44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799` |

训练源码固定为 `c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55`；评估源码固定为 `b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8`。后者完整继承前者的 85 个文件，独立增加评估模块。训练资格结果 SHA256 为 `2c53e5e96e56905406ffa3a57b8fa2423e1f869672f1a88021ebc4dcba125ddd`，评估资格为 `47eb89073c52c5bd752e80e35e1cf7caf1f9d01228987bf33ab5551514d03e57`，训练集合为 `60b0895284655d9bf70984c439ad8abfd27ce097b4be8d97fc5b4d0715882033`。

一次旧媒体后缀计数漏计了 PNG/GIF，根审计发现后重新按每条轨迹的四模态引用核验，得到 160×4=640；旧计数和更正回执均保留。这没有改变文件内容或科学结果。原始大档案在执行主机完整保留和校验，随报告提供的是可追溯清单与核验回执，不冒称把约 3 GB 原始训练档案嵌入了报告附件。

研究实现已发布至独立分支 [research/ndu-joint-training-20261207-456586](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-joint-training-20261207-456586/experiments/multimodal_output_portfolio/ndu_training_20261207)。源代码首提交为 `a00b0acb4efe1dcb77c644d3d9c41e3d800ca3be`，只向固定 main 增加独立研究目录，没有把研究代码并入生产主线。

### 11.2 完成训练不等于效果成立：正式评估继续

正式人口固定为 28,224 SELECTION、46,080 DEV 和 2,880 梯度请求。SELECTION 在预声明来源上为每个模型选择强固定计划；完整结果冻结后才允许绑定该选择进入 DEV。梯度诊断不更新参数，用同一实际批次比较原始 score 与文字 Rao–Blackwell 梯度，并保留核心原始向量以重建 Gram。各集合不因初步结果而删减、换 seed 或更换强基线。

调度采用同一完整科学身份对应的不可重领 claim，并在启动科学子进程前持久化 claim、输入身份及真实资源限额检查。它保证该 claim 下最多启动一次子进程；崩溃可能造成零次完成，因此不能称为自动保证 exactly-once 成功。运输请求结果不明时保留其历史未知状态；后续入口仍指向同一 claim，不能通过换请求身份重复科学样本。CPU 配额、4 GiB 内存上限与 nice 值在真实 cgroup 中读取并验证。服务积分风险为主指标，主机并发环境下记录的物理成本属于另行报告的观察量，不冒称隔离硬件的因果比较。

独立资格审计发现，两种 joint-risk 臂的 16 个 generator 更新全部触发梯度范数 5 的裁剪；首批原始范数约 2,756–2,889。该结论仅属于资格批次，正式 1,024 次更新的逐批审查仍在进行。它提示必须把原始估计器、裁剪后的优化过程和最终 DEV 收益分开。当前不能据训练成功就说动态策略已胜过强固定策略，也不能把裁剪 Adam 更新称为无偏梯度估计。

当前目标仍是注册的 `M + 0.05 A`。对于 `Z=E exp(−eta R)`，有 `∇(M+0.05A)=Z[−∇CE+(0.05/Z)∇A]`，因此它的 CE 相对 anchor 权重随 Z 改变。没有预声明的 anchor 容忍阈值、对偶变量优化和可行性验证，就不能把这个实验称为已解出 `min M subject to A≤tau`；更不能据此关闭用户所要求的一般受约束全局优化问题。

### 11.3 已从公式推进到可检查的有限最优控制

新增 Bellman 参考在同一随机转移中保留收益、资源成本和后继状态，并进行逐结果预算守卫。二进制浮点实现与全部 81 个微型策略的完整历史枚举一致；独立手算回报律和高精度 Decimal 核查的最大差约 `1.11e−16`。它也复现了同收益/成本边缘分布但不同耦合导致不同 CE 的反例，说明将世界模型压缩为若干均值会丢失本问题所需的信息。

另一个格点实现把收益单位设为 `log(2)/eta`，使所有指数矩恰为有理数；策略排序只使用整数与 Fraction。独立核验不调用参考 solver：81 个策略的全部矩逐项严格相等，最优矩为 `1/16`。在明确设计的两模态、付费观察任务中，动态策略矩为 `1/128`，52 个完整静态计划的最佳矩为 `4103/2048`。固定 eta 下矩越小，CE 越高，所以这是付费条件控制能够改进联合交付的严格有限例证。它是人为设计的数学模型，没有产生神经模型请求，也不表示当前 Hepta 已达到这个收益。

连续理论补上了 jump 与 reset 的区别。对补偿跳跃 BSDE，精确 entropic driver 包含 `−(1/eta)∫[exp(−eta K)−1+eta K]ν`；Brownian 首次触边后的强制 reset 一般不能替换成 Poisson 强度。真正内生的触发/停止边界需要含真实 reset 费用、联合后继和耗时的干预算子与 QVI。当前间隔末 reset 核首先是一个离散模型；其连续 hybrid 极限、非爆炸、值/梯度收敛及全局验证还没有被上述离散实验自动证明。完整推导见 `HEPTA_JUMP_RESET_QVI_SPEC.md`。

### 11.4 仍需闭合的实质距离

最近的实证门槛是完整策略选择、DEV 与无裁剪梯度诊断；其后应根据实际差距继续定位生成器、动作策略、信用分配、目标权重和状态信息的问题。自然语义数据与可扩展 codec、长时序学习、GPU/批量化资格、真实物理成本风险和 deadline、原生生产链的状态/输出/费用原子恢复，都有独立的未完成工作。有限参考解决了严格定义与可验证小模型的部分问题，不能将一般神经训练的全局最优、全部工程障碍或连续 20 小时要求宣布完成。没有创建每小时续研自动化。

## 12. 完整正式结果与下一轮具体推进（04:50 UTC）

本节对应 2026-12-07 23:50 America/New_York。原研究的完整执行、收集和独立数值复算已经完成；这关闭的是实验执行与可复核性障碍，性能目标仍未达到。新的工作根据这些结果展开，不将同一 DEV 反复改名为独立确认数据。

### 12.1 全部人口完成，强基线选择与 DEV 严格分开

| 集合 | 完整人口 | 实际验收 |
|---|---:|---|
| TRAIN | 32 runs；1,024 更新；5,120 请求 | 所有请求成功并进入完整批次提交；32 个最终 checkpoint、逐批 history 与参数身份独立一致 |
| SELECTION | 28,224 请求 | 36 模型 × 49 计划 × 8 来源 × 2 draws；按 5 个预算得到 180 个冻结选择；完整 argmin 与 tie-break 独立复算 |
| DEV | 46,080 请求 | 36 模型 × 16 来源 × 4 draws × 5 预算 × 4 策略；无失败行丢弃 |
| 原 GRADIENT | 2,880 请求 | 36 快照 × 16 批 × 5 预算；零更新，完整 score/text-RB/anchor 比较 |

选择文件 SHA256 为 `258c1ad8e9104f1c2c1fc57c14f7e8d6edb5474265944964794279ad0d0e25a0`，DEV 结果为 `44af49691408cb39d204d9fa88f93d847c5d97ba9155208d482d12ac928ab098`。DEV 源数据的独立审查核对了全部 46,080 个唯一 case、固定来源/随机种子/顺序、11,520 次固定策略执行与相应冻结选择、全部模型端点；从原始回报重建 4,608 个来源指数矩、288 个总体 CE 和 1,440 个分预算 CE。最大浮点差为约 `2.22e−16`。

另一项不导入原 analyzer 的复算检查了 104 个预声明 contrasts 的两项指标，覆盖 208 个差值和 416 个名义区间端点；差值与原结果相同，区间最大差约 `3.28e−16`。所有预算先按注册人口平均指数矩，再取一次 log；没有用平均分预算 CE 替代注册目标。

评估原始证据的 57 份完整归档共 1,849,990,846 字节，640,501 个文件逐 member 读回 SHA 验证通过，在 ROG 保留。随报告提供完整统计与可追溯回执，不把它说成全部大档已经下载或嵌入附件。独立审查见 `experiments/sampled_ndu_training/evidence/development_independent_review_v1/`，完整归档回执见 `runtime/complete_evaluation_archives/`。完整正式研究证据已追加到同一研究分支，提交 `b596ab94e80ed343b9df2e8ffff857ba5dc89b05`；261 个远端 blobs 的 SHA/mode/size 全部一致，原科学源零改动，没有 merge。

### 12.2 性能结果：训练成功，动态强基线目标未成功

以下都以预声明的 service-only CE 为主指标，CE 越高越好。区间为 16 个来源簇、2,000 次配对 bootstrap 的名义 95% 区间；没有多重比较校正，也不覆盖重新训练的种子不确定性。

| 比较 | 正向点估计 | 负向点估计 | 名义区间全正 / 全负 / 跨零 | 差值中位数 |
|---|---:|---:|---:|---:|
| dynamic − 强固定，32 个训练后模型 | 0 | 32 | 0 / 28 / 4 | −0.00906344 |
| dynamic − STOP0，32 个训练后模型 | 24 | 8 | 15 / 0 / 17 | +0.00368417 |
| joint score − anchor-only，8 个配对训练比较 | 4 | 4 | 3 / 3 / 2 | +0.00007370 |
| joint text RB − anchor-only，8 个配对训练比较 | 3 | 5 | 2 / 3 / 3 | −0.00143934 |

所有 32 个 dynamic 相对强固定的 CE 差值都在 `−0.02214438` 至 `−0.00202410` 之间。作为后验描述，直接使用 greedy 动作的 32 个端点中也有 31 个低于强固定点估计；因此不能仅把差距归因于随机动作采样。

训练种子反转很明显。Hepta-29 的 joint text RB 相对 anchor-only，在训练 seed 2026120701 为 `+0.01105433`，名义区间 `[+0.00371336,+0.01816235]`；在 2026120702 为 `−0.01137014`，区间 `[−0.01674729,−0.00635952]`。Joint score 也有同方向反转。不能选择其中一个种子作为“训练有效”的结论，也不能把来源 bootstrap 的窄区间误读成跨训练种子的稳定性。

比较图为 `research/portfolio_control_v5/results/registered_dev_comparisons.png`；所有 32 个端点和全部预声明比较都进入图或附表。图只重用已独立复算的结果，没有新请求、没有新增 bootstrap 搜索。

这些结果支持继续改进训练与控制方法，并没有否定“条件动态控制可能有价值”的数学命题。它们否定的是更具体的当前效果主张：这份 32-update、CPU float64、小型合成恢复任务上的训练，还不能称为已经得到优于强固定计划的 output portfolio。

### 12.3 梯度与 Hepta 实际执行机制

正式训练的两种 joint 臂各有 256 个 generator 更新，512/512 的原始 generator 梯度范数都超过注册裁剪阈值 5。Joint score 的原始范数中位数约 131.20，joint text RB 约 45.86。资格批次中的现象因此已在完整正式人口中得到确认。范数和裁剪因子不能直接换算成 Adam 参数更新大小；Adam 的一阶、二阶矩会改变缩放关系，尤其不能据此直接断言某臂“没有学到”。

在另外冻结的 36 个快照上，独立审查重算全部 144 个 48×48 Gram 矩阵和 288 组两目标统计。32 个训练后模型的 generator risk-only 经验离散度，text RB / score 比率全部小于 1，中位数 `0.128404`，范围约 `[0.104895,0.195315]`。四个初始模型的比率约为 1，不能把训练后结果推广到所有状态。这里每快照只有 16 个实际批次；它是有限样本离散度描述，不是总体方差优势证明。两估计器经验平均梯度的余弦中位数约 `0.429693`，也提醒不能把更小离散度自动解释成已经准确找到真实梯度。

对 5,120 条训练轨迹的独立动作计数与核心执行记录完全一致。四个臂每臂 1,280 个请求，内容核心推进 0/1/2/3 次分别为：

| 训练臂 | 0 次 | 1 次 | 2 次 | 3 次 |
|---|---:|---:|---:|---:|
| joint score | 565 | 434 | 176 | 105 |
| joint text RB | 592 | 427 | 169 | 92 |
| actor risk + anchor | 592 | 427 | 169 | 92 |
| anchor-only | 343 | 342 | 343 | 252 |

零次核心推进仍然会从 encoder 初态解码并交付四模态，不是无输出。全部 32 个训练端点的七个 Hepta 时序参数族都有数值变化，但部分 decay 变化小至约 `10^−10`；这不能作为显著能力收益或统计可辨识的证据。

固定 shared-only 的终端输出目标至少三步才给 decay 提供分布信用；当前 full_public 动态 actor 又能读取内部 adaptation 状态，所以两步后的后续动作概率可能已有 decay 信用。二者的条件不同，不能把固定计划的三步结论直接套到动态策略上。

### 12.4 媒体控制变量：同一真实目标的新梯度估计

新源码 `fffcae7b6ed47631e2c434e3da9b55069cc522b5592cc15d6706a8951b49f78d` 完整继承原 b950 评估源的 95 个文件，增加独立媒体控制变量与重放模块。它使用实际已实现的 Gaussian 原始媒体样本，保持 canonical codec、文字 RB、实际服务风险、原模型、历史 baseline 和原随机流身份不变。连续 proxy 只进入控制变量；没有把真实离散/量化媒体效用换成光滑代理目标。

若 F 是 canonical 文字 RB 风险、C 是同一原始媒体样本的光滑 proxy、L_prefix 为原动作和核心 score、L_media 为固定 sigma 的媒体 Gaussian score，则固定系数 lambda 的一阶 surrogate 包含：

```text
F - lambda*C_fixed + lambda*C_linked
 + stopgrad(F-b) * L_prefix
 + stopgrad(F-lambda*C_fixed-(1-lambda)*b) * L_media.
```

本次预先固定 `lambda=1`，不从这批结果选择最优系数。对完整前缀条件化后，Gaussian 分部积分使 proxy 的 score 与 transport 贡献相抵，从而保持理想律下原目标梯度；前缀 score 仍乘 F−b，不能错误地改成 F−C。sigma 当前是固定的 0.035；若未来学习 sigma，还需加入对应 transport 导数。这个推导要求可积性与交换条件，不声称有限精度完全无偏，也不保证方差一定下降。

独立标量 Gaussian/量化 codec 例子将候选估计器的积分均值与解析 CDF 边界导数比较，最大差约 `1.73e−17`，并区分多种错误的 score/transport 写法。这是数学实现见证，不是实际大模型收益。

实际资格已分别在 Colab 与 ROG 完成：每个运行时 5 项测试全过、30 个真实请求、120 个媒体、四个原始祖先核心 Gram 重构、零更新。Colab 是 Python 3.13.18 / Torch 2.14.1、interop 1；ROG 是 Python 3.12.3 / Torch 2.10.0、interop 32。两套资格独立绑定，未让云资格替代不同本地环境。ROG 资格的 320 文件与 34,986,540 字节档案完整验收；云科学结果已核验，完整云档回收仍按原身份继续。

随后对原 36×16×5=2,880 个梯度请求完成全部九片只读重放，零新正式请求、零 optimizer 更新。新 text-RB 参考和 anchor 核心梯度必须逐元素及 None 模式与原保存结果一致；新核心 Gram 从实际向量重建。独立完整 collector 已核查全部 36 快照、576 批次；576 组旧/新参考与 anchor 核心 tensor/None 一致、36 个核心 Gram 重建、144 个参考 Gram 子块比较均通过，分析结果 SHA256 为 `37ca117114a7be04fc648554fb7b65f1829a2baf0a834c78657e785948ad2a5c`。首次 collector 误把旧 weight=0 时未计算的 anchor 标量占位 0 与新实际诊断比较，因此正常拒绝；实际旧结果没有该标量可供独立比较。修正只读 collector 后保留该边界与首次失败，没有修改科学源或重跑请求，也没有放宽真实梯度同一性。完整分组数值已经回收，根审查又独立核对了全部 360 个分组统计、72 个 generator 直和、全部批次 norm 与矩的恒等式，以及 2,880 个 canonical−proxy 残差；没有新增 forward 或 autograd。这个重放是看到旧结果后声明的新估计器诊断，不是独立确认性训练收益；新训练需要自己的固定设计与后续独立评价。

32 个训练后快照的 risk-only 有限样本离散度比率（media CV / text RB）如下：

| 参数组 | 中位数 | 最小值—最大值 |
|---|---:|---:|
| actor | 1.0 | 1.0—1.0 |
| core | 3.82096×10⁻⁴ | 1.00831×10⁻⁴—8.79450×10⁻⁴ |
| emissions | 8.04069×10⁻⁷ | 5.74230×10⁻⁷—1.04649×10⁻⁶ |
| 其他 generator | 2.67099×10⁻⁶ | 1.31593×10⁻⁶—6.50438×10⁻⁶ |
| 完整 generator | 1.62186×10⁻⁶ | 1.03778×10⁻⁶—2.58053×10⁻⁶ |

所有 36 个快照的 core、emissions、其他 generator、完整 generator 比率都小于 1；actor 梯度不变。32 个训练后快照的 512 个批次中，risk-only generator 范数的 CV 中位数为 0.07510、最大值 0.19755；text RB 中位数 58.01566、最大值 121.53307。加上同一个 0.05 anchor 后，CV 最大值为 0.39480；旧 text RB 仍全部超过 5，新 CV 全部低于 5。这里没有真正执行裁剪或 Adam，不能把阈值描述冒称成新训练的优化器轨迹。

数值差距与 proxy 的实际贴近程度一致：2,880 个 canonical−proxy 残差的绝对值中位数为 4.31×10⁻⁶、最大值 2.29×10⁻⁵。但完整 generator 两个经验平均梯度的余弦中位数约为 −0.00778，范围约 [−0.22146,0.16010]；当前没有独立已知的真实高维梯度。故不能因为新方差较小就把新均值叫作真梯度，也不能把这项诊断直接升级为 TEST 收益。图见 `research/portfolio_control_v5/results/media_cv_frozen_diagnostics.png`，独立核验见 `audit/MEDIA_CV_AGGREGATE_INDEPENDENT_REVIEW.json`。


### 12.5 有限最优性与未知概率区间的进一步闭合

新的有限联合核参考显式保留 belief、文字/图片进度、电压、adaptation、event、预算、STOP 和付费 QUERY。22 个可达节点的全部 2,880 个 Markov 策略已由不导入候选 solver 的独立 Fraction 枚举检查，最优指数矩严格为 `71/128`。近似 Q/值的相对 Bellman 残差、拟合残差和动作选择残差分别进入 rho、sigma、lambda；乘积给出可核验的策略 regret ratio 与 CE gap。故证书不仅比较两条计划，也能在这个完整有限控制类中约束距最优的差距。

新增归一化概率区间版本要求每行 `l_i≤p_i≤u_i` 且 `sum p_i=1`，用精确 Fraction 线性规划计算联合结果因子的最小/最大期望。独立审查重新构造全部 22 个节点和 39 个动作区间，枚举概率多面体的所有顶点，逐项核对上下界与 witness；没有调用候选贪心分配算法。

手算三结果例子 `z=(1,8,64)`、`l=(1/4,0,0)`、`u=(1/2,1/2,3/4)` 的可行期望最小 `9/2`、最大 `193/4`；所有 upper 相加是 `7/4`，不能当作概率。Hepta-like 例子把 root 内容动作 hit 概率放宽到 `[3/4,7/8]` 后，完整 QUERY 候选矩仍为 `71/128`，baseline 区间为 `[1535/2048,991/1024]`。残差给出的候选上界 `8165/11712` 仍低于 baseline 下界，故付 QUERY 费用前的选择对整个声明区间成立。

上述保证对固定 robust-admissible 控制族、并且真实联合核属于声明区间时成立。它没有证明真实神经核的所有状态/动作同时落在估计区间，也没有覆盖未知状态抽象误差、未建模失败或连续 hybrid 极限。经验频率需要额外的共同覆盖论证，不能自行升级为这种集合包含证书。

### 12.6 继续推进的具体工作

下一项时序训练比较正在独立目录实现，计划比较 H1/U24、H3/U24 与 H1/U72。三组都使用同一组 24 个来源的完整 15 输入 mask；第三组重复来源但使用新 owned 随机流。H3/U24 与 H1/U72 只匹配核心转移次数，不匹配 decoder 调用、优化步数或所有物理计算量。四祖先、两个新训练种子、三个条件共 24 个端点；初始与最终模型均将在新的来源上按 H1/H3 两种推理长度评价。该设计仍需源代码审查、封源和实际资格，不把方案写成已经运行的实验。

其目的在于区分：多步确实接通时序信用；接通后参数确实被训练；被训练后在同一独立条件任务上是否有收益。这项 proper-fitting 比较不训练动态动作策略，不等于 NDU 输出组合收益，也不替代真实自然语义、规模效率和生产集成。原负结果继续保留，后续改进必须重新对照强固定策略与完整费用。此快照仍没有达到连续 20 小时，也没有创建每小时续研自动化；原目标所有 blocker 尚未宣称闭合。


## 13. 2026-12-08 06 时前后的连续推进快照

### 13.1 扩大原生测试与确切环境失败

固定 main 的49个Hepta包已用默认features及仓库 `just test` 完整执行。实际3,577项中3,572通过、5失败，另28项跳过；此前447核心和126worker是重叠子集，不再次相加。原日志SHA为 `eafa899195d0d417db9e6434de51c6f9177a172e8e3964389c96e6fca25a5dbc`，结果回执SHA为 `9a8e72a33e420013329fe172a3fea5fd53d0edceff2a109c7db8bfa9e9c569d6`。新隔离nextest为0.9.152，不据此追认旧测试runner版本。

三个agentd持久化测试返回SQLite778/IOERR_WRITE，两个supervisor真实配对子进程测试返回os122。源码定位到两个共享fixture硬编码 `/tmp`，因此本次已设置的短可写TMPDIR无效。独立小文件/SQLite WAL见证在自己的新/tmp目录复现写入errno122及778，同程序在指定home目录完成128KiB写入和WAL提交。这个证据支持环境/fixture路径原因；原失败仍保留，最小短路径override修复和五项定向验证继续进行，没有把整个3577人口算成通过。

### 13.2 新控制变量训练进入真实执行

新训练源为 `d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09`，110声明文件加manifest共111，101祖先文件逐字节不变；新协议canonical SHA为 `5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4`。根代码审查覆盖完整梯度、None/Adam、严格checkpoint、固定原36端点、新鲜SELECTION、实际选出的TEST comparator、全部媒体/核心/费用读回与来源bootstrap。

同源ROG实际资格完成274请求、1,096媒体和420核心轨迹；资格结果SHA为 `32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f`。完整归档2611常规文件、275,206,762解包字节均独立读回校验。资格执行约34.65秒、子进程峰值约487MiB；这些不是正式训练耗时。正式8run每个32更新/160请求已按原顺序固定唯一执行owner，先运行一个完整端点测时。正式新TRAIN1280、SELECTION34496、TEST56320共92096请求；此快照尚不能声称完成或有训练收益。

原media-CV只读重放完整ROG档也已独立验收：1812文件、原始256,360,693字节，归档177,021,297字节，SHA `96848dc37b69bda7fb099ae03d6f5f6720a6f8de16b3d343cd47f43229885f53`。原Colab资格科学结果保留，但其大分片取回仍有未闭合项。

### 13.3 部分可观测控制的新增精确结果

风险加权belief与普通posterior承担不同职责：前者计算指数目标，后者预测实际观察和约束短缺。新有限证明严格按实际观察合并隐藏结果，再选择后续动作；动态约束预算用普通观察概率，风险continuation用未归一化指数权重。对偶系数沿可见分支更新为 `lambda_child=lambda*p/ell`。一般隐藏reward不能直接进入运行时决策。

精确例子验证8节点、60个完整节点策略树、108条对偶不等式、20观察分支。硬预算3、短缺cap1/4时完整可观察策略最优指数矩9/8，仅保留普通belief的受限策略为5/4；非法免费oracle会给出5/8，但明确不在可行类。全部实际累计收益可见时风险belief退化为普通belief，因此不把反例强加到当前已结算服务费用profile。完整推导与独立验证见 `OBSERVABLE_RISK_BUDGET_PROOF.zh-CN.md` 及相应代码/JSON；这些是有限数学结果，零神经请求/零更新。

### 13.4 临时工作区异常与恢复边界

持续工作中四个进程共同观察到临时工作区旧文件非预期消失，原因尚未确定；没有任何参与进程报告执行删除。已从保存的v2证据包恢复167个manifest文件，每项字节数和SHA均匹配，并从远端/已保留传输恢复d78全部111源及temporal完整61候选源。旧实验ROG原档、原生测试日志和GitHub研究提交仍在，因此没有因此重跑任何已完成科学请求。

最近两个尚未进入保存包的constrained-LP和动态预算原本地文件无法保证逐字节恢复。它们此前已有精确运行和peer审查记录，但后续可执行重建将明确标为新版本，并重新独立验证，不冒称原hash仍对应现存文件。这个边界保留在恢复回执中。此快照仍没有达到连续20小时，也没有创建每小时自动化，全部原目标blocker尚未全部关闭。

## 14. 新训练完成、约束证明重建与旧负结果分解

本节记录 2026-12-08 06:30 UTC 前后（America/New_York 01:30）的实际状态。后续任务继续推进；这里列出的待完成项不改写成已完成。

### 14.1 八个媒体控制变量端点已完成

封存 d78 源下的四祖先、两个既定训练种子全部完成，共 256 次更新、1,280 个请求。完整端点归档已经独立验收；模型、checkpoint、baseline 历史和更新链均有固定身份。独立算术审查重算了全部 256 次实际服务 CE、两组裁剪公式和 1,280 个 canonical−proxy 残差。

| 实际训练量 | 结果 |
|---|---:|
| Generator 原始梯度范数中位数 | 0.1003964738 |
| Generator 最大范数 | 4.5372086623 |
| Generator 超过裁剪阈值 5 的更新 | 0 / 256 |
| Actor 超过阈值的更新 | 4 / 256 |
| 实际 canonical−proxy 最大绝对差 | 2.1890945×10⁻⁵ |

这是新训练的实际轨迹，已经不同于前一节只读重放中的“假如裁剪”诊断。它仍不能被解释成效果提升：训练后参数、状态分布和 Adam 历史均已改变，原训练与新训练的梯度尺度比较并不是相同参数点的方差因果实验。正式训练没有重复资格中的 live-generator-path 和 shared-scalar-autograd 专用诊断；相应字段为 None，不将这些额外检查虚构成做过 256 次。实际资格承担该检查，完整正式更新账承担本次训练计数和数值核验。

44 模型注册表已经严格导出，SHA256 为 `1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8`。其中原 36 个描述、顺序、packet 身份和 provenance 完整不变，另加八个新端点。新的 SELECTION 共 34,496 请求，划分为 16×2,156；之后 TEST 为 32×1,760=56,320 请求。TEST 必须绑定实际选出的完整新选择结果；没有用临时 candidate 0 替代强固定 comparator。

根审查在派发 guard 中发现 TEST 错读 selection 身份字段层级的问题，修正为复用已封存分析模块的 `validate_selection`，同时验证 binding、完整模型人口、49 候选和最小值选择。v1 与修正记录均保留；d78 科学源、协议、模型与样本人口没有变化。v2 guard SHA 为 `a588ba8f0e1a9b59d74a5122b82d1c371a310fb3f57875d70ca8e9f66036f386`。真实预检查使用已获资格的 Python 与 NumPy 2.2.6，确认 1 CPU、4 GiB、nice 10、111 源文件、44 packets 和首片实际请求身份；预检查零 claim、零子进程、零科学请求。正式 SELECTION 已据此获准派发，尚无 TEST 收益结论。

实现、原冻结重放的完整分析及资格证据已发布到 [media-CV 研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-media-cv-20261207-456586)，commit `e6718fb6a2f7fbd9563c3d102db1a91fff47e108`。根审计从 Git API 独立核对了 256 个 bundle 文件的路径、mode、size 与 Git blob SHA；没有 merge，也没有用该提交冒称新的 TEST 已成功。

### 14.2 旧 DEV 为什么落后：精确描述性分解

另一个只读诊断使用原来已完整验收的 46,080 条 DEV 记录，没有新 forward、autograd、更新或 TEST。它对每个模型和策略计算：

`CE(net) = mean(quality) − mean(service cost) − [mean(net) − CE(net)]`。

方括号是该净收益律的 entropic 风险溢价，包含质量与费用的联合尾部；不是只保留方差的二阶近似。全部差值恒等式最大浮点误差为 `2.34×10⁻¹⁶`。以下为 32 个训练后端点差值的算术平均，不能解释成把 32 个模型混合后重新计算的 CE：

| dynamic − 该模型已选强固定 | 平均贡献 |
|---|---:|
| 净服务 CE 差值 | −0.0105712568 |
| 平均输出质量差值 | −0.0090664406 |
| 负的平均费用差值 | −0.0001595215 |
| 负的风险溢价差值 | −0.0013452947 |

后三项相加等于第一项。32 个端点中，31 个平均质量更低，28 个风险溢价贡献更差；费用贡献正负各 16 个。因此当前负结果主要涉及输出质量及风险，而不能靠“动态策略只是多花费用”解释。

预算 65 时所有策略只能立即交付，差值为零。预算 90 时，每个训练后模型的固定策略都是 `text → stop`；合计 2,048 条动态路径中，328 条立即 STOP，其余一次内容推进分散于 text 563、image 534、video 343、audio 280。预算 115 时，动态路径中出现大量 `shared → stop`、`verify → stop`，而固定策略常用两次 text 或 text→image。它们是已发生路径的后验描述；不能从这些计数直接推出修改动作一定提高未来收益，也不能据此重选已经完成的 TEST 或报告新的显著性。

完整描述结果为 `results/original_dev_policy_gap_descriptive.json`，SHA256 `7f2afa6cd0cf7d7043f6c2510437bd1071edecd44f8a10cda46462284003e261`。下一步控制改进需要区分：可由当前信息证明的支配动作、状态表示不足、策略学习不足，以及固定计划本身的优势。任何新控制改进都应使用新封存协议和独立评价。

### 14.3 真正的约束最优问题已完成新版本独立重建

丢失的最新 LP/动态预算工件已明确重建为 v2，重新实际运行，并由不同内核实现独立复核。没有冒用旧 v1 字节身份。新结果 SHA256 为 `4d9254b8a6d9193ae5240252f4a61a38015cc308c721be871f84c4347c0d00db`。

该有限模型的终端短缺指示 A 表示文字和图片联合任务未完成，不是神经训练中名为 anchor 的拟合损失。目标为最小化 `Z=E exp(−eta R)`，约束 `E[A]≤tau`，并对每条路径实施硬服务预算 3。完整 2,880 个 Markov 策略的逐路径概率、净收益、费用、终端状态和短缺均被独立 Fraction 内核重建。

两个支撑策略是 Q 与 T：Q 的 `(Z,A)=(71/128,1)`；T 的 `(Z,A)=(183/256,11/32)`。当 `11/32≤tau≤1`，令 `q=1−tau`，最优预先公开策略币给予 T 的概率为 `32q/21`，最优值是 `71/128+(41/168)q`。在 `tau=1/2` 时，T/Q 权重为 16/21、5/21，最优矩为 `1819/2688`，期望服务费用为 `61/21`，每条路径仍不超过 3。

候选与独立验证共同检查五个可行 cap、一个不可行 cap、14,400 条对偶不等式及零对偶间隙。固定的 `M+0.05A` 标量目标却有 64 个最小化策略全部 A=1，因而违反 cap=1/2。这给出具体反例：固定正则化权重不能替代真正的约束、对偶求解和可行性证书。

进一步枚举完整可见历史的策略树，检查 22 节点、77 个节点策略树、43 个根策略树和 120 条支撑不等式；有限例子的动态软预算可由初始 cap 沿实际可见结果递推，并与该模型的最优前沿一致。这个枚举范围与原 2,880 个 Markov 表范围各自说明，不能据例子宣称两种控制类在一般问题中总相同。证明、候选实现、独立实现和审查分别保存在 `CONSTRAINED_DYNAMIC_PORTFOLIO_V2.zh-CN.md` 及对应 v2 文件中。

### 14.4 部分可观测推导的两处重要限定已修正

普通 posterior `pi` 预测真实观察概率 p；按过去指数收益加权的 posterior `q` 产生风险 continuation 权重 ell。动态短缺预算使用 p，目标使用 ell，对偶递推是 `lambda_child=lambda*p/ell`。这两个状态通常不可合并。

交叉审查进一步明确：即使当前一步收益 r 已经可见，只要更早收益仍隐藏，就仍可能有 `p_q≠p_pi`。此时 `ell=exp(−eta r)*p_q`，正确递推为 `lambda_child=lambda*exp(eta r)*p_pi/p_q`；只有两种观察预测相同，例如 q=pi，才可省略 likelihood ratio。有限例子中，同一个确定当前费用分支会得到两个不同因子 5/4、5/16，而不是一律 1/2。修正的是文字中的过度简化，候选程序始终使用完整 p/ell，精确结果未变。

策略随机化也必须写清信息时点。新策略币抽样前的软预算约束是 ex ante；抽样后可以落到不同条件预算，不能要求每个分支都继续小于抽样前的同一个 cap。正确递推先从 `b_before` 分配各动作币后的 `b_action`，再分配真实观察后的子预算，并在各自条件信息上验证期望约束。新策略币必须在已知历史条件下独立于隐藏状态、隐藏过去收益及环境新随机性。

最终文档 SHA 为 `f99657d5f25de8bd16267d49c7dd98cef398bf3429a258ff28df2b064f8e5b92`，独立交叉审查见 `OBSERVABLE_RISK_BUDGET_FINAL_PEER_REVIEW.json`。该结论只针对有限、正指数因子和给定 joint kernel。当前服务 profile 的实际过去费用全部可见时 q=pi，不能把隐藏收益例子当作当前服务实现已存在的缺陷。一般非 entropic NDU 也不能自动用这两个 belief 压缩。

### 14.5 多步训练与原生失败继续处理

多步 proper-fitting 源、协议、初始输入和审查已经封存。源 SHA 为 `584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145`；协议 canonical SHA 为 `9774fdd75a5a1df8a15e49408fe72119c4b66e3283ee54c0cf4fcf0b7fa7e7a5`，pretty-file SHA 是另一个明确字段，不能互换。独立 [temporal 研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-temporal-fitting-20261208-456586) 的 commit 为 `7047a01fba128d9ce5b5b3002ea5a397629217e5`；80 个 bundle 文件已由根审计逐 Git blob 核验。六项纯分析测试实跑通过，不能代替 52 项实际 Torch 资格及四祖先端到端资格。

正常授权的 Colab tests 请求已经实际提交；原执行客户端在 760 秒达到 deadline，尚未取得科学完成回执。客户端超时不能证明远端没有执行，因此继续调和同一个原 request，不用新 key 重复原任务。若另建立 ROG 的五块资格，会独立绑定实际环境，不能借用未知云资格。24 个正式训练端点在全资格闭合前不计作启动或完成。

原生测试的短 socket 根目录修复只改变两个 fixture，未改生产代码或断言。新的隔离编译成功后，三个 agentd 测试最终通过，其中一个有一次 retry；原 SQLite778/os122 不再出现。两个 supervisor 测试则在 nextest 的 60 秒 deadline 下超时，不能把五项算成全过。仓库 runner 的实际 nextest help 确认 `-j` 是 `--test-threads` 的短选项；前次命令的 `-j 2` 覆盖了环境变量，因此两测试实际并发。Cargo 编译并发应另用 `CARGO_BUILD_JOBS`。后续只对这两个失败显式使用 `--test-threads 1`，保持原 watchdog 和源码，保留原超时和重试历史。

原 Kaggle ordinary 六个完成端点的全 catalog adapter 仍因 PAGE_LIMIT 拒绝。新的只读恢复入口保留现有账号、私有源、kernel/version 身份检查，仅请求已知原单文件；实际 header 确认 manifest 为 12,434,188 字节，因此另设有界 16 MiB、150,000 条元数据入口进行审查，不修改原 adapter。随后也只允许预先列出的九个结果文件，不下载原始整棵工作树，不新建 notebook/version，也不重跑科学请求。这个子集恢复不能冒称原全 catalog 验收成功。

本快照仍有实质待办：新控制收益、完整多步学习收益、未知真实联合核的可认证覆盖、一般 NDU 训练与约束解、物理风险/时间模型、自然语义规模化、GPU 路径以及生产原子提交。没有设置每小时续研任务，没有把这些待办涂成已关闭，也没有宣称连续 20 小时已完成。

## 15. 独立选择完成、非指数型递归控制与真实支配动作验证

本节记录 2026-12-08 07:35 UTC 前后（America/New_York 02:35）的连续工作快照。下列计数区分已经完成的资格、已经完成的正式工作和仍在执行的人口。

### 15.1 新控制变量 SELECTION 全量完成，TEST 保持独立

16 个 SELECTION 分片全部完成，实际 34,496 条记录来自 **44 模型×49 个固定计划×8 来源×2 次抽样**。每条选择请求的初始预算均为 190 credit，按固定计划支付实际费用；之后才针对 65、90、115、140、190 五档预算，从可负担计划中选择。不能把这组人口误写成四档预算，也不能把每个候选的最低所需费用误当成选择请求的初始预算。

严格 collector 已重新读取实际媒体、核心文件和费用记录；全部 16 档另作完整成员核验。另一个不调用封存 selector 的独立程序重建全人口、所有 2,156 个模型／候选统计及 220 个预算选择。它用 Decimal 50 位精度重算两个指标的 43,120 项来源矩、均值和 CE，最大缩放差 `1.11e-16`；binary64 最小目标／原索引 tie-break 全部相同，高精度排序也没有改变任何选择。没有删掉失败记录，本次实际失败为零。

新选择结果 SHA256 为 `7aefcdc98886125517dfe1cf00119725944a6e36fa3df9a510ab2077c81f20ff`，完整行 SHA 为 `3c03b292ef31f5d65cb6cd0cf39febe4bebe8036ccff0430ab6a41c79326cfb3`。独立审查 `source_audit/media_cv_selection_v1/REVIEW.json` 的 SHA 为 `4dd1a51b242513778e935f3fd8c9bf02797e69c4b2d422b51648c509b36c5d95`，同时保留全部 2,156 候选和 220 选择的 CSV。

56,320 请求的 TEST 已以这份真实选择结果冻结并进入唯一派发。07:35 的运行记录报告前 12 片、21,120 请求成功且已保留；尚不报告完整 TEST 的收益方向或显著性。选择数据的 CE 不能充当独立 TEST 效果，看到选择结果后也没有更换训练种子、预算、模型或候选人口。

### 15.2 多步学习资格全部完成，进入 24 个正式端点

ROG 独立资格完成 52 项组件测试，无失败、错误或跳过；四祖先分别完成 H1/H3 的一个完整 15-mask、K=4 更新、严格 checkpoint 冷恢复和完整四媒体评价。四祖先部分共有 120 个训练任务／480 路径、120 个评价任务／480 路径，训练和评价各 960 个实际核心转移。加上组件资格，真实媒体共 **2,008 个**。16 次模型、buffer、Adam 与历史冷恢复全部相同。

五个原归档均完整逐成员验收。最终资格 SHA256 为 `c5e87f284fe5ca267090bb6e72a24f330e713c7cb05dbb75735704353a15eaaf`，绑定 CPU float64、PyTorch 2.10.0+cpu、1/1 线程、deterministic=true 的完整 18 字段环境。这个环境与媒体 CV 的 inter-op=32、deterministic=false profile 不相同，不借用后者的资格。原 Colab 请求仍按原 request 调和，远端状态未知，不因客户端 deadline 推断它未执行。

正式设计固定四祖先×两个种子×H1/U24、H3/U24、H1/U72，共 24 个端点。40 个各 24 更新的分块合计 **960 更新、14,400 任务、57,600 粒子路径、80,640 核心转移**。H1/U72 的后两块只有在上一块完整 checkpoint 和原档验收后才可恢复；H1/U24 与 H1/U72 的共同前 24 更新身份必须严格匹配。研究不训练 actor，主要回答多步时序参数接通以后能否在独立条件任务上真正学到东西。

正式派发前的真实 ROG 预检查核对 62 个严格源文件、原输入、完整资格、全部分块和 18 个环境字段，实际限额为 1 CPU、4 GiB、nice 10，零 claim、零科学子进程。八个实际资格更新的最长 wall 为 2.973 秒，乘以 24 为 71.36 秒；这只是确定 520 秒科学 deadline 的测时依据，不是耗时保证。全部 40 个唯一分块已获准正式执行；首块实际 24 更新的科学 wall 为 24.438 秒、含完整归档 26.774 秒。07:35 的运行记录报告九块、216 更新成功且已保留，其余继续；本节不将全部 24 个端点写成已经完成。

正式训练后仍须完成冻结的 28 模型×两种推理长度×16 来源×15 mask×K=4 评价，包含 53,760 路径、215,040 个媒体；H3/U24 与 H1/U72 仅匹配核心转移数，并不匹配更新次数、decoder 成本或全部物理算力。

### 15.3 已有真正非指数型的递归 NDU 参考

新增参考采用正值 harmonic 递归效用：

\[
H_t=(\mathbb E[1/U_{t+1}\mid\mathcal F_t])^{-1},\qquad U_t=i_t+\beta_tH_t,
\]

其中效用严格为正、延续系数非负。该 profile 不等同于恒定 entropic CE，也不是只给旧指数 loss 换名字。原生 `recursive.rs` 的给定路径 FixedQ32 递推与这个实数条件期望控制问题仍有实现与数值语义差别，不宣称逐 bit 等价。

有限已知核中的 80 个 Markov 表、20 个根历史策略树、144 个终端结果及五档短缺约束的 400 条对偶不等式，均由不导入候选 solver 的独立 Fraction 实现复核。付费 QUERY 后按真实观察选择文字／图片的价值为 `7/4`，最佳不查询计划为 `3/2`。在平均短缺 cap `1/8` 下，公开随机策略的最优值为 `21/13`。

进一步的行为随机化证明覆盖这个模型各个可见状态上的完整随机决策类。令 `W=1/U`、b 为普通概率下的短缺预算，其前沿是

\[
W^*(b)=\frac23-\frac8{21}\min(b,\tfrac14),\qquad U^*(b)=1/W^*(b).
\]

关键是本例 QUERY 的即时效用为零，使 `W_QUERY=(8/7) E[W_child]`。因此任意子状态随机行为都能与完整确定策略树混合对应，且同时保持普通短缺与 W。QUERY 即时效用为正时，该变换一般非线性，不能沿用此凸包证明。动作币也必须在实际可见信息时点独立抽取，不许提前泄漏环境未来。

同一终端收益分布在不同信息揭示时点可产生不同递归价值；参考给出 `5/3` 与 `7/5` 的确切反例。K=1、K=2 的条件 plug-in 也会改变目标。这说明实际训练必须定义每层条件 continuation、信息集和估计误差，而非只优化终局收益的无条件分布。

完整证明与可执行参考已发布 [non-entropic recursive NDU 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/non-entropic-recursive-ndu-20261208-456586)，commit `f3a172526a895a1d87f50a9832be9932b1d88458`。根审查核对全部 19 文件的 Git blob、路径、mode 和 size。行为随机化扩展另有独立 peer 回执；它没有扩张成一般递归 NDU、Hepta 连续跳跃核或神经网络全局最优证明。

一份新有限可微核资格正在封源：四个预声明参数点、每点两层共 64 路径，比较完整递归自动微分、两层 score 加 transport、真条件 Rao–Blackwell 与独立 scalar 中心差分，并核对总体协方差分解。它还显式检测切断 generator→actor 状态导数、省略终端 transport 和 K=1 plug-in 三个错误对照。尚未实际取得该资格结果；条件 oracle 不等于已经学会的 critic。

### 15.4 终局 VERIFY 的支配性已有真实四模态证据

当一个当前合法、未 fresh 的 VERIFY 执行后，剩余预算或 horizon 使下一步只能 STOP，VERIFY 不再能改善交付内容。正确的动态策略变换是把它的概率加到 STOP，保持其他动作概率原样；先删 mask 再重归一化、或对合并后的概率重新取 greedy argmax，都是不同策略，没有相同保证。

在内容和独立 emission 随机流不变的声明合同下，这个变换逐路径节省 30 credit，使 `R'=R+0.003·1_E`。因此服务 CE 改进在 `[0,0.003]` 内。原 DEV 的完整只读符号诊断发现：32 个训练后模型的 10,240 条动态路径中有 908 条适用，CE 增益中位数仅约 `0.00013379`；修改后仍 32/32 低于强固定策略。140 和 190 预算下另有 93、145 条事后虽表现为 VERIFY→STOP，却在决策时仍有其他合法动作，全部排除。

新 namespace 的真实固定路径资格完成四祖先×三边界×两计划，共 24 请求、96 媒体、24 核心 trace、零更新。12 对输入、模型、observer 和初始／终局 RNG 身份一致，所有四媒体逐字节相同，费用账均确切少 30 credit。完整档案 582,005 字节、213 文件已独立读回；结果 SHA 为 `f8cdac16f5eaea5eded91685363c17da65b07d8b0650215f38254ba9fc855846`。

另一个共享三个参数的七动作梯度 oracle 表明，合并 STOP 的 score 必须取 `log(p_STOP+p_VERIFY)`，或保留潜在原动作及其完整 score。根审查以纯 Python 解析 softmax／tanh 导数复算全部五组梯度，与实际 Torch 最大差 `2.22e-16`；错用原 STOP score 的最大偏差约 `0.21146`。成对神经请求用的是固定计划，完整动态神经 policy head 的合并源码与资格仍在独立推进，不把这个分开的 toy 梯度与固定路径资格混称成完整动态实现。

### 15.5 原生修复提交与原云结果恢复

两个原生 fixture 的短可写 socket 根修复已发布 [独立修复分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fix/native-fixture-short-root-20261208-456586)，commit `4ab42519d7161007a097c0a80116c23d36ee40bb`。根审计重新读取原 main 和提交的完整 tree，确认恰好改变两个 fixture、增加 20 个证据文件，其余 11,573 个既有文件不变；全部 22 个新字节身份也独立核对，没有 merge。

原 3,577 项测试的五个失败继续保留。修复后三个 agentd 和串行两进程 supervisor 通过。五进程 supervisor 在默认调试配置仍触发原 60 秒时限；只读诊断发现测试为每个角色复制并多次完整校验 318 MB 的当前 test ELF。另设 `CARGO_PROFILE_TEST_DEBUG=0` 的隔离验证，使 ELF 约 49.7 MB，保持 opt-level=0、原 features、完整内容哈希、断言和 60 秒 watchdog，五进程测试在 31.692 秒通过。该结果不能改写成默认调试配置全通过。

原 Kaggle ordinary 六个端点的 manifest 已按原 kernel/version 完整恢复：12,434,188 字节、69,192 项。只选择预声明九个文件，共 750,841,457 字节；没有重跑任何科学请求。两个 JSON 已恢复，大档普通整文件传输曾在 360 秒后仅取得部分字节，因此保持未验收。

新有界 HTTP Range 通过同一个官方下载 RPC、原账号与原 source/version guard 实测成功：qualification 原档首个 8 MiB 返回精确 HTTP206、Content-Range 与原文件长度，19.23 秒完成。服务器若忽略 Range 返回200，则不读取 body。分段哈希不替代整个原文件 SHA；余段和七个原档的完整拼接验收继续推进，原全 catalog 的 PAGE_LIMIT 仍不冒称已通过。

### 15.6 当前仍须攻克的科学距离

动态输出组合的效果、完整多步学习收益、实际 Hepta 核下非指数型条件价值估计与梯度、真实联合核的可认证误差范围、物理费用／失败风险、自然语义多模态数据与规模训练、GPU 数值资格以及生产原子恢复仍分别开放。有限证明、执行资格和已完成负结果已按各自边界闭合；不能用其中一个替代另一个。持续推进中没有创建每小时续研自动化，也没有宣称连续 20 小时或全部原目标 blocker 已完成。


## 16. 完整 TEST 人口收齐，多步训练实际数值失败与递归估计器推进

本节更新于 2026-12-08 12:26 UTC（America/New_York 2026-12-08 07:26）。07:55 UTC 左右的原任务终态回执在本次继续工作时按原请求恢复；不重复启动这些已执行任务，不把会话间隔或远端自行运行时间计为持续主动研究时长。

### 16.1 现在已经完成了什么，下一项验收是什么

新媒体控制变量研究的 32 个 TEST 分片全部返回成功，合计 **56,320 个真实请求**。SELECTION 的独立复算已经完成；TEST 继续由原封存 collector 重开媒体、trace 与费用记录，之后独立复算两个指标、固定 112 项比较和来源簇 bootstrap。完整执行人口已经收齐，不等于收益方向已经通过独立复核。这里不提前报告新的正收益。

多步 proper-fitting 的 **40 个原分块均有留存，39 个完整成功，共 936 次完整更新**。另一个分块发生科学异常。它不属于传输错误，也没有被再次派发；完整 24 成功端点不存在，严格 registry 因而必须拒绝，预注册 224 个 TEST cohort 尚未执行。原资格 c5e87f…通过的事实继续成立，但其人口没有覆盖随后正式训练遇到的所有数值尾部。

新非指数型梯度 oracle 通过 HeptaRuntime 的正常 sunfo Colab 入口获得原任务终态成功，32 项已声明产物可按原请求取回。完整科学结果和原始归档正在验收，provider 成功状态本身不替代四点全人口、592 次 autograd 和源／环境绑定的科学核验。

根审计在本次继续工作时通过 GitHub 重新读取 `main`，仍为 `494689d10dde0883f9140b9ed6c42f1c97833fac`，原全主线内容身份审计的基线未漂移。

### 16.2 原失败可以精确定位，而不必更换训练人口

失败是 `hepta-17-32--r2026120801--h3-u24` 的 chunk027。其第 0 次更新在 source 3、mask 9、固定 `shared/shared/shared` 的 case position10 中，原 `_terms` 抛出：

> First-passage probabilities outside strict numerical interior

前十个 case 已完成对应前向与反向；第十一个 case 已开始但尚无完整 forward 回执，后四个 case 未尝试。该块没有完成更新回执。原 `CHECKPOINT-000.pt` 的 SHA 为 `0ec01bfbfdca4576793ccaab5abdf2811cab1408ddf6674952e573f17eb09865`；完整失败状态 `FAILED_STATE.pt` 为 `465e783b6c0b10ed9be181abe8ad52383789fc51c0ca44862434d67ea3464c58`。

已批准的独立诊断只恢复这个原始状态、原 case 与原随机流，对原 objective 作一次前向，不调用 backward 或 optimizer.step。它先逐项核对 checkpoint 与失败状态中的模型、buffer、Adam 和历史，再恢复当时实际已累积的梯度；通过只读 trace 记录 `_terms` 的完整 binary64 输入、Gaussian／uniform、每一层和粒子位置、hit／survival 及中间量。前后重新校验科学源、原文件、模型、梯度、优化器、历史与全局 RNG。诊断即使成功复现异常，也不改变原训练失败状态。

原实现同时检查 hit 与 survival 严格在 (0,1)。有限正概率可能因舍入得到 0 或 1，两个 CDF 相减也可能严重相消；必须从实际参数和高精度结果区分这些情况。下一版本应依据实际失败选择稳定的 log-mass／正积分表达并验证相应 score 与 survivor transport，不能先删 guard、clip 概率、改 seed 或过滤失败。

新增只读全档核验器把**字节完整性**和**科学完成状态**分开记录。即便失败块没有终局 CHUNK／ALL_FILES，外层 tar、每个文件、原 claim、FAILED 和失败状态仍可完整验证；它不会因为档案完整就把科学失败记成成功。

### 16.3 递归 NDU 的有限计算量方案已获得独立代数检查

对于正值 harmonic profile，令 W=1/U，则每层条件递推为

\[
W_t=g_t(E_tW_{t+1}),\qquad g(x)=x/(\beta+ix).
\]

当完整 child 估计器在固定正区间 [a,b]，取 D=β+ib，独立生成 X₀,…,X_L，使用

\[
\widehat W_L=\frac{X_0}{D}\sum_{n=0}^{L}\prod_{j=1}^{n}\frac{i(b-X_j)}D.
\]

其期望是一个明确的截断目标 g_L(EX)，并有显式单侧几何尾界。完整递归必须传播**随机估计器**的支持，不能只传播真实 W 的区间；每个 child 都需要独立的完整子树。训练私有 target 也不能泄漏到部署可见的条件价值状态。

根审查用独立 Fraction 程序重算全部九行深度／阶数界，并对 360 个有限事件、十二组同时含概率导数与连续原子导数的例子逐项核对期望和完整 score＋transport 梯度。所有恒等式通过。漏 score 或漏 transport 在十二组中均产生偏差；复制 child 在全部九个正 L 例子中均改变期望。程序没有运行 Hepta、Monte Carlo 或优化器。

在拟议 i=1/4、β=3/4、终端 G∈[1,2] 的三步 profile 下，L=1、2、3 的 W 统一截断界分别约为 0.0786463、0.0141867、0.00248217。它们是明确的值误差界，不是实际神经梯度误差界。新增推导进一步给出有限状态／历史树上，转移概率总导数、continuation 导数与 scalar 聚合导数误差共同控制完整梯度误差的递推；真实 Hepta 连续 reset 核与离散 codec 的对应导数条件仍须另行核验。

实现路径已经具体化为：公开信息 observer、正值 inverse profile、独立 functional 分支树、numeric value 与一阶 surrogate 分离、条件 critic 的合法 baseline 用途、完整人口与实际成本 collector。第一版可以直接训练声明的平均 W 目标；它对应输入解析之前的 harmonic 聚合。共享参数下平均 U 和平均 W 一般不是同一个优化问题，因此不会静默互换。

### 16.4 动态 VERIFY 合并已经完成源码与固定人口审查

新的独立源 SHA 为 `71f5d9b03b5af8b39baea572e98f5ffc8a4ab22f00ad59e2ce3273569aee5628`，共 117 文件，其中继承的 111 个文件逐字节不变。根审计复核了整个新增策略、动态执行器、计划、资格与六项组件检查。实际资格固定四个初始模型和八个新 CV 端点，六种预算／horizon 边界、dynamic／greedy 与 old／coalesced 成对执行，共 **288 请求、1,152 媒体、24 组真实 encoder→actor 梯度**。

随机策略先用原 categorical law 抽取原潜在动作，再把满足前决策支配条件的 VERIFY 映射到 STOP；greedy 映射原 argmax。两边均使用 logical-zero 决策时钟，新的 profile 拒绝 measured-clock 输入，以免实现开销改变前决策特征。四种正确梯度形式继续使用原严格容差；错误 oldSTOP score 的解析差为 p_VERIFY·c_STOP·(e_STOP−e_VERIFY)，极小概率下数值不可分的 case 仍保留并记录 coverage。

每组五种形式均保留全部 named parameter 梯度与 None、requires_grad／shape、features 与 logits，供独立逐元素核对。144 个 model/context/strategy cell 保留自然零映射，不改权重、不重抽种子以制造改善。源码已封存并批准单次完整实际资格；本快照尚未把它写成已执行成功或独立 TEST 收益。

### 16.5 持续推进的剩余工作

近期顺序是：完整验收新 TEST 与 Colab 梯度结果；对原概率失败作高精度定位、独立核修复及资格；运行动态合并的完整资格；随后在正确条件信息与实际稳定核上接入正值递归 NDU 的 finite-L 树和 critic。原 Kaggle 七档继续按同一个 kernel/version 串行取回已注册 ranges，拼接后仍须逐整文件 SHA 和原始科学结果核验。

这些工作针对完整原目标推进。原有负结果、正式数值失败、不可验证的云状态和一般神经全局最优距离分别保留。没有创建每小时续研任务，也没有把待办统一标为已关闭。

## 17. 完整新 TEST 的负结果、实际递归梯度与数值核修复

本节更新于 2026-12-08 12:58 UTC（America/New_York 2026-12-08 07:58）。原会话中断期间不计入持续主动工作时长；没有建立小时续研任务。

### 17.1 新控制变量的执行闭环已完成，动态优势尚未成立

全部 32 个 TEST 归档已经逐文件验证，严格 collector 重开媒体、core 和费用 ledger，完整人口为 44 模型 × 16 来源 × 4 draws × 5 预算 × 4 策略，共 **56,320 请求，零失败**。四个初始模型、原 32 个训练端点和新八个 CV 端点全部重做同一新 TEST；没有复用旧 DEV 行代替新人口。14,080 个固定策略执行均绑定先前 220 个 SELECTION 选择，没有根据 TEST 改选择。

独立算术程序不导入原计划、analyzer 或 Torch，重新构造全部 case 和模型身份。Decimal50 重算的 8,272 项来源矩、整体 CE、均值及失败率检查全部通过；112 个注册配对比较、两个指标共 672 项差值／区间检查通过。最大数值差分别为 1.11×10⁻¹⁶ 和 2.19×10⁻¹⁶。来源重采样使用冻结的 2,000×16 索引，独立以来源计数、`math.fsum` 和整数秩线性插值复算；没有把整个 bootstrap 描述成 Decimal50 运算。

主服务指标的八个新端点结果如下。种子 01／02 对应 2026120701／2026120702。CE 是对整个五预算人口的指数矩取一次对数，没有先求各预算 CE 再平均。

| 祖先 | 种子 | 动态 CE | 强固定 CE | 动态 − 强固定 | 名义来源 95% 区间 |
|---|---:|---:|---:|---:|---|
| hepta-17-32 | 01 | 0.786499 | 0.790824 | −0.004325 | [−0.011107, +0.002284] |
| hepta-17-32 | 02 | 0.776680 | 0.790975 | −0.014294 | [−0.021336, −0.007042] |
| hepta-29-32 | 01 | 0.834873 | 0.836507 | −0.001634 | [−0.005586, +0.002254] |
| hepta-29-32 | 02 | 0.825752 | 0.836567 | −0.010815 | [−0.016170, −0.005865] |
| ordinary-17-32 | 01 | 0.752300 | 0.765651 | −0.013351 | [−0.019877, −0.006786] |
| ordinary-17-32 | 02 | 0.745106 | 0.765722 | −0.020616 | [−0.031922, −0.011855] |
| ordinary-29-32 | 01 | 0.828409 | 0.834069 | −0.005660 | [−0.010629, −0.001530] |
| ordinary-29-32 | 02 | 0.822475 | 0.834733 | −0.012258 | [−0.019042, −0.006430] |

**八个动态点估计全负，其中六个区间完全为负，中位差约 −0.011537。** 相对 STOP0 为六正两负，只有三个区间完全为正。第二指标 `net_with_audit_close` 也保持八个动态低于固定、六个区间完全为负的方向。

新 CV 相对旧 text-RB 的四个 Hepta 配对差为约 +0.001847、+0.000680、+0.000097、+0.000094，对应名义来源区间均为正；ordinary 四配对区间全部跨零。相对 anchor-only，每个祖先都呈现种子 01 正、种子 02 负。减少 generator 方差、消除本轮 generator 裁剪和取得局部微小改善，仍未转化成稳定的动态控制优势。

这些区间条件于两个既有训练 replicate 与 16 个合成来源簇，不覆盖训练种子总体不确定性，也没有多重比较校正，不能升级为任意分布的安全改进证书。完整表、两指标和所有失败口径保留在 `source_audit/media_cv_test_v1/INDEPENDENT_TEST_REVIEW.zh-CN.md`。独立回执 SHA 为 `e0d3b16732867147abc19a78b7d62182d961cf991ce4fe152c117d67ca5074e0`；原 TEST 行为 `e300dfa5157ce8e71b3d6b5e04e394bd750f9f746d91a016986fcef423fd7e89`。

### 17.2 原训练失败是可定位的数值域缺口

原 chunk027 的只读诊断实际完成：精确恢复原 CP0、失败状态和已累积梯度，重放同一 case 一次，五次 `_terms` 调用在第五次重现原异常；没有 backward、optimizer 更新或随机流变化。失败是 particle0、第三个 shared 区间、第 0 层、第 29 坐标，输入 x≈−2.854856、b≈1.063842、μ≈0.197582、σ≈0.633634、dt=0.5。

100／200 位计算给出真实首达概率 F≈1.4826076502506079×10⁻¹⁷，log S≈−1.4826076502506079×10⁻¹⁷。旧实现得到 F≈1.4826076502506268×10⁻¹⁷、S=1.0，于是严格内域检查失败。根审计进一步只用原 binary64 输入的有理数表示、Mills 上界及指数正 Taylor 多项式，严格证明

\[
0<F<2.354085116262866\times10^{-17}<2^{-54}.
\]

因此真实 S 在 1 下方半个 binary64 间距以内，最近舍入必然为 1，不是训练发散或真实概率等于 1。精确证明回执为 `audit/ORIGINAL_SURVIVAL_ROUNDING_ROOT_PROOF.json`，SHA `88acbf669fa98c62e6dac253473c72eec420c0a7493d9de1e9e88e7c0b10501b`。

新独立 `sampled_hepta_torch_logmass_v4.py` 只新增 rounded S=1 且 0<F≤2⁻⁵⁴ 的计算域，survivor 的观测 log mass 使用 log1mexp(log F)。原事件采样、reset、Gaussian／uniform、完整六参数 global-H score 与 survivor transport 保持原定义；高首达饱和、F 下溢、近边界 helper 的原限制继续拒绝。原先接受域的运算语句和 backward AST 保留。

新源 66 文件、源包 70 成员全部独立逐字节核验，原 62 文件完全不变。固定资格为 89 次 API 尝试、114 次 autograd、684 个梯度 tensor；原异常完整 32 维向量、16 个普通点、24 个小首达点及八个拒绝点都不得删除。普通点逐 tensor 原字节比较，微小非零 log-score／transport 使用相对容差且没有绝对地板。

根另用 400 位独立微分，不调用候选导数公式，对全部 72 个可返回点直接微分 log probability 和固定 endpoint 的条件 CDF。864 个 score／transport 分量、912 次微分求值与参考的相对误差均低于 10⁻⁶⁰。它验证参考代数与数值一致性，仍不是整个输入域的定向舍入证书。回执为 `audit/LOGMASS_REFERENCE_INDEPENDENT_ROOT_REVIEW.json`，SHA `ab5542aff28723c088250dc0e737e99934b5f8b15239c7e0f0ce7f294b553464`。

本节时点新核仅完成源与参考审批，实际 Colab 数值资格继续。数值资格通过之后还须新建 temporal v2，重做全部组件及四祖先 H1／H3 qualification，再运行全新 40 TRAIN chunks；不能用旧 39 成功块拼接一个新核补跑，旧失败与尚未放行的 224 TEST 保持原状态。

**后续实际核验（13:19 UTC／08:19 America/New_York）：** 新核通过 qiqian 正常 Colab 入口执行，完整 89 次调用、57 次返回、32 次预期拒绝、114 次 autograd 和 684 个梯度数组全部通过；16 个普通域点的新旧输出及梯度逐字节相同。实际新环境为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、Pillow 13、AVX2、1／1 线程、deterministic=True。完整 734,391 字节原归档的 489 常规文件全部取回并核验，SHA 为 `dd75c29b441623cfd6536dc6467a9342e7a422a01a8238d1b0ac1d7bd917d1cc`。

根另只读加载全部 228 份 `weights_only` 原始 tensor packet，未重新执行核或 autograd。684 个梯度数组中的 1,056 个标量分量逐一重算参考差，全部 16×21 个普通域数组逐原始字节比较，32 个拒绝条件也独立核对。最大相对误差分别为 score 1.64×10⁻¹³、transport 7.68×10⁻¹³、log mass 4.41×10⁻¹¹，均在执行前固定的相对容差内，无非零梯度绝对地板。回执 `audit/LOGMASS_ACTUAL_RAW_ROOT_REVIEW_V1.json` 的 SHA 为 `7f870a93ad55b28d8702d01484f09933d8321b97dc16fa7ca1eaa9c6affc5304`。此项小核资格已闭合；新完整 temporal 源仍须在其自己的实际 profile 下再次取得六块资格及全部新训练结果。

### 17.3 非指数型递归梯度已通过真实 Colab 与独立全档微分核验

四个固定参数点、每点 64 完整路径、共 256 路径和 **592 份 autograd 梯度记录** 已在 sunfo Colab 实际运行并完整取回。实际环境是 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、CPU float64 参数、1／1 线程、deterministic=True。原 80,474 字节归档的 31 个常规文件全部逐 SHA 验收，没有根据结果重抽路径。

根审计使用另写的四维双数实现，不导入 Torch 或候选科学模块，逐点重算完整概率、terminal／child values、score／transport 权重、四参数路径梯度、八组条件梯度及协方差矩阵。所有 592 份 None 记录也逐一核对。最大绝对差约 **1.11×10⁻¹⁵**；省略 transport、detach actor state、单子样本递归 plug-in 三个负对照均有可分辨偏差。

这闭合的是有限共享状态、非指数型两层递归 NDU 的具体梯度代数与实际实现。真实 Hepta 核上的条件子树、学习 critic 的误差、有限 L 梯度界条件、控制收益与规模训练仍是后续独立任务。根回执 `audit/RECURSIVE_ORACLE_ACTUAL_ROOT_REVIEW_V1.json` 的 SHA 为 `7eb942e681d5b4151b967c8d583df8ac9597baa15d6b33e5a6fd1d6707b6be68`。

### 17.4 动态终端动作合并的真实 law 与全参数梯度已审

源 71f5d9b0…的固定人口实际完成 **288 请求、144 成对 cell、1,152 媒体、228 core 调用、24 组真实梯度**。自然出现 36 对 VERIFY→STOP 映射和 108 对零映射，总计省去 1,080 个逻辑 credits。六项组件检查全部通过，没有优化器更新。

第二位独立审计重新读取全部 2,464 个归档成员、538,749,102 解压字节、288 请求费用及动作记录、全部媒体／core，并以 `weights_only` 读取 24 份完整原始梯度。8,040 个 parameter／form 行均保留 shape、requires_grad 和 None；四种正确形式的全参数比较及自比共 51,029,568 标量核对，其中非平凡的三种表示对照为 38,272,176 项。最大 identity 差约 8.33×10⁻¹⁷，另写的纯 softmax logit oracle 最大差约 2.22×10⁻¹⁶，错误 STOP score 的解析差核对最大差约 1.11×10⁻¹⁶。24 个负对照全部可分辨。encoder 路径最小组范数约 1.41×10⁻¹⁵，形式非零不等于强训练信号。

第一版独立审计误把 deterministic greedy 的记录 score=0 当成随机 log probability，在 60 个 greedy cell 上失败；原失败回执与审计脚本保留。修正审计对 deterministic／forced 和 stochastic 的定义后重新读取同一原始档案全过，没有修改科学源、执行人口、梯度容差或重跑模型。内部终态 tensor 没有单独序列化，因此独审准确限于所保存的 trajectory 身份、完整媒体／core／observer 与原始梯度，不声称重算未保存的终态 tensor。

独审回执为 `source_audit/terminal_coalescing_v1/REVIEW.json`，SHA `db2c3eb1981cbac3722d2da3bc7b02e73f9d904fdc45213b932789477fab2948`。该结果验证已证明的终端服务费用支配关系及新动作 law 的正确接线；不是所有动态决策的最优性，也没有物理耗时逐次支配或 TEST 优势的主张。

### 17.5 下一步直接针对动作条件价值

根推导新增有限动作的条件值控制变量。对当前动作 A、有效概率 p、完整 live-state score v=D log p 和事前 critic 向量 c，可把原动作项 Fv_A 改为

\[
(F-c_A)v_A+\sum_a c_aD p_a.
\]

把 critic 输出值停止梯度，但继续保留 encoder／generator→state→actor 的概率路径时，这个修正逐条件均值严格为零。推广到无条件梯度需要控制变量可积；方差结论需要对应平方可积，不能只要求每个已实现历史的预测值有限。它只需要对有限合法动作的预测值求和，不需要在推理时执行所有候选生成分支。若保留 critic 状态导数，则必须使用 DΣpc−Dc_A 的完整补偿，省略 Dc_A 会引入偏差。

独立 Fraction 程序对四个概率 law、三种 critic、72 个完整有限事件验证两种修正的期望和协方差恒等式；三个错误实现都被精确反例区分。完美条件值减少单节点动作项的一个半正定协方差矩阵，但整个联合梯度还有交叉协方差，可能增加方差。文档给出了目标 Σp_a(1/p_a)=常数、原联合样本梯度恒为零而新 frozen-critic 版本方差为 25/18 的明确反例。

推导与实现建议见 `ACTION_CONDITIONAL_CONTROL_VARIATE.zh-CN.md`，精确核验回执为 `audit/ACTION_CONDITIONAL_CONTROL_VARIATE_ROOT_PROOF.json`。这项数学工作不算已完成 critic 训练；真实完整命名梯度资格、新 TRAIN／选择与独立确认集收益仍分别需要执行。

### 17.6 云端原档恢复与继续推进的具体边界

原 Kaggle 六个完成端点的七归档继续通过同一原 kernel／version 的固定 ranges 串行取回，必须按原整文件 size／SHA 拼接验收后才能称为完整回收。其他原未知端点没有重提交。

旧 tomas temporal 请求的 provider 状态现可见 succeeded，但原 ID 正常 collect 返回 `COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS`；可见清单不等于已经取得字节或通过 52 项测试。旧 fff CV 第 00 部分的原 rechunk 请求仍是 unknown、submit_attempts=1、IntegrityError／cloud observation unavailable；其已收 29／30 部分保留。只读原缓存恢复继续，不把新实验替代成这些旧请求成功。

当前实际阻塞链是：稳定概率核的实际资格与新 temporal 全人口；真实 Hepta 的正值递归条件子树与梯度；动作条件 critic 的完整接线和独立收益；自然多模态语义数据、GPU／批量化数值 profile、真实物理风险及生产恢复。已完成的有限证明、全量负结果和具体机制修复逐项保留；一般全局最优与全部原目标仍不能标为闭合。

### 17.7 完整证据的研究分支已发布并独立重建 Git 树

新 CV 的完整 TRAIN／SELECTION／TEST 及独审证据已追加到研究分支，commit 为 `73a24619533a13d7ccc7af2a4b2883b4db3d64b8`，父提交为 e6718fb6…；383 文件共 16,415,163 字节。原 256 文件中只有 README 更新，旧科学源全部逐字节不变。[完整 CV 研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/73a24619533a13d7ccc7af2a4b2883b4db3d64b8/experiments/multimodal_output_portfolio/ndu_media_cv_20261207)。

动态终端合并源、实际资格及完整 raw 独审另发布为 `96d231715193ab3f7a26b8c2e9013172e926a32d`，父提交固定为原 main；356 文件共 7,469,146 字节，包括完整参数 CSV 和首版审计失败记录。[完整终端合并研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/96d231715193ab3f7a26b8c2e9013172e926a32d/experiments/multimodal_output_portfolio/terminal_coalescing_20261208)。

根通过 GitHub 独立读回两个 commit、完整 bundle tree 和活跃 branch ref，并从原 main 的 11,575 个 blob 加上各自全部文件重新构造整个根树。所有本地文件字节、SHA256、Git blob、mode、size、目录人口和根 tree 一致；没有 main 合并。根回执 `audit/CV_AND_COALESCER_PUBLICATION_ROOT_REVIEW_V1.json` SHA 为 `0b405aa3830379495c68c59fdfd24ba717cbd7905b9d0382e4a46de1c5df8b0f`。发布用于保留可审证据，未改变负结果或扩大科学成功范围。


## 18. 新完整复现已封源，递归最优策略误差界完成独立核验

### 18.1 Temporal v2：全部重新执行的数值修复研究

原 v1 的 39 个成功 chunk 和一个失败不改变身份；新 v2 保留相同数学目标、数据、来源顺序、掩码及随机流，全部 24 个训练端点从原始初态重新执行。source manifest 为 `7a3f80f80309f01cf0475188c4c54be52034e179777f904a14a8b16c84830f9d`，协议 canonical 为 `e2cd992b34940585de1a57319e596e3f93d85db561bb0ff6cc14b42fa85a40bd`。

根独立 checker 核了全部 81 个源码文件和 88 个传输成员，64 个父版本成员原字节保留；两处明确修改只是 core import/profile 与 execution snapshot 增加新核 pin。完整 worker、evaluation、collection 及三套测试的 AST 在明确的版本重命名以外相同。数值资格 main 的原计算及点集 AST 在删除新增 provenance/inventory 语句后相同。逐条比较 14,400 个 TRAIN、480 个 unique TEST 及 90 个资格/continuation case，唯一新增字段是隔离研究身份的 `study_schema`，原数学数据和 owned streams 都相同。

资格固定六块：89 次 API / 114 次 autograd 数值核；52 项组件测试；四个原祖先 H1/H3 的完整更新、四媒体评价及严格恢复。它们必须来自同一新源码和同一个 18 字段实际 runtime。父核在 Colab 通过的事实不能替代本次资格。正式人口仍为 40 个标准 24-update chunks、960 updates、57,600 粒子路径、80,640 core transitions；TEST 固定 28 模型 × 两个 horizon × 16 来源 × 15 掩码 × K4，所有 53,760 四模态 bundles 都要实际执行。

新研究分支为 [research/ndu-temporal-fitting-v2-20261208-456586](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-temporal-fitting-v2-20261208-456586)，commit `b463ea48a3f1fb10420008c2991da1550c80644d`，完整 root tree `a727b52939665ad32c658541acd923a6fa30ab93`。它以原 v1 研究提交为父，只新增 108 个文件、1,541,289 字节；11,655 个父版本文件原样保留。全部新 Git blobs、目录结构、父树及实时分支引用已独立核验。发布时的新六块资格与正式结果仍为 pending，README 明确保留这一状态。

证据：`audit/TEMPORAL_V2_SOURCE_ROOT_REVIEW_V1.json`（`b704a920820dc0c684d8d726f605b41f9cefd75c707dffc883a62dcbc12f4371`）；`experiments/temporal_fitting_v2/GITHUB_PUBLICATION_V1.json`（`e7a1c84121d9762e70c68dfa14890b6a15f6cc82885079bb139e43632cfcbd22`）。

### 18.2 从条件 continuation 到全局策略最优和误差界

新增证明固定生成参数 θ、合法可观察历史/充分状态、有限时域和非空有限动作集。对于正值 harmonic profile，设 W=1/U，动作之前已知且与本次动作无关的 i≥0、β>0，则

\[
W_t^*(s)=g_{t,s}\left(\min_a\mathbb E_\theta[W_{t+1}^*(S')\mid s,a]\right),\qquad
 g_{t,s}(x)=\frac{x}{\beta_t(s)+i_t(s)x}.
\]

由于 g 严格递增，对时间向后归纳可得固定生成核下、全部可行历史策略及随机化中的全局最大 U。这个结论不覆盖额外跨轨迹期望约束，也不提供生成器 θ 的非凸全局训练最优。

若所有可达状态/动作的 continuation 估计都满足 `|Qhat−Q*|≤δ_t`，且递归值在已知正区间内，所选策略的 inverse-value regret 满足

\[
e_T=0,\qquad e_t=L_t(e_{t+1}+2\delta_t),\qquad
U_0^*-U_0^{\hat\pi}\le e_0/a_0^2.
\]

L 是 g 在声明区间上的 Lipschitz 常数。另证明以当前政策的 Qπ 做全状态改进时单调不变差，有限时域最多 T 次精确同步改进达到最优值。若只有同时有效区间，可用 `u_candidate ≤ Σ_a π(a) l_a` 作为相对基线改进的充分条件；否则保留原政策。独立完整 finite-L child trees 的单侧截断误差必须加入概率区间，数值误差也要另计。

根 checker 用 Fraction 枚举全部 27 个策略、27 条两轮改进链和 1,537 组误差顶点，最优 U 为 71/52。第二份实现不导入根 solver 或 verifier，而从六个终端 E(1/U) 重建全部结果，逐项匹配。两个程序都没有运行神经模型。训练 MSE、少数 rollout 区间或 score 控制变量 critic 不满足上述全状态 Q* 误差前提，仍不能宣称神经全局最优。

证明与可执行检查：`research/portfolio_control_v5/RECURSIVE_NDU_BELLMAN_CERTIFICATE.zh-CN.md`、`verify_recursive_ndu_bellman_certificate.py`；根回执 `16c89394dd0bbeafe2c48ad1d276f3b23b9f4b957aff0695c1365eaca8d8d505`，独立 peer 回执 `f0088d3af4fab5898b01195a06387a242fc7976e2df5af788bdf4436baac6c45`。

### 18.3 Action-conditional CV 的对照与实现边界

新的 residual critic 预测 `F_used = canonical risk + .05 anchor − b`，b 是本 batch 前冻结的历史均值；使用 `Q_raw=b+q`、冻结修正 `c_used=q.detach()`。零 head 在任意 b 下严格嵌入原 media-CV 梯度图。只停止 critic 输出梯度，保留 encoder/state 到 actor 的全部 live 路径；每个 episode 求和实际动作节点修正，再对五个 episode 平均。critic 在整批模型更新之后拟合旧 b 下的标签，双 optimizer/history/RNG 一起严格恢复。

正式效益比较改为同一新 source/runtime 的 λ_action=0 与1两臂，都从四个原祖先和同两个既定 seed 重新训练，避免跨 Colab/ROG 或数值所有者混杂。固定16个新端点加4个初态，TRAIN2,560、SELECTION15,680、TEST25,600，共43,840请求。先完成64实际请求、256媒体、完整命名梯度及双optimizer资格，才准入正式研究。当前设计已审，源码仍在实现，尚无新的神经执行或收益结论。方案见 `experiments/action_conditional_cv_v1/DESIGN_REVIEW_V2.zh-CN.md`。

### 18.4 正常云 continuation 与原档案恢复

HeptaRuntime 正常账户入口支持在同一明确归属的 provision 上顺序提交新 job，每个 job 有自己的冻结 code/payload/artifact/wall 身份，存在 active/unknown 的同kernel job 时拒绝并发新提交。原 logmass qiqian VM 是正常 `hepta-compute collect` 在完整回收之后主动释放，原回执13:11:29 UTC已记录 `phase=released`、`release_submit_attempts=1` 和confirmed effect。此前把缺失运行时推断为空闲自然消失是归因错误，现按原始回执纠正；没有科学档案丢失。下一完整研究先备齐源码和连续执行驱动，再冷启动；中间使用正常 `account run fetch` 逐job原manifest收回文件并保留runtime，整条链完成后才正常collect/release。每次接续绑定原checkpoint路径和SHA，不用旧资格替代新VM资格。纠正证据为 `audit/LOGMASS_COLLECT_RELEASE_ROOT_CORRECTION_V1.json`。

原 Kaggle9文件的93个范围段在本节记录时已有69段完成。第66段曾在HTTP206之后于6,291,456字节处读取超时，原partial与失败保留；同原kernel150387166/version1/path/offset/size的单次有界只读恢复取得完整8,388,608字节。未重跑原Kaggle科学任务，也未改变原whole-file SHA。全部档案拼接核验及科学内容独审仍未完成。


## 19. Encoder 误差、完整梯度最优控制变量与连续执行的新进展

本节快照为 **2026-12-08 09:38（America/New_York）**。再次读取 main 引用，仍为 `494689d10dde0883f9140b9ed6c42f1c97833fac`，不需要把旧全仓身份审计误套到另一个提交。

### 19.1 初态表示如何影响最终控制最优性

新增推导直接回答 encoder 初态方案的必要条件：生成内容的初态和后续控制所需的可观察历史不是自动相等的。冻结 φ、生成核 θ 和目标后，若同一表示的历史具有相同合法动作、相同事前聚合器参数、每个动作下相同的压缩后继联合律，以及相同终端 inverse value，压缩 Bellman 最优政策提升后才可保持全部合法历史政策中的最优值。

对于近似表示，设终端误差 εT、聚合器误差 κt、后继联合律 TV 误差 εPt，真实与压缩值均在正区间 [at,bt] 内。逐层误差可取

\[
D_T=\varepsilon_T,\quad
D_t=\kappa_t+L_t\{D_{t+1}+(b_{t+1}-a_{t+1})\varepsilon_t^P\},
\quad
U_t^*-U_t^{\rm lift}\le 2D_t/a_t^2.
\]

根 Fraction 检查覆盖27个预先固定扰动 law、6,912个完整状态政策和432个压缩政策，所有误差与提升政策界成立；20个 law 中确实出现严格压缩 regret。另给出输入位丢失反例：完整信息的 U=2，任何只看常量编码的随机政策均为4/3。质量与费用具有相同边缘和平均净收益，也可因联合相关结构不同使 harmonic U 从2降到3/2。因此，增加 critic 容量不自动修复 encoder 已经丢掉的可用信息。

连续状态还需更合适的度量。δ0和δε的TV在ε>0时恒为1；若压缩最优后继值对距离为 K-Lipschitz，则条件期望差可以改由 `K × W1` 控制，得到 `Dt=κt+Lt(Dnext+Knext εWt)`。该 W1 版本只知道最优值的正则性时，不能自动扩展为任意政策的模型误差界。近似求解器需另给全状态 Q* 残差或该政策值的正则性。文档分别给出这两条证明，并明确合法性边界、预算、命中／重置和跨模态联合律的前提。

若只是把 latent 距离缩小 s 倍，正确的 Lipschitz 常数增大1/s倍，乘积不变。不能靠缩小 embedding 数值或较低重建 MSE 取得控制最优性证书。上述数学证明和有限检查已经写出；真实高维 encoder 的统一合同、独立 peer 和实际控制收益仍未取得。

证据：`ENCODER_COMPRESSION_AND_NDU_CONTROL.zh-CN.md`、`ENCODER_WASSERSTEIN_CONTROL_EXTENSION.zh-CN.md`、`verify_encoder_ndu_compression.py`；根有限检查 `audit/ENCODER_NDU_COMPRESSION_ROOT_PROOF_V1.json`，SHA `a766e090660fc2ccb05f179427ef27d3d62480f9c7744293a0c9816687a5825a`。

### 19.2 条件 value critic 并非整个联合梯度的通用最优解

对一个动作之前已冻结的信息集合，令 G 为包含全部参数通路的梯度，v_a=D log p_a，M为固定半正定参数权重，K的第j列为 `p_j v_j−1{A=j}v_j`。完整梯度的控制变量是 Kc，其条件均值为零。定义

\[
A=\mathbb E[K^T M K],\quad b=\mathbb E[K^T M G],\qquad
\mathcal V(c)=\mathcal V(0)+2b^Tc+c^TAc.
\]

在二阶矩存在的条件下，A半正定且b属于A的像，因此最优系数满足 `Ac*=−b`，可用 `−A†b` 加核空间向量表达，最小方差减少量为 `bᵀA†b`。它不要求A满秩。只有完整梯度恰好为单节点 `Fv_A` 时，条件值Q才是通用最优解之一；直接参数导数和其他梯度项改变b，可能使Q破坏原有协方差抵消。

根的另一份 Fraction 程序对12个完整梯度 law、768个系数探针逐事件核对正规方程与直接方差展开，保留奇异反例：完整G恒为0，完美Q控制后方差却为25/18。用当前抽中的动作／梯度再选系数也会破坏事前可测性，文档有明确有偏反例。估计的A、b、正则、clip和Adam不自动继承理想最小方差结论。

这项推导为后续 critic 设计提供具体方向，**没有修改当前已经固定的 λ_action=0/1 对照，也没有用TEST选择系数**。根回执为 `audit/JOINT_GRADIENT_CV_OPTIMUM_ROOT_PROOF_V1.json`，SHA `23a587da0955b82cf1a187ad92dc48b6f1e3b892ad28b223f1b5810aa110c5a6`。证明及程序为 `JOINT_GRADIENT_CONTROL_VARIATE_OPTIMUM.zh-CN.md` 和 `verify_joint_gradient_cv_optimum.py`；独立 peer 待完成。

### 19.3 完整273步链与第一次实际资源拒绝

已把驱动扩展为完整的六块资格、资格收集、40个训练分块、28模型登记、224个TEST分块与最终收集，共273步。只有所有前置字节和科学回执通过，才准入下一步；最终全部取得后才正常 collect／release，同一VM上的完整checkpoint用于后续评估。

根独立复核实际273条命令、40条训练接续、224个评价身份及初次257,644字节entry内的完整科学包／运输代码。每个科学请求只执行一次；只读原job状态或已完成文件允许最多三次有界恢复。训练分块开始前，以八个实际资格更新的最慢用时验证固定24-update分块能在预算内完成。归档上限240MiB，超限必须完整失败，不能裁证据。根回执 `audit/TEMPORAL_V2_CLOUD_PIPELINE_ROOT_REVIEW_V1.json` SHA为 `2b51c942055cf18bee6722b8fca00f7a951c8803f25904a81617dca3f30c3520`。

第一外层驱动确实启动，但正常plan在14:16:22 UTC返回 `NO_READY_ACCOUNT / BOOTSTRAP_OPERATION_FAILED`。完整旧OWNER、调用、失败和stderr保留。原logical request的正常inspect返回 `REQUEST_NOT_FOUND`；没有allocate、execute、submit或科学调用。

14:21:38 UTC的正常新观测显示qiqian已authenticated／profile ready、active runtime为0。根另直接读回并核验该1,716字节原件，保留原账户ad812…、原逻辑request、原driver8354…／transport34db…／pipeline8848…和全部旧失败，只允许在独立外层工作目录做一次零分配恢复。恢复已通过正常plan，绑定provider request `hc-1f4e3bd74216a35ba577cf403219eed538b4634f`，600秒、32个artifact和code SHA核对后进入唯一execute。此处仍未取得新的数值或六块资格结论。根恢复准入回执 SHA `394eb0d5c08be9ed63076757d46f07148a25c4a78361a4bef61e693fc8558287`。

### 19.4 新代码审计继续发现并修复实际准入缺口

Action-CV的训练、完整20模型登记、SELECTION／TEST和逐原始文件collector已实现；五项纯统计／人口测试通过，没有把纯测试算成新的神经结果。根检查了冻结critic、live action/state、共享标量、完整64请求资格、严格双Adam恢复、训练journal、模型登记和全评价覆盖。

封源前发现其数值合同硬绑定旧Colab结果及18字段环境：这使Kaggle无法合法取得新资格。已明确改为以外部完整SHA绑定原2b2be核在目标新profile上的89／114数值资格，再要求新64请求资格严格匹配该实际环境及该收据；没有放宽profile、点集或容差。修改、资格与正式研究仍待完成。

实际12个原始模型packet为168,683,064字节；原无损tar.xz为94,896,536字节。正常Kaggle private-input总量上限64MiB，因此该包目前不能直接准入。继续评估正常无损大字典压缩或正常更大输入接口，保持全部12个模型原始SHA；没有把它拆成多个request绕过总量，也没有减少资格人口。

递归Hepta桥接的实际worker已经写出：每条prefix score只计一次，条件子树使用独立owned streams，叶节点实际生成和读取四媒体。计划72棵树、1,752次core、1,296个完整bundle、5,184媒体和288次autograd、零optimizer。正补齐cohort和完整四组逐名梯度保留，尚未封源或实际执行。目标明确是理想条件抽样law下、固定数值叶观察的有限L估计，不把它说成整个有限PRNG／binary64程序的无偏导数。

### 19.5 原始档案恢复与仍未满足的原目标

原Kaggle恢复在本快照为83／93个范围段。第78和82段也出现HTTP206读取中断，分别保留4MiB和5MiB partial；后续只对原kernel／version／path／同区间做有界只读恢复。全93段及9个整文件原始size／SHA通过后，仍需科学内容独审，不能只看下载进度报成功。

当前推进继续集中于新temporal全人口、动作条件critic的同源对照、真实Hepta递归树资格及原始证据回收。全模态自然语义数据与codec、GPU／批量化profile、完整物理风险和生产原子恢复仍是单独的开发与研究缺口。有限模型的最优性证明不能把这些经验命题改写为已经成立；连续主动20小时和所有原目标闭合仍未宣称完成。

## 20. 生成分布目标、实际数值资格与完整源码保存

本节是 2026-12-08 10:32 America/New_York（15:32 UTC）的工作快照。数值资格、源码准入、完整正式研究结果分别计数。当前没有创建每小时续研任务。

### 20.1 用户原始构想中的一个实质问题：什么才算“最优生成分布”

固定输入 x，设真实外部目标 Y 服从 q，模型完整联合输出服从 p，两者在部署可见 x 条件下独立。如果只用一个预先固定且不依赖整个 p 的单样本 payoff G(x,ŷ,Y)>0，那么 harmonic NDU 的 inverse 部分满足

\[
W(p)=\mathbb E_{p\otimes q}[1/G]
=\sum_{\hat y}p_{\hat y}f_{\hat y},
\qquad f_{\hat y}=\mathbb E_q[1/G(x,\hat y,Y)].
\]

这对 p 是线性函数。完整单纯形上的最优解只需把质量放在最小 f 的输出上；唯一最小值对应一个纯输出。q=(3/4,1/4)，匹配 payoff=2、不匹配=1 时，真实分布得到 U=16/11，始终输出第一类得到更高的 U=8/5。因此，“最大化高质量输出的 NDU”本身不保证学到全部正确条件概率。它是明确假设下的反例，不能反推当前实际 Hepta 模型已经发生模式坍缩，也不能扩张成任何 NDU 都无法拟合分布。

同时已经给出两个正面构造。有限离散报告 p 的真实概率可计算时，定义

\[
G(p,Y)=\frac1{c-\log p_Y},\quad c>0,
\qquad \mathbb E_q[1/G]=c+H(q)+D_{\rm KL}(q\Vert p).
\]

在正确支持条件下，最大 harmonic U 唯一对应 p=q。这个结论要求真实边缘概率；一个 latent 样本下的条件 likelihood 不能直接冒充整个 Hepta 输出的边缘 likelihood。若要求统一正值界，可以预设 p_y≥ε，并明确 q 是否属于这个受限类。连续密度还须另处理参考测度与密度上界。

只有 sampler 时，可用完整联合输出上的有界严格 proper kernel score。对相互独立、与目标条件独立的完整输出 Z₁,…,Z_m，m≥2，定义

\[
\widehat S_m=
\frac1{m(m-1)}\sum_{j\ne k}K(Z_j,Z_k)
-\frac2m\sum_jK(Z_j,Y).
\]

若有限 joint kernel 对非零零和向量严格正定，且 0≤K≤1，则期望 excess score 为 (p−q)ᵀK(p−q)。Ŝ 的保守范围是 [−2,1]，因此令 Ĝ=1/(3+Ŝ) 就有 1/4≤Ĝ≤1，并且 E[1/Ĝ]=3+EŜ。该构造保持正值，给出不依赖可计算边缘 likelihood 的拟合接口。只对各模态边缘打分仍可能漏掉跨模态依赖；共享随机子样本也不能替代注册的独立完整输出。

这些是指定 inverse-expectation 层次上的构造。把 score 或粒子结果在其他条件层次先做非线性 NDU 聚合，是否仍 proper，正在单独推导。实际实现也要计入所有粒子的真实计算与媒体交付，不能当作免费的单条推理路径。

完整证明见 `FIXED_OBSERVER_DISTRIBUTION_IDENTIFIABILITY.zh-CN.md`。作者精确检查覆盖 441 个 log 恒等式、162 个完整有限采样律／1,944 个结果以及 46 个 Gibbs 目标差恒等式；根审查另用有理数整数幂积、binomial 计数聚合及边缘投影独立复核全部结论。根回执为 `audit/NDU_DISTRIBUTION_IDENTIFIABILITY_ROOT_PEER_V1.json`，SHA256 `3497a39088d1a71e3a6c12d3067e6654cbaee65ac6289731281f3e6bb2403fa5`。这些检查没有神经 forward、autograd、optimizer 或实验人口变更。

一般 proper scoring 背景来自 [Gneiting–Raftery 原论文](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf)；上述 NDU 变换与有限反例是本轮独立推导。

### 20.2 KL 正则能给出可计算动作律，但必须声明放在哪一层

对固定生成核、明确状态与合法动作，另行声明

\[
W_t(s)=g_{t,s}\!\left(\sum_a\pi_aQ_t(s,a)
+\tau_t(s)D_{\rm KL}(\pi\Vert\pi^0)\right),
\qquad g(z)=\frac{z}{\beta+iz}.
\]

当参数和正参考 π⁰ 在当前抽样前固定，g 严格递增，节点最优律为

\[
\pi_t^*(a|s)\propto\pi_t^0(a|s)
\exp\{-Q_t^*(s,a)/\tau_t(s)\}.
\]

这里可以用向后归纳证明固定核的动态最优性。它是新的正则化问题；KL 放在 g 外面会改变一阶条件，路径总 KL 也不能直接替代这个嵌套量。固定 λ=0.05 不构成已解某个 KL 预算约束的证明。生成器 θ 也改变时，动作 KL 不包含 core、emission 和初态变化的全部路径代价。

[Todorov 的原始 KL-control 论文](https://proceedings.neurips.cc/paper/2006/file/d806ca13ca3449af72a1ea5aedbed26a-Paper.pdf)针对特定 additive Markov 控制结构。这里没有把非线性 harmonic Bellman 宣称为线性可解，也没有把概率表上的全局解宣称为共享神经参数上的全局解。

### 20.3 Encoder 和完整联合梯度两项证明已经完成独立交叉检查

第 19 节的三个文档现在均有独立 peer 结果。Encoder 的 27 个完整有限律、6,912 个全状态政策和 432 个压缩政策逐字段复算一致，20 个律存在严格压缩损失。W1 扩展另完成 27 个 Dirac／度量缩放精确检查，保留最优值 Lipschitz 与一般政策界之间的区别。

完整联合梯度控制变量的 12 个有限律、72 个事件和 768 个二次型探针也全部复算一致。第二实现用方差极化重建 A、b，用 Cramer 行列式求解最优系数；其方法独立于原消元程序。条件 Q critic 在一个例子中使完整梯度方差从 0 增至 25/18，同次样本拟合 critic 还可把非零平均梯度 1/2 抵消成 0。这些反例限定了“critic 越准越好”和“先用当前结果拟合再校正当前梯度”的适用范围。

Peer 回执 `portfolio_math/ENCODER_AND_JOINT_CV_INDEPENDENT_PEER_V1.json` 的 SHA256 为 `caf7aa4da1f5ef9ec8e3a60993231df9fbd6ff8843dceb76bbc453a78b9f4f81`。真实 encoder 的全历史误差和真实联合梯度的总体方差仍需数据与条件验证；冻结的 action-CV λ=0/1 研究没有被事后改成另一个最优系数实验。

### 20.4 Temporal v2 已有一个真实新源结果，接续的未知作业没有被重复执行

新源 `7a3f80…30f9d` 的第 000 步在明确归属的 qiqian Colab 实际完成：89 次数值 API、114 次 autograd 的完整人口通过。原归档为 1,022,512 字节、511 个文件，SHA256 `ba8a6afb53f1782347d57d8d2ec57f32ef0b59440314c11b956dfa5ba8c4b34d`。其环境的 18 个字段完整保留；后续资格和正式步骤须使用完全匹配的环境。

外层首次回收遇到真实 schema 差异：job 级字段是 code_sha256，cloud receipt 内是 payload_sha256。旧驱动索取错误字段，在原 000 成功后、下载之前抛出 KeyError。修正程序保留两级绑定，仅读取同一个原始作业并完成全档验收，没有重跑 000。零个已验收任务不能被解释成零个已执行任务。

之后接续程序只从第 001 步开始，保留原 273 步计划和容量门。原 001 作业 `b51751a2-ee3a-483b-924f-a800db0f9291` 仅提交一次；正常状态与五分钟后复查都返回 unknown／FileNotFoundError，无 cloud receipt，无法证明执行已经停止。本地原事件显示 dispatch 后先出现 HTTPError，随后状态文件缺失，且没有 iopub 文件。这只支持继续诊断入口／观察链异常，不能直接断定科学未执行。终端验收门正确停止，002 及后续均未启动。

全部原失败、000 完整回收和 001 unknown 已保存于 [temporal v2 研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-temporal-fitting-v2-20261208-456586)，当前证据提交 `ae44341d7f76068cc32d92c3644dbb087df3c127`。163 个 bundle 文件共 1,957,029 字节，根审查重建 Git root `5b0a162cbf062f4ab2c75a9bec1421c865cae73e`；原科学源不变，bundle 外 11,655 个父文件不变，main 未合并。新六块完整资格、24 个正式端点和完整 TEST 仍待执行。

### 20.5 Action-CV 源码与 Kaggle 输入容量障碍已落实到具体字节

源码 `acb4de…7ff7` 已固定 136 个成员，保留 111 个父成员；完整双臂研究仍是 2,560 TRAIN、15,680 SELECTION、25,600 TEST，共 43,840 个请求。实际资格在前，涵盖 64 请求、四个完整双 optimizer checkpoint 和八次模型更新。数值门要求同目标运行环境下独立执行原 2b2 核的完整 89／114 资格；不再把旧 Colab profile 硬套到 Kaggle。

[Action-CV 研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/ndu-action-conditional-cv-20261208-456586)的提交是 `c31370ce269c6d6569dd4c53cc89cd7f2aa3c103`。295 个文件共 4,382,123 字节已由根审查逐 blob、路径、mode、size 和本地 SHA256 核对；整树重建为 `238f32fd49d836d3ce873f6bee1a8b57488eead5`，父 main 的 11,575 个文件保持原字节。发布源码尚不是实际资格通过。

原 12 个完整模型及 registry 的压缩包为 94,896,536 字节，超出正常 private input 总 64 MiB 上限。按祖先分组并使用 64 MiB 字典做无损压缩后，实际归档降至 48,140,256 字节，SHA256 `05c219e63ec0e1d16b357a1cc2f60f48a92e6e57af0be8995e333a22342c0583`。第二个独立只读程序完整解压、逐 SHA 校验 13 个成员，再重读原始 12 个模型和 registry、重算压缩包 SHA；全部通过，没有 Torch 或科学计算。三个正常输入合计 48,572,536 字节，保留全部原模型人口。接下来仍要验收正常提交入口、同源同环境资格和全部原始结果回收。

### 20.6 真实递归 Hepta 的实现已封存，执行资格继续

桥接 v2 源 `79358519…e14388` 含 90 个文件，81 个 temporal v2 父成员字节完全相同。相对前一未执行版本，唯一模块差异是失败账本：树计算本身零 optimizer step，继承组件测试可能执行自己的 optimizer fixture，不能把组件失败一概记录为零更新。该计数修正没有改变科学目标、协议或 72 树人口。

完整 97 成员包和 11 成员 overlay 均逐字节验收；根检查独立重建全部 4,800 个随机流身份。注册的 14 个同源同环境资格块包含数值核、58 个组件测试、12 个树 cohort；树部分将实际执行 1,752 个 core transition、1,296 个四模态 bundle、5,184 个媒体文件和 288 次 autograd。每棵树保留完整梯度、action／kernel／emission 三个完整分量与 None 模式，并要求实际出现 generator→actor 梯度路径。

源码审查只能确认约定和实现一致；实际资格尚未执行。完整梯度等于三分量之和是接线与代数检查，不能充当独立真实梯度 oracle。中间完整 neural state 未全部保存，state hash 可以绑定原始 trace，不能凭它重构未保存的 forward。有限阶截断和 scalar 舍入界仍属于明确的理想条件抽样律下，不声称完整浮点／伪随机程序的无偏梯度或全局神经训练最优。

原始 Kaggle 归档的 93 个父范围中，当前 90 个已完成。缺失段仍沿原 kernel、version、文件和区间做有界只读恢复；对再次超时的 078 已审定两个连续 4 MiB 子范围，各执行一次，最终必须返回原完整文件的大小与 SHA256。原失败 partial 全部保留，不用成功子集替代科学人口。

当前还需推进的实际门是 temporal 原 unknown 的明确归因与合法接续、action-CV 完整新资格及正式对照、递归 Hepta 全原始资格、多步 proper fitting 的完整独立评价。自然语义规模、GPU 数值资格、物理风险与生产恢复仍是独立开放项。新的数学结果和源码保存已经明确增加了可审阅的实现内容，尚不构成所有原目标完成或连续主动 20 小时的证明。

## 21. 递归目标的校准边界、可实现的组合证书与原始档案恢复

本节为 2026-12-08 11:28 America/New_York（16:28 UTC）的工作快照。三个并行方向仍在推进：原始科学档案独审与默认 native 测试修复、正常 Colab／Kaggle 执行链、数学证明与独立复核。没有创建按小时续研任务；没有把准备耗时、等待或运输时间计作科学计算成功。

### 21.1 非线性递归不自动保留 properness，信息时序决定偏差

第 20.1 节的正面 proper scoring 构造，保证的是指定层次上的 inverse expectation。令

\[
g(z)=\frac{z}{\beta+iz},\quad \beta>0,\ i\ge0.
\]

如果报告在正确的信息时刻提交，其他项与报告无关、条件转移核相同，且各条件风险的最优报告能够联合实现，那么 g 的严格递增性与条件期望的单调性可以逐层保留最优顺序。共享神经参数不一定能同时实现各状态最优报告；仅有无条件正概率也不能推出每个非平凡根状态上的严格改善。

两个精确反例说明不能跳过这些前提。第一类先提交 Bernoulli 报告 p，再揭示 Y，然后对 Brier 条件风险应用 g。对内部真实 q，i>0 且 q>1/2 时，真实报告处的导数严格为负：向众数增加概率会改善这个递归目标。q=1/2 的零导数也不是充分证据：取 c=β=1/10、i=s=1，真实报告的目标为7/9，端点报告却为17/24，后者更小。

第二类保持外部目标 Y 隐藏，但中间信息已包含两个独立生成粒子。使用严格 proper 的 joint delta-kernel U-statistic，原 flat inverse 风险仍以 p=q 唯一最优；先对粒子条件期望应用 g 后，最优报告变成

\[
p^*=\frac{Aq+Bq(1-q)}{A+2Bq(1-q)},\quad
A=\beta+i(c-1)/s>0,\quad B=2i/s,
\]

\[
p^*-q=\frac{Bq(1-q)(1-2q)}{A+2Bq(1-q)}.
\]

对于内部、非均匀 q 和 i>0，该最优点严格向1/2移动。这里的方向与前一类相反。当前 bridge 使用的 i=1/4、β=3/4 也不能避开这一问题：取 q=3/4、c=3、s=4，正值 payoff 仍在[1,2]，最优却是87/118。真实报告的最终 inverse value 为4145/5756，偏移报告为1088/1511，相差567/8697316。这是精确条件期望下的目标差异，不来自有限阶截断、Monte Carlo 或浮点误差；也不是对当前实际模型分布已经偏移的观测结论。

作者检查覆盖486组有理参数、3,888个条件结果和2,968个完整平方恒等式。根的独立审查另以11个形式不定元验证9个多项式系数恒等式，直接核对全连续域二次最优点、两个偏移式、正曲率与边界条件；log-score 的对应局部方向使用解析单调性，不声称有理数对数实验。主反例、当前 bridge 参数反例与通式均有独立回执。

实现含义是：**联合分布拟合与动态风险偏好都必须明确建模。** 更准确的核、更好的 critic 或更完整的反向传播可以改善实际递归目标的优化，但不能自动将该目标改成 calibrated generation。可以保留独立 proper 训练目标，或在动态 NDU 优化中加入明确的联合分布校准约束。

证据：`RECURSIVE_PROPERNESS_AND_CALIBRATION.zh-CN.md`、`RECURSIVE_PROPERNESS_CURRENT_PROFILE_WITNESS.zh-CN.md`、`RECURSIVE_PROPERNESS_TWO_PARAMETER_FAMILIES.zh-CN.md`；根回执 `audit/RECURSIVE_PROPERNESS_ROOT_PEER_V1.json`（88d14b7d…）、`audit/RECURSIVE_PARAMETER_FAMILIES_ROOT_PEER_V1.json`（6f449ddc…）。

### 21.2 冻结完整政策后，可以得到带校准与预算约束的全局组合证书

考虑一个明确可实现的子问题：完整政策 R₁,…,R_J 已冻结，每个政策包含自己的 encoder、生成核、动态决策和 STOP；在看到输入及内部随机性之前抽取一次政策索引。令 m_j=E_{R_j}[1/G]>0，联合输出分布列为 P_j。对全局单层 harmonic 目标，组合权重 w 满足

\[
U(w)=\frac1{m^Tw},\quad p_w=Pw.
\]

如果联合 kernel 的矩阵 K 半正定，校准与预算问题

\[
\min_{w\in\Delta_J}m^Tw\quad\text{subject to}\quad
(Pw-q)^TK(Pw-q)\le\varepsilon,\quad Cw\le d
\]

是凸优化问题。对可行 w 与非负乘子 λ、γ，设 L 为拉格朗日函数、v=∇L，单纯形一阶残差

\[
\rho=v^Tw-\min_jv_j\ge0
\]

给出一个无需相信优化器“成功”标记的下界 ℓ=L(w)−ρ。故可证

\[
0\le m^Tw-m^*\le
\rho+\lambda(\varepsilon-h(w))+\gamma^T(d-Cw).
\]

正的成本下界还可以转成 harmonic utility 上界及最优差距。完整文档同时给出向已证可行 baseline 混合的修复公式，以及 m、h、C 在整个单纯形上的统一估计误差如何进入可行性和目标差距。仅在训练点上的拟合误差不够；未知 q 的常数项、跨输入条件目标以及完整输出联合律都必须在具体数据协议中定义。

作者 exact solver／certificate 程序已实际完成。根独立复核两政策解析解、44个残差证书、5个修复和12个有界误差世界；另构造三输出四政策的秩亏例子，两个不同权重具有同一个输出分布和目标，完整平方恒等式在连续可行域上证明其最优。这说明组合权重一般不唯一，不影响目标证书。

这一结论覆盖冻结政策的组合凸包，不能扩张为同时训练共享神经参数 θ 的全局最优。完整政策的一次抽签也不能直接写成状态不含索引的固定混合 Markov generator。它为当前项目提供一个可以先实现、再扩展的、精确定义的 output portfolio 层。

证据：`FINITE_POLICY_CALIBRATION_CONVEX_CERTIFICATE.zh-CN.md`，实际代码 `portfolio_math/finite_policy_calibration_qp_v1.py`；根回执 `audit/FINITE_POLICY_CALIBRATION_ROOT_PEER_V1.json`，SHA256 `3ede2e1fab77af59a7aac434ef1c8ccada992ba87e8dffe8c3884d7ebdd97c81`。

### 21.3 Harmonic HJB 的残差可以控制政策差距，但必须保留正确风险曲率

在固定 θ、真实 Brownian Markov 动力学、正有界 payoff 和合法控制集下，令 W=1/U。inverse HJB 对每个动作的算子为

\[
F^a[v]=v_t+\mathcal L^av+\delta^av-\ell^av^2,
\qquad\inf_aF^a[W^*]=0.
\]

对于正、有界、可使用 Itô 公式的候选 v，假设终端误差的全域上界为 e_T，`|inf_a F^a[v]|≤ε`，实际可行 selector 的优化误差不超过η，且0≤δ≤D。定义 I_D(τ)=(exp(Dτ)−1)/D，D=0时取τ，可证明

\[
0\le W^\pi-W^*\le
2e_Te^{D\tau}+(2\varepsilon+\eta)I_D(\tau).
\]

若两政策的 inverse value 均至少为a>0，utility 差距再除以a²即可。证明使用每个实际政策的 BSDE 差方程和条件期望，不要求最优 W* 本身光滑。含 STOP 的 obstacle 符号为 `min{h−v, inf F[v]}=0`，比较双方各自的停止时刻；不能强制它们在同一时刻终止。独立 peer 增加了早停和晚停两个解析例子，确认符号、积分负号和不同停止时刻的差距界。

映回 utility 变量 V 时，正确的状态风险曲率是

\[
M_V=\nabla^2V-\frac{2\nabla V\nabla V^T}{V}.
\]

只有真正同时作用于共同 Brownian 噪声的线性组合 Σ(w)=∑w_jS_j，才产生含交叉项的局部二次目标。若 M_V半负定，则 Q_{jk}=−tr(M_VS_jS_k^T)半正定，可以用 simplex KKT 求该局部动作问题。随机选一条生成路径的局部 relaxed control 通常使用 ∑π_jS_jS_j^T；二者不是同一个协方差。

一个精确例子给出正确权重(1/3,2/3)和目标8/9；忽略共同噪声交叉项得到(11/27,16/27)，真实损失5/729；忽略 NDU 梯度曲率得到(1/15,14/15)，真实损失4/45。该例仅说明漏项会改变最优动作，不证明真实高维模型的 Hessian 符号或实际控制收益。

作者与独立 peer 分别完成1,458个 reciprocal jet／action 恒等式、81个 min/sup 恒等式、189个政策残差界例子；peer 的逆 jet 来自 V·W=1 的微分方程，未导入作者模块。实际 Hepta 的跳变、重置、离散命中、未知算子和有限数据残差仍需分别处理，采样 MSE 不能改名为全域误差证书。

证据：`HARMONIC_HJB_RESIDUAL_AND_PORTFOLIO_CERTIFICATE.zh-CN.md`；作者回执 `audit/HARMONIC_HJB_CERTIFICATE_EXACT_CHECK_V1.json`，独立回执 `portfolio_math/HARMONIC_HJB_INDEPENDENT_PEER_V1.json`（d2864063…）。Merton 与 Duffie–Epstein 的原始模型提供背景，本节的特殊 harmonic 变换、证书及反例为本轮推导，不声称原论文已证明这些神经生成结论。

### 21.4 旧 Kaggle 九个原文件已完整恢复，六端点科学口径按原源码核对

原 kernel 150387166、version1 的93个父范围已完整取得。078的两个4 MiB子范围各有独立原 RPC 回执，完整组合后仍要求原8 MiB父范围及最终整文件 SHA；没有把两个回执伪装成一次8 MiB读取。082、089的单次恢复也完成；先前所有部分读取与失败原件保留。

未修改的完整文件收集器最终验证九文件共750,841,457字节，全部原始整文件 SHA相符。另一个只读程序又重读七个完整 tar，验证69,127个 regular member SHA，核对49个源成员及源 manifest；原 wrapper/source/execution 也与原身份一致。恢复闭合的是这些原始字节，科学结论仍在审查。

特别核对原36303源的 `INITIAL_OWNER_ARM=joint_bound_k1` 后确认：此次六个 ordinary K4 端点不拥有 initial DEV。它们各自应有256次训练更新和16×15个 final DEV；initial DEV 由另外两个 joint_bound_k1 owner负责，仍属于其余14个原端点的 unknown 范围。不能要求这六份档案包含原计划不属于它们的初始评价，也不能据此宣称完整20端点或全部模型比较已经取得。

证据：`runtime/original_kaggle_ordinary_v1/recovery_metadata_v3/whole-original-files-v1/RECOVERY_RECEIPT.json`（b0a99762…）、`audit/KAGGLE_FINAL_ROUTING_ROOT_REVIEW_V3.json`（bd5fa25e…）、`source_audit/ORDINARY6_STAGE_RESULT_V1.json`。其余14端点没有重跑。

### 21.5 新资格保全与明确的服务端拒绝

Action-CV 的正常 Kaggle entry 已独审三版：全部数值资格与神经资格使用独立 fresh process、原科学源及完整人口；子进程超时或异常后先停止自有进程组并确认静止，再归档。完整归档超限或其他验收失败时，保留原完整失败档与可取得的完整原始树，不截取“成功部分”。正常成功必须同时具备科学门通过和完整原始字节保全。

原 qiqian 请求的正常 plan 成功，execute 停在输入阶段。官方诊断返回 HTTP403／PERMISSION_DENIED，具体权限为 `datasets.get`；无 kernel submit、无新数值或64请求资格。原请求和输入账本只读前后 SHA一致。该原资源不继续尝试访问。

另一个已连接账户 sunfo 的正常官方能力观测确认 fosun1/37790899 身份。新逻辑任务仅创建它自己的独立私有输入资源，三个原输入及科学入口均不变；entry与上一版的非 CONFIG AST一致，CONFIG只变任务绑定和输入 manifest SHA。现成 adapter 要求完整自有 MY inventory、无旧写入／ack、正常账户 lease、准确 create acknowledgement和最终私有资源／文件人口核验。403本身不作为不存在证明，也不将原 alexqipku 的资源转给另一账户读取。

首次 sunfo normal plan 因 TRANSPORT_ERROR返回 NO_READY_ACCOUNT，随后同一逻辑任务的正常 inspect明确 REQUEST_NOT_FOUND。完整失败已保留，根审查准许同一候选一次有界正常 plan恢复；只有全部身份、字节、预算和正常预留匹配，才执行一次。快照尚不声称该新资格已运行成功。

Action-CV 的独立 raw auditor也已准备：对完整封源136成员、全部24组五形式梯度及 None、40个TRAIN请求、四组完整初末 checkpoint和双 Adam进行原文件检查，并从保存的 frozen critic参数与每个节点的完整features重建全部七动作输出。它不把仅保存的 codec parity hash冒充重新计算未保留的第二份梯度，也不把 observer分数核对当成自然语义质量验证。实际64请求尚未取得，因此此 auditor目前仅完成格式、源成员和纯合同检查。

证据：`audit/ACTION_CV_KAGGLE_ENTRY_ROOT_REVIEW_V3.json`（4ef0143e…）、`audit/ACTION_CV_SUNFO_BINDING_ROOT_REVIEW_V1.json`（dd963168…）、`audit/ACTION_CV_RAW_AUDITOR_ROOT_REVIEW_V2.json`（56e62564…）。Temporal原001仍unknown，未提交002；递归Hepta桥的14块完整保全与准入正在准备，尚无实际树资格。

### 21.6 默认 native 超时已定位到测试夹具的重复大文件校验

五 pair 默认测试在第一个子进程创建前，就把318,323,272字节的整个测试 ELF当作两份子程序复制，并在安装、每个绑定准入和启动前反复校验；合计16次完整 SHA读取，约5.09 GB。原始残留目录中所有生命周期仍在 generation0，尚无 lease或warm marker，时间分布也与这些校验对应。该证据支持启动前准备瓶颈，不能归因于子进程 adoption协议。

最小候选保留原子程序处理逻辑和全部五 pair、PID、generation断言，把它移入显式专用小 fixture binary；已有两个原默认60秒检查放入同一个 max_threads=1测试组。生产验证器、debug profile、feature和watchdog不变。根已审六文件差异并准许实际格式化、metadata生成、默认构建和原目标测试。首次准备发现缺少 DotSlash/Bazel，原失败保留，正在隔离工具目录安装固定官方工具并继续；不能把候选源码或此前debug=0通过报成默认配置已通过。

本轮数学与工程内容已进一步具体化，但稳定动态优于强固定的实证、完整新训练与TEST、自然语义数据和codec规模、GPU数值资格、物理风险、生产恢复及一般非凸训练全局最优仍是不同的开放问题。继续按原目标推进，不把某个有限证书或某次原始文件回收等同于全部闭合。

## 22. 联合校准统计接口、六端点原始科学审计与独立 CPU 资格（12月8日12:34纽约时间快照）

本节继续原研究目标，没有创建每小时自动化。临时工作区在17:18 UTC附近离线，17:23 UTC恢复；恢复后关键文档和回执均按原SHA核验一致。远端已经提交的任务没有因界面断连而重新提交。该段连接中断不被追认成额外神经计算或连续主动研究时长。

### 22.1 同时统计误差终于接到了组合证书，但真实模型的证书仍需数据

第21.2节的凸证书假设整个simplex上存在统一系数误差。本轮补齐了一个可执行的数据契约及其证明：独立训练后冻结J个完整政策，定义真实输入总体和外部条件目标；每个独立输入簇，对每个政策取两条独立完整路径，并取两个条件独立target。联合kernel作用于实际完整交付，不省略输入条件。

按条件MMD展开，真实系数为A、b、c。对称的跨复制组kernel均值提供无偏A估计，生成/target配对提供b，独立target pair提供c；同一完整路径也估计inverse payoff和实际费用。簇内系数可以相关，不把四个文件、15个相关mask或反事实分支当成额外独立输入。两组完整生成执行之间必须条件独立；同一复制组内部的不同政策可使用共同随机数。生成路径与后附的外部评价目标已在符号上分开，避免把评价路径错误地说成独立于自己的目标。

对L个费用约束，设

\[
M=J(J+1)/2+J+1+J+LJ,
\qquad t_n=\sqrt{\log(2M/\alpha)/(2n)}.
\]

有界簇均值的Hoeffding界与有限并集界给出一个概率至少1−α的事件，覆盖全部系数，因此覆盖整个连续simplex。权重及非负乘子可以在看到审计系数之后选择，再冻结用于未来部署输入；不需要为无穷多个权重另作并集界。继续用这份审计集训练θ、改变kernel或追加端点，不在该保证内。

一个关键修正是：无偏A估计可能不是半正定。例如delta kernel下可实际得到矩阵[[0,1],[1,0]]，其simplex切向曲率为负；直接套凸切平面会给出错误下界。若将计算矩阵修复为有证据的PSD矩阵，修复幅度ρ_A必须加入置信界。包括数值误差后可取

\[
e_h=4t_n+\delta_A+2\delta_b+\delta_c+\rho_A,
\quad e_m=(1/g_- -1/g_+)t_n+\delta_m.
\]

以收紧后的估计约束检验候选真实可行，再在原cap的Lagrangian中计算残差，就得到真实总体inverse-value的下界和utility gap。只有一个target时不能用k(Y,Y)冒充条件target常数；可以报告相对基线风险，但绝对校准还需要独立的基线界或已知条件目标机制。

主文的概率结论是解析证明。作者与独立peer使用不同有理条件律，各自枚举128个完整二元结果，核对系数期望、非PSD反例、单target偏差、条件/边缘区别；peer另核三组真实弱对偶与utility差距。根完整读取peer源码与回执后接受，未把这些有限算术例证冒充概率覆盖实验或真实Hepta总体证书。

样本规模也已明确。J=4、L=1、α=0.05时，16个独立簇给出的保守采样校准误差4t约1.8472，256簇约0.4618，10,000簇约0.07389。仅让该项低于0.01的充分条件是545,950簇。这不是必要样本下界，更不是批准数百万条路径；它说明小资格实验不能凭此宣称1%的总体校准。已知有限机制精确求和、相对风险或另外证明的方差敏感界可以另行节省样本。

证据：`UNIFORM_CONDITIONAL_CALIBRATION_CONFIDENCE.zh-CN.md`，SHA256 `760455b3819a4b94fecb65f39c76f9f4f53bd6cd80b18f44b0f08759fd3ba5d2`；作者回执V3 `844c6e2c…`；独立peer `0bc3db0d…`；根接受回执 `d6eaed57…`。背景使用Gretton等的原始kernel论文与Hoeffding原始论文，具体完整政策统计接口为本轮推导。

### 22.2 HJB 还必须计入真实生成算子与近似模型的差异

此前HJB证书把真实算子视为已知。新增推导设同一个真实合法动作集上，对候选v有统一算子误差sup_a|F^a[v]−Fhat^a[v]|≤ζ；近似算子的残差和可行selector误差分别为εhat、ηhat。直接比较真实可行政策，可得到

\[
0\le W^\pi-W^*
\le2e_Te^{D\tau}+(2\widehat\varepsilon+\widehat\eta+2\zeta)I_D(\tau).
\]

2ζ系数有可达到的确定性漂移反例；只加一次ζ会错误，分别粗略转换残差与selector则会得到有效但较松的4ζ。漂移、真实协方差、折现与running utility的系数误差可通过v的一阶/二阶导数界转成ζ。这里必须使用实际协方差和全部合法动作，不能遗漏一个动作后仍声称完整最优性。终端与STOP边界也保留各自真实时刻及正值barrier。

作者972个系数例、15个紧例与27个终值例已经完成；根另从真实可达漂移区间重建15个紧例和60个分段控制恒等式，12次核对单ζ公式失败。原基础证明字节不变，增补单独保存。这仍是有前提的固定模型证明，没有测出真实高维Hepta的全域ζ。

证据：`HARMONIC_HJB_OPERATOR_ERROR_EXTENSION.zh-CN.md`（161e432d…），作者回执4be3d2a5…，独立根peer `dd96d71c…`。

### 22.3 新 proper training 草案与不能归零的 decoder 失配

新的研究草案把输入总体、条件target、完整实际交付律和控制策略分开。拟采用64个有限潜在配置，经原renderer和codec生成完整四媒体，按全部公开输入字节分组，用精确有理先验计算条件posterior。模型只能收到public字段；target从对应posterior独立重抽，不向模型泄露source ID、潜在标签或目标。

在固定三次shared后STOP的控制下，每个学生粒子是一条从同一public重新初始化的独立完整路径。完整联合kernel与四边缘kernel的对照，检验跨模态依赖学习；不是把旧仓内joint kernel误称为四边缘目标。一个四点反例中两种分布四个边缘完全相同，但image与video中对应帧一致的概率分别为1和1/2，joint Gaussian kernel能区分，而四边缘之和不能。

这个模板目标在当前固定emission sigma=0.035的模型类内不可精确实现。64模板的一个背景像素都为code10，而任意Gaussian均值经sigmoid/uint8量化后落在该code的概率最多约0.8632683。随机core/均值的混合不能突破逐状态上界，因此每个输入的理想条件总变差距离至少约0.1367317。这个数不能直接改名为同数值的MMD界。

新实验因而只能先检验失配模型类内的proper-risk改进与联合目标辨别力；不以零误差为通过条件，不关噪声或重抽输出强行通过。若需要可实现性研究，另定义冻结同架构stochastic teacher的独立profile，不与有限模板任务混用。新数据表、codec全读回和梯度资格尚未完成，16-run/24-update人口只是资源估算候选，训练与SEL/TEST样本数尚未封存或执行。

证据：`PROPER_JOINT_DELIVERY_TRAINING_DRAFT.zh-CN.md`，SHA256 `942c5c129490c6b5cb334db4d7ef42f5848bebd499f4874f17730580ea90ecc6`；12个实际源文件pin及高精度噪声参考在32196f9c…，16独立tuple与8复制负控的纯算术回执17f4f138…。这些纯检查没有生成新媒体或神经训练。

### 22.4 六个 Ordinary K4 端点完成独立原始科学审计

在九原文件与69,127成员的完整SHA恢复基础上，独立审计器实际核对了11个嵌套inventory、22个原始checkpoint的tensor/Adam/history、10次原祖先导入，以及六个正式端点的1,536次更新、23,040个TRAIN case、1,440个final DEV case。原资格还包含四次更新、60个TRAIN和60个DEV；总计24,000个实际媒体文件完成独立decode。正式训练保存的92,160个latent条目和正式DEV的46,080个latent条目按原人口核对，它们不是24,000个已decode文件的替代名称。

初版独立审计中两个joint_bound端点因参考归一权重的指数相消，出现约8.53e−11和6.62e−11偏差，超过原5e−11门。原失败保留，参考算法改为shifted exponential后重新只读原数据；门槛没有放宽。V2审计原job实际成功，38.322秒，4,446,180次算术检查无失败，最大scaled偏差约4.7780e−11。

结论仅覆盖已保存的原始证据。没有重新运行model forward/autograd/optimizer；缺失的神经state、score和raw gradient没有伪称独立重建。TRAIN kernel scalar缺少原class laws的部分只核hash/history；第二个恢复live instance未保存，也没有追认为独立复演。六个K4端点不拥有initial DEV，其余14个unknown端点没有补跑。不能据此宣布原20端点研究全部完成或某个模型获得新效果优势。

原科学独审REVIEW SHA256 `1065ff2cc6599ef6d6f9c1ed666c69e5e8bf6ab15907eab13e3284eaac0165c8`；原成功job `1a256a7a424-e37d-1d445`。30个精确文件400,647字节已发布到 [Ordinary6原始审计研究提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/811cc0348ca8d4791e686ce9d7da9d903b0c697e/experiments/multimodal_output_portfolio/ordinary6_raw_review_20261208)。包含原失败和修复后的独立审计；完整1,500行case CSV仍在远端按原SHA保存，提交内的描述性摘要不冒充完整CSV。

### 22.5 云端未知、明确拒绝与真实容量纠正

原Action-CV qiqian输入查询HTTP403不再访问。独立sunfo正常plan成功后，仅一次execute在第一个StartBlobUpload返回结果未知；无已保存upload acknowledgement、无dataset create acknowledgement、无kernel资格。不能重复上传并把新结果当作原请求的回执。

递归桥接网络入口3683df8f…经过完整源码与14块人口审查，正常plan成功，唯一execute在submit遇到HTTP499。原normal inspect明确给出MAY_HAVE_BEEN_SENT；随后同一原ref的正常精确GetKernel又返回HTTP403、权限kernels.get。后者只证明查询被拒绝，不能证明原submit没执行。此原资源停止访问，不换账号查询，不重投。Temporal原step001依旧未知，后续step002未执行；最新只读状态的IntegrityError按原回执保留。

当前实际安装的v12统一回收工具默认64MiB、硬上限1GiB。先前wrapper中声明的3GiB/6GiB不是工具的实际准入能力，已明确纠正；没有修改guard或通过分拆回收绕过该上限。这项发现影响新的完整结果回收规划，不把旧已实际完成并按原SHA核验的回收作废。

为验证当前可直接访问的环境，新增一个独立ROG CPU资格profile。它使用7935原科学源、全部97包成员、四个原祖先和同一14块接口；不复用其他环境的资格。纯前置实际检查0.237秒通过：1CPU、4GiB、nice15、约251.7GB可用空间，97源/4祖先全部SHA一致。随后唯一启动job `1a256abd1f9-e37d-1d483`，已经实际完整通过14块、72树、5,272媒体及原Torch collector；同一18字段profile包括Py3.12.3、Torch2.10CPU、NumPy2.2.6、Pillow13及确定性单线程设置。科学与准入阶段164.663秒，含完整归档总191.347秒；实际观察到的cgroup峰值约2.146GB，无OOM。该时间是实际完成耗时，不人为延长以充作20小时研究。

新任务的17,370个完整raw成员共1,835,287,713字节，逐成员重新读取并核验后，完整归档858,702,716字节，SHA256 `bbb0b36fcad40c7cc35c4e7dcf7a2acf010d4864e4ae5be21da1f3e33969dd58`。原NDU_RESULT为306465c3…，QUALIFIED为78b9fc09…。原档留在自有ROG目录，第二独立审计将直接检查全部实际梯度向量、None、Gram、树、媒体与标量；不会只凭metadata或源作者collector宣布独立科学复核完成。该环境资格不能调和原未知云请求，也不被合并成额外独立统计样本。原先优先使用Colab/Kaggle的请求和失败均保留。

### 22.6 原生五进程测试仍开放；证明已发布不等于原目标完成

专用fixture在默认debug/features下构建成功，但v1仍约261.5MB。v2仅缩小其三类response的Serialize依赖，并用新检查与生产类型比较完整wire bytes及typed roundtrip，测试通过；fixture仍为260.8MB。默认实际结果为兼容检查0.005秒、closed-probe0.004秒、two-pair44.592秒通过，five-pair两次在60.004秒超时。原60秒门、retry、生产full-SHA验证都未改变，所以这项blocker仍开放。

下一候选恢复完整生产request/response类型，仅对测试fixture的DWARF进行正常构建时无损压缩；必须证明调试信息解压后字节一致、机器/ALLOC节不变，不strip、不修改全局debug配置。该候选尚未执行验收。

此前递归properness与有限完整政策凸证书已经发布研究分支 `research/ndu-policy-calibration-20261208-456586`，commit `5a14e26627edab80e0cb6b57094bcd8f0dbd95a2`：49文件442,824字节，完整Git tree和父主线11,575文件不变均已核验。新统计接口与proper训练草案另有 [14文件106,280字节的研究提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2bd91c380da0f0a6533680ca27a62198e01c220d/experiments/multimodal_output_portfolio/calibration_statistics_20261208)。根对该提交及Ordinary6提交的全部文件Git/SHA256和完整主树再次核验，回执 `f357b6fb…`。新HJB扩展与当前工程证据继续保全。main未合并；一般神经全局最优、稳定动态收益、自然语义规模、GPU与mixed precision、真实物理风险及生产原子恢复仍不能宣称已闭合。

## 23. Action-CV真实资格、完整条件目标数据与输入自适应组合（12月8日13:30纽约时间快照）

继续原任务；没有创建小时自动化，也没有为凑运行时长扩充实验人口。这里将实际完成的资格、独立原始审计、已封存但未运行的新任务及仍开放的效果问题分别记清。

### 23.1 Action-CV在独立ROG环境完成实际资格及两份原始独审

根逐函数比较原入口与新的owned CPU入口，确认原89数值API/114 autograd、完整神经资格和安全保全逻辑不变；仅替换原云输入与调度环境的绑定。先执行2.699秒的0NN预检，读取三份原输入包全部226成员，再唯一启动真实资格job `1a256c806da-e37d-1d615`。本任务没有重放任何旧云请求。

新数值结果 `9494b1702e655addc4b3834039ea07c9ef15945146d02db41b02dd5ebe714972` 完成89次API尝试、114次autograd以及原228 packet留存。随后同一18字段profile下的神经资格完成64个请求、256实际媒体、80个core记录、24组完整梯度槽、四个训练槽的八次model更新和八次critic更新，以及四个原checkpoint恢复检查。资格 `ec8b937cc3c67747c13c32ac597bdecbcc4a8ec2d128aa283bb8eb3a47696528` 实际通过；科学及准入40.053秒，含完整留存49.921秒。

完整归档261,875,936字节，SHA256 `aab3d56ba82ae5e4c2ec708edcc3ecd0ba0f8a60e607d87c6517b09fe1e68102`，全部1,489成员共887,339,325原字节均读回。它留在自有ROG原目录；本地取回的是637个精确metadata成员10,301,009字节，没有把metadata包冒充完整原始归档。

此前已独立审过的b9e13原始审计器随后实际读取本次完整归档，RESULT `c30700030abe5e59c1bd6a6262ec230566027c02a780848ff868bc98367cc25c` 为 `passed_complete_readonly_raw_audit`、failure_count=0。其实际范围包括837科学成员、836个inventory项共712,615,838字节、64episode/256媒体/80core、24原梯度槽、四训练槽和双Adam状态；另以NumPy tanh及稳定求和独立重算59个frozen critic节点的全部七动作输出。没有新的forward、kernel调用、autograd或optimizer更新。

限制仍保留：full-codec reference capture的原始梯度数组未保存，只能核绑定；第二个restore的live内存实例未保存，没有独立重演；有限动作完整模型链式导数没有再次backward。该神经审计只检查新数值结果的来源和同18字段绑定，没有独立重算其684数组。为此另行执行了4.768秒的只读ROG映射：按原完整inventory复制source、reference和scientific_result三组原字节，共476文件；原完整inventory和归档的前后身份均不变。

此前独立数值reader保持原源码，随后在job `1a256dcc352` 实际读取本次映射，0.252秒通过全部228 packet、684数组、1,056梯度标量、32次预期拒绝及16组普通路径各21数组的逐字节对照。原门未放宽；最大相对偏差分别约score 1.64e−13、transport 7.68e−13、probability 6.73e−14、log-mass 4.41e−11。原结果 `819ab8379ccc9413af118f61a84f140ce3eb44a22e688e6a721de3f45c64a0e1` 绑定本次ROG实际18环境字段，RNG前后不变，没有新增89/114科学调用。根接受回执为 `0fdc7a7634761e2ef9f30ab3deed9b342e1c82c84ac872281d70f33e33c41be0`。这不是跨环境数值等价证明。

资格成功证明本环境可以执行已冻结接口；正式研究的16端点、2,560 TRAIN、15,680 SELECTION、25,600 TEST共43,840请求仍未派发。该研究的输入条件critic是否提高真实效用，需要实际完整对照结果，不能由本资格推出。

### 23.2 新数据资格真实通过：全可见后验与有严格包围的完整联合核

新14文件源80,373字节已封为 `bdcdd5991c68a6398d7859a52b7c550013087b5af028e05b88f26e8fcd931057`。只抽取7935的三个原renderer/codec/kernel模块并逐字节保留，明确是部分依赖抽取；没有继承整份旧神经资格。六个新模块已完整读取、正常格式化并核AST不变，另外七个原文件保持原字节。源加协议的15-member包21,452字节，根逐成员回读通过。

固定人口为64完整模板、全部15 mask下960份七字段public输入、64模板加四见证bundle的272媒体文件，以及2,130个上三角pair的6,390次指数区间。构造条件等价类使用字段名称、dtype、shape及完整数组字节；配置ID不进入模型输入。精确有理先验先按完整public条件化，再推送到实际完整输出，重复输出的质量合并。所有有限条件target-target kernel常数都由完整Gram和精确后验求和，不用单个target的对角项替代。

见证要求mask10的完整等价类恰好为配置0和2，两个位置后验各1/2。四个交付tuple的全模态边缘相同，但image=video[2]的概率在匹配联合律和独立乘积律下分别为1和1/2。每个bandwidth的联合MMD平方为(1−a)(1−b)/4；三bandwidth平均的是三个完整联合核，不把不同bandwidth的模态均值错误相乘。

数值参考也具体实现：先在有界合法整数数组上用int64累积距离，并在运算前证明最大平方和小于2^63；audio域保持−32767…32767。完整距离≤8，指数参数≤400。将指数参数缩小到[0,1/2]，以精确有理Taylor S33/S32给上下界，再以192bit dyadic向外平方至原参数。全域绝对区间宽度严格证明小于2^-120；端点可以相等，尤其x=0。每个实际CPU核值与理想区间比较，保留完整绝对误差，固定门为10^-12；不声称未观察学生数组的全域浮点精度或相对精度。

根审查 `edf8ce91e1abfe471c9a9288123b0baee3cfdb60c68749cffcdf0c071ed09286` 批准一次生成及同环境全量collector重计算，1CPU/2GiB/nice15，每阶段600秒，原192MiB完整payload上限不变。薄入口d51612cd…另经根完整新函数与16安全原语AST复核，回执ef8b22f…。

唯一实际job `1a256dd154f-e37d-1d752` 已完整成功：资格子进程22.746秒，collector子进程6.035秒，总31.338秒。两阶段均核64模板、960投影、272媒体及6,390指数区间；得到560个完整public后验组和64个不同完整输出。四个模态边际律确实完全相同，联合MMD平方的严格区间约为0.07605951028654835。原资格3,571文件全部保留，完整运输归档3,601成员、91,302,836原字节，压缩后3,802,752字节，SHA256 `800863962f6fa3669c04e5c4f94b5af25146c69e5e086b3592485def0f9b57e2`；全成员读回成功。资格结果 `f2525114a7c3aba5db0641f71969b08569e915f79351b56d23799179cbe8c076` 和收集结果 `ecb39cd14998c79017d23c4916236c3614462301784fed3dfc31671cf76ef863` 的完整统计一致。

这次没有Torch导入、神经forward或optimizer更新。作者collector完成同环境重新渲染/重算与媒体读回，独立第二份数据解释器正在实现，尚未把它写成独立科学复核已闭合。现有σ=.035对模板原子律的不可实现性仍然存在，新资格不设零MMD门。

### 23.3 让组合权重依赖已见输入：凸性仍在，统计界必须随决策类扩展

新增推导令S=σ(X)为预先冻结的有限公开上下文，对每个s选择w_s∈Δ_J。完整策略本身可以继续依赖完整X；目标与校准先对同一个X的条件律计算，再对X|S平均。由每层核均值Gram的PSD性，全局单层调和目标的倒数仍为线性函数，校准仍为各层凸二次型的加权和，得到单纯形乘积上的凸问题。

对同一组全局非负乘子λ、γ，定义未加权分块梯度v_s，再取

\[
\rho=\sum_s\mu_s\left(v_s^\top w_s-\min_jv_{sj}\right).
\]

这给出L−ρ的真实弱对偶下界；约束互补和各层simplex驻点足以给有限类的全局最优。各层可在固定乘子下并行求解，不能把μ在梯度和残差中重复乘两次。平均校准/费用约束不等于逐输入、逐路径硬上限。

统计上的新风险是输入自适应选择可利用不同层估计误差的符号。两层误差分别为(1/4,−1/4)和(−1/4,1/4)时，合并后的每个策略系数误差为零，可每层选择估计较低的策略仍产生−1/4偏差；该误差表可由八个独立有界路径样本以1/256概率实际实现。这反驳证书向更大决策类的错误转移，不是否定原共享权重的Hoeffding定理。

对预先固定各层独立簇数n_s，联合控制全部K层的系数后，可取t_s=√[log(2KM₀/α)/(2n_s)]，全域校准采样误差为4Σ_sμ_st_s，并逐层加入数值/PSD修复误差。后续L、ρ、点积和倒数仍须精确或向外区间计算，系数误差不自动包括这些运算的舍入。蒸馏路由时保留同一个S的决策类并计入L1误差；若路由器直接使用类内更细X，则需对完整X覆盖误差，也不能再声称其相对原有限类最优值的差必定非负。未知上下文质量的TV证书须合并其失败概率。

主稿SHA `388ddb8136c58a85386ce190051b07bcc113c633dc5ab871018921d8c57c6bba`；作者纯Fraction回执V2 `c07b2cf279643ce9720ff81958a403139107eff9427511b78275ed19e371bdef`。已实际核三组不同μ的双绑定KKT、972候选/乘子残差、16个PSD系数误差world、36路由L1及72质量TV例、256个完整路径结果。

独立peer没有读取或导入作者checker，另建两上下文、三策略、四个细输入的有限律，实际核432个切平面/弱对偶关系、288个完整独立双bank及target结果的逐系数期望、72个统计/数值/PSD界、256个合并反例路径、九个路由L1和九个上下文质量TV关系，并用完成平方验证连续域双绑定KKT。最终原回执 `de9a77e3e805973683e8636af9211ffbdbd18fc75a41ff33eee3c8606b56e014` 为passed，绑定上述388ddb主稿；三条量词澄清已接受。这些有限见证不当成置信覆盖实验，也未认证真实神经模型全局最优。

### 23.4 原生测试修复定位到了调试数据成本及实际test-profile

完整生产request/response/handler恢复后，v3只对专用fixture使用正常LLD zlib调试压缩。默认dev构建95,142,160字节，同对象压缩重放逐字节等于Cargo；9节解压内容全等。但严格比较显示GNU build-ID变化、必要的ELF节表偏移变化，以及 `.debug_aranges` 的未压缩对齐16被链接器写成1。旧失败完整保留。

根取得实际Rust LLVM commit `1cb4e3833c1919c2e6fb579a23ac0e2b22587b7e` 的精确源码：它对整个输出计算自动build-ID，压缩时确实先将addralign设为1，再用于压缩头。根据[ELF gABI压缩头定义](https://gabi.xinuos.com/v42/elf/03-sheader.html)，不能把aranges对齐变化写成元数据不变。v4因而保留该节不压缩，其他八节继续无损压缩；不是删除调试信息或放宽生产验证器。

v4实际dev产物101,290,752字节；完整同对象比较52aa836f…通过，保留aranges原bytes/align16，其他八节解压和原对齐一致，全部其他ALLOC及PT_LOAD字节和padding一致。只允许精确定位的e_shoff字段与官方自动GNU descriptor变化，仍报告strict原字节门为失败，绝不写成两ELF全字节相同。正常生产full-file SHA、default features和60秒门均未改变。

随后 `cargo nextest list` 产生真正默认test-profile的fixture，与dev产物不同，前置门拒绝；该回执abb05fc…是零测试体的构建身份失败，不是新的60秒失败。保留该test产物后，只移走隔离target内该fixture的两个同inode链接，使原nextest list正常重新链接并捕获原对象。新的实际test产物101,211,992字节、SHA6965e2cd…与被保留的原test产物全字节一致；同对象比较bf9a3762…同样通过，未压缩原件261,517,352字节。

唯一实际测试job `1a256d8a580-e37d-1d720` 已通过全部三个原scope检查，JUnit无重试子节点：five-pair 59.480秒、two-pair 17.616秒、closed-probe 0.004秒。原60秒门、retry1、线程1均保持，实际为2CPU/8GiB/nice15；源码、Cargo.lock与测试fixture前后身份不变。原结果 `b64a76da21da6056088f34dd6f3fc559d4656f94a5082d3f5cec93e182ceb12a`，根接受回执 `efcec7c8085d1f93e916c24ec161b55f86677d06dfce8e18f442d88616c1a762`。five-pair仅有0.520秒余量，尚不能保证CI负载变化下的稳定通过；因此只授权一次相同对象的zlib9大小候选及原字节门，不做无限重试取最好结果。

正常Bazel元数据门也已实际通过：`just bazel-lock-update`及fixture/product两个target查询成功，tracked与untracked源码snapshot差异为空，两个lockfile不漂移。此处没有重跑全49包，也没有合并main。

### 23.5 证明持久化与剩余边界

HJB基础及2ζ扩展的14个原件，加README和manifest共16文件139,232字节，已提交 [HJB研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92012eaa9a0022a4dbd473c71673e2644760d4b6/experiments/multimodal_output_portfolio/harmonic_hjb_20261208)。根重新取得commit、完整bundle tree及branch ref，并重构整棵主树，确认原11,575主线文件不变。该提交不包含新神经执行或新证明重跑；main未合并。

桥接的357项metadata也已完整取回，第二位独立审计者正实现完整17,370成员、72树、144梯度packet、5,184桥媒体、528标量树与4,800随机流的只读解释检查。原组件另有88媒体和其实际优化器事件，不能把整个资格说成零更新。先前记录的约2.146GB是运行中观测到的cgroup峰值；终态cgroup已不存在，不能宣称这是整个任务最终峰值。

真实动态优势、正式Action-CV研究、proper新目标的训练资格与完整对照、自然语义数据、GPU数值合同、物理风险和生产恢复仍需各自证据。所有原云UNKNOWN及明确403状态不因新CPU成功而改变，原资源不重投。上述推进既没有完成全部原目标，也不将短资格延长或空等成20小时实验。


## 24. 独立原始桥接审计完成、正式 Action-CV 连续推进与新联合训练接线

**记录时间：2026-12-08 14:01:17 America/New_York；UTC 2026-12-08 19:01:17。以下是这一时刻的证据快照。**

### 24.1 已关闭的递归桥接原始审计缺口

独立 reader v2 `1d49be5b` 对原 `bbb0b36f` 档案完成一次全量只读审计。全部17,370成员、1,835,287,713解压字节、16份内部清单及72棵原树一致。它解读了1,752个actor包、1,752个core包、1,296个emission包，以及72份完整梯度和72份分量梯度，共4,944个原始packet；实际解码5,184个桥接媒体文件，逐项核对528个递归聚合节点及完整费用。全部72份原始case收据已在root逐SHA接收，计数求和与总表相同。

原完整梯度与action/kernel/emission之和的最大容差比为0.0004397652，完整Gram检查的最大容差比为0.0000206908，均使用预先冻结的2e−9绝对与2e−10相对门。公开observer与G的独立重算一致。115,800实际唯一操作credits和176,040反事实完整路径credits分别保留，不混为同一计算量。

第一版reader在所有档案字节已核完后，因为把内部终态收据名称写成TEST_RESULT而非冻结源码实际写入的TESTS而失败。原失败保留；v2只修改一个字符串字面量，随后读取同一原档。科学源、人口、随机流、数值门和原实验均未改变。实际reader没有执行神经forward、autograd、随机抽样或optimizer。

此项闭合限于原始记录和算术一致性。原桥接没有保存完整活跃神经状态，只保存了部分状态哈希；本reader不声称独立重算神经链式导数，也不把有限PRNG seed身份核对当作理想iid证明。原组件fixture的24次Adam事件与桥接树的0次更新分开记录。证据：`source_audit/bridge_raw_review_v2_actual/REVIEW.json`（ae9304c0），`audit/BRIDGE_RAW_REVIEW_ROOT_ACTUAL_ACCEPTANCE_V2.json`（a5470893）。

### 24.2 原生默认配置的原三项检查通过

v5采用一次明确的zlib:9候选，只压缩八个非ALLOC的DWARF section；保留.debug_aranges的原16字节对齐和ALLOC .debug_gdb_scripts。正常Cargo dev及真实test-profile都经过同一对象的压缩/未压缩重链接比较，所有原调试字节和规定的运行载荷一致；ELF section-header offset及自动GNU build-id描述符的精确位置例外仍明确列出，因此不是整文件字节相同的声明。

真实test fixture为91,983,544字节，SHA `39ec71da`。原三个默认测试首轮通过：five-pair46.094秒、two-pair15.431秒、closed-probe0.004秒，保持原60秒门、原retry策略、单线程测试组和2CPU/8GiB/nice15。JUnit没有retry子项。Bazel正常metadata recipe和两个target query通过，源码和锁文件无额外漂移。

曾发生一次LLD_REPRODUCE被后续集成测试binary覆盖的捕获失败：严格前置门在执行任何测试体前停止。原失败和归档保留；之后仅让已留存fixture产物重新链接，前后真实fixture完整字节不变，才接受比较并执行上述三项测试。此前v1/v2超时和v4只有0.520秒余量的通过记录也都保留。单次计时的变化不构成性能因果或稳定性统计证明；这不是重新跑完49 crate，也尚未合并main。证据：`DEFAULT_TEST_RESULT_V5.json`（bf352211）、JUnit（5504fcb1）、`audit/NATIVE_DWARF_V5_ROOT_ACTUAL_ACCEPTANCE.json`（049399c3）。

### 24.3 正式 Action-CV 已实际启动

全部16个TRAIN端点、20个模型registry、16个SELECTION分块、100个冻结选择、32个TEST分块和最终分析均在原acb4科学源上预先固定。运输v2 `b3709150` 经root全读、与v1逐AST对比及纯契约检查后放行；实际零神经预检再次核对136源文件、四个初始模型、89/114资格与两份独立原始审计、18字段运行环境。它使用1CPU/4GiB/nice15，每项唯一claim，最多两个正式科学任务在途；新阶段要求64GiB余量，全部档案逐成员读回，原unknown任务不重放。

截至本节快照，**8/16个TRAIN端点完整完成，256次更新、1280个请求、8份完整档案，0个已观察科学失败**。这只接收已完成端点；余下端点和评估继续推进。完整研究计划为2,560个TRAIN、15,680个SELECTION、25,600个TEST请求，共43,840个请求/175,360个媒体。TEST仍必须等待全部SELECTION完成、100项选择实际冻结后才可以构造实际测试case与派发。当前快照没有TEST收益或最终改善结论。原云403及UNKNOWN提交状态未被这些独立owned-CPU任务替代。

进度原件：`runtime/action_cv_formal_v1/progress_snapshots/TRAIN-0008_COMPLETE.json`。完整远端原archive的SHA、大小、原job和端点结果均在该收据内逐项保留。

### 24.4 新的联合交付训练仍处于封源前实现阶段

新data64的原3,601成员/91,302,836字节归档已全量恢复。独立第二reader的全部3个源码模块、证明和人口表已接受root审查：不导入作者数据/核/codec函数，独立解码68个实际四媒体包，重建960个七字段公开投影与560个后验组；以y≤1/4、49/48阶有理Horner、320-bit向外平方的独立参考核验全部6,390指数项，统一绝对包围宽度小于2^−280。终态门额外重核外部原档、最终运输收据及reader源身份。**本快照尚未把该新reader的实际执行算作通过。**

`experiments/proper_joint_training_v1` 已开始实现新的神经训练资格。继承原90个桥接源文件与11个数据模块的精确字节，encoder只接收完整公开数组，执行三次shared、STOP及真实四媒体交付。每task四个独立学生完整路径先交付，再读取两个条件独立外部目标；优化完整联合核或四模态核平均两个预先固定目标。全局单层G=1/(3+Rhat)对应的理想核定理与实际CPU目标J_cpu明确分开；已观察risk的5e−12和粒子系数的2e−12误差门不外推到未观察总体。

已写入的路径、梯度、checkpoint和worker草稿保存每步完整before/after状态、真实随机流状态、raw Gaussian/categorical emission、全部三组named gradients、None、平均与clip前后梯度、完整Adam，以及严格恢复后的第二活实例。资格人口固定为8slot×15mask×4path，1,920学生媒体、360次autograd、8次generator更新；不设“必须改善”门，不用成功子集替代失败。source尚未封存，collector/完整入口/独立审查还在推进，**没有执行新神经训练，没有正式新目标效果结论**。

### 24.5 研究成果与持续性状态

输入条件化完整policy portfolio的凸证书及独立peer已发布至[ac6a427e研究提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ac6a427e102968748292c6aa8c73070f3cda968b)，11文件120,816字节逐Git blob/root tree核验，原main的11,575个文件不变。它认证的是冻结有限policy类下的条件化最优权重和统计/数值误差界，不能推出任意神经网络的全局最优。

本轮出现本地工作卷ENOSPC。所有本次工作材料已按完整inventory迁移，5,354个文件/链接、208,592,827字节逐SHA一致，原用户访问路径保留；远端实验和原始档案未受影响。两处未完成的本地receipt写入与一次尚未封源的空checkpoint草稿保留为本地写入失败，不算科学失败或成功。没有创建任何小时续研自动任务，也没有将等待时间或虚构运行时计入20小时连续工作。全部原目标blocker仍未闭合。


## 25. 完整目标数据独审通过、新联合训练封源与正式 TEST 原身份恢复

**记录时间：2026-12-08 14:50:46 America/New_York；UTC 2026-12-08 19:50:46。本节只认定已保存的完整证据，不把运行中的工作计作通过。**

### 25.1 第二份独立 data64 解释器实际通过全部原始人口

独立 reader 源 `a3afbfcb` 在原完整归档 `80086396` 上完成一次只读审计，结果 `b173dccd` 为 verified，实际耗时11.217秒、CPU11.197秒。它不导入作者 renderer、codec、posterior 或 kernel 模块，不导入 Torch，也没有新增媒体、神经调用或 optimizer 更新。

全部3,601归档成员与原字节一致；独立解码68个真实四媒体bundle、272个媒体文件，重建全部960个七字段public输入和560个完整公开字节后验，核对960个条件塔等式。原source的14个文件、协议、资格终态和最终运输终态分别绑定；不会把归档中较早的science-end快照误作最终运输收据。

对全部2,130个pair和6,390个指数项，独立算法使用Python任意精度整数距离、49/48阶有理Horner和320-bit向外平方。所有新参考区间都包含在作者原区间内，实际最大指数包围宽度为19/2^320，约8.895e−96；全部观测CPU核误差继续满足原1e−12门，最大独立参考误差约1.0043e−16。560个target-target常数重新按完整后验双和计算。原四模态边际律相同、完整联合律不同的见证再次成立，三个bandwidth的联合MMD²下界均严格大于0，平均约0.07605951028654835。

root另外核了8份比较文件的完整SHA/大小、6份CSV的全部行数与标志、6,390个区间的包含和宽度、2,130个CPU误差界，以及560组后验权重精确和为1。接受回执 `0f96588b`；完整44成员保全包 `01d3fd25`，3,187,740字节，包含原完整数据归档、独立reader、全部比较CSV、实际运行记录和前后完整性证据。这闭合的是该有限目标数据的原始解释与数值检查，不是自然语义能力或任意学生输出上的全域误差认证。

### 25.2 新 proper joint 训练资格已有完整、审过的实现

新科学源已封为 `e1c7596c832a7b1fa91aa6cd2e7978a65b06dd7b1e1aa861311b90fb71cbe4ff`，116文件共1,586,342字节，包 `397ff112` 共310,857字节已逐成员回读。保留原90个桥接文件和11个数据模块的精确字节，新增12个模块及完整协议。独立数学审阅 `b0124d95`、独立接口审阅 `34724182`、root封源接受 `92c35f17` 均保留。正常Ruff F检查、格式化及格式检查实际通过；11个非空文件只发生AST不变的格式变化。

完整资格固定为四个原祖先×joint/marginal两个目标，共8slot、120个mask任务、480条独立完整学生路径、1,440个core transition、1,920个实际学生媒体、360次autograd和8次generator更新。包括8次原祖先模型构造与8次新实例恢复，共16次模型构造，不把恢复成本遗漏。固定调度仍是shared×3、STOP；它训练联合生成分布，没有在本资格训练动态actor。actor与两个critic冻结，所有合法generator参数保持可训练。

每条路径保存完整编码态、每步before/after状态、所有aux、实际RNG状态、raw decoder、Gaussian和categorical emission及四媒体。每个autograd返回后立即保存完整原向量，之后才检查数值；后续分量失败不会抹掉已经返回的梯度。所有15mask完成前模型/Adam不变，原None与实际零分开保留，原梯度平均、clip前后、完整Adam、history、最终checkpoint及第二个真实模型实例的全部恢复payload均保存。

独立审查发现并在封源前修正了一个确定会导致collector错误的接口问题：原execution snapshot通过排序JSON保存参数元数据，模型注册序、梯度向量序和Adam参数序却没有按名称排序。collector现在以初态保存的实际parameter_gradients顺序作为权威顺序，元数据仅按名字查询、核完整集合；不再用排序元数据错误对应Adam状态。另补齐原祖先文件/全generator迁移、完整target文件SHA，以及四条实际path score乘全部系数的weighted-score逐bit核对。

collector不构造新模型、不执行forward/autograd/optimizer。它明确计入120次input整数抽取重放、240次条件target整数抽取重放、1,920个现有学生媒体解码及960次现有target媒体读取，不能称为零抽样。它还安全读取原祖先8次，按原dtype转换核完整nonhead generator；更新前后、完整数据树、四个原祖先、环境与source都做终态身份检查。成功人口固定12,703文件，失败完整保留，不接受成功子集。

**当前已完成封源与静态审查，尚未执行这一新神经资格。** 运输入口正准备接受同样完整审查；实际顺序是同新source的89/114数值资格、全部8slot神经资格、完整collector。正式新目标TRAIN/SELECTION/TEST仍未启用。σ=.035的目标原子律失配、总体梯度条件与真实学习效果仍开放。

### 25.3 数学精度界限得到一个独立有限反例支持

理想完整联合核的实数风险、将返回binary64核值作为实函数的精确线性风险、最终fsum/乘除舍入的风险，以及单独舍入的粒子系数是不同对象。共享参数下完整独立路径的系数公式有严格弱导数推导，但不能直接声称舍入系数产生的是最终舍入风险期望的精确梯度。

独立peer给出二元相等核、m=4/r=2、p=1/3/q=2/5的全部64tuple见证。root不导入作者模块，另用完整Fraction枚举复算：理想梯度为−4/15；实际舍入风险在理想law下的导数与舍入系数score期望严格相差−1/303992974847508480，约−3.29e−18。证据 `audit/PROPER_JOINT_ROUNDING_GRADIENT_ROOT_WITNESS_V1.json`（b42478a4）。这个例子反驳的是一般“精确相等”声明，不是实际Gaussian神经任务的偏差估计或效果结果。

源码因此准确登记为数值score surrogate，并保存每次观测risk、系数、inverse payoff与payoff的严格误差。局部观察界不能自行变成全概率律梯度偏差界；Hepta近边界transport近似与拒绝域仍须独立处理。新的全text及完整条件target Rao–Blackwell推导在另一路并发进行，当前封源资格不因这一后续研究而改动。

### 25.4 正式 Action-CV 完成全部训练/选择；测试保持唯一科学身份

全部16个原TRAIN端点完成512次更新、2,560个请求；20模型registry严格恢复通过。全部16个SELECTION分块完成15,680个请求，返回episode失败数为0；完整原codec和账本收集之后冻结100个选择，SHA `cd0ccb6657ed409f1094a28404dd5389bd82b2dbb8dd0ed66332ce5959ea3859`。实际TEST assignment随后才构造并固定为 `a22e1ffbde39e1ae215fd5f2b140762e213330056f506a7b2b6b3fcd396a2298`，共32×800请求。没有用TEST结果选择候选或缩减人口。

原TRAIN的4,370个metadata成员已逐字节回收，4,816,856字节归档 `b2753a5f`，包含全部512 update收据；完整原梯度、checkpoint、媒体与训练归档仍在自有运行目录。另一路正在实现正式研究的全原始独立reader：全core梯度/None与条件于原完整generator clip norm的core Adam可复算；完整critic的每步梯度与Adam可独立算。原研究未保存所有actor/emission原向量、每步完整模型或第二restore live实例的部分，仍明确不能作独立全链导数/恢复oracle。

工具运行时替换后，前两个TEST没有重新提交：原TEST0的launch记录还在；原TEST1的launch返回丢失，但原request/CLAIM/HOST.cgroup/started/exit及正常status交叉绑定到同一个原job，随后原完整档案通过。缺失的launch响应没有伪造。当前已完整接受TEST索引0…6，共7/32批次、5,600请求。

索引7的原job `1a2572bba9b-e37d-1dd70` 随后返回launch_unknown，原digest `56fd4c1d`。后续8+未派发；当前目录缺失不能证明历史未执行。正常runtime提供在原launch lock下封止未来执行的专用能力，且明确保留历史unknown、拒绝有原workload artifact的情况。root已审原b370 guard的atomic claim→fsync→独占写→child顺序、同一科学canonical与固定seed/output，并仅接受下一步正常future-fence操作；任何重新运输还必须在实际fence收据核实后使用同一不可覆盖科学claim，已有claim只读返回75。当前快照不把恢复候选算作已运行或成功。

当前完整前缀和unknown原launch证据在 `runtime/action_cv_formal_v1/root_observed_v1`（root观察收据565f5eb4）。旧Colab/Kaggle的UNKNOWN与403没有因ROG工作而被关闭，也没有重投。正式TEST收益及其独立完整审计尚无最终结论。

### 25.5 原生修复及证据已发布；主线仍未合并

v5已发布到[审查分支提交211dee73](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/211dee7384275f10d68d3e6bd084ce20dde3a17a)，包含7个运行源码文件及174份证据，共181文件、3,657,199字节。root独立取得远端commit、bundle与ref，逐一核全部本地SHA256/Git blob/size/mode，并从原11,575文件主树、前序22变化和新181文件重构到远端完整root tree `9d8148a3`。原20份short-root证据未改。root回执 `33b03788`。

该提交保留原生产full-file验证、default features、60秒门及重试策略；原三个默认scope测试首轮46.094/15.431/.004秒通过，正常Bazel和格式门均通过。v4的59.480秒通过和此前全部失败继续保留；一次计时不作CI稳定性或性能因果证明，没有重跑全部49crate，没有合并main。

工作仍在原任务内持续推进，没有创建小时自动化、没有延长短实验来填满20小时、没有宣称全部原目标blocker已闭合。下一批结果需要分别由实际资格、完整正式对照和独立原始审计确认。

## 26. 完整 Action-CV 结果、新联合训练实际资格与分布状态控制

**状态时点：2026-12-08 15:43 America/New_York（20:43 UTC）。以下为新的当前状态；第25节保留当时未知及尚未执行的历史记录。**

### 26.1 正式 Action-CV 已完成43,840请求，未得到稳定的控制收益

冻结科学源 `acb4de6e`、协议 `49cd08b8` 和原执行guard `b3709150` 下，16个TRAIN端点完成512次更新、2,560请求；16个SELECTION批次完成15,680请求。完整注册表20个模型和100项选择 `cd0ccb66` 固定后，才创建TEST人口 `a22e1ffb` 并执行全部32批、25,600请求。64个神经归档总计2,410,738,191字节、365,967成员；完整请求合计43,840，实际四媒体合计175,360份。完成回执为 `runtime/action_cv_formal_v1/ALL_FORMAL_NEURAL_ENDPOINTS_COMPLETE_V1.json`。

最终TEST分析也已完成。原5,225,638字节、16成员分析归档全量回收并逐成员验证；`TEST.json` SHA256 为 `eed0d2f972c178e9cad67f97db80166804fbe339051690ace1013a98186fcfc3`。读取中三个明确的MCP tunnel UNAVAILABLE保留，在正常file_info确认同一version、size和whole SHA后才恢复未收范围；没有改写或重跑科学。

预先指定的主比较是同一祖先与训练replicate下，动作条件控制变量action1减原action0，使用dynamic策略的service-only CE。八组实际结果如下，括号为原2,000次完整source-cluster bootstrap名义95%区间：

| 祖先 | 训练replicate | 主指标CE差 | 名义区间 |
|---|---:|---:|---:|
| Hepta 17 | 2026120701 | −0.0006698232 | [−0.0018496042, −0.0000210603] |
| Hepta 17 | 2026120702 | +0.0000529300 | [−0.0015286878, +0.0016012259] |
| Ordinary 17 | 2026120701 | −0.0007793987 | [−0.0022961158, −0.0000150325] |
| Ordinary 17 | 2026120702 | +0.0015351594 | [+0.0000612165, +0.0035424174] |
| Hepta 29 | 2026120701 | −0.0000061094 | [−0.0000857359, +0.0000720814] |
| Hepta 29 | 2026120702 | +0.0000959701 | [−0.0000085012, +0.0002034210] |
| Ordinary 29 | 2026120701 | −0.0010043496 | [−0.0038983955, +0.0012563604] |
| Ordinary 29 | 2026120702 | +0.0001392561 | [+0.0000463029, +0.0002315924] |

4正4负，区间明确为正、为负各2组，中位差 +0.0000234103。包含audit-close成本的次指标也是4正4负，2个名义区间为正、0个为负，中位差 +0.0000171436。不能把两组正区间概括为稳定改善：这只有16个预定source cluster的条件推断，未覆盖训练seed不确定性，未做多重比较修正，也未以TEST选择模型或阈值。

16个训练后端点的dynamic相对SELECTION预先冻结的固定策略，主指标2正14负、13个名义区间严格为负，中位差 **−0.0085753487**，范围[−0.0175949062,+0.0013586374]；次指标同样2正14负，12个名义区间负。相对STOP0为10正6负，4个区间正；相对greedy为5正11负，2个区间负。动作条件critic能够运行且完成训练，尚未解决动态策略不如强固定策略的问题。根侧描述汇总与完整逐模型比较分别保存在 `audit/ACTION_CV_FORMAL_TEST_DESCRIPTIVE_SUMMARY_V1.json` 和 `audit/ACTION_CV_FORMAL_TEST_POLICY_CONTRASTS_V1.csv`；根侧汇总不冒充独立bootstrap重算。

### 26.2 正式独立reader的失败保留，完整TRAIN已通过

reader不导入科学作者模型，不执行新神经forward、autograd或optimizer。V2全量读取17个原档后因原人口字段为`returned`而读取器写成`observed`失败；V3再全量读取后因原公开输入含3个mask、共7字段而读取器假设4字段失败。两次失败原件均保留，科学源、原梯度、媒体、统计门没有修改。

在V4前，另一个独立接口读取实际遍历全部4,658个原张量包、3,121,616,364字节，核过80完整checkpoint、960输入、512监督、512 frozen critic、512 raw core gradient和2,082 core状态。全部CPU／detached／finite、ordered key、shape／dtype／None接口与7字段掩码关系通过，原前后SHA一致。V4只修复三mask键并增加严格shape、float64和二值门；删去这三个新增AST节点后与V3完整AST相同，其他14文件逐字节相同，未改算术容差。根侧回执 `audit/ACTION_CV_FORMAL_RAW_READER_ROOT_ACCEPTANCE_V4.json`。

V4真实全TRAIN与REGISTRY通过：512次更新、2,560请求、80个完整checkpoint和20个注册端点全部复核，原review SHA `b6235c83df9258f458bfdd1bd5e7c268fc7bb21fb621c1c22601cd1c8bb634ca`。critic完整84,854参数的梯度与Adam独立计算；core Adam条件于原记录的完整generator clip norm复算。未保存的全部actor／emission梯度向量与未重新执行的完整神经链式导数，不在这份证书范围内。随后同一V4源使用完整TRAIN的真实prior，已实际完整通过SELECTION的16批及分析、15,680请求和100选择，独立REVIEW SHA `000c7d9b4305b7390bc2e038eed8552f653f79afef6b62cf650ccc78c3deaef6`。TEST才以这个真实prior创建唯一输入，现已实际完成全部32批、25,600请求及最终分析的原始审计，独立REVIEW SHA `5901665366e242e80118f0d09acfa637dd88483fe418fd0c75d4c738e1ac655e`，原job exit0、stderr0。三role完整原始审计链至此通过；所有审计产物继续逐字节回收，不把回收中的网络错误改写成科学失败。

原TEST索引7的launch_unknown也没有删除：正常runtime先在原launch lock下封止该transport未来执行，保留历史unknown；之后恢复运输仍绑定相同科学canonical、seed、output和不可覆盖atomic claim。唯一实际恢复job成功完成原批次，完整6,238成员17,142,391字节归档通过。恢复完成不证明旧transport历史从未执行，防重复依据是同一科学claim的独占创建。旧云端UNKNOWN／403仍未重投。

### 26.3 新 proper joint 完整资格与collector首次实际通过

新科学源e1c包含116文件：90个原Bridge源码、11个原data模块逐字节保留，12个新的训练模块与协议／出处绑定分别审阅。目标是给定公开输入X，训练完整四模态交付分布；joint与marginal损失是预定两arm。每个任务先独立生成4条完整学生路径，每条重新encode、执行3次共享Hepta转移、STOP、decode、随机emission与实际四codec，再读两个独立外部目标。不同学生不共享随机生成前缀；同一学生的四模态保留联合关系。15个mask任务在同一θ下完成后才平均全梯度、clip并做一次Adam更新。

首个运输预检在原Bridge输入目录缺失处停止：0Torch、0神经、0科学claim，失败保留。随后从此前冻结的原97成员源码包中恢复六个原JSON到新自有目录，逐字节核原SHA；新运输V2仅改变输入根路径的CONFIG值，科学源、参数、种子、预算和验证门不变。完整正常预检通过后，唯一实际job `1a257568884-e37d-1e0da` 完成全部资格流程。

| 实际项目 | 完整数量／结果 |
|---|---:|
| 四祖先×joint／marginal | 8 slots |
| 15 masks×8 slots | 120 tasks |
| 完整独立学生路径／encode／decode／STOP | 各480 |
| Hepta core transitions | 1,440 |
| 实际新生成四模态媒体 | 1,920 |
| full／kernel／emission原自动微分 | 360 |
| 新模型实例 | 16（8导入＋8独立恢复） |
| 完整Adam更新／独立新实例strict restore | 各8 |
| 真实kernel pair记录／exp区间 | 9,000／27,000 |
| 原外部目标bundle／媒体读回 | 240／960 |
| 资格完整文件／collector文件 | 12,703／11 |
| 全档 | 16,841成员、1,491,979,866压缩字节 |

资格前还实际重跑本源的89次kernel API尝试、57返回、32预期拒绝、114次非神经autograd与684返回数组。三个实际子进程全部exit0，无timeout、无终止信号。实际数值／资格／collector wall时间2.121／35.250／28.319秒，含准入与封档总117.748秒；这些时间用于完整性记录，不填充用户要求的持续研究时间。

collector不重新生成神经数据，读取全部原packet和媒体，独立重放120个整数输入draw与240个整数目标draw，核15mask原梯度聚合、每个slot的55个非None Adam state、55个完整第一步Adam参数和第二live实例完整payload。8个Adam最大阈值占用比介于约1.23×10⁻⁵与1.73×10⁻⁵，全部在原门内。原全档SHA为 `f4af9c0875f7586823a0c52f3a824bcb30215d2b45fb6998fa009e0236c9fa0c`，运行端逐成员全量读回、原树前后不变。根侧把三个原回执、8slot结果hash和全部人口／资源／范围互相核对，见 `audit/PROPER_JOINT_TRAINING_ROOT_ACTUAL_ACCEPTANCE_V1.json`。

这闭合了“整条新联合训练资格能否运行、原更新与恢复是否留有可核证据”。它尚不等于正式学习效果研究：formal TRAIN和TEST开关仍为false；完整神经链式导数没有第二oracle；独立于作者collector的原始reader正在准备。理想实数proper风险、binary64核线性风险和实际舍入score surrogate仍分别记录；固定σ=.035的输出族对离散目标的失配、总体数值偏差与稳定学习收益仍开放。

### 26.4 对用户原设想的进一步严格化：控制的是条件输出分布

新的 `research/law_state_portfolio_v1/LAW_STATE_AND_PARTICLE_INDEPENDENCE.zh-CN.md` 证明了一个必须进入实现的区别。单个完整Z=(文字,声音,图片,视频)内部可以高度相关；用于估计MMD²(Pθ(.|X),q(.|X))的不同学生Zᵢ，在给定X及固定θ后必须独立。若它们共享随机前缀R，则实际期望是

\[
\mathbb E_R\operatorname{MMD}^2(P_R,q)
=\operatorname{MMD}^2(\overline P,q)+\mathbb E_R\|\mu_{P_R}-\mu_{\overline P}\|^2,
\]

目标已多出条件分布的波动项；若再允许任意跨学生耦合，甚至可让错误边际比正确边际有更优的样本损失。二元精确反例q(1)=3/4中，独立生成最优p=3/4；共享一个随机政策索引后最优p=1；允许两个学生反向耦合后最优p=1/2，错误边际风险−3/8低于正确边际的−1/8。把它直接放进1/(3+风险)仍会偏好错误边际。反例与一般等式均已用Fraction精确复核。

因此，固定生成核时应把控制状态写成条件状态分布ν，而不是让一个可以任意操纵学生间依赖的超级控制器来最小化样本风险。有限状态S必须包含真实预算、STOP与足够的历史信息；给定θ下固定转移K、交付D，局部随机控制α给出确定的分布演化νₜ₊₁=Φ(νₜ,αₜ)。终端proper风险H(Dν,q)的Bellman递推在这个分布状态上成立。[Pham与Wei的离散时间McKean–Vlasov控制论文](https://arxiv.org/abs/1511.09273)提供以概率分布恢复动态规划的相关理论背景；本轮具体有限证明、预算区别和数值证书另行自含推导。

令wₜ(s,a)=νₜ(s)αₜ(a|s)，固定K时合法占用流组成凸多面体。输出律p=DνT对w线性，PSD核下F(w)=MMD²(p,q)+λC(w)是凸二次目标。线性动态规划oracle给出

\[
\rho=\langle\nabla F(\hat w),\hat w\rangle-
\min_{w\in\mathcal W}\langle\nabla F(\hat w),w\rangle,
\qquad F(\hat w)-\rho\le F^*\le F(\hat w).
\]

这是固定有限生成系统上所有合法局部随机策略的可检查全局间隙。真实硬预算需进入状态与合法动作；期望预算的λ对偶界还需加互补松弛λ(d−C)。对ν、K、decoder、目标律与核的近似误差可以另外传递，但必须保持相同比较策略类；近似预算改变可行域时，仅验证当前候选在原域可行不够，必须另证比较域包含或增加限制间隙。近似核的PSD也需独立保证，不能从逐元素误差直接推出。

两步stay／flip例子的连续全策略解由独立peer证明：带λ=1/2费用时p*=5/8，目标11/32，任意策略超额恰为2(p−5/8)²+xz；预算C≤1/2时最优p=1/2，proper风险1/8。作者精确checker与独立peer使用不同构造，所有恒等式／耦合／间隙／域变化反例均通过。这个有限控制凸性不扩展为联合训练θ的凸性，也没有替代真实高维Hepta的统一近似误差证书。

### 26.5 完整梯度向量 Rao–Blackwell 已证明，新实现保持隔离

`portfolio_math/proper_joint_rao_blackwell_v1/FULL_VECTOR_RAO_BLACKWELL.zh-CN.md` 从完整参数向量而非局部loss方差出发，证明两个可组合的条件化：在本合成机制已知完整外部q时积分目标抽样；在保留非文字随机路径与其完整tangent后积分63×17文字标签。对完整G，raw→target与raw→text各自降低协方差，继续积分到both再次降低协方差；target与text之间一般没有固定顺序。条件化σ域必须排除能够反推出文字抽样的PRNG seed／state，不能把已知所有随机结果后再声称消除了随机性。

积分后的完整梯度必须同时保留非文字Hepta与Gaussian score项，以及文字概率对θ的直接导数；pp核两端都是同一θ的学生，两端都要有导数。零forward修正可保留原报告primal并只替换梯度，但不能同时再加一次已被积分的文字score。1,024事件的独立有理数枚举核对两参数均值、完整协方差以及五个协方差差的正定性，并设置漏direct text、漏nontext score、漏pp一端、把joint q换成marginal乘积四个负对照。根侧读完证明、原／格式化结果与全部12归档成员；根侧没有冒称重新枚举全部事件，作者枚举与根代数复核范围分别记载。

新实现放在 `experiments/proper_joint_rb_v1`，保留父e1c的116文件不变。当前资格草案为4祖先×15mask、原与新路径完整配对，四种梯度估计器各自留全部向量、None及原顺序；无optimizer、无clip、无正式训练。另一个16重复诊断仍明确关闭，没有把重复或大时长预先变成科学成功。

数值实现进一步保留实际binary64概率总质量。不能假设exp(logsoftmax)的返回值精确加和为1；四种文字匹配模式应以实际mass的乘积收缩。两个独立head的A=〈u,r〉、B=〈v,s〉、U=(Σu)(Σr)、V=(Σv)(Σs)给出AB、A(V−B)、(U−A)B、(U−A)(V−B)。固定目标时相应U=Σu、V=Σv。保留这些sum的live导数，不悄悄重归一化；新数值参照将实际返回binary64权重转成精确Fraction、配真实q有理权重与实际核常数。该扩展不追认旧CPU舍入系数为理想条件期望梯度。

### 26.6 原始证据的当前可取性是独立问题

旧Bridge档 `bbb0b36f` 的历史全成员读回、完整72树独立审计和根侧72份receipt接受仍成立。但是本次预检实际得到原输入目录FileNotFound，随后正常精确路径读取确认旧858,702,716字节archive当前也不存在；旧导出NDU成功回执仍可读取。原因尚未确定，没有将其描述为已知清理或TTL。六个JSON从原sealed源码恢复并不恢复原大archive；独立reader此前流读全档，只留下审计报告，没有第二份完整原档。

当前新proper全档和正式Action原档有新的真实读取记录，但运行目录并无已验证的未来耐久承诺。正在调查正常公开保留／复制能力；不通过提高collector硬上限、拆分规避限制、借用别的用途接口或重跑未知云作业来掩盖缺失。此项新增为可取性blocker，历史科学结论与现在能否重新取回全部bytes分别显示。

工作继续沿原研究目标推进：保全已完整通过的独立SELECTION／TEST审计、新proper原始复算、完整RB实现及真实资格，再依据冻结目标进入学习效果研究。没有小时自动化，没有把单个实验延长到20小时，也没有宣称一般神经全局最优、自然语义全模态能力或所有原目标blocker已经关闭。

## 27. 从可行性到可计算全局证书：soft 对偶、原目标精确解与反馈优势

**本节快照：2026-12-08 16:43 America/New_York（21:43 UTC）。** 本节记录本轮继续完成的证明、独立复核、实际复现与原档保全；正在运行的神经资格仍以运行状态记录。固定主线再次读取仍为 `494689d10dde0883f9140b9ed6c42f1c97833fac`，没有合并研究分支。没有新建小时自动化，也没有通过延长一个实验来替代研究工作。

### 27.1 新增结果回答了哪个问题

此前有限分布状态 Bellman 和凸占用流说明了怎样定义全局最优，但还需要一个可以实际计算并返回严格间隙的控制器。现在这一缺口在明确的有限模型里闭合了：同一固定生成核上，soft Fenchel 控制器返回严格 primal–dual 证书；未正则目标用精确全校正求解得到零间隙；另一独立构造目标证明因果反馈严格优于全部静态日程的任意混合。

这里的有限模型由两个联合标签位、剩余预算、是否停止和时刻组成。它是控制思想的构造证明，尚未调用真实 Hepta、生成媒体或训练大模型。其价值是给出可移植的目标、算法、证明接口和反例，不能将符号标签的可辨识性解释成自然多模态语义能力。

| 新结论 | 实际原结果 | 独立复核与边界 |
|---|---|---|
| 熵正则联合 law 控制 | τ=1/8 和 1/64，102／157 次浮点候选更新后，严格全局 gap 上界分别约 8.4259325191×10⁻²⁷、7.8747930124×10⁻²⁷ | 192-bit 向外区间证书；另一套 256-bit 算法核全部75个包围，均包含于原区间 |
| 原未正则目标 | 4次精确校正，5个全策略线性oracle检查，最优值29/400、全局gap=0 | 1,024策略完整law多重集、5,120线性值和返回Markov占用全部独立复核 |
| 严格反馈优势 | 新声明目标下动态最优53/450，静态日程任意混合最优7/50，差1/45 | 全部16日程；另以势函数和支持平面覆盖全部连续随机／历史政策 |
| 格式化参考 | 三个参考程序在新输出路径各真实执行一次，全部exit0 | 全部数学字段和非元数据原输出逐字节相同；只变来源SHA、时间和对应inventory |
| 正式Action-CV | 全43,840请求、TRAIN→SELECTION→TEST独立链全部完成 | 主效果仍4正4负；16个动态端点中14个低于预先选择的固定策略 |
| 新RB实现 | da35源130成员，原父116文件未改；最终源和运行入口根审通过 | 正常0NN预检通过，唯一资格作业已经启动；本快照不声明资格完成 |

根侧数学接受回执为 `audit/SOFT_LAW_CONTROL_ROOT_ACCEPTANCE_V1.json`，SHA256 `24289526d425a92f996cdaaada5beb2e57f5afc95fed3eddd3425a618b9ac46b`。独立peer回执 `portfolio_math/soft_law_peer_v1/PEER_RECEIPT_V1.json`、完整原结果和两张完整CSV一起保留。

### 27.2 可以训练和推理的具体内层问题

给定公开输入X、固定生成参数θ、充分有限状态、合法动作、转移K、交付核D和正参考政策π⁰，记完整交付law的核均值为μ(π)，外部目标law的核均值为μq。采用明确的 proper 联合目标：

\[
F_\tau(\pi)=\|\mu(\pi)-\mu_q\|^2+\lambda C(\pi)+\tau R(\pi),
\qquad
R(\pi)=\mathbb E_\pi\sum_t\log\frac{\pi_t(A_t\mid H_t)}{\pi^0_t(A_t\mid S_t)}.
\]

所有量针对同一完整联合输出；费用包含协议里声明的实际动作成本。充分状态条件下，将历史政策按真实条件动作概率Markov化，保留状态动作流、终端law和费用，条件KL的Jensen不等式使正则项不增。因此优化覆盖允许的全部历史政策，而非仅一个预先挑选的神经actor类。实际learned latent若丢失影响未来的历史，这一步需要单独证明或给误差界。

平方距离引入对偶见证f：

\[
h(f)=\min_\pi\{2\langle f,\mu(\pi)\rangle+\lambda C(\pi)+\tau R(\pi)\},
\quad
d(f)=h(f)-2\langle f,\mu_q\rangle-\|f\|^2.
\]

有限占用流的紧凸性、KL perspective凸性和平方恒等式给出强对偶；d是2强凹且强制向下有界于无穷远，因此具有唯一最大点。内层按真实环境转移先求普通期望，再对合法动作做soft Bellman：

\[
Q_t^f(s,a)=\lambda c_t(s,a)+\sum_{s'}K_t(s'\mid s,a)V^f_{t+1}(s'),
\quad
V_t^f(s)=-\tau\log\sum_{a\in A_t(s)}\pi_t^0(a\mid s)e^{-Q_t^f(s,a)/\tau}.
\]

终端为 `2 f·E_D φ(Y)`。将普通环境期望换成 `log E exp` 会改变控制问题；已保留一个单合法动作、随机环境的严格负对照。参考政策只定义合法动作的正概率，STOP与硬路径预算由状态和合法支持直接实施。

对任意实际可行候选政策，精确间隙是：

\[
F_\tau(\pi)-d(f)
=\|\mu(\pi)-\mu_q-f\|^2+\delta_f(\pi),
\qquad
\delta_f(\pi)=\tau\sum_{t,s}\nu_t^\pi(s)KL(\pi_t(\cdot\mid s)\|\pi_t^f(\cdot\mid s)).
\]

只有内层真最优才可省略δ。实际参考把binary64候选政策转成精确有理数并对每行精确归一化，这是本参考算法的明示定义；它没有改写前一RB实现对原浮点head质量的处理。独立复核发现两候选δ约为8.0×10⁻³⁴、2.25×10⁻³³，虽很小仍被计入。最终证书使用 `F_upper − d_lower`，而非把浮点残差平方直接当严格证书。

在有界核特征 `||φ||≤B` 下，完整路径KL、Pinsker和soft最优性给出μ对f的Lipschitz界 `2B²/τ`，进而对偶梯度常数上界 `2+4B²/τ`。参考使用相应固定步长构造候选；停止由区间证书确认。整个推导详见 `research/soft_law_control_v1/SOFT_LAW_CONTROL.zh-CN.md`。一般正则MDP背景可参照 Geist、Scherrer、Pietquin 的原论文 [A Theory of Regularized Markov Decision Processes](https://proceedings.mlr.press/v97/geist19a.html)；本节的联合law平方目标、精确间隙和具体参考由本轮单独推导及执行。

### 27.3 极小正则gap不能替代原目标gap

τ改变了问题。两份soft解虽在各自Fτ上几乎精确最优，在未正则F0上的全策略线性gap仍分别为约0.0579610368211和0.0126241940837。这些值完整保留，没有用较小的正则gap替换。

为直接解决原目标，新参考以确定策略的完整输出law／费用作为顶点。每轮用精确线性Bellman oracle寻找改进顶点，再在旧支持加新顶点上用Fraction解所有至多四点支持的KKT子问题。四点上限来自四标签概率simplex的仿射维数以及最优点费用方向的可消去性；并非任意裁掉支持。原预定64轮上限以内，实际第4次校正达到严格零gap。

在原目标 `q=(3/8,1/8,1/8,3/8)`、λ=1/10下，最终结果是：

\[
p^*=(5/12,7/60,7/60,7/20),\quad C^*=7/10,
\quad \|p^*-q\|^2=1/400,\quad F_0^*=29/400.
\]

独立peer另外给出连续政策的直接证书。势函数 `ψ=(0,1,1,4/3)` 对每个合法状态动作满足 `EΔψ≤credits`，于是所有因果政策满足 `C≥ψ·p`。在候选处，`2(p*−q)+ψ/10=(1/12)1`，故：

\[
F_0(p,C)-F_0^*
=\|p-p^*\|^2+\tfrac1{10}(C-\psi\cdot p)\ge0.
\]

最优输出law唯一，不意味着实现它的政策唯一。本例第一步按 `(STOP,x,y,joint)=(3/10,7/60,7/60,7/15)` 混合，之后一律STOP，已经同样最优。因此这一个原目标不能作为必须使用反馈的证据。

### 27.4 反馈何时能带来严格优势

另一个明确声明的构造目标 `q=(1/10,0,0,9/10)` 偏向联合11。相同生成核中，joint动作以3/4得到11、以1/4得到00，每次成本1，硬预算2。一个可行因果控制器第一步做joint；观察到11就STOP，观察到00则以28/45重做joint，其余STOP。它得到：

\[
p^*=(2/15,0,0,13/15),\quad C^*=52/45,
\quad F^*=53/450.
\]

同一势函数给出覆盖全部随机／历史政策的分解：

\[
F(p,C)-F^*
=\|p-p^*\|^2+\tfrac1{10}(C-\psi\cdot p)
+\tfrac1{30}(p_{01}+p_{10})\ge0.
\]

静态比较类包含全部16个两步日程以及每条请求开始前对日程的任意独立混合。其最优解是4/5概率采用 `(joint,STOP)`，1/5概率采用 `(x,y)`，输出law `(1/5,0,0,4/5)`、费用6/5、最优值7/50。全部16日程对同一线性支持平面满足不等式，两个支持日程取等号；所以结论覆盖日程的整个连续混合simplex。严格差为1/45；如果明示采用 `U=1/(3+F)`，效用改善精确为500/220271。

反馈通过已经观察到的联合状态节省失败重试／成功后继续生成的费用，未读取未来随机数。每条完整学生路径独立抽取自己的随机数，避免共享一次日程给整批学生而改变proper pp目标。真实系统还需将观察、规划、验证和墙钟成本纳入合同；不能默认这些额外服务免费。该构造是在固定小模型上证明存在性，不是对神经TEST结果的重新选择或改写。

### 27.5 新RB源和实际资格运行到哪里

`experiments/proper_joint_rb_v1/source_v1` 已封存130文件，manifest `da35d18d9a332ba8222fb2a54811f1879ee90a4014597873899f745b994ae006`，完整224,972字节xz档SHA `22e727d915f6e410c6a234d3b8fb4017e346cf8923053786cf765341619426f7`。原e1c父116文件全部逐字节不变。最终新12模块与此前全文审阅源比较，除两处真实 `execution.parameter_metadata` 接口修正、删除一项实际Ruff发现的未用import外，AST均不变。正常Ruff检查、格式化、格式检查及仓库 `just fmt` 五门均实际通过。

新资格仍限定4祖先×15缺失mask，在同一参数点比较原路径和保留live因子的路径。预计480完整路径、1,440core转移、1,920实际媒体、600次完整参数自动微分、120原向量、480新向量、3,840文字logit梯度张量；无clip和optimizer。四种估计器为raw、积分q、积分文字、两者同时积分。全部原向量、None、顺序和局部精确参照会保留；八向量Gram表不能称为总体协方差。

最终运行入口 `7587fab0` 与预检 `55a1e533` 已根审；17个安全函数与实际通过的父入口AST相同。正常预检作业 `1a257998167-e37d-1e4ec` 实际PASS，核130源、3,571数据文件、六个输入JSON和四祖先原归档，并读到实际1CPU／4GiB／nice15及394,411,081,728字节可用空间。随后只启动一个科学claim：`1a2579a15da-e37d-1e4fb`。本节快照时仍观察该原ID，尚未验收终端科学结果；正式TRAIN、TEST与额外重复诊断都未开启。

此前e1c实际原档的9,948份文本元数据已经完整回收保全，共76,443,734字节，压缩包3,209,512字节。独立reader的安全接口检查已真实读完3,760个原.pt包、2,352,329,184字节，全部通过；55个generator参数名、589,968个可训练scalar从原metadata确认。完整媒体、9000pair／27000指数区间、全部generator梯度、clip、Adam和第二实例恢复的独立数学审核继续进行。

### 27.6 云优先与原始证据保全的实际边界

正常只读 `hepta-compute evaluate` 在本次21:31 UTC返回六个账号／服务候选就绪：三个Colab认证及profile就绪、CPU eligible、active0；三个Kaggle认证和submission ready，但notebook scope未就绪。它是当前时点的准备信息，既不保证能够分配，也不消除任何旧unknown提交或403。

具体新RB工作负载尚未通过正常云完整保全门：其源B85本身281,215字节，超过Colab单入口262,144字节；正常router完整回收上限1GiB，而本实验保留合同允许4GiB完整归档、8GiB原科学payload。600个dense double全向量的2,831,846,400字节只是未压缩上界，**不能**据此证明归档必然超过1GiB；实际None分布与压缩率尚未测量。当前也不能反过来承诺它必定装得下。因此先在已准入ROG继续这一次资格；后续云任务必须有具体合法输入和完整回收方案，不通过改门限、漏梯度或拆分规避总量限制取得表面成功。

同时，68份当前仍可读的Action/proper原归档共4,109,054,265字节，已实际复制至第二个独立自有同host目录。每个source在复制前后、每个destination的全SHA以及file/directory fsync均通过，作业33.599秒，0删除、0覆盖、0NN。此举降低单一路径缺失风险，不构成跨故障域耐久性合同。旧Bridge的858,702,716字节原档依旧缺失，未知原因不被改写；六JSON恢复也不等于大原档恢复。

此前law-state和完整向量RB证明、参考及原结果已发布独立研究分支 `research/ndu-law-state-rb-20261208-456586-3fb8ff43`，提交 `3fb8ff4375d4022ca13530020522a376520e3c02`。20文件308,007字节的全部远端路径、mode、size、blob与本地SHA逐项一致；五阶段Git根均从原11,575文件独立重建，最新main未变。新soft-law三份证明、参考、完整独立复核及实际格式化复现本节一并保全；新神经资格未完成前不会写成完成。

下一步研究仍针对实际缺口：独立完成proper原始数学审，验收新RB真实梯度资格，再把低方差proper联合目标接入冻结的学习与评价过程；并推导有限内层gap何时能控制共享θ的外层梯度误差。有限核的全局证书、可实现的反馈优势和神经模型的真实改进，是三项各自需要证据的结论。

## 28. 完整 RB 资格、内外层梯度证书与新的真实保全缺口

本节是2026年12月8日纽约时间17时后的追加快照，更新第27节当时尚在运行的事项。历史成功、当前可取性、后续尚未执行的学习协议分别保留；未声称所有原目标 blocker 或连续20小时目标已经完成。

### 28.1 新 RB 完整资格已经实际通过

唯一科学作业 `1a2579a15da-e37d-1e4fb` 已成功终结，源 manifest 仍为 `da35d18d9a332ba8222fb2a54811f1879ee90a4014597873899f745b994ae006`。新源的数值资格、全部神经资格和后置collector均实际返回0，未超时、未发清理信号、没有科学重试。整个过程222.290秒，其中神经资格69.255秒，collector64.876秒。根审回执是 `audit/PROPER_JOINT_RB_ACTUAL_ROOT_ACCEPTANCE_V1.json`，SHA `1df5de356fcd938fa03f0592abc98d50bc9cd6f806afc3781c92aac9900ca23e`。

| 实际全量对象 | 数量与含义 |
|---|---|
| 祖先与输入掩码 | 4个祖先×15掩码，共60个成对任务 |
| 完整学生生成路径 | 480条：每任务4原路径和4保留live因子的路径 |
| Hepta／ordinary核心推进 | 1,440次，全部实际保存前后状态与辅助量 |
| 新生成并解码的四模态媒体 | 1,920份 |
| 完整参数自动微分 | 600次，其中120原参考向量和480新估计器向量 |
| 文字logit局部梯度 | 3,840个张量 |
| 完整条件目标support | 200个实际目标bundle，共800份既有媒体读回；另保留120个采样目标引用 |
| 核记录与严格指数区间 | 35,640个pair profile与106,920个指数区间 |
| clip／Adam／正式训练 | 均为0；这是固定参数点的资格验证 |

原始完整归档为2,415,644,107字节，17,380成员，解压总量3,741,595,254字节，SHA `887c2cadb88753fa4fe48dab8470801a6d15e628647a17132bb1e01a9d310bc6`。运输层对所有成员读回并检查原树前后不变；后置collector确实读审所有保存的梯度、路径和目标，而不是只检查一个顶层成功标记。根审完整读取并绑定终态回执及计数，尚未独立重算全部神经链式法则。八个固定向量的Gram矩阵也不能解释为估计器的总体协方差。

完整原文字元数据进一步独立转出并回收到本地：10,327个原文件、261,245,897字节，xz包11,437,508字节，SHA `84650b6a5fd85495c5338431a3087f6330edca542c29bcfee7c39c19a4a562c5`。175个固定版本分块、完整包、全部成员与原manifest均已逐项校验；它不包含原.pt张量，不能冒称2.416GB全档已经跨故障域保全。

### 28.2 小内层gap何时能够支持 encoder 的外层学习

新证明与完整有限见证位于 `portfolio_math/outer_gradient_certificate_v1/`。主文、实现附录和407行参考程序已根审，回执 `audit/OUTER_GRADIENT_CERTIFICATE_ROOT_ACCEPTANCE_V1.json` 的SHA为 `7e6db80dbdb567cde7f39ff8158587dd9d56e9b30509b7186208e4b5900fca26`。原程序实际通过预先登记的41个精确Fraction见证，包括15个正向参数／政策组合的全部60条路径，以及八类边界反例；正常格式化副本重新执行同一人口，完整见证JSON和CSV逐字节相同。连续定理来自解析证明，有限见证不是用网格证明一般神经模型。

对固定有限历史树、共同正支撑环境、与政策无关的环境score以及正温度τ，令

\[
F_\theta(\pi)=\|\mu_{\theta,\pi}-\mu_{q,\theta}\|^2
+\lambda C_\theta(\pi)+\tau R_\theta(\pi),
\qquad V(\theta)=\min_\pi F_\theta(\pi).
\]

在主文逐项给出的可微性、有界score与特征／费用敏感度假设下，真实内层差距ε能够推出

\[
\|\partial_\theta F_\theta(\widehat\pi)-\nabla V(\theta)\|
\le K\sqrt{\varepsilon}+S\varepsilon.
\]

这里的偏导保持独立内层政策坐标固定，仍必须保留encoder、环境转移、decoder、费用、参考政策及目标特征对θ的全部真实依赖。K和S需要有效上界；单次样本中观察到的最大score不能代替全域上界。若另证外层值函数在更新区域内具有常数L的光滑性，误差不超过ζ且步长α≤1/L，才可得到

\[
V(\theta-\alpha g)
\le V(\theta)-\frac{\alpha}{2}\|\nabla V(\theta)\|^2
+\frac{\alpha}{2}\zeta^2.
\]

一个直接涉及encoder路线的反例尤其关键。取状态 `sθ=θ`，固定政策函数

\[
\pi_\delta(1\mid s)=\tfrac12+\delta+\tfrac14\sin(4s/\delta),
\qquad0<\delta<\tfrac14.
\]

在θ=0处，它相对最优政策的差距最多是 `(1+4τ)δ²`，可趋近零；但保留encoder→状态→政策的真实路径后，梯度误差至少是 `2+4τ`。这没有用到对求解算法的展开反传。它说明冻结政策参数与冻结政策在所有历史处的概率表不同，不能删掉真实状态路径后把结果称为外层envelope梯度。

其他反例覆盖τ趋零、未正则值函数不光滑、混合导数无界、求解算法Jacobian失控、θ依赖流约束、仅值误差小但导数误差很大、冗余神经参数Hessian奇异。当前Hepta数值资格不自动提供这些外层合同；新定理明确了继续证明和测量的接口，也排除了无条件的全局神经最优声称。

### 28.3 新学习对照已进入实现，尚未执行资格或正式实验

新代码位于 `experiments/proper_joint_learning_v1/source_work/proper_joint_learning_v1/`，当前是未封定草案。它逐字节继承130文件的已资格RB源，新增完整任务、训练更新、跨epoch恢复、只读评价、数据准入与证据清单。独立审查发现原restore接口尚未将sidecar中的步数与执行状态SHA绑定至实际payload；新草案已补上，并在构造第二个模型前检查实际history计数。调用者还会检查真实恢复位置恰为对应epoch入口。

计划的因素是4个祖先×joint／marginal目标×raw／target-text RB训练估计器×2个训练随机流，共32个端点。每个端点两epoch，每epoch按固定顺序遍历15种掩码，每个掩码执行一次4学生路径的实际Adam更新，总计30次更新。**这属于cyclic单掩码SGD，不把单次更新称为对全掩码平均目标的无偏梯度。** 所有对照使用同一祖先和匹配的输入、核心、发射、目标随机坐标；每个学生仍有独立完整路径。

在正式执行前，新学习资格必须完成两个轨迹各3次实际更新、共6次Adam、4次实际新实例恢复、32条完整学生路径和128份媒体，以及后置全量算术验收。当前只完成源码开发、静态审查和纯人口／history检查，未声称这些新神经操作已经发生。已纯计算确认188个独立科学case坐标、3,572个不碰撞的owned seeds，0Torch import；该检查不是理想PRNG独立性证明。

评价固定为每端点120个case，每掩码8个独立输入／生成坐标，所有训练组使用同一种full-target＋full-text积分指标。预先划分两个独立评价block，各含4次抽样×全部15掩码；两个block始终全部聚合，不能择优保留。这个划分发生在任何学习结果之前，与拆分既有超大归档绕过回收上限不同。每个科学任务保留768MiB原始输出硬门，完整运输归档1000MiB，给正常1GiB回收门预留日志等空间。此前RB的实测压缩率不被当作新任务的保证。

学习之后仍需面对冻结TEST结果：raw与RB梯度的理想方差顺序并不保证clip／Adam后的收益顺序；joint proper目标的定义也不保证30步SGD就优于原祖先。当前拟研究只能检验固定三次shared日程下的生成器学习，actor与critic仍冻结；实际动态最优控制收益是后续单独需要验证的环节。

### 28.4 原始档案的当前缺失是实质性未闭合项

经过根审和同伴全文审查，完整e1c原始reader源 `96db53a2…` 按唯一请求真正启动。作业 `1a257b32d3c-e37d-1e63d` 在0.0156秒入场阶段发现原 `retained/` 和1,491,979,866字节原归档均FileNotFound；它没有读到任何槽位或样本，0NN、0自动微分、0优化更新。30成员、116,712字节的完整失败档已本地逐成员校验，不能把该执行记为独立科学审查通过。

正常受管的另一次只读核验确认：e1c任务根及原终态NDU回执仍在，原大档和原树缺失；此前68份归档的第二副本根还在，但其 `archives/` 子目录也缺失。相同host、相同boot及相同ext4挂载身份已验证，不能简单归为不同主机路由。根目录修改时间约21:45 UTC只是观察，不是删除原因的证明。

最新RB原档及另一自有目录中的第二副本在本次核验时均存在，两份完整2,415,644,107字节SHA均为 `887c2cad…`，读取前后stat未变。对本任务的2,427份运行JSON及五个相关精确脚本作限定调查，没有发现能解释此次缺失的直接删除／移动操作；当前可见的正常构建清理程序也没有提供这两个科研目录的删除记录。原因保持未知，不归责于TTL、其他使用者或某个未观察到的进程。

证据见 `runtime/raw_retention_policy_v1/EXACT_AVAILABILITY_RESULTS_V1.json`（`6a3f516b…`）、`OWN_TASK_RETENTION_INCIDENT_REVIEW_V1.json`（`702b38eb…`）、`source_audit/proper_joint_raw_review_v1/FAILED_REVIEW_LOCAL_RETENTION_V1.json`。旧e1c的9,948份原文本元数据、完整.pt接口检查记录和原资格／collector成功回执仍已保全；它们不能替代缺失的全部原张量重审。重新执行同样的科学程序不等于找回这一次原始字节，所以没有为补洞重跑原实验。

当前跨故障域完整大档保存仍未闭合。正常文件保存入口需要活动工作区中的完整本地文件，未发现可直接把ROG路径交给该入口的已授权流式接口；当前本地剩余空间也不足容纳2.416GB原档。服务没有只读返回此私有大文件的明确容量保证，尚未盲目发起大上传或复制凭据。这项问题不阻止继续推导和实现，但阻止把同机第二份写成耐久保全承诺，也阻止把e1c独立全raw审核写成闭合。

## 29. 真实 Hepta 动态控制误差桥与新学习源封存（12月8日继续推进）

### 29.1 怎样把有限控制证书接到真实 forward

新稿 `portfolio_math/real_hepta_dynamic_bridge_v1/REAL_HEPTA_DYNAMIC_BRIDGE.zh-CN.md` 给出固定生成参数下的一条具体路线：连续 Hepta state 按实际原核运行，控制器只读取预先声明的有限观察和完整动作历史、预算、STOP 状态。有限观察例如已经发生的首层首坐标 event；它不读取隐藏 target，也不把最后一个 bit 当作完整 Markov state。政策必须记住全部已声明历史。

在同一有限历史政策类中，历史给定后的政策概率因子与隐藏连续状态无关，所以在条件归一化时抵消。由此得到与所选政策无关的条件观察转移和终端交付核。探索者若额外读取未声明的 voltage/content，这个抵消一般失败；不能把它收集的条件核直接移给另一种信息权限的控制器。

部署目标接口也明确分开：现有训练器在学生完整交付后读取的 full-public 条件目标表，可以用于训练损失；它不等于在线政策已知道真实目标分布。真实部署可以在独立 TRAIN 数据上训练条件核均值预测器，只向其提供公开输入，并在部署前冻结。对合成机制提前给定完整公开后验表的实验应标为已知分布 oracle，而非自然数据能力。

固定联合核或其经证明的 PSD 代理核，特征范数至多 B。令目标均值误差为 e_q，终端交付均值误差为 e_D，第 t 层转移 TV 误差积累为 α_t，累计费用误差为 e_C，核一致误差为 ε_k；参考政策每动作有明确正下界，条件 KL 上界为 R_t。对同一个历史政策类，推导得到

\[
\zeta_\tau=4\varepsilon_k+4B(e_q+e_D)+8B^2\alpha_T
+\lambda e_C+\tau\sum_t R_t\alpha_t.
\]

若这些量在同一个同时有效事件上确实覆盖全部合法 cell，而且代理模型的实际 primal／dual 间隙不超过 ε，则

\[
F^k_\tau(\widehat\pi)-\inf_{\pi\in\Pi_H}F^k_\tau(\pi)
\le \varepsilon+2\zeta_\tau.
\]

若要声明未正则化目标，还需增加 τΣR_t，或直接给未正则化内层证书。对 `U=1/(c0+F0)`，其中 c0>0、真实F0≥0，相应效用差距至多风险差距除以c0²。这是 flat proper reciprocal 目标，不能无条件移作递归 harmonic NDU 的结论。

允许全部连续 state 信息的政策类可能更强。其与有限历史类之间还要增加独立的 η_class；本文未给这个量数值。新增证明明确告诉实现应测什么，并没有把实际未知模型误差设成零。固定根对偶向量及完整政策表之后才能沿路径自适应决策；到每个节点重新定义并优化另一项条件MMD，通常会改变原根目标。

### 29.2 完整精确见证与原件审查

新数学 PLAN 在运行前固定16个Fraction见证：8个可见历史政策因子抵消、4个越权观察隐藏状态的反例、4个包含目标／转移／核误差的完整连续二动作 simplex。实际一次全人口结果 `bd2ade1b…` 通过；正常格式副本的同一人口实际复算结果 `ba000398…` 通过，16份见证JSON与CSV逐字节一致。连续全域结论通过二次式完成平方和端点条件证明，不以网格代替。

三个反例在代理模型中内层 gap 精确为零，但真实 regret 分别为9/200、1/72、2209/86400。这说明正确解出错误的目标均值或转移模型仍可能给出错误的真实控制选择。全部见证为0NN、0随机抽样、0生成媒体、0优化更新。主文和336行程序已全文根审，全部源清单、结果文件及格式等价逐项核验，根回执 `audit/REAL_HEPTA_DYNAMIC_BRIDGE_ROOT_ACCEPTANCE_V1.json` SHA `f6681109e904988e7587225a17a0c8e628f986a8c753f8594694a6125f2c8ed7`。

### 29.3 新学习实现已经封源，实际资格仍待执行

`experiments/proper_joint_learning_v1/source_v1/` 当前有151个完整成员、2,057,258字节；旧父源130个全部按字节继承，19个新Python文件通过正常五门且格式前后AST完全相同。新manifest SHA为 `27d3e157f161e258e4373d59dc006c5638d1ee30c5381d3b92a3b22e15c96835`。完整源tar为255,768字节，SHA `9c1e71ffa59bacb9bf4d749af376b0bf45799031aac4547fa09d08a5288247c6`；全部151个成员已独立逐字节读回。

完整新protocol文件SHA为 `248447a1bb1b68fdd86e89c917a587c906d7bd1c7a5b2388cc5eaae1e86736d7`，canonical payload SHA为 `dd7c0afc8ea072e8ccc75321a00f487dc409514e7b77575f9f93e3ffd5faa73d`。它固定32条训练轨迹、960次更新和4,320个TEST case，24个主要配对对比、联合／边缘两指标共48行；全部比较共享预声明2,000×15×8的分层bootstrap索引。学习端点只用最后完整step30，没有TEST择优。

生产者、资格与正式collector、每次全梯度／裁剪／完整Adam状态、跨epoch完整恢复、全部TEST原行和最终统计均已有实际源码。根审完整读取六个collector模块，独立同伴读取七个writer／统计模块，另对公开输入、history、checkpoint、目标表作专门审查。完整封源验收回执 `audit/PROPER_JOINT_LEARNING_SOURCE_ROOT_ACCEPTANCE_V1.json` SHA `4b4ce8266f8aec15e3633b8bfc298a07333f667454ee8a7e737c16091142e1ee`。这项接纳只允许进入新运输审查和实际资格，不等于资格或训练已经成功。

### 29.4 封存前发现并修复真实 grad-mode 接口缺陷

独立动态接口审查发现，初稿在 `torch.no_grad()` 中调用继承的完整路径，但 core 的该分支实际返回 `kernel_log_mass=None`，而路径无条件调用其 `.sum()`。只要第一次 core 正常返回，路径就会在此失败。这是源码控制流证据，尚未发生的新实验没有被伪称已运行失败。

源码封存与运输立即暂停，修复限定在新学习模块：TRAIN和只读评价均采用同一个已资格的 score-retaining training representation；评价显式构图但0autograd／backward／clip／Adam，所有原参数、buffer、已有.grad和None、完整优化器状态保持不变。实际core score继续原样保留，collector同时验证真实张量和新增分支声明。该研究不声称快速no_grad推理分支已获验证。

初轮同伴审读“无确认阻断”的过宽结论被明确纠正，原回执保留；新增 `GRAD_MODE_INTERFACE_CORRECTION_V1.json` SHA `78b0ee2fe82dd07510ab2ae07181991b944261f5d4763d8f60390fe0d33eecc6` 记录漏审原因、真实返回接口和修复范围。V19证据包中的原task／worker字节已再次完整取回保存在provenance，未改写历史。此时所有新学习神经资格、正式训练和TEST操作仍为0。

### 29.5 当前继续执行的边界

新资格优先接入HeptaRuntime正常Kaggle路由，使用新任务自有私有输入、固定源及完整归档门。完整入口会依次执行新源数值核资格、两个完整更新／恢复轨迹、后置全原件collector，并保留所有返回或失败。旧403资源和未知提交不作为重新执行的对象。后续正式作业必须通过正常kernel-source输入完整资格原件以及相应前驱，真实挂载成功仍需实证。

旧e1c原树、旧大档和68档第二副本目录缺失问题未关闭；新的数学或学习结果不抵消这项缺失。另一次本地容量观察发现工作目录所在设备不足，而独立根文件系统约有3.2GiB可用；这修正了此前对所有本地位置容量的笼统判断。它仍不提供完整2.416GB原档的已完成合法传输、跨故障域保存或目标服务准入。没有把同host两份副本等同于未来持久性。

## 30. 完整目标均值误差证书、实际云输入恢复与下一层求解器

本节记录2026年12月8日的新进展，保留前文各时间截面的原判断。全局原目标、自然语义模型、大规模多模态训练收益及连续主动20小时均未在此宣称完成。

### 30.1 全部560公开条件组的目标均值误差已经实际认证

在原64模板、960个实际公开NPZ构成的完整560条件组上，固定两个基线：全局先验均值，以及只接收公开token的已知先验文本条件均值。后者在缺文本时返回全局先验；合法但字典外的token也有预定fallback，但字典外输入不属于此次准确性证书。它没有读取mask、私有配置索引、actor、critic或完整真实后验，也不是已经训练好的自然语义预测器。

新5文件源码manifest `5ed25d665c27e23398286aee48c1aac5f6cb3324f53d97c34f3ef1deccb48208` 在运行前封存，PLAN固定全部560×2组、4个核、4,480个平方范数区间。原2,080个上三角pair提供6,240个指数区间，展开完整4,096个Gram元素；本次重新核对3601个原件和全部公开NPZ身份、重新分组和计算完整条件律，但不把复用已有指数证明说成第二次独立重证指数或重新解码媒体。

唯一全人口运行5.332秒通过，结果SHA `b8aa92f05b2ac7358d9b78f1f17fb1c0f3c3781f38ca14df533cc11dff703dc1`。全部17×64个条件塔式等式和2,080个总体二次型系数恒等式严格成立，原树及外部固定文件前后未变。0NN、0autograd、0renderer、0codec、0随机抽样。

根审另外使用完整64×64矩阵求和，独立复算全部4,480个有符号二次型区间、1,120个定向平方根包围、全部差权重和完整输出清单，结果一致。首次根读仅因保留目录前缀`actual_v1/`的预期错误而在0区间处停止，诊断保留；修正读取契约后完成实际独审，没有重跑原科学生产。根验收 `audit/CONDITIONAL_TARGET_MEAN_CERTIFICATE_ACTUAL_ROOT_ACCEPTANCE_V1.json` SHA `75a7c060f66e7453ce0341485779b502d752a19917fdb21b0c4202b63d48c34e`。

下表为严格有理区间的十进制诊断值；完整上下界在原件中。

| 完整人口量 | 全局先验 | 公开文本条件先验 |
|---|---:|---:|
| 按实际输入概率加权的平均e_q² | 0.5923734083840738 | 0.3141189012157287 |
| 560组中最大e_q² | 0.9844641587824900 | 0.9844641587824900 |
| 最大e_q上界的十进制值 | 0.9922016724348383 | 0.9922016724348383 |
| 差权重向量精确为零的组数 | 0 | 16 |

逐组比较中336组严格改善、224组完全同一差向量、0组反向、0组未决。总体平方误差减少约0.2782545072；该总体等式由条件塔和系数恒等式证明，没有把560个不等概率组当作等权样本。此人口碰巧没有反向组，并不把“条件化对每个任意x都改善”当作一般定理。最坏误差没有降低，说明文本缺失等困难条件仍妨碍统一保证；不能因为内层solver收敛就把这项误差归零。

完整12原输出共15,832,895字节，已逐成员读回保全至 `portfolio_math/conditional_target_mean_certificate_v1/actual_output_v1.tar.xz`，307,952字节，SHA `4a479373fd554abd5ef4488193f7d293a4b1bcc90a20cc979b058630d627f828`。

### 30.2 新学习入口完成准入，实际Kaggle会话进入原上传后缀恢复

固定输入包实际保全了4个祖先、3601成员完整原数据及六个原输入JSON，连同原仓库LICENSE共9个成员。11,429,100字节完整tar的SHA为 `cbd228a02a350e6b7fadf76dfb3f4986517c1b793eb56de42a367e2431964484`；原件前后全SHA一致。其制包原外层启动未知保留，经正常future-fence后，同一原子科学claim的恢复才完成，不把历史未知写成从未执行。

最终Kaggle入口497,044字节，SHA `8bd38232adef4e16ec1abae289f149b0b4f3f890fe89f931b5fcd9134a75a802`。根审独立重构完整入口，核对3个内嵌运输模块、151科学源及完整tar各成员、协议、858资格原件和9个collector原件人口；最终入口验收SHA `66d36464a8946d576fb3bbf3af09e62549e850529d236dbe5be741859ce37b26`。正常guard展开的892,226字节低于2MiB源上限，仍需实际正常入口检查和完整挂载。

正常plan已实际返回同一新任务的PLANNED状态，固定Sunfo身份、CPU、private notebook、网络关闭、完整源及manifest等逐项匹配。第一次正常execute的外层exit0仅意味着路由返回：它实际停在输入上传的RECONCILIATION_REQUIRED，不能记为神经资格通过。

对原上传会话的正常inspect给出新的正面证据：原StartBlobUpload已经ACK，服务器确认前8,388,608字节，剩余3,040,492字节；dataset create尚未开始，也无notebook submit effect。正常原状态机支持从确认offset续传剩余范围，复用原ACK、原session、原logical request、原dataset身份和原账户。根审完整读取相关router和adapter分支后准入一次该原会话进度调用，回执SHA `45e4629405b516f924c6a2c9a64248bce62956003e0a9f1fc0821a662cfab5c8`。原超时和未知历史保留，不创建第二上传身份，不把续传成功预先记成模型运行成功。本节截面尚无实际新NN资格、训练或TEST结果。

后续同一原会话进展（UTC 23:25:37，即纽约18:25:37）：正常续传已完成，原私有dataset version1进入READY_FOR_MOUNT且remote_effect_unknown=false；同一新notebook首次submit已confirmed，随后原身份观察为RUNNING且identity_verified=true。原回执 `runtime/proper_joint_learning_v1/NORMAL_SUFFIX_RESUME_ORIGINAL_V1.json` SHA `414b5b02312adffac6635fe1fc6398347ffcf5b76faacc253e9b5a83bdb31038`。这确认真实云任务已经开始运行；仍不等于内部数值或神经资格已经通过，必须继续完整collect和原件审查。

### 30.3 从数学证书接到实际可部署策略

新的score-free路径候选明确只在no_grad分支工作，直接保留core返回的None score、真实事件和完整媒体。它不调用旧路径的`.sum(None)`，也不伪造零分数。历史表包含1111个结构历史、111个可继续控制节点；五个内容动作和STOP的费用、预算及观察信息均显式绑定。当前候选尚未封存或获得新神经资格，旧27d3学习源码保持不变。

根侧正在实现通用有限历史树求解器：完整条件核的机会期望先进入Q值，然后才在动作上做soft-min；根对偶向量沿整条生成路径固定。最终策略采用2^48整数概率表，证书重新计算这张实际表的精确流、费用、熵及正则/未正则全局缺口，不能只验证部署前的浮点softmax。

新推导还指出，同一真实动力学下、仅目标均值有误差时，两个策略比较中的目标范数常数会抵消：真实regret至多为近似目标下的缺口ε，再加 `2 e_q ||m_pi-m_pi*||`。可用完整终端均值凸包的直径或候选特定半径求严格上界。这比重复支付两个目标范数的绝对误差更紧，但并不消除真实动力学、终端核、费用和政策类近似误差。该新通用实现与对应实际资格继续推进，未以设计稿代替完成结论。

## 31. 编码初态、全局条件风险与实际学习：2026-12-08 纽约晚间

**这一版新增的三个结论：** 小型 Hepta 研究生成器确实将文字、声音、图像和视频编码为同一生成过程的初态；有限历史模型的全局控制问题有可计算的上下界；在实际已登记人口上，把不同输入混在一起计算输出风险会得到完全错误的成功结论。真实生成器已经经过六次更新的独立算术复核，动态策略优于固定策略仍不是观测事实。

### 31.1 encoder → forward process 不是假设，已经逐值核对

固定源码把图像和可见掩码送入图像 encoder，对四个视频帧复用该 encoder 再作时间聚合，音频与其掩码进入音频头，文本 token embedding 取均值；四路拼接、仿射变换和 tanh 产生 context。初态 shared=context、slots=tanh(W·context+b)，Hepta 第一层 content=tanh(context)。电压、适应、事件和反馈为零；目标模板与未来观测不进入编码。这是有实际输入尺度的研究模型，不是开放世界 foundation model。

独立重建用了原 NPZ 与每个任务开始时的权重：两个 slot 各三次训练与一次评估、共八个输入条件、32条实际轨迹。初始与最终对照分别为 Hepta-17 的 joint/target_text_rb 与 Ordinary-29 的 marginal/raw；这两组不能当作受控架构效果对比。使用扩展精度数组，而非调用作者 encoder，7,168个融合、shared、slot及核心数值最大绝对差小于 1.0e-15；1,024个第一层 content 均非零；其余3,168个应零的场与反馈精确为零。两组更新的全局 case 编号分别为 0–2 与 3–5，但各自从 INITIAL 开始。独立程序的第一次检查错误地用第二组的全局编号找前置权重，原失败保留；按冻结的每组 case 顺序修正后的完整运行才是以上结果。[重建代码与逐路径结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/encoder)。

### 31.2 应全局最大化什么

对冻结 θ、公开输入 x 和可见历史策略 π，完整同次交付为 Y。选择能刻画四模态及其对应关系的特征 φ，定义生成均值 μ_x、外部目标均值 q_x、完整资源费用 C 与参考策略 π₀。单层可验收目标为 Σ_x p_x (||μ_x−q_x||²+λE[C|x]+τ KL(Pπ|x || Pπ₀|x))；硬预算以及必交模态另受逐路径约束。若明确选用 U=1/(c₀+F)，最大化 U 与最小化 F 排序相同。并非所有递归 NDU 都能通过这一替换求解；平均各 x 的 U、对平均风险取 U、把输出混起来之后计算 U 也不是同一任务。

反例用项目全64模板、960个实际公开投影、560输入组及2080个已登记联合媒体核值。令生成器不读取输入，只按真实模板先验产生输出：总体输出分布与目标完全相同，无条件风险严格为0；按输入正确评分，联合媒体核风险却约为 **0.592373408384**。用完整模板身份核可得精确条件风险 **451/800**。若在有限 x 上用特征 e_x⊗φ(Y)/√p_x，乘积空间的联合均值差恰为原目标；漏掉 √p_x 则再次低估稀有输入。实际最稀组质量为1/12000，两独立输入落同组的概率841/150000，提示训练应采用事先登记的组内配对和正确总体加权。[原人口试验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/conditional-objective)。

### 31.3 最优性在有限模型上已做到何种程度

由 encoder 初始化后，以 shared/文字/声音/图像/视频/STOP 控制前向生成。每次机会转移先取条件期望，再按合法动作做软极小或未正则极小。把联合均值平方提升到一个全局共用的对偶向量，获得整个输入条件律的下界；按实际48位动作表算候选上界。温度 τ 改变目标，必须把 Fτ 和 F₀ 分开报告。

通用求解器在六个封闭模型与五个数值锚点完成2,054个确定策略、6,467次对偶提议更新（0神经模型更新）。1,111个节点的完整合成模型含111个控制节点；在该模型 τ=1/8 的间隙上界约4.94e−29，而同一策略的原 F₀ 间隙上界为0.056044。二者是上界，并非测得的损失差，且输入核是显式模型，不是真实 Hepta 未知条件核的估计。原77项输出/8,031,647B曾逐件检查，源 manifest fa3ee217…，完整旧包 SHA e530b2e6…；旧临时卷现未恢复，不能把哈希当作现在也可下载的原字节。[通用运行记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/finite-history-audit-supplement.zh-CN.md)。

新稳健版本允许每个机会概率落在区间内、每个联合终端均值落在球内。候选上界含模型误差半径、成本及熵；下界对共同 f 做保守 Bellman；外部 q 偏差按相同模型和策略类最高再付 2e_q·策略均值半径。完整1215个可行真实模型、27对照政策、两个温度、三个目标偏移，全196830次比较无一违界；失败概率为零的名义支路若实际可有 r 的质量，漏掉它的风险可恰为 r²。另对1111结构节点、555概率区间作点/宽域试验，真实合成间隙上界由0.40340637增到0.45948518，展示未知模型的代价。原始比较 CSV 48,278,235B，全包 SHA 61e3af0d…。[可运行源码和每个原件的哈希](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/robust-reference)。这些比较验证证书算法，不是神经收益。

### 31.4 学习资格与动态选择的实际证据

HeptaRuntime 正常 Kaggle 原学习任务150620051/v1完成。原账号和正常路由最终收到45件、331,565,745B；对完整330,649,463B归档逐文件复核，展开5,061项/571,568,301B。此前超时与 HTTP 长度不符的失败未抹去；没有换逻辑身份重跑科学。

独立原始读者第一次漏包一份运行时所需的静态输入哈希表；补齐后又发现旧读者错误要求“编码初态所有核心域全零”。依据冻结 encoder/核心源码和有理数 tanh 相邻浮点包围修正。最终 V4 全量通过：2祖先/2训练槽、6训练+2评估、32条生成路径、96核心转移、128媒体、16目标抽样、48个头部梯度张量、6个完整生成器梯度向量、6次裁剪及Adam、6完整checkpoint、4次严格恢复。每个向量55项共589,968个标量。独立读者新增NN/自动微分/优化器调用均为0；它独立核了末端有限律及头部导数、已有完整向量与更新算术，不声称从头独立推导了整网链式法则、684个数值导数或所有 Adam 浮点位。[完整独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/evidence/NEURAL_QUALIFICATION_REVIEW.json)。

真实资格32条恰好全是 shared→shared→shared→stop。逐包检查96个原始张量：把不同输入和训练时点合并才得到7个有样本的“历史＋动作”位置，总结构555个，另548个未观察。不能从这些记录直接得出根应选文本还是音频。[原32条支持覆盖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/neural-support/SUPPORT.json)。此前真实Action-CV 16组动态与强固定对比2正14负，13个区间全负，差的中位数−0.00857535；联合训练资格不推翻这一负结果。

### 31.5 怎样有效收集下一批轨迹

采样律 ν 与目标 KL 先验 π₀ 应分开。H=3、有5个内容动作和STOP时，完整开环动作串数 S₃=156。剩d步时按 1/S_d 停止，各内容动作按 S_{d-1}/S_d 选。理想概率下，任一确定性反馈策略的完整路径重要性权重二阶矩恰为156；均匀逐行选择最坏为216。156也是整个策略类的 minimax 下界：156个开环动作串互斥完备，至少一个在任意采集律下概率≤1/156。48位部署的精确上界略大于156，已用实际部署表重新验算。对163,806个反馈实现计划、两种机会律、三种采样方案的982,836个二阶矩，以及24,024个小分母整数行，都有完整有理数输出。8个真实输入的8,888行已通过实际 FrozenHistoryPolicy 接口。该律平均走215/78步，比均匀律的455/216步更长；不能把固定轨迹数的27.78%上界下降解释成同等耗时的收益。[定理、实现、完整部署验证](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/exploration)。

对真正的“调仓有没有用”，可固定同一初态/前缀和生成权重，在真实 bit 出现后比较两个后续动作，形成四个联合输出/费用条件量。最强反馈优化二维方框，最强静态优化整条对角线；不许随机挑弱基线。六个有限世界和750个恒等式实测，其中一个例子的最优反馈39/128，最强静态48/128，但看见信号就硬切换的风险1/2反而更差。小样本TEST演示区间仍很宽，如实拒绝优势结论。当前600路径资格用于有/无score推理同一性，不替代真实双干预和独立TEST。[全量设计与证据包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/evidence)。

### 31.6 交付状态与原目标余量

本版截止2026-12-08纽约约20:20：600路径 HeptaRuntime Kaggle 150633869/v1 已收到提供方 COMPLETE，完整采集/独立科学结果仍须另列；正式首训练任务具体为 hepta-17-32/joint/raw/seed 202612081801/epoch 0，已核完整入口，首次计划因同一受管账号忙未获运行。正式136项均从原151科学源恢复并独立核过前驱、种子、全文件名和17项计数；计划64训练阶段和72评估阶段，960真实优化步、4,320评估任务、21,120路径/84,480媒体。这些是应完成的人口，**不是已经完成的正式训练**。不把训练资格、602MB级归档或总墙钟时间当成达到原目标。

自然数据泛化、真实多路控制的稳定优于强固定、外部q与真实动力学误差、可学习联合解码器/共用潜变量、物理预算、策略类外与一般非凸神经训练的全局性仍开放。实际科研正反结果按语义分别验收。报告与旧证据包 V20 保留；这一版用经 Git 逐字回读的[八个新增原档](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/evidence)补充后续证据，并提供[训练/推理工程说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/455a1d283a2155177be08543f4e219b0a04ac4fe/research/ndu-portfolio-control/20261209/TRAINING_AND_INFERENCE.zh-CN.md)。

## 32. 原始四模态交付上的反馈干预与递归 NDU 全局求解

截至纽约 2026-12-08 约20:53。本节保留两种实测结果及其适用范围。对同一冻结 Hepta 生成器，已实际施加两种动作干预并取回全部四模态交付。原“联合输出误差最小”的独立测试未确立动态优势。对这些已观测交付定义严格的有限经验模型后，还可以直接求解项目讨论的正递归 NDU，两组分布各自有精确的经验最优解，拟合时获得的最优动作随样本分布改变。

### 32.1 编码器能区分输入，还要看区分的尺度

对原 64 个模板的 960 个公开投影、560 个不同输入组，分别使用 Hepta-17 与 Ordinary-29 的初始/三次更新后权重，实际进行3,840次无梯度编码。每个检查点的560个32维编码在数值上都不同。独立保存的实际路径与直接算出的编码最大误差为 5.77×10^-15。四个端点总计626,080个编码组对，对应156,520个不同输入对，其中155,440对的目标输出律严格不同。共有160个不同的目标律。此结果限于这份有限公开输入源。

设外部目标的联合核均值为 q_x，模型只能通过编码 z_x 看到输入。若某个后续映射是 L-Lipschitz，对互异两个输入 i,j，展开三角不等式并最小化两边加权平方误差，得到该对贡献下界

$$
\frac{p_i p_j}{p_i+p_j}\big(\|q_i-q_j\|-L\|z_i-z_j\|\big)_+^2.
$$

对不相交的输入对求和能得到全输入的误差下界。根复核对每个报告的 L 重验了所有被选组的不相交性、有理贡献之和，且直接对投影数组验证560个代表均逐位相同、组间互异。依次按 Hepta 初/末、Ordinary 初/末，精确插值所必须的 L 为约7217.71、8977.99、2088.44、835.62。固定 L=1 时，互不相交组给出的加权 MMD² 下界为 0.14469、0.13510、0.14644、0.13492。L 的含义取决于表示使用的尺度，此处没有测得真实解码器的 L。最敏感的见证中，其余六个公开字段逐字节相同，只有音频不同，音频向量 L²距离约1.2786，目标核距离至少0.3334。完整计算保留29,120,356字节的36成员归档，仓库另提供含所有编码、逐组下界、源码和证明的885,268字节包。[编码几何研究与根复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a2cb43acbd9d19730834d4e4ad93ae5a418960e0/research/ndu-portfolio-control/20261209/encoder-geometry)

### 32.2 实际干预后，反馈与最强固定策略如何比较

固定原 Kaggle 学习资格 150620051/v1 的 Hepta-17 联合训练权重（恰好三次更新后，checkpoint SHA ab33330f…），固定 mask-15/config-000。首先执行一个 shared 动作，读取核心第一层的实际二元事件，然后在同一个前缀分别执行 text、audio，最后 STOP 并解码全部文字、波形、图片、视频。每个动作分支实付130点，二者起始状态、前缀随机数和首步原始包一致。政策输入只有公开初始值和已发生的事件。生成运行使用 ROG 的单线程 float64、PyTorch 2.10.0+cpu。作为输入的云训练权重来自 Kaggle 的2.11.0+cpu环境。

96个独立寻址的复制块分为32个拟合块和64个测试块。每块有两组独立创新，每组执行两种干预，实计384路径、768核心转移、1,536个交付媒体。一个块内的两组用于估计两个独立交付的核乘积，同一组内的两种动作则可共用随机数。原始统计目标为终端四模态联合 MMD²。动作概率 s0,s1 在完整方框中选择，静态族是 s0=s1 的整条线。经验二次式允许不定，求解器覆盖角点、边、内部驻点和退化情形。冻结策略使用真实48位概率表示。TEST中对整个连续静态族给出95%同时区间，概率解释依赖不同复制块能代表相互独立的创新。

| 独立测试比较 | 静态风险减去冻结动态风险，正号利于动态 |
|---|---:|
| 事先用 FIT 选定的固定混合，音频概率0.88817 | +0.01182324 |
| 总选音频 | +0.01905459 |
| 总选文字 | −0.00641678 |
| TEST样本内全静态混合的最低风险，音频概率0.21137 | −0.00838825 |
| 真实“最佳静态减冻结动态”的保守95%同时区间 | [−1.16877, 1.15199] |

拟合选择为事件0选音频、事件1选文字。FIT观测事件计数46/18，TEST为98/30。真实干预能实际完成。该测试的同时区间包含零，因此不能据此宣称真实分布中存在已证实的再平衡增益。上表第二、第三行也说明只选一个固定对手会改变表面结论。

独立读者读取全部12,777个原始 payload 文件及其哈希，从768个原张量重新读取事件，核对192对干预前缀的原始张量文件字节一致，逐份重解1,536个媒体。用整数差平方、有理模态距离重算768个核值，最大差2.22×10^-16，重新求得上述静态最优点。总原档12,779成员、355,411,845字节，完整压缩归档83,690,707字节，SHA 37587d76…。可下载的小包有全部384个完整四模态观测、外部目标、公开输入、96块核记录等495件，1,770,792字节，SHA 19d1fbe1…。[预先冻结的设计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d7428c28fcbce35d44e75b149b15df25a3d1c249/research/ndu-portfolio-control/20261209/real-event-value) · [完整交付值、原始结果与独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f7f62a72cd6bb7f02a49faf880707fa9194dd441/research/ndu-portfolio-control/20261209/real-event-value)

### 32.3 保留递归 NDU 并约束联合输出误差

把上述实物构造成两份有限经验模型。每份中观察到的前缀等权，动作给定后使用全部实际对应交付。记 k 是既定的四模态特征核，y* 是该输入的唯一外部目标，终端效用为 1+k(Y,y*)。在根和观察位各用固定的即时效用1/8、1/4，β=1。令 z_ba 为给定 bit b 和动作 a 的平均终端倒数，p_b 为 bit 边缘概率，并记 g_i(z)=z/(1+iz)。则完整的根倒数为

$$
W(s)=g_{1/8}\Big(\sum_b p_b g_{1/4}((1-s_b)z_{b0}+s_bz_{b1})\Big).
$$

同时记 R(s)=‖μ(s)−q‖²。要在质量要求下最大化递归 NDU，求 min W(s) 且 R(s)≤κ。若业务目标愿意给误差固定价格，也可另求 min W(s)+R(s)。这两条目标对同一组交付会得出不同选择。它们是明确选定的一组效用、成本与风险定义，有其他业务偏好时需要重设这些量。

对于一般有限完全可见历史，值从单个标量扩展为每个子树可实现的 (终端均值, 普通期望费用, 递归倒数) 集合。先按动作及随后机会事件的概率合成均值与费用，再将子树的期望倒数代入当前 g。将子策略分别限制在实际可达的后继历史能证明递推的两个包含方向，硬预算保留在合法动作中。根集合与误差上限、费用上限相交即可求全局最优。g 非线性时随机化时点改变问题：两个终端倒数为1、3，g(z)=z/(1+z)，在未公开的等概率决策下得到2/3；先公开抽签再平均两个倒数得到5/8，相差1/24。

在本例两个连续动作概率上，均值为仿射、R 为二次型。在上述 FIT 和 TEST 两份经验模型中，κ=0、1/2、5/8 均不可行；κ=3/4、1、2 时两类最优政策均为总选 text。κ=3/4 时 FIT 的效用约1.906035，TEST约1.871530。这里没有继续优化同一输入的自然语言内容，只是在已经规定的两条实际生成路线中选择频率。

对加权目标，量化后完整Gram和实际条件倒数使综合目标在这两个方框上都可证明强凸，常数下界分别为0.00182308和0.00159009。先用精确有理数验证曲率，再对48位候选用梯度线性最小值给出覆盖整方框的下界。计入核、倒数和舍入后，全部四个最优缺口均小于1.81×10^-14。此前同一研究的登记矩形算法在 TEST 二维上限 12,000 次处留下2.51×10^-6，原记录和新的曲率证书同时保留。

| 经验分布 | 动态最优音频概率（事件0，事件1） | 最佳固定音频概率 | 最佳静态减最佳动态 |
|---|---:|---:|---:|
| FIT | (0.568143, 0) | 0.401477 | +0.000816455 |
| TEST 上重新优化 | (0, 0.852175) | 0.237386 | +0.000403793 |

FIT的两种策略都冻结以后，在TEST经验分布上动态为1.167489215，静态为1.166730900，静态减动态为 **−0.000758315**。由公开输入正确初始化、条件风险选对以及代理控制问题全局求准，三者仍不足以保证一份数据上的最优调仓能迁移到另一份。此处FIT/TEST按原干预计划独立生成，递归目标是看到原干预试验以后声明的探索性重新分析，表内细小间隙是给定经验模型的数学误差。原真正独立块检验的抽样区间见上一节。[预先固定的新经验律目标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d55416433e1df87c9b06254b1af3524642da4e3/research/ndu-portfolio-control/20261209/harmonic-empirical/PLAN.json) · [全套程序、证明、Gram和误差证书](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ed0542cdbd8358e8a3157d78af8ccb1619690bf5/research/ndu-portfolio-control/20261209/harmonic-empirical)

### 32.4 通用数值程序与云状态

先前只剩已验收哈希的通用求解器，现以找回的六个实际模块和新源清单重现。77份输出、6,467次提议更新、六个模型、五个反例/数值锚点全部通过。1,111节点的合成模型正则缺口4.935854×10^-29，原目标缺口上界0.056043367。完整433,072字节归档包含8个源对象与77个输出对象，SHA 776d93c3…。八份第31节证据另已按固定提交从Git逐字节回读，均符合登记的SHA-256。[通用求解器与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1b7f3f054922395c33b456e0e3fcfb1b1200f4f9/research/ndu-portfolio-control/20261209/finite-history-solver)

600路径的 HeptaRuntime Kaggle 150633869/v1 已获平台 COMPLETE，完整目录实际33件，其中28个数据分片，总237,297,158字节。首次普通HTTP取回因长度声明不符失败，原账号原版本正在逐文件取回，通过完整校验以前仍记为运输中。正式136块首项取得正常计划，该管理租约过期时无任何远端提交，同一科学输入和身份正在正常刷新执行租约。完整136块、跨自然数据泛化及真实总体中的动态优势仍需各自证据。主线与实验分支的深度覆盖区分见第1、31节。

### 32.5 音频旁路实测与正式首作业的最新回执

在第32.1节定位音频压缩后，另冻结公开音频旁路实验。紧凑方案使用32个预定 Walsh 投影与音频掩码均值，共33维；完整方案使用1024个公开波形值和掩码均值，共1025维。固定增益拼接原32维 context，按原输入先验把总方差重新标到原值，另留未重标度对照。该方案只用公开输入做表示，效用由原外部目标评价。四权重×两条旁路×两种尺度的2,504,320个输入对、176组L证书、33,060条互不重叠边均已独立核验。独立程序从9种公开音频视图直接作288个Walsh字符投影，对全部156,520个目标对重建核距离，结果字节 SHA a004e488…。每行依次为原始/紧凑旁路/完整旁路的必要最大斜率。

| 检查点 | 原始 | 33维旁路 | 1025维旁路 |
|---|---:|---:|---:|
| Hepta 初始 | 7217.71 | 3247.56 | 282.56 |
| Hepta 三步更新后 | 8977.99 | 1406.07 | 133.10 |
| Ordinary 初始 | 2088.44 | 1514.77 | 145.70 |
| Ordinary 三步更新后 | 835.62 | 452.65 | 82.06 |

完整旁路将原音频方向的所需斜率都降至0.595以内。新的全局最难对前三者只在视频不同，第四者在图片与视频不同。然而，总方差固定时完整旁路在L=1下的全局不交叠匹配误差下界变成0.17476、0.16834、0.17565、0.17017，高于原0.14469、0.13510、0.14644、0.13492。它同时拉开与压缩不同组，不能据此推断实际风险的升降。以上属于观察到原音频现象后的探索性设计。

正式首作业已按同一科学身份和完整原意图获得新管理租约，唯一实际 submit 返回HTTP499。受管服务记录 remote_effect_unknown=true，尚无kernel_id或版本，状态为 RECONCILIATION_REQUIRED。没有足够证据判断提供方是否已接收，也不能把计划的15次训练更新计为已执行。继续按原slug与原账号对账可避免重复执行同一科学任务。

## 33. 受约束策略的实际部署与全模态编码检验

本节截至纽约时间 2026 年 12 月 8 日 21 时 29 分。主线固定于 `494689d10dde0883f9140b9ed6c42f1c97833fac`。以下研究使用原始 Kaggle 权重。ROG 正式研究另有自己的环境、亲本及统计人口。

### 33.1 有限经验模型中最大化递归 NDU

同一公开输入、固定 Hepta 权重，先执行共享更新并观测事件位，再在文字与音频路径间配置概率，然后停止并交付全部四模态。记两个事件位下的音频配置为 $s_b$，联合交付为 $Y$，外部目标为 $y_*$，$k$ 是实际文字、PCM、RGB 图片及视频的联合核。终端逆效用为 $1/(1+k(Y,y_*))$，令 $z_b(s_b)$ 为其条件期望，$g_i(z)=z/(1+iz)$。则 $W(s)=g_{1/8}(\sum_b p_b g_{1/4}(z_b(s_b)))$，全局递归效用为 $U=1/W$。约束是交付的联合核均值与外部目标核均值的距离平方 $R(s)\le\rho$，并须支付所有服务费。此组两个动作同价。

| 经验模型 | FIT | 独立 TEST |
|---|---:|---:|
| 反馈族最小 $R$ | 0.643627394 | 0.626735469 |
| 固定族最小 $R$ | 0.645515005 | 0.629241897 |
| 分离两族的风险上限 | 0.644 | 0.628 |
| 该上限下反馈最优 $U$ | 1.88825123 | 1.859919 |
| 逆效用最优间隙上界 | $2.44\times10^{-14}$ | $7.43\times10^{-9}$ |

每列分别在自身经验分布上求解。证书使用曲率下界、拉格朗日切面下界和 48 位可执行概率上界。对惩罚目标 $W+R$，四组数值最优间隙均小于 $1.81\times10^{-14}$。在 FIT 上冻结反馈和固定解再评 TEST，固定减反馈损失为 $-0.00075831467$，固定解较好。为控制采样误差，证明使用中心化的未归一化事件分支矩，避免除以稀有事件概率。在独立前缀假设下，整个连续策略族 TEST 的 95% 同时误差半宽分别为 0.11134（逆效用）、0.72098（联合风险）、0.83232（两者之和）。[受约束求解器及证明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/94785cdf10c37a2c20251fc2a45ed2bfe9dab5ab/research/ndu-portfolio-control/20261209/harmonic-empirical)

### 33.2 把求解表交给真实生成器

将 FIT 上风险上限 0.644 的反馈解及 FIT 上整个固定族的最小风险解，编译为各含 1,111 行的 48 位整数策略表。另取全新随机流，每个独立区块含两个独立前缀，在同一前缀上分别实际部署两张表，自主抽取第二个动作。一共 128 个区块，512 条完整路径、1,024 个 core 转移、2,048 件物理媒体。每条实付 130 credits，预算为 190。

| 实际部署 | 反馈表 | 固定表 |
|---|---:|---:|
| 事件位 0 出现 160 次时选音频 | 104 | 87 |
| 事件位 1 出现 96 次时选音频 | 0 | 56 |
| 递归 NDU 点估计 | 1.88580805 | 1.87359136 |
| 联合风险点估计 | 0.65604839 | 0.65397194 |
| 联合风险边际 95% 区间 | [0.29593, 1.01617] | [0.29385, 1.01409] |

冻结的反馈表确实随事件改变配置。两表的部署风险点估计均高于 0.644，区间跨过阈值。固定减反馈的成对风险差为 $-0.00207645$，预登记的分布无关 95% 区间为 $[-0.72232,0.71817]$，真实可行性仍未判定。独立程序核过 17,026 个原载荷、466,787,546 字节，从原张量读出 1,024 个事件并重放 1,536 次决策，其中 416 次需重建随机整数。每份交付均解码，768 个重算核值的最大差为 $2.22\times10^{-16}$。[实际策略、运行程序和独立回执](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/936f574c033e127b3156b6fa8de7aed620f77560/research/ndu-portfolio-control/20261209/deployed-harmonic)

### 33.3 检验编码旁路是否改善已训练的联合输出分布

9 种封存公开波形的仿射秩为 8，完整波形旁路在这些输入上的两两距离可以由 8 个坐标重建。按 560 个公开组做五折，每折三份训练、一份选带宽、一份测试，各组在 TEST 出现一次。每个训练组给 16 个实抽模板标签，四份标签抽样重复。初始及三步更新后的 Hepta 各有 32 维与 40 维两臂，另有仅用训练集的先验基线。11,200 次联合模板采样交付 44,800 个实际文件，共 30,141,783 字节。64 个模板均解码并核对哈希，独立程序重算风险的最大差为 $2.77\times10^{-15}$。

| 已学习联合模板分布 | 原 32 维 | 加旁路的 40 维 | 后者减前者（低为优） |
|---|---:|---:|---:|
| 初始 Hepta | 0.42205043 | 0.42680306 | +0.00475263 |
| 资格训练后的 Hepta | 0.43759742 | 0.44331434 | +0.00571692 |

仅用训练集的先验风险为 0.60033867。资格阶段见过 560 组中的 3 组；从固定预测排除这 3 组，训练后旁路差仍为 +0.00578219。旁路改善某些几何距离，却提高了本次测试的平均联合分布误差。这里使用封闭的 64 个模板和有限的标签预算。完整原档 44,922 成员，8,365,188 字节，SHA-256 为 `532abaaf55912c05c2da21bd5ec5b2504941b2bc4c2dfcc2e5a6adcaf90c90d5`。精简包保留全部 44,800 项原文件恢复映射，SHA-256 为 `48e3f0a8828d0c91758facca3e0f0ed473f53a4becac5ff11f8a79086be959ba`。

### 33.4 自然输入的词序碰撞与可变长文字头

取 GRID 的 11 个实际视听样例，每个样例固定视听输入与全部随机流，分别输入 `blue before red` 与 `red before blue`。全部 11 对的生成内容上下文均逐字节相同，44 对实际交付文件也逐字节相同。原文字路径采用无位置均值池化。原交付文字只有 63 个动作类别和 17 个声音类别。在原融合权重前使用预设位置加权，可分开这 11 对上下文，顺序语义能否进入最终四模态交付仍需另测。[语料来源、固定协议和实物](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f6c77cfddcc8b3976b7dc874c7b5cee7763e9901/research/ndu-portfolio-control/20261209/natural-grid)

第二个实验将转录输入换成中性词，使用每段真实音视频的六个连续半秒窗。收集六个实际 Hepta 共享转移的状态及一次实际停止时的共享分量，以此驱动新增的可变长字节 GRU。十一折逐句留出，每折十句训练、一句测试。两个随机初值，两臂采用等参数 GRU，其中一臂将条件输入置零。每个头 80 步，共 44 次拟合、3,520 次文字头更新，原 Hepta 权重冻结。教师强制的 257 类分布包含 EOS，推理限制在 GRID 的字母、空格及 EOS，最长 48 字节。

| 留出结果 | 用真实 Hepta 状态 | 同架构全零输入 |
|---|---:|---:|
| 句子×随机初值 | 22 | 22 |
| 平均字节负对数似然（含 EOS） | 1.898224 | 1.854279 |
| 平均归一化字符编辑距离 | 0.997976 | 1.114586 |
| 整句正确 | 0 | 0 |
| 达到 48 字节上限 | 7 | 9 |

独立程序核过 727 个原载荷、41,523,350 字节，按矩阵运算重算两级 GRU 和 44 份贪心输出，全部输出文本逐字节相符。logit 与 NLL 最大绝对差分别为 $5.33\times10^{-15}$ 和 $8.89\times10^{-16}$。22 个配对中有 15 个的条件臂 NLL 更高。本次接通可变长文本交付，主指标未见真实状态改善转录。[训练、原始结果与独立重放](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/936f574c033e127b3156b6fa8de7aed620f77560/research/ndu-portfolio-control/20261209/natural-grid)

### 33.5 正式人口与研究边界

原 Kaggle 学习资格 150620051/v1 已有全量原件与独立读审。另一个 Kaggle 原作业 150633869/v1 在提供方显示 COMPLETE，600 条路径所在的 33 项原始目录一度传输截断，仍在逐文件校验。两项后续正式提交均返回 HTTP 499，是否生效还须对账。ROG 正式研究有独立环境和人口，136 个作业包含 64 个训练块、72 个评价块。已收齐 004 训练原件、064 未训练基线、从 000 合格前驱严格恢复的 001 第二轮训练块。004 有 15 次更新、60 条路径、240 件媒体，064 有 60 个评价请求、240 条路径、960 件媒体。最终统计仍待全体指定端点与独立复核。

独立 ROG 学习算术读审第一版因资产清单字段变化止于零张量准入，第二版改为检查全部 3,601 个物理成员和嵌套清单，随后在第六次更新的一项裁剪系数发现 1 ULP 差异。逐项对照已安装 PyTorch 与原训练源码后，按实际后端“先取倒数再乘”复算，6×55 个原梯度张量全部逐字节一致。使用日志中的标量除法则有 500,055 个标量不同。此修复只影响独立重算的算子次序，其余学习链全门仍需重跑验证。

固定初态的真实生成回路、有限模型的受约束最优解、部署执行、按留出组估计联合输出分布、可变长文字交付均已取得实验结果。任意自然输入的充分状态、递归 NDU 的语义标定、开放输入分布上的可行性与动态收益、非凸生成器与策略的联合全局最优仍需各自的证据。为扩大第二步动作族，已冻结共享、图像、音频、视频、文字五种可执行分支，含 96 个 FIT 与 128 个新 TEST 前缀，预定对照所有五维固定混合及双事件反馈混合。其运行中间状态不计为结论。[五种动作的冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/936f574c033e127b3156b6fa8de7aed620f77560/research/ndu-portfolio-control/20261209/five-action-control)

## 34. 五种模态更新的连续组合、预算边际价值与留出视听编辑

### 34.1 真实动作空间与原始交付

把原先“共享更新后，文字或音频二选一”扩展为共享、图像、音频、视频、文字五种可执行更新。第一步依然为共享，第三步停止并正常交付全部媒体。每个独立前缀实际执行五种干预，共用该前缀的随机创新。96 个新 FIT 前缀、128 个新 TEST 前缀，实得 1,120 条完整路径、2,240 个实际 core 转移、4,480 件媒体，36,969 个原载荷共 1,025,832,217 字节。四种模态更新的整条路径实付 130，重复共享实付 145。每条预算 190，另要求 FIT 期望支出不超过 134。

终端核按完整离散文字、PCM 及 RGB 像素计算。独立程序重新读取所有原载荷，从原 core 张量和媒体重建 224 份相同前缀干预。利用整数平方距离、50 位十进制指数及最近舍入核，独立重算 FIT 的 115,921 个、TEST 的 205,761 个不同对称矩阵元素。显示值相对生产程序的最大差均为 $6.67\times10^{-16}$。整个连续控制族的模型近似误差上界，FIT 中 $R,W,J$ 分别为 $3.37,1.16,4.53$ 乘 $10^{-15}$，TEST 分别为 $3.31,1.10,4.40$ 乘 $10^{-15}$。核验 SHA-256 为 `634905279309810e2b994d178f8e4b11323ffafeabd86c9e235e593c40b0e610`。

在事件 $b$ 后的组合 $w_{ba}$ 属于五维概率单纯形。给定这个估出的前向模型，每个模态的实际投入没有直接的现代投资组合协方差公式。分布风险取整体交付的平方 MMD，递归效用考虑同一路径的未来状态和交付。风险为五动作核矩的凸二次函数；递归逆效用以两支终端条件均值为输入。风险与逆效用的梯度、整个连续区域的曲率下界、成本截断单纯形的线性最小值、候选概率的 48 位量化均在原件上核验。严格正定性通过有理数消元检验。在预算下共有 120 个反馈及 8 个固定候选极点，包含相交面的全部极点。

### 34.2 两个目标给出不同最优配置

| 冻结 FIT 策略后评 128 个 TEST 前缀 | 反馈 | 最强 FIT 固定 |
|---|---:|---:|
| 优化 $J=W+R$ 后的联合风险 $R$ | 0.65255625 | 0.65439490 |
| 同一策略的递归 NDU | 1.90427948 | 1.90763993 |
| 同一策略的平均成本 | 132.46074 | 130.00000 |
| 同一策略的合并损失 $J$ | 1.17768925 | 1.17860284 |
| 改为最大化 $U$，FIT 风险上限 0.65，TEST 联合风险 | 0.66198679 | 0.66163685 |
| 此时 TEST 递归 NDU | 1.91730929 | 1.91657849 |
| 此时 TEST 平均成本 | 133.45833 | 134.00000 |

主比较的 FIT 最优反馈在事件 0 时全做文字更新，在事件 1 时约 46.66% 做共享更新、53.34% 做视频更新；固定解约 23.60% 图像、3.13% 视频、73.26% 文字。每个动作仍交付所有四种媒体。数值经验模型的全局逆向损失间隙上界，反馈 $1.78\times10^{-18}$、固定 $1.22\times10^{-10}$；若对齐真实核，要另外加入至多两倍上述模型近似误差。冻结策略在 TEST 中固定减反馈 $J=+0.0009135913$。在理想独立前缀假设下，整个连续族的 $J$ 同时 95% 误差半宽约 0.98733；该点估计尚未证明稳定增益。

单独最大化递归 NDU 时，FIT 风险上限 0.60、0.625 均不可行，0.65、0.675、0.70 均允许全局效用最优点。以单纯形及成本边的完全枚举和逆效用凹性验证，三个可行上限下同一冻结 48 位反馈解距连续最优的逆效用差均不超过 $3.28\times10^{-18}$，固定解不超过 $5.84\times10^{-19}$，另计实际核近似界。两种策略在 TEST 的风险都高于 0.65，按 FIT 可行性推断部署可行会作出错误判断。上述 TEST 是新前缀上五种实际干预的条件加权估计；第 33.2 节另外给出了真正按策略抽样的部署对照。

### 34.3 可解释的整条预算曲线

取 $R\le0.70$。经验风险凸，遍历 25 个纯规则可得 FIT 及 TEST 在整个连续策略族上的风险最大值分别为 0.667171 和 0.686264。这个阈值在这两份经验模型中均非约束性。四种同价更新中，文字在每个事件位的条件逆效用最低，可以逐位消去其余三个同价动作。记 $v_b$ 为共享更新概率，$B$ 为 130 到 145 间的期望预算，$p_b$ 为事件频率。

FIT 中只有事件 0 的共享更新优于文字，$p_0=3/4$。完整预算区间的最优反馈解为 $v_0=\min(1,(B-130)/(15p_0)), v_1=0$。固定组合对 $v$ 的内层目标在零处导数为负且全程凹，故最优为 $v=(B-130)/15$。在 $B=134$，反馈解为 $(16/45,0)$，递归 NDU 为 1.88368509，增加一个预算单位的局部边际 NDU 为 0.00081784；固定解为 $(4/15,4/15)$，其 NDU 为 1.88100019。$B$ 超过 141.25 后增加预算无益。

若事先不知道真实事件频率，又要对任何频率都守住期望预算 134，充要条件是每个事件位均满足 $130+15v_b\le134$。于是稳健解为 $(4/15,0)$，FIT 实际平均支出 133，NDU 为 1.88286772，原名义解的最坏频率成本是 135.33333。TEST 重求自身最优时，两个事件位的共享更新均劣于文字，全预算范围改为一直用文字更新，花费 130，两族的最佳 NDU 同为 1.91787892。此处在 TEST 上重求是解释价值变化的事后诊断。

### 34.4 词序修复何时改善真实交付

在真实 Hepta 模型中增加可选的位置加权池化，默认路径维持旧权重、旧计算方式。在 GRID 的同一批 11 个视听样例逐录制留出，训练和检验分片、条件和随机创新配对。第一项检验只给中段，要求生成早段和晚段按指令重排的组合；因此同时考验顺序识别与预测未提供片段的内容。两臂在真实停止状态上拟合等容量残差头，实际经原分类和连续媒体解码器交付。

| 第一项检验，66 个留出条件 | 无位置 | 有位置 |
|---|---:|---:|
| 原序／反序有不同停止状态的配对数 | 0/66 | 66/66 |
| 注册文字双字段都正确 | 15/66 | 60/66 |
| 完整联合分布误差 | 0.736125 | 0.521752 |
| 纯物理模态分布误差（事后分解） | 0.495862 | 0.521947 |
| 三种物理模态的顺序全部正确 | 7/66 | 6/66 |

独立读审核过原 801 个载荷，解码 528 个交付文件，用数据 Gram 重新求解 22 个岭回归头，与原特征 Gram 的解比较，132 份输出的 4,944 维 logits 和 44 个联合风险均可复现，数值最大差 $4.44\times10^{-14}$。精简原件 643 成员，702,664 字节，SHA-256 为 `71e00880064fb8f50195ce8387724ea5be139985587ed4724ef1a6428bbb50f8`。

第二项让两个实际待处理片段都公开进入编码器的两个槽，观测各自的 Hepta 编码、真实转移及停止状态。可逆的像素记忆和有界量化的 PCM 记忆负责读出。从停止状态学习的二选一策略只能决定先后顺序。与公开语法固定策略相比，两种学习门均使用更少的信息；另报告无需神经计算的固定语法路径的实际成本。

| 第二项，66 个留出条件 | 四种媒体逐字节全部正确 | 相同成本下的调和 NDU |
|---|---:|---:|
| 最佳固定顺序 | 33 | 1.42896399 |
| 输入均值池化的学习门 | 33 | 1.42896399 |
| 保留顺序的学习门 | 50 | 1.67249665 |
| 读取公开指令语法的固定组合器 | 66 | 1.99200000 |

固定语法省去两次核心计算，按实际操作计价得到 1.994。所有像素按期望字节重建，PCM 的实际量化误差不超过 $1.526\times10^{-5}$。264 次策略执行交付 1,056 件媒体。独立程序核过 1,252 个原载荷、22 个公共源槽、264 个融合状态、737 个阈值候选和全部交付。完整 1,261 成员归档为 925,478 字节，SHA-256 为 `9af4841edda1da3a98bc19230b229de3d7d0f5f3fd352c54264729521c847930`。受控条件编辑可执行，最强公开语法策略比学习门多正确 16 次。此实验将片段作为公开输入，并未检验生成未见内容的保真度。

### 34.5 云原件和正式独立读审

Kaggle 原作业 150633869/v1 的 33 项、237,297,158 字节已按同一提供方身份完成原文件 SHA 核对，正常账户收集得到 20,564 字节回执。原作业声明 300 对共 600 路径、1,308 次核心转移和 2,400 件媒体。完整原件的结构和机制独立读审分开记账。另两项正式 Kaggle 提交曾返回 499、远端作用未知，保留原回执。

ROG 六次实际学习更新的独立算术读审已全部通过，包括 6 个完整梯度、6 次裁剪和 Adam、48 个头梯度、4 次恢复、32 路径、96 转移、128 件媒体。内层真实数值回执 15,178 字节，SHA-256 为 `bbae10b85ee051f007830160e09f1c22d5bfe002931837845fcddd96fe75af14`。外层运输回执为 `f6e08a6254791c777e9990fab4d21836249384093bc34f752c4129136cf11e9c`。正式 004 首个 15 次更新训练块也完成独立原梯度审查，内层回执 `ebccd5eb5e5dfe73df40aaeaaaa2ca10a0e128ea7f9d6b4ae0fee5747c419183`。正式 136 块持续执行和逐依赖读审，第一版正式读者一度对 ROG 前驱使用旧 Kaggle 的路径后缀，发现后改用真实完整父档路径与终态张量相等的门。这些阶段性读审与最后 36 个端点的预登记效应统计有不同的分母。

实际全三步动作树另行冻结。每个种子覆盖 0～3 步全部 156 个事前动作字，包括立即停止。两个独立样本各 16 个种子，预定 4,992 条完整路径、13,760 次实际核心转移、19,968 件媒体。在该实验得出结果前，不把部分枚举当作一般全历史最优证书。


## 35. 同时控制三步生成、停止与联合交付

### 35.1 被求解的原问题

固定真实检查点、公共输入 mask 15 / config 000 和可支配的 190 个额度。文字、声音、图像与视频进入原编码器。每一步可令共享单元或四个模态之一推进，也可以停止。控制器只读公共输入标识、截至当前的动作与原 Hepta 核发出的事件位。停止后交付四个物理文件。目标和评估器只在训练、离线规划与交付后评价时可见。共同动作历史的每个原核心张量、事件位和状态摘要都在各反事实分支之间逐一比对。

记交付为 Y，外部目标为 y，支出为 c。使用报告既有的三个带宽的联合核 k。主效用的额度价格为 1/4。停止处取条件逆效用的均值

$$
 W_{\rm stop}(h)=\mathbb E\left[\left(1+k(Y,y)+\frac{190-c}{760}\right)^{-1}\middle|h,\mathrm{STOP}\right].
$$

继续一次的倒数变换为 $g(z)=z/(1+z/16)$。对可执行控制表 $\pi$，某历史的逆效用为停止项与各继续动作 $g(\mathbb E[W_{\rm next}\mid h,a])$ 按 $\pi(a\mid h)$ 的加权和。根效用 $U=1/W(\varnothing)$。另施加 $R=\operatorname{MMD}_k^2(\mathcal L(Y),\delta_y)\le\rho$，并对每条路径扣除实际费用。这给出 Merton 类比中控制、状态、预算和终端效用的具体对应。外部联合风险约束使同一输出法则下的不同路径相互作用，求解时必须保留交付分布的核均值。

### 35.2 已执行的完整机会树

FIT 和 TEST 各有 16 个独立种子，每个种子从立即停止开始枚举长度至三的全部 156 个事前动作字。完成 4,992 条原生执行、13,760 次原核心转移与 19,968 件实际媒体。32 个归档共有 183,616 个原成员、展开 5,371,249,939 字节，逐成员回读。32 是独立种子数，4,992 是包含同一种子内配对反事实的路径数。两折均覆盖 111 个可行动历史的全部 555 个继续动作单元。FIT 实现 902 个结构历史，其中深度 0、1、2、3 分别为 1、10、100、791。计划、完整源及结果见研究分支。[全树实现与原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e32ecad09121e50f9c248dc8d8b8ab6c4293e09e/research/ndu-portfolio-control/20261209/full-action-tree)

| 同一模型，主价格 1/4 | FIT | 冻结 FIT 策略在 TEST | TEST 自身重新优化 |
|---|---:|---:|---:|
| 宽松上限 0.70，动态 U | 1.80569789 | 1.77408633 | 1.83079938 |
| 宽松上限，动态 R | 0.65993320 | 0.64100825 | 0.68319520 |
| 收紧上限 0.65，动态 U | 1.80039394 | 1.76878133 | 1.80247099 |
| 收紧上限，动态 R | 0.64999999900018 | 0.63273731 | 0.64999999900000 |

在 0.70、0.75 与 1.00 上限，全历史原递归的无约束最优表可行，闭合其经验全局最优值。上限收紧至 0.65 时，FIT 的五个纯表支持列被转换为每一历史上的 48-bit 行为概率。独立复核重新求整个行为表的原递归效用。FIT 的风险严格位于 [0.6499999990001770, 0.6499999990001903]，逆效用最多 0.5554339955784539。全局逆值下界 0.5554336630215585，两端相距至多 $3.326\times10^{-7}$。TEST 自身重新求解也有独立证书，下界 0.5547846064812311，上界 0.5547939506334084，间隙至多 $9.345\times10^{-6}$。两折上限 0.50 与 0.60 均被全体因果随机控制表的风险下界排除，FIT 下界大于 0.61440189，TEST 下界大于 0.60021926。

证书的第一层为每个动作在实际可达延续逆效用区间上的弦下界，加上随机占用量的联合核二次型。再将核均值的一阶分离方向固定，在每个历史保留“期望核方向分量、逆效用”的二维下凸包。机会子节点按观察概率求和，再逐顶点施加递增凹函数 g。从候选包络中保留生成下凸边界的顶点即可对真实递归价格作下界。原因是 g 对凸组合的值至少等于那些点的 g 值的凸组合，线性定价的最小值由边界取得。用向外区间封闭核、价格与顶点运算，并在一维价格变量的所有有效折点上求最大下界。固定同一 FIT 核方向，依次得到约 $1.90914\times10^{-6}$、$1.72797\times10^{-6}$、$3.32557\times10^{-7}$ 的逆值间隙。证据包保留全部中间方向、策略权重、外向区间、两折原定价，以及同一策略在 TEST 出现的历史。[完整独立证书](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e32ecad09121e50f9c248dc8d8b8ab6c4293e09e/research/ndu-portfolio-control/20261209/full-action-tree/FULL_TREE_EMPIRICAL_CERTIFICATE_BUNDLE_V1.tar.xz)

同一上限下，在 156 个固定日程之间任意根随机化也可行。对全体该类策略得到 FIT 逆效用下界 0.5563700756723017，TEST 自身模型下界 0.5560688980876944。实用动态表在各自折内至少分别改善逆值 0.00093608 与 0.00127494。静态根混合具有同一线性输出均值；嵌套凹性给出其逆效用对各纯日程逆效用加权均值的下界。该论证覆盖全部根混合。只用 FIT 选择的一个可行静态混合冻结到 TEST，风险至多 0.64364560，效用至少 1.79034554，高于同一 TEST 上冻结动态表的 1.76878133。冻结 FIT 动态表在两个上限出现的训练未见终端历史质量分别为 0.14170220 与 0.1875；所有未见历史均在第三步，那里依法只能停止。

### 35.3 原生推理与留出效果

宽松上限的两张表均编译成 1,111 行整数 ABI。16 个原 TEST 种子的 32 次实跑，逐件交付、事件位、扣费和递归值均与机会树选中路径一致。另用 64 个新种子配对执行两表，共 128 条新路径。两表每条花 140 额度。反馈 U 1.82196589、R 0.67190883，固定 U 1.83001000、R 0.68061317。合并回放与新样本共 160 条、640 件媒体、6,082 个原文件、180,890,352 字节。

绑定上限 0.65 的混合反馈表也实际部署。对照为全部 156 个固定字中在 FIT 可行且效用最高的 image/image/text。另取 128 个新配对种子，共 256 条路径、1,024 件媒体、9,730 个原文件、289,305,362 字节。反馈的递归 U 代入估计为 1.76067089，固定为 1.74780946。二阶无偏联合风险估计分别为 0.61387196 与 0.61142011。反馈平均花 140.234375，固定花 140。在该新样本中，效用和风险同时上升。有限独立种子、非线性递归值中的条件频率和目标约束的抽样误差都需要单独报告。这批新的固定字对照与上节的静态混合是不同策略。[256 条原生推理结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e32ecad09121e50f9c248dc8d8b8ab6c4293e09e/research/ndu-portfolio-control/20261209/full-action-tree/NATIVE-256.json)

### 35.4 训练链的偏导与 Kaggle 独立执行

同一原资格的两个槽、六次原训练更新，共 24 条产生梯度的真实路径。第一份读者从原观测和保存的张量重建编码器、插槽、解码器与跨步反传，只对原核心做局部 VJP。第二份读者将局部核心也换成独立数学公式，包括普通事件门与高精度吸收布朗运动首次穿越的条件分布和存活电压输运。后者导入原网络代码 0 次，调用自动微分 0 次。48 个终端类别 logit 导数和原估计器的有限系数取自前一层已验证的独立审查。72 次核心转移、2,304 个事件坐标、六次各 55 个参数块，合计 3,539,808 个标量梯度全部落入事先冻结的容差。最大绝对偏差 $7.96\times10^{-13}$，最大前向误差 $3.56\times10^{-15}$。这项结果验证实际使用的估计器与参数更新中的数学链条。训练数据的代表性、泛化及全网络非凸最优性继续各自检验。[独立导数公式和全部 330 项结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e32ecad09121e50f9c248dc8d8b8ab6c4293e09e/research/ndu-portfolio-control/20261209/full-network-derivatives)

原 Kaggle 历史策略执行 150633869/v1 的全部输出和日志已取回。独立核验 300 对、600 条真实路径、1,308 次核心转移、1,908 个含 STOP 的动作、2,400 件物理媒体和 333,300 行策略表。立即 STOP 花 65，两个固定三步日程花 155，事件反馈的 60 个实例中有 11 个提前停止，平均花 145.83333。该作业的记录给出科学执行含准入 1,334.7455 秒、含原归档 1,380.5690 秒。两个另外的 Kaggle 正式学习提交仍属供应方效果未知。在权限允许的本人笔记本列表正常读取 50 条、无后续页后，仍未精确命中两个原 slug，查询状态没有定义成功或失败。独立正式学习有另一个已固定的运行环境和种子，其 136 节点人口正在接受原执行与独立审查；当前只以全部结束后冻结的统计判断训练效果。[Kaggle 原始科学清点与复算](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e32ecad09121e50f9c248dc8d8b8ab6c4293e09e/research/ndu-portfolio-control/20261209/kaggle-history-600)


## 36. 生成器参数和动态组合可以一起求解，收益要在冻结的输入分布上检验

### 36.1 联合改变真实生成器与完整策略

在原 Hepta 检查点的文字仿射输出层，同时将权重和偏置乘以同一个可训练增益 $s\in[0.5,2]$。这实际改变 5,200 个张量位置，参数自由度为一。策略仍可在三步中按完整动作／事件历史选择停止、共享计算或四种模态动作。每一个真实停止状态都包含两组长度分别为 63 和 17 的类别 logits。给定该状态的两个类别分布，完整的 1,071 种文字输出可以解析积分。数据来自 32 个真实机会树的 4,992 个原解码包，图像、音频和视频保持原实测数值。

令 $p,q$ 分别是两个类别坐标匹配目标的概率。三个可能的不匹配数为 0、1、2，各自权重为 $pq,\ p(1-q)+(1-p)q,\ (1-p)(1-q)$。终端逆效用须先对三个逆值取期望。计算联合风险时，两次独立交付即使来自同一经验物理状态，也要独立抽取文字。单个核带宽 $r$ 的两次期望为

$$
e^{-r d_{\rm physical}}\prod_{j=1}^{2}
\left[e^{-r}+(1-e^{-r})\langle p_j,p_j'\rangle\right].
$$

在任意给定增益区间，用原始 logits 差的指数和对目标概率作向外包围。终端逆值对每个目标匹配概率均单调下降，递增的 Bellman 算子把区间下界推回根节点。对实际可行策略直接计算对偶方向、根效用和联合交付分布。宽松风险上限 0.75 时，整个增益区间与全部因果策略共用一个联合证书。增益 2 达到根逆值 0.53509395158382，模型内全局间隙低于 $1.83\times10^{-13}$。第二个 65 位十进制读者逐个重建了全部 4,992 个类别头、目标匹配和条件期望，并独立检查了 FIT 和 TEST 的完整 Bellman 树及所选路径。

| 同一公共条件下的原始四模态生成器 | FIT NDU | FIT 联合风险 | 冻结 TEST NDU | 冻结 TEST 联合风险 |
|---|---:|---:|---:|---:|
| 原文字头，增益 1 | 1.804756 | 0.657473 | 1.806706 | 0.658640 |
| 同时优化文字头与策略，增益 2 | 1.868831 | 0.723320 | 1.869510 | 0.723540 |

两表在这两折的所有实达路径均选择三次文字动作，每条花 140 个额度。实际上线时，把训练出的两块参数保存并重新读回。另用 128 对新种子产生 256 条路径、1,024 件媒体。每对核心状态和物理三通道均相同，18 对的实际文字交付改变。训练后 NDU 点估计提高 0.07531，无偏联合风险提高 0.07863。按种子成对重采样，两者的描述性 95% 区间分别为 [0.04681, 0.10662]、[0.05186, 0.10027]。该结果给出了这项改善的机制，也给出了相应的风险代价。[联合训练、逐项求解与可加载参数](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e556e142ea9a9453e272fde7def0ca68a10e088f/research/ndu-portfolio-control/20261209/joint-head-control)

### 36.2 约束收紧与部署失约

同一联合参数族中，上限 0.65 的可执行候选取 $s=1.2734375$，FIT 风险在 [0.6499999899978871, 0.6499999900021968]，NDU 约 1.806841。上限 0.70 的候选取 $s=2$，FIT 风险在 [0.6999999899975492, 0.6999999900025037]，NDU 约 1.858536。对两个上限，原始支持方向加曲率分割分别给出逆值间隙 0.00854 和 0.00188；换用分区域的支持方向并对指数族方差向外界定后，间隙分别降至 0.000304 和 0.000273 以内。连续范围包含所有 $s$，策略范围包含所有模态动作、完整事件历史、随机化和内生停止；该证书的人口仍限于固定经验物理机会树和一维生成器参数。

把这些 FIT 参数及策略固定后，两项在独立 16 种子机会树上都超过了自己的风险限额。0.65 表的 TEST 风险落在 [0.651148444132, 0.651148444137]，NDU 为 1.807466。0.70 表的 TEST 风险落在 [0.700575636184, 0.700575636190]，NDU 为 1.858586。两次超额远大于数值包围宽度。若实际服务约束的是目标环境的风险，训练时只把经验风险推到上限邻域，会消耗几乎全部抽样余量。

### 36.3 强静态组合的预先冻结盲测

第 35 节的候选静态组合由四条固定动作字混合而成。把同一动作前缀下所有不同事件位的 48-bit 权重逐行核成相同，封存全部 1,111 行后，再抽取 512 个新的成对种子。两表真实交付 1,024 条路径、4,096 件媒体，共 38,914 个原文件、1,156,627,840 字节。

| 冻结策略 | 递归 NDU 代入估计 | 无偏联合 MMD² | 每条平均支出 |
|---|---:|---:|---:|
| 全历史反馈 | 1.781349 | 0.631773 | 140.4102 |
| 四日程静态混合 | 1.792539 | 0.641804 | 140.0000 |

在这 512 个经验种子上，递归 NDU 差（动态减静态）严格位于 [−0.013460, −0.008670]。把结论推广到未知总体时，独立配对是抽样假设，同一对内允许任意相关。沿每条路径对真实嵌套函数使用 Jensen 下界，并用只在 FIT 选定的可预测切线给上界，形成八个事先选定的单侧均值检验。所得总体 NDU 差的同时 95% 区间为 [−0.035773, 0.011627]。同一输入、生成器和冻结表的总体效用排序仍有不确定性。

对联合风险另做事后有限样本复核。全部 130,816 个不同种子对恰好分入 511 个完美匹配，各匹配内对独立配对计算财富，匹配之间对 e 值取平均。六个单侧检验给三项风险一个单独的同时 95% 置信族。动态风险为 [0.604023, 0.669339]，静态风险为 [0.614033, 0.679077]，差值为 [−0.067083, 0.047407]。两项点估计均低于 0.65，两项总体上界均超过 0.65。独立整数乘积复核验证所有六个端点。NDU 与风险分别使用各自的 95% 置信族。[预定路径证明与完整风险复算](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e556e142ea9a9453e272fde7def0ca68a10e088f/research/ndu-portfolio-control/20261209/full-action-tree)

### 36.4 对全部公共输入测一次迁移

将单输入最优增益与同一历史策略冻结，测试原有限任务的 15 种输入可见性掩码、960 种投影、560 种不同公共张量。每个公共条件用四个独立环境种子，原与训练后模型配对。共 2,240 对新种子、4,480 次真实生成、17,920 件媒体，逐组原档含 171,360 个成员、展开 5,121,751,283 字节。每一公共输入使用由完整公共张量确定的条件目标分布，真实配置未进入策略。输入权重来自原登记任务先验。

排除选定增益的单个公共条件后，剩余 559 个条件覆盖 99.6333% 概率质量。按先验加权，实际文字采样的条件联合风险提高 0.163324，解析积分全部文字后的条件联合风险提高 0.141605，目标文字负对数似然提高 0.867756。各条件递归 NDU 代入估计的加权均值提高 0.022557，解析积分后的对应均值提高 0.027892。在先按原输入先验合并逆效用、再取倒数的全局口径下，解析文字的 NDU 增量为 0.021510，实际采样文字的增量为 0.016292。在全部 15 个掩码的各自估计中，解析联合风险均恶化。每组只有四个新环境种子，条件 NDU 的非线性代入误差需要另计。559 组风险差的逐项分布无关 Hoeffding 半宽为 0.61166。基于单输入的选择不能据此宣布通用模型获得了更好的输出分布。

### 36.5 已完成的训练诊断与可交付的实现边界

独立正式训练的 32 个端点各完成 30 次更新。32 份最终权重合计 911,714,976 字节，全部按原件计算摘要。64 个训练分段的独立数学复核通过，覆盖 960 步、52,800 个已命名参数块的梯度、裁剪和 Adam 推进。四训练臂各 240 步全部触发裁剪，阈值为 5。全部步的裁剪前范数中位数 4,895.6015，范围 174.3354 到 67,113.6766。六次资格更新时单独验证了全张量公式；正式 960 步的验证范围按原读者记录。梯度范数的差异不能单独识别方差降低或留出收益。

三个 Kaggle 正式学习原身份 000、002、064 均取得了来自正常账户通道的 HTTP 499，供应方未返回 kernel ID 或版本，远端执行效果仍未知。此前独立 Kaggle 资格和 600 路径历史执行均有回收的原作业，不与未知提交合并。完整 136 节点的独立学习运行继续等待 72 个预定评价分段、重算 48 项对照和 720 个逐掩码量，随后按原登记口径报告。


## 37. 偏好标定、跨输入训练与冻结部署

### 37.1 同一模型上，最优推理长度取决于一步的外部价值

在同一组 16 个 FIT 场景上，保持终端交付、服务费、预算 190 和风险上限 0.75，改变继续一次的流效用 b。对所有三步可观察历史和文字头连续增益 [0.5,2] 联合重求最优。逆值递推使用 g_b(z)=z/(1+bz)。四次最优增益都为 2，另外 16 个 TEST 场景中实际达到的动作字都与各自 FIT 一致。

| b | FIT 和 TEST 的实际生成动作 | 服务额度 | FIT 联合风险 | FIT 最优效用 |
|---:|---|---:|---:|---:|
| 0 | 立即交付四种媒体 | 65 | 0.701860 | 1.745764 |
| 1/64 | 文字推进一次，再交付 | 90 | 0.710279 | 1.747186 |
| 1/32 | 文字推进三次，再交付 | 140 | 0.723320 | 1.775081 |
| 1/16 | 文字推进三次，再交付 | 140 | 0.723320 | 1.868831 |

各行采用不同的偏好，表中跨行的效用值具有各自的计价含义。四个最优逆值证书的最大间隙为 2.027×10⁻¹³。b=0 时强制继续，并允许所有增益、五种首动作和全部后续控制重新求优，效用至少损失 0.01420291753279934。b=1/16 时强制立即交付，效用至少损失 0.12306637768931282。两种最优首动作严格不相容。若部署者尚未确定采用哪种偏好，任何共同策略在这两个端点上都至少承受 0.0041780377 的最坏逆值遗憾。增益 2、概率 0.9471412594 走两步文字、其余立即停止的策略给出上界 0.0112752656，风险至多 0.718200034。对只按最终交付付费的任务，零流效用可直接实施；对中途确有交付的任务，可从它的外部价值标定增量。[已运行的定价干预与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/321fe720027697eb838206eb09f8ebcb86665588/research/ndu-portfolio-control/20261209/PREFERENCE.zh-CN.md)

### 37.2 从仓库完整复算与浮点区间修复

已从研究分支取回两份原始 logits、全部 32 个种子观测和完整工作表。在另一套 Python 3.12.16 / NumPy 2.3.5 中，单一入口核对 17 个归档的 SHA-256、成员数、展开字节和各观测指纹，再重建 4,992 条真实停止路径、整张 902 项 FIT 历史表及八组 FIT/TEST 剖面。最优增益、风险区间、逆值区间、成本、终点和政策复现一致。独立 70 位审查发现，原代码从 W 计算 1/W 的展示端点时采用最近舍入。原二进制数的精确有理比较显示，八组中七组至少有一个端点向内偏了一个浮点单位。实现现对两个倒数端点分别向外舍入，保留原文件，并精确复核全部修正。原 W、R 和最优性判定沿用原证据。[复算命令](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/337a13d2c599b3ab257b036bac796e213c7c2b25/research/ndu-portfolio-control/20261209/REPRODUCE.zh-CN.md) · [八组修正收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/337a13d2c599b3ab257b036bac796e213c7c2b25/research/ndu-portfolio-control/20261209/joint-head-control/OUTWARD-UTILITY.json)

### 37.3 紧风险上限下的全域控制证书

在固定输入、16 个 FIT 机会场景、连续文字头 [0.5,2] 和全部可观察历史的随机化控制类上，分别用 309 和 132 个增益盒的多支撑下界封闭最优值。0.65 的新可行表由两条历史策略的实现流重构为逐历史 48-bit 行为表。其增益为 1.2710000000000001，风险上界 0.6499999880021686，逆值上界 0.5534518725638948。与旧表相比，风险和逆值都下降。0.70 保留原五列行为表。独立 Fraction 程序检查了每张表的 1,111 个历史、两折全部终端质量及量化误差。

| 风险上限 | FIT 全部策略和增益的最优效用区间 | 逆值间隙至多 | 冻结新 FIT 表后的 TEST 风险 |
|---:|---|---:|---:|
| 0.65 | [1.8068418404069129, 1.806911697992887] | 0.000021398 | [0.6511484283148564, 0.6511484283191759] |
| 0.70 | [1.8585356835068894, 1.858551310575151] | 0.000004525 | [0.7005756361846208, 0.7005756361895908] |

新策略参数在读取 TEST 前确定。两项经验风险约束都在各自的独立 TEST 上被超过。增加训练内求解精度已经缩小数值不确定性，未解决风险约束的总体转移。[多支撑、冻结 TEST 及有理实现流全包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/337a13d2c599b3ab257b036bac796e213c7c2b25/research/ndu-portfolio-control/20261209/joint-head-control/MULTI_SUPPORT_NEW_FIT_FROZEN_TEST_AND_EXACT_FLOW_COMPLETE.tar.xz)

### 37.4 从真实编码初态学习跨输入的组合

固定原 64 项合成配置、560 个公开张量及 15 种模态掩码。每个张量可选三条生成程序与三档文字头，形成九个方案。程序依次为立即交付、原历史表、共享→音频→视频。终端每次均交付四种媒体。原完整历史表的所有可达非终端历史都选文字，共三步。每个公开条件用四个配对种子获得九个选择的终端逆效用和外部联合风险，复用 2,240 条原真实路径，新增 4,480 条真实路径。三个物理通道取实测数值，完整 1,071 种文字结果作解析积分。

五折按公开张量身份分层。每折用三折训练，另一折选择风险和额度的价格，再在剩下一折冻结部署。输入特征为原生 encoder 的 32 维 context 和 4 个模态位。参照固定程序的平均风险和服务费作为 DEV 两条约束。全部 560 个张量各有且仅有一次留出。用独立的增广最小二乘重算五折训练、DEV 可行选择和 2,240 个部署决定，系数最大差 1.58×10⁻¹⁵。

| 五折 TEST 中的控制 | 全局 NDU | 条件联合风险 | 平均额度 |
|---|---:|---:|---:|
| 原策略／最优输入无关对照 | 1.535296 | 0.705756 | 140.0000 |
| 只读模态掩码 | 1.535242 | 0.693499 | 130.5875 |
| 读 encoder 与掩码 | 1.538954 | 0.682670 | 131.4825 |

另用 1,120 个在四臂间配对的新环境种子，在原生 Hepta 上执行四套冻结方案，共 4,480 路径、17,920 件媒体。相同的编码规则在每次实际推理中重新计算，所有动作与冻结登记一致。相对原模型，encoder 规则的实际采样 NDU 差为 +0.0067832、采样联合风险差为 −0.0022713；解析积分文字后的 NDU 差为 +0.00366139、联合风险差为 −0.02406094；平均节省 8.5175 额度。这批每输入两种子的描述性结果，单独尚不能判定总体优势。六项同时 95% 分布无关界中，encoder 的逆值差区间为 [−0.059118,0.055223]，风险差为 [−0.478397,0.430275]。独立确认采用新种子、按先验分层和原终端调和递推的上下界，结果另列。此前物理收据有 166,600 个原文件、4,925,196,330 个展开字节和 1,049,173,594 个压缩字节。[可部署的选择入口及完整参数](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/337a13d2c599b3ab257b036bac796e213c7c2b25/research/ndu-portfolio-control/20261209/input-trained-control)

在原训练机会表上还可以问，若已知全部 5,040 项价格，这些程序最多能实现多少收益。把原先验与公开十进制评分作为精确有理数：一个逐输入确定性选择满足风险 0.7056831820≤0.7057561624、费用 139.5725≤140，U=1.5701532182。对所有 9⁵⁶⁰ 种组合的有效逆值下界为 0.6368785530，间隙至多 0.000001969。证明以同一对非负价格逐行对九个 W+ηR+νC 取最小值，再减两项上限价格。已从精确分数独立复算。这里的 R 是四种子条件风险估计，整表事后选优含有测试组评分。留出 encoder 在同表取得这一可行事后收益的约 10.49%。[事后最优值和原始约束证书](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/337a13d2c599b3ab257b036bac796e213c7c2b25/research/ndu-portfolio-control/20261209/input-trained-control/FINITE-MENU-ORACLE.json)

### 37.5 梯度裁剪与实际 Adam 位移

完整原训练 960 次的梯度范数均触发阈值 5。单个 Hepta、联合目标、文字解析积分的正式训练块上，读取 15 个连续更新的原始未裁剪和已裁剪张量，独立重建 Adam 的矩与权重。最大全权重偏差 5.56×10⁻¹⁷，矩偏差 1.39×10⁻¹⁷。第一步原梯度范数 3380.4892，被缩至 5，梯度范数比为 0.001479；实际 Adam 位移与固定同一原梯度序列的无裁剪反事实之比为 0.990077。15 步总位移比分别为 3.22344/3.21445=1.002795，方向余弦 0.964348。阈值显著改变了梯度，Adam 的自适应归一化使权重步长的变化与裁剪倍率不同。本反事实固定原梯度，新的训练轨迹和泛化效果须另行实测。[原 15 步张量复算与逐步结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/337a13d2c599b3ab257b036bac796e213c7c2b25/research/ndu-portfolio-control/20261209/rog-independent-learning/ADAM-004-SCALE-SENSITIVITY.json)

## 38. 四个原生输出头、未知配置和约束的同时可行性

### 38.1 同时学习四种输出的生成标定

从原 4,992 个神经终点恢复图像、音频、视频三组 decoder 均值、两个文字 logits、噪声、原生发射张量及发射前后的 RNG。按原顺序重取图像、音频和视频高斯噪声，再抽两个文字坐标。所有原端点的噪声路径、采样文字、RNG 终态和四种媒体逐字节匹配。三个物理头各取系数 1 或 7/8，文字头取 0.5、1 或 2，共 24 个真实生成头。物理头先执行 μ′=sμ，然后按原 σ=0.035 和原有噪声生成。文字头在抽样前缩放 logits。实际数值接口将系数作用在原层输出上；在实数代数中也可将系数并入对应仿射末层的权重和偏置。这里没有对改写权重后的二进制运算顺序作等价假设。

| 冻结 FIT 选择 | FIT U | FIT R | 独立 TEST U | 独立 TEST R |
|---|---:|---:|---:|---:|
| 原四头，增益全 1 | 1.804756 | 0.657473 | 1.806706 | 0.658640 |
| 只调文字头，增益 2 | 1.868831 | 0.723320 | 1.869510 | 0.723540 |
| 四头同时可调，选择 (图 1，音 7/8，视频 1，文 2) | 1.870590 | 0.718132 | 1.871285 | 0.718269 |

对每组参数都重求可停止的完整三步历史控制。宽上限 0.75 下，四头最优逆值间隙至多 1.84×10⁻¹³。独立读者使用 int64 物理差分、完整两文字头概率和逐事件递推，复算全部 24 组全历史最优、72 个 FIT 策略剖面和 3 个冻结 TEST 剖面，75 个剖面的数值与原区间中点最大偏差 2.24×10⁻¹⁴。图和视频系数保留 1，新增音频自由度改善了该输入的一项留出权衡。将最优参数施加到原 512 路径研究中预定的 8 个种子和 2 个控制来源，16 个实际停止状态均重新执行真正的末端神经 decoder；原配置的 14 个参数张量完整装载，四头新政策的 64 件实物交付与固定噪声的原生重放逐件一致。此处数据复用依赖终端变换不反馈到 Hepta 前缀状态。对会把新生成 token 或媒体回送给动力学的模型，改变头参数后须重新运行受影响的前缀。[独立全量重算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3cc0b8c66a8053947c15aa1a979e7183573215f/research/ndu-portfolio-control/20261209/four-native-heads/independent_result.json)

### 38.2 未见潜在配置的留出比未见公开张量更严格

64 个源配置和 560 个公开张量构成一个连通的关联图。两个潜在配置能产生同一公开张量时，若要保留这个张量且完全隔离潜在配置，它们就必须在同一折。由 63 条可验证的生成树边可知，全部保留且同时切出两个非空互不重合配置折，在现有数据上不可行。第二项研究事前固定 4 组各 16 个配置。每一轮分别以 32、16、16 个配置作 FIT、DEV、TEST。每个公开张量的整个条件配置支持集都必须属于对应角色。原登记人口中可在这一协议下评价 410 个公开条件，先验质量 2617/6000=43.6167%。其余 3383/6000 质量不计入该结论。

两个方案读取同样的 32 维原编码与 4 位掩码，以线性岭回归或高斯核岭回归预测九个选择的输出风险与逆值。所有核中心、带宽、标准化、回归和价格都仅由指定 FIT/DEV 选择。随后用每条件两条全新配对流运行三个冻结方案，实际生成 2,460 条路径、9,840 件媒体。独立程序逐个打开 410 份原物理归档，重算条件外部目标、2 抽样 U 统计、解析文字风险、全历史逆值和额度。

| 严格留出，按可观察人口先验重新归一 | 解析文字 NDU | 解析联合风险 | 平均额度 |
|---|---:|---:|---:|
| 原固定模型 | 1.632279 | 0.776932 | 140.0000 |
| 线性 encoder 规则 | 1.638530 | 0.777249 | 140.4471 |
| 高斯核 encoder 规则 | 1.639971 | 0.777814 | 141.2008 |

两个规则的留出 NDU 点值均提高，联合风险与成本也同时提高。预算在给定公开配置后确定，超出 140 的平均费用可以直接核定。对于随机的联合风险，线性和高斯方案相对基准的有限样本同时区间均包含零。已保全每个条件的物理档案、全部 94,013 个原载荷、2,814,469,594 个展开字节和两份独立核算。在原 560 条件上观察到的正面权衡不足以外推到未见真实配置，更不足以外推到自然语音、图像与视频。[严格拆分、原样本与复算](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/88cc34b1642dff06822193a6a80486ab5f1629ad/research/ndu-portfolio-control/20261209/latent-holdout)

### 38.3 两个已知经验律同时达到风险上限

对同一输入另定义一个根组合。图像和视频增益固定 1，音频增益为 1 或 7/8，文字增益为 0.5、1 或 2。每个头可选择立即交付或文字推进三次，共 12 个完整生成器。先抽取且公开生成器身份，再运行该程序。两个场景上的逆值因此各自对同一根概率线性。风险使用同一生成器与不同生成器之间的真实输出交叉核二次型。优化目标为两场景较差的逆值，两个风险上限均须满足。

| 两场景共同上限 | 共同组合的 FIT／原 TEST 风险 | FIT／原 TEST 效用 | 12 列共同组合的全局逆值间隙 |
|---:|---:|---:|---:|
| 0.65 | 0.649761353／0.6499999998 | 1.813549／1.814424 | ≤1.166×10⁻¹⁰ |
| 0.70 | 0.699798499／0.6999999998 | 1.863513／1.864267 | ≤5.500×10⁻¹¹ |

两个组合的非零列都做三步文字推进，收益来自根选择不同的生成头。与第 37.3 节的冻结 TEST 区分开，这一求解已经读取两个已知律，把原 TEST 明确转为开发场景。它回答两个已知场景的共同可行性，对第三个新场景没有给出保证。

### 38.4 本版本的正式学习状态

原正式第 111 个分块使用 Hepta-29、联合目标、文字 Rao–Blackwell 估计器和第二个训练种子，在 TEST block 1 的真实前向触发首达概率数值域错误。已保存失败状态及 5,082 成员归档，压缩 101,369,298 字节。原 block 1 的前 51 个完整案例已写出；同一端点此前已完成另一个 60 案例块。其余实验与独立复算继续。完整正式统计、原失败和可能恢复的归属按各自原件另行更新。本版不从部分成功值推断整次学习效果。

针对 560 条件的冻结 encoder 策略，已另登记 3,186 个按先验分配的独立新簇，各簇两次环境抽样、两种策略。既有 317 个条件的两个动作完全相同，剩余 243 个条件覆盖 0.42975 的原先验。新确认固定原结果、样本数、四个尾端与五种价格的同时置信族。以核风险的独立两样本量和真实总体 NDU 的切线/弦界作判断，完整生成与逐点外向区间读审均在进行。[确认协议与程序](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/88cc34b1642dff06822193a6a80486ab5f1629ad/research/ndu-portfolio-control/20261209/confirmatory-560)

## 39. 首达概率、未知场景与可执行预算

### 39.1 第 111 块的原失败与修复

原 136 块的首次执行留下 118 个通过科学执行、归档和独立数学复算的块，包括 64 个训练块和 54 个 TEST 块，后者覆盖 3,240 个案例。另有 3 块留下未获接受的终件，15 块未进入原科学计算。[原 136 槽逐项清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9dff66b4fca6bf2d93aa91894084faf25d4bda2/research/ndu-portfolio-control/20261209/formal/ORIGINAL-PHASE-136.json)

第 111 块第 52 个案例、第三条粒子的第三次共享转移，在同一父检查点与随机流下重现了故障。32 个坐标中只有第 27 个被原核拒绝。原核由两个正项求首次触达边界的概率 F，由接近 1 的正态分布函数减反射项求存活概率 S。两项分别小到在 1 附近可能被舍去，其和却足以改变 S 的最近双精度数。对原十六进制输入作有理外包得到 F∈[8.312370236103337,8.312370236103343]×10⁻¹⁷。原直接公式得到 S=1，正确舍入为 `0x1.fffffffffffffp-1`。

v5 在原直接公式得到 1、且原 F 落在 (2⁻⁵⁴,2⁻⁵³] 时，按 1−F 及 log1p(−F) 计算存活概率和对数质量，保留原高斯创新、布朗桥事件与复位。原生自动微分重放表明，其余 31 个坐标的 434 个前向元素、372 个一阶偏导，均与 v4 在这 31 个坐标子批次的结果逐位相等。对修复坐标，对数存活的误差严格小于 3.784×10⁻³¹，六个对数质量偏导的最大绝对误差小于 4.504×10⁻²⁹，六个电压输运偏导的最大绝对误差小于 1.353×10⁻¹⁶。[原异常、v5、原生梯度及严格误差](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9dff66b4fca6bf2d93aa91894084faf25d4bda2/research/ndu-portfolio-control/20261209/node111)

修复版第 111 块已从同一父点重跑全部 60 个案例、240 条路径，收集并验过 5,922 个成员、110,816,861 字节的归档。原先完成的 51 个案例及下一例已完成的两条路径和失败粒子的现有前缀逐项比对。1,445 份张量载荷、52 个 NPZ、206 条完整路径和 824 件媒体全部相符。

我在另一次七点对照中从固定资格源导入 Python 模块，没有禁止写入字节码，产生了四个缓存文件。它们导致第 119 块收集器和第 120 块生产器末尾的源码校验失败。两块均已产生 60 个案例，随后 15 个槽位在原先决检查处停止。我把四个缓存保全到隔离目录，核过原 151 个源文件及散列，后续重放禁用字节码写入。119、120 使用原科学输出恢复收集，第 121～135 块使用原指定的代码、检查点、案例及种子在独立目录运行。该操作错误发生在第 111 块故障之后。

### 39.2 未知场景比例的全区间证书

沿用第 38.3 节两个各含 16 个种子的经验律。整条轨迹先抽一个场景，控制器观察通常的事件，不观察场景身份。设第二个场景的比例为 t。前缀事件改变其后验概率。12 个程序仍以公开的 48 位根随机选择运行。

对冻结的程序，设某前缀的到达概率为 r，a=rW 是其未归一化逆值，u 为子节点 a 的和。终点 a 对 t 仿射。继续节点有
$$
a=\frac{ru}{r+u/16}.
$$
这是递增凹函数 g(z)=z/(1+z/16) 的透视变换，对非负 r、u 联合凹，零质量处取连续延拓。沿树回推，根逆值对 t 凹。生成分布的核均值对 t 仿射，平方 MMD 凸，因此两个端点均满足的风险上限在整个区间成立。凹逆值仍可能在内部达到最大值，须单独检验。

从 35 个原 Git 数据对象重算 384 个终点逆值，再用向外有理微分及逐节点切线独立复核。两张组合表在 t=0 的右导数分别约为 −0.000266103 与 −0.000217169，整个 [0,1] 的最差逆值均在原 FIT 端。全区间的最差 NDU 分别为 1.813548534 和 1.863512804。对全部共同使用 12 列的根组合，两项风险上限的全区间最优逆值间隙分别小于 1.166×10⁻¹⁰ 和 5.490×10⁻¹¹。结论涵盖这两个经验律的任意一次隐藏混合。[隐藏场景证明与可执行的根组合](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9dff66b4fca6bf2d93aa91894084faf25d4bda2/research/ndu-portfolio-control/20261209/two-known-laws)

### 39.3 逐输入限制预算的留出结果

在看过第 38.2 节原聚合后、计算本节结果前封存如下规则。对可严格留出的 410 个输入，使用原冻结的线性或高斯 encoder 选择，若其预定价格高于 140 则执行基准。对无法归于单个留出折的另外 150 个输入也执行基准。运行时只需公开标识与封存表，不读取私有配置、目标或未来样本。

线性规则实际改动 63 个输入，覆盖先验质量 119/2000；高斯规则改动 50 个，覆盖 287/6000。每个输入的成本均不超过 140。从 2,460 条已有真实配对路径按条件整组取值。两个部署规则在 150 个输入上精确等于基准，因而按条件计算的风险、根平均逆值及成本的差值可以覆盖全部 560 个输入。基准在 410 个条件的解析文字 NDU 为 1.632279，平均成本 140。

| 逐输入预算规则 | 410 条件解析文字 NDU 点值 | 560 条件平均成本 | 560 条件解析文字风险差 | 560 条件逆值代入差 |
|---|---:|---:|---:|---:|
| 线性 | 1.635741 | 139.55 | +0.002162 | −0.000565 |
| 高斯核 | 1.638388 | 139.71875 | +0.002614 | −0.000996 |

两规则均满足预算，留出风险点值上升。两次抽样的递归效用代入量有非线性偏差。本节借用既有样本，风险差的探索性同时范围亦跨零。独立执行前后已核对 820 个配置选择和两种默认回退。[登记、决策表与逐项结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9dff66b4fca6bf2d93aa91894084faf25d4bda2/research/ndu-portfolio-control/20261209/latent-holdout/cost-shield)

### 39.4 Merton 研究在全仓中的位置

固定的 7,362 个引用共有 7,111 个不同头提交。对名称涉及 Merton、输出组合、联合生成及多模态的 37 个引用，额外核查了头提交的 293 项变更记录，读取 12 份固定版本的主要研究说明。P6 用 1,024 个合成训练世界与 128 个留出世界检验动态购买信息。P7 的 192 次真实 Qwen3-0.6B 调用中，Direct 和 NDU 在 AG News 上均答对 5/16，NDU 成本较高。P10 用 16 个训练样本得到正定配对收益协方差，在其有限替代问题中选出 0 次 reason、4 次 verify、12 次 direct；只有 14/16 个留出选择有相同任务、相同动作的原观测。另一个预训练 encoder 对比在 64 个 AG News 样本上分别答对 55、54 个。这些实验提供动态计算和分类证据，各有独立的目标、数据和反事实支持范围。[37 个固定提交、源文件与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9dff66b4fca6bf2d93aa91894084faf25d4bda2/research/ndu-portfolio-control/20261209/audit/37-FOCUSED-BRANCHES.json)

### 39.5 隐藏场景的风险曲线与连续物理头

隐藏场景风险为 R(t)=(1−t)R(0)+tR(1)−t(1−t)Δ，Δ 是两个场景输出核均值之差的平方范数。两项风险上限的 Δ 约为 0.003416898 和 0.004129653，中点风险为 0.649026452 和 0.698866836。最差风险均在原 TEST 端，最差效用均在原 FIT 端。[场景间核与原始曲线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bbe0b4295a87391c16ee8764d83f3a995e2dafda/research/ndu-portfolio-control/20261209/two-known-laws)

在原定实值高斯发射、最近偶数量化及同一停止前缀下，通过实际变换函数和阈值穿越概率，可给出连续物理增益扰动对应的根逆值误差 A 和联合风险误差 min(2,4A)。三个物理头在 [7/8,1] 仅有两个端点，最近点距离最多 1/16，通用界为 A≤0.217602、风险误差≤0.870406。该界太宽，已有 24 点证书无法证明全连续物理头的高精度最优性。音频增益单项相差 0.001 时，A≤0.003006，风险误差≤0.012024。[推导和有理数误差界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bbe0b4295a87391c16ee8764d83f3a995e2dafda/research/ndu-portfolio-control/20261209/four-native-heads/continuous)

第 119、120 块已由已有的 60×4 路径分别恢复收集，每份归档均有 5,920 个成员，新增神经前向为零。完整正式学习统计、560 个条件的预登记确认，以及把冻结物理头接入输入条件化控制的干预，将以各自完整原件为准。

## 40. 560 输入总体的前瞻确认与物理头迁移

### 40.1 风险、递归 NDU 与效率同时改善

锁定原跨折 encoder 程序与固定三步文字程序，沿用同一 560 个公开输入和既定先验。317 个输入的程序和输出律相同，对逐输入风险和逆值差精确抵消。其余 243 个输入占先验 1719/4000。对每个改变的输入按先验分配从未用于前述选择或评估的独立簇，每簇取两个环境创新，在两臂共用。全部 3,186 个簇生成 12,744 条完整路径、50,976 件实际媒体，保留 457,815 个载荷、13,250,447,195 个展开字节。原先的 4,480 条部署路径只用于事前冻结中心及切点。

两个独立物理抽样之间的交叉核可无偏估计条件输出风险；两个文字类别对应的有限分布在每次实际物理发射上精确积分。对于逆 NDU，直接把两个样本代进多步非线性递归会产生偏差。每个实测程序有已知深度 D 及费用；用 G_D(z)=z/(1+Dz/16) 给每次终端逆值 z 作下侧见证，并用事前冻结的切线作上侧见证。两臂交叉配对后，其期望夹住真实总体逆值差。四个预登记的单侧端点、每端五个固定价格共享 5% 的错误率。

| 冻结 encoder 减原固定程序 | 完整读数 |
|---|---:|
| 条件平方 MMD 风险差，解析文字 | −0.023370614 |
| 同一风险差，直接采样文字 | −0.025082295 |
| 总体风险差的同时 95% 区间 | [−0.028653, −0.018089] |
| 总体递归逆值差的同时 95% 区间 | [−0.002140, −0.0008276] |
| 总体 NDU 差的同时 95% 区间 | [+0.001287, +0.010804] |
| 平均逻辑费用 | 140 → 131.4825，每条路径仍≤190 |

四分片独立读回实际原归档，对真实类别 logits、整数媒体、目标权重与核作向外计算。风险单簇的最大算术误差 ≤1.031×10⁻¹⁵；将数值误差同时传入 20 个尾端的样本均值及方差罚项，所需的最大扩张 ≤1.095×10⁻¹⁵，低于已登记的 10⁻⁹ 余量。另一组独立程序分别用 Fraction/Decimal 与 168 位向外整数复算全部 3,186 个簇的统计界。覆盖声明以冻结的规则、指定的 560 输入先验和新簇条件独立为前提，确定性 PRNG 地址本身无法证明这种总体假定。

这一实验在原有限输入总体上支持按输入配置计算和生成头。原三步程序是对照。此前 512 对新种子的强静态混合试验专门检验中途事件反馈，仍得到跨零的区间。两者的比较对象与人口不同。[预登记、全部 3,186 簇、严格区间与实物复算](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87b62e6bb7c0752066154505eae8f5122ca209d5/research/ndu-portfolio-control/20261209/confirmatory-560)

### 40.2 在一段连续可部署组合上确定最优选择

在全体输入上，以同一公开根概率 λ 取冻结 encoder 程序，否则取原固定程序。令 D 为两种输出律的条件核均值距离平方按先验的平均。公开根选择的全局逆值与风险满足
$$
W_\lambda=W_0+\lambda\Delta W,\qquad
R_\lambda=R_0+\lambda\Delta R-\lambda(1-\lambda)D.
$$
两端的风险均不超过 2，三角不等式给出 D≥(ΔR)²/8。这一同时置信事件给出 D≥0.000040902。任意 λ>0 的总体 NDU 高于原固定程序，风险和成本均更低。要求风险不高于原固定、平均费用不高于 140 时，λ=1 在这段连续组合上唯一最大化效用。λ=1/2 时，费用精确为 135.74125，风险至少降低 0.009054782，NDU 至少提高 0.000650012。每一 λ 共用同一次置信事件；不同输入任意选择 λₓ 或增加其他生成器会改变可行类。[确切推导、48 位推理选择与有理数界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/87b62e6bb7c0752066154505eae8f5122ca209d5/research/ndu-portfolio-control/20261209/confirmatory-560/PUBLIC-ROOT-SEGMENT.zh-CN.md)

### 40.3 将同一原生物理头接到跨输入控制器

把单输入四头实验预先选出的物理增益向量（图像 1、音频 7/8、视频 1）接到两种冻结程序，文字增益始终按该程序自己的选择。以原 560 条件鲜样本为二次干预的共同输入。全部 4,480 条原路径先核对来源，选择原基准和 encoder 两臂的 2,240 个实际停止解码包，各在增益 1 和 7/8 下使用同一原发射创新、相同噪声与码表重发，共 4,480 套四模态文件。图片、视频、文本三个文件在该干预下逐字节相等。音频系数乘在加 .035 高斯噪声及 tanh 之前。本次没有新增神经计算或重新训练。

| 560 条件二因素干预 | 条件风险，解析文字 | 全局 NDU 代入值 | 平均费用 |
|---|---:|---:|---:|
| 原固定，音频增益 1 | 0.706880346 | 1.535339934 | 140 |
| 原固定，音频增益 7/8 | 0.706227183 | 1.535421053 | 140 |
| encoder，音频增益 1 | 0.682819407 | 1.539001323 | 131.4825 |
| encoder，音频增益 7/8 | 0.682109963 | 1.539073345 | 131.4825 |

在 encoder 上，音频头使风险点值下降 0.000709444，在原固定程序上下降 0.000653163。前者的 337 个输入改善，223 个输入变差。产生的联合输出自核平均减 0.000502040，目标交叉核乘 −2 后贡献 −0.000207404。将新 PCM 与目标逐采样作整数平方差，三个核带宽中最窄的一项约占风险下降的 92%。这项改动在此样本上增加 NDU 约 0.0000720，费用相同。两种锚定改动合计的风险点值差 −0.024770383，NDU 点值差 +0.003733411。此前的 3,186 簇比较没有使用这个 7/8 头，因此其置信区间不能移给这个二次干预。

独立程序从 WAV、RGB PNG、四帧 APNG 和文字的实际内容读取全部四个试验格，核验 17,920 项模态数组。另一个实现仅通过观察两个历史第一次分叉的位置，用闭式嵌套 g 重建两条样本的递归逆值，并用整数媒体距离重定价，旧原部署各组差别小于 6.67×10⁻¹⁶。[四格部署、已封存原始协议和从真实媒体重新计价的代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87b62e6bb7c0752066154505eae8f5122ca209d5/research/ndu-portfolio-control/20261209/frozen-head-transfer-560)

原确认给出相对参考的改善。绝对风险另用冻结的一个策略、全体 560 条件、全新独立创新以及事前固定的两侧区间检验 0.65 和 0.70。两类命题的分母和置信事件独立记录。[绝对风险协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87b62e6bb7c0752066154505eae8f5122ca209d5/research/ndu-portfolio-control/20261209/absolute-risk-560)


## 41. 绝对约束、空步骤与可实现上界

### 41.1 同一个冻结策略通过 0.70，超过 0.65

第 40 节的独立比较说明在指定 560 个输入上，输入条件化的输出程序能同时改善风险、费用和递归 NDU。要作部署决定还需测绝对风险。本次另取覆盖全部 560 个输入的新随机流，每个条件分配 $n_x=\lceil4096p_x\rceil$ 个双抽样簇。策略、输出头、先验和核函数均在读数前冻结。所有 4,466 簇、8,932 条原生路径、35,728 件媒体、324,276 个载荷均完成，展开数据共 9,438,768,107 字节。实际平均额度为 52,593/400，即 131.4825。

| 同一冻结程序 | 核验值 |
|---|---:|
| 对物理输出取样、精确边际化文字类别的条件平方 MMD | 0.6830531543 |
| 直接使用抽出的文字类别的风险点估计 | 0.6869226178 |
| 单独针对绝对风险的双侧 95% 区间，向外取整 | [0.679455, 0.686651] |
| 要求绝对风险、原相对风险和原 NDU 差一起成立时的 95% 绝对区间 | [0.679020, 0.687087] |
| 在后一联合事件上的相对风险差 | [−0.029252, −0.017490] |

从原始 PCM、图片、动画帧和实际解码器 logits 开始，独立程序核对所有绝对风险观测。单条定价的最大数值误差小于 $9.45\times10^{-16}$，十个区间端点的最大数值膨胀小于 $1.48\times10^{-15}$，处于登记时保留的 $10^{-9}$ 内。结论依赖本研究的条件先验和独立环境创新。0.65 和 0.70 是两个不同的交付标准；严格门槛与宽松门槛从完全相同的物理输出得到不同的决策。

### 41.2 精确校准、偏好与字典全域最优

为测出当前原生生成器与目标之间的距离，另给一个控制器一次特权：它能在 64 个完整四模态目标原型中公开选择一个，保留它到最终交付。对同一输入 $x$，实际待比较的外部目标 $Y^*$ 仍然独立抽取。令 $f=(190-c)/760$，$z_x(j,c)=\mathbb E[(1+k(j,Y^*)+f)^{-1}\mid x]$。当按真实条件分布 $Q_x$ 抽取原型时，条件风险为零，三次最低费用动作后的总体 NDU 为 1.99142436841145。在允许全部 64 原型混合的族中，两个风险上限的最优 NDU 同为 2.01904099822152。按最小编号选取最佳原型的一个确定实现，其风险为 0.15229157706789。在同样最高效用的实现中调整并列最优项的混合，最低风险为约 0.10658414614769。此处最高效用与严格重现目标条件分布已经出现可度量的差异。

全部 35,840 个输入–候选配对和 2,080 个不同的无序核条目都分别通过十进制向外区间和独立 224 位物理媒体读审。392 个条件有一个最优原型，152 个有两个，16 个有四个。上述上界使用理想模板访问与公开根随机数，适合作为核算当前编码器、输出头和控制器的参照。

### 41.3 为什么 NDU 需要做空步骤检验

对于已经把最终输出公开给自身控制状态、随后保持该输出的路径，设 $H(f)=1/\mathbb E[(1+k+f)^{-1}]$。若 $V=(1+k+f)^{-1}$，则 $H'(f)=\mathbb E[V^2]/\mathbb E[V]^2$。由于 $0\le k\le1$，可得 $1\le H'\le9/8$。每增加一步，终端费用的损失与递归步骤参数 $b$ 共同决定效用。最低价额为 25，每步的逆值倒数变化落在
$$
b-\frac{9}{8}\frac{25}{760}\ \le\ \Delta(H+bD)\ \le\ b-\frac{25}{760}.
$$
因此，已封存的 $b=1/16$ 会奖励附加的空步骤，最低增量为 $31/1216$。只要 $b\le25/760$，对任意该任务的目标混合，追加这样的步骤均不能提升效用。这个界限来自实际费用和实际核取值；若把训练或部署中的费率改掉，需要重新换算。第 40 节的正式确认使用原偏好，以下敏感性取自相同原始轨迹并单独列示。

### 41.4 消除空步骤奖励后，输入条件化收益仍在

重新使用第 40 节已生成的 3,186 簇，保持物理输出、已冻结的两种程序、条件先验与平均费用不变。对每个步骤偏好重新计算两臂终端值的 Jensen 下界和冻结切线的上界。独立物理读审给出每个终端值的个别误差。对四个偏好、每个偏好的两个单侧端点、每个端点五个固定指数价格，同时分摊 5% 的错误率。本项是选定偏好之后对已有数据作二次计价；原有登记确认继续使用第 40 节自己的区间。

| 每步递归参数 | 追加已知输出的最便宜空动作 | 总体逆 NDU 差同时区间，向外取整 | 保守 NDU 改善下界 |
|---|---|---:|---:|
| 0 | 降低效用 | [−0.014279, −0.011846] | +0.011846 |
| 1/32 | 降低效用 | [−0.007962, −0.005812] | +0.005812 |
| 25/760 | 效用至多保持 | [−0.007653, −0.005516] | +0.005516 |
| 1/16 | 严格提高效用 | [−0.002490, −0.000481] | +0.000481 |

使用原始递归参数会鼓励把同一个输出保留到三步。把该奖励取消后，encoder 根据输入选择程序的收益依然存在。这个结果支持把物理收益、资源成本以及步骤本身的偏好分别建模。中途观察反馈的增量价值仍应在同一个输入、同一个生成器及同样强的固定对照上另行检验。

### 41.5 连续输出组合的两个绝对风险决策

令 $\lambda\in[0,1]$ 为在根节点选择冻结 encoder 程序的公开概率。两种程序的条件输出核均值之距记为 $D=\sum_xp_x\|\mu_{1,x}-\mu_{0,x}\|^2$，并记 $\delta=R_1-R_0$。整段风险满足
$$
R(\lambda)=R_1-(1-\lambda)\delta-\lambda(1-\lambda)D.
$$
这给出了分散配置的确切风险收益，也说明只看两个端点无法排除中间概率更优的可能。

在每个原确认簇内，以两组独立创新分别计算两种策略的核特征差，两个差向量的内积无偏。逐一复读 243 份真实媒体档、50,976 件媒体，在每次停止的物理输出上解析积分文字。3,186 个有向外数值区间的观测给出 $\widehat D=0.041077509513$，一侧 99% Hoeffding 上界为 0.087363003872。317 个等律输入的贡献精确为零。把相对证据、另行采集的绝对风险与该曲率上界的错误概率分别设为 2%、2%、1%，无需三个证据来源之间独立，得出覆盖整个连续区间的同一个 95% 事件。

- **0.65。** 全部 $0\le\lambda\le1$ 的风险统一下界为 0.66483174。这两个已训练程序之间，改变根概率不能达到此门槛。下界函数的最小点约为 0.599，该数只是证书用到的点。
- **0.70。** $\lambda\ge0.566168$ 的整段有充分可行性证书。逆 NDU 差的联合上界小于 −0.000729，因此效用沿 $\lambda$ 严格递增。$\lambda=1$ 对这个上限是整条连续组合的最优选择，实际平均成本为 131.4825。证书并没有完整识别 0.70 的可行边界。

两个上限使用同一先验和同一外部联合核。与 64 原型特权情形比较，0.65 在这个任务上有解。现实输出程序是否能达到它，取决于可训练和可发射的输出头，以及训练数据能识别的输入条件规律。


[绝对风险与物理交叉核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/absolute-risk-560) · [步骤偏好](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/preference) · [理想上界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/oracle)

## 42. 正式训练的 136 个块

64 个训练块和 72 个测试块已全部按原件或明确的恢复映射收齐。960 次训练更新全部触发梯度裁剪。32 套训练终点和 4 个未训练祖先覆盖 4,320 个测试案例。映射接受的全部科学计算共 21,120 条轨迹、63,360 次核心转移及 84,480 件媒体。原第 111 块在失败前留下 206 条完整额外路径，因此实际共执行 21,326 条完整路径，产生 85,304 件媒体。最终统计复算新增神经前向、自动微分和训练更新均为零。

四个祖先各有两个训练种子。每组比较用相同的 120 个测试案例，15 个输入掩码各有八个。原协议在每个掩码内配对重抽样 2,000 次。下表区间是给定这些训练端点的逐比较名义 95% 区间。训练种子外推和多重比较的不确定性另计。风险越低越好。

| 八组配对中的候选减对照 | 联合风险下降次数 | 联合风险差中位数 | 联合风险名义区间全负 / 全正 | 边际风险下降次数 |
|---|---:|---:|---:|---:|
| 联合训练中精确边际化文字目标，比较直接抽样 | 7/8 | −0.056606 | 6 / 1 | 7/8 |
| 精确边际化下训练联合目标，比较训练边际目标 | 7/8 | −0.017248 | 6 / 0 | 4/8 |
| 训练后的联合目标与精确边际化，比较未训练祖先 | **0/8** | **+0.173845** | **0 / 8** | **0/8** |

最后一行全部八组的边际风险也上升，中位数为 +0.253136，八个区间均全正。联合训练与降低梯度估计噪声改善了不同训练做法之间的比较。当前更新仍使模型离这一测试目标更远。960 次更新全部裁剪值得诊断，单凭裁剪次数无法确定因果。第 40–41 节的收益来自在冻结生成器上学习条件化程序选择，两种实验回答了不同的问题。

136 个位置的首次运行有 118 个通过。第 111 块遭遇真实首达概率舍入错误。因为我在诊断时生成了四个 Python 字节码缓存，第 119、120 块触发源码完整性门，其后的 15 个位置当时没有进入科学计算。缓存已隔离，151 个受保护成员的 SHA 均复核。111 在单列的 v5 数值核上保持父权重和原种子重新完成。119、120 从已有的 60×4 路径恢复收集。121–135 则执行相应的首次完整科学计算。136 项映射 SHA256 为 `ddd49198714b1127cacce40a0a95ef1bb5c0ca8ec0d3f737a2bbb39250c37f3e`，冻结统计结果为 `646e2bd5288ac18e18a602b55449d89756d81a11eb0e3e9187dd133cf00f7987`。

### 42.3 全部案例的独立统计与云回读

独立实现从原 4,320 行重建全部 36 个端点、24 个配对、48 个指标、720 个掩码均值及 2,000 次分层重抽样。与冻结分析的最大绝对差为 $9.51\times10^{-16}$，小于原定 $1.10\times10^{-13}$ 的门槛。包括其余训练臂时，32 套训练终点的联合风险与边际风险均高于各自祖先。联合风险差范围为 [+0.07520,+0.32814]，边际风险差为 [+0.15875,+0.34344]。关键八对的 120 个掩码比较中，联合风险 100 次变差、边际风险 118 次变差。掩码 7、14、15 贡献了平均联合净恶化的约 47.5%。已存的正式 LOSS 含每个端点自己的生成核与目标核，缺少训练前后输出之间的交叉核，两个端点的差值不足以鉴定它们之间的混合曲率。

960 步实际裁剪前的梯度范数中位数约为 4,895.60，缩放比例中位数约 0.0010213。联合训练的直接估计与文字精确积分两臂范数中位数分别为 4,464.08、3,938.86。第 41 节固定两种输出程序间的曲率来自真实跨程序联合核。它的证书不能移用到本节不同的训练前后参数对。

已收回的 Kaggle 任务 150633869/v1 的全部 3,716 个原始张量包另在一致环境中冷读取并反序列化，覆盖 300 对、600 条路径、1,308 个核心包与 654 对层。共解码 597,548,140 个字节，未调用模型前向、自动微分或优化器。4 个祖先的 67 个参数、2 个缓冲区分别核验不变，梯度保持为空。322 个 Hepta 诊断字段有浮点差别，事件概率最大差约 $5.56\times10^{-16}$。三个旧云请求和另一个 560 候选提交缺少平台终态回执，保留其未知身份；此处的张量读验只绑定已经交付的真实 Kaggle 运行。

[正式统计与运行回执](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/formal/final-136) · [掩码明细和配对效果图](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/formal/independent-136)

## 43. 用真实 Hepta 初态学习可部署的输出分布

### 43.1 保持潜在配置隔离的输出头

四个外折沿用原 FIT、DEV 和 TEST。每折只用 FIT 的可见表征与联合目标监督拟合，DEV 不参与调参。对全部 560 个公开输入重新调用 Hepta encoder，实际 32 维初态与历史值逐位相同。严格留下的 410 个输入各只作一次本折 TEST，占原先验 2,617/6,000。它们覆盖十种输入掩码。各训练折的 32 个原型与该折留出的 16 个配置无交叠。剩余 150 个输入无法在这一分割中归于单个隔离折。

一个头从训练折码本中选一个完整原型，另一个头给原型分配概率。各自的恒定对照也只在 FIT 定义。推理读取实际初态、掩码及冻结权重，在根节点公开选取输出原型，每个原型包含配套文本、音频、图像和视频。410 项均绑定各自运行过的不同轨迹与归档，三个文字步骤与停止交付合计费用 140。本次重跑实际 encoder、写出并回读四项媒体，核心沿用对应动作的既有回执。三次中间步骤的收益不属于这个比较。

| 严格 410，按保留先验归一 | 条件联合风险 | 总体 NDU | 每项费用 |
|---|---:|---:|---:|
| FIT 恒定单原型 | 1.524720 | 1.464019 | 140 |
| 条件单原型 | 0.933758 | 1.735977 | 140 |
| FIT 恒定概率分布 | 0.851433 | 1.426286 | 140 |
| **条件原型分布** | **0.601834** | **1.618410** | **140** |

另外允许使用公共 64 原型时，所有对应 48 位概率表仍逐整数相同。8 个比较臂 × 410 个输入共写出并回读 13,120 个原生文件。每张表另保存一次实体发射，风险与效用对完整分布求和。独立读审核验 2,080 个不同无序核、35,840 个条件终值、3,280 个输入–比较臂以及 120 份汇总。条件分布头四折均通过 0.70，其中三折通过 0.65，另一折为 0.664419。掩码 9、12、13 各有五个留出输入，风险分别约为 0.88853、0.89770、0.88210。总体门槛按先验平均。

### 43.2 全部 560 个输入的部署分流

在严格留出的 410 项执行学习型码本头，其余 150 项执行第 41 节的冻结原生程序。分流只用已公布的输入身份。410 项的学生分布能精确定价；对另外 150 项独立重读了绝对风险试验的 2,407 个双样本簇、4,814 条路径和 19,256 件媒体。对风险与逆 NDU 的各侧端点，以 20 个冻结的指数价格共同分摊 5% 错误率。四套策略的不确定性来自相同的 150 个后备输入。

| 410 项所用的头，另外 150 项相同 | 560 总体联合风险的 95% 区间 | 560 总体 NDU 的 95% 区间 |
|---|---:|---:|
| FIT 恒定单原型 | [1.004211, 1.014794] | [1.461977, 1.465519] |
| 条件单原型 | [0.746453, 0.757036] | [1.569041, 1.573120] |
| FIT 恒定分布 | [0.710546, 0.721128] | [1.445323, 1.448785] |
| **条件原型分布** | **[0.601679, 0.612261]** | **[1.525357, 1.529213]** |

各策略平均费用均为 54,597/400，即 136.4925。这给出了同时满足 0.65 和 0.70 的可部署实例。原生 encoder 策略平均费用为 131.4825，风险约为 0.68305；更严的门槛需要不同的输出头。这里 410 项的留出预测取自只在 FIT 训练的头，另外 150 项回退到原来的生成器。

### 43.3 在两个训练好的输出头之间求解资源配置

对 410 个输入分别用公开的根概率 $\lambda_x$ 在概率头与确定原型头之间选择，另 150 项使用同一后备。两张实际概率表和原型媒体给出 $D_x=\|\mu_{1,x}-\mu_{0,x}\|^2$。每项逆效用与风险分别为
$$
W_x(\lambda_x)=W_{0x}+\lambda_x\Delta W_x,\qquad
R_x(\lambda_x)=R_{0x}+\lambda_x(\Delta R_x-D_x)+D_x\lambda_x^2.
$$
在 $0\le\lambda_x\le1$ 和全局 $\sum p_x R_x\le\rho$ 下，一个风险乘子即可求出全部配置。正曲率且乘子 $\nu>0$ 时，内点为 $(D_x-\Delta R_x-\Delta W_x/\nu)/(2D_x)$，超出区间时取端点。求解器亦处理线性退化和无约束情形。由后备风险置信上界求保守可执行的 48 位根表，再用后备风险置信下界求乐观容量的连续对偶界。比较同一后备时，后备逆效用相消。

| 风险上限和根概率 | 560 总体风险区间 | 总体 NDU 区间 | 与同类最优的 NDU 差上界 |
|---|---:|---:|---:|
| 0.65，共用一个概率 | [0.639418, 0.650000] | [1.548220, 1.552192] | 0.002836 |
| **0.65，逐输入概率** | **[0.639418, 0.650000]** | **[1.576445, 1.580564]** | **0.000078286** |
| 0.70，共用一个概率 | [0.689418, 0.700000] | [1.559543, 1.563574] | 0.001956 |
| **0.70，逐输入概率** | **[0.659376, 0.669958]** | **[1.576546, 1.580665]** | **0，严格证明** |

四行均使用同一 560 项先验、同一 95% 后备置信事件和平均费用 136.4925。0.65 下，410 项中有 154 项总选概率头、241 项总选单原型、15 项在两者间随机化。0.70 下三项数目依次为 148、262、0，该上限不再限制最优效用。实际发射先用 48 位根随机数选头，再按该头的概率表抽原型。独立核验重算了 4,920 行部署表、2,050 个试探组合、全部原型核和连续对偶切线。

组合优化使用已知 410 项条件目标律离线定价；部署只读公开条件和冻结表。它的证书覆盖该有限总体及输出头族。仅用 FIT 拟合、从未调节 TEST 的学生头，另有第 43.1 节的留出成绩。

在 0.70 表中，逐一比较每项两个头的向外逆值区间，全部 410 项严格分离，没有并列或未决。262 项取单原型头的逐项无约束最优，148 项取概率头的逐项无约束最优。整张表仍通过风险门，因此在该连续盒内精确达到同类最优。即便用乐观后备风险估计求共用概率的最优，逐输入的保守表在 0.65、0.70 两上限下的全局 NDU 仍分别至少高 0.0214186 和 0.0110172。

独立实现以 110 位十进制正项级数和精确有理数重算了 2,407 个簇、7,221 个原风险/终值区间和 20 个冻结价格。对 8 套策略的全部端点、价格和倒数转换，最大绝对差小于 $7.04\times10^{-82}$。该算术审计使用已解码的物理区间。

**给模型开发者的实现说明。** 把输入编码、核心状态演化、资源分配和联合交付作为四个分别可以干预的组件。训练时先在有配对外部目标的轨迹上拟合条件联合交付律，记录实际随机事件、服务费和合法动作。对可枚举的词类或码本显式积分。对于连续有噪声的 Hepta 核，离散触发用概率得分、存活态用条件输运回传。在固定生成器后另学动作的条件延续价值，把条件核均值随历史、剩余额度和累积成本一起传递。离线求解满足风险的策略，导出输入头参数、合法动作、概率表及停止规则。推理只需真实输入和当时已观察到的信息。有限码本中被选择的原型本身可以公开给后续控制状态，外部参照目标一直不可见。

数值优化时保留未训练祖先与强静态策略作为可部署的对照。当前数据表明，降低估计器方差与更新生成器权重后性能改善是两个需分别测试的命题。对连续神经发射头，把外部联合风险、预算与递归效用各自留出核验；对一个已冻结的有限族，将候选策略实际值与全族对偶界一起交付。用户偏好不同时重新给定步骤参数、费用换算和风险上限。

[真实学习与交付](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/learned-template-head) · [全体 560 条件的分流和独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/learned-template-head/whole-560) · [最优配置、执行表与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07af1c0227d51dd07466bdae5b04b9d4bdab9e4a/research/ndu-portfolio-control/20261209/learned-template-head/optimal-portfolio)
