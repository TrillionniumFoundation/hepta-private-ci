# 两个固定 Schur 字段消费者：有限增量源审

结论：源级增量通过，未发现需要改动冻结科学源码的阻断。此结论不授权实际科学执行。

绑定 private-ci tree b3893b156f41ac036acb9b8060c2d6cf8ae4e485、source freeze 6a639705e600e2eaa46459c197e9318450dd1c33363c80426bd33599a555b3ec。完整独审正文为 INDEPENDENT_SCIENTIFIC_INCREMENT_REVIEW.json。

已完整阅读新 core、worker、shared admission/row writer、owner、协议、标签门与指标函数。35 个文本叶已取回；33 个 manifest 成员的字节数、SHA256、Git blob 均匹配。12 个 Python 源逐字等于已审 selected704 原件经过作者明列的 namespace/literal 替换；5 个原 reader/score/metric 模块保持整字节一致。本审查没有运行 AST、import、数组、评分器、目标函数、RNG、H 或 provider。

## 成功计划与实际边界

两份固定 384 B 字段各消费同一组 704 设计：384 TRAIN 和 64 已暴露流的 5 个设计。新 C.score 为 1408 次，旧三对照直接复用 2112 项保存分数/回报，不重跑旧 1920 parity。448 个唯一标签、1408 个新回报加2112个旧回报，共3520；这些数字都是成功计划，失败前缀必须按 entered/returned/写完/持久检查点分别记账。

两份字段全部预测完成并共同 fsync/hash/readback/seal 后才解码标签和旧分数。原 mixed TRAIN 的全部字节已读、词法扫描在前，这与语义 label/latent 解码在后明确区分。

5 个方法的 7 个比较方向保留。50 个家族方法汇总、70 个配对比较和1120个pair差值条目反复使用同一32个独立镜像seed对；每族16对，不是70个新实验或64个独立新样本。主设计 ORIGINAL_JOINT，所有次设计和阴性结果保留。

保护锚是 current，预算锚是原 zero-posterior parent。708项只核两份字段在354原保护行的实际动作一致性，不代替原379数学域验证。守住原错误不是修复；全部384和其中30未保护行仍属TRAIN。

## Root 必须后续绑定

producer projection 明示不是原RESULT，也不自行颁发准入。最终配置必须由Root绑定实际source/input/runtime身份、两份字段原执行外层成功及5632 baseline原外层成功。本独审的 scientific_execution_admitted 始终 false。

科学资源仍为原worker240/250s、owner290/295s、provider300s；新byte stage90s只用于运输。完整封存28检查点是成功计划；失败可没有RESULT/terminal，后续custody成功不能升级科学失败。phase_timings不等于纯评分耗时，postcheck未另形成闭合条目。

本任务是同12维完成的DIRECT/BP固定字段读出比较。它不评估Pocket ACT/ESCALATE、全轨迹金融NDU、真实部署收益或新holdout；也不提供匹配full48维BP对照。
