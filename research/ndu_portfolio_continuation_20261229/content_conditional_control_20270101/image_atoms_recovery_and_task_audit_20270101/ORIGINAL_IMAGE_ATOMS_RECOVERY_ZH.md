# 旧image原子恢复与e470数值桥的边界

原文件固定于提交82655405824dbd8bd56d55fd86ae0d11ae35d849的global_ndu_training_round_v1/actual/results/EVENTS.000.jsonl。父Git blob为8607d816db88ab1d2ce0c780cd275d6ebe72dd57，2,097,135B，SHA256为1c6ffd96aa47aed0a3d112f0b04f44f3a848d890ef2e21785e4a4cea894154d6。本次只读恢复，不重复原科学。

## 原始行与来源

| event | 父文件行号 | label | 字节 | 原行SHA256 |
| ---: | ---: | --- | ---: | --- |
| 42 | 43 | original_mean.initial.validation | 6009 | 3e59bca4a7356f50e9d5a428b7272837145d0c0fde3eecc3cd1dfbe79d67335e |
| 77 | 78 | original_mean.initial.test | 6008 | c8ea69e932ea163f69a6151c1d2e8c4d6cca684ef503b75ed8b79291bda98d25 |
| 112 | 113 | original_mean.update.0.first | 5926 | 99a6c049ca37ada9df443ef10fcaf1b4408a06b6bab4900d213ac6b603aa6afb |

三行逐字节提取，没有重新序列化，存为ORIGINAL_FORWARD_EVENTS.subset.jsonl（17,943B，SHAe0430f0e92221df1d39f8328987f445da58362fce4467735bda5e347475b708e）。这是明确标注的子集，不冒充完整父日志。train事件112是update0第一次forward，在该步梯度和试探之前。每行保留128 continuation、每模态64 per_example_mse、generation、split。

## 同代身份与精确矩

旧INPUT_BEFORE（blob c56484df0fea0827d26ac8d82ea06d95f7b20b8a）的14 pins与e470全部相同。旧ARM.original_mean（blob50d63f0aeceea65a3ae2b73ebca85589077aa2e7）的44项initial_parameter_identities与e470 before_parameter_identities逐字段相同，均为CPU FP64。原33源也在e470内逐hash相同。image行序固定0..63、B8前向和source/target归一化相同。证明JSON保存双方44项原记录，未只留passed布尔。

将原image continuation的每个binary64 word视为精确有理数，计算μ=Σy/64、s2=Σy²/64、v=s2−μ²。以下小数仅显示：

| split | μ | s2 | v |
| --- | ---: | ---: | ---: |
| train | -0.31759919142374105 | 0.10179689736035642 | 0.0009276509673423316 |
| validation | -0.31570287178602263 | 0.10043777612266382 | 0.0007694728687219607 |
| test | -0.31533002390810383 | 0.10029511462964442 | 0.0008620906517590992 |

ORIGINAL_IMAGE_ATOMS_READBACK.json（48,176B，SHA4c31abe1e011ec14baae16e9018a8ee9591fdcbcafaacc72fa27f7e660b50b6f）保存完整分子/分母、192个hex原子、半权重的task-mixture矩贡献。逐项还核了原image原子等于其原per_example_mse的binary64变换-.25-loss。“精确”指保留执行后binary64数及其有理矩，不表示取得从未舍入的真实模型输出。

## 不能直接替换本轮未保存law

旧training_models.terminal使用Torch平方后逐例mean(1)；e470 run_rank8.cache_original使用NumPy平方后mean(axis=1)。相同源码、checkpoint和输入不等于已有硬件/kernel逐输出误差证书。

保存的speech值实际提供反例：新旧64个loss中，train有22个word不同，最大差1.734723475976807e-18；validation有26个，4.336808689942018e-19；test有28个，5.421010862427522e-20。此对照不定位误差来源，也不能外推image的差值。

已核e470完整manifest没有image逐例loss或reconstruction数组；公共共同NDU只有舍入后的混合mean/variance，不能唯一反推64个image原子。当前可证明的保守支持桥是sigmoid输出和[0,1]目标给MSE∈[0,1]，故y∈[-5/4,-1/4]。image均值同在此范围，二矩在[1/16,25/16]；相对旧原子y_old，新旧差可包为[-5/4−y_old,-1/4−y_old]。任务混合中的一二矩贡献各乘1/2。这不是紧密舍入桥，也不授权旧原子冒充e470原子。

因此保留旧law独立身份，不代换e470目标。若需要更紧的聚合矩误差包络，必须另核固定归约算术；若需要当前逐位law，须找到原缓存或另立有界执行，不能重标旧记录。本次仅原件读取、SHA校验、原行提取及保存数字的Fraction统计，0模型/评分/PCA/拟合/根，未调用旧H或SSH owner。
