# 2026-12-15 主线增量：shared Stem边界与真实研究缺口

本次固定观察主线 `b71d226f55a5ce627ee138d9e7294d5f001570e6`（该提交时间2026-12-15 05:29:28 UTC），
相对于上一轮已审的 `816c5c27eaa994c0499932df0ee8d903637e74c7`，
严格前进53个可达提交、没有落后；净变更15文件，798行增加、70行删除。
53包含合并历史，不能换算为53项独立算法改进。
[精确比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/816c5c27eaa994c0499932df0ee8d903637e74c7...b71d226f55a5ce627ee138d9e7294d5f001570e6)

已经读取13个既有文件的两端完整内容、生成并审阅全部净diff，
再完整读取两份新增Stem文件。28个Git blob均逐字节重算Git SHA核对。
没有编译Rust、运行Rust测试或新模型训练，没有将主线合并进历史研究分支。
全部路径与两端blob见 [固定清单](MAIN_DELTA_B71_BINDINGS.json)。

## 1. 与encoder初值方案直接有关的新接口

新增 [stem_feature_binding.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-infer-core/src/stem_feature_binding.rs)
260行及 [测试源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-infer-core/src/stem_feature_binding_tests.rs)
200行，经lib公开导出。它为共享Stem特征与既有NeuronFeatureRequestV1之间建立纯构造合同。

| 新合同 | 源码实际提供的行为 | 研究含义 |
|---|---|---|
| StemFeatureRefV1 | 绑定scope、principal、generation、epoch、lease及完整输入/特征/encoder pipeline身份 | 复用特征时可表达其来源与适用版本 |
| encoder pipeline digest | 包含model ID、generation、width、weights、tokenizer、preprocessor及projection | 同宽或同weights不能自动视为同一表示 |
| feature digest | 固定格式的有符号Q24向量字节绑定 | 适合精确边界核验，不等于浮点模型语义证明 |
| head compatibility | 所需Stem版本、encoder digest、tokenizer/preprocessor/projection及宽度必须匹配 | 防止把不同编码基础误当可交换输入 |
| BoundStemNeuronRequestV1 | 组装既有Neuron请求并返回DENY_ALL authority | 纯构造不授予生产执行许可，owner仍负责最终准入、dispatch、terminal核验和checkpoint CAS |

模块明确不认证调用方提供的access context、不创建cache，也不替换已有scope/snapshot owner。
测试中的Jina model ID与固定数值只是fixture；本次新增测试源没有执行真实Jina、
CLIP、音频或视频encoder。新增接口是实际代码进展，不能据此声称共享encoder训练已经完成。

### 对本研究接合的具体限制

当前Q24边界要求输入非空、宽度不超过512、每分量在[-8,8]对应的定点范围内，
输出宽度也为1至512。当前CLIP/MUNI自然feature为768维，
不能直接作为这一合同中的向量。若接合，需要另行冻结并验证明确的投影、
缩放/量化与形状转换，将它们绑定进pipeline digest。
静默截断、裁剪或仅因维数接近而复用digest会改变研究模型，不能视为无损接合。

这条接口可承载“encoder产生初始状态”的版本和来源合同，
但没有实现encoder本身、联合概率状态传播、NDU目标、Bellman/HJB求解、
张量自动微分或多模态decoder。现有真实Python生成器与本Rust接口仍是不同执行路径；
本次没有做迁移性能、数值或训练收益试验。

## 2. 其余变更文件的实际范围

除两份新增Stem文件外，其余13个文件的改动已逐块检查：

- [cell_worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-infer-core/src/cell_worker.rs)
  维护显式entry_count，使注册不再每次扫描所有集合计算容量；
  新增单Cell注销及整model digest失效，重复移除不重复减计数。
  对应测试源覆盖容量重用及幂等移除。
  writer fencing和路由退休仍由Control owner负责；没有新生成网络或训练算法。
- [provider_record](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-evidence/src/provider_record.rs)
  将数据库列读取改为可返回错误的读取路径，使类型不符作为Corrupt处理；
  canonical payload与digest核验仍保留。此项改善收据读取的错误语义，
  不能替代本轮ROG durable job的实际状态回执。
- [cell split runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b71d226f55a5ce627ee138d9e7294d5f001570e6/codex-rs/hepta-operator-acceptance/src/cell_split_production_runtime.rs)、
  steps与target-host evidence统一检查可表示的下一代generation，
  对应测试源覆盖边界。未改变研究中的随机reset公式。
- native_control增加结算冲突的测试覆盖。
- Agentd、Matrixd及Supervisor的native测试支持明确的短socket临时根，
  校验绝对路径及socket长度，保留原默认策略。这是测试fixture支持，
  未修改生产推理许可规则或提出新的模型质量结论。
- lib.rs增加Stem类型与纯函数公开导出。

本次净diff没有更改研究生成器、NDU数学算子、HIA后端、预训练媒体权重
或本研究的任何冻结结果目录。该结论只针对上述精确主线区间。

## 3. 验证边界与后续采用

本次是源级增量审计。观察时，主线精确head的blocking-ci及postmerge-ci均queued，
没有success conclusion；研究头cce87a4的三条PR工作流也处于queued/pending。
未以“有测试源”“主线已经合并”或“正常推送”代替实际测试成功。
没有重试或取消这些工作流。状态快照保存在固定清单中，后来状态可以变化。

合理的后续采用顺序是先冻结所需Stem/Head版本、真实投影和预算合同，
再做真实encoder→Q24请求→既有Neuron执行→terminal证据的独立数值与费用验证。
完整共享状态law、可训练NDU以及自然媒体任务质量仍须由各自数学和实验证据关闭。
当前新接口缩小了系统接合的描述缺口，尚未关闭这些科学缺口。
