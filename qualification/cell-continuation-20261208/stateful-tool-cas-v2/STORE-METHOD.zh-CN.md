# 双版本 SQLite CAS 实现与已观察到的旧缺陷

`v1_counterexample` 已在新世界真实完成冻结的六次工具调用。A读到了暂存26，B随后同v0替换为14，A旧v0 commit仍返回ACCEPTED，终末read为14/v1。目标26确实失败。CPU为0.227275283秒、wall为0.359498963秒，两个逻辑writer在同一进程、六个独立实际事务，0额外OS worker/神经forward/科学N。没有把它描述为两个独立签名主体。

该反例的完整15份原件、68515 bytes封存于 `v1-counterexample-full.tar.gz`（5700 bytes，SHA `7573f2b5050dede28580cd488bd2cea93d670e4d54c2a05cca9bb40661081e35`），包括PLAN、六对ATTEMPT/RESPONSE、实际SQLite、RESULT。`V1-ORIGINAL-INDEX.json`逐份绑定原字节；压缩后完整回查一致，没有重跑工具。

新实现位于 `experiments/stateful_tool_cas_v2/store.py`，使用 `hepta.sqlite-tool-request.v2` 和 `hepta.sqlite-tools.stage-cas.v2`，表为 metadata_v2 / objects_v2 / requests_v2 / exposures_v2。每次实际操作检查当前v2配置及世界commitment；世界不符时先返回 scope_rejected 并保存曝光，不读取或隔离其他世界已经存在的request，也不为未准入scope安装原操作记录。原scope合法时才进行完整request digest的幂等/冲突处理。

stage、commit、discard都在同一真实 `BEGIN IMMEDIATE` 事务下读取并校验 `(version,stage_revision)`，且实际UPDATE带这两项条件。成功stage与discard只推进stage_revision；commit推进两项。两项最高为2^63−1，执行加一前检查，不依赖SQLite溢出后的类型行为。SQL约束另要求两字段为非负integer。当前版本没有重写已有数据库状态的restore API，冷恢复只是重新打开原数据库。

原始read replay保持原receipt。`lookup_original(path, raw)`只读精确原request的持久记录，显式返回 historical_only，不能被当成当前世界观测，也不会重新dispatch。冲突隔离后它仍能读出原操作及quarantined状态，避免误删历史效果。

九个有针对性的测试全部通过：两写者暂存替换和同值ABA；空discard/同值stage推进；staged=0可提交；两计数i64耗尽；schema/缺字段/布尔浮点计数/v1↔v2交叉入口拒绝；错误世界不能读取或隔离原操作；历史查询；probe真实SQL savepoint回滚；新stage_revision不能绕过旧durable version。第5与第8型ABA拒绝使用不同新request ID，以免只是回放旧拒绝。

测试实际尝试33次API，27次返回完整profile结果，6次在合法profile结果前拒绝；另有1次只读原操作查询，以及2次明确的测试初始状态写入以检查i64边界。两次fixture SQL写入不是自然运行到2^63−1次更新。完整每次原request、结果/错误与每个fixture最终状态都在 `STORE-UNIT-v1.json`。CPU为0.234707045秒、wall为0.276576403秒；无额外OS worker/神经forward/科学N。此单元阶段的计数不混入下一23次实际多进程工程边界。

下一阶段按已冻结协议执行八个fresh worker、23次工具调用，实际触发一次commit后丢确认，先保存UNKNOWN、再用原receipt只读reconcile，随后新read检验世界。尚未执行的这一阶段不写成通过。原生ACT和公开正文v2端口还需接入stage_revision；旧v1六文件学习artifact继续保留其原身份和限制。
