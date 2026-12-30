# 原 original_ndu 语音模型的恢复、重放与冻结特征

2026-12-30，America/New_York。特征生成完成于 03:43:19。本阶段是单独授权的真实前向工作；此前 [目标无关区间诊断](NDU_DECODER_DOMAIN_DIAGNOSTIC.zh.md) 和 [目标依赖曲率诊断](NDU_DECODER_TARGET_CURVATURE.zh.md) 保持原 0 前向记录，不把本阶段混入它们。

## 1. 已完成的具体入口

已安全恢复一个 **original_ndu** 父 checkpoint；全部 44 件原 image/speech 参数身份与固定 RESULT.final_parameter_identities 一致，只实例化 speech 模型并精确恢复其 22 件 state tensors。语音 validation/test 各 64 条全坐标重放与原保存重建的最大绝对差均为 **0**，通过预声明的 **1e-12** 门槛。随后冻结 train 64 条特征；三个 split 的语音逐例 MSE 与原结果均差 **0**。

实际完成 **24 次 batch 前向、192 条样本**，每 split 8 个 batch，每 batch 8 条。没有反传、优化、候选筛选或 checkpoint 改写。三个 split 的原 image MSE 均从同父 RESULT 复用，因此没有新增 image 前向。[生成结果](NDU_SPEECH_FEATURE_CACHE_RESULT.json) [执行回执](NDU_SPEECH_FEATURE_EXECUTION.json)

| split | 样本 / batch | 对原重建 max abs | 对原逐例 MSE max abs | 有效坐标 | 观察到的 preactivation 范围 |
|---|---:|---:|---:|---:|---|
| validation | 64 / 8 | 0 | 0 | 190330 | [-0.078714975726, 0.081279567205] |
| test | 64 / 8 | 0 | 0 | 180493 | [-0.076146227709, 0.079828572781] |
| train | 64 / 8 | 无原训练重建文件 | 0 | 219723 | [-0.082774031637, 0.094830024015] |

该模型属于既有 `direct_stem_20261227/upstream` 冻结 HCSN 输入条件化 Erlang specialization。本阶段建立了这一个真实模型的末层编辑数据入口，没有因此证明本轮新 resolvent/time-ordered 数值模块已完成整网集成。

## 2. 恢复与只读捕获合同

恢复前核对原 SOURCE_FREEZE 的 33 件源码、prepared input manifest、选定输入文件、CURRENT checkpoint 和两件保存预测的 bytes/SHA256。CURRENT 与参考预测均用 `torch.load(..., weights_only=True, map_location="cpu")` 读取；恢复使用原 `model_data.construct`、`model_data.module_types` 和 `Predictor`，然后 strict=True 加载当前 FP64 state_dict。[原构造器][construct] [原 Predictor][predictor]

保留原 requires_grad 集合和 inactive 参数；前向在 `torch.no_grad()` 下执行。恢复和捕获之后再次检查模型参数身份，全部未变。源码、原数据与源 checkpoint 均只读，写入限于本任务新私有 cache 目录。

speech decoder 是 `Linear(128,64) -> Tanh -> Linear(64,4096) -> Tanh`。在 `model.decoder[2]` 的非变更 pre-hook / forward-hook 分别捕获 H 和 Z：H 为末层线性输入，Z 为 **tanh 之前**的线性输出。对应原 keys 为 `decoder.2.weight` 和 `decoder.2.bias`，W 为 [4096,64]、b 为 [4096]，数学形式为 `Z = H @ W.T + b`。[原 speech model][speech]

原语音模型读取最后一个有效 64-sample frame 的两层 boundary/ready 状态，拼成 128 维 latent 后解码。目标严格复现原 `int16 -> float32 /32768 -> float64`，与固定归一化 tensor SHA 一致。mask 为 `arange(4096)<lengths`，每样本 MSE 是有效坐标平方误差之和除以该样本 lengths。decoder 不接收 lengths；padding 仍参与 validation/test 的全坐标重放门槛，但不进入有效 MSE。[原 loader][loader] [原终端损失][predictor]

validation/test 用原固定 rows 0..63；train 使用四个 64-row block 各自前 16 行。所有 split 都是已有实验使用/暴露过的数据，不是新 pristine holdout。稳定 row IDs 和顺序只放在私有 manifest；公开结果只给计数、形状、hash 与聚合。

## 3. 私有缓存接口

私有根别名为 `NDU_SPEECH_CACHE_V1`。操作员映射在本任务受控 ROG 目录；公开文件不重复私有绝对路径。

| 产物 | bytes | SHA256 |
|---|---:|---|
| NDU_ORIGINAL_NDU_SPEECH_FEATURES.pt | 14,853,461 | `58bb6db15faa4f22072f3c7edb4f3ab131e9cdf86f36281142e10fc457c3055e` |
| cache.npz | 14,825,568 | `107cdf99d7271091256b23d65f25c85cd44422311078da270e82d5f079552a5c` |
| manifest.json | 45,980 | `9b986220869f21e3cbdda99636c55c928f42d582808f363cda7a1883c6c3b9da` |

目录为 0700、文件为 0600；创建使用 exclusive 模式，不覆盖已有产物。NPZ 是对已冻结 PT 的纯格式导出，新增前向 0；26 件数值数组用 `np.load(..., allow_pickle=False)` 读回，各数组 identity 全部一致。[导出结果](NDU_SPEECH_FEATURE_EXPORT_RESULT.json)

| NPZ key | shape / dtype | 语义 |
|---|---|---|
| W0, b0 | [4096,64], [4096] / FP64 | 固定父末层参数 |
| {train,val,test}_H | [64,64] / FP64 | 末层输入 |
| {train,val,test}_Z | [64,4096] / FP64 | pre-tanh 线性输出 |
| {train,val,test}_targets | [64,4096] / FP64 | 原归一化目标 |
| {train,val,test}_lengths | [64] / int64 | 每样本有效长度 |
| {train,val,test}_mse_reference | [64] / FP64 | 原 speech 逐例 MSE |
| {train,val,test}_image_mse | [64] / FP64 | 同父原 image 逐例 MSE |
| {train,val,test}_image_continuation | [64] / FP64 | 原 image 终端值 |
| {train,val,test}_speech_continuation | [64] / FP64 | 原 speech 终端值 |

NPZ 的 val 对应原 validation。manifest 包含所有数组的 shape/dtype/SHA、source rows、稳定 IDs、batch offsets [0,8,...,64]、checkpoint/source/dataset 身份、原 own/common 目标聚合、实际前向回执与原 NDU profile。raw tensors 与该私有 manifest 不随公开研究文件发布。

## 4. 原 NDU 目标与实现合同

该轮原 NDU 使用 Torch CPU FP64 的 `_ImplicitNDU.apply`；HCSN 前向与原 NDU 值函数均不依赖额外自定义共享库。PyTorch 的底层计算库属于原 runtime。这里不能把它误报成已执行 HIA native NDU 加速。[原 NDU 实现][implicit]

`ndu_backup(y, logits, rate, profile, trace=None)` 调用 `_ImplicitNDU.apply(y, logits, rate, profile, trace)`。固定 original_ndu profile 是：

| 参数 | 原值 |
|---|---:|
| delta / NDU 时间步 | 1 |
| rho | 0.02 |
| lambda | 0.005 |
| beta | 0.1 |
| bound / 根区间 | 4 / [-4,0] |
| rate_bound / 实际 rate r | 0.02 / 0 |
| 原子概率 | 全128项 logits=0，因此每项1/128 |
| 模态构成 | 64 image + 64 speech，各占1/2 |

128 项按 image 然后 speech 顺序一次构造联合分布，`y_image=-.25-image_mse`，`y_speech=-.25-.5*speech_mse`。模型 batch8 只用于模型前向分片，不定义单独 NDU 根。原 `Profile` 的位置参数顺序为 delta,rho,lam,beta,bound,rate_bound。[原 law/profile][law]

令 m、v 为联合 y 的均值与方差，则
\[
F=m-0.1(\sqrt{1+v}-1),\qquad
1.02U+0.005\log\cosh U=F.
\]
原目标沿 U 上升；在采用最小化器时应使用 -U。原求根在 [-4,0] 上作 80 次二分，并检查浮点残差不超过 2e-12。这个残差是原数值诊断，不是向外舍入证书。原 HCSN `dt_min=.05,dt_max=1` 属于模型 token 动态，不能与 NDU 的 delta=1 混为一个时间参数。

同父 train 参考为 U=-0.27915266410169925、F=-0.2845433806996506；own 与 common_ndu 对 original_ndu 相同。三个 split 的完整原聚合在私有 manifest 的 `original_joint_objectives[train/val/test].own` 与 `.common_ndu`；字段 value=U，rhs=F。本阶段只绑定这些原目标，没有新调用 NDU 求解器或做候选优化。

## 5. 实际工作量与解释范围

生成 job `1a2c61e3506-49c7-1f828` succeeded/exit0，完整 stdout 12,962 B、stderr0；内部总 CPU 0.782594 s、wall0.859204 s，三 split 前向累计约0.086103 s。导出 job `1a2c620af7d-49c7-1f895` succeeded/exit0，总 CPU0.629671 s、wall0.709519 s，新增前向0。两个 job 都无自动重试/超时/日志截断。[回执](NDU_SPEECH_FEATURE_EXECUTION.json)

这些耗时仅说明本次固定小模型的恢复、前向和导出开销，不能当作训练加速、全模态质量优势或 HIA 收益证据。观察到的 train Z 范围也不是整个参数编辑预算的真实数值包络。

当前已完成的是同父模型、同源数据、可重放的固定特征入口。候选协议、同支持比较、预算内激活界、原 NDU 非劣检验与训练优势验证应以这份冻结 cache 为输入另行执行。本阶段优化次数为0。

[construct]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1/model_data.py
[predictor]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py
[speech]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/speech_models.py
[loader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_data.py
[implicit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_implicit_ndu.py
[law]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_law.py
