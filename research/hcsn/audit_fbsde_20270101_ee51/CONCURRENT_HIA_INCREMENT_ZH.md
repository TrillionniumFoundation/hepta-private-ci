# HIA 全费用接受门并发增量审阅

固定提交：`fa087980c0ea385d060dc6bc61687fdcbe4a598a`。目录：`research/cell_system_review_20261231/full_cost_risk_gate_r0/`。本审阅读取五份固定 Git 文件，重新核对各自 blob 身份，未执行 native、科学 evaluation、求解器或设备任务。环境重启后的本报告依据保留的原文重新生成，不声称与丢失的第一版审阅文件字节相同。

## 本次新增证据的准确范围

`accept_net_gain` 接收六个 u64，检查两个标志严格等于 1，再用两个 word 对收益和成本作无符号字典序比较。它为上游已经给定的数值执行接受谓词，不负责获得真实收益、完整成本或判断传入的 evidence flag 是否诚实。其源码、协议、资格报告、evaluation 原文均全文审阅；215,576 字符的 saved review 完整解析并审阅进度、身份、形式声明与范围字段。

原资格报告记录 295 个唯一 workload，baseline/candidate 的 native 和 VM 各 295 条匹配，共 590 native 调用、590 VM/reference 结果。这是四路对同一 workload 的结果，不是 1,180 个独立任务。我们另遍历 published saved-review 的全部 295 条比较记录，确认四路实际值与该表内 expected 一致；本次没有重新取回原 measurement、workload 或 ELF 作独立原件复核。

原报告中的 measurement 为 1,097,469 B、17 页，SHA256 `54fc3ea21fa5dd73e8f32ad69073e7bd8294b786830eb00e49fcc1c1976c058b`。有 425 个输入 word 超过 JavaScript 安全整数范围，原件不能经 Number 重序列化后冒称原字节。

## 三项形式声明不具有同一含义

| 声明 | 本包报告的意义 | 不能推出的结论 |
| --- | --- | --- |
| core_admission | 标识 checker 接受精确 canonical Core | 整个语言的健全性 |
| encoding_check | 同一实现重新生成、链接得到相同字节及符号/ABI 清单 | 独立后端语义精化、共同缺陷不存在 |
| lowering_refinement | 独立 SafeCore 模型对精确 Core/object/最终 ELF 的单一无环 unsigned scalar 函数报告全输入 return/abort 精化、模型内存边界、SysV 保持和模型终止 | 任意 HIA 程序、完整硬件 ISA、任意调用者、并发、信号、资源耗尽或完整 owner 的安全与正确性 |

最后一项确有新增限定域证明，不能把它降为仅样例匹配。其可信基础仍包括 Python 模型/checker、Z3 4.15.4、合规 SysV 调用者、RSP 下至少 16 KiB 活栈、正确 loader 与不返回 abort；完整 assumptions/unproved obligations 保留在 JSON。

## 实际收益与 blocker 归属

baseline 与 candidate 是同一个 13,720 B ELF，SHA256 `e871bfdf3729ba394a5b124220660e019a1dd45ab0ffeb9ed87f8d552d370282`。`improvement_ratio=0`、`outcome=unchanged`、`adopted=false`、`net_optimization_benefit_proved=false`；外部 discovery/model 成本仍未知。比较器通过不能证明端到端 NDU 净收益为正。

| 台账 | 可以增加的子范围 | 总体状态是否因此闭合 |
| --- | --- | --- |
| B6 | 本纯函数的源码与保存件资格 | 否；原全系统、默认和 mandatory 门仍需各自证据 |
| B7 | `NDU.full_cost_acceptance_hia_r0` 接受谓词与身份链 | 否；物理事件、WAIT、共同 owner 和真实任务事务不是该函数 |
| B11 | 给定完整数值后的精确比较逻辑 | 否；本次 unchanged、未采用、完整成本未知 |
| B12 | 该单一 unsigned scalar 函数的独立 lowering refinement | 否；不等于整个 HIA 后端、owner 和迁移链闭合 |

## 来源

- [HIA_QUALIFICATION_R0_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa087980c0ea385d060dc6bc61687fdcbe4a598a/research/cell_system_review_20261231/full_cost_risk_gate_r0/HIA_QUALIFICATION_R0_ZH.md)，blob `f2d005b091d8fe8f46f1f27b3895d5024bbf7485`。
- [HIA_SAVED_REVIEW_R0.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa087980c0ea385d060dc6bc61687fdcbe4a598a/research/cell_system_review_20261231/full_cost_risk_gate_r0/HIA_SAVED_REVIEW_R0.json)，blob `7da500f8ca06cd1ad33327881519c2fd21b3797a`。
- [HIA_PROTOCOL_R0.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa087980c0ea385d060dc6bc61687fdcbe4a598a/research/cell_system_review_20261231/full_cost_risk_gate_r0/HIA_PROTOCOL_R0.json)，blob `6f2448ff257ce9ab79ce9f79d5cafb22604c5b8e`。
- [HIA_EVALUATION_R0.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa087980c0ea385d060dc6bc61687fdcbe4a598a/research/cell_system_review_20261231/full_cost_risk_gate_r0/HIA_EVALUATION_R0.json)，blob `d1168a7cdf27136639ee7922d952f7ca6e5166b8`。
- [accept_net_gain.hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa087980c0ea385d060dc6bc61687fdcbe4a598a/research/cell_system_review_20261231/full_cost_risk_gate_r0/accept_net_gain.hepta)，blob `de9862dd2194c0ed039176292f1b1ef80d80db63`。
