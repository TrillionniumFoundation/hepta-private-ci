# HeptaTorch cf54502 增量只读审阅

## 结论与范围

新证据包补充了 F64 strided AD 单次冷构建镜像上的原84个AD用例、36个reshape用例及恢复材料。实际取得的五份小JSON在数量、零差异、原生阶段收尾及资格限制上相互一致。**这是对仓库既有执行记录的独立核对，不是本审阅者重新执行了native、Torch、恢复程序或测试。**

四个指定主文件与旧提交逐字相同，默认入口仍记录为3844，总验收仍为HOLD。新证据明确不授予paired、public-entry、original35或完整PyTorch重写资格。[新证据README](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/README.md)、[总验收账本](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/compatibility/full-acceptance.json)。

固定旧提交为20d880216a0641f5b12bc850af9be03bb8425736，新提交为cf54502e743fb71bf145a2e02c4046726486aa98。保存的compare记录为ahead19、behind0、共19提交，**恰好返回300个文件，列表不完整**。返回项均为新evidence前缀下的added路径，不能由此声称完整增量只有这些文件或整个产品源码没有改变。

## 四个主文件

完整旧、新原文分别匹配两份来源索引的大小、SHA256和Git blob SHA，再直接比较bytes，全部相等。完整hash保留在伴随JSON。

| 文件 | 字节数 | 比较 |
|---|---:|---|
| [README.md](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/README.md) | 27,659 | 逐字相同 |
| [docs/runtime-progress.md](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/docs/runtime-progress.md) | 50,520 | 逐字相同 |
| [compatibility/full-acceptance.json](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/compatibility/full-acceptance.json) | 26,430 | 逐字相同 |
| [Makefile](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/Makefile) | 108,300 | 逐字相同 |

验收JSON的精确状态是整体HOLD、whole_pytorch_rewrite_complete=false；17个gate分为**10个IN_PROGRESS、7个OPEN**。README中“17项仍HOLD”应理解为所有完整契约均未闭合，不应误报为每个gate的字面status都是HOLD。

## 五份固定提交JSON的核对

五份connector原文合计15,202字节，均复算Git blob SHA并保存SHA256。没有下载约179MB大型归档。

| 仓库记录 | AD84 | reshape36 |
|---|---:|---:|
| cases / passed | 84 / 84 | 36 / 36 |
| failed / differences | 0 / 0 | 0 / 0 |
| frames | 3,198 | 942 |
| snapshots | 504 | 179 |
| compared fields | 7,056 | 2,240 |
| negative controls | 18 | 21 |

合计120用例、39控制、4,140 frames、683 snapshots、9,296比较字段。两份独立report与phase汇总内嵌对象完全相等。[AD84 report](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/actual/compare84-v1/report.json)、[reshape36 report](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/actual/compare36-v1/report.json)、[phase receipts](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/actual/actual-phase-receipts.json)。

两个比较report中Torch_executed=false、native_executed=false描述的是比较/原始记录回放阶段，**不能因此称整个证据包未执行native**。单独native84/native36终态记录启动、退出0、stderr空、双流EOF、清理错误空、无存活后代；两个对象与phase汇总逐项相等。[native84 terminal](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/actual/native84-control/terminal.json)、[native36 terminal](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/actual/native36-control/terminal.json)。

## 阶段与资格限制

六阶段preparation/source/native84/compare84/native36/compare36均记录退出0，时间依次为7.236056826001004、3.8674386700004106、13.688270284997998、1.123191571001371、7.147075298002164、1.0261971429972618秒。每阶段限制1200秒，additional_outer_timeout_seconds=null；不能声称六阶段共享额外总1200秒。它们是仓库记录的分阶段时间，不是本轮独立性能基准，也不是与PyTorch同条件比较。

报告明确SINGLE_COLD_FUNCTIONAL_ONLY_PAIRED_AND_PUBLIC_ENTRY_UNQUALIFIED；paired/public-entry/original35为false，原paired admission main未执行，旧物理资格未转移。README将证据限于指定C single-cold镜像，不转移到后续D产品，即使可执行字节相同。[phase receipts](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/actual/actual-phase-receipts.json)、[范围说明](https://github.com/TrillionniumFoundation/HeptaTorch/blob/cf54502e743fb71bf145a2e02c4046726486aa98/tests/saved3840_public84_reshape36_v1/evidence/f64strided3949-single-cold-complete-originals-v1/README.md)。

## 只读到README、未在本轮完整重建的项目

以下作为README/仓库声称保留，不能写成本审阅者独立验收：

- reshape36内部具体的12个精确拒绝。
- 完整13,770,752字节镜像、31单元/32工具构建、3949/3745函数、32,334调用和14项原限制。
- 297文件来源闭包、150/141基础与consumer文件、78/38原source gates。
- 555个耐久输入、journal的1,342 DATA文件/1,466记录、304 blobs及162,089,319 logical bytes。
- 23.038669037003274秒独立恢复、172文件证明归档、完整mode/词值恢复与重复输入退役。

五份JSON足以交叉核对本次有限数值矩阵、阶段回执及限定，不足以替代全量原始归档恢复。

## 本地可复查材料

- HEPTATORCH_CF54502_INCREMENTAL_REVIEW.json：结构化审阅与全部核对结果。
- HEPTATORCH_CF54502_FETCHED_EVIDENCE.json：五份connector原文及Git元数据。
- HEPTATORCH_CF54502_EVIDENCE_FILE_INDEX.json：大小、SHA256、Git blob SHA、固定链接。
- 原始五文件保存在audit/repository_updates_20261219_second/HeptaTorch_cf54502对应相对路径。

本轮没有改产品代码、运行模型/测试、刷新未固定的main，也没有把300项compare当作全量变更清单。

