# 独立架构裁定：HCSN 结构化参数场干细胞

日期：2026-12-27，America/New_York。审阅对象为当前 `program.py`、`model.py`、`qualify.py` 与固定数值协议，辅以真实 Cell 要求和跨仓 PFT / HIA / NDU 来源。本审查没有执行三种大工件的构建或完整独立验证；其结果须由各自最终执行回执证明。审查发现的准入缺口已获主线程授权修复，未改参数生成公式。

**后续范围纠正：** 当前未合并 RSI stem 分支已有三档完整事件模型、完整 latent、typed 读出和真实评价。共享基座应优先复用该多通道两状态 renewal 架构；下文对本次四标量参数场的判断只适用于数值／控制子算子，不能据此给全仓共享基座排名。固定源码、制品与负结果见 [BRANCH_FOLLOWUP.md](BRANCH_FOLLOWUP.md)。

## 裁定

**可将当前实现称为“无梯度直接构造、真实 HCSN 状态核驱动、可局部编辑的结构化数值 stem 原型”。不能据此宣布通用 foundation model 已完成。** 大字段有真实存储、实际读取和可达输入支持，因此不是单纯文件 padding；但初始化来自一个很小的解析程序，规模主要增加离散分辨率及今后的局部可编辑槽位，未增加已获得的独立语义知识。当前证据不支持把稠密 1B 网格选为成本最优的干细胞底座。

对本次四标量数值／控制子任务，建议保留**固定物理上壁、移动边界、三状态隐式 HCSN 核**；以紧凑解析基底承载已有明确规则，配受限读出与局部稀疏残差块，只有实际任务需要的容量才继续物化。面向完整共享基座，优先复用新查明的 RSI HCSNStem 事件前端、1024／2048／2560 维 latent 和两状态扫描，把这个相位核作为可独立比较的专用 Cell 子算子。语义前端、持久记忆和新技能仍需有来源与独立评价。该建议不是全部候选之间的同预算最优证明。补充证据见 [BRANCH_FOLLOWUP.md](BRANCH_FOLLOWUP.md)，接口证据见 [CELL_REQUIREMENTS.md](CELL_REQUIREMENTS.md)。

## 1. 参数规模：真实系数，低维初始化信息

[program.py](../../tools/hcsn/foundation_20261227/program.py) 的 `GRIDS`、`tensor_specs`、`fill_weights` 给出七个四维字段、七个 14×14 head、两个 profile 数和九个显式 ReLU 系数。下面是源码推导的精确数目，不代替实际 checkpoint 的逐文件验证：

| 标签 | 七个字段系数 | 全部存储参数 | F32 纯 payload 字节 |
| --- | ---: | ---: | ---: |
| 0.1B | 99,549,184 | 99,550,567 | 398,202,268 |
| 0.5B | 498,548,736 | 498,550,119 | 1,994,200,476 |
| 1B | 998,190,270 | 998,191,653 | 3,992,766,612 |

当前 `StructuredStem.field` 真正读取相应角色字段，执行 x/y 各四点 cubic 与 uncertainty/budget 各两点 linear 的张量积插值；budget 使用平方间距节点。最大 64 个非零 stencil 点对应 896 个字段数，加本角色 196 个 head 数、两个 profile 数、九个 crease 数，声明上界为每个角色事件 1,103 个系数。它不是每步激活 1B 参数。块可以跨越一行，读取器必须维护真正的连续偏移。

所有顶点在允许输入域有插值支持，默认 identity head 也使 14 个通道可观测。这是结构可达性；有限测试不等于每个参数都已被消费。仅 `drive` 和 `boundary_logit` 进入当前 `HCSNCell.step`，另 12 个通道作为数值输出返回，尚无生产 Cell consumer。35 个按家族指定的主要设计常数、共享公式及少量其他常数生成全部字段；其中还有跨家族/坐标的重复和可分解结构。独立可编辑槽位数、生成器自由度、实际任务有效维度和 learned 参数数应分别报告。

因此当前应保留三种明确标签：**stored ≈ 0.1/0.5/1B；单事件稀疏读取；数据训练步数和训练样本数为 0**。不能由 stored 数推导“学得同规模模型知识”。紧凑 `AnalyticStem` 是必须比较的基线：表格近似及大量 I/O 必须证明有实际编辑价值或任务优势，不能默认更大就更强。

## 2. 干细胞需求满足到什么程度

| 需求 | 当前具备 | 尚缺的能力或集成 |
| --- | --- | --- |
| 连续状态与物理核 | 实际 `MovingImplicit` / `MovingPhase`，显式 x/v/b，Call / reset-corrected Risk | 完整七类 Cell 的状态 owner、scope、tick、跨代迁移；不是新的硬 reset/spike 事件律 |
| 多角色接口 | 七家族、十一原生 role 名称映射，14 个数值通道 | 共用一个可迁移语义表示；CTRL 的多个 role 目前映到同一字段，角色名称不构成不同能力 |
| 真实局部编辑 | 有限线性约束解、量化后残差、改变实际 LEARN drive 与状态、冷加载、回滚 | 任意新知识的可识别映射、独立旧任务保持、长编辑序列容量与漂移 |
| Cell 数值兼容 | 有界 Q24 drive / prediction 投影 | canonical runner/provider 调用、真实 CellDefinition / registry / shared-stem 借用链路 |
| 输入表示 | signal、target、uncertainty、budget 四个已结构化数 | 文本、视觉、音频、工具历史和持久记忆的编码；观测来源和因果时序绑定 |
| HIA | 项目已有独立 HIA 小算子资格与工具链来源 | 当前 `qualify.py` 运行 Python/NumPy/SciPy 路径；整条 cubic 字段与 HCSN 核未由这里证明在 HIA 执行 |
| NDU / RSI | 局部设计 utility、continuation 等通道 | 真实 outcome、信用分配、共享参数可达性、独立全局评价、采用/拒绝及下一代冷用 |

实际 Laya DecisionCell 的严格预训练 encoder、tokenizer 与 prospective matched-parent 需求，以及原生 Cell ABI / owner 缺口，已有固定源证据，见 [跨仓审计](CROSS_REPOSITORY_SCOPE.md)。本实现没有达到这些替换要求，不能靠扩大同一四维网格关闭。

## 3. 信任、校准、PFT 和效用边界

`knowledge_field` 已正确说明 belief 是 logistic score，尚未经验校准；act / abstain 是未归一化分数，不能当概率；running utility 是人为局部二次函数，不是全局 NDU。输入 uncertainty 是调用者提供的值，目前没有验证它对应预测误差或可信概率。target 的来源也必须由任务管线绑定，有限取值范围不能证明没有未来信息泄漏。

`editor.apply` 在选定线性特征键上保护投影。资格中的 `W[0,6] += 0.0625` 会对所有 uncertainty 非零的 LEARN 输入施加 drive 改动；它验证一条明确规则改变了真实状态，并不验证该变化提高任务效用。保护其他 13 个坐标键，也不等于保护所有旧任务轨迹。新输入、特征漂移和持续编辑须另评。

PFT 原文的对象包括参数、optimizer memory、data context、声明的更新/采样律与 backward value；field 降维须处理闭合与 value-transfer 误差。当前规则网格借用了字段表示和成本分离思想，没有实现这些完整条件，也没有证明最优控制或全局收益。固定原文来源见 [跨仓审计第 8 节](CROSS_REPOSITORY_SCOPE.md#8-pft必须读实际论文分支并保持理论对象一致)。

## 4. 固定协议的证据强度

[independent_benchmark_protocol.json](independent_benchmark_protocol.json) 规定 1,694 个字段输入、56 条 / 2,688 步轨迹、字段 abs/rel 容差均为 0.002、轨迹 abs=0.01 / rel=0.005。输入摘要可识别病例集合；`qualify.py` 核对病例数量和摘要，并保存实际字段输出、头编辑与行为数组。标量参考独立重述规则，没有读取候选表格，能发现转录、序列化及插值错误。

这些是**有限数值资格**。参考和候选仍共享 HCSN scalar solver，因此轨迹一致不独立证明该 solver。协议声明在最终 checkpoint 评价前冻结，不等于模型开发从未接触这些规则或病例，也不等于第三方盲测。它没有外部任务真值、语义迁移、校准、统计 NDU 或生产 owner 的接受标准。三种规模即使全部通过，也只能按协议给定的范围报告通过。

## 5. 本次实际修复的准入缺口

修复前在临时 smoke checkpoint 实际重现：错误 compiler digest、错误 interpolation / budget_axis 元数据仍可加载；head patch 的错误 shape / dtype 与未知字段被忽略。`qualify.py` 当时仅展示 compiler source 比较结果，没有把它作为通过门。

修复后的 `model.py` 验证全部预期 specification 字段和值及 JSON 类型，拒绝缺失/额外字段，验证 compiler SHA 格式并与实际 `program.source_identity()` 相等。头补丁严格验证字段集合、shape、dtype、数字数组，拒绝重复键、非有限 JSON、bool/string 权重及超过 1 MiB 的包；验证失败前不改变现有权重或 generation。`qualify.py` 已将 compiler provenance 纳入 `gates`。

显式本地 rollback 仍允许 generation 回退，并已写入 `load_heads` 文档。它是研究恢复功能，不能称作生产单调采用、跨进程 CAS 或质量批准。manifest/source identity 提供绑定与完整性，不能独立证明所有表项的科学来源，更不赋予生产部署权限。

实际执行 `python3 -m unittest -v tools.hcsn.foundation_20261227.test_admission tools.hcsn.foundation_20261227.test_model tools.hcsn.foundation_20261227.test_model_editing`：**13/13 通过，0.702 秒**。包含六个新增 admission 测试及七个既有行为/编辑测试；测试还单独核对同权重不同 generation 的旧 snapshot 拒绝、有效 local rollback、坏补丁对现有系数无修改。没有重新生成三种大字段。

## 6. 本次审阅与修复的精确身份

初次审阅 local HEAD 为 `52232ed6968dfb1ab94af122ea11f635ae7b2725`；以下摘要标识修复后的实际文件，供远端同步和最终固定提交核对。

| 文件 | SHA-256 |
| --- | --- |
| program.py（未改） | `d27c7b6571ca36094a1cfaab5feb14cf2f239966c021a359c893332893785d3c` |
| model.py | `cd2572443d641e6f25f21bed336b62f7092391b8de53906c6587036fdcb0159a` |
| qualify.py | `6fab3f267bcc54eabe91e680d2b0abc95998f779dc4464fb2b36f8a089b2b87f` |
| test_admission.py | `3ad2d7105ebef7ac1b99668f02f18805d6993224c929f2ddc9913b6240eb320b` |
| benchmark_reference.py | `d6ec1af3b08ed8673ce48b3c52c6786a34c2934d101fbb086222b95d0d947365` |
| independent_benchmark_protocol.json | `9406ee0e325036659968e3c0d42a93e39a2ffb9626d47b0386f7f45fb750539b` |

**剩余的根本缺口是具有独立任务价值的共享表示和知识来源。** 目前可直接写入明确规则，但没有一种经本研究验证的构造能把助手的一般知识自动转成这些数值字段并获得广泛迁移能力。下一阶段应增加有来源的技能/表示模块和真正的跨任务评估，再按效果和总费用选择物化规模；原生 Cell/NDU 闭环、完整 HIA 执行和持续编辑保持也须各自闭合。
