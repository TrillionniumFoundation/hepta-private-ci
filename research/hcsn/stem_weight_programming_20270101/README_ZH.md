# HCSN干细胞直接构权：当前入口

日期：2027-01-01（America/New_York）。本目录汇总本轮架构决策、实际权重、运行时接线和执行证据。推荐输入条件化双状态HCSNStem主干，按需保留局部联合belief、事实/程序状态、角色头与原owner。完整开放语义foundation model及持续自主RSI尚未完成。

## 已发布实现

| 成果 | 固定源码 | 核验范围 |
| --- | --- | --- |
| 受保护编辑器 | 7bd0250504cce73da07a19ec45705852ed5a27e6 | 17项回归与真实存储检查 |
| Pair与Mixed组合 | 5d7cd63d0b8b4fa4c33e41bc99dfe81def5be0a2 | 13定向、566默认包、1既有ignore |
| Pair影子分裂与17系数价值头 | eb5e0863f4049e45f4e8072bb5865e10d8480bc4 | 27定向、580默认包、1既有ignore；22文件精确读回 |
| 对象构权、四系数分化及整数HIA | cbec7cd37ea2a5b89942d66fbf5474c73fca7385 | 32合同+10分化；16原生核、4156完整Step对照 |
| 真实xcalc接线与独立轨迹复核 | 3c3aedf949ffbc8cf1dc6518b43501b912b24972 | 36有限合同、22完成；父6/12、子8/12、直接8/12；20份证据精确读回 |
| 旧Program原生消费者 | 3236769ddefe475fd3590faa4de6b119e35e63bc | 4新编译、552检查、53792warm调用、38432cold行零差异 |

不同门的测试范围重叠，数字不能相加为独立科学样本。源码符合性、任务收益与开放泛化分别记录。

## 架构与复用

- [ARCHITECTURE_ZH.md](ARCHITECTURE_ZH.md)：共享主干、七家族11角色、状态和时钟、已有模态/设备消费者。
- [MATHEMATICS_ZH.md](MATHEMATICS_ZH.md)：受保护局部编辑、可识别性、相关信息和条件价值。
- [BRANCH_SCOPE.json](BRANCH_SCOPE.json)：265个HCSN命名分支及13个精选固定引用的范围。
- [DIRECT_STEM_BRANCH_REVIEW_ZH.md](DIRECT_STEM_BRANCH_REVIEW_ZH.md)：已有大张量、真实应用、角色和冷恢复，以及失败与限制。
- [AUDIT38_ARCHITECTURE_IMPLICATIONS_ZH.md](AUDIT38_ARCHITECTURE_IMPLICATIONS_ZH.md)：记忆再生界、概率坐标读出、精确时刻的原件复核。
- [PENDING_AND_SPEECH_INCREMENT_ZH.md](PENDING_AND_SPEECH_INCREMENT_ZH.md)：封稿前只读增量，区分语音冻结候选与8例pending信息树实际数值结果。
- [EXECUTION.json](EXECUTION.json)：固定源码与实际执行汇总。

旧分支的六份关键构建源已在主线。按内容身份和具体消费者增量复用，不按祖先关系推定未合并，不删除冻结上下文和原始失败。

## 权重与原始证据

- [weights/](weights/)、[SESSION_RESULTS.json](SESSION_RESULTS.json)：实际父子权重和受控会话。
- [PAIR_GATE_VALUE_ZH.md](PAIR_GATE_VALUE_ZH.md)、[pair_clone_value/VALUE_RESULT_ZH.md](pair_clone_value/VALUE_RESULT_ZH.md)：17系数头及8个预声明机械案例的实际输出。
- [pair_clone_value/QUALIFICATION_ZH.md](pair_clone_value/QUALIFICATION_ZH.md)：完整日志投影、96份原字节binary记录、首编译失败和最终fix/fmt身份。
- [pair_clone_value/PUBLICATION.json](pair_clone_value/PUBLICATION.json)：九阶段发布与22文件读回。
- [program_native_repair/REPAIR_RESULT_ZH.md](program_native_repair/REPAIR_RESULT_ZH.md)：四份实际HIA产物、完整warm/cold轨迹与15个冷合同进程。
- [program_native_repair/PUBLICATION.json](program_native_repair/PUBLICATION.json)：三个已修消费者及原始包身份。
- [xcalc_session/LIVE_XCALC_SESSION_ZH.md](xcalc_session/LIVE_XCALC_SESSION_ZH.md)、[xcalc_session/evidence_attempt1.tar.gz](xcalc_session/evidence_attempt1.tar.gz)：唯一首次真实应用矩阵与原始像素/动作轨迹。
- [xcalc_session/trace_audit/SUMMARY_ZH.md](xcalc_session/trace_audit/SUMMARY_ZH.md)：后续独立逐链复核，零新增应用运行。
- [PAIR_MIXED_QUALIFICATION_ZH.md](PAIR_MIXED_QUALIFICATION_ZH.md)：此前组合门的固定历史范围。

本轮新增构权和编辑没有GPU训练、梯度或优化器。既有生成器与另一路BP研究分别记账；CPU闭式拟合仍是数据拟合。
