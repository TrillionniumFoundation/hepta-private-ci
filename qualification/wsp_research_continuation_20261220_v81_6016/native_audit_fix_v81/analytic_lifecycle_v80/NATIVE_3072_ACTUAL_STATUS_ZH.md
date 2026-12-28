# 3072 参数原生工件事务：真实构建、原失败和最小修复

**完整 3072 参数实际生命周期当前尚未通过。** 第一份已完成的软件构建产生了可执行的隔离 binary，十二个新增事务单元用例全部通过；随后一次真实候选生命周期在正式审计 begin 处被拒绝，尚未进入参数 handler。失败已经定位为三个新工具名称与审计语法不兼容，并已冻结最小兼容修复及六个独立审计用例。原失败请求没有重放。

## 已实际完成的范围

| 阶段 | 实际结果 | 不能据此声称 |
|---|---|---|
| V76 首构建 | 编译期缺固定 include 输入，真实失败保留 | 单元用例通过或 binary 可用 |
| V77 完整依赖构建 | 固定源码、锁文件、十个 overlays 和 84 个 include 输入；12/12 新事务单元用例通过；独立 binary 全字节 SHA 已核对 | 实际模型质量改善或生产 owner 已采用 |
| V80 源暂存 | 十三个冻结成员完整读回，旧配置不变 | 参数修改已发生 |
| V80 唯一实际 lifecycle | 模型检查成功；patch RPC 一次，服务器在审计阶段返回拒绝；restore/status 零次；服务器正常退出 | 完整 patch、inverse 或生产 rollback 成功 |
| 原失败原件回收 | 三十五件原文件完整取回，逐件长度/SHA 与 ZIP CRC 验证通过 | 原件被改写为成功 |
| V81 修复准备 | 只增加三个精确审计名称，六项定向测试源码和独立离线构建请求冻结 | 新测试已经运行、新 binary 已资格或实际生命周期已通过 |

V77 正常构建控制器为 `1a29c24b6ff-d253-7e64`，结果 SHA256 为 `ee2f18634fda4838547d042e9febcd85281302e1301323bac70f57327567c5c6`。单元测试执行报告 0.18 秒；包含编译的该阶段为 350.956367 秒，binary 构建 117.316541 秒，整个构建驱动 491.334449 秒。独立 binary 为 121448584 字节，SHA256 `b223a8846b8e34910d531010f38572c8d5a6e486479fb9b635c1f7d0e460c3ab`。完整四十四件构建原日志已归档取回，未以日志节选代替完成证明。

## 实际候选与正确的事务边界

V80 输入是同 shape 的 `model.scorer.1.A`，形状 `[4,768]`，共 3072 个 F32 words。原始 rank-4 baseline 工件与受保护解析候选工件均为 16364 字节；候选来自已独立完成的受保护实数/F32 实验。头信息、其他五个 tensor 及文件 extent 保持原字。

这个原生合同一次核对整个 3072 总量，不拆为若干 1024 patch，不改变旧 1024 接口或累计限额。它处理现存 F32 words 和完整不可变工件，不能新增语义列或参数节点。其精确整数范数目前只约束存储因子 A 的改变量；实际父权重下的有效 BA 预算、端到端行为和 HIA owner 证明是独立状态。被测候选没有质量合格证明。

即使后继生命周期成功，逆事务也会产生新的完整不可变工件；它不会自动切换生产 incumbent。此前 V75 的 1024 子集实际 patch/逆工件资格另有原件，明确属于未作科学评价的部分编辑，不补成完整 3072 的成功证据。

## 真实拒绝与修复

原服务器为 `weight_cohort3072_patch_v1` 返回 `request audit unavailable; dispatch refused`。编译时审计源码只接受小写 ASCII 和下划线，无法接受名称中的 `3072` 或 `v1`。源中的 begin 验证先于磁盘分配和 `router.call`；实际 trace 对应这一分支。

原审计目录中仅保留一条 `rea_inspect_model / completed`，hot 与 archive 原字相同。工件目录与 cohort journal 在原停止范围的完整读取中都缺席；文件观察的适用范围明确为逐文件稳定读取。完整私有 trace、实际工具目录、原请求与原输入保存在私有归档，不纳入公共文件白名单。

V81 的共享 `valid_tool` 保留原规则和 64 字节上限，仅增加三个已注册的 `weight_cohort3072_patch_v1`、`weight_cohort3072_restore_v1`、`weight_cohort3072_status_v1` 名称。串行 begin、Coordinator begin/prepare 和 retained record 校验共同受这一变更约束。所有锁、fsync、archive/hot 发布和 outcome 处理原字不变，未知数字名称和不可写目录仍需拒绝。

## 后继实际判定

V81 请求仅含独立 create-only stage、六项正常审计资格和固定源码 binary 构建。正常源回读和构建回执齐备后，还需单独冻结新 binary 下的真实候选 lifecycle，才能验证 patch、两次纯观察和 inverse 的完整链。原 V80 的失败身份、成本和回执始终保留。模型质量通过、HIA 认证和生产采用均没有被这些软件操作隐含授权。

所有数字与身份可在 `build_dependency_amendment_v77/actual_build/`、`analytic_lifecycle_v80/actual_execute/`、`analytic_lifecycle_v80/actual_retention/` 以及 `audit_name_compat_v81/review_package/` 对照。Git 交付由根节点统一执行；本分支不推送任何生产权重或私有请求正文。
