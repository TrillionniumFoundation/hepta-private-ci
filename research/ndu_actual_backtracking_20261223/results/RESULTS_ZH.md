# 实际质量回溯：三个固定候选的真实执行结果

日期：2026-12-23（America/New_York）。本轮从同一个原 before checkpoint 和同一个已保存梯度出发，完成三个预先固定步长的真实输出评估。按“大步长优先、首个通过即接受”的冻结规则，选中 **step_1_128，步长 0.0078125**。最大候选虽然提高了总 CE，但音频和视频质量期望下降，因而被预先固定的单模态保护门拒绝。三档结果均完整保留，未覆盖原 before、原失败结果，也未部署所选 checkpoint。[选择原件](producer/SELECTION.json)

独立 saved-only reader 已从保存字节复核三个参数更新及 24 棵实际输出树，输出 PASS，并复得同一选择；它没有运行模型、encoder、ODE/head、梯度或梯度范数。原 before 的 codec 质量沿用此前已绑定的独立审计，本次独立重算的是新增 24 棵树的实际 codec 质量。详细范围与数值证据见[独立审计结果](../../ndu_actual_backtrack_saved_audit_20261223/results/RESULTS_ZH.md)及[原始 SUMMARY](../../ndu_actual_backtrack_saved_audit_20261223/results/SUMMARY.json)。

## 冻结的方法与接受门

三个候选的真实步长分别是原 0.125 的 1/4、1/16、1/64，即 0.03125、0.0078125、0.001953125。每个候选独立使用原 before 的 22 块参数和原 recursive gradient 的 18 块参数，逐坐标执行原合同的 binary64 乘法、binary64 加法、原 box clamp、原 dtype cast。没有将两个 checkpoint 插值，也没有把前一候选作为后一候选的起点；未参与梯度的 4 块继续保留原字节。原 norm 与 step 的合同保持不变，本轮不重新求梯度或 norm。[冻结协议](../PROTOCOL.json)

每档先完成固定训练输入 context 08–15 的全部 8 棵 actual-feedback/count16 树，再读取该档的评分目标。生成器只使用已保存的输入/features；评分使用原目标、原 codec 和相同研究价格。每棵树保存 73 个末端质量记录和完整分支概率；三个候选合计 24 棵树、1,824 个实际 payload、1,752 个叶端评分、216 个 policy 节点和 1,944 条物理边。没有重跑 encoder、原 baseline forward、soft proxy、64 个交叉目标配对或额外候选。[运行计数原件](producer/integration/SUMMARY.json)

每个叶端的联合质量沿用原定义：

\[
G(q)=\frac18\sum_{m=1}^{4}q_m+\frac12\min_m q_m,
\qquad r=G(q)-\mathrm{fee}.
\]

对每个 context，以完整有限支持计算风险参数为 1 的 certainty equivalent：

\[
\mathrm{CE}(x)=-\log\sum_{\ell}p(\ell\mid x)
                         \exp\!\left[-r(x,\ell)\right],
\qquad
\overline{\mathrm{CE}}=\frac18\sum_{x=8}^{15}\mathrm{CE}(x).
\]

接受门检查的是此处的 **mean conditional CE**；另外保留 pooled CE，后者不参与选档。CE 使用稳定 binary64 算法并保留完整 F64 word。CE 差门比较这些已表示 F64 数的精确有理数之差；1e-6 是预先固定的工程余量，不是统计置信区间，也不是实数 CE 的外包误差界。G、四个 q、费用与概率期望使用精确有理数。[实现](../backtrack_common.py)

三个候选全部完成后，按固定的大到小顺序检查：

- mean conditional actual CE 比 before 至少提高 1e-6；
- 8 个 context 上的平均联合质量期望 E[G] 不下降；
- text、image、audio、video 四项平均质量期望 E[q_m] 各自不下降；
- all_payloads_valid_probability 精确等于 1；
- text_valid_nonempty_probability 也精确等于 1。

这些是工程接受条件，不是 NDU 定义本身。质量门比较的是固定 cohort 的平均期望，不是对每个 context 的每项指标作单独单调保证。若全三档完整而均不通过，保留原 before；任何异常或缺失记为 incomplete，不能伪装成 none-pass。本轮全三档完整，实际选择发生在全部候选完成之后；外层原生终态与完整保全随后单独核验。

## 完整候选结果

下表为显示用小数；精确分数、F64 words 及每个 context 的结果保留在链接的原始 JSON。

| 参数点 | 实际步长 | mean conditional actual CE | 比 before 的 CE 增量 | E[G] | 预定门 |
|---|---:|---:|---:|---:|---|
| [原 before](producer/baseline/AGGREGATE.json) | 0 | 0.28382115459328755 | — | 0.48708066514078524 | 基准 |
| [step_1_32](producer/candidates/step_1_32/AGGREGATE.json) | 0.03125 | 0.28905906726934033 | +0.0052379126760527805 | 0.4872352072839837 | 拒绝：audio、video q 下降 |
| [step_1_128](producer/candidates/step_1_128/AGGREGATE.json) | 0.0078125 | 0.2912748883974565 | +0.007453733804168972 | 0.4894656929763229 | 通过，按 first-pass 选中 |
| [step_1_512](producer/candidates/step_1_512/AGGREGATE.json) | 0.001953125 | 0.2910185541369616 | +0.0071973995436740434 | 0.4892176400111614 | 通过，完整保留 |

选择规则没有事后改成“CE 最大者”。本轮中间步的 CE 恰好也最高，这不改变预先固定的选择规则。

四模态质量的变化显示了保护门实际起到的作用：

| 候选 | ΔE[q_text] | ΔE[q_image] | ΔE[q_audio] | ΔE[q_video] |
|---|---:|---:|---:|---:|
| step_1_32 | +2.4724624333999335e-4 | +7.091985670982164e-7 | **−8.303135631307963e-8** | **−5.202383226910173e-7** |
| step_1_128 | +3.8158212230477856e-3 | +8.090221009528837e-7 | +4.300406526627936e-9 | +3.032465554285887e-7 |
| step_1_512 | +3.4190927074227856e-3 | +5.2398922167480655e-8 | +2.4452048787172604e-8 | +2.5857492515586453e-7 |

最大步的两项下降虽小，但 q 门规定精确非下降，因此必须拒绝；没有在看到结果后加容差。中间步通过的最小模态增量也很小，只能按当前原始 codec 质量定义解读，不能称为听感、视觉语义或外部任务能力的大幅提升。三档的有效 payload 概率与非空有效文本概率均精确为 1。[完整门原件](producer/SELECTION.json)

选中 checkpoint 的原始参数文件为 3,309,076 B，SHA256 为
399b51aa93f064281326a0227d8e35c8a51bd04df9a8139f4e58ad17a8a5950e。
原件位于保全科学 ZIP 的 science/candidates/step_1_128/parameters.words，没有把这次研究选择部署到既有模型。

## 如何解释这次改善

这一步处理了“按已保存方向更新后，实际有限输出评分退化时如何决定是否接受”的具体问题：使用完整实际输出评估和明确的拒绝规则，在有限候选中得到一个通过全部预定门的更新。它没有证明原 soft proxy 梯度处处等于实际 codec 目标的梯度，也没有证明任意足够小步长必定通过。

不能把全部 CE 增量直接归于 payload 改善。独立 reader 记录三候选全部 216 个 policy 节点的 count 向量均为 [3,3,3,3,4]；相较原 before，终止与深度分布也发生了变化。三候选的期望研究费用均为 201/1024 = 0.1962890625，原 before 为 13191/65536 = 0.2012786865234375；显式 STOP 概率从 87/256 变为 7/16，期望 refinement depth 从 377/256 变为 21/16。[before 原件](producer/baseline/AGGREGATE.json)、[候选原件](producer/candidates/step_1_128/AGGREGATE.json)、[独立节点统计](../../ndu_actual_backtrack_saved_audit_20261223/results/SUMMARY.json)

同 law 的旧保存路径表比较和其精确适用范围，随[独立审计报告](../../ndu_actual_backtrack_saved_audit_20261223/results/RESULTS_ZH.md)另行交付。这类混合表比较是已保存路径上的有限表重加权，不表示把原 NN actor 放到另一套物理状态重新 forward，也不是参数的因果分解。

费用采用与原实验相同的研究价格。此次为了决定是否接受而枚举三档、保存所有分支及独立审计的额外实现成本，没有计入每条生成路径的 fee，也没有将其作为实际服务价格进行测量。当前完整树只覆盖固定的 8 个训练输入；没有 held-out 验证、paired contrast、新语义能力、连续控制全局最优或大规模全模态泛化结论。

## 真实执行、环境与保全

本轮只发起 **1 次 Colab 科学提交**，运行 3 个固定候选。provider 原生终态为 succeeded、exit code 0，submit_attempts 为 1，科学进程组已停止。科学子进程开始到结束为约 57.5094 秒；entry 总耗时约 56.2229 秒，包含导入、读写与保全，不能当纯训练吞吐。分配、传输和绑定等待时间单独留在原生记录中，不冒称模型计算时间。[执行摘要](NATIVE_EXECUTION.json)

每个候选的 producer 总耗时约为 14.4715、13.9720、14.1019 秒，包含生成、评分和写出。原 before_summary_seconds = 43.42754487900004 是 adapter 到该赋值位置的累计时长，**不是独立计算 baseline summary 的耗时**；原字段及原值均保留。[时间原件](producer/integration/TIMINGS.json)

新旧受控环境的冻结关键数值接口一致：Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0、torch 2.14.1+cpu，torch 线程与 interop 线程各为 1；所核模块入口文件 SHA 也一致。运行前后的环境比较均无差异，但不据此声称完整编译库或硬件一致。原 baseline 的 mean conditional 与 pooled CE 两个 F64 word 分别为 47083934202ad23f、a0f8be63ff1ed23f，均按冻结门精确匹配，没有放宽容差或补跑 baseline forward。[环境比较原件](producer/environment/ENVIRONMENT_COMPARISON_BEFORE.json)

完整科学归档为 **28,515,676 B**，SHA256
6e7ea4b6ae1ba3f056888ebb3d3ee24d1a212584ef5367ac7218d9fd752fd639，
包含 1,950 个成员、46,021,857 原始字节，其中 1,890 件科学文件。24 个分卷、index/status、两份自动 attestation 及完整 stdout/stderr 共 30 件原件，合计 28,531,015 B。完整命名空间、ZIP CRC、每个成员 SHA、三输入执行前后绑定与两份保全副本均通过；正式 collect 后的 28 件 artifact 与 2 个 log 也逐字节核对一致。[归档摘要](ARCHIVE_RECEIPT.json)

两份科学原件副本和操作元数据包镜像均在同一 ROG 主机，不能称为两个独立故障域。操作包另外保存完整 GO、plan、输入包装顺序差异、execute/native/fetch/collect/release、瞬态 inspect BUSY 与只读观察原文。预构建输入 ZIP 7e107… 与 router 实际包装 ab209… 的四个成员原字节和属性完全相同，区别仅为容器顺序与 offsets；二者按各自身份保留，重建文件不冒充 provider 原件。

完成正式收件后，只释放本次 owned runtime/kernel，release_submit_attempts 为 1。producer 的原始 selection_status 仍写着生成时的“等待外层原生终态及完整保全”；这些原始文件没有被事后改写，外层完成状态由本目录的独立执行与保全回执给出。

## 对后续训练与推理实现的含义

可复用的结果是一个明确的有界更新事务：冻结候选、重建参数、完整生成、隔离评分、检查实际质量门、保存所有结果、选择首个通过者；异常保留 incomplete 状态和原 before。HIA 可承载这些阶段、输入身份、完整性条件和接受/拒绝状态，使外部调度与证明材料使用同一合同。HIA 本身不能替代实际 codec 评分、独立数值检查或新状态上的泛化证据。

更大模型仍需要处理有限树之外的评估规模、真实语义质量目标、训练与验证隔离、encoder 联合学习和长期动态控制等问题。本轮证明的是这套固定三候选事务在当前有限实际生成系统中完成并通过了审计；它为继续推进训练方式提供可核验的接受机制，没有把剩余研究问题宣布为已解决。
