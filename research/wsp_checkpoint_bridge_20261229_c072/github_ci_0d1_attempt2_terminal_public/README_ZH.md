# Runtime 0d1 完整 CI：第二次 attempt 的实际成功回执

**固定源码 `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3` 的原 CI 已全部通过。** 本包保存原始日志、API 回执、实际测试计数与并发 main 的读取结果。没有启动第三次同源重跑，没有从旧 e8 结果继承通过数，也没有更新 main。

| 身份 | 实际值 |
|---|---|
| Git tree | `f2dc3fbea8c778c7c29e4e30c7f7f3e3fc12da6d` |
| Workflow | `.github/workflows/ci.yml` / Hepta Runtime CI |
| Run / attempt | `52666158966` / `2` |
| Exact-head job | `163021320148`，success |
| 实际 job 起止 UTC | 2026-12-30 04:23:25 → 06:03:02，共 5,977 秒 |
| 流水线终态 | completed / success |
| 完整原日志 | `job.log`，1,501,734 B |
| 原日志 SHA-256 | `e267077743fe6d0af7f7b9dd01a2bb492713c193da83b47b2c20a9663a2412a5` |

日志逐字等于 GitHub log API 返回的原字符串；压缩件解压为同一字节串。`LOG_API_RESPONSE.json` 保留原工具 envelope，`SUMMARY.json` 从该原日志和完整 job/run 回执提取。直接 individual-job URL 不在 connector 允许 endpoint 内的原错误也保留；随后成功读取 `/actions/runs/52666158966/attempts/2/jobs`，没有把工具能力拒绝当 CI 失败。

## 实际门禁结果

| 门禁 | 本源码本 attempt 的实际结果 |
|---|---|
| Format | success |
| Check all targets | all-features / no-default-features 均 success |
| Clippy `-D warnings` | 两 feature 配置均 success |
| Nextest all-features | **3,019 passed；46 skipped；0 failed**，实际测试 322.856 秒 |
| Nextest no-default-features | **2,974 passed；34 skipped；0 failed**，实际测试 316.360 秒 |
| First-Passage helper / guard / journal 子集 | 每个 feature 配置分别 5 / 13 / 11，全通过 |
| REA source mapping / evidence、file safety、control-plane、X230、ingress/collector | 全部 success |
| Release bins/examples | `cargo build --locked --all-features --release --bins --examples`，success |
| Shipped release 行为门 | JS MCP cancellation/recovery、REA parser 与 Linux syscall denial、独立 Python ZIP fixtures→Rust worker、stderr backpressure 全部 success |
| 证据留存 steps | 三项 upload-artifact steps success |
| 同一 0d1 source 的其他 workflows | Repository Hygiene 与 Public documentary evidence provenance 均 success |

两 feature 配置是不同的实际执行，不能把合计 5,993 个通过数描述为 5,993 个互不重叠的独立测试。29 项 guard 子集包含在各自 nextest 总数内，不额外累加。两次完整日志都实际包含 `real_sigkill_and_fresh_process_reconcile_cover_four_durable_boundaries` 通过；这是现有 **Rust 线性 guard journal** 的有限回归，不是外部 HIA PRICE 链的跨进程或生产恢复资格。

长时间步骤也已有日志解释：all-features step 在 04:41:53 开始，实际测试从 05:14:07 才开始；no-default step 在 05:21:22 开始，实际测试从 05:46:13 开始。此前等待主要包含构建，不能把整段都当测试卡死。日志 04:41 的 `Finished release ... 9m24s` 属于安装 nextest；真正 Runtime release build 是 05:51:27→06:02:56，约 11 分 29 秒。

## 历史失败仍然保留

- e8 原 run `52659508174` / job `162964007935`：all-features 通过后，REA source projection ledger gate 失败，后续门未完成。0d1 仅通过既有同步流程更新五项 ledger 映射。旧失败没有改写。
- 0d1 attempt 1 / job `162986148912`：GitHub annotation 明确报告 hosted runner lost communication；具体物理原因没有证据，不能写成确定 OOM。该次日志 404 保留。
- 本次 attempt 2 是根已声明的唯一同源故障恢复，现已终态成功。没有额外同源重跑。

## Main 并发变更与下一步范围

成功后读到的 main 为 `41091c355af0eb91dc3d9eff1bc72ef3944e4ac2`，已不同于旧 lease `28bcc3cf…`。比较结果为双方各自 ahead 2 / behind 2，merge base 仍为 `28bcc3cf2a51cd0614c21a414a2e81b784299f82`。

main 新增两项文件变动：`tools/cloud-compute/router/hepta_compute.py` 与 `test_hepta_compute.py`，属于 typed provider failure diagnostics。它们与本次 16 项 First-Passage 文件没有路径交集。不能用旧 lease 快进或覆盖 main，也不能把本包 0d1 绿灯改写成合并后 tree 已测试。整合的 PR、mergeability、现有 main CI 与后续集成证据应另行保留，不修改本终态包。

GitHub 原 run：[52666158966](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52666158966)；原 exact-head job：[163021320148](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52666158966/job/163021320148)。
