# 冻结候选的完整审阅入口

本包是作者完成的源码候选，不是独立同行批准、实际科学资格或执行授权。作者只做全文静读、17 个 Python 的 AST/compile-only、原源码身份与静态计数核对；没有 import 候选，也没有调用 forward、梯度、FD、DP、quantizer、exp/log、模型、native 或远端服务。

## 数学与实际控制链

| 文件 | 入口及应审要点 |
| --- | --- |
| source/hard_gradient.py | `row_gradient`：全部21路径的 normalized hard CE 两条 log-mass 支路；五决策节点和共享115词累积；硬终端/费用对策略参数固定 |
| source/control.py | `direction`：共同严格方向、保存词精确反平行拒绝、同一正缩放、原 box、两步固定公式；`gate`：初始 hard floor、Armijo、严格返回字 NDU 增长；`fd_report`：先返回后判定 |
| source/cohort.py | 原48训练行与新48进度行固定清单；新验证只在双臂训练 owner 冻结后构造；输入与部分后继已曝光 |
| source/admission.py | 完整原图/row/owner/terminal/fee 关系；候选由保存方向和步长生成，不能仅靠相同 binding 标志；原硬 exact-fee 与 NDU binary64 扣费次序不混同 |
| source/experiment.py | 唯一顺序矩阵；每个 center/trial/FD endpoint 都是本次完整调用；最多16×2，不可接纳即 HOLD；两个 context 分别使用自己 posterior；新验证不选模型 |

原四模块逐字继承，身份在 metadata/INHERITANCE.json。旧生成器与 NDU reverse 保留完整子节点值导数；旧 update、DP、有限 logit 最优解及旧 Store 从未接入新执行链。新 hard 梯度只是 policy-only 的完整实数公式在 binary64 的实现，不是 F64 程序的统一导数/误差证明。

## 保存、读回与资源链

| 文件 | 入口及应审要点 |
| --- | --- |
| source/retention.py | 每个 request 和完整 return/原异常分别 fsync+逐字回读后 ACK；完整 typed codec；失败保留 open frontier 和未索引尾部 |
| source/saved_reader.py | 全字 stream、typed分区、request/return/引用、行与owner及费用、方向/候选普通保存值关系、完整最终summary原件join；不导入科学模块，不重求 primitive |
| source/artifact_io.py | 完整 source before/after 身份、所有 evidence 文件、ZIP_STORED 全成员 SHA/CRC/EOF 与整档SHA；无摘要代替原图 |
| source/runtime.py | 单进程资源继承、永久 math expiry、唯一 hard closing deadline、失败前缀、完整 readback/source/ZIP/receipt 成功合取 |
| source/entry.py | 所有 source pins 和根实际 publication/registration/authorization 在候选导入前核验；模板默认拒绝；未知同名模块拒绝 |
| PREPARE_SOURCE.py | create-only 原字安装与 AST；不调用 entry、candidate 或科学；真实源码安装仍由根单独执行 |

根仍须审阅完整包、发布并安装，核实同任务没有重复执行、实际资源/profile允许新上界，填入外置授权后才能唯一启动。模板中的占位/空值有意保留，不制造当前云 ready、已分配或已通过的证据。

## 静态边界与未来失败

逐标签原帧大小是完整编码准入门，不是已测量的返回尺寸。任何超限、FD不符、源码变化、记录/读回/归档错误或 deadline 都应成为非成功并保留当时前缀。此前兄弟代理只读过部分草稿的 retention/runtime，不计冻结全包独立 peer。

本版不接入另一作者的 strict word-real 区间层。`trial.H >= initial.H` 与 `trial.J > current.J` 仅说明保存 binary64 指标关系；未来区间门必须有新的明确版本和实际原件。16轮×2候选的失败不证明不存在其他可行方向、全参数最优或新增验证集上的质量保证。
