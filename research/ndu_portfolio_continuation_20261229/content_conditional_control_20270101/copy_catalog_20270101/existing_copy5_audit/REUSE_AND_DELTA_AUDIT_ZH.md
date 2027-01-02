# Copy5 已执行路径去重与 paid15 草稿差分

## 1. 结论与范围

固定审阅 `TrillionniumFoundation/hepta-private-ci@3513db35a4f91abf17fc1883e82f6083d9768e73` 的 `research/ndu_portfolio_continuation_20261229/shared_capture_copy5_completed_actual_v1/`。旧实现已经把 copy 纳入真实十五方案目录，经真实付费决策、生成、持久 outbox、正常进程退出后的恢复与收费失败路径执行。它不是只有独立 fixed comparator。

因此停止扩大本轮 paid15 的五 durable-process driver。原 `28c6a1c7…` 的 325 项结构资格保留为历史有限结果；该资格没有执行模型或 owner。paid15 十五份草稿已保全，尚未冻结、尚未运行，不能继承旧 Copy5 的执行资格。

本次从固定 Git 对象读取并逐字节核对 32 份相关原件，包括 20 份源码和 12 份结果/来源原件，另外核对本轮 28c6 的原 RESULT。独立读回通过 **243 项检查**，新增模型、原生求解器、逆根、评分和 owner 调用均为 **0**。只执行一次已审的纯目录函数，枚举十五份行动/费用记录以做整数差分。没有把全部 165 份执行源码称为逐行重审，也没有打开私有 owner 数据库、媒体或模型权重。

## 2. 旧实现已闭合什么

旧 `copy_catalog.py` 的模式为 absent / learned / copy，各配 video 前缀 0–4，共十五条可执行路线。三个非 controller 成员为 image、video、decision，加 controller 共 **四个 durable process**。

关键实现是 `ImageChoiceAdapter`：同一个 image 成员内部保留原 NeuralAdapter 和 KnownImageCopyAdapter。实际已提交的选择固定其 branch，原始输入只在当前真实 pending batch 已通过整个动作集与费用准入后交给所选 delegate。copy 的 delegate 不另注册成员，也不读取未选 learned 分支的原始输入。

`PrunedConditionalSelector` 在完整预算下先构造原十五方案的严格支配覆盖：五个 learned 和五个 absent 分别映到同 video 前缀的 copy；只将五个 copy 方案交给一次真实 native group。覆盖保存完整配对经验 law 与原目录、价格、来源和 storage scope 的绑定，未给被删方案伪造 native 值。

选择响应的 authority 保持 DENY_ALL。真正执行仍必须满足当前 owner 的整个 pending batch、四成员 binding / epoch / revision / state、预算和 cursor。历史 proof 可以用于恢复已提交值的身份验证，不能再次成为 live admission 的授权。恢复时 planner factory、past provider、image/video raw provider 都为空；先前已提交的选择与 proof 原字节保持，四个 epoch 同时加一。

旧 typed-storage bridge 将控制器、成员状态和 outbox 放在同一 complete_batch 中，还把序列化 retained storage 作为四轴之外的独立约束。其 nominal BindingScope 固定四个 process，并非可以直接接本轮第五个成员。

## 3. 实际账与边界

以下均来自原 PAID_VALUE、THREE_PHASE_RESULT、prefix/suffix/charged_failure 原件；本次没有重算原神经输出或 native 逆根。

| 项目 | 旧 Copy5 实际 |
|---|---:|
| 请求 | davis:train:bear:w0000 |
| 完整可行目录 / 实际 native 评价方案 | 15 / 5 |
| 选中路线 | copy_video4 |
| native 调用 / 完成 work | 1 / 55,810 |
| 原 spawn RECEIPT 的 native_completed_work | null，原样保留 |
| setup 费用 | 1,355,810 ticks = 1,300,000 + 55,810 |
| 神经调用 / dense MAC / block events | 8 / 2,193,408 / 448 |
| 逻辑生产输出 | 52,288 B |
| 正常 owner 操作 | 23 |
| 收费失败 owner 操作 | 3 |
| 完成的 retained 前缀 / 拒绝项 | 11 / 24 |
| 恢复后神经调用 / native / raw 读取 | 6 / 0 / 0 |

原 native OUTPUT 的 ROOT 尾项、VALIDATION 与 PAID_VALUE 均为 work 55,810；原 spawn RECEIPT 先记录 null，独立验证回执随后确认 work。本次读回没有把 null 改成数字。

实际八槽费用依次为 **11,050,880、3,748,000、3,662,720、3,616,640、3,662,720、3,616,640、3,662,720、3,916,640 ticks**。末槽包含 cleanup/close 的三次 owner 操作。逐槽 ticket 四轴之和与保存目录、最终 reservations 全部一致。

prefix 完成 slot 1 后已有图像 frame 3 和视频 frame 4。逻辑输出为 **15,424 B**；typed codec 后未确认 outbox 为 **15,480 B**，两者不能混写。suffix 的原 restore_portfolio 事件确实只改变四个 epoch，原 revision/state digest 保持。它继续执行 slot 2–7，随后 cleanup 和 close；读取最终五个 committed emissions 不改变 owner、模型参数或生产计数。

**这是正常完成 prefix 后退出，再由新进程恢复。** 本次读到的 qualification_integration / run_phases 没有注入“DB 已提交而 local frontier 尚未更新”的崩溃窗口。因此不能将它改称本轮 R5 的那种 postcommit crash 资格。收费失败是另一真实 owner：错误 past 在已付费 plan reservation 后被拒绝，3 次 owner 操作留下，重试和恢复都被拒绝，0 模型/0 native。

原五个 native interval 的选中 lower 还严格高于其余四个 upper；本次只是对原端点做精确 Fraction 关系核对，未独立重算这些端点的数值证书。原 full-catalog regret 包括量化余量；不能拿新 Decimal90 point ranking 替换它。

## 4. 与 28c6 / paid15 的精确差分

| 维度 | 旧 Copy5 已执行 | 28c6 / paid15 草稿 | 去重结论 |
|---|---|---|---|
| image 路线 | 单一 ImageChoiceAdapter 内选择 learned/copy | 独立 image 与 image_copy 两成员 | 旧实现更小，复用旧成员结构 |
| durable process | 3 非 controller + controller = 4 | 4 非 controller + controller = 5 | 新第五成员不是必要接线 |
| 十五目录行动 | 原模式/前缀各一条 | 更名并将 copy 动作映到 image_copy | 物理四轴与 generation 操作逐条相同 |
| cleanup | 只停止该 image route、video、decision 的未完成者 | 多停止一个未选 image 成员 | 新全部十五方案末槽多 100,000 ticks、总操作多 1 |
| copy_video4 | 23 owner 操作 | 24 owner 操作 | 不能把新价格当旧价格 |
| 数值 | 原 native intervals、量化余量、regret 门 | Decimal90 点值与 residual 记录 | 新点值未证明可替代旧资格 |
| 支配 | 完整预算下 15→5 已实现并执行 | 新首阶段 15→10，第二阶段拟缩到 1 | 15→10 不是新增发现 |
| outer setup 值 | full_setup_ndu_value = null | 草稿另求外层逆根 | 属新数值/计费合同，不能无条件接旧响应 |
| host proof 费用 | 明确未纳入原 native tariff，另记真实耗时 | 草稿声明固定基费覆盖 | 不能靠改声明证明硬件总成本改善 |
| 恢复 | 完成 slot1 后正常子进程退出 | 拟注入 DB commit/local 更新之间故障 | 是不同资格义务，原 R5 注入证据不自动适用于本 adapter |
| retained storage | 原 typed wire、scope 与上界 | 草稿主要复用原通用 bridge | 不能默默丢失旧 retained 证明 |

本次实际计算全部十五对路线，确认除了成员名/三维进度展开，新四轴及 generation 动作完全相同；每条 cleanup 恰好多一个 stop，唯一费用差是末槽 +100,000 ticks。不能通过把新增未选成员称为“零模型调用”来忽略其 owner 成本。

## 5. 剩余必要增量，应保持独立

### A. 在旧十五目录上增加可选 5→1 门

保留原 15→5 cover、四 process storage scope、原始费用与真实 native interval。只有同一完整配对 law 的全部 video atom ≤ 1/32，且 copy_video4 在实际目录和 storage 约束中可行，才追加五个 copy 前缀之间的严格有理支配证明。

该证明可按原八槽价格计算每个 k<4 的保守正下界：

m_k = [31(4−k)/256] / (33/32)^8 − Σ_t max(fee_full,t−fee_k,t,0) / 10^10。

系数、单调域、归一经验 law 与 source/profile 身份仍必须逐项核定。任一新门失败时保留原五个 copy 候选，不强行选择 fullcopy。这个门可以先以原已封存 law/目录做有限纯算术资格，0 模型/0 native；这样的资格也不能称已经完成新的 one-plan native 执行。

若随后进入真实决策，新增 prefix-cover schema、graph 第四 binding、evaluated-key 集与恢复重建必须一起升级。旧 graph 支持一至五个方案，但旧 pruned value validator 硬锁五个 interval，需要明确新版本。原 native work 必须按新的真实输出观察；**9×283 的 Decimal 预算不是原 native 报价**。

### B. 预算不足时的 fallback

原 pruned fixed_problem 明确只接 FULL_LIMITS、used_operations_post_admit=3、maximum_operations=32。它拒绝其他预算，不能称任意预算 fallback 已闭合。原未归约 CopyConditionalSelector 具有目录可行性过滤，但它是不同 nominal selector/value/schema 路径。若将其作为 fallback，需另绑定两种来源、最多一或三 group 的费用/错误状态、完整候选覆盖及恢复验证；不能只在数学 proof 失败时返回空集合或改为一个未经评价的 winner。

### C. 外层值、host 成本与故障窗口

full_setup_ndu_value=null 是原响应的显式范围。要补外层数值，先定义新增求根的工作价格及上下界来源，避免用“费用由求解 work 决定”制造自引用。可以复用先前有界计费研究，但不改旧已执行回执，也不把新 Decimal 点值的完成状态当 native interval 证书。

proof、反复验证、序列化和 raw 读入已有 host 时间记录，但原 tariff 明确不含其 CPU 指令总量。新版本须报告实测分类成本及价格来源；固定基费覆盖只是新经济合同，不能单凭此推出真实净收益。

postcommit/local 落后故障资格若要增加，必须保留当前已完成的干净恢复证据，并独立证明不会重复已提交 prefix、丢失未知费用或接受过期 frontier。这不是重跑八次神经前向的理由；应先确定最小新故障边界和确切未覆盖操作。

## 6. 证据索引与重现

完整精确 path / bytes / SHA256 / Git blob 在 INDEPENDENT_READBACK.json。主要原对象：

| 原件 | Git blob |
|---|---|
| copy_catalog.py | c394621a5910b8b0792e131b541103a509b7b1da |
| copy_image.py / pruned_image.py | f8f292e2ab5ea95007458c218ed2b9b86047ce17 / bfd9eadaf8c293e8a30961e8a4629447c910cce4 |
| pruned_session.py | 97bc7d6133331d336d1aa0f5a908edd36e0ed927 |
| pruned_decision.py | 92055b957ee60c2446ed1799af9ed62a7a548e24 |
| storage_joint_bridge.py | a5a8153554881d30f01b0621bfb57f78fdd11fde |
| qualification_integration.py | 62983002efadf082cdfbeb0005f5c3cb43601cd9 |
| THREE_PHASE_RESULT.json | 1f18fa3246b4eea0cb32b01f2c199041b53e2207 |
| PAID_VALUE.json | 0da923086b1587a83ee0e16af1a8e5ee32183345 |
| suffix PHASE_RESULT.json | d19855532c53af189393d0b405e29dc3d46fceb3 |
| native OUTPUT.tsv / VALIDATION.json | 2168d968c2a791b2ed786a88e05f8f5ca0d2029e / a0fe6fdb4ac6b9117fad79700e6c8725c174db5e |
| 28c6 原 RESULT.json | bed6459a30ccab5ad89959d82c85789940198c84 |

原 science packet b8ed7c8e489b4524c9b0c930f8a5b75a97431cc9；transport packet 0f452a595ce7cd9707e9220276a7e3c6b2aff5cb；实际 SOURCE_FREEZE SHA256 06ea3edd1f081ebec30244014a689cf8b5665cf7c2a1f51d9f369075d3c7ec1a，165 源；新旧各阶段 SOURCE snapshot 原 Git blob 相同。这里核对的是封存快照及已下载子集的字节身份，不是在当前机器重新验证原执行进程。

本次审计输入只由已发布固定原件装配，含原文件中的私有绝对定位与配对 loss，故完整装配输入保留私有，不再次推入公开证据。公开 readback 输出不复制 loss rows、owner DB 或设备定位。可用 build_readback_input.py 从固定版本的公开 archive 与原 28c6 RESULT 装配，再运行 readback_copy5.py；两者均不导入模型、不求根。

旧 Copy5 的自然条件误差校准、新内容生成能力、真实硬件总成本净收益仍没有因此获得证明。它的 copy 是给定 past 中已知 frame3 的准确交付，不是未来图像生成。未来图像/视频任务 B 与本 known-frame 任务的目标揭示时钟必须继续分开。
