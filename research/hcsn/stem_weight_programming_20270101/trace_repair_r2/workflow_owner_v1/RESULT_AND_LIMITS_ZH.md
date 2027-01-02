# 有限 Workflow owner：首次集成结果与边界

本轮将原 object_tasks.Session 接入有限 Workflow owner，统一固定多阶段计划、跨阶段提案预算和显式期限。原 Session、两个冻结模型和六个原运行依赖没有修改。本轮没有设备操作、native 调用、权重求解或旧面板重跑。

## 实际结果

冻结候选 76c40db110926fb1fb080049d4317eec7e8192bf 后，只运行一次新增集成门：22/22 测试通过，0 failure、0 error，子进程 exit 0。11 个源/模型/协议文件与 SOURCE_LOCK 在运行前后完全相同。wrapper 耗时 0.5402960510109551 秒，套件内部耗时 0.11996310300310142 秒；运行环境是 Python 3.12.16。

- 恢复子模型在第一阶段经历一次确认未派发，第二次成功后才创建第二阶段父模型 Session；总共 3 次提案完成两阶段，切换没有补预算。
- 两阶段、总预算 2、第一阶段首次确认无效果：父模型停止；恢复子模型进入 BUDGET_INFEASIBLE。二者都只花 1 次提案、均未完成计划。剪枝没有读取未来故障。
- 持续抑制、局部上限、初始预算不足均停止，没有重建同目标 Session 逃避失败或费用。
- 用完预算但仍 pending 的末阶段可以接收其合法 verified 回执；不会错误套用无 pending 的剪枝。
- pending 局部超时、总期限、真实 EFFECT_UNCERTAIN 回执和 pending 时模型只输出 stop 都进入 UNRESOLVED，保留原 proposal 与原 Session 前沿并拒绝继续。
- 无效、缺失、歧义、过期或完全没有观察时可由显式 poll 在期限到达后停止。倒时钟和非法时间类型在前沿变更之前拒绝。
- 同值新 handle、其他 Workflow 的 handle、已完成阶段的旧 handle 均不能消费当前提案；阶段切换保留观察版本和时间下界。
- 模型 start 或 observe 的 complete 不能替代 verified。非 verified 却输出 complete，以及 verified 却未 done，均拒绝且不发布候选。
- 两线程同时 observe，真实 Session 事务只发布一个扣费 proposal，另一调用处理 pending。

这是 22 个测试方法，部分包含多个有限分支和故意构造的不合约模型，不是 22 个真实用户任务或成功率面板。动作真值来自独立的有限 uid/geometry 世界；时钟为显式合成整数纳秒。没有运行现实应用。

## API 和不变量

新增 workflow_owner.py 为 282 行，独立 qualify_workflow_owner.py 为 369 行，分为两个可审源码阶段，均小于 500 行且没有 __future__。Stage 绑定不可变 Model、Goal 和局部 attempt_cap。Workflow 接收 1..16 个 Stage、总提案预算 1..128、start_ns、deadline_ns、pending_timeout_ns 和观察年龄上限。公开方法为 snapshot、observe、revalidate、feedback、poll。

同一 RLock 包住入场检查、原 Session 方法和一次前沿发布。事务候选是同一 session_id、全部原状态/attempts/pending/观察元数据的浅副本，通过检查才发布；不是重新调用 start、重建失败任务或重放外部动作。每个成功返回的 proposal 在返回前扣费。

used 等于所有完成记录与尚未计入完成记录的当前 Session 的 attempts 之和；终止时保留的已完成 Session 不重复计数。只有绑定该阶段原 proposal 的 verified 且原 Session 确实 done、complete、无 pending 才前进，并以 min(声明 cap, B-used) 创建下一 Session。没有 reset、replan、退费或回退 stage API。

没有 pending 时，r 个未完成阶段至少还需要 r 条各自的新 proposal→verified 边，因此 B-used<r 时整个计划不可达。该必要条件允许停止，但不是成功的充分条件或完整费用最优控制。有 pending 时当前阶段可能无需再提案即可成功，故不套用该剪枝。

期限区间为 [start, deadline)，pending 期限为 min(全局 deadline, 发布时间+pending_timeout)。poll 不要求有效 Frame，也不调用模型。动作入口先发现期限时保存停止前沿并抛 WorkflowStopped；这与纯非法输入的无突变拒绝区分。

合法 uncertain 实际经过原 Session.feedback 的事务候选和原绑定检查。Workflow 接收未知回执并记录 reason、时间和 revision，但不发布候选的 clear-pending，而保留原 unresolved proposal/Session 前沿。原 Session 单独使用时的语义和代码保持不变。

## 限制和成本负结果

本 owner 不认证 Frame 或 Outcome 真值。成功路径依赖调用者提供真实后置条件回执，不能由模型字符串 complete 推断现实成功。

预算计数的是发布 proposal，不是物理设备派发次数，也不是全部推理、观察、等待、编辑和资格成本。本版没有跨进程持久账本、崩溃恢复、跨 Workflow 配额或全体 RSI 的共同预算。外部绕过 API、改写 Python 私有字段不在保证内。

没有 poll 或其他 API 调用时对象不会自行醒来；重复相同 now 不证明物理时间推进。UNRESOLVED 表示 owner 停止继续批准，不能撤销已经飞行的外部动作，也不能解决其未知效果。revalidate 不授予设备权限。

本版使用原整数 numeric 默认后端，没有将本次通过扩成新 native、HIA point、全模型原生或应用执行结果。恢复会增加尝试并仍可能失败，正费用下没有普遍 NDU 优势。预算 2 剪枝只闭合一项由合同证明的浪费路径；旧 54-workflow 面板没有重跑，原始数字不被替换。

## 首次过程与失败记录

初稿 004f5f9e9c840446ffe5bfbd9a910522a6e93926 完整保留。根代理只读审阅指出 stop-with-pending 和 uncertain 的语义边界；正式运行前统一为保留前沿的 UNRESOLVED，并增加两项原 Session 测试。76c40db 冻结后源码未变。

运行前一次执行器离线导致源码读回失败，未派发测试；另一次补丁因已不存在的 import 行被工具整体拒绝，三文件读回证明没有变更后修正应用。FREEZE 保留两项历史，它们不是模型实验。正式 attempt1 没有失败或重试。非空 stderr 是原 unittest 进度，不能误报为失败。

## 精确身份与复现

| 文件 | SHA-256 |
|---|---|
| workflow_owner.py | 695f356eb247febfd68fa919d5778b3330e3e2289bd01741d8d55a680c659fc4 |
| qualify_workflow_owner.py | 0de3a1682c812a128bb200ad390791aba86fb639e7dcd944f60c480a0cc29f1e |
| PROTOCOL_ZH.md | 8d9cbfc679a639f8ed1681ef201ccc58f3a003c0984b40368e7f99e6525e79e3 |
| SOURCE_LOCK.json | bcc0f8806dcbeb972514bd7b07a5c053feee66042680aab3812b78336d02582f |
| FREEZE.json | 00a644ebffbbd38e3f78997d0dbc14a3705634e11bece123a59afdcc792e034a |
| run/RESULT.json | f4d6a750e43e38a511a8ccfd1787cf55f2bc86d591037f962218f76c6c2efd27 |
| 原 TRACE.jsonl | cf7f2092fb09a320d35d1caa4ffe3b08181f0586ceddc75bdcc1694a4c68e5e7 |
| TRACE.jsonl.gz | e2a1a1d5693850422e2e1936f7d3f3a279843670e3f3230a2cc7bf60cbf21bfb |

完整原始 stdout、stderr、WRAPPER_STATUS、RESULT 和压缩 TRACE 保全于 ef7b7d0ac540560d96f482ab055103e25a488228 的本目录 evidence_attempt1。170814 字节 trace 压缩为 6042 字节；远端原压缩字节读回一致，解压后也与本地原 trace 逐字节相同。DELIVERY_READBACK.json 保留读回明细。

源码位于仓库 tools/hcsn/program_cell_20261231/object_tasks/。SOURCE_LOCK 使用隔离布局：source/ 前缀项从固定仓库根去掉 source/ 前缀查源，其余项从本研究目录查源。复制至全新目录 W 的相同相对路径，另复制 SOURCE_LOCK，逐项核对摘要；这不要求修改原仓。

工作目录为 W/source，使用绝对 W 路径，运行入口为：

    python -B -m tools.hcsn.program_cell_20261231.object_tasks.qualify_workflow_owner --parent W/inputs/PARENT.model.json --candidate W/inputs/CANDIDATE.model.json --lock W/SOURCE_LOCK.json --output W/new_evidence/run

输出目录必须不存在，实际导入模块路径也会检查。后续复现必须使用新的 execution 身份，不覆盖本次 attempt1。代理只创建 Git 数据对象，未移动任何分支 ref；发布由根代理复核最新前像后处理。
