# 九源直接编辑与梯度对照：实跑及独立核验

## 结果与适用范围

一次冻结的八臂实验在上游已公开的九个小模型上完成。独立保存数据审计不导入 Torch/NumPy、不加载 PT：36 组官方 correctness 向量、共 360,000 个布尔值全部相同，差异 0。这只验证预测是否正确，不声称官方 logits、权重或错误类别 ID 全部相同。

定位行阻尼解析编辑的测试 BA 平均增益为 3.517586 个百分点，Adam 为 3.600680；前者测试门 9/9，后者 8/9。约束 QP 阻尼为 3.347935 个百分点、测试门 9/9。这是均值与最差类别退化之间的权衡，不支持直接编辑普遍优于训练。

九个 source 和原测试集均已曝光；这不是新 holdout。本轮没有 GPT/ASTRA 编辑会话，也没有 HeptaTrader 交易质量实验。Laya 实际模型与 E6/159 控制策略须分别评价。

## 冻结比较合同

上游 [FabSchmeiss/FromDiagnosisToRepair](https://github.com/FabSchmeiss/FromDiagnosisToRepair/tree/76a4b00513e4d1abb55794efd6617ce3dbd22168)，固定提交 `76a4b00513e4d1abb55794efd6617ce3dbd22168`。MNIST 目标 7、Fashion-MNIST 目标 9 和 2，各 seed 1001、2002、3003，共九源。共用原固定 200 个 repair 样本（每类 20）、验证集和原选择规则。定位行 32 个权重可编辑，bias 和特征冻结；全行消融有 320 个可编辑标量。

原 rank_pass 使用 round14/round10、正 BA 增益、每类 recall 损失至多 0.02；通过候选按验证 BA、原 330 坐标 L2、菜单先后顺序选择，否则退回 source。每菜单含 source 的验证预算至多 10。全部九源选择和 224 个产物 hash 封存后才测试所选序列化模型。记录顺序核验不是另一个独立时间戳公证。

## 八臂汇总

以下单位均为百分点，九源等权，含 fallback 的零增益。原字段 heldout_gate_successes 在此称测试门，不将已有测试集称为新 holdout。

| 方法 | 验证接受 | 测试门 | 平均测试 BA 增益 | 平均最差类 recall 损失 |
|---|---:|---:|---:|---:|
| 解析·定位行·全强度 | 8/9 | 8/9 | 3.220919 | 0.565742 |
| 解析·定位行·阻尼 | 9/9 | 9/9 | 3.517586 | 0.732409 |
| 解析·全行·全强度 | 3/9 | 3/9 | 1.341631 | 0.315749 |
| 解析·全行·阻尼 | 8/9 | 5/9 | 2.101631 | 1.315749 |
| 解析·错误行·阻尼 | 6/9 | 3/9 | 0.023799 | 0.466465 |
| QP·全强度 | 0/9 | 0/9 | 0.000000 | 0.000000 |
| QP·阻尼 | 9/9 | 9/9 | 3.347935 | 0.821867 |
| Adam·同一行 | 9/9 | 8/9 | 3.600680 | 1.206686 |

QP 全强度全部回退，错误行和全行消融的不利结果均保留。验证通过不保证测试通过，不能只报最佳臂。

## 九点配对比较

差值为同一 source 上方法的测试 BA 增益减去 Adam 增益，单位百分点；只作这九个已曝光 case 的描述，不作总体显著性或新泛化推断。

| Case | 定位解析阻尼 − Adam | QP 阻尼 − Adam |
|---|---:|---:|
| MNIST_7_1001 | -0.656821 | -0.298627 |
| MNIST_7_2002 | -1.027327 | -0.713165 |
| MNIST_7_3003 | -0.603699 | +0.017086 |
| FashionMNIST_9_1001 | -0.530000 | -0.550000 |
| FashionMNIST_9_2002 | +0.150000 | -0.940000 |
| FashionMNIST_9_3003 | +1.510000 | +1.680000 |
| FashionMNIST_2_1001 | -0.240000 | -0.820000 |
| FashionMNIST_2_2002 | +0.110000 | +0.560000 |
| FashionMNIST_2_3003 | +0.540000 | -1.210000 |

解析阻尼均差 −0.083094 pp，4 胜 / 5 负；QP 阻尼均差 −0.252745 pp，3 胜 / 6 负。两者测试门保留率较好，但平均 BA 增益均未超过 Adam。

## 独立审计

审计重新解析 NPY/NPZ 标签与预测，包括 UTF32LE 名称和官方 Fortran 布尔矩阵；独立重算 333 个唯一候选、737 个指标、72 菜单的 378 个条目，核 45 次指标复用、44 个所选 checkpoint 对应的 53 个测试向量。依原 binary64 舍入和 NumPy 1.26.4 的十项均值规约，逐项核 recall、BA、最差类别损失、round 选择、fallback 与八臂汇总。

完整原科学 ZIP 有 250 成员 / 249 原载荷，共 31,913,390 B；224 seals、24 上游文件及审计输入前后均逐 hash 绑定。官方比较只含 SOURCE、ADAM_SINGLE_ROW__budget、ANALYTICAL_LOCALIZED_DAMPED、CONSTRAINED_ROW_DAMPED：9×4×10,000，0 差异。ASTRA 只核名称及列顺序，新增执行 0。

范数、实际 tensor support、QP 几何约束和 solver 解仍为原运行记录；审计只绑定其历史、opaque PT 字节、seals 与执行源码，没有重新独立求 norm/QP。QP 保护样本预测损失及对应布尔门已独立重算。日志保留原 36,000 backward 计数，不把它当作本审计的新测量。

## 成本口径

| 阶段 | 实际 wall 秒 | 范围 |
|---|---:|---|
| 环境 v1 失败 | 156.576698 | 含固定 wheel 获取，0 模型 |
| 环境 v2 离线修复 | 8.443795 | 0 新下载，仅调整本任务单文件上限 |
| 原历史 NPZ 准备失败 | 22.043956 | 四个 MNIST raw SHA 通过，0 模型 |
| 新语义数据准备 | 34.657300 | 固定 IDX/indices、精确 RN(v/255)，0 模型 |
| 九源八臂科学执行 | 8.848845 | CPU 12.653289 秒，RSS 441,492 KiB |
| 独立保存数据审计 | 0.496261 | CPU 0.477352 秒，RSS 51,948 KiB；0 模型/PT/BP |

科学阶段共享特征/因子分解，缓存验证指标并复用预测。原 157 条计时保存在 SCIENCE_PUBLIC_RESULT.json，聚合值在 TIMING_ACCOUNTING.public.json；它们不是各臂单独运行的端到端耗时，不能据此给出端到端加速倍数。表中也不包括交互、传输、审查与等待的完整工程墙钟。

实际 Python 3.11.15、Torch 2.8.0+cpu、Torchvision 0.23.0+cpu、NumPy 1.26.4、SciPy 1.15.3；Torch threads 2、interop 1。外层申请 200% CPU / 2 GiB / nice19，实际 affinity 是 0..31，不冒称绑到两个核心或保留了运行中 cgroup 观测。原 source 训练步数 0；固定 Adam 臂实际 36,000 backward、9,000 epoch 输出。保存数据审计新增模型/BP/PT 反序列化均为 0。

## 失败与来源

环境 v1 的 256 MiB 单文件上限无法容纳官方 libtorch_cpu.so 的 427,038,688 B。v2 仅在独立 overlay 将上限改为 427,819,008 B，离线安装成功，旧 Pythia 环境文件元数据前后不变。

原数据准备 q1 的历史 repair.npz 全包 SHA 不匹配，失败保留。原参考 NPZ 未取得，不能从数组相同推导容器字节相同。新语义 v2 用固定八个 IDX 的原 SHA、原 indices/labels、精确 float32 RN(v/255)，写入新目录，状态为 prepared_semantically_reference_archive_missing。科学执行前，原 data_for 对两组新 repair 的 dtype、array_equal、数组 raw SHA 门实际通过。历史 NPZ 身份仍 open；官方 correctness 一致不关闭这个缺件。

保存数据审计 v1 误向旧 82 项清单查后来 numerics 文件，在指标执行前 KeyError。原源码/协议/失败留于目前离线的本地执行器，远端包不冒称恢复了这些原字节。v2 是独立重建、全文静审的标准库执行器，绑定正确 24 输入 manifest 与 Git blob，不是 v1 的字节恢复或最小 diff。Git staging 另有一次折行 base64 拒绝，后续只去 ASCII 空白再严格解码并核 SHA/Git blob，没有修改数值输入或门。

## 原字节与公开派生件

AUDIT_SOURCE.py、SCIENCE_PROTOCOL.json、AUDIT_RESULT.json 和 OFFICIAL_COMPARISONS.jsonl 保持执行/结果原字。RUN_NUMERICAL.public.py 仅把原 ROOT 绝对路径换成明确 TASK_ROOT 占位符，它没有被执行，不能以其 SHA 冒充原执行源码。AUDIT_PROTOCOL.public.json 只替换任务路径前缀；PROJECTION_MAP.json 记录原/公开身份、每个 JSON pointer 与替换规则。原始科学源码和协议完整保留于私有档案。公开结果、计时和失败摘要均明确为派生件。

原科学源码 SHA256：`39600f4baadb7e88e99878285daeffb5a56492f5661a26867cbd44dd803b8ef4`；原结果：`b3ea6b14c32c9468695e07178e6bf296c3fa1d669b4673e6627961f97a683c75`。
审计源码：`61b3f2640ffef7161bd07b8466317afb4d3c6f335bd0e820ae1ef4ae65a3cfa6`；审计结果：`186dc67376cee9da4533af706ec1c01c22a6f70e6f2e2f24e9a6b334ecbee6bb`。
完整原科学 ZIP：`a33bf0b8ca18f6db8ebae006da58c2679689cf2ffa764494c178bc0b65cca2a1`。实际复核需取私有原预测/权重/历史文件，按 manifest 恢复输入，不能只相信汇总。
