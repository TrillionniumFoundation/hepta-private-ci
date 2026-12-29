# 最终结果与artifact探针的独立复核

日期：2026-12-29，America/New_York。只读复核，没有改动冻结v3的17份Python源码，也没有重新运行发布或冷消费者实验。

## 最少必要修订

当前 `research/hcsn_stem_field_20261229/README_ZH.md` 与 `constructed_artifact/REPORT.md` 已准确承认真实DatasetIndependent发布及冷消费，保留完整stateful CellKernel、十一角色typed adoption和Agentd next-use尚未接通的限制，也明确不把重合648项数值算作新增独立任务。主说明无需实质改写。

**唯一必要的文字修订**：为早期`DIRECT_CONSTRUCTION_ADMISSION_ZH.md`增加历史状态标记。它仍写“本轮没有执行artifact owner资格实验”并将S2列为待实施；作为当时的源码审计和计划是准确的，但与随后完成的探针并列阅读会产生当前状态冲突。建议仅加：

> 本文件保留artifact资格执行前的源码审计与实施计划。随后本轮已实际完成DatasetIndependent发布、跨进程冷pinned加载、逐次CURRENT校验和本次声明范围内的有限消费者资格，见constructed_artifact/REPORT.md。原“S2待实施”为撰写时状态；完整stateful CellKernel、后继bundle/cutover、Agentd next-use及其未覆盖生命周期测试仍独立验收。

不能据此把早期计划所有负例、并发、撤销、失效和更广生命周期测试自动改为通过。

## 独立核验

审阅 `/tmp/hcsn_85cbbb4d4f72/constructed_artifact_probe` 中RESULT、PROTOCOL、BUILD_RECEIPT、发布与冷消费输出、真实harness源码和归档说明。生产源码固定在`4d328bcbf01400e869a8cb0206411a577e471ec0`；后续main增量另见[MAIN_DELTA_a73eafa_ZH.md](MAIN_DELTA_a73eafa_ZH.md)。

- 发布harness实际调用`LearningArtifactOwnerService::publish`和重放。cold harness实际调用`ArtifactOwnerCurrentReaderV1`、`load_pinned_candidate`及`RevalidatingCandidate::with_current`，将loader返回的真实payload字节交给原生Population安装与评分。
- RESULT绑定的8份文件实际摘要相符；17份冻结源码与PROTOCOL中的SHA256一致。
- 发布及冷消费者退出码均为0、PID不同，冷消费者在发布进程结束后开始。两个payload各2,224字节。artifact代次1/2、源模型代次0/2、encoder代次1/1分别记录。
- CURRENT重验110次，分别在2次安装和108次有界使用前。cold native进程218次＝2次安装＋108次打开＋108次评分；此前直接Population探针219次另含旧请求固定父头的一次复查。
- owner前后19份文件摘要字典相同，并逐份读取实际文件确认相符；未读取私有签名seed目录。
- 错误payload与错误保留签名分别由PayloadMismatch和InvalidSignature拒绝，native consumer调用数均为0。这是有限完整性/功能验证，不覆盖所有并发、撤销和生命周期。

RESULT的SHA256为`d8d03bc439c88f059b37aad4e40f370f095e325d803db931c8d6d855efc412fa`，cold readouts的SHA256为`98716e587b8cb6fe0654aaefd8d7c912c72333153bc515b65e2f75e18bd9171f`。本次只核对已保存证据与实现，不把这些实验计作审阅者重新运行。

## 重复数据的计量

将新`COLD_READOUTS.json`与既有`evidence/population_readouts.json.gz`解压结果按`(profile,case,event_index)`比较，两边键集合完全相同，共108行、27个不同case名称。每行features_q24、expected_scores、actual_scores以及完整native_output均相同。

两条消费路径增加不同工程环节的验证，但不能把两次648项标量相加为1,296项独立能力用例，也不能把108事件行写成108项独立任务。case属于开发者预先指定的有限协议，不是独立采样盲测任务。

## 仍然开放的接口

实际执行使用新建隔离测试authority和store；生产签名/验证逻辑保持不变，但未改变生产凭据、policy或live selection。stateful_hcsn_runtime_encoder_installed=false、agentd_adopted=false、full_foundation_or_rsi_quality_claim=false与证据相符。

6维读出为Decision四个action scores、Value第0项和原始uncertainty；HCSN动态特征由外部宿主生成。完整持久状态核、checkpoint/cutover、十一角色typed lineage、普通Agentd不同run的next-use及RSI质量提升仍需独立接通。普通artifact已可诚实发布零步产物，不等于旧CellUpdate的非零训练步门可以绕过，也不等于完整生产stateful采用已经闭合。
