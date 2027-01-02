# 原生 Workflow 首轮实际资格

## 结果与固定身份

GitHub run **53264133625 / attempt 1**、job **164949611771** 已完成；九项冻结资格 **9/9 通过，0 failures、0 errors、0 skipped**。
实际执行源为 `f4b0be763390e7db7b066b75e85a13afbf5b29df`，tree `6e39afef568c79c3a9080fcf83169181331de333`，WORKFLOW_SOURCE_LOCK SHA-256 为 `872e387783723794c8f1c552c62425985b68d123432a60558b1128fa2a480775`。
这是 PR 8951 的普通 synchronize 首次执行；先前 76fd 事件因合并冲突未排队，单独保留为 0 run / 0 资格记录，不算测试失败或重跑。

原 ZIP 为 `native-workflow-53264133625-1.zip`，72482 字节，SHA-256 `0c440865a1f41e301f8c686fdf225a2a40fdfd31ab498af303ed80f30264c5cd`，与 GitHub artifact 18452471750 的 digest 和 size 一致。34 个 ZIP 成员全部保留，包括实际使用的 11 个 runtime 源文件及完整依赖报告。

## 实际调用，区分真实原生与注入

| 冻结案例 | Program transport | 真实 Program 返回 | Point transport | 真实 Point 返回 | 注入 |
|---|---:|---:|---:|---:|---|
| 父/子两阶段正常交接 | 6 | 6 | 4 | 4 | 0 |
| 子一次恢复后父阶段，共享预算不补充 | 8 | 8 | 6 | 6 | 0 |
| 初始及后续预算不可行，不启动未来阶段 | 3 | 3 | 2 | 2 | 0 |
| 未来阶段错误绑定在任何 start 前拒绝 | 0 | 0 | 0 | 0 | 0 |
| pending 与 uncertain 保留原提案 | 4 | 4 | 2 | 2 | 0 |
| pending/全局期限到达保留 handle | 4 | 4 | 4 | 4 | 0 |
| 错误时钟/帧在 FFI 前拒绝 | 2 | 2 | 0 | 0 | 0 |
| 第二轴故障，frontier 不发布 | 2 | 2 | 2 | 1 | Point 1 |
| verified 后未来 start 故障及显式重试 | 8 | 7 | 4 | 4 | Program 1 |
| **总计** | **37** | **36** | **24** | **23** | **2** |

总计来自原 RESULT 和 46 条原 TRACE 的逐案例 delta，加总与冻结合同一致。两次注入均是明确替换返回值，不能计作真实 FFI；其它调用仍由原封印库执行。
案例 9 首次已计算当前 verified 转移，但未来 start 注入失败后整个 Workflow frontier 保持原 pending；重送同一反馈再完成交接会产生额外真实 Program 计算。它不是已持久提交的 verified receipt，也不是设备动作重放。

## 身份与执行链核验

七组 BEFORE/AFTER 原件逐字一致：REPOSITORY、NEW_SOURCE、LEGACY_INPUTS、POINT、LEGACY_RUNTIME、RUNTIME、AUTHORITY。
分别对照冻结的 32 个 repo 输入、23 个旧 Session 输入、22 个已独立接纳的 Point 文件、10 个旧 runtime 文件与 11 个新 runtime 文件；runtime 文件集合严格相等。
旧 SOURCE_LOCK `aa47fc2d…` 与外部 ROOT_ADMISSION `1018174b…` 保持原值，未从待验目录反向自授权。REPOSITORY 记录真实 head/tree、clean checkout 和当前 manifest Git blob。
MATERIALIZATION 记录同一 source head/tree；它只物化 23+22 原件，builds 与 native_calls 都是 0。原 ARTIFACTS 列出的 31 个文件逐字节摘要全部通过离线核对。

资格为一次独立冷子进程，exit 0、无超时、无自动重试。环境为 GitHub Ubuntu Linux、Python 3.12.3、NumPy 2.3.5，六个 memfd seal 接口均可用；没有修改封印方法。
该子进程记录 264816836 ns；runner 记录 728703588 ns；九项测试内部记录约 0.076339 s。这些只是本次日志中的计时，不是性能比较或加速结论。

## 原件入口与范围

`GITHUB_RECORDS.tar.gz` 保留完整原 run、attempt1 jobs/steps、artifacts API 文本与 job log；`job.log` 另供直接审阅。上传步骤的 Node 弃用警告原样保留，没有资格错误。
`original/` 提供 22 份原始文本成员的逐字副本。完整实际 runtime 和依赖报告仍在原 ZIP；ZIP_CONTENTS 给出全部 34 成员身份。
READBACK_REVIEW 是对原件的离线复核；collect_readonly.py 是实际运行过的读取脚本，没有导入模型或调用原生核。

本轮复用已经通过资格的 integer 与 point 画像，没有新编译，也没有重跑旧 4716 点、11 项 Session 或 22 项旧 Workflow 面板。
这证明有限冻结 Workflow 可让原 Program 与连续坐标 Point 经原 Session/owner 接线共同执行，并保留所列预算、pending、拒绝与异常发布合同。
Workflow owner 仍由 Python 执行；此处采用显式有限 Frame 和回执，没有新应用/设备/GPU 操作、跨进程恢复、通用语义能力、全基座 HIA 原生化或开放自主 RSI 的结论。
