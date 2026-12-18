# NDU 标量化工程门实际原件独立验收

## 结论与唯一身份

本次正常 GitHub Actions 的完整原件通过独立只读验收：153 个实际 JUnit 用例全部通过，失败、错误、跳过均为 0。
验收只覆盖固定源码 f3b3d4af1a654c05d3f1f90d94bd9f602e016aed；不是新训练、自然任务收益、完整 NDU 研究目标或后处理内容的再次测试。

- Run 50376429517，job 155416488338，attempt 1，event push。
- 工程事件 18b1d6457314fd276993be2430602f54721ec14c；产品 tree 930924be291180f99b3cc2df3ae3ad77affcb952。
- 格式基线 497f712bc1a73819bac4778a173991b1163459ce。
- Artifact 17264118884；完整 ZIP 2,118,106 B；SHA256 97794b982c43036b047b0268129013a2b3cc9d2939c2b2ed3698b7defe5aa5a0。
- ZIP Git blob c121533f60c7250149d696605da10eb89f0f4a25。

## 完整原件和独立核验范围

实际读取 584 个文件，共 8,303,353 B 解压字节；每个文件的 CRC、SHA256、Git blob 身份均核对并保留。
gate 清单覆盖 578 项，另有清单本身和 5 个外层工作流／工具安装原件；没有因外层路径不同而丢弃它们。
绝对路径形式的工作流两项校验声明按其明确的两个文件名核对，原声明字节不改。
独立纯数据 reader 完成 1,601 个检查，结果 passed=true；报告为 089cb70da8459c911fb17b68e4616416e7d6b542。
全部 70 个产品源针、两项工程源身份、RUN、完整 NUL 源树清单、base 改动范围、5 个阶段快照、46 项真实命令原件均通过。
这是对已保存字节和日志的核对，不将哈希核验扩称这些文件的全文语义审计。

## 实际完整 JUnit

JUnit 原件 29,057 B，SHA256 2d35333d20a02d94ef94e0007c4bfe79e244a06b4d3b70f511ccf0fc05a585f2，Git b385f81e788f022517205441e77dd18297127f0c。
全部 153 个唯一测试：主 crate 147 个，ndu-modality-portfolio binary 6 个；无 failure/error/skipped 或隐藏 testcase 子项。
原工作区 source/codex-rs/target/nextest/local/junit.xml 的身份与保留副本及回执一致。
新增的两个必要用例分别实际通过：

- evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape
- owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store

用例内部配置分支检查不能冒称同数量的独立 JUnit 用例；实际用例数始终为 153。
原 nextest local profile 与其重试政策未改。本轮最终 XML 无失败重试子项。

## 三阶段命令、成本与清理

| 阶段 | 原命令 | 实际秒数 | 返回码 | 进程组已消失 |
|---|---|---:|---:|---|
| 测试 | just test --locked -p codex-hepta-ndu | 54.70286011695862 | 0 | true |
| 修复 | just fix -p codex-hepta-ndu | 19.016586542129517 | 0 | true |
| 格式 | just fmt --base 497f712bc1a73819bac4778a173991b1163459ce | 0.4153721332550049 | 0 | true |

全部 46 项命令原返回码为 0、group_absent=true，原 stdout/stderr/参数/工作目录及单命令时限完整保留。
原有限合同仍为 job 45 分钟、工程步骤 36 分钟、命令窗口 2,040 秒、测试 1,200／fix 600／fmt 120 秒；未为成功放宽预算。
回执 pre_publication_elapsed_seconds=76.334459831。
Python 自身 CPU 0.396594 秒；已回收子进程 CPU 69.802943 秒；原合计字段 70.19953699999999 秒逐字保留。
自身峰值 RSS 25,276,416 B；已回收子进程最大 RSS 581,246,976 B，不可相加为总峰值。
独占临时目录 /tmp/ht-1eg6pnjr，0700，uid 1001；未打包其临时内容。
这些是原观测值；不把 pre-publication 快照称完整 workflow 墙钟，不把该环境冒称有物理内存或聚合 CPU 硬上限。

## 源码前后与唯一真实格式化改动

before_test、after_test、after_fix 的 70 源针完全相同；测试没有修改源码，fix 没有留下任何源码差分。
after_fmt 与 final 完全相同；唯一变化是 codex-rs/hepta-ndu/src/evaluator_tests.rs 的一个元组表达式换行。
原前像 192a5947d33ec4d3eb618aa3471a2a72120df3c9（15,039 B）。
真实后像 a01f8dda01ff5e7992a666065dc37aa3851f9ca9（15,074 B，SHA256 646923688e7e2f91a438a51af0786558388b1f823753805a4fee885f9e70b423）。
完整 binary-capable Git patch 483265761525d9b693664f7908803db0b5d8655a，775 B。
已完整读该 patch，并用唯一文本替换独立重构后像；算式、断言、错误类型与测试数量不变。
ROOT 只应在当前该路径仍等于上述前像时采用真实后像；有新改动时不能整文件覆盖。
postprocessed_content_tested=false 原样保留。该后像没有再次测试，不将之前 153 项成功迁移为后像的新执行记录。

## 接收过程与保留限制

第一次纯接收器调用因 stdin EOF 在建立目录和 HTTP 前退出 1；完整错误保留。
第二次给同一冻结接收器传入完整正常下载请求，首次实际下载成功；这不是 CI 或科学任务重跑。
该接收器的 60 秒 alarm、CPU 10/12 秒、AS 256 MiB、FSIZE 64 MiB 只属于收件步骤。
原件下载后另一次固定纯数据 verifier exit 0；未 import 或执行任何 Rust／科学候选。
工具等待窗口与 reader 自测 elapsed 各自保留，不相互替换。
完整 ZIP、原 API／job log、每阶段原件、两 reader 源、实际调用记录和独立检查报告一并交付。
本次未调用 H、未修改 refs、未重新触发 workflow；生产权限字段继续为 false。
