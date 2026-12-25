> 此公开文本中的原件、清单与恢复范围位于 ARCHIVE.json 所指的 Library 归档；原完整 AUDIT.json 的缺件仍明确保留。

# NDU portfolio-risk 分支 dae7559 增量独立审阅

## 结论与版本边界

固定审阅提交为 `dae7559148c669a03c97645652d1a7fff97aca63`，目录为 `research/ndu_portfolio_risk_20261221`。本次新增材料补上了此前固定 `8848167f77e633351d9aaa0ed61a5ebe49e55546` 审阅时尚未存在的分层训练结果、完整复现入口及保存模型的 NumPy 前向复核。旧报告仍描述当时版本，不据此否定此次已经补齐的材料。

**可以整合的实质进展，是一次保留全部负结果的采样方法检验，以及更完整的原件恢复与前向一致性检查。它没有证明分层法训练效果更好。** 新增六个 fit 中，分层法在三个种子的最终随机策略 CE5 上都低于同抽样数 IID 对照；其初始单个梯度坐标方差虽降低约 33.84%，这一局部性质并未转化为更高的最终目标。

文中“24 fit”是四轮累计训练：旧 18 个加新 6 个。新增的 NumPy 工作是对这些**既有保存模型**进行前向计算复核，不是重新训练 24 个模型，也没有重新验证 optimizer、训练轨迹、梯度或 RNG。神经前向另写实现，但仍复用原来的概率组装、CE 和嵌套递归辅助函数，独立性应按这个范围表述。[R1–R5]

本审阅者没有运行上述研究的训练、模型、NumPy 复核器、资格测试或原件恢复器，也没有打开任何参数或样本数组。实际运行的唯一类程序是本审阅目录的标准库保存记录检查：27 个固定源码/文档/JSON/日志文件的身份、AST、公开记录之间的算术与计数核对。最终该检查真实退出 0，完成 1,873 项检查；其一次先前失败及修正保留在 `reviewer_preparation_history/`。失败来自审阅器对三个沿用历史 URL 的记录过度要求，随后用此前已取回的固定 dae 同 blob 响应补足绑定；科学源码和结果未变。

### 执行器中断后的证据缺件

记录检查通过之后，本地执行器再次离线并清空 `/tmp`；原完整 `AUDIT.json` 尚未返回工具上下文，因此本次确有这一缺件。已抢救到 ROG 并恢复到工作区的，是 27 个固定版本原件、审阅程序、实际退出 0 的原工具响应、报告及复制收据。我们没有重新运行检查来制造替代的原始 AUDIT，也不把恢复后的集合称为原目录全量完整。数值与计数结论具有已发生的真实工具终态及固定输入依据；逐检查机器报告原件的缺失边界由 `RECOVERY_SCOPE.json` 明确保留。

## 一、累计训练和新实验到底做了什么

| 轮次 | fit 数 | 模型更新 | 额外 critic-only 更新 | 实质内容 |
|---|---:|---:|---:|---|
| pilot_v2 | 9 | 540 | 0 | affine、entropic、OCE 三种目标/估计方式 |
| followup_v1 | 6 | 360 | 600 | oracle OCE 与 MSE 预热 critic |
| calibration_v1 | 3 | 180 | 600 | 针对风险目标差额的 critic 校准 |
| stratified_v1 | 6 | 360 | 0 | IID 五次抽样与五路线族各一次抽样 |
| 累计 | **24** | **1,440** | **1,200** | 同一 512 行训练子集上的机制诊断 |

每个新 fit 运行 60 步、batch 32，使用五次抽样；三个随机种子为 4103、5207、6301。生成器与控制器都从同一旧 1103 初始模型开始。三个种子改变批次和抽样，不等价于三个独立数据集或三个独立模型初始化。两臂按种子使用相同训练批次，但不同抽样机制不会产生相同选中路径，不能称为逐路径共同随机数对照。[R2,R3]

`updates.jsonl` 的 360 行记录与六个 fit 的 60 步序列、全部路线抽样计数一致。每步 160 个选择、每 fit 9,600 个选择，新增合计 57,600。分层臂每步五个路线族均为 32 个选择；IID 臂允许极低概率的 I/IT 路线未被抽中。保存结果报告各 fit 的 18 个模型参数数组均改变，18 个 Adam 参数时钟均为 60；本次仅核对这些保存记录，没有从 optimizer 数组重算训练历史。

这里仍然构造完整 320 叶联合生成图并执行反向传播，且 oracle critic 来自当前完整概率律。五次抽样只控制梯度估计使用的叶，不表示只执行五条神经生成路径。因此它尚未闭合实际选中路径训练的计算成本问题。报告中的约 4.531 秒是原 runner 内部训练、诊断和保存的计时，不包含此前资格与父结果重载，也不是大模型端到端推理延迟。

最早 pilot_v1 在训练前的 K1 资格检查失败、更新为零。该失败源码被保留，后续修改允许 K1 的零基线；它没有被混入 24 个已完成 fit 的更新计数。[R1,R4]

## 二、分层梯度的数学范围

对一个固定输入，令完整轨迹概率为 \(p_\xi(\tau)\)，收益为 \(R_\xi(\tau)\)，风险参数为 \(\gamma>0\)。固定、停止梯度的 critic \(c\) 下，设

\[
w(\tau)=e^{-\gamma(R_\xi(\tau)-c)},\qquad
g(\tau)=w\nabla_\xi R_\xi(\tau)
+\frac{1-w}{\gamma}\nabla_\xi\log p_\xi(\tau).
\]

在有限支持、概率可微、相关量有限的条件下，\(\mathbb E_p[g]\) 给出固定 critic 的 OCE 模型偏导。若 \(c\) 恰为当前 CE 并在求导时固定，该方向等于 CE 梯度；若 \(c\) 是近似 critic，则一般仍需校准与方向误差分析，不能自动推广为真实 CE 的优化保证。

将轨迹分为五个不交路线族 \(F_f\)，令 \(P_f=\sum_{\tau\in F_f}p(\tau)\)。每族从条件分布 \(p/P_f\) 抽一个样本，使用

\[
\widehat g=\sum_f \operatorname{stopgrad}(P_f)\,g(\tau_f).
\]

该估计保留完整联合概率的 score，族概率只作为停止梯度的抽样权重。这样族选择的概率导数已经在完整 score 中出现一次；若再把外层权重当普通可导因子，会加入不属于该估计式的额外项。代码对路径收益使用 live 图，对重要系数和族权重停止梯度，与这一定义一致。[R6]

对单个梯度坐标、各族条件独立抽样时，分层方差为 \(\sum_f P_f^2\operatorname{Var}(g\mid F_f)\)，而相同 \(F\) 次 IID 抽样均值的方差为 \(\operatorname{Var}(g)/F\)。前者不普遍更小：高概率、高条件方差族可能在每族固定一次的规则下被分配过少样本。新增测试源码保留这种反例，也检查共享概率/收益参数、critic 偏导和抽样频率。零质量族使用零权重的占位选择避免 \(\log 0\)；这些测试不建立任意参数变化下支持边界的可微性定理。

在所读源码和适用范围内，没有发现分层加权或完整 score 重复计数的确定错误。但无偏性是目标偏导和抽样分布的局部陈述，不能单独推出有限步 Adam 提升或最终策略优越。

## 三、保留负结果，而非把初始方差指标当训练成功

| 种子 | IID 最终随机 CE5 | 分层最终随机 CE5 | 分层减 IID |
|---|---:|---:|---:|
| 4103 | 0.6230321502967873 | 0.6199324181526780 | −0.0030997321441093 |
| 5207 | 0.6190773991347429 | 0.6167524165518920 | −0.0023249825828509 |
| 6301 | 0.6261079444016737 | 0.6188458904486329 | −0.0072620539530408 |
| 三种子均值 | 0.6227391646110679 | 0.6185102417177343 | **−0.00422892289333369** |

随机 CE0 均值也从 IID 的 0.7827110965756280 下降到分层的 0.7796360056767296。控制器改用 greedy 后，CE5 均值分别为 0.6277914787886781 与 0.6228919229185328；这里 greedy 仅固定控制器动作，token 生成仍按概率律积分，不能称为整条输出确定化。[R2]

初始诊断只针对 32 个输入、共享 STOP 偏置 `beta[0]` 一个坐标：

- IID 五抽样的 batch 均值梯度方差：0.00046308432140153023。
- 五族分层对应方差：0.0003063852853649949。
- 方差比：0.6616187834598161；32 个输入中 23 个较低。
- 完整模型梯度协方差未测量。

共享 STOP 偏置在所有实际决策节点出现，解析 score 包含后续 STOP 的贡献，源码没有只计算根节点。上述诊断支持这一个初始坐标的方差降低；训练负结果支持“局部方差减少不保证该固定训练流程获得更高 CE5”。它不能把失败唯一归因于 Adam，也不能证明所有分层方式都劣于 IID。风险校准与此次分层后续试验都是观察早期结果后选定的机制研究，仍需保留适应性探索的范围。[R1,R2,R6]

## 四、NumPy 前向复核与可恢复性补齐了哪些证据

保存的 `NUMPY_FORWARD_VERIFY.json` 覆盖四轮全部 24 个 fit。独立神经前向实现分别重建 encoder、生成头、精修器、控制器和可用 critic，检查初始/最终标量；但概率组合、嵌套递归及 CE 仍共用现有辅助模块。

本审阅从四份原 RESULT 的标量记录交叉检查了 258 个初始/最终比较项：报告中的 recorded 值与原结果一致，差值与保存的 numpy 值之差一致，最大值汇总一致。保存报告的最大指标差为 \(2.220446049250313\times10^{-16}\)，平坦与嵌套值最大差和概率质量和最大差均为 \(7.771561172376096\times10^{-16}\)，所用数值门槛为 \(5\times10^{-12}\)。这是**报告之间的独立算术核对**，不替代我们实际运行第三套模型前向。[R5]

复核明确没有覆盖 optimizer、每步更新、RNG、梯度、中间 critic 校准模型或方差诊断。初始 critic 只验证其零末层权重与 −1 偏置所隐含的常数输出，不独立验证初始隐藏层。公开记录还保留了第一次只读前向复核被执行器重连中断、尚未写报告，随后确认无存活进程/输出后重新执行的经过；不能将这一历史描述成全部首次成功。

`repro/` 新增五个冻结 runner 和四个原始训练压缩档的身份清单，恢复器以 AST 提取字面 base64、检查成员名称和 SHA 后恢复资料，不执行压缩档中的 Python。公开恢复记录报告九个输入工件和八个父输入核验通过，并完成四个新目录恢复；这是完整性与可恢复性检查，不是训练重现。[R4]

本审阅只取得其中分层 runner 的字节，并静态解码其源代码 ZIP：其 bundle SHA、内部清单以及当前分层目标、训练器、协议和测试源码逐字节一致；没有参数数组。四个大型训练压缩档本次未下载或逐成员独立验证，不能把公开作者的恢复结果写成本审阅者完成的全档复验。此前只保存最终权重的 pilot_v2 仍缺完整 Adam/RNG；后续轮次保留更多状态，但尚无成功从断点续训并重现轨迹的实测结论。

## 五、与原 affine NDU 和全模态目标的关系

原仿射 NDU 的 driver \(r-\delta Y\) 对应折扣期望控制。这里的 entropic CE/OCE 在 \(\gamma>0\) 时引入风险偏好，是目标的明确扩展；它不是给原期望目标换一种计算形式。即便在有限联合概率图上能精确计算平坦 CE 与嵌套值，也还需要给定状态充分性、动态一致性、折扣和收益定义，才能把同一目标放入完整的生成控制问题。

可直接整合的内容包括：联合生成参数与策略参数的 pathwise/score 责任区分；critic 误差可改变共享参数方向的反例；五族条件抽样的无偏性条件与方差反例；对所有尝试、负结果和已有端点的可恢复记录。它们比“风险更小所以一定训练更好”更精确，也有助于确定后续何处需要完整概率律、何处允许采样。

尚未闭合的主要距离是：

1. **实际只执行选中路径的训练。** 当前 OCE 新试验仍枚举 320 叶并反向传播，且使用完整 CE oracle。它与另一条已独立推进的 selected-path 科学实现应按各自固定源、数据与费用分别比较，不能拼接成一个已完成的实验。
2. **可学习 critic 的校准与完整梯度尺度。** 当前单坐标方差、有限输入上的 critic gap 不等于全模型梯度协方差界，更不等于全状态 Q 校准。真实运行中的校准费用也要计入。
3. **独立数据和高容量多模态骨干。** 这些结果只来自同 512 行 digits 训练子集，包含 token 与小图像的联合有限生成模型；没有声音、视频或实际全模态大模型训练证据。
4. **全成本部署与原生实现。** Linear MAC、训练内计时、HIA 个别旧控制器资格和大模型实测吞吐属于不同口径。新训练权重没有自动继承旧 HIA 权重的数值资格，云资源早期零 ready 的记录也不能代表当前资源状态。
5. **最优性与产品集成。** 有限模型和规定策略类中的精确计算不能推出外层神经参数或真实全模态系统的全局最优。此次 main 更新和研究分支材料不是生产全流程接线或 GitHub required gates 已通过的证明。

## 六、固定来源与交付范围

以下均以本次固定提交引用；27 个已恢复文件的 SHA256 及 Git blob 身份见 `SOURCE_INVENTORY.json`，ROG 已持久留存的 38 个 payload 身份见 `RETENTION_MANIFEST.json`；原完整 AUDIT 的缺件说明见 `RECOVERY_SCOPE.json`。

- [R1 TRAINING_SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/results/TRAINING_SUMMARY.json)
- [R2 分层 RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/results/stratified_v1/RESULT.json)，SHA256 `3008b24d73796635391efbb7acb6ea1c5cd30ae7fd29b4891e39877ad9bcb8c6`。
- [R3 STRATIFIED_PROTOCOL.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/STRATIFIED_PROTOCOL.md)；[训练器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/stratified_pilot.py)。
- [R4 REPRODUCING.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/REPRODUCING.md)；[复现清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/repro/MANIFEST.json)。
- [R5 NUMPY_FORWARD_VERIFY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/results/NUMPY_FORWARD_VERIFY.json)；[verify_numpy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/verify_numpy.py)，源码 SHA256 `d337d82dea4813cc15ce21493e3cec390365be0418aa6d320372849cc372bf31`。
- [R6 stratified_objective.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/stratified_objective.py)；[测试源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dae7559148c669a03c97645652d1a7fff97aca63/research/ndu_portfolio_risk_20261221/test_stratified_objective.py)。

分层公开任务标识为 `1a29918d0f8-d253-411f`；固定提交中的终态投影记为 succeeded / exit 0、输出完整持久。该终态是**原执行作者提供、我们读取的公开投影**；本审阅未重新向 provider 查询，也不把它归为我们运行。累计资格测试数与恢复测试数仅引用已发布记录，本次只数了新增源码中 6+9+4 个测试函数，没有运行这些测试。

