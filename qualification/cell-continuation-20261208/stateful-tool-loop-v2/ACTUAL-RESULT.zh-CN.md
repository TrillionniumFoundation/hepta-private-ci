# 实际公开状态学习、冷恢复和两个后续工具任务已完成

新 v2 工程 run 通过全部21项检查：四次真实 probe 形成新的离散条件状态；另一个冷 owner/公开 policy 进程使用它完成目标26；保留该任务全部公开反馈后，再由新的冷 owner 使用更新 artifact 和自身实际当前 read 完成目标27；最终十四条公开原件全部保留，独立冷 restore 产生完全相同 artifact 字节。本次14次实际工具调用均完成，0 UNKNOWN、0重试。它验证的是这条普通学习/状态/动作工程链，尚不构成 native 采用、神经训练、七 Cell 优势或 RSI 证据。

## 实际运行与原始来源

执行源码 commit `14b4336f9ae61d70f0aedd159958e613bf7c071e` 在调用前已保存完整增量 bundle 并逐 byte 回读。原始 `execution-v1/PLAN.json` SHA 为 `afc1b8b40af4902945938fc8b851f4f10622ea8b638a5913f4a54b7aee7a7f21`；`RESULT.json` SHA 为 `815dc131d940208bd04d59f290b7d08eca9084db227c6145f3a6aa03ee1d494a`。完整 frozen source zip 含47个源码/协议文件，99,302 B，SHA `a994e43e68aaa526bea890907f06455f8b65acfb7879020f8ae192d20c219263`。全部实际原件、失败前置检查与操作成本均保留。

公开映射固定且公开：k0..k7 为 increment、decrement、double、negate、square、floor_half、mod_five、add_seven。这是版本正确性与真实入口 fixture；不能将源码已公开的映射称为隐藏 API 难题。新 world 的 a 初值13/v0/r0，四个实际 probe 都以11为输入，实际返回12、10、22、−11，probe 的 SQLite 暂存修改都回滚。条件模型实际得到4条功能支持和24个兼容双射。

| 阶段 | 实际工具调用 | 实际公开子进程 | 当前状态与效果 |
| --- | ---: | --- | --- |
| Owner 1，PID5 | 4 probe | fit1，PID6 | 新 artifact04，保留4条公开来源、4条功能支持 |
| Owner 2，PID7 | fresh read → stage → fresh staged read → commit → fresh goal read，共5 | decide5，PID8–12；continue1，PID13 | 首次真实目标26/v1/r2、stage空；保留9条公开来源形成 artifact09 |
| Owner 3，PID14 | 独立新的同五步，共5 | decide5，PID15–19；continue1，PID20；restore1，PID21 | 读取 artifact09 后实际目标27/v2/r4、stage空；保留14条，最终冷恢复逐 byte 一致 |

工具请求14、持久 exposure14、隔离0；三个 owner 和十四个公开子进程都有完整原 stdin/stdout/stderr、退出、PID、CPU/wall 回执。公开正文始终完整携带 stage_revision，stage/commit 使用实际前序 read 的 durable version 与 stage_revision。目标26和27分别来自调用9和14的独立新工具 read；这里“独立”是新执行的 read 操作，不表示另一个原生签名主体或统计独立样本。

## 模型变化、保持与因果作用的实际范围

| Artifact | 原字节大小 | 完整 SHA256 | 功能与保持 |
| --- | ---: | --- | --- |
| ARTIFACT-04 | 9,188 B | `23f5843c9175ed5ae2e3cdaf2f22f701658917e1f614257bbd8635f261638639` | 从四条实际 probe 新建条件模型，实际被任务一使用 |
| ARTIFACT-09 | 14,495 B | `1a8f51349d7171ba23ef486eee302dadb4e74734c5505de6a83a549c21c05361` | 增加任务一完整五条曝光，实际被任务二读取 |
| ARTIFACT-14 | 19,794 B | `9b80a6f6eb2e744d7b1294e5875406b13b258df171e1c7bf8d5e319d9602b262` | 保留两任务全部14条，另一个冷 child 恢复出完全相同原字节 |

4→9→14 是完整曝光的保持更新，功能支持仍为原四条 probe，兼容函数集合始终相同、双射数始终24。后续 read/ACK 不被计作新函数标签，不声称它们提升了技能。任务一所选 k2 和任务二所选 k0 来自 artifact 的兼容集合与当次实际 read，owner driver 没有从固定映射替 policy 选 token。这个事实只说明实际工程数据通路生效；普通 agent 获得同一个公开映射、记忆、条件算法和预算时也能完成。

运行中的当前来源字符串共被读取106份，prior 内历史字符串被读取92份，当前 task prefix 字符串被读取30份；这些是重复处理的实际开销，不是228个独立样本。唯一真实工具曝光只有14，功能 probe只有4。实际纯函数算术评估592次、枚举节点1104；0神经 forward、0科学 cohort N。

## 输入与停止边界

所有公开 child 只获得固定七个公开 Python 文件与完整公开 stdin。该源码闭包 canonical SHA `ce71714f36782ca62a2049112d92fb1673992601c0f31e43f54a68660607640c`，声明 runtime canonical SHA `b3023b1bf4b1b0790ddb44cedfb6fe494af0e25d81688d115494a020aae4932b`，完整 child identity SHA `96055291ff94068dea342b89c6a1cffb75cb0423b7c7e4b517f396a1b9249bff`。所有14个实际 child 的输入均与其当前被准入公开来源、具体 prior artifact 和已发生 task prefix 完全一致，未把 world commitment、配置映射、SQLite、私有 PLAN、owner audit 或 host signature envelope 传入。

每条公开 body 由 owner 实际只读 SQLite 按 exposure 序号核对完整原 request bytes、request SHA 和完整 response 后生成；新的 source/context/world/episode ID 在看到任何结果前随机分配。read intent 在对应工具调用前持久保存。两个 ACK 都只触发新的实际 read，不能直接授予 goal stop；stage 值与版本不符、CAS拒绝、回放、缺回应或跨 episode 都 HOLD。peer只读复核未发现新的 CAS/ACK 漏口，仍明确这些 data/intent 比对本身不授 native CURRENT 或执行 custody。

纯 planner 的初始新 read 已满足目标且 stage空时可以只读一次就停止。本次冻结工程 driver 有意要求两个给定目标各走完整五步；不能把这个 fixture driver 说成通用最优 planner。之前的23调用交错/ABA验证原件保持原样，本次顺序任务没有另行冒充新的多 writer 并发证明。

## 实际成本与全部失败

本 run 根进程 CPU 在报告计量点为0.530115644 s，完整已回收 owner 子树 CPU为2.843928 s，总已观察 CPU **3.374043644 s**；wall为**3.623137852 s**。三个 owner 子树 CPU分别0.673366、0.993743、1.176819 s。十四个公开 child 的完整 CPU合计1.851626 s，是前述子树中的组成部分；child 内部处理计时合计1.210431967 s，再次包含于其中，不能重复相加。14次实际工具 handler CPU合计18,843,022 ns，也已包含于 owner。根报告构造/最终写入之后的时间不填造为已测量值。

运行前分阶段必要检查7+6+5+5+3+2项均通过。首次最终 preflight 因统计字典使用 Python 保留字 `continue` 而在 AST解析时失败，尚未启动任何工具、child或单元测试；完整失败源码、原 trace、CPU不可得为null的记录均封存。修复后的源码 epoch 才执行本 run。那次失败后顺序命令误建立的 `run-v2` preliminary bundle只含旧 `dec1a6c` owner commit，已在 `RUN-PREFLIGHT-BACKUP-STATUS-v1.json` 明确标注，未作为本 run 代码或 Git 已发布证据。实际执行基于新 `run-v2b`/`14b4336` 完整源码。

## 原件交付与下一真实接线

完整 archive含168个原文件、858,236原字节；`execution-v1-full.tar.gz` 为168,412 B，SHA `9d9396249211f43a241eacab91981c88fd71a5e3517268a638bb78fafb69b01e`。`COMPLETE-ORIGINAL-INDEX.json` 保存每个原路径/长度/SHA、14个公开 source/context/world/episode/request映射和17个实际子进程PID。独立只读导出再次 join了14条 SQL↔attempt↔return↔public、17组进程输出及47个 frozen源/协议文件，并把完整 archive逐 byte解包回验；所有原件字节保持不变，额外工具/child/模型执行均为0。导出 CPU0.077562763 s、wall0.177879083 s另列，不混入原 run。

供后续 native接线的 `PUBLIC-ORIGINALS-v2.json` 为16,220 B，SHA `3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88`；entries每项是完整body_utf8/body_sha256。顶层明确这些是历史原执行记录，不能因原 resolution=new 就充当之后任务的 fresh observation。private审计归 owner，Memory正文只应存实际核验后的完整公开body。

当前尚未实现原生 `ExternalToolObservation → PolicyEligibleToolExposureV2` owner类型，已把完整manifest/原件直接交runtime工作线。接下去需要真实 Observer接收与当前来源权利、Dataset/ModelUpdate/Artifact CURRENT、实际动作 owner 和最后 fresh验证连接成正常原生入口；现有 finite imported-count 或 namespace ceremony不能被硬套成这条工具profile。所有当前结果维持 native_authority=false、qualified_risk=null、NO_ADOPTION。

性能或架构比较仍未被本 fixture回答。强 ordinary可拥有完全相同公开信息、跨会话记忆、可学习状态、planner和总预算；相同算法的逐步等价已经给出。下一科学协议必须先提出确实存在的信息处理/适应瓶颈，等真 adapter和新任务族预冻结之后再执行，不能扩大这个固定公开映射的满分样例来宣称 Hepta 或 RSI 收益。
