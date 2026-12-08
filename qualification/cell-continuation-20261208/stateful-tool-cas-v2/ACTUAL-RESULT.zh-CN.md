# Stage CAS v2 真实交错与丢确认恢复结果

**BOUNDARY_PASS，18项冻结检查全部通过。** 这是原v1已真实出现的暂存替换错误的明确机制修复。core源码为 `59fe8850233ffe5b984dd722ecbcdb820436ba02`，实际runner为 `86060a8f570f467f3ec802d6c838a0246e5f3d0c`；完整源码bundle在执行前已ROG持久固定，SHA `60fc76040cfd143c529423842b9c91d55e87de0caebb16570bbb3932b70d3f23`。GitHub远端ref状态仍独立追踪，未伪报发布成功。

八个fresh Python进程真实执行23条工具请求，形成23条SQLite持久曝光、19条原request和1个被隔离的request key。所有预先记录的原请求与durable数据逐条完全一致。23条原ATTEMPT均保留，正常调用返回文件22份；第17条的原回应刻意丢失，直到末端封存仍记NO_REPLY_UNKNOWN，没有补造当时响应。

| 冻结问题 | 实际结果 |
| --- | --- |
| A stage 26并read确认，B改为14，A携旧revision提交 | 新请求真实返回stale_stage_revision；对象没有被旧commit修改 |
| B又将stage改回26；A再次携旧revision提交 | 另一新request再次真实CAS拒绝，排除了只是旧拒绝replay的伪ABA检查 |
| 在当前(v0/r3)合法commit | durable26/v1/r4；精确相同请求replay原receipt，无第二次效果 |
| 新进程cold read | 保留durable值、version、stage_revision及staged=None |
| 空stage discard | r4→r5；旧(v1/r4)commit仍拒绝，空值往返不复用epoch |
| stage27后，第17条commit完成但进程不发送回应 | 调用方收到空stdout并保留UNKNOWN；实际SQLite已durable27/v2/r7 |
| 恢复边界 | 下一worker开始前，仅做一次原完整request的只读lookup，取得historical_only原receipt；随后才执行新的world read |
| 最早read的精确replay | 仍返回历史13/v0/r0并标replayed；没有被当作fresh state |
| 同request ID不同bytes，再请求其原bytes | 依次conflicted/quarantined，先前真实效果和原receipt保留 |
| 末端独立新read | value27/version2/stage_revision7、无暂存值；当前目标在该读时刻满足 |

该工程序列的目标与动作由冻结fixture给定，没有使用学习到的planner选择动作，也没有构成普通用户入口的完整A阶段或七Cell收益。终末read是独立的实际调用，来源仍是本owned SQLite工程环境；它不冒称原生独立Observer签名托管或未来持续目标保证。

| 成本与曝光 | 实测 |
| --- | --- |
| 实际工具请求/持久曝光 | 23 / 23 |
| 普通返回 / 原丢回应UNKNOWN | 22 / 1 |
| 原receipt只读reconcile | 1，非新工具dispatch |
| 原始UNKNOWN之后未解决的worker结果 | 0；原UNKNOWN记录仍保留 |
| 父进程CPU | 0.140026798秒 |
| 八worker完整CPU合计 | 1.422328000秒 |
| 所计父进程与worker CPU合计 | 1.562354798秒 |
| 全段wall（终末RESULT写入前） | 3.669711321秒 |
| 已知handler CPU小计 | 0.031858254秒，已包含于完整worker CPU |
| 第17条handler CPU | null；没有用该worker完整CPU冒充handler时长 |
| 新神经forward / 自动重试 / 科学N | 0 / 0 / 0 |

八worker PID为5–12，完整CPU分别为0.328136、0.158079、0.164490、0.146377、0.190562、0.194128、0.096773、0.143783秒。父进程计时包括新world创建、source/runtime、PLAN及发起前文件落盘、原件回读和最终join，排除父进程导入/根目录创建及终末RESULT序列化；不拿该计时声称全物理成本已经覆盖。

`execution-v1-full.tar.gz`包含完整90份原件、217806原始bytes，压缩为21057 bytes，SHA `0cc82a3006b0c7b10a4e35bf39e4fb3d425264c4ffe2402f12e7f34f57e9f20a`。其中有每次原ATTEMPT/RESPONSE、8份完整进程stdout/stderr/退出、原SQLite、PLAN、汇总、故意空响应和只读reconcile。`COMPLETE-ORIGINAL-INDEX.json`逐份绑定SHA和长度，独立只读检查23数据库记录、19原操作、22普通回应、原UNKNOWN与进程身份；封存容器内全90份原字节再核对一致，原数据库SHA不变。此次只读索引/压缩CPU 0.065527868秒、wall 0.080206010秒，0额外工具调用、worker或模型推导。

此修复依赖真实v2 owner及其操作入口，不证明任意外部SQL/文件回滚攻击下的全系统完整性；当前没有覆盖现有数据库的snapshot restore API。后续原生ACT必须绑定实际owner、当前world及两项revision，公开v2正文必须保留这些字段。下一阶段才接当次current read→共享conditional planner→v2 stage/commit→最终fresh read→stop；ordinary control可得到完全相同planner/信息/预算。旧v1学习artifact不通过补字段冒迁到新v2世界。
