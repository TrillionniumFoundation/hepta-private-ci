# 独立 Rog 54 例工程回退记录

## 结论与范围

同一冻结 v2 入口在 HeptaRuntime 的 Rog 上执行一次，54 个工程测试全部通过；只读原件核验修订版 289 项全部通过。原 Kaggle 请求的提交结果仍是 `MAY_HAVE_BEEN_SENT`，恢复查询实际遇到 403，是否已经执行未知。本次使用独立 idempotency key 和新工作目录，属于单独的 Rog 工程回退，不能写成原 Kaggle 请求重放、Kaggle 成功或 Kaggle 未执行。

本记录证明显式 `head_hidden_dim` 候选的有限工程契约：旧构造、状态与 checkpoint 兼容、实际 BPTT/Adam、显式配置冷恢复和未知 schema 拒绝。它没有科学独立样本、任务收益、RSI、七类软件细胞分裂或正式 CI/合并/采纳授权。正式公开分支仍须通过原有 CI。

## 精确执行身份

| 项目 | 原件记录 |
| --- | --- |
| 冻结入口 | `source.py`, 340049 B, SHA256 `41ab80979b7b5ae189d30328ff3e40a94ee9c5651b4105273dcbf61d04e9acd7` |
| 源投影基底 | `813f003360a43273308903438e70c10a6926978b`；不是已测试 checkout SHA |
| 实际投影树 | `b8842d97ed5cfc4e509c6d110445a76b46189a22` |
| 源清单 | 32 文件，406997 B，8 个真实 Git commit/tree 证明对象 |
| Manifest SHA256 | `af1efb716229745c6cdedd770f669e739faaef5f04382aaf48c6d66c1cda83fb` |
| 预检 durable job | `1a25b0525b2-e37d-2328c`，exit 0 |
| 实际测试 durable job | `1a25b05fcb3-e37d-23294`，exit 0，未超时，stdout 39141 B、stderr 0 B |
| 稳定 operation key | `ef27-head-width-rog-fallback-engineering54-v1` |
| 解释器 | 实际 `/usr/bin/python3`，Python 3.14.4 |
| NumPy | 实际 2.3.5，`/usr/lib/python3/dist-packages/numpy/__init__.py` |
| 依赖策略 | `provisioned` + `pinned-dependency`；无包下载、无安装 |
| 资源边界 | CPU quota 100%，内存 2147483648 B；单 CPU affinity，内部测试上限 60 s，外部 supervisor 上限 180 s |
| 原归档 | `rog-evidence.tar.gz`，614677 B，SHA256 `c56e485c3475973f71368877def6018e672a4f6630e4ac5404047d1e99a3a92b` |

原归档有 136 个成员、110 个常规文件。`collected/head-width-attempt/` 只是原件解包副本，已逐字节与 tar 对照；源代码、旧基底源码、checkpoint、测试完整日志、预检和失败保全机制均保留在 tar。默认没有 `.git`，记录 `source_control_commit=null`、`source_projection_dirty=true`，未伪造仓库身份。

实际 Python 满足仓库 `>=3.10`，实际 NumPy 满足 `==2.3.5`。它不是 CI 的固定 Python 3.12 环境，`ci_reference_environment=false`。

## 测试及只读核验

五模块方法数为 10 + 11 + 11 + 10 + 12 = 54。新增 12 方法逐项测试旧六位置参数/默认配置和 RNG 数组兼容、旧训练 checkpoint 数组逐位载入/回存、旧 Temporal 状态、实际旧 stem restore、不等 head/state 宽度、GRU/diag-SSM/CfC 的全参数有限差分及真实 Adam、新配置 fresh-process 冷恢复、严格 identity 和 schema、参数预算。原 42 例完整保留。

旧基底 `3ade4c445f1994baae54ef4988320e32a5e3a98a` 的 15 个原文件来自真实 Git blob 证明，在独立远程子进程生成旧 checkpoint；其记录显示同样实际 Python 3.14.4 / NumPy 2.3.5。比特断言针对数组 dtype、shape、C 顺序字节，不声称 NPZ 容器文件逐字节一致。

最初事前只读核验器 SHA `488b21a2899aeae4deebd0826d369fa43a8ba258b519076cd685eb7f7722138f` 产生 289 项 / 1 失败：其同行 `... ok` regex 把一个被 9 条 SQLite `ResourceWarning` 打断的成功方法漏计，报告中的 `actual_passed_tests=53` 实为该旧 parser 识别数。原 unittest 明确记录该方法随后独立一行 `ok`，且 `Ran 54 tests` / `OK`。首次失败报告和核验器保存在 `verifier_revision_v1/`；原件没有重跑、清洗或替换。

修订仅针对独立只读 parser：按方法边界保留诊断块，要求恰好全部 54 个源码方法 ID、没有重复/缺失、每个区块末状态为 `ok`、唯一最终 54/OK 摘要。缺少状态、状态跨方法串用、多个状态、无方法的裸 `ok` 等被拒绝。14 个纯日志正负样例通过；这不是产品/模型测试。修订核验器 SHA `425f793dedb04e548bdf1838e9a42761c889713625d4d78f9fda457be397efc6` 只读重核同一 tar 后 289/289 通过。

最终结果 `INDEPENDENT_VERIFICATION_v2.json` SHA256 `dd88a983d781143e40c6e79fa3440431a961fe2726b779f41a33e8a4ded01c43`。其中仍明确记录 `resource_warning_count=9`。具体来源与限制见 `SQLITE_WARNING_REVIEW.zh-CN.md`。

## 计算口径

原 unittest 报告 1.614 s；gate 墙时 1.9025561169837601 s；launcher 墙时 2.04081617196789 s；launcher 进程与已回收子进程 CPU 合计 1.917977178 s。父子计时不能相加作墙时；该 CPU 合计已包括 fixture、gate、测试和冷恢复子进程，不能重复再加。launcher 成本快照在最终 ARTIFACTS/tar/hash 之前，不包含这些归档成本或远端传输/排队。

仅新增 12 方法的源码计账是 11 次物理 Adam、14 次完整 BPTT、446 次有限差分损失前向；原 42 例另有其工作量。本记录不宣称 11/14 是全部 54 例的总计算量，也不把工程断言数当科学样本数。归档核验本地没有导入 NumPy/产品模块，没有前向、BPTT、Adam 或产品测试运行。

## 原件与复核入口

`lifecycle/` 保存请求、durable 启动/终态原输出、完整分页日志及一次只读日志取回连接失败；后续仅重取同一日志页，没有再次启动测试。`download/chunks.json` 保存绑定同一 immutable version 的 10 个归档字节块及各自 SHA。`HEAD_WIDTH_RESULT.json` 是远端小结果的原样副本。

只读复核命令（输出到新的报告路径，不能覆盖首次失败报告）：

```bash
python3 ../verify_remote_evidence.py --archive rog-evidence.tar.gz --archive-sha256 c56e485c3475973f71368877def6018e672a4f6630e4ac5404047d1e99a3a92b --collected collected/head-width-attempt --report another-readonly-report.json
```

以上命令从本目录执行。它只解释归档、Git 对象、NPY 字节与日志，不执行归档中的任何源码。
