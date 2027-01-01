# PRED：观察预测与当前隐状态的联合校准缺口

## 结论与范围

只读核对原 regime panel 的记录结构及 5 份冻结源码后，下一项应检验的具体问题是：**假设概率和当前隐状态的联合校准是否偏离实际任务律，使观察预测损失与终端分类发生不同方向的变化。**

这不是已经确认的退化原因。当前证据证明两个目标在数学上不同，并确认 completed panel 没有直接保存分解该差异所需的逐步 joint。不能据此断言某项协方差导致原 Markov/high-hazard 的全部回退，更不能直接采用新候选。

本次没有导入候选、执行 filter/solver、生成 seed、拟合参数、改门或调用 provider。源码固定于 9e729709548e47714dac2fb6bd0cd24b0893f2f8；5 个摘要与原 panel 协议相符，见 [来源与范围](PRED_CALIBRATION_SOURCE_INDEX.json)。

## 1. 保留已有阴性结果

[原 panel 独立复核](REGIME_PANEL_INDEPENDENT_REVIEW_ZH.md) 确认 2,560 条记录、1,280 个镜像 pair。regime 相对 HCSN fast 的 Markov/high-hazard 终端准确率下降 4.6875、3.90625 个百分点，两个原门失败。numeric base 与同 bank unknown_bayes 的终端决策全部一致；这支持实现忠实性，不代表 bank 就是实际任务的正确概率模型。

后续 Dense64 使这两个旧有限门通过，却在 forced、Markov→static、新四族 NLL 和总体准确率失败。B/R renewal 的 F64 结果也仍失败，见 [已发表路线矩阵的对应行](CURRENT_RESEARCH_STATE_MATRIX_ZH.md)。因此，不能把“增大 bank”“再加一个 renewal 时钟”当作尚未尝试的修复，也不能把 F64 阴性结果归因于尚未用于原评价的 Q61。

原 12 假设 p 网格约为 0.6、0.75、0.9，h 网格约为 0、0.02、0.1、0.3；原两失败族为 p=0.8、h=0.125/0.25。真实律不在原网格上是一个已知错设来源，但 Dense64 已说明网格更密不能闭合全部门。这里 h 是每条观察之间的隐藏符号翻转概率，不是每秒 hazard。

## 2. 当前实现已经分开两个读出

[panel.py::consume](../../tools/hcsn/regime_belief_evaluation_20261231/panel.py) 先 forecast 下一观察，再 step 当前观察，末端从最终 state 取 outputs。numeric 终端 readout 前没有额外推进隐藏态。原 HCSN 基线仍按自己的冻结 terminal_query 合同评价，不能事后替换。

[numeric 编译器](../../tools/hcsn/numeric_belief_20261231/compiler.py) 的固定 readout 分别求两种当前隐符号的边际质量。regime.outputs 使用该 readout；regime.forecast_plus 则经过重抽样、隐藏态转移和 emission，得到下一观察概率。[实际 model.py](../../tools/hcsn/regime_belief_20261231/model.py) 已有两种读出，“新增两个头的名称”不是新增能力。

以下恒等式只针对这份固定编译器的概率 readout。一般 Belief 类允许其他有界 readout，不能把任意 Cell score 都解释成后验概率。

## 3. 精确分解与非等价反例

在已经至少收到一条观察、尚未收到下一条的时点，令 \(w_m=P(M=m\mid\mathcal F_t)\)，\(\mu_m=E[Z_t\mid M=m,\mathcal F_t]\)，其中 \(Z_t\in\{-1,+1\}\)。当前终端 score 是 \(\bar\mu=\sum_mw_m\mu_m\)。再定义

\[
\gamma_m=(2p_m-1)(1-2h_m).
\]

rho 是假设重抽样概率，pi 是固定重抽样先验。原模型先以 rho 重抽样假设但保留当前符号，然后按新假设转移符号并发出下一观察。因此精确概率语义满足

\[
2P(Y_{t+1}=+\mid\mathcal F_t)-1
=(1-\rho)E_w[\gamma\mu]+\rho E_\pi[\gamma]\bar\mu,
\]

即

\[
2a_{t+1}-1=
\big((1-\rho)E_w[\gamma]+\rho E_\pi[\gamma]\big)\bar\mu
+(1-\rho)\operatorname{Cov}_w(\gamma,\mu).
\]

证明只用条件期望：隐藏态转移乘保持因子，emission 再乘可靠性因子；重抽样分支使新假设与被保留的符号条件独立。首条观察不推进假设/隐藏态，需按源码单列，不能套用 cursor>0 分支。

这是概率模型恒等式，不是 F64 每个位均无舍入的声明，也不是新数值资格。观察预测依赖可靠性/持续性与隐态之间的联合关系；当前分类只依赖隐态边际。协方差非零可以完全正确，**将其强制归零不是修复原则**。

纯代数例子：两个假设权重为 1/10、9/10，(p,h) 为 (9/10,0)、(3/5,3/10)，条件隐态均值为 4/5、−1/5，取 rho=0。则

\[
\bar\mu=-1/10,\qquad E_w[\gamma\mu]=31/625.
\]

当前正隐态概率为 9/20，下一正观察概率却为 328/625，两个阈值判断不同。此例只证明两个量不能互相替代；没有声称它是原 12 假设 F32 字段上的已发生轨迹，也未证明从原初态可达。

所以，观察预测 NLL 改善不能单独证明当前隐态概率更校准。原方案已有终端准确率门，下一步应解释门为何失败，而不是删除它。

## 4. 原记录缺少哪些诊断事实

completed panel 保存观察串、末端 label、终端 scores 和累计 prequential log-loss，没有逐步 hypothesis weights、条件隐态后验或完整 log_joint。现有摘要不能直接说明：

- 错误时，概率质量集中在哪些可靠性/hazard 假设；
- 当前隐态偏差来自假设质量、条件隐态推断，还是两者的相关性；
- 预测损失改善是否主要位于多数平稳前缀，却掩盖少数终端切换的分类损失；
- 冻结头的当前隐态后验与正确生成律的诊断 oracle 相差多少。

不可变字段和完整观察串原则上允许显式 replay 生成轨迹；那是另一次 filter 执行，不能说成原记录已经保存，更不会产生新 holdout 身份。本次没有 replay。

## 5. 下一份独立预注册诊断

以下是待冻结的设计，不是新候选或已经启动的实验。

**保持原候选和参照。** base、regime、HCSN fast 的身份、时点和主要终端门不变。已看 panel 只是设计背景；将来采用新 seed，应称已知家族的新 seed 验证。不能看结果后换参照或重新加权失败族。

**补齐两个目标的证据。** 每步保存观察前 forecast、观察后完整 joint/checkpoint、当前符号 readout，以及一致的输入 cursor。分别记录下一观察的 proper score 与当前隐态的 proper score，并保存 gamma 加权边际和协方差分解。真实 latent/参数只供独立评分器，actor 仍仅接收观察。无概率语义的 score 不应未经校准就用于概率损失。

**限制已知律 oracle。** 原两失败族是齐次 Markov 模型，可用真实 p/h 的独立 filter 作诊断。它获得了 actor 没有的信息，不能作为可部署候选或事后调参器。若增加单一正确网格点对照，必须区分精确生成律和实际 Q16/F32 律，分开参数错设与数值误差。

**预先给出否定条件。** 若正确律 oracle 改善当前隐态 proper loss，而冻结混合头的错误与错误假设质量/联合项一致，归因获得支持；若 oracle 也不改善或关联不成立，应否定该解释。相关性本身不是机制因果证明。改变权重或 gate 仍需另行冻结单一机制候选，并满足全部原门。

原十族终端条件、镜像 pair 统计单位和多重比较规则不能被诊断替代。本稿不选择新样本量、种子、权重、provider 或停止规则；不能把未冻结草案记为已执行研究。

## 6. 七族路线的直接含义

这是 PRED 与 Verification 之间的测量合同：PRED 明确预测下一观察、当前隐态或带成本未来回报；Verification 分别核其概率语义与任务指标。Memory 保留复核需要的联合状态和真实 cursor，Control 使用与自身效用相符的量。

不需要因此增加家族。后续能力应来自经验证的观察律、联合状态和目标之间的真实接线；不是把现有字段改名为世界模型，也不是用有限额度、有限效用的数学成功覆盖 Markov/high-hazard 的阴性结果。
