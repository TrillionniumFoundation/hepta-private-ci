# 固定校准路由器：一次独立终测失败，保留集已消耗

## 结论

原生执行完成，全部预定干预和标签隔离控制通过；**主验收门失败**。固定候选在 1,902 个新任务样本中答对 1,564 个，达到预先规定的至少 1,522 个，但在 1,921 个旧任务样本中造成 **61 次原本答对、现在答错的回退**。协议要求回退为零。

不得把进程 exit 0、控制通过或新任务达标写成主实验通过。此次终测消耗了固定池；本轮不再拟合、重新选候选、改阈值或以它作为修复方案的未见保留集。生产采纳、学习奖励、消费者实际使用证明、共识工作量与 foundation model 声明均未建立，保持 `DENY_ALL`。

## 执行前冻结的身份

| 对象 | 精确身份 |
| --- | --- |
| 原生源码 | `30d4f13e517ffad9e72efd46b8f63c6517e74250` |
| 开发结果发布提交 | `6b7d2311ebdb9ce29625a193d17c244f01ebac02` |
| 先于终测的协调者预约提交 | `73eb55e8be7f625de3c001a90fec87930b9b26c5` |
| 候选 | `1/full` |
| 固定 Q24 阈值 | `-541442` |
| SELECTED SHA-256 | `e6dac557c9d1bdc892b512dfe972ba95a754ce2bd006f98ac6de3caffe91992f` |
| PROTOCOL SHA-256 | `d96b39c3a173e3fb2576487d1615b8e77921f1dfe7f9093baeafc8d9c8630c8b` |
| 原 CI ELF SHA-256 | `acc69d9d3eef03a0f8150ee3770c4cc0b6a9437ece4bded367d7a2747e455eaa` |
| 输入冻结提交 | `84b0c94271a07d4cd2b1ee43d6e153dd451f6cfa` |
| 3,823 行终测池 SHA-256 | `a7229c5b6dc2a0fd6c4c872cd3577f3e5b893f44f5f1fe4336e6a9d692997dd3` |

输入由原冻结脚本重建，七个原字节摘要全部匹配。所用 ELF 从原 CI archive 提取，没有重新编译。`FINAL_ADMISSION.json` 记录实际准入时间为 `2026-12-01T04:30:25.121947+00:00`。协调者事前预约、分工约束与本地排他 marker 只证明本次工作范围内的执行纪律，不声称存在全网不可重复执行的权威。

原开发发布目录仍保存执行前的历史事实，其中“未运行 final”描述开发发布时的状态；本文件及 `final-once/` 是随后真实执行的追加记录，不改写原冻结内容。

## 全部预定干预

| 模式 | 旧任务正确 / 1,921 | 新任务正确 / 1,902 | 旧任务回退 | 主门资格 |
| --- | ---: | ---: | ---: | --- |
| intact，唯一主候选 | 1,773 | 1,564 | **61** | 失败 |
| cut_child，仅 parent | 1,828 | 0 | 0 | 失败 |
| cut_parent，仅 child | 1,759 | 1,690 | 108 | 失败 |
| mismatch，错配路由输入 | 1,798 | 899 | 53 | 失败 |

三个诊断不是替补候选。标签控制只将每个标签变为 `(label + 3) % 10`；所有 index、parent、child、route margin、路由选择和最终预测保持完全一致。其准确率不能解释为另一个候选的效果。

相对 parent，intact 在旧任务上损失 61 个原本正确的样本、修正 6 个原本错误的样本，净少答对 55 个。开发集上的 50/60 新任务正确、零旧任务回退，未能推广为独立终测的零回退。这直接限制了此候选的持续学习结论；它不证明整个去中心化学习方向不可能。

## 成本范围

| 记录 | 实际值 | 范围 |
| --- | ---: | --- |
| 输入重建 wall | 4.940634664 s | 原输入脚本；原生模型执行 0 次 |
| final evaluator wall | 1.288125233 s | 准备、完整性验证和五次同步原生调用 |
| evaluator 自身 CPU | 0.435197 s | evaluator 进程 |
| evaluator 子进程 CPU | 0.696379 s | 原生子进程 |
| 外层进程 wall | 1.350279564 s | 包含上述 evaluator |
| 外层 child CPU | 1.192697 s | 包含 evaluator 及其子进程 |
| intact 原生计时 | 137.339920 ms | 原生入口至结果文件写出前 |

嵌套范围不能相加。这些是评测成本，不是训练速度或与 BP 对比的结果。原生实现每行执行三个 head 和 encoder，没有稀疏执行加速声明。

## 完整保存与独立复核

`calibrated-final-e6dac557-20261201-fadf.tar.gz` 保存原始 52 个文件：输入、五次原生预测、每次调用记录、stdout/stderr、选择/协议/绑定、完整性报告、最终结果、消耗 marker 与外层 runner。无行抽样、失败删除或事后修订。

- Archive：1,166,904 bytes。
- SHA-256：`87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d`。
- Git blob：`c283782d4e38ec41e52a96cdbc0892845134e1c6`。
- 完整 outer manifest 覆盖 51 个文件，archive 另含 manifest 本身。

`INDEPENDENT_SAVED_PREDICTIONS_REVIEW.json` 是后续只读复核：逐一核对 52 个文件与 archive 字节，重新计算 Git blob 和 SHA-256，核对全部 19,115 条已保存预测的顺序、标签、干预语义、路由阈值和评分；全部与原结果一致。原源码 checkout 仍是上述精确提交且干净。该复核执行模型 0 次、拟合 0 次、选择变更 0 次。

原开发 CI 外层 manifest 的嵌套 manifest 覆盖不足仍保留为原记录；开发选择的完整性来自实际核验的 inner manifest 和原 CI ZIP。此次完整 outer manifest 不回溯改写那个开发记录。

## 对后续工作的约束

该固定候选不能采用或获得有用工作奖励。可以分析已保存的失败并设计新的方法，但必须明确新的研究 epoch，使用另外独立、预先冻结的数据检验修复；不能把此次池重新称作未见数据。真实用户授权轨迹、多教师语言能力迁移、学习到的拓扑、独立消费者实际使用和完整 foundation model 验收均仍是另外的开放问题。

## 原始来源

- [执行源码与原协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/30d4f13e517ffad9e72efd46b8f63c6517e74250/qualification/dense-calibrated-router-20261201)
- [执行前发布](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6b7d2311ebdb9ce29625a193d17c244f01ebac02/qualification/dense-calibrated-router-results-20261201)
- [执行前预约](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/73eb55e8be7f625de3c001a90fec87930b9b26c5)
- [原输入冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/84b0c94271a07d4cd2b1ee43d6e153dd451f6cfa/qualification/digits-uci-input-freeze-20261130)
- [追加结果](final-once/RESULT.json)、[执行计量](final-once/EXECUTION.json)、[绑定](final-once/PUBLICATION_BINDING.json)、[独立只读复核](INDEPENDENT_SAVED_PREDICTIONS_REVIEW.json)。
