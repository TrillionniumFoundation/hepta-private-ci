# 首次解析语音读出的实际结果与下一步依据

## 已得到的结论

原科学冻结 9915839 在唯一一次实际运行中完成，最终选择 silence。四个 ridge 候选都改善了本次训练集 MSE 与共同 NDU，但都没有通过原验证集语音保留门。silence 的局部门接受为 true，严格优于静音的质量门为 false，生产采用为 false。这是一个完整执行的负质量结果，不是语音能力提升，也没有给出全模型或动态输出组合的全局最优证明。[原始结果](actual/results/RESULT.json)、[选择原件](actual/results/SELECTION.json)、[独立账目读回](actual/RESULT_REVIEW.json)。

本说明只读取本次原件、此前冻结源和已保存输入清单；没有新增模型前向、训练、NDU根或候选评分。实际执行包装冻结为 2c5a7769ac9c3eb0f477f00ddf8e71f8edba2283d2e59fe002e6fb7585ee3db8；fb777只完成过失败的preflight，不是实际科学执行版本。

## 1. 未获选的直接原因

候选必须同时不劣于 original 与 silence 的训练、验证语音MSE，容差固定为 2e-12+2e-10|ceiling|。只有可行候选才按验证共同NDU排序。它不是先按NDU挑选再放宽语音门。[评分及选择源码](../analytic_speech_readout_20270101/readout_math.py)。

| 候选 | train MSE | validation MSE | validation相对silence | train门 | validation门 |
|---|---:|---:|---:|---|---|
| original | 0.004946989111 | 0.000372393088 | 1.214968 | false | false |
| silence | 0.004929705530 | 0.000306504550 | 1 | true | true |
| ridge 1e-6 | 0.000103330866 | 0.020782352832 | 67.804386 | true | false |
| ridge 0.001 | 0.001165310039 | 0.001877502399 | 6.125529 | true | false |
| ridge 1 | 0.003584492789 | 0.000414987704 | 1.353937 | true | false |
| ridge 1000 | 0.004909553383 | 0.000306521101 | 1.000054 | true | false |

精确数值以[原件](actual/results/RESULT.json)和[只读派生统计](READONLY_DIAGNOSIS.json)为准。最接近的lambda=1000也比验证静音高1.6551162075e-8；门的容差为2.0613009100e-12，差额约为容差的8029倍。不能因为显示舍入后看似相等而放宽接受条件。

| 候选 | train共同NDU | validation共同NDU |
|---|---:|---:|
| silence | -0.279707274884855 | -0.277638500971026 |
| ridge 1e-6 | -0.278526575478651 | -0.282650339526161 |
| ridge 0.001 | -0.278786342080340 | -0.278022815948615 |
| ridge 1 | -0.279378163554488 | -0.277665038091400 |
| ridge 1000 | -0.279702342622968 | -0.277638505019972 |

四ridge验证NDU也都低于silence。因此本例没有发生“语音MSE门挡住一个验证共同NDU更高的候选”。直接、可核验的拒绝原因是验证损失，不是超时、计费上限或求解器异常。注意ridge在方程中拟合的是atanh(PCM)代理损失，真正的MSE与NDU来自拟合后tanh输出；两种目标没有被混写。[原始候选与拟合记录](actual/results/RESULT.json)。

## 2. 数值与成本分别说明了什么

实际180个65维求解全部完成，每个lambda对应45个有效长度mask组。最大scaled normal-equation residual分别约为4.14e-17、5.82e-17、1.00e-16、2.75e-16，均低于原1e-10门；有效目标裁剪计数为0。源、输入及包装器执行前后身份一致。没有科学超时或RSS终止；监督器取得ECHILD，冻结review中的工作账核对通过。[事件原件](actual/results/EVENTS.jsonl)、[执行前身份](actual/IDENTITY_BEFORE.json)、[执行后身份](actual/IDENTITY_AFTER.json)。

小方程残差说明没有触发已声明数值拒绝条件，不单独证明高条件数系统的前向误差小，更不证明泛化。实际全Torch前向与缓存输出的0误差只覆盖最终选中的silence；未选的4个ridge没有逐一进行完整Torch重放，不能把这项parity扩展给它们。其评估确实使用冻结的NumPy缓存head路径，折回公式另有原数学/源码审核。

每个ridge都实际消耗45个求解、46,512,960个拟合矩阵乘加、262,144个bias折回乘加，以及两组64行缓存head的33,554,432个乘加；每个候选合计80,329,536个已计dense MAC。四个lambda的这些账相同，四个ridge未获选不是因某个候选在账中被额外收费。

全科学实际完成72个B8前向、512个缓存head行、180次solve、0次反向传播，已计dense MAC总量736,849,152。该数仍排除solve/SVD、非线性、bias逐元素和I/O等，不能说是完整FLOP总数。监督时间19.027765959秒，326次RSS采样的峰值368,762,880B；RSS是观测值，不是cgroup限额或连续峰值。[实际摘要](actual/ACTUAL_SUMMARY.json)、[资源投影](actual/projections/SUPERVISION.private.json.projection.json)。

common_value与choose没有把MAC/时间作为候选相关费用扣入效用。成本在本轮是显式工作账及硬工作上限。因此这轮是固定任务混合上的读出候选比较，不能据此声称已经实现用户所要的带law、费用与clock的动态portfolio全局优化。

## 3. 原数据机制与表示限制

原协议使用每模态每split64例。语音来自FSDD既有子集：train取四位训练说话人各16条，固定索引为0..15、64..79、128..143、192..207；validation/test各取原64条。选取不根据性能指标，输入与目标是同一段原内容；图像和语音是外生task-mixture，并非共同语义配对。[冻结的原训练协议](../natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/PRE_RUN_PROTOCOL_V1_ZH.md)。

已核输入清单声明：8kHz、4096采样点、原有效长度与padding mask保持，选中filename和speaker跨split不重叠。归一化是原int16先cast float32、除float32 32768，再cast FP64；没有把验证或测试改成另一套幅值单位。清单SHA为c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b。这里证明的是一致的归一化程序；不能由此假定各说话人的物理录音幅值分布相同。

零预测的MSE就是逐例有效PCM能量的平均。本次train静音MSE约为validation的16.0836倍、test的30.3075倍。结合speaker互斥，这至少证明了本次有限数据在幅值能量上的显著分布差异；它不是“发现归一化除数写错”的证据。[原始基线](actual/results/RESULT.json)。

HCSN语音编码器把64个64-sample帧输入两层width32的stem，只拼接两个层在最后有效帧的boundary和ready状态，得到128维latent；再经2latent−1、Linear(128,64)、tanh，最后Linear(64,4096)、tanh。最后decoder不接收原PCM skip或有效长度。其目标是以末端状态重建完整前缀的绝对相位PCM。固定参数下表示是否保留足够跨说话人的波形信息，不能从形式上的维数或HCSN名称推出。[冻结模型来源对应的语音模型](../natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/speech_models.py)。

本次64行hidden的64个标准差介于0.002793与0.010766，无一触发1e-6 floor。中心化奇异值最大0.24961、最小非零约6.96e-6；以1e-12计rank63。64行中心化矩阵必有一个零方向，所以最后约1.4e-17的奇异值本身不是额外数值故障。另一方面，每个输出位置最多64个观测却拟合65个增广系数，尾部mask组的有效观测还可能更少。小ridge把训练误差压得很低、跨speaker验证误差却暴涨，支持“低样本、高自由度读出泛化失败”的解释。[fit记录](actual/results/RESULT.json)。

原输出与目标的未中心化训练alignment只有0.04743；train-only解析gain为0.384689，只将train MSE从0.00494699降到0.00491861，验证仍比静音高。此证据说明原输出波形对目标的训练相关性弱，不证明整个hidden条件下的真回归函数为零。

## 4. 为什么还不能断言“条件均值就是零”

平方损失下，最优可测预测器是条件均值。这由恒等式
E[(Y-f(H))²|H] = Var(Y|H)+(E[Y|H]-f(H))²
得到。若末端表示确实丢失了相位/符号信息，条件均值可能接近零，静音可成为该表示下MSE的强对照。

但本次只比较了有限样本训练出的四个线性logit读出和两个基线，没有估计完整条件分布，更没有证明相位/符号对称性。当前证据允许“冻结表示的信息不足”和“有信息但读出估计过拟合”同时存在。不能把有限候选失败外推成HCSN架构不可能学习语音；也不能把silence局部门通过包装成语音生成质量进步。

## 5. 一个有依据、尚未执行的下一候选

建议先限制估计自由度：固定一个rank8的train-only中心化PCA子空间，将64维hidden投到8维，再按训练行的投影标准差缩放；在该子空间拟合带截距的9维masked ridge。已有原hidden中心化、未标准化的奇异值显示前8个方向占约91.2571%的二阶能量，这只支持尝试一个有界低秩候选，不证明目标信息也集中在这些方向，更不预告每个训练折具有同样比例。

该新回归的几何约束不同于本次65维ridge，不声称二者优化目标等价。设训练均值为μ、P为64×8投影、D为投影标准差对角矩阵，拟合的8×4096系数为B、截距为b，则行向量hidden的logit为(h−μ)PD⁻¹B+b。可折回为W2=(PD⁻¹B)ᵀ、b2=b−μPD⁻¹B，仍只有原decoder.2的两个Tensor变化；推理时不需要新增PCA模块，也不修改stem。此折回是实数代数恒等式，新执行仍须核实际dtype与Torch/cache parity。

下一协议应在任何新增前向前固定：同一四lambda集合、rank8、四个原训练speaker分组的head-fit交叉验证、同一最终PCM/MSE/NDU/保留门。speaker元数据只用于原训练集内部划折，不进入模型特征；这是新的头部选择协议，不能冒充旧协议完全未变。每折只能用该折训练行拟合均值、PCA、投影尺度和回归；不能先用全部64行拟合PCA再宣称out-of-fold。以汇总out-of-fold指标选lambda，再在全train拟合一次；该程序检验的是冻结encoder条件下的head泛化，不是整个encoder的speaker未见训练。必须同时披露原step100 encoder的训练覆盖。

这只是下一候选的动机，未运行、未冻结、未取得性能。若需要hidden再次提取，应另行预声明有限前向数并将hidden私有保留；本次公开fit摘要不能重建原hidden，不能伪称可以零前向直接做新拟合。它也不保证rank8会优于静音；若仍失败，应保留负结果，转向有明确目标/相位信息的表示诊断，而不是不断扩大lambda网格直至旧验证集通过。

## 6. 测试暴露与原目标边界

原INPUT_MANIFEST已经声明validation_test_previously_exposed=true、heldout_kind=development_heldout、pristine_confirmation=false。本次又在选择封存后评价了原test。今后的任何方法设计都必须把这些集合当已见开发数据，不能再把它们升级成独立确认集。最终确认需要另外登记未参与历史选择的数据，并审计冻结encoder及读出训练的覆盖。

这轮闭合的是原输入可恢复、真实局部读出执行、工作/资源/结果完整保全与有限候选拒绝原因；没有闭合语音优于静音、语义能力、共同语义多模态训练，或真正Cell消费绑定全局NDU求解器的路径。
