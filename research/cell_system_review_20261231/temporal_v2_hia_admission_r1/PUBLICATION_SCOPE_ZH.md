# 发布范围：Temporal V2 Q61 回复接纳 R1

本目录保存已实际捕获的研究源码、原 R1 结果、来源摘要和独立审查。它是远端完整 R1 交付的捕获子集；文件范围以 PUBLICATION_MANIFEST_CAPTURED_R1.json 为准，不把未取回的 stdout 或 manifest 重建为原始证据。远端完整26文件/75539 bytes归档仍保存在 ROG，摘要见该 manifest。

真实完成范围：Rust 1.100.0 std-only 模块编译并读取既有 HIA R1 ledger；4089 个原成功回复通过、19 个原拒绝保留、81738 个改坏回复被拒绝。Python 的100583项检查包含同一账本及有限直接大整数oracle，不是100583个独立任务。

新 HIA 调用、新模型调用、新独立前缀均为0。原 HIA 执行身份仍为 cell-rsi-d053-hia-temporal-r1-rog-001；本次接纳回读身份为 cell-rsi-d053-q61-admission-readback-r1-rog-001。实际源码身份、编译版本和耗时见原 EXECUTION_R1.json；原结果字符串保持原 bytes。

## 阅读顺序

- HIA_Q61_ADMISSION_AND_COST_GAP_ZH.md：残差推导、实际结果、原 Cell/NDU 接口和未闭合门。
- COST_PHASE_CONTRACT_DRAFT.md：decision/commit/recovery/candidate 各阶段的原字段承载范围，以及尚未实现的版本化契约设计。
- INDEPENDENT_REVIEW_ZH.md：只读数学/ABI审查，不算执行证据。
- RESULT_READBACK_R1.json、RESULT_RUST_READBACK_R1.json：两份独立程序作用域的原结果。
- R0_WRITE_FAILURE.json：本地 R0 写结果 ENOSPC，0 bytes，不当成功。
- R2_OBSERVATION_STATUS_AT_PUBLICATION.json：项目固定Rust1.96验证的原job已launch，但本次发布时结果未能观察。此记录是发布时的历史状态，后续恢复应增量记录。

## 资格边界

Rust 1.100.0 结果不能代替固定747的Rust1.96生产资格；它也不证明Cargo/HIA原库接入完成。标量数值接纳不会发布Cell checkpoint，不授予owner权限，不生成NDU账单。原模型receipt七项值保持其原语义；新decision、durable commit的重复kernel校验、冷恢复和候选重放需要单独的版本化计量。

完整 R1 原 OUTPUT_MANIFEST_R1.json 保留了远端运行库存，包含本目录不重复发布的4.5MB Rust executable及若干日志。它与本目录的publication manifest承担不同职责。原native ledger、native ELF和完整编译器源亦仍由此前原生R1远端归档持久保存，不能从这次回读计数推导新执行次数或新收益。
