# xcalc 首次 TRACE 独立离线绑定复核

固定脚本首次运行通过，原应用没有再次运行，控制器、模型、selector 和 adapter 均未导入或调用。审计仅读取已保存的 PROTOCOL.json 与 TRACE.jsonl，在新的目录写报告。

- 审计 job：`1a2d44f1f55-5600-3ad6`，exit 0，stderr 为空。
- 脚本 SHA256：`75c51c8ad921a55a6a83e07a28464506c11c498a223e8cbb20ebc847b8aff85e`。
- 规则 SHA256：`511361fd895eaeca0f2c9f6ad57e8880a6300e0e1435eb5d9d23095c60d6ff48`。
- 报告 SHA256：`c1ebc5042cc44781cc8f2e3fd12887ea400263a009d0eb1163c8813984911348`。
- 逐条绑定 SHA256：`17010c10955d19886e5a6bb1a8421c08027651fb89eeed2ac390f7b2f0134c34`。
- 原 TRACE 在审计前后均为 `474cf49fdd2aa39c095e0434c2ae7693a85e7a932bb57dd7bb2a799a0386e1b3`。
- 原协议在审计前后均为 `61f1d2d333681b4fba066b09e39dee309f74f7b219cd19988f88e93a969f090b`。

## 实际读回

| 项目 | 数量 |
|---|---:|
| 有限试验合同 | 36 |
| 实际完成 | 22 |
| 停止 | 8 |
| 提案过期后保留 pending | 6 |
| 原始提案 | 44 |
| 派发记录 | 38 |
| 其中实际派发 | 22 |
| 其中明确抑制派发 | 16 |
| 绑定反馈 | 38 |
| verified | 22 |
| confirmed no_effect | 16 |
| uncertain | 0，未新增覆盖 |
| 独立解码的真实像素观察 | 206 |
| 校准记录 | 11 |

36 是固定矩阵的合同数，不能写成 36 次完成。CHECKED_BINDINGS.json 保存 38 条派发与 38 条反馈的共 76 条逐链复核记录。

## 补全的两项证据

所有 44 个提案绑定正确的 session/model/ordinal、原 Frame revision 和精确 Node。38 条派发记录的 point 与提案原件相同，raster 等于独立 floor(point)，原浮点与栅格点都严格位于该录得 widget bounds 内。复核同时检查 canonical Frame hash、单调 revision、观察完成时间、owner 时间、重验时间、派发开始/结束时间及冻结年龄上限。

每条 owner_feedback 都嵌入对应 standalone dispatch 的精确原件，并绑定更晚的实际观察。像素由保存的 packed bits 和校准 glyph 独立解码，再与 PRIMARY selection 核对。verified 的实际值等于冻结目标；confirmed no_effect 必须明确未派发，且原 source Frame 与 later observation 的像素及 PRIMARY 均不变。pending 提案只允许一条派发记录，反馈清除后才能出现下一个提案；没有发现双派发。6 条 expiry rejection 在真实时间上超过阈值、owner 快照未变且没有任务派发。8 次停止按实际 owner 状态跃迁计数。

## 范围和失败记录

首次离线审计即通过，没有修改脚本、阈值、原 TRACE 或原实验结果，没有审计计算失败，也没有应用重跑。审计规则取自此前已冻结的源码与协议，脚本及规则在打开 TRACE 文件前保存并镜像到 ROG。审计者在冻结前被动收到执行代理的聚合数字，因此本文件不把它称为结果盲预注册；规则没有使用这些结果数字作为通过阈值。

这补全的是保存轨迹内的绑定与因果检查。原始 X11 tree 文本没有保存，只有 tree digest 与观测 Node，因此 XTranslate/XTest 的实际服务器命中仍依赖此前审阅的冻结实现和原执行回执，不能改称独立原树重放。没有扩大到未知 glyph、双读矛盾或未发生的 uncertain 分支。native 调用数另按日志生命周期核对，它是账目一致性检查，不是第二套 FFI 仪器。

## 双份位置

Workspace：`/workspace/scratch/26aed7e827ca/xcalc_trace_audit_v1/`。

ROG：`/home/qian-qi/work/hcsn-rsi-20270101-26aed7e827ca/xcalc-trace-audit-v1/`。

两处均保留 audit_trace.py、REVIEW_RULES.json、FREEZE.json 和 report_attempt1/REPORT.json、CHECKED_BINDINGS.json。workspace 的 READBACK.json 记录远端原字节读回校验；执行启动、状态与 stdout/stderr 另附，不替换原应用证据。
