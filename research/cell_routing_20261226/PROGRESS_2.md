# 两仓进入在线训练和计量阶段了吗

[首轮盘点](AUDIT.md) · [最初 54 次动态复核](PROGRESS.md) · [Hepta 源码](HEPTA_SOURCES.md) · [Chain 源码](CHAIN_SOURCES.md) · [本分支实验索引](README.md)

**固定表示的小型读出可以在授权后更新和撤回。实际模型改善、多个改动联合采用、用户消费和 PoN 资格需要各自的证据。** 看到同一仓库内有这些模块，仍无法证明同一次任务已经走完全程。以下把别的分支报告的结果同本分支直接执行的实验分开。

## 12 月 27 日 05:56 至 05:58 UTC 的分支清点

[记录与摘要](branch_inventory105.json)按分支名排序，每行分支名、水平制表符、40 位提交和 LF，取 UTF-8 的 SHA-256。与首轮相比，新增和移动包含本项目自己的独立研究分支。分页期间引用可能继续移动。只在每个分支名唯一时计数，不能当成原子快照或逐个分支全部验收。

| 仓库 | 分支数 / 不同头 | 新增 / 消失 / 原名移动 | main / 文件路径 |
|---|---:|---:|---|
| Hepta | 5,914 / 5,910 | 9 / 0 / 12 | [fa24ba17](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fa24ba17912cf340026b16662e2a3682af198858) / 20,849 |
| Chain | 434 / 432 | 5 / 0 / 4 | [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) / 41,872 |

最初对 Hepta 六类源码和文档的对象核对覆盖 11,275 个路径，Chain 的模块复查覆盖 18 个模块、39 项操作和 259 处符号绑定。主线全树按路径、对象和增量跟踪。以下依据研究目标进行内容审阅。源码词形命中不说明运行时必达，也没有把所有历史文件逐行审读。

## 主线新增证据

从 0767cb07 到 [731ae66e](main_files55.json)，119 个新增、1 个修改，共 966,449 字节。从这里到 [fa24ba17](main_files57.json)，76 个新增、3 个修改，共 564,586 字节。分别读回全部 120 和 79 项，按 Git blob 比较。这里按变更次数统计，改两次的路径计两次。两批均位于 WSP 研究目录。Chain main 与首轮相同。两仓的研究结果不能越过原生产开关。

- [第四批](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/731ae66ebe30e5b4591a149c1204d91d143eb571/research/wsp_continuation_20261226_29b5/FOURTH_BATCH_FINDINGS.zh.md)在 512 对新世界的两个环境律上报告，加入分布守卫后的 Direct 在独立律的经验 J 增加约 0.00446，但原先锁定的 42 个总体联合置信条件没有一个通过。其后的正下界依赖模型环境律的结构证明，不能外推到任意真实用户。
- [第五批](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/FIFTH_BATCH_FINDINGS.zh.md)给历史 Laya 的父子各自相同校准预算，32 条输入 Brier 改善从约 0.000700 缩至约 0.000000202，两者都命中 9 条。必须先把父模型也校准好，才能解释增量。另一项 E6 的 17 个参数修复在旧训练环境 J 增加约 0.000174。
- [第六批](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/SIXTH_BATCH_FINDINGS.zh.md)的同半径 49 参数直接解和 Adam 均改善代理而降低完整 J，分别约 −0.002474、−0.002393。全 MLP 的 4,324 参数 Adam 修复七项目标动作但破坏 21 个受保护动作。Q46 与 Belief17 改不同参数行，联合后却产生额外 26 个动作变化、九个新可达状态，23 个世界有交互。J 上升约 0.000195，均值下降约 0.000593，违反采用条件。因此必须在最终合并状态重放后继任务，不能只比较两个补丁的范数或各自独立的验收。

## 候选分支和执行情况

[55](checks55.json) · [56](checks56.json) · [57](checks57.json) · [58](checks58.json) · [59](checks59.json)。每轮按 PR 的实际头读取检查及 workflow，数量是不同口径，不能相加。下述研究数值来自相应分支公开报告，未重新训练其完整生成器。

- Hepta #8806 的[第 452 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cac0feac43b44a59ddf8816d1a58485305353564/experiments/multimodal_output_portfolio/PROGRESS_452_ZH.md)报告两个预定方向的梯度通过差分，原硬输出没有改善。[第 453 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b8025d046da637a8756090a8245608a82dea082/experiments/multimodal_output_portfolio/PROGRESS_453_ZH.md)将两行已用于训练的文字质量分别从 3/5 和 9/14 提到 1。相同共享头的递归效用为 0.835703，静态立即输出为 0.970968，递归少约 0.135265。动态优于旧静态不能推出优于新静态。
- [第 454 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99d375bc909b2f416d0463ec96a757052e8dcf0a/experiments/multimodal_output_portfolio/PROGRESS_454_ZH.md)为合并提交。另对 7b8025d0 和 99d375bc 的树递归比对，230 个树比较、1,386 个相对第一父的变动路径，第二父为 731ae66e。不能用单页文件数估计整个合并范围。[第 455 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e8e32736b879f4a5d1db4bb52f95a44b1deb0ed/experiments/multimodal_output_portfolio/PROGRESS_455_ZH.md)又纳入 fa24ba17。它给出固定状态、概率和成本下统一改进向根传播的条件。实际 Runtime 在模型调用前因宿主没有带入原作业绑定而退出，不能计入模型运行成功。
- [#8809 的最新一段变更](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/e2afb5b21debef7a55479b6721a53965f5893feb...e56fd240b86d6843db9f23e3bf8eb4aeb8d42719)有 4 个文件，和旧的七个容量及依赖输入、43 个格式修订文件都无交集。更早的增量有交集。[格式分支](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b85b77869be476cd04ffe79562946142256a0acd)只是针对先前的提交，不应直接套在现版本。第 59 次复核中该 PR 有 89 项排队，#8806 有 11 项排队。#8811 和 #8795 分别有 5、4 项失败。Chain #1107 有 33 项失败，#1118 为 3 项通过、3 项排队、1 项 CodeQL 失败。不从状态名推断故障原因。
- [另一组 Hepta 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/34740a74277f7e9cd958cd2749fc2fc17315af89/research/cell_utility/circuit_transfer/INDEX.md)和[其 Chain 复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/README.md)已延伸到多语菜单。其八条边完成 1,028，固定八边 1,020，全连 1,043，退出后仍有子集退步。训练条件、接收者和面板不同，不与本分支的[四边比较](MASSIVE_RESIDUAL.md)加总。

本分支的[观察与撤回](MASSIVE_ONLINE.md)、[匹配比较](MASSIVE_MATCH.md)、[增长分解](MASSIVE_GROWTH.md)和[独立记账复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c7903de7150ecf779767c6e9f073b84289f29779/qualification/cell-routing-20261226/ARRIVAL.md)保留了失败结果。真实第三方用户的持续授权、独立终局、发布后消费与撤回后停用没有被这些公开模拟替代。

## 12 月 27 日 06:23 UTC，新增九臂留出与代理目标精度

[第 60 次](checks60.json)主线未变，[第 61 次](checks61.json)时 Hepta 发布 [d48fa0cc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa)。[92 份变动](main_files61.json)包含 89 份新增、3 份修改，完整 944,213 字节与 Git blob 匹配。主线文件数从 20,849 增至 20,938。Chain main 不变。#1118 此时一次 workflow 成功，但按提交查询仍有一项 CodeQL 失败、六项成功，两个范围不同。

[第七批报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/research/wsp_continuation_20261226_29b5/SEVENTH_BATCH_FINDINGS.zh.md)在 512 对新世界上测试九个冻结候选。这里独立执行[只读复算](wsp_nine_recheck.py)，绑定四份原始公开 JSON，另算[摘要](wsp_nine_recheck.json)。

- 对各臂真实 Actor 调用计数求和得 68,515。1,024 个世界乘两种环境律乘九臂等于 18,432 个条件分布。把保存的有理端点逐项代入 J=mean−risk/4−calls/100，核对 18 个 pooled 目标及 104 个有方向的经验分差区间。
- 36 个定向比较、两种环境律、三组样本组成 216 个不同的条件记录。按公开的有限样本下界，四个指标各自达到非负下界的比较数均为零，联合也为零。配对的独立观察数仍是 512。只检查了公开下界和比较范围，没有从逐世界原始样本重新估计统计量、证明采样独立或再次训练候选。
- 独立环境律的经验 J 增加量约为解析停止侧别 0.020716、全 MLP Adam 0.008070、同半径 49 维直接解 0.004612、同头 Adam 0.004268。只改停止侧别的对照没有改权重。B17、直接组合和固定 B17 的联合 QP 分别为 −0.005879、−0.001105 和 −0.006762。原训练表现和完整样本的描述值都不足以保证迁移。
- [约束二次解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/research/wsp_continuation_20261226_29b5/soft_objective/SOFT_OBJECTIVE_GLOBAL_GAP.zh.md)的已存有理数能精确复现两种目标、差值、原始与对偶界之差以及乘子残差界。直接解的全局软目标差小于 5.52×10⁻¹⁶，原 Actor 仍报告 17 处受保护动作变化。增加相同目标的求解精度不能保证这 17 处都保持原状。需要显式动作约束、合并后的完整轨迹和可拒绝候选。这里只验证已发表的量之间的算术，没有私有隐藏激活可用来重建 Gram 矩阵。

Hepta #8806 在[第 456 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/399de25d32f0a66d6cfc26c571f4feb060150fdc/experiments/multimodal_output_portfolio/PROGRESS_456_ZH.md)给出 11,211 项输出审查，修复后准入核查了 36 份输入，科学模型调用零次。[第 458 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8268e0219bc6d11900a5fbf3bc64f2854856b20e/experiments/multimodal_output_portfolio/PROGRESS_458_ZH.md)记录了两项后续故障。Runtime V2 因嵌套 owner 计量拒绝，V3 修复需另做执行核对。另一文本模块完成了 1,208 个具名调用，但读回阶段在 2 GiB 地址空间上限下超出内存，原任务仍为失败。修复后的数学证明只适用于保存的数值所定义的实数递归模型，不能把它当成所有浮点运算的累计保证。另一个[本地学习分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/63d95dfa3a999f07250c0d52e0366defa239b8b3/research/cell_utility/circuit_transfer/PROTECTED_VALUE.md)给出跨三批统一预算和最强联盟要求的 44.09% 覆盖上限，允许一次退出为 14.93%，采用的读出和预算不同。

在固定 d48fa0cc 的 Hepta 工作树根目录为 H 的条件下，可从本目录运行下列核对。

~~~sh
python3 -B wsp_nine_recheck.py "$H" | cmp - wsp_nine_recheck.json
~~~

## 12 月 27 日 06:38 至 06:53 UTC，双仓和可比计时

[第 62 次](checks62.json)与[第 63 次](checks63.json)复查，两仓 main 仍为 d48fa0cc 与 660e56dd。06:42 UTC [再次分页](branch_inventory108.json)，Hepta 有 5,914 个分支、5,910 个不同头，Chain 有 434 个分支、432 个不同头。启用独立研究分支后继续移动的头也包括本分支。Hepta 主线此时有 20,938 个路径，Chain 有 41,872 个。没有把分页期间的不同返回混成某一瞬间的原子快照。

- [#8809 两个提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/e56fd240b86d6843db9f23e3bf8eb4aeb8d42719...f3a31665a8c64f0172b00bad675454dc242d3a51)的常规对比截在 300 项。按提交重新分页得 6 和 608 个路径，两次分别核对文件去重与增删行总数，合计 614 个不同路径。[逐树复查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3a31665a8c64f0172b00bad675454dc242d3a51)的 [50 份关键对象](candidate_8809_refresh.json)表明，相对 f83159b4，七个[容量与依赖检查](candidate_8809.py)输入均相同。早前的 43 个格式修正文件中有 39 个仍为原文件，4 个已被独立修改，无一与整个对应修订文件逐字相同。只说明文件级相等关系，不能据此断定格式错误仍有 43 个。当前 87 项检查排队。
- [#8806 第 460 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fc1a955b6db0bcaa61d4c690c3c1303df98d7d3/experiments/multimodal_output_portfolio/PROGRESS_460_ZH.md)对原任务失败后的存档完成独立只读恢复。原 V2 仍记录内存错误。已存的同一共享 T 静态 NDU 为 0.956939、动态为 0.877258。原 Direct 求解在候选越过严格参数界后退回零，不能作为同容量的有效 Direct 对照。固定树上继续动作相对立即输出有上界，最小停止优势约 0.064026，只适用于那两个已知开发输入和固定树。当前九项检查排队。
- Hepta #8811、#8795 仍分别有 5、4 个失败检查。Chain #1107、#1118 分别有 33、1 个失败检查。后者的一个成功工作流不消除另报的 CodeQL 失败。这些都是候选提交上的状态，未将其归于这里的研究脚本。
- 相邻研究把[带符号损失梯度与直接更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47bc8ab0f33839b68be7cb86541b41c37877c9fc/research/cell_utility/circuit_transfer/CACHED_GRADIENT.md)放在同一逆矩阵和投影缓存上。读取[原始 30 对纳秒数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47bc8ab0f33839b68be7cb86541b41c37877c9fc/research/cell_utility/circuit_transfer/cached_gradient.json)，核对 blob 后[另算中位数、次序和范围](cached_gradient_recheck.json)。同一条 260 事件路径，直接法 32.710021 ms，反传 32.9562085 ms。以同一对反传用时除直接法用时，30 个比值中位数 1.006832，范围 0.972497 至 1.035435。直接法较快 21 次，没有一对达到 1.10 倍，亦没有达到 27 次的预定要求。相邻分支报告 228 次有效变动后各在 7,122 行上动作相同。计时统计在此独立重算，未把相邻分支的运行当成本分支新跑的 30 次。
