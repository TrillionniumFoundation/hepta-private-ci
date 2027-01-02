# 保留原函数的 E_t+C 训练：冻结协议 v2

## 本轮要回答的问题

当前主线已有一次真实的 image/speech 四臂全网络训练；其功能性执行成功不代表方法效果通过。旧 original_mean / original_ndu 都出现共同 NDU 提高而 validation/test 语音 MSE 恶化，旧 context 又从随机新 head 开始，因此其不利结果同时混有初态变化。本轮检验：以零残差 E_t+C 保留原函数，再给同一完整分布 NDU/mean 更新加预先声明的 train 与 development-validation 逐模态约束，是否能取得可接受的实际更新。

这是**新四臂实验**。四臂一律最多三次更新；不能将其与历史六步结果当成单因素因果对照。历史结果全部保留，来源及精确读数见相邻 `marked_event_cost_closure_20270101/CURRENT_MAIN_AUDIT_ZH.md` 和 `OBSERVED_TRAINING_READBACK.json`。

## 唯一允许执行的源码身份

本轮冻结为 `hepta.structured-retention-training-source-freeze.v2`，34 个文件，共 217,834 字节。

- SOURCE_FREEZE.json：8,696 字节；SHA-256 `fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`。
- 基准仓库：`8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。本审计与候选派生固定此版本，不覆盖后续并行主线提交。
- 原训练完整来源：`global-ndu-training-round-v1` snapshot，原提交 `82655405824dbd8bd56d55fd86ae0d11ae35d849`，33 源 / 201,926 字节。逐文件身份在 BASIS_PINS.json。
- E_t+C 来源：当前 structured_context_qualification_v1 实际 Colab 回执所冻结的 structured_context_stream.py，13,564 字节；SHA-256 `0af5e31569a2201604955670763cc9d2197362270e77210195ed8cd623b9c6a3`。
- 输入 manifest：SHA-256 `c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b`，14 个原输入文件（含 manifest）。私有权重、媒体与完整绝对路径不进入公开源码。

旧 `4d5ca23d...` 是只含 train 门的未运行装配稿；`89f7a478...` 是事件摘要容量修正前的未运行装配稿。二者都不是本轮授权执行来源。原 snapshot 中随附的 METHOD_AND_PROOFS_V1_ZH.md、PRE_RUN_PROTOCOL_V1_ZH.md 保留作不可变历史来源；其中“六步、旧 context、heldout 不选步”等旧条款不构成本轮规范。本文件、v2 源码和其冻结身份共同规定本轮。

## 数据、模型和四臂

每个模态的 train / validation / test 均为原固定 64 个样本，按原 B8 顺序、掩码、目标和概率使用。输入模型及其来源完全不改。图像和语音是固定任务混合，并非有共同语义的跨模态配对数据。所有 split 已在开发研究中曝光；最终 test 也不能称为全新确认集。

| 臂 | 架构 | beta | 每臂上限 |
|---|---|---:|---|
| original_mean | 原 image/speech 模型 | 0 | 3 次更新，每次 6 个候选 |
| original_ndu | 相同原模型 | 0.1 | 同上 |
| structured_mean | 原模型加零初始 E_t+C head | 0 | 同上 |
| structured_ndu | 相同零初始 E_t+C 模型 | 0.1 | 同上 |

同架构 mean/NDU 的所有初始模型与 head 参数身份必须完全一致。structured 的 ContextHead 构造函数实际对 weight 和 bias 调用 zero_；不是仅用配置文字声称零初始化。每次事件仍输入原逐事件 embedding E_t，并加持久上下文 C；原 .5 状态、长度掩码和 decoder 保持。它是保留输入记忆的生成过程，不是只将输入编码为初值后完全无输入驱动的自治模型。

在实际训练前，四臂的初始 validation 完整重建张量与 original_mean 比较；复用同次已计费的前向，不增加模型调用。四臂的初始 train 与 validation 各 128 个 continuation 原子也逐例比较。固定容差为 `atol=2e-12, rtol=2e-10`。continuation 相等只作为逐例终端损失证据；完整输出相等由独立的 validation 张量比较字段记录，不将二者混称。

## 新受约束目标和接受条件

沿用原单位：图像 `Y=-0.25-MSE`，语音 `Y=-0.25-0.5*valid_PCM_MSE`；每个模态质量为其 64 样本的平均 MSE，模态概率各 .5。

\[
F_\beta(\theta)=\mathbb E[Y_\theta]-\beta\bigl(\sqrt{1+\operatorname{Var}(Y_\theta)}-1\bigr),
\qquad 1.02U+0.005\log\cosh U=F_\beta.
\]

本轮追加的是新约束，不声称旧无约束 NDU 自动保证逐模态保留。对每个 split `s` 属于 `{train, validation}`、每个模态 `m`，候选必须满足：

\[
\operatorname{MSE}_{s,m}(\theta')\leq b_{s,m}+2\times10^{-12}
 +2\times10^{-10}|b_{s,m}|,
\quad
b_{s,m}=\min\{\operatorname{MSE}_{s,m}(\theta_{\rm current}),
\operatorname{MSE}_{s,m}(\theta_{\rm initial})\}.
\]

initial 底线在整臂期间不重置，避免累加容差侵蚀原基线。阈值和 beta 均在本次执行前冻结，不根据失败结果放松。每步还必须通过原 Armijo 式完整 train F 增益条件 `gain >= 1e-4 * eta * slope + 8e-12`，候选步长依次固定为 `2**(-6-j)`，`j=0..5`。

每步完整 train 128 原子第一遍产生同代 law / cotangent；第二遍按原 16 个 B8 chunk 重放，仍由原 Fence、keys 和 partition 校验保证同一完整分布与参数代。未改动 training_passes.py、training_cotangents.py、training_implicit_ndu.py 和 training_law.py。不能把分块独立根的平均冒充全局 NDU。

每个候选先做完整 train 前向及 train 增益/逐模态门；通过后才做完整 validation 前向。validation 门仅计算真实每模态 MSE，不增加 NDU 根、梯度或反向。两次前向之间参数由 candidate Fence 再次核验，validation 当前参考也与当前参数全部身份绑定。所有额外前向通过同一 Meter 计费，拒绝候选不退款。

## Test 隔离与失败语义

每臂所有优化候选处理结束后，才测该臂最终 validation/test。原初始化 test 对比也在此后完成：保存最终参数，精确恢复初始参数测原 test 基线，再精确恢复最终参数；前后均核验所有参数及 buffer 值身份。所有 test 值只作最终描述读出，不进入方向、步长、接受、停止或重试。非神经 baseline 也在四臂结束后统一计算。

当前优化器是原预声明的按参数组归一化梯度上升，不含 Adam/momentum 状态；持久优化器张量数为 0。每个拒绝候选恢复全部活动参数，并核验所有模型参数、head 和 buffer 的值；accepted step 计数不变。发生异常时 finally 同样执行未提交回滚。完整模型 checkpoint 只在接受后更新。

逐次完整决策保存在 optimizer.trial_decision 以及 ARM/RESULT 文档。optimizer.update_complete 仅保存摘要、候选数和逐次事件的 label/索引引用，避免在原 16 KiB 单事件上限内重复展开六份完整决策；未增加证据配额。

若六次均未通过，则结果为 `LINE_SEARCH_EXHAUSTED`，保留当前权重、当前 validation 参考、accepted step 计数和全部已发生试探成本，该臂停止。本轮允许四臂都 0 次接受；这是“没有可接受更新”的科学结果，不归为环境失败，不强制凑满成功步数。`passed` 仅指本轮有界协议与证据完整完成；`all_arms_obtained_update` 和最终质量门单独报告。无论结果如何，`production_adoption_authorized=false`。

最终逐模态质量读出同时比较自己的初态、original_mean、同架构 mean、训练均值/静音两项非神经 baseline。target-copy 的零误差仅保留为无瓶颈上界，不纳入可学习模型 baseline 接受门。最终 test 质量门失败不会触发改阈值、回选别的 checkpoint 或自动重跑。

## 冻结资源及最坏路径

原 CAPS 不变。一个完整 split 前向包含 16 个 B8 预测。每臂最多四个评估完整前向（初始 validation、最终 validation、最终 test、训练结束后的初始 test）加 `3*(first+replay+6 train trial+6 validation trial)`，共 46 次。四臂最多 184 次完整分布前向；实际提前拒绝会较少，必须另报实际值。

| 计量 | 本轮最坏值 | 原上限 |
|---|---:|---:|
| 预测尝试/完成 | 2,944 | 3,328 |
| dense forward MAC | 15,139,602,432 | 17,114,333,184 |
| block events | 2,166,784 | 2,449,408 |
| decoder output bytes | 459,735,040 | 519,700,480 |
| 模型 backward 尝试/完成 | 192 | 384 |
| 标量根 | 123 | 207 |
| 标量 backward | 16 | 28 |

标量根上界为 `12*(1+6)+4+7+24+2+2=123`，分别为每步 law/候选、重复原子 preflight、非神经 baseline、四臂初末评价、mean 臂 initial_train common 和 final_train common。validation 接受检查额外根数是 0。

内部科学计算 450 秒、整树监督 540 秒、外层 H 600 秒，均不变；1 CPU、2 GiB 总内存、nice19。16 GiB RLIMIT_AS 是地址空间上限，不等同于 2 GiB cgroup 物理内存。原证据配额（32 MiB public、64 MiB private、32 个私有张量文件、10,000 events 等）保持。保留原 E 的 tensor 与残差加法另记实际元素/字节，不能把 dense MAC 声称为总机器工作量或完整物理成本。

历史训练的 87.59 秒只是运行预算的参考，不保证新版耗时；硬超时、内存与证据失败仍必须保留实际发生工作。仅允许本冻结一次科学派发；无自动重试、无接管现有任务、无改旧环境。

## 验证与可复核边界

`assemble_candidate.py` 核完整 33 源与已实测 structured 源身份，在新目录生成 34 源、冻结清单和 CHANGES.diff；不改历史来源。`verify_candidate.py` 用标准库复核每个源码身份、可重复派生、AST、预算与旧真实公开结果上的门行为。READONLY_VERIFICATION.json 记录 34 项通过，新增模型、训练、根调用和私有 tensor 读取均为 0。它说明源码/标量回放条件成立，不能计作自然媒体训练通过。

运行入口仍为冻结树中的 `research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/qualify_training.py`。解释器、私有输入位置和结果位置由独立 runtime 执行回执绑定；执行前后再次核验所有源和 14 个输入。只有实际回执可填入新的更新数、NDU、MSE、耗时与失败结论。

本实验仍只覆盖两种原数值重建模型及有限完整分布训练。它不证明全模态 foundation model 优势、自然内容生成验收、控制 HJB 的全局最优、真实工具 owner 接线或完整 hepta/HIA 产品采用。
