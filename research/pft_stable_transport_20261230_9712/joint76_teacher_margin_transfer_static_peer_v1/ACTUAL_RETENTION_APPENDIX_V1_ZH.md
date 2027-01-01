# Teacher迁移唯一实际：留存核对附录 V1

## 1. 三个必须分别保留的结论

Root的唯一实例正常返回conditional_four_sequence_transfer_sufficient。12/12个严格正margin充分门成立，在声明的共同父锚、hidden、FP32、outside、decoder状态及正常完成条件下，足够推出四条固定3-token链含EOS一致。

原unit-margin至少1的充分门为0/12；基本保护充分门仍0/192，基本结果not_established保持。不能把strict-positive等同unit≥1，不能把目标序列迁移当保护通过，也不能从充分门未过反推真实native失败。

external_execution_conditions_verified_here、new_native_generation_executed、new_native_teacher_execution_completed、actual_original_scientific_gates_verified全部为false。三步正常完成等八项为所需外部条件，没有在此计算中被实测验证。

## 2. 完整原件与固定来源

repository：TrillionniumFoundation/hepta-private-ci。
actual tree：70b7e379e6c8771f2d2145eed195e1c5a133eeb9。
目录：joint76_teacher_margin_transfer_v1/actual_v1/。

| 文件 | Git blob | bytes | SHA256 |
|---|---|---:|---|
| RESULTS.private.json | 886fe4c97660e55f7730b9b9371563999aa1739e | 30215 | 3bb630e87d619f5c6f487aba3670fc168f56185383128472e5b5e77065119b7c |
| INVOCATION_RECEIPT.json | 6eeb54f2c126144aeaad5368994f497135e0fa5d | 1166 | e207056f305942d48ed1019374c7fa9a7b226fdbea577975d0782ebd503b863e |

已读取两件完整原文并核SHA。raw为30214B完整compact JSON加一个LF，小于65536B。回执绑定原source tree60f9bdca2b96f14e9c00ee76bf5b8ad8e361e0c2、core bloba985af32f41029c2d03f434a7e606a4dd73746aa、26503B/SHA64067ed1207e3daaf0ca614f4137cff61f5fa2ed2a804e6e5e3f0348e67baf2f，以及已交静态peer tree65a235042bae62ca0441923c7249b397d91330d1。compile/factory/core各1次attempt和return，automatic_retry=false。

## 3. 只读留存检查

145项metadata/字符串/原件检查通过。没有重新转换D、q、m、b，没有重新计算c、下界、最大值、比较或生成链。原参数数组、NPZ、模型均未读取或执行。

每个prefix的3个D、3个q、3个继承b分子、3个c分子、旧margin、竞争误差最大分子、新margin下界分子均完整保存；对应prompt/input ids、hidden、旧teacher/parent/outside logits SHA和两道门也完整。新记录的36个继承b字符串逐项等于基本界原矩阵teacher列；两个max只核为相应竞争项中已保留的字符串，不重求最大值。

12项记录的strict-positive/conditional argmax均true，unit充分门均false；四chain的conditional EOS均true、conditional all unit margins均false。与原teacher65..76/free109..120、四条固定token序列及已冻结edited row顺序逐项对应。外部前提和0/192保护记录完整保留。

| 原记录工作 | 数量 |
|---|---:|
| 主要算术attempted/admitted/returned/validated | 各146 |
| constants shift/multiply | 1/1 |
| D−q / absolute mismatch weight / c add | 各36 |
| margin scale/subtract | 12/24 |
| F64 hex转换attempted/returned/validated | 各36 |
| 旧dyadic转换attempted/returned/validated | 各48 |
| bound numerator转换attempted/returned/validated | 各36 |
| SHA与JSON attempted/returned/validated | 各4 |
| 逻辑hash bytes attempted/returned | 各660371 |
| 旧catalog / selected forward metadata / prefix binding | 152/24/12 |
| teacher/free metadata positions | 120/120 |
| 继承overflow bool / edited competitor max比较 | 72/24 |
| old-unit/positive/new-unit比较 | 各12 |

以上是原回执计数和本次只读一致性核对，不是peer新增执行。metadata positions不是新processed tokens。base64/F32解码、新dot、旧margin重算、RNE、solver、model、NPZ/file_reads均为0。

## 4. 成本与适用边界

原Date.now观察差668ms，tool报告0.7秒；CPU/RSS为null，wait4/OS硬限均不可用。不能称CPU基准或完整进程资源实测。

这项结果推进的是固定12个前缀、四条已规定EOS链的条件性argmax推论。未测的新candidate kernel、共同父锚、hidden、outside、cache及实际运行仍是边界。没有扩展到未见前缀或总体分布，也不改变原native验收协议。后续原生验收与本代数迁移是不同证据层。
