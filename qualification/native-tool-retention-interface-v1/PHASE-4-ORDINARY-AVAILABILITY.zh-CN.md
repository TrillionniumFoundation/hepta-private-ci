# 同一普通 owner 的独立保留状态：PRETEST

本阶段只增加实际普通 Tool Memory owner 的显式保留入点与可重开的独立状态，不发短时使用 U，不执行 Tool、学习 child 或科学任务。旧十文件 producer、十三文件 consumer、原 Memory/Replay issued/expires、旧七项操作均不变。

## 为什么正文和见证还不够

普通 Memory 正文可以记录历史声明；可序列化 Registry witness 本身不能授权。若未来仅凭 H 正文、其 SHA 或新 grant 接受使用，就可能把事后写入的声明当作过去真实 CURRENT。因此本阶段将确切 plan 绑定到原 namespace、scope 与真实独立 custody 目录 FD 的 dev/ino/uid/mode，并由原普通 owner 维护另一份 append-only CAS floor。复制正文、替换 data、丢失 floor 或换 owner/root 都不能自动恢复资格。

## 实际状态转换

1. 原 namespace 与 Memory owner 当前有效时，读取完整原 Replay/source，冻结含独立 custody 身份的 plan。完整候选 lease/IDENTITY 先持久化，再由原实际 Registry admin 显式发新的 retention lease；该原返回无论后续保存成功与否都保留。
2. 原 source 全量重验、实际 Host 排他门、同一个 Registry 的两个真实 opaque token 在同一 protected time 验证后，独立 floor 由 Prepared(0) CAS 到 Pending(1)。这是一次性操作，不自动恢复或重投。
3. 原 Host 路径执行真实 Memory Pending→SQL H/A ACK→CURRENT，保留所有原返回及后置失败。完整 HOST-RETURN 持久化、逐字回读与 SHA 计算先完成。
4. 再次原 source/owner/retention permission 入点核验后，独立 floor CAS 到 Available(2)，绑定完整 H/A pin、原报告 SHA/长度与实际 protected witness。末端 callback 只有小型 floor CAS，不重新 hash 大报告。原 CAS 返回、源后查、权限后查、归档失败分别保留。
5. 冷开仅打开原目录、原 complete identity、原独立 floor 与原完整报告；Prepared/Pending 不自动完成。File frontier 本身对完整恢复尾部建立当前 durable ACK，不声称未知旧调用已经返回成功。

Available 是实际保留控制状态的历史记录，`historical_pin` 也是数据；它们都不证明后续消费时来源未撤回。`check_control` 只观察当前控制文件、原 namespace/Memory owner 与原显式 retention lease，不是 U，不能替代下一阶段在真实 SQL/Host 排他范围内对所有旧 policy tombstone、Memory 修订、引用正文和 A 状态的现场重验。不同管理员之间不存在跨系统原子事务；后置失败不删除已完成的 ACK。

## 本阶段验收源码

两项新增真实 owner 机制测试准备验证：实际 Prepared/Pending/SQL ACK/Available 与同 owner 冷开、完整报告被改或独立 custody 缺失时拒绝；新显式 permission 撤回后零 Pending/SQL 提交。测试只使用明确 authored 的机制文字，不伪造 Tool outcome。此前 data-only 原 Replay 到期试验与本阶段的普通入口测试是不同层次；本阶段没有运行，也没有宣称跨短窗 U 已完成。

下一阶段必须补实际 SQL 锁内的 retained-source live entry 与新的短 U。跨原 namespace/root 到期延续仍为 HOLD；不得通过新 root、重包旧十四个 grant 或改原期限解决。
