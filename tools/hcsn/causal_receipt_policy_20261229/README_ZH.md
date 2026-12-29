# GOV-02 执行回执分类的独立复核

**在核查的后续公开快照上，原始回执的路径误报已经消失。** 本次采用已有上游变更，没有再给路径加白名单、修改 registry、修改回执或改变旧验证器。没有运行全仓文档 CI，没有把历史 job 判成当前模型资格，也未核查其他分支是否包含这项修复。

## 固定证据

- [旧提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8348ee430fcb6ec201c673b10bda82125c4d060) 的 scripts/hepta-docs.py 分别在 verify_legacy 和 inventory 按大小写不敏感的文件名正则判断。旧 [诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/cell_system_review_20261229/validation/GOV02_DIAGNOSTIC.md) 指向 pocket4_v1 的 QUALIFICATION_STATUS.json。
- [上游变更](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b8994a2f7039091abe3d0002fa8a277d9a361e58) 引入了共享分类器。核查的 [后续提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aa857ad8b1d6e908a1b58897bb03a54311026914) 中，[两个入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa857ad8b1d6e908a1b58897bb03a54311026914/scripts/hepta-docs.py) 均调用 [legacy_path_hits](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa857ad8b1d6e908a1b58897bb03a54311026914/scripts/hepta_legacy_documents.py)。仅当 preservePolicy 的 implementationContractsPreserved 为真且符合封闭终态 DTO 时才跳过 versioned-development-plan 命名规则，继续检查其余禁止规则。registry 字节未变。旧 BLOCKERS.md 在该后续提交也未变，仍反映先前诊断。
- [公开比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f8348ee430fcb6ec201c673b10bda82125c4d060...aa857ad8b1d6e908a1b58897bb03a54311026914) 向前 24 次提交，[变更清单](DELTA.json) 含 116 个新增和两个修改，未改动旧证据。根据旧快照文件表与该增量重建后续文件表。结果仅涵盖快照中 Git blob 的路径。

| 文件清单 | 分类器 | inventory 命中 | verify_legacy 路径阶段 |
|---|---|---:|---|
| 旧 23,725 项 | 旧 | 1 | 拒绝 |
| 同一旧清单 | 新 | 0 | 通过 |
| 新 23,841 项 | 新 | 0 | 通过 |

## 原件和执行身份

[原清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/hcsn_continuation_20261228/editing/PUBLICATION_MANIFEST.json) 的 SHA-256 为 `08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db`。独立复算清单内 290 份原件共 5,742,229 字节的大小和 SHA-256，检查两个版本使用相同 Git 标识。另核对以下关系。

1. native bridge 的验证脚本固定了上述清单摘要。原 collector 对 status 实际读取 state、exit_code、output_complete、output_durable 和 job_id。已保存的验证记录包含同一 collector 摘要。
2. 原 job、终态、日志和验证记录指向同一作业。原启动记录成功，创建时间不晚于终态。两个流分别为 83 和 110 字节，核对起止偏移、EOF、原日志、十六进制内容与 seen、stored 计数。仅核查存档内部一致性，没有重新执行作业。
3. [退役目录元数据](RETIRED.json) 按 Git 原始目录排序与模式重算 13 个树标识，根树为 `5e22095f331292c6a58bda1c47d8cedd1bb48c58`。138 个旧文件加 5 个直接退役路径均未出现在两个快照中。verify_cleanup_base 的函数语法树未变。没有据此声称所有保留消费者扫描也已通过。

## 判定边界

[复核输出](REPORT.json) 含 25 个双入口案例及 3 个额外归档反例。真实成功回执、同类换名、先前保存的失败对象、部分输出超时及取消均按机器观测处理。添上计划字段、伪称消费者与摘要、嵌套重复键、无效类型或版本、缺失文件及关闭保护选项均不会获得命名例外。即使把名称规则提前，独立的退役树和 archive 规则仍然拒绝。一个额外案例单独触发引用检查，inventory 无路径命中，完整 verify_legacy 仍拒绝。

**分类器只判断封闭格式。** 一个更换作业标识的合成对象仍符合机器观测格式，但独立配对核验拒绝。清单或回执仅多一个空格也不再通过相应身份核验。上游分类器没有把摘要、作业配对和真实消费者设成通用前提，不能直接用它判断档案真实性。若治理目标要求对每一份新回执都自动查证完整来源，这个更强要求仍需另一层证据检查。

## 重放方法

[加载器](source.py) 检查两个清单摘要、Git blob 身份和所用脚本的固定 SHA-256。[核查器](audit.py) 仅从经固定与审阅的源码中提取相关函数，不执行顶层命令、collector 或研究源码。全表检查使用完整 inventory 和截到第一项路径判据的 verify_legacy 副本。局部临时夹具运行完整 verify_legacy，包括引用判定。[证据脚本](evidence.py) 单独验证旧对象。上游测试脚本只核对身份，本次执行的是独立案例。

复算需本地完整保有两个提交及其 Git 对象。以 Python 3.10 以上运行，当前测量使用已保存的公开元数据和本地对象缓存。下列克隆库读取模式可另行核查两个树的完整列举，不修改工作树。为避免缺失对象触发 Git 懒下载，应使用完整离线库。

```bash
sha256sum -c SHA256SUMS
python -B audit.py --repository "$LOCAL_REPO" | cmp REPORT.json -
```
