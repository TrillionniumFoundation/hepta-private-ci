# 条件风险组合分支的独立整合审阅

固定版本：`8848167f77e633351d9aaa0ed61a5ebe49e55546`。范围为 `research/ndu_portfolio_risk_20261221` 的 50 个文件，共 458,333 B。审阅继承并核对了 1c26e0d8、008c4dd7、1b7be99 的研究增量及最新 calibration/gradient 文档。所有引文均指向该固定版本。

## 主要结论

该分支可以作为现有联合生成训练框架的一种**明确改变偏好的条件风险目标**整合：它给出了有限联合生成律上的 entropic CE、OCE 辅助目标、共享概率/奖励参数的正确梯度结构，以及可对照的训练和校准机制实验。当前有限、固定支持、有限奖励与独立 critic 的条件下，全文静态审阅未发现阻断所实现 K4 目标的确定符号或梯度错误。

保存记录完整展示了尚未解决的优化问题：exact CE5 提高 CE5 的同时降低 CE0；sampled OCE、oracle OCE 和两种预校准方法的最终 CE5 都低于 exact CE5。风险一致校准改善了自己的 gap，最终 CE5 仍略低于原 OCE。可整合的是目标定义、机制对照和这些正负结果；实现仍在数字 token 与 8×8 图像的有限模型上枚举完整树并使用 BP/Adam。[R1] [R2] [R3]

本次没有运行对方模型、训练、资格测试或风险重评分。只读 Git 固定字节，并以独立标准库程序核对已保存 JSON/CSV、逐步日志、摘要算术和嵌入源身份。各训练作业的终态来自对方公开投影；本审阅没有再查询其 H 作业，也没有把这些训练计入本团队执行次数。

## 一、与原仿射 NDU 和用户目标的关系

用户提出的 encoder→初态→联合受控生成可以继续使用同一状态、动作、预算和成本合同。记给定输入 x 的终端轨迹律为 pθ(τ|x)，净奖励 Rθ=Gθ−λC。原仿射 NDU 在已约定模型中是折扣期望控制，driver 为 r−δY；该分支明确另选
\[
V_\gamma(x)=-\gamma^{-1}\log \mathbb E_{p_\theta(\cdot|x)}e^{-\gamma R_\theta},\qquad
J_\gamma=\mathbb E_x V_\gamma(x).
\]
这里应先逐输入计算条件 CE，再平均。先混合所有输入求一个 CE 会改变目标。γ=0 是相应净奖励的期望极限；γ>0 需要单独声明风险偏好，不能在原仿射 NDU 名称下悄悄替换目标。[R1] [R4]

固定 γ、正确联合核及成本计入方式下，条件指数算子的 tower 性质支持同一有限轨迹律的嵌套递推。随机成本须留在与下一状态共同的条件期望内；已知确定成本才可按平移性质移出。扩展到连续时间、折扣、一般递归 NDU 或不充分 encoder 摘要时，仍需重新给出状态充分性、适定性及一致离散化条件。新增跳跃—扩散生成元保留完整跳跃指数项、连续风险项和 Emit 障碍，形式推导在文中列出的光滑、有限活动、指数可积条件下成立；没有据此得到神经外层的全局最优解。[R1] [R5]

Merton 可迁移的是状态、偏好、预算和动态控制的组织方式。计算时钟分配使用漂移 aᵢbᵢ、扩散 √aᵢσᵢ；资产 exposure 混合的风险则涉及 wᵀΣw。二者不支持直接把 GPU/模态配额设为 Σ⁻¹μ。新增 Neyman 型公式 n_f∝P_fσ_f/√κ_f 描述固定 law 下训练估计器的连续采样预算，要求独立分层抽样、已知方差/费用和可行预算；整数化、估计方差的成本及真正稀疏执行尚需实现。[R5]

## 二、梯度和 critic 的关键边界

OCE 写为 L_x(c)=c+(1−E exp(−γ(R−c)))/γ。在对模型求导时固定独立 critic，有
\[
\nabla_\theta L_x=M_x\nabla_\theta V_x,\qquad M_x=e^{\gamma(c_x-V_x)}.
\]
代码同时保留所选奖励的 pathwise 梯度与完整 log p 的 score 梯度；指数权、score 系数和 LOO baseline 停止梯度。K4 在同一更新前状态下有放回抽样，actor/critic 两侧反向均先于 optimizer.step。这与当前独立 critic 的前提相符。若让 critic 共享 encoder，则会出现额外链式项，现有证明不能直接照用。[R1] [R2]

逐输入 M_x>0 并不保证平均梯度方向正确；新增两输入反例和一致误差界准确说明了该限制。均值 M≈1 或平均 MSE/gap 下降不能替代逐输入校准。risk-gap 的标量预测最优点与 MSE 相同，均为 c=V；有限网络训练时其误差权重不同，凸性仅针对标量 c。[R5] [R6]

现有 critic 直接接收 128 维观测，估计初态的整条轨迹条件 CE。它尚未形成覆盖各公共状态/动作的 Q(s,a) world model。新 gradient 文档第 4 节用“新 pilot”描述 beta[0] 分层方差诊断，但固定 50 文件中没有对应分层实验源码或运行产物，calibration 结果页亦说明该实验尚待执行。本次仅将这部分计入设计；若要作为完成结果引用，应补独立执行身份与产物，或把措辞改为“拟议 pilot”。[R2] [R5] [R3]

## 三、保存实验的完整结果

同一保留的生成器/控制器初值、原训练分区前 512 行；三个 seed 为 4103、5207、6301，改变批次、抽样和 critic 隐层初值。每 fit 为 60×32 联合更新。独立解析日志得到 18 fit、1,080 次 model/controller 更新、额外 1,200 次 critic-only 更新；两类更新分开计数。以下均值从保存的逐 fit 汇总重新求得，末位可能因求和次序与原表相差一个 F64 ulp。[R7]

| 方法 | CE0 | CE5 | 平均 critic gap |
| --- | ---: | ---: | ---: |
| 仿射目标 | 0.788618665 | 0.627144711 | — |
| exact 条件 CE5 | 0.786483456 | 0.634983352 | — |
| learned OCE K4 LOO | 0.785949319 | 0.623826375 | 0.271592566 |
| oracle OCE K4 LOO | 0.782638493 | 0.621618059 | oracle 无逼近误差 |
| MSE warmup + OCE | 0.785120604 | 0.622852023 | 0.269383707 |
| risk-gap warmup + OCE | 0.784840864 | 0.623397755 | 0.205345906 |

exact CE5−仿射：CE5 **+0.0078386411**，CE0 **−0.0021352086**，质量 G **−0.0022185635**。risk-gap warmup 后的平均 gap 由 0.303636 降到约 0.223551，MSE warmup 后约为 0.571044；但 risk-gap 最终 CE5−原 OCE 为 **−0.0004286203**。其两个 seed 的四个 image-refiner 参数数组保存变化范数为零。Adam 时钟为 60 不能证明每个分支均有效学习，也不能由终点零变化反推实际访问次数。[R3] [R7]

先前固定 359 个开发输入的风险重评分另属保存 law 的分析：18 份导出、30 个模式、4 个 γ，共 43,080 个 input-risk 计算；120 行策略和 72 行配对均保留。γ=0 greedy 的 joint−generator_only 为负（约 −0.0000926597）；提高 γ 后的正差说明该冻结 law 在另一效用下的排序，不能证明新风险训练的外部泛化。greedy 只确定 controller 动作，生成 token 仍随机。[R4] [R8]

## 四、可整合的实现与剩余工作

1. **目标接口**：把仿射期望与条件 CE/OCE 作为有名字、有 γ 和成本单位的不同目标；共享同一 lawful kernel、预算/STOP 与终端评分合同。当前重评分的 flat/nested、γ=0 回归给出了有用参照。
2. **训练实现**：保留 exact CE 为小模型梯度基准，并把该分支的有限 critic 偏差、oracle 和两种校准结果接入现有联合 θ/φ 训练记录。对接真正 selected-path 执行时，应保留奖励链、完整 score、独立样本 baseline；当前“先枚举完整 law 再抽 K4”尚无稀疏计算收益。
3. **Hepta 接线**：文档提出的 encoder、条件生成核、质量/成本估计和 Cell/控制闭环接口可用于下一阶段设计。这些提交没有实现自然文字、音频、图片、视频统一编码与生成，也没有把风险 critic 接入生产 Rust Cell/七 owner 协议。新的 θ/φ 权重还需独立 HIA profile/精度/动作/费用资格；旧权重的原生资格不能直接覆盖它们。[R9]
4. **科学与工程门**：需要从完整原件闭合实际冻结 bundle、输入、权重和退出身份；保存新模型所有参数/梯度及可恢复优化器与 RNG，并验证恢复。pilot v2 的历史 Adam 状态未保存，这一点不能事后补造。新的风险目标在完整共享参数模型上的资格、状态/动作 Q 校准、真实全费用、未参与调试的新输入及四自然模态规模仍是后续关口。比较只匹配主模型更新数，warmup、oracle 标签及完整图诊断的额外开销必须计入。

## 五、本审阅的证据边界与复核入口

独立元数据检查实际退出 0：50 文件 Git blob/字节身份、17 Python AST、五份 journal 的 2,280 个唯一 step 键、三轮 fit/均值及 23 处可取得嵌入源绑定均匹配。20 个不同 test 定义只做静态计数；对方保存资格记录为 3/4/8 个 tests 通过，本次没有执行它们。原 v1 qualification 的失败/exit 1 保留；三个后续终态投影为 succeeded/0。本审阅未回读其三个完整 checkpoint 归档，未重算原像素质量或 H 进程退出。

重评分 RESULT 的全目录历史源清单含修复前 torch_objective.py，当前该文件已经 K1 修正；实际重评分使用的 risk.py、generation_graph.py、rescore.py 三源与固定版本一致。该历史差异被完整记录，不能把整个旧清单宣称为与当前目录全同。原 reload 记录的零误差使用同一个评价实现，属于保存/加载一致性。

复核原件：本独立目录的 SOURCE_INVENTORY.json、AUDIT.json、inspect_saved_records.py、EXECUTION.json 和 raw/ 固定快照。读取与检查均未修改对方目录；源前后身份相同。后续发布可引用本文与上述机器记录，不应将 saved_record_checks_passed 解释为模型重跑、全部权重复验或完整研究目标闭合。

### 固定来源

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/THEORY_ZH.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/torch_objective.py
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/CALIBRATION_RESULTS_ZH.md
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/REANALYSIS_RESULTS_ZH.md
[R5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/GRADIENT_AND_ALLOCATION_ZH.md
[R6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/calibration_pilot.py
[R7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/results/TRAINING_SUMMARY.json
[R8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/results/reanalysis/paired.csv
[R9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8848167f77e633351d9aaa0ed61a5ebe49e55546/research/ndu_portfolio_risk_20261221/CONTROL_ARCHITECTURE_ZH.md
