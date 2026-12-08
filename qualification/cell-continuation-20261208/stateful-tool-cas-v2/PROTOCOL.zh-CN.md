# Stage CAS v2：具体并发缺陷、修复合同和预冻结工程验证

旧 SQLite v1 只在 commit 检查 durable version，stage/discard 不推进它。源码直接给出反例：a=13/v0；A stage(double,v0) 得26；A独立工具read确认stage=26；B stage(increment,v0) 替换为14；A commit(v0)依然通过并提交14。末端read可以发现目标失败，却不能防止这次错误提交。本阶段独立新 world 实际执行这六次调用，保留全部原请求和回应；旧二十条 fixture 原件和已冻结六文件学习 ABI不改。首次反例是一个进程中的两个逻辑 writer、六个真实 SQLite 事务，不冒充两个独立签名主体。

## 修复合同

v2 使用新的 request/receipt/config schema、独立 world 和 `*_v2` 表。所有 public 入口在每次调用时检查实际配置 profile 与完整世界承诺；旧 v1 不能在 v2 表上静默执行并绕过新字段，v2 也不能对旧库自动安装新表。创建只允许不存在的新文件，不提供把旧 snapshot 写回当前同名世界的接口。

每个对象新增持久 `stage_revision`。stage、commit、discard 的请求必须同时给出 `expected_version` 与 `expected_stage_revision`；BEGIN IMMEDIATE 事务内实际读取、比较并通过带两项 WHERE 条件的 SQLite UPDATE 完成修改。同值 stage 和允许的空 stage discard 成功也加一，commit 同时推进 durable version 与 stage_revision。读操作返回实际 stage_revision。所有成功修改都严格推进，SQLite signed i64 上界耗尽时拒绝，不能回绕或隐式变成 REAL。失败 CAS 不改对象状态，但原拒绝与曝光照常持久保存。

commit 还要求真实 staged-present 和相同 staged_base；0 是有效 stage 数值，不能与 None 混淆。完整请求 digest 包括 schema/profile/world/object、payload 与两项 expected 值。相同请求的 replay 只返回其历史 receipt，不重新执行效果，不被当作 fresh read；相同 request ID 不同 bytes 保留隔离。原始 request 与曝光不可覆盖。

单调性证明：在一个对象的成功更新序列中 r 每次加1，所以任何先前观察到 r 的操作，只要中间已有成功 stage/discard/commit，就不可能在当前行满足 expected_stage_revision=r；暂存值回到相同内容也不能造成 ABA。BEGIN IMMEDIATE 让检查与修改之间没有别的 writer 获得写锁，SQL 双条件 CAS 再明确约束实际目标行。该结论依赖此真实数据库 owner 及 v2 操作入口，不能由调用者布尔声明或假定独占替代。

## v2 冻结真实交错序列

固定公开映射仍为 k0..k7 对应 increment/decrement/double/negate/square/floor_half/mod_five/add_seven；新世界 a=13/v0/r0。此样例用于状态机制修复，不是隐藏工具学习或新的科学 cohort。八个 fresh worker 依次执行下表；进程批次切分只为真实冷恢复和交错写入，worker标签不授予原生身份。

| Worker | 实际调用序号 | 冻结操作与期望 |
| --- | --- | --- |
| 1，A | 1–3 | read；stage(k2, v0/r0)→26/r1；read确认26/r1 |
| 2，B | 4 | stage(k0, v0/r1)→14/r2 |
| 3，A | 5–6 | commit(v0/r1)拒绝；fresh read见13、stage14/r2 |
| 4，B | 7 | stage(k2, v0/r2)→26/r3 |
| 5，A | 8–12 | 旧commit(v0/r1)仍拒绝（同值ABA）；fresh read；合法commit(v0/r3)一次→26/v1/r4；原请求精确replay；fresh read |
| 6，冷恢复 | 13–16 | fresh read26/v1/r4；空stage discard(v1/r4)→r5；旧commit(v1/r4)拒绝；stage(k0,v1/r5)→27/r6 |
| 7，丢确认 | 17 | commit(v1/r6)真实事务完成后进程故意退出不发回应；调用方保留UNKNOWN，不用空stdout当失败或成功 |
| owner只读 | 非新调用 | 按第17项完整原request从持久journal读回原receipt，确认原效果；此为historical readback，不是fresh世界读 |
| 8，恢复与回放 | 18–23 | 新read27/v2/r7；精确replay最早read仍返回13/v0/r0并标replayed；新read；第17原ID不同bytes触发conflict；其原bytes再请求为quarantined；末端新read仍27/v2/r7 |

API 调用总数为23，另有一次只读原操作回查；故意丢确认的原UNKNOWN和随后readback同时保留，不能把历史UNKNOWN擦掉。每次实际调用前记录原尝试，每个完整返回单独落盘；完整 worker stdout/stderr、退出、CPU/wall和环境输入固定。若某worker异常而未完整返回，保留实际已完成成本与未知部分，不自动续同cohort或重发新key。

序号5和8使用不同的新 request ID，但都携带旧 expected pair(v0/r1)，因此第8项必须经过实际CAS检查，不能靠回放第5项的旧拒绝冒充ABA验证；序号10/11才是特意使用完全相同ID和bytes的合法replay。计数上界均固定为SQLite signed i64最大值2^63−1；耗尽测试的接近上界初值由明确的测试fixture写入，不伪装成实际经历了这些更新次数。

必要单元边界另外覆盖：两计数到i64上界耗尽无对象写入；staged=0可commit；错误profile/缺字段及v1↔v2混用拒绝；合法拒绝曝光仍在journal；精确replay与同ID冲突；冷重开保留state/revision。这些测试及本工程fixture的真实 API 数各自单列，不并入科学 N。

原生后续 ACT adapter只能使用v2的双版本 CAS。当前公开 read旧正文只是历史资料；下一正常任务必须从实际新owner read建立当次版本，并以最终新read验证goal与stop。ordinary control获得同一planner、同一信息和预算；符号条件规划、版本正确性和冷恢复不证明七 Cell 净收益、native资格或RSI。
