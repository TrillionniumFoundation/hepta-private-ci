# 原 HIA 接口的最小接入增量

## 对原接口不作修改

本方案直接调用保存的 Scorer3AOwner.stage、NativeControlledPagedF32Owner.decide、retain_full_candidate、retain_full_restoration 和 observe_control。原 paged owner、CAS、epoch、generation、lease 验证、SQL UNKNOWN 和逆向原字规则不改。新层是对它们的编排和证据身份连接，不另建名义“native”执行器。

原 owner 的 AlwaysRestoreIssuer 只返回 VerifiedRejection；TransitionOnlyControl.acceptance 直接拒绝。数值 sidecar 不传给这个 issuer 充当 accepted flag。新控制器没有成功采用分支。

## 具体连接顺序

1. 从同一个实际 owner.inspect() 取得完整 ready head；lowerer 同时核原 FixedPlan、全部容器、word triple、双编码 digest 和完整 typed head。
2. 单独已授权的实际参数 service/后台提供新 page/transition lease。两 request key 必须没有原 operations 行，既不重放 completed，也不进入 UNKNOWN。
3. 调用原 stage。完整 staged reply 一到，先建立 finally 清理义务，再验证 head/candidate/源证据；后续 retention、记录或数值失败不能把义务丢掉。
4. retain_full_candidate 留原生 A 回写的完整 safetensors；真实原字必须等于固定 selected_adapter。只有这条相等关系，才把原 capture 安装的“保存候选 A”连接到本次原生字输出。原 capture 对来源的标签原样保留，不能改称原生零拷贝或真实推断。
5. 调原 capture_same_original_images 一次。它内部只调用原 norm_report 一次，观察同次三个原 full_effective 返回对象。它首先恢复私有 A、其余因子、base/bias/parent 和 pointer，再允许任何 norm HIA 调用。
6. 若原 CPU gate 为真，使用原 persist_capture、readonly_baseline、run_complete。固定六图像、591104 词、578 页和 4 merge；原整数 reference、两新 lease及原 SQL 追加比较均不变。若 CPU gate 为假，范数核 0 调用，仍走原 AlwaysRestore。
7. sidecar 连接完整 stage_context、当前 epoch/head、全容器 SHA、A SHA、原 snapshot、三个 parent-effective 锚和完整 FixedPlan binding。数值通过/失败只是事实，不给予正向权限。
8. finally 中仅在 stage 完整返回且私有恢复与数值子作用域真实关闭时，调用原 decide 的冻结负向 policy，验证完整原始 9988 字节，再调用原 observe_control。若 stage 抛出、返回非 dict/未知 status/任一 rejected（本组件不独立验证拒绝的完整 head/SQL/原生终态）、数值 native/lease 关闭未知、逆向未知，保留原 journal/SQL/lease，不在新层猜测清理或自动重试。

Python finally 不能覆盖硬杀或未知子进程。原失败身份及现场保全必须由未来 outer 提供；这份源码不把 host finally 成功冒原生恢复。

## 必须保持两个 SDK service 库独立

原 fullnorm SQL.baseline 固定的是 norm90 资格后、旧两 lease 已 released 的状态；compare_after 要求只增加 norm 的两 lease并最终释放。参数事务期间需要自己的两条活跃 lease，因此不能把参数和范数 run 混入同一个旧 service SQL。

新增 require_distinct_service_stores 只读三个 PRAGMA database_list 并核真实普通文件路径与 inode 互异：参数 service SQL、norm service SQL、owner SQL。它不改变数据库。未来 Root wrapper 须固定三者原身份与两个 service 允许的文件/资源闭包；现有 audit guard 不会因这份提案而自动放宽。

原 baseline 和 SQL 比较器因此可原字复用。它们验证各自的历史 logical rows，不能用一份动态重建或摘要表替代。当前代码没有私自构造新 service、profile、context、slot、adoption 或 lease。

## 调用与资源合同

| 项目 | 单固定候选完整路径 |
|---|---:|
| 原 stage 参数页 | 1 native |
| 原 proposal transition | 1 native |
| 原负向 decision transition | 1 native |
| 原 inverse 参数页 | 1 native |
| 原 postcommit transition | 1 native |
| 同图像 exact norm 页 | 578 native |
| 三层和全局 merge | 4 native |
| 合计 | 587 native |
| 原 norm_report | 1 |
| 同次 full_effective 返回 | 3 |
| 新实际 lease | 4，参数/控制2 + norm2 |
| 新 compiler/VM | 0 仅在全部既有资格仍有效且另经审查时 |

CPU norm 拒绝时后 582 调用为 0；仍需 5 个原参数/控制调用完成负向恢复。故不得只报“额外582”却漏原事务5。离线 SimulatedPorts 的18/11/8是调用普通 Python 方法的病例计数，不与这里的587相加。

上述是固定调用上界设计，不是执行批准。原 fullnorm 600/608/H610、1CPU/1GiB并不自动覆盖整合后587的成本。未来必须冻结并审查组合 outer 的总 wall/CPU/memory/输出上限，留完整 restore 和两套 lease关闭储备。若要跑两个候选，另决定独立 namespace 与总预算，不能在本提案里默认为1174次许可。

## generation 和 epoch 的真实语义

初始 (g,e) 经成功 stage 为 (g,e+1)，经 AlwaysRestore 为 (g,e+2)，postcommit不修改。generation 最大 signed 值并不妨碍这条负向路径；epoch 必须至少留两步。只有当前 owner 明确排除的 VerifiedQuality 接受才产生 generation+1并写新 versions 行。

本次离线只测试lowerer对合成counter副本的范围条件，不执行原 _counts、不写SQL。未来保留原实际CAS和计数验证。这也解释为何不能简单把“epoch余两步”泛化为所有有可能接受的owner合同。

## 尚未闭合的执行门

- 未来 Root 指定一次身份、三库原件与两个完整 service/profile/代码资格和全部原 runtime；
- 新参数与 norm 作用域互不别名，旧released lease不复用；
- 原 capture所需私有snapshot/参数上下文一次原字恢复，排除并发tensor改写；
- 原same-image audit guard允许的新六文件只在真实capture完成后注册，其他读写不放宽；
- 新总资源和cgroup事实、所有原生invocation终态、原journal与真实SQL快照；
- 实际新增控制器源审以及独立执行admission。

本源码只是最小可审增量；不存在当前已获 native roundtrip 或生产资格的结论。

## v2 未确认返回边界

drive_once 从 stage 尝试之前标记 UNKNOWN，只有原恢复、全容器与 postcommit 都闭合后清除。该编排不把原 owner 的 rejected 状态误当零调用或自动关闭证明。原 stage/decide/CAS/逆向规则不变，existing_owner_controller.py 原字不变。未来若要识别已确认拒绝，须另提供并独审完整拒绝终态验证器；本 v2 不新增该权限。
