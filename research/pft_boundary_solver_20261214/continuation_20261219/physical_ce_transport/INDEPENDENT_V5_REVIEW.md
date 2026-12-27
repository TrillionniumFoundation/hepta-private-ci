# Transport v5：原任务退役与新 CPU 绑定门独立审阅

结论：**未发现源码层阻断。** 本结论绑定 transport freeze `93e35a9be12e6f20f5149ff41be69a6602153908896dedb92e3d7e317d21b7fe`，以及原 science v2 freeze `e04bdff8aa4a90dd47d51bbb80c9a4baf142c1040de9b864639772b7e5ebc9cd`。它不预先证明新物理执行成功或训练加速。

## 已实际完成的独立检查

本次逐文件核验冻结源，比较 v4→v5 的协议、函数源码和部署包。使用 root 的完整原始归档及真实 CPU 回执，实际调用且只调用两道纯准入函数；没有用作者 fixture 代替原证据，也未执行 Supervisor、CommandRunner、准备、求解器、owner、模型、CLI、wrapper 或远端动作。

| 核对项 | 结果 |
|---|---|
| 原 v4 准入 | 原始 32 份选定证据通过；49 个 canonical 事件、8 条命令、原源码/argv/PID/生命周期/stream/成本、前代 v3、queued0→cancelled0 身份均绑定 |
| 新 CPU 准入 | 两份精确 root 原始回执通过；已创建 CPU runtime、已绑定专用 kernel；固定 profile/endpoint/kernel/client-session 四字段 |
| 首次 live 检查 | `cloud_owner` 使用 `self.binding or self.registered_binding` 调用原 `verify_absence`；第一轮也不能接受未登记的绑定 |
| 后续 live 检查 | 继续要求四字段完全一致，且每个新 round key 明确不存在，才允许 submit |
| 新输出 | 原 main 的 mkdir(exist_ok=False) 保持；prepare 还强制固定 v5 输出与 run ID，拒绝 v4 复用 |
| 原科学计算 | 六份 science 源和 `verified_entry.py` 精确未变，没有沿用旧 owner response、alpha 或输出 |
| 生命周期 | 13 个指定执行／停止／来源／回执函数或类原源码逐字不变 |
| 允许云命令 | 仍只有 inspect-key、submit、run、fetch；没有 manage/create/bind/cancel/替代资源或自动重试分支 |

CPU bind 使用 **1,942 B 的原始回执**，SHA `9a098b4405b42f78dae6e6405e69f029f5557d647f8c41918183aff6029839ae`。这里不沿用曾多一个末尾 LF 的镜像 SHA；已发布的 v4 历史审阅文件保持原样，由 root 的更正附录说明字节差异。

## 差分与费用范围

新增函数只有 `require_undispatched_job`、`verify_retired_queued_predecessor`、`verify_registered_cpu_binding`；修改的原函数只有 `prepare` 和 `cloud_owner`。协议变动限定于版本、前驱、已登记新资源/输出及相关执行说明，原训练来源、问题、资源预算、failure/lifecycle gate 与 runtime closure 保持。

prepare 在任何新命令前核验完整前驱和新资源证据，复制原始字节并记录单独 admission。原 v4 八条命令（包括失败 run 和未用于完成聚合的 ROG 响应）、v3 失败、旧部署/Q 诊断的来源、原 inspect/cancel 及新 CPU create/bind 成本继续保留。新 supervisor 的 totals 仍只统计新会话；它不是所有历史的合并总成本。未测 staging、provider 账单与 TCP 字节仍不能算作零，inner 与 outer、重叠墙钟也不能重复相加。

## 验证与交付闭包

已核作者 36 项本地检查的测试源、冻结身份、退出码和原始日志 SHA；unittest 记录 5.450 秒，外层 5.828888064 秒。独立审阅没有重跑该套件或 science。现有回归覆盖已知原证据、错误停止状态、取消身份、绑定错误及任何命令前失败；本次另用真正的 root 原字节执行两道纯准入，全部通过。

部署 ZIP 共 5 成员、29,576 B，SHA `b506e815e08682885f31bdd3c21c29afb5433dca6f167da412d1e44c30fcffe2`；成员集合无重复，全部逐字匹配冻结源和部署清单，没有解包执行。检查结束后再次核对冻结字节未变。

机器可读记录为同目录 `INDEPENDENT_PHYSICAL_TRANSPORT_V5_REVIEW.json`，SHA `af77be7661e236bf0a55287c1e4f27277308fed7cde35ccb3793db4efad5221c`。真正首次派发仍由 root 执行，须通过现场来源及绑定检查，并取得两位 owner 的新响应；本审阅没有赋予该后续执行资格结论。
