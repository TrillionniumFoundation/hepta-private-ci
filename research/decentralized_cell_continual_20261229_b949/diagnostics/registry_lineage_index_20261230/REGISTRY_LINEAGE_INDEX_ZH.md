# Registry 祖先资格的增量索引

## 目标与原始执行证据

固定基础为 `1348b181d54615afa0bd6aba4c30b104e034c953`。同版本的原生
learning-artifacts crate 执行报告为 200 passed、1 timed out、2 skipped。
唯一超时是实际发布 257 个节点的
`real_owner_dag_enforces_node_bound_at_256_without_recursive_stack_growth`，
两次分别在 60.009 与 60.043 秒终止。本文改动尚未执行新的原生测试，不能把
下述复杂度改进当作该超时已修复，也不能换算成部署吞吐。

源码中，`ArtifactRegistry::validate_manifest` 对每个有父节点的新记录调用
`lineage_is_eligible`。原实现从父节点遍历到根，并为每次查询重建 visited 集合。
对长度 R 的链，完整 snapshot replay 的这部分工作最坏为
O(R² log R)，不包括文件、事件摘要和签名处理。真实 publish 还读取历史头与
checkpoints；这项优化不省略那些读取，也不解决外层目录 entry 数无界的问题。

## 不变量及等价性证明

对一个经 `append` 接受的记录前缀，记 `eligible(v)` 为“v 及其每个祖先都处于
Candidate 状态”。新的私有 `lineage_eligible` 字段满足

`lineage_eligible(v) = eligible(v)`。

证明按已接受事件数归纳：

1. 空 registry 没有节点，结论成立。新 Register 的 artifact identity 必须尚未存在；
   若有父节点，父节点必须已经存在、具备资格，且 generation、kind、objective
   满足原校验。新节点设为 Candidate 且资格为 true，恰好等于原祖先查询。
   已存在父节点加上新 identity 也保证单父图不会引入环。children 只记录这一条
   已校验的父子关系。
2. Quarantine 或 Revoke 会把自身变为非 Candidate。其自身与全部后代的资格
   都变为 false，其余节点不变。实现用显式待处理栈沿 children 传播，保持直接
   state 的原语义：后代可以仍显示 Candidate，同时因祖先不可用而不具备资格。
3. 若访问到已为 false 的节点，其全部后代之前已经失效；由于新 Register 禁止
   接到不可用父节点，失效后不能增加新的合格后代。因此可安全停止该子树遍历。
4. 本状态机没有恢复到 Candidate、修改父节点或删除记录的事件。事件 identity
   的合法重放在原 idempotency 检查返回，不执行索引修改；非法事件仍在修改前
   被原校验拒绝。重复重放历史 Register 不能恢复任何资格。

`from_snapshot` 与 durable snapshot reader 仍逐条运行同一 `append` 校验，索引
随原记录重建。索引不序列化，不接受调用者给定的资格位，不缓存文件或 CURRENT，
也不新增选择、发布、奖励或权限 API。事件编码、记录、摘要与存储格式都不变。

该索引只实现原 V1 单父祖先资格，完整 V2 多父 DAG 校验和 target dataset
withdrawal 仍由原 owner 分别执行，不能用这个资格位替代。

## 资源边界

每个节点有至多一个父节点，children 索引总边数不超过节点数。一个节点只会从
true 变成 false 一次，其子边也只会被失效传播访问一次。对一个 registry 的完整
合法事件流，新增索引的空间为 O(V+E)，注册与单次资格查询为 O(log V)，
所有失效传播合计为 O((V+E) log V)。完整 replay 的资格检查部分由最坏
O(R² log R) 降到 O(R log R)。这些是该内存状态机的算法界。

这里的 Register 界指新事件的资格检查及索引工作；既有相同 event identity
重放仍通过 `records.iter().find` 找回原 receipt，最坏为 O(R)。事件编码、
摘要生成和候选枚举也保留各自原成本，没有宣称所有 append 都为 O(log V)。

以下开销仍在：snapshot 字节读取及解析、事件摘要、历史 CURRENT 记录验证、
原 checkpoint 读取、目标完整 V2 body 与父关系核对。跨调用重新读取文件的义务
没有改变，训练收益、全系统吞吐与部署延迟也没有由此获得证明。

## 新增实际路径回归设计

- 分叉双根树：每次 Register、局部 Quarantine、祖先 Revoke 与后续直接 Revoke
  后，用 public manifest/state 沿祖先遍历的独立语义查询比较资格与候选枚举；
  同时验证 clone 与完整 snapshot replay 的结果。
- 旧 Register/状态事件重放保持原 receipt，不能恢复资格；对失效后代继续注册、
  producer 自评等原拒绝路径不修改快照或索引。
- 4,094 节点深链，随后 Quarantine 与 Revoke 到达原 4,096 记录上限；迭代传播
  不递归，snapshot replay 后全部资格保持 false，后代直接 state 保持 Candidate，
  超过原容量仍拒绝。

测试实现随本提交提供，执行结果由后续固定源原生日志记录。本提交没有抬高
nextest 超时、取消既有回归或减少真实 owner 发布边界覆盖。
