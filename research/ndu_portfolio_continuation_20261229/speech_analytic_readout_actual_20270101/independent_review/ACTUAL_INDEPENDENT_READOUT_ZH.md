# 原冻结 9915839 语音读出：独立实际读回

## 结论与范围

本次实际执行完成，最终选择为 `silence`。四个 ridge 候选均通过训练集保留门、均未通过 development-validation 保留门。最终 train、validation、test 完整 summary（包括逐例 MSE 和共同 NDU 字段）都与该 split 的静音基线相等。

因此，共同 NDU 相对原权重增加，但本次没有证明优于静音的有内容语音生成质量。原 `speech_development_mse_below_silence=false`、`speech_perceptual_or_semantic_quality_tested=false`、`production_adoption_authorized=false` 均保留。本读回未读取私有 checkpoint，未进行前向、拟合或逆求解。

## 原件身份

| 原件 | bytes | SHA256 |
|---|---:|---|
| RESULT.json | 96803 | 4eb63840a948599b3a21c4b7487c323cb40a97ca54d00763c74a62cfc9b5fd58 |
| SELECTION.json | 31035 | 5e1270e4395a43c32a22e755e32a2e1a10b8300963852341c75ddaadb4df477a |
| EVENTS.jsonl | 91061 | 675902f63125b1de36583b8ace317b43e168bf3a3ebf19eb1cda1042cfa19119 |

科学源码冻结为 `9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474`。独立脚本 `readback_speech.py` 只消费以上三个固定原件，运行前后重核。`READBACK.json` 是派生审计记录，7616 bytes，SHA256 `fb45a57d1e8ee98b4fc80ff2231d848c823917412884b5434ece943d2fb8188e`。

## 原权重与最终静音

共同 U 直接取自原结果，没有新增求根。增益是最终 U 减原 U。

| split | 原 speech MSE | 最终 speech MSE | 原共同 U | 最终共同 U | U 增益 |
|---|---:|---:|---:|---:|---:|
| train | 0.004946989110510143 | 0.004929705529560645 | -0.27971150055182703 | -0.27970727488485514 | 0.000004225666971890973 |
| validation | 0.00037239308774690354 | 0.00030650454992974256 | -0.2776546185708927 | -0.2776385009710258 | 0.000016117599866860566 |
| test | 0.0002303421473925313 | 0.0001626565077991375 | -0.2774385248483705 | -0.2774219673406991 | 0.000016557507671377536 |

MSE 的下降来自静音候选被允许并获选。当前损失和数据机制仍需诊断；此结果本身不识别失败原因，也不是语义或感知质量证据。

## 四个拟合候选全部保留

| 候选 | train MSE | validation MSE | train 共同 U | validation 共同 U | 门 |
|---|---:|---:|---:|---:|---|
| ridge_1e-06 | 0.00010333086636458238 | 0.020782352832209118 | -0.27852657547865134 | -0.2826503395261606 | train 通过，validation 失败 |
| ridge_0.001 | 0.0011653100392877498 | 0.00187750239868702 | -0.2787863420803395 | -0.27802281594861544 | train 通过，validation 失败 |
| ridge_1.0 | 0.0035844927894084166 | 0.0004149877044504971 | -0.27937816355448764 | -0.27766503809139964 | train 通过，validation 失败 |
| ridge_1000.0 | 0.004909553382970309 | 0.0003065211010918178 | -0.27970234262296834 | -0.2776385050199719 | train 通过，validation 失败 |

冻结门为 `candidate <= min(original, silence) + 2e-12 + 2e-10*abs(ceiling)`，逐 split 检查。validation ceiling 是 0.00030650454992974256；最接近的 ridge_1000.0 仍高出约 1.6551162e-8，超过固定容差约 2.0613009e-12。没有据此放松门。原权重候选也未通过这两个门；静音是唯一合格候选。

原记录没有四个失败 ridge 的 test 评价，本读回不补写或推断。训练拟合改善、validation 恶化是实际观察的泛化差距；不能仅凭这四点将原因归结为某一种架构缺陷。

## 选择顺序、权重和费用

518 条事件从 sequence 0 到 517 连续，时间非递减。第 436 条 `selection.committed` 绑定原 SELECTION bytes/SHA，第 437 条才开始首个 test 前向。选择仅使用 train 与 development-validation，没有用 test 重新选择或重试。

44 个参数身份逐一比较，仅 `speech.decoder.2.bias`、`speech.decoder.2.weight` 改变。最终内存身份与保存后身份相符。实际 train/validation 门均通过，`actual_candidate_accepted=true`、`candidate_rejected_and_rolled_back=false`；三个 split 的折叠 head 前向最大差为 0。这些是原执行的身份/误差回执，本地读回没有重新加载权重。

| 工作 | 原结果与事件重算 |
|---|---:|
| B8 模型批次 attempted / completed | 72 / 72 |
| head rows | 512 |
| ridge solve attempted / completed | 180 / 180 |
| backward | 0 |
| 模型 forward dense MAC | 415531008 |
| head dense MAC | 134217728 |
| ridge 显式 dense products MAC | 186051840 |
| 折叠 bias dense MAC | 1048576 |
| 上述 MAC 合计 | 736849152 |

每个 ridge 的 45 个 mask groups 共覆盖 4096 输出列，求解维度为 65。审计按原收费式重算：每组 `n*d*d+n*d*k+d*d*k`、head `rows*64*4096`、折叠 bias `rows*columns`。全部 begin/end 对齐，原 normal-equation residual 均不超过固定 1e-10。

MAC 不包括 solve/SVD、未列 elementwise、I/O 和运行时开销。原科学 RESULT 的 elapsed_seconds 为 16.00326936900092；完整进程墙钟及 ECHILD 由执行监督原件另行给出。本读回不重新认证操作系统资源控制。

## 下一方法的可检验含义

可以继续检验新的“固定 backbone、逐帧共享读出”假设：保留原 checkpoint，使用每帧合法内部状态或 embedding，较小 head 跨帧共享，保持 train-only 标准化、同一 mask 加权目标和预声明 validation 门。它需要新的协议和实际执行；不能从本次静音被选中推出该方法必然有效。

本次只闭合三个原件身份、已记录费用、选择时钟、失败候选保留及结果解释。没有证明原数据机制已经修复，没有证明新读出优于静音，没有修改任何原科学文件。
