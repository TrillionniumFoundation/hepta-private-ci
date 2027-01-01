# Phase 跨进程测试独立审阅

> 本文保留注明基线的审计记录；后续推送、组合测试及当前研发计划见同目录上一级的综合审计。原始完整日志随用户保存的独立证据包提供。

审阅对象：`audit/hia_hcsn/source/codex-rs/hepta-neuron/src/cell_phase_belief_process_tests.rs`，449行，SHA-256 `0e8658e20091aab370a22503d7aeb83feab8fb359334b9a780908991d3f9090c`；对照 `PHASE_PROCESS_EVIDENCE.json`、targeted/package gate、final manifest及相关基线实现。未修改原代理文件，也未重新运行测试。

## 结论

未发现阻止合并的测试正确性问题。测试真实证明的是：同一已编译Rust实现下，fixture inference transport 驱动的 Phase shadow-clone journal，在生产者正常退出后由另一个OS进程重开，保留完整后验状态与lineage，重放已完成操作，并继续得到与不中断控制分支相同的结果。不能升级为崩溃/断电恢复、daemon部署、真实模型/HIA后端执行、parent fencing或新权重迁移证明。

## 核验通过的关键点

1. **真实进程边界**：最终源387–412行分别spawn当前test executable并wait；producer结束后才启动consumer；校验worker报告PID与实际child PID一致、不同于parent，且两worker PID不同。保留证据PID为1532916和1532918。
2. **没有未保留内存偷渡**：consumer在257–263行先用原journal/witness、重建的source/target定义和两个identity digest恢复；265行之后才读取comparison报告。保留文件用open而非create（50–57行）。概率状态不是从expected JSON导入。
3. **正常退出范围诚实**：文件1–3行明确normal exit/restart并排除power loss；父进程要求子进程exit0（400–406行）。报告也只描述正常退出，不应改写为crash recovery。
4. **不是只比较Debug文本**：observe在91–102行独立保留raw F64 bits、sequence、u64时间、journal/witness完整文件摘要。snapshot/checkpoint/lineage/receipt当前均为derived Debug，checkpoint的10个实际字段在文本中完整出现，没有发现隐藏状态遗漏。Debug文本只适合当前同一binary比较，不是稳定跨版本序列化协议。
5. **重放及独立子代**：273–297行强制得到Replayed、检测改observation的OperationConflict，encoder计数为0且磁盘/状态不变；后续right新步骤后consumer总encoder/transport均为1。序列证据为[2,2]→[3,2]→[3,3]，left不变、right发生真实probability-bits变化。
6. **证据来源一致**：使用Python无损解析，保存的PHASE_PROCESS_EVIDENCE与targeted stderr中唯一`phase_clone_process_evidence=` JSON完全一致。大u64时间相对2^63的偏移为900017与1300017，未发生JavaScript浮点重编码。producer.after等于consumer.before，lineage相同，存在低于Q24的F64残余。

## 需要保留的精确范围

- **新增跨进程测试没有注入错误clock**。299–317行的三种错误分别是source frontier、实际F32 rate/weights、genesis identity；不能把这三项写成“错误权重/clock/genesis”。已有same-process clone测试294行检查other-clock的prepare拒绝；那是另一项已有证据。
- **文件不变性是拒绝序列的总体断言**。319行在三次拒绝以及一次正确reopen后比较全部OwnerEvidence（含两文件摘要），没有在每次错误返回之后立即分别读文件。当前底层`read_retained_payload`只读，wrong identity/header在读阶段拒绝；wrong source在进入open_with_bootstrap之前的genesis验证阶段拒绝，未发现实际写入缺陷。对外准确说法应是“三次拒绝后正确重开仍保持原文件与状态”。若声称每次拒绝返回瞬间都单独测量，现有新增测试不支持。
- **执行身份与最终格式身份不同，已被诚实分开**。targeted/package运行对应测试源码SHA-256 `c67da0526a9f0744dd49bb9e988aabd8352c03780b366acb1395a829a89e52d2`；最终格式后为上列`0e8658...`。日志记载targeted 1 passed，package 507 passed/1 skipped；没有fix/fmt后的再次执行。本次review是final-source静态审阅与日志核对，不把它写成final bytes重新执行。

这些是证明范围限定，不是本轮必须扩张的新测试工作包。
