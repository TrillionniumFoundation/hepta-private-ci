# R5 有界 CellLaw witness、费用收据与恢复：独立静态审阅

## 结论与绑定

对 implementation_r5 的九个 Python 模块及 DESIGN_ZH.md、PROTOCOL_ZH.md 完成独立静态阅读后，未发现阻止按已冻结协议执行一次资格实验的科学实现问题。本结论不是执行通过记录；本次审阅没有新求根、模型调用或科学运行。

绑定源目录：research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5。

根代理报告的最终 SOURCE_FREEZE SHA256 为 d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8，source generation 为 830cf2011f373c0c77bfbac61597786b5e3e3afb5a6d70ff336cba2184f68d6c，共 116 个源文件、828609 字节。逐文件已读清单和 SHA256 见伴随 R5_WITNESS_RESTORE_REVIEW.json。本记录在本地执行器失联后依据已经完成的审阅重建，是新的完整序列化；不声称与此前本地暂存 Markdown 字节相同。

## 1. 新目标与真实执行权的来源

R5 新建 DominanceVersion、objective、response 和 decision 身份，并保留四成员绑定。它没有把旧 R4 paid response 换名后直接执行。内部离线 evaluation 仍保留 owner_commit_eligible=false；这个对象本身不提供 owner 权限。实际执行依赖新的 paid admission、真实两票查询、四成员 freshness 检查及 JointOwner 原子提交。因此，离线数学支配证书与执行权限之间没有出现被暗中放宽的边界。

9 根路径只返回所选计划的八个生成层和共同 setup 外层。未解计划没有虚构值；支配性来自有限支持上的有理比较。setup 的固定 1300000 基数不降低，只有原本按 residual 次数计费的部分随 8N+1 减为 9 根。验证与支配检查仍需记录 host 费用和计数；不能由根数减少推断硬件加速。

## 2. Witness 足以重建什么，不能认证什么

初次查询先完整验证原始 bank 的字节、规范化身份、来源与 21 行，再从 validated rows 原样提取所需的原始 binary64 loss words。初次完整验证先于 witness 构造。恢复时 witness 可重建有序 capture 子集、精确 Fraction atom、原始 image point mean 及 CellLaw 报告；有界 witness 上限为 12288 字节，完整 value 上限为 65536 字节。

这个 witness 不是独立的全 bank membership certificate。它的合法来源依赖首次完整 bank 校验以及之后同一 controller 原子提交中的响应、receipt 和 value 身份链。代码明确拒绝把子集见证宣称为独立全库认证。恢复不读 bank，并不意味着一个来源不明的任意子集也能通过合法初次路径。

恢复时重算 law、原目录可行性、精确有理支配证书和九个根的 argument 链；这些检查使用均值、方差、费用与已报节点的代数关系，不产生新的 H 逆根。重复验证的 host 时间和调用次数由 VALIDATION_TOTALS 记录。

## 3. 失败费用和实际 I/O 收据

DominancePredictor 为一次尝试，无隐藏 fallback。求值开始后没有可靠结果时，完成根数和 residual 数保持 unknown，而不是写成零。已经收到完整九根结果、随后边界检查失败时，应保留已知实际工作。

审阅提出并已落实的修正是：bank I/O 在每个已经发生的边界立即写 history。实际读取前记录 attempt；finally 记录实际耗时；成功读出后立即记录 bytes/SHA；前后 stat 通过后立即记 stable；完整 bank 校验通过后立即记 validation。不能等 witness 成功以后才一次性补全，否则中途失败会丢掉真实已付费工作。读取失败而无法知道实际返回字节数时，字节量继续为 unknown。

两次真实 past 查询、四成员 freshness、query/response 身份、predictor history 和时间记录作为 canonical JSON 字符串，与 controller 计划同时原子持久化。这避免旧 codec 不支持 float 时间字段的问题，也避免把未提交的局部 Python 状态误当成已提交证据。

## 4. slot 1 崩溃点和恢复不变量

新增场景在 slot 1 的 complete_batch 已提交之后、局部 JointForward frontier 更新之前退出。此时数据库已到 slot 2，局部 frontier 仍为 1，image/video action index 均为 2。已提交、尚未 ack 的前缀为 15424 字节：image 3136 字节与首帧 video 12288 字节；此前实际工作为 4 次神经调用、1271296 MAC、284 events。

崩溃钩子根据已经提交的 binding 读取 outbox，不依赖尚未更新的局部 frontier；它验证 owner/meter 未被导出过程改变，然后按协议退出 77。新进程只装载允许的 policy/model/DB，不重新读 raw past、image target 或 train bank。四成员 epoch 增加 1，但 revision、state、binding、pending 与本次自身 committed value 的原字节保持。

恢复先只读重放这 15424 字节，要求神经调用、raw 读取、预算变化均为零，然后执行余下六个视频动作：1234944 MAC、192 events、36864 字节。旧 epoch 的 metadata 与真实 owner admission 均应被拒绝，且 ledger 不变。正常轨迹与恢复轨迹比较输出、费用、owner operations、余额和 image/video 状态摘要。

独立两次预测的 evaluation.host_seconds 可以不同。因此跨独立运行的语义比较只去掉这个时间字段，并重算相关 evaluation digest；该比较投影不用于授权。一次恢复自身的 committed value 和 paid receipt 则必须原样保留，不能用语义投影掩盖自身状态变化。

## 5. 预声明工作界限及本次审阅的限制

三条轨迹最多 27 根、7641 次 H residual、30 次神经调用、7518720 MAC、1428 events、156864 输出字节；owner operations 上限 32，retention 为 4 MiB。两个正常场景各含 27 个篡改拒绝检查，不能为这些检查再求根或跑模型。精确环境元组允许已声明的 ROG 或 Colab 版本，但不继承旧环境的数值资格。外层运输、资源监督及本次实际运行是否兑现这些限制，需要各自实际证据。

本审阅完整阅读九个新增模块及两份设计协议，没有逐行重审 104 个历史依赖，也没有重审 live transport。它不证明 generated-output feedback、真实后验校准、全模态质量改进或全局 NDU 最优。它只审查一个已明确有限支持、原价格和原 clock 的新 owner 集成候选。

## 6. 原始 loss rows 的发布边界

R5 的完整 PAID_VALUE、RESULT 和 CRASH_BOUNDARY 可包含 law_witness.rows。两个 cell 0 查询合起来可披露 11 个原始 capture 的配对 loss rows。因此不能将这些完整运行原件直接当普通公开摘要发布。根代理已确认：完整原件及逐 capture loss rows 继续私有；公开版本必须是明确标注的 projection，绑定私有原件 SHA256 和字节数，并说明被移除字段。公开投影不是原件，不得继承原件的逐字节声明。科学冻结源码不因发布投影而改变。

## 7. 已读范围

assemble.py、boundary_checks.py、dominance_predictor.py、law_witness.py、live_adapter.py、live_session.py、qualification_cases.py、response_contract.py、run_qualification.py，以及 DESIGN_ZH.md、PROTOCOL_ZH.md。逐项字节数与 SHA256 见伴随 JSON。结论以这些实际阅读版本为界。
