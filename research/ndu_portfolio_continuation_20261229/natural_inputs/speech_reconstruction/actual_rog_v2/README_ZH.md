# 自然语音状态瓶颈：功能已接通，当前重建质量未过基线

## 本阶段结论

真实 FSDD PCM → 可训练输入投影 → pinned HCSN 实际 `b/ready` 状态 → 可训练 waveform decoder 已经完成训练、独立进程重载和干预资格。**两种学习模型在持出 speaker 上的 PCM MSE 都高于静音和 train-only 平均波形；HCSN 的循环交换状态没有降低总体质量。** 本阶段解除的是短波形路径接线阻塞，不能把功能资格转写成有用语音表示或生成质量优势。

以下数字来自原始 [AGGREGATE.json](results/AGGREGATE.json)、两份 [HCSN](results/hcsn_state.qualification.json)／[MLP](results/mlp.qualification.json) 独立资格和 [RUN_RECEIPT.json](RUN_RECEIPT.json)。[review_saved_results.py](review_saved_results.py) 对全部 27 个公开 ZIP 成员、14 个冻结输入、源元数据、两臂全部验证历史／测试指标和失败历史做独立算术与身份复核，产出 [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json)。该复核没有重新加载私有 PCM、权重或运行模型，不冒充独立重做质量实验。

## 实际来源与隔离

源是 [FSDD 官方仓库](https://github.com/Jakobovski/free-spoken-digit-dataset) 的固定提交 `26eb9aaf76e81b692f806f9140c2d2777410d7a1`，许可和改动说明保留于 [ATTRIBUTION.md](../ATTRIBUTION.md) 与 [上游 README](../UPSTREAM_README.md)。源 ZIP 实际为 16,628,041 bytes、SHA256 `beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a`。全部 3,000 个 WAV 的 Git blob、尺寸、CRC 和 mono/8 kHz/signed PCM16 header 已在准备时校验；不取音乐，不执行上游代码。

来源传输 V1、V2 各 60 秒超时；独立 V3 仅将传输墙钟增至 240 秒，实际 124.27 秒完整取得同一版本，没有缩数据范围。原失败保留于 `../../source_acquisition/FSDD_FETCH_V1.json`、`FSDD_FETCH_V2.json`，成功与预算修订分别在 `FSDD_FETCH_V3.json`、`FSDD_TRANSPORT_REVISION_V3.json`。固定子集资格见 [PREPARE_READBACK_RECEIPT.json](../data_qualification_v1/PREPARE_READBACK_RECEIPT.json)。

| split | speaker | 录音数 | 有效 PCM samples | 短于 4096 的录音 | 被截断的录音 | 丢弃尾部 samples |
|---|---|---:|---:|---:|---:|---:|
| train | george / jackson / lucas / nicolas | 256 | 888,112 | 161 | 95 | 82,924 |
| validation | theo | 64 | 190,330 | 56 | 8 | 4,737 |
| test | yweweler | 64 | 180,493 | 60 | 4 | 2,353 |

每 speaker 按冻结 filename hash 排名取 64 条，不看类别或波形质量。每条只保留原始前 4096 samples，最长 0.512 秒，短录音补零但不把 padding 计为目标。不重采样、去噪或逐录音归一化。这不是上游标准 index split，不是完整口述数字质量基准，也没有同一 context 的四模态配对。私有子集 1,944,999 bytes、SHA256 `a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9`；原 PCM、全部 WAV 和权重均未进入 Git。

## 原失败与唯一科学源修订

V1 在首次初始验证 forward 就失败：pinned HCSN 的 `cache["blocks"]` 是以整数层号为键的 dict，旧模型直接迭代 dict 得到整数，随后的 `block[key]` 报 `TypeError`。有 **0 次 optimizer 更新、0 个训练 checkpoint，两次独立资格均跳过**。训练程序在出错前已经计算 baseline 并保存私有原始前缀，因此不能说 V1 完全没有计算。原 [stderr](../execution_failure_v1/logs/train.stderr.log)、[运行回执](../execution_failure_v1/RUN_RECEIPT.json)、[产物核验](../execution_failure_v1/ARTIFACT_REVIEW.json) 与 [旧源码](../source_history/speech_models_v1.py) 全部保留。

V2 只把访问改成检查 canonical 层键集，再按层号提取 `b/ready`，见 [修订记录](../SPEECH_SOURCE_REVISION_V2.json)。当前 model SHA256 `704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344`；其余科学源码、数据、seed、训练／评估预算不变。历史 candidate 的 `scientific_training_executed=false` 是当时预运行状态，原件没有用事后结果覆盖。实际运行绑定 [RUN_FREEZE_V2.json](../data_qualification_v1/SPEECH_RUN_FREEZE_V2.json)。

## 全部质量结果

测试使用同一 64 条持出录音、180,493 个有效 samples，信号均方为 0.0001556248335939075。SNR 是 `10 log10(total signal power / total squared error)`，不是逐录音 SNR 的均值。所有指标保留原浮点值于原件，表中仅便于阅读而取舍位数。

| 输出 | 有效 sample MSE | MAE | global SNR / dB | 每录音 MSE 的 p90 |
|---|---:|---:|---:|---:|
| 静音 | 0.000155624834 | 0.00676638127 | 0 | 0.000263352698 |
| train-only 平均波形 | 0.000182085153 | 0.00877707408 | −0.681956 | 0.000299169798 |
| HCSN normal | 0.000222959502 | 0.01045212999 | −1.561471 | 0.000335842064 |
| HCSN 循环交换 state | 0.000222957361 | 0.01045142837 | −1.561429 | 0.000335412652 |
| HCSN 全零 state | 0.057598636641 | 0.19480299840 | −25.683333 | 0.058220056892 |
| MLP normal | 0.000259508131 | 0.01171400135 | −2.220721 | 0.000374553962 |
| MLP 循环交换 state | 0.000259197166 | 0.01169281954 | −2.215513 | 0.000380052409 |
| MLP 全零 state | 0.005774046599 | 0.06520129046 | −15.694014 | 0.005939311414 |

HCSN normal 相比 MLP 的误差较小，但两个 learned decoder 都未超过更简单的 baseline。HCSN swap − normal MSE 约为 **−2.14136259343e−9**；MLP 交换的总体 MSE 也略降。交换只证明 decoder 消费了不同状态，不能据此宣称状态携带了当前任务所需的可靠语音内容。全零 state 是远离训练状态分布的干预，它让 decoder 产生较差输出同样不证明正常潜状态保留了有用的语音信息。

| 验证 MSE | step 0 | step 50 | step 100／选中 |
|---|---:|---:|---:|
| HCSN | 0.0225114582574 | 0.000461983849430 | 0.000420328967998 |
| MLP | 0.0131241776546 | 0.000746468607572 | 0.000469206861761 |

两臂都只按 validation MSE 在 0/50/100 选择 checkpoint，平手选更早，均选 100。验证静音 MSE 0.000355607873352、train mean MSE 0.000382931079426，也优于两个选中 learned decoder。全部十类 digit 的数量、有效 samples 和 MSE 以及全部 step 的验证指标保留；独立复核按 sample 数加权重算类别合计，并检查 SNR 恒等式，没有选择性删除类别。

## 参数、训练目标与实际成本

两臂 Adam、lr 0.001、clip 1、100 steps、batch 16、seed 2963、CPU 两线程，完全相同 index stream SHA256 `3b442ebf7cb057b0e0c80b00b7a372384a49000922caa0165c255de398cc22ca`。每臂 1,600 次录音 presentation、**5,532,940 个有效 sample target 更新**；6,553,600 是包含 padding 的数组位置，不能当作自然训练目标数。

| 成本 | HCSN state | MLP |
|---|---:|---:|
| 分配参数 | 285,024 | 283,848 |
| 活动参数 | 282,912 | 283,848 |
| 完整 64-event dense forward MAC / example | 925,696 | 279,684 |
| 已计入但无 state-only 消费者的末层 gate/out MAC | 131,072 | 0 |
| train + validation wall / 秒 | 2.732753457 | 0.145357654 |
| 整臂内部 wall / 秒 | 3.655246515 | 0.174308743 |

活动参数接近，latent 大小与实际计算不相同。HCSN 训练／验证实测约 **18.80 倍**、dense MAC 约 **3.31 倍**，不能称为同计算预算优势；单次按 HCSN→MLP 顺序执行，wall 包含初始化与缓存影响，不能外推硬件无关倍率。MAC 计入原始 forward 的未消费末层 gate/out，未包括 scan、非线性和反传，具体定义随原件保留。

ROG 原有只读环境为 Python 3.12.3 / Torch 2.9.1+cpu / NumPy 2.3.5；两核 affinity、2 GiB、科学上限 240 秒，未改旧环境。三个科学 child 的 exit code 均为 0，实际 5.992011 + 2.474017 + 1.379479 秒，科学总 9.849880 秒；外层 exit 0、wall 10.083498 秒。数据、weights/references、WAV 分开私有包，实测 1,944,559／2,347,653／295,469 bytes，均小于 4 MiB；公开包 SHA256 `b4485673efaeb4a809581c838837075215fba06835e268e37e9eca43f498f6d1`。完整环境与保管回执见 [ROG_RUN_RECEIPT](ROG_RUN_RECEIPT.json) 和 [ARTIFACT_REVIEW](ARTIFACT_REVIEW.json)。

## 实际计算图和独立重载

HCSN 将真实 PCM 分成 64×64 events，经 64→32 输入投影和两层实际 HCSN；按每条有效长度取最后一个有效 frame 的四个 `b/ready` 状态，四个 `[8,32]` tensor 拼接后成为唯一 decoder 输入。decoder 没有原 PCM、length、speaker、digit 或 encoder hidden 旁路。末层 gate/out 的 2,112 个参数明确冻结／排除 optimizer，forward MAC 仍计数。

两臂的 input、实际 encoder embedding、被消费 state 梯度均非零有限，target 已 detach；input/body/decoder 三组参数都实际更新，inactive 参数变化为零。两次独立进程的 checkpoint/config/reference/subset SHA 互相一致，严格加载后与原 reference 的最大误差为 0，手动 state-only decode 与完整输出误差为 0。交换输出与 donor 的逐值误差为 0；有效前缀反转确实改变实际 state 和输出。

填充干预使用固定前 8 个训练录音，将 min(valid_length,2048) 之后的 16,499 个无效 sample 改为 0.75，实际 state／output 差为 0；原补零区域 input gradient 也为 0。它核验最后有效 cache 和 padding 隔离合同，不能当作新的自然训练目标或语音质量指标。

## 仍开放的目标与下一阶段规则

当前尚未证明自然语音内容、可懂度、完整音节、长录音、跨 speaker 泛化优势或统一多模态生成能力。当前波形 MSE 没有给出合格输出，也不能直接与文本 NLL 或图像 MSE 作为跨模态统一效用比较。静音与平均波形在未来资源／效用选择里必须保留为可行分支，不能通过动作 mask 或预算定义人为排除它们。

下一阶段必须重新登记指标、训练目标、预算和完全未用于本轮模型训练／验证／测试的录音文件；本轮测试已被观察，不能再当新的确认集。时频／内容指标需要独立可信 evaluator 和各自资格，不能事后挑一个让当前模型获胜的指标。现有 test 结果只是方法问题的来源，没有据此追加训练或更换本阶段最佳 checkpoint。
