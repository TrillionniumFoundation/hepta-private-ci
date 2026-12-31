# Pocket4：owner 原件有界恢复、资格流程审计与状态刷新

截至最新只读观察，原 owner RESULT 尚未在下述范围恢复。未用摘要重造，也未改旧协议预期 SHA。已发现完整的正式资格源代码及历史构建合同；当前缺少原 build 静态库和 executiond，需要在新隔离 scope 恢复构建后，实际运行资格才能产生新回执。随后授权的资源发现遇到 H 隧道未连接，隔离构建和资格尚未启动。

## 原件搜索的范围与剩余边界

目标是 SHA-256 `6e29b76284ea99e29473fb844d2b9fa4c943e557d04e89ad290ecc6b540daecc` 的真实原始字节。已检查两个相关历史 Git 研究树、四份研究/归档清单，以及三个授权仓的相关默认分支索引搜索；这不等于遍历全部 Git 历史对象。10 个已知本地或 Library 证据 ZIP 中共读取 1498 个文本成员；另外对一份已发布远端私有 ZIP 先核验完整 SHA，再检查其 132 个文本成员。成员读取次数可能含重复，不能解释为独立证据份数。

对另外六个已配置 host 表面，仅进入已知 HeptaRuntimeTasks 相关任务根，五个非空根合计检查 61 个相关任务目录、1577 份 JSON；mac/main 可能指向同一物理机。第六个任务根为空，但它的已知发布归档另行检查。此前 pocket4 单任务目录 47 份 JSON 的未命中，仅是较小范围的一次检查。

远端递归边界为深度 6、最多 64 个任务目录、5000 份 JSON、20000 个目录项、每文件 2 MiB、总计 64 MiB、55 秒。保留了 628 个因深度未展开的目录，以及 1 份 3,320,561 字节的超限 JSON 未读取。大文件名与完整路径仅在私有范围清单保留。没有明确 source 指向这些剩余位置包含目标原件，因此停止扩大扫描。已检出本轮自己的失败报告引用目标 SHA，作为循环引用排除。

**结论限定为这些已记录范围内未恢复，不声称全系统不存在。**公开结果未包含任何原样行情、逐样本数据、凭据或私有绝对路径。

## 正式 owner 资格是否能够重做

存在真实 Python runner、SDK driver、production wrapper、owner header，以及 socket-free runtime 资格源码。SDK runner 原合同包含 6 个 synthetic 场景：stalled、full-stderr stalled、late-version、ready、fragmented-ready、connection-refused。driver 固定 127.0.0.1、使用 readOnly 参数，拒绝 4001/4002/7496/7497，未调用下单或取消方法。另有原 `--observation-owner-deadline-only` 4 场景，测试源码禁止 AF_INET/AF_INET6 与 exec，检查真正 runtime 的启动、超时、清理和发布门。

这些只证明启动 owner 与合成 SDK 边界，不是实际 broker、行情或 PAPER 授权。原 runner 会写 compile.log、driver 与 RESULT，并继承可能影响 trace 路径的环境；重新资格必须使用全新的隔离输出 scope、固定源和显式环境，不能覆盖原证据或全局 owner。

在 2026-12-31 01:21:29 America/New_York 依赖检查时，原 build 的静态库列表为空，所需 executiond 不存在。编译器、SDK headers、libbid 和旧 driver 仍存在。历史 CMake 构建记录证明原入口存在，不证明当前重建已成功；仅运行旧 driver 也不满足完整资格合同。源 runner SHA 为 `be72ed54a8eb66da23e9940727132534de445990065824e4484436d9e9ddba1b`，driver SHA 为 `f5126276139076e7ae71c0bfa6cd1aa4a7261fe52bded2c6db2db3ccd042075c`，构建记录 SHA 为 `4b0755a0f26826a31b4bbf5e56358f44cc9beb80e803cc011e7734554f265a51`。

后续已获授权在资源足够的主机以全新 scope 重建并实际执行原 6+4 场景。当前启动了三个只读资源查询 job，结果尚未确认；typed hardware snapshot 明确返回 `NOT_FOUND / tunnel_client_not_connected`。这说明控制面断连，不能据长等待断言三个主机离线。未重复启动未知 job，未降低 Pocket4 资源门，未启动新 WATCH。新资格若完成，也只为新协议产生新真实回执；旧冻结协议和缺件失败继续保留。

## 当前登记 checkpoint 的新观察

观察时间：**2026-12-31 01:20:03 America/New_York**。跨文件快照非原子；每个小文件的稳定读和 hash 已保留。

| 项目 | 观察 |
|---|---|
| 已完成 / 失败 / 运行 / admitted | 114 / 2 / 0 / 0 |
| Controller | HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE |
| 资源原因 | HOST_AVAILABLE_MEMORY_BELOW_8GIB；HOST_FULL_MEMORY_PSI_PRESSURE |
| MemAvailable | 5,515,384 KiB，约 5.26 GiB |
| 新 worker 准入 | false；门槛仍为 8 GiB |
| source readiness | HOLD_NEW_FUSION_WINDOW |
| 当前登记 adapter | 9988 bytes；与 candidate 声明 SHA 一致 |
| PRICE / 辅助 ACT 更新数 | 64 / 80 |
| 当前登记 future observations | 0 |
| Execution unit | activating / auto-restart，ExecMainStatus 6 |

adapter SHA-256 仍为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`；candidate 文件 SHA 为 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`。它是本次已恢复并核验的当前登记工件，不代表对未见的其他或未来 checkpoint 做过评价。candidate 仍标记 REQUIRES_INDEPENDENT_FUTURE_EVALUATION，pnl_reward_used=false。

本次搜索、只读资格审计、状态刷新及资源发现产生 0 次模型训练/前向、0 次新编译、0 次资格执行、0 次新未来评价样本、0 次下单/取消/生产状态修改。已有 226 行结果仍为历史 retrospective，不因本次审计变成新未来数据。

