# 正则化研究 v1：独立静态审查

**结论：数学和完整成功路径的核心算式没有发现阻断；当前 v1 的来源、阶段封存和失败成本链存在实际缺口，执行资格暂不通过。应保留 v1，另出 V2。**

审查对象是提交 `d6cf3c6c7dacbea5e5388afbfece892912e6de2d` 对应的 12 个固定文件。`SOURCE_READY.json` 外部 SHA-256 为 `5ccfa24e9faf7fd3db8711374987d58f3dc5f9dffd9e73c80372821c602bab01`；本次重新逐一核对 12 份实际字节、长度，全部相符。没有导入项目模块、生成样本、运行有限差分、训练、校准、确认或调用 native。报告完整源清单见同目录 `REVIEW.json`。

## 执行前需要修正

### LR-V1-01

定位：`reg_study.py:seal_fits`, `reg_study.py:load_fits`, `run.py:main`。

Fit sealing binds case INDEX/RECORD but not the original successful PHASE_RUNS fit INTENT and RESULT. Case output can survive a later phase source-postcheck failure or missing terminal phase receipt and still enter a new seal.

Bind every case to a completed original fit phase; require successful source postcheck, exact source/protocol/index/record identities, original intended indices, and exact unique coverage of the 24 cases. Failed or unterminated original phases must not be accepted merely because a case INDEX exists.

### LR-V1-02

定位：`reg_io.py:imported_sources`, `run.py:preflight`。

The module-origin inventory first filters to files already inside the source tree, so an imported same-named project module from outside is silently omitted. Bootstrap does not reject pre-existing project modules or source pyc/__pycache__.

Validate against the complete expected project module-to-file mapping; explicitly reject unknown/foreign hepta and helper origins. Before project import reject previously loaded project modules and cache files, and use fresh python -B. Record completion of the actual source/origin postcheck rather than interpreting a filtered inventory as proof.

### LR-V1-03

定位：`reg_calibrate.py:calibrate`, `reg_calibrate.py:load_profiles`, `reg_confirm.py:confirm`, `run.py:main`。

Calibrate/confirm restore the upstream sealed inputs on entry but do not recheck all those files on successful or failed exit. Scientific functions write final CALIBRATION_SEAL/RESULT before the outer source/import postcheck; failure of the latter leaves seemingly final artifacts. Consumers do not require successful original phase RESULT binding those seals.

Write provisional artifacts within each scientific phase. Verify source origins and the complete upstream input manifests on success and failure, preserving both scientific and postcheck failures. Only after successful checks publish the formal seal/result, and require its original successful phase receipt at the next barrier.

### LR-V1-04

定位：`reg_study.py:fit_case`, `reg_calibrate.py:calibrate`, `reg_confirm.py:confirm`。

fit_case saves CandidateFailure.receipt but does not merge its completed-prefix/incomplete-call cost into the phase total. Old and new generation are accounted together only after both succeed, so a failure after the first panel loses already completed generation cost; similar aggregate-after-completion accounting must be inspected for preprocessing.

Meter each successful panel/preparation incrementally. Merge the active failed operator receipt exactly once into the enclosing case/phase ledger and retain the nested receipt with an explicit already-included designation. Distinguish completed costs from bounded incomplete call costs and do not turn absent measurements into zero.

### LR-V1-05

定位：`fixture.py:run_fixture`, `run.py:main`。

The declared failure-cost verification is absent. Fixture output directory and receipts are created after all fits and finite differences, so an early error loses completed fixture operator records even though the outer phase records wall/CPU failure.

Retain fixture intent and per-operation receipts incrementally; add a targeted deterministic failure after actual MEM work and before the GRU call, and verify retained completed MEM cost and the incomplete GRU bound. Preserve all earlier fixture work on failure. This is a functional accounting fixture, not a new scientific sample.

## 数学和更新规则

**penalty_injection**：PenalizedModel.loss_and_grads adds gamma*params to all GRU weight and bias gradients before the inherited fit_step computes gradient norm, clips, and performs Adam. This is coupled L2 regularization, not AdamW.

**full_objective**：F_gamma = weighted CE(MEM+GRU) + gamma/2*(||MEM||^2+||GRU||^2). MEM has 24 parameters and GRU 278; optimizer moments are not penalized.

**parameter_pairing**：The two gammas start from the same full initialization; within each gamma the Jacobi/GS branches clone the same warm parameters and Adam state. Gamma-dependent warm states are intentional and do not establish same warm states across the gamma contrast.

**update_order**：Jacobi uses the pre-MEM-update peer for GRU. Gauss-Seidel recomputes the actual updated MEM peer for GRU. Source code implements this distinction.

**weights**：Warm task0 uses 64 rows at 1/64 each. Replay uses 64 old rows at 1/128 and 24 new rows at 1/48, giving each task one half of the total mass.

**regularity**：For gamma>0, continuity and coercivity establish existence of a global minimizer and the reference-value bound on a true global minimizer. They do not prove finite Adam convergence, monotone updates, generalization, or RSI.

**prior_limitation**：Two-logit ridge reduces to gamma/4*||margin_beta||^2 at the minimum common-mode norm. The 26-parameter ordinary baseline has a different family and prior and is explicitly not a matched-capacity causal control.

**seed_contrasts**：The declared regularization, order and interaction contrasts are the correct 2x2 within-seed contrasts. Means first span the three rho values and two families, then use eight independent seed units; there are no additional independent samples from those within-seed cells.

## 成本公式

对完整成功的数值算子路径，独立核对的 dense MAC 公式为：

- Jacobi：`cycles * (4474*n + 278 + 302*int(gamma>0)) + 1265*n + 302`。
- Gauss–Seidel：`cycles * (4496*n + 278 + 302*int(gamma>0)) + 1265*n + 302`。
- Ordinary26：`27*n + steps*(53*n + 52) + 27*n + 26`。

| 实际学习路径 | 完整成功算子 dense MAC |
|---|---:|
| γ=0 warm | 18,424,558 |
| γ=0.1 warm | 18,443,886 |
| γ=0 Jacobi replay | 50,542,342 |
| γ=0 Gauss–Seidel replay | 50,790,150 |
| γ=0.1 Jacobi replay | 50,580,998 |
| γ=0.1 Gauss–Seidel replay | 50,828,806 |
| Ordinary26 warm | 444,314 |
| Ordinary26 replay | 1,212,074 |

两条 warm 加四条 replay 神经拟合合计每 case 239,610,740 dense MAC。这是成功算子路径的代数核算，不是阶段全部工作成本；尚未包含未分项计数的复制、哈希、序列化等实际操作，也不能代替失败前缀与不完整调用的真实账本。每学习路径的 warm/replay 梯度损失行访问分别为 8,192 / 22,528；行访问相同不等于算力相同。

## 需要收窄的措辞

**LR-V1-C1**（`MATH_PROTOCOL_ZH.md`, `regularized_fit.py`, `fixture.py`）：gamma=0 skips the additional training penalty gradient, so model and Adam arrays can be compared byte-for-byte with the original learner. The new terminal diagnostic still computes a 302-parameter squared norm and adds 302 dense MAC; complete receipts or costs are not byte-identical.

**LR-V1-C2**（`MATH_PROTOCOL_ZH.md`, `regularized_fit.py`, `reg_study.py`）：Several actual full-model array copies, cloning/serialization operations, and identity hashes are not separately metered by the scalar ledger. Whole-process CPU includes their time, but the contract should not call the copy/hash operation counters complete unless it instruments those operations.

**LR-V1-C3**（`regularized_fit.py`）：composed_loss_before is weighted prediction CE; MEM block penalty is a separate field. The GRU block objective omits the constant MEM penalty, which is mathematically valid. Only the terminal full objective includes both parameter blocks. Do not infer monotone full-objective descent from these different block trace fields.

**LR-V1-C4**（`reg_confirm.py`, `reg_report.py`）：ordinary_source is retained as an additional old-task raw diagnostic, not one of the seven calibrated arms nor a member of the main all-panel aggregation. Any narrative saying every stored model has both raw/calibrated panel summaries should be limited accordingly.

## 下一步和证据边界

Root 已确认将这些问题集中修入单独 V2：正式 seal 仅在所有来源与上游依赖终检成功后发布，失败保留实际前缀成本，原 phase 成功收据成为下一阶段的必需输入。当前报告不会把拟议修复认作已经完成。V2 应重新固定源清单并独立审查，再执行固定功能夹具和研究阶段。

本审查没有改变 v1 源码或结果，没有产生新的科学样本，也不支持质量优势、通用保留能力、产品 Agentd 接线或 RSI 的完成声明。
