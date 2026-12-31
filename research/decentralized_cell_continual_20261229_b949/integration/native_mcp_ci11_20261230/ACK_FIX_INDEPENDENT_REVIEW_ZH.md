# 历史 adoption ACK 修复：独立静态审查

审查源为根代理隔离目录 /tmp/hepta-adoption-ack-fix-b949 的完整 FIX.patch、candidate/cell_head_adoption.rs、candidate/adoption_tests.rs，以及原 cell_parameter_bundle_owner.rs。源依赖另外从固定 1526946 正常 GitHub 读取，三份本地原件 blob 全部匹配；没有执行 Rust、重新投递 CI 或修改根源码。

| 原固定依赖 | Git blob |
|---|---|
| hepta-agentd/src/cell_head_adoption.rs | 8f6017966e689f9fb400bf576b943f6f17f25e59 |
| hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs | 3d1386a8eeacd7580a955bf365c3e01b5df90792 |
| hepta-agentd/tests/native_q24_encoder/adoption_tests.rs | 8801b4933cfc990ed836d3644b836d39494499a5 |

两个候选 blob 分别 fdf204df2b8b3c482b112c981bc8f13f7fa18475、f64c9cb5b5ba12482fbce991cbc6f18baf167144；根公布持久提交 9262bdd311dfb405976b55cdbd4522ed44c83ed2。详细 bytes/SHA256 见同目录 ACK_FIX_REVIEW_PINS.json。

结论：所审差量未发现确定的类型、借用或权限阻断。原 bundle owner 的 replay_receipt 首先把 operation_id、sequence、bundle_id、bundle_digest、predecessor_head_digest、head_digest、authority 七个不可变字段与实际 owner receipts map 全部比较，缺失或冲突仍拒绝；成功返回的是同一记录，只把 disposition 标成 IdempotentReplay。

修复在上述真实读回、真实 state adoption lookup、定义/operation 校验之后，才把返回值的 disposition 恢复为私有 prepared 中原 publish 收据的值。该 prepared 不能由外部反序列化 DTO 自建，其 expected receipt 来自原 bundle owner 的隔离 preflight；真实 adopt 也要求完整 receipt 相等。因此 ACK 查询可稳定返回原历史 adoption 收据，不会把本次历史读取误当新 append，不改变 owner 存储、Eq、当前 bundle 或 state。完整 whole-object Eq 回归保留。

历史 ACK 仍为 DENY_ALL，只证明两个实际本地内存 owner 有相同原操作历史；它不授予当前使用权、不恢复旧代际、不成为跨 Memory/Artifacts 的原子回滚证明。one-sided/conflicting history 拒绝分支原样保留。首次 forward/adopt 路径未改。

测试把原 training-only/next-only 循环拆为两独立顶层 nextest 用例，加上原正例共三顶层，每个进程只有一套 paired-turn fixture。原三个 fixture 与六次 capture 预期不增加，所有训练源/下一请求源独立有效性、attempt None、state/bundle 不变、真实 withdrawal、历史 ACK whole Eq 均保留。符合真实 home OnceLock 的单进程契约，不是放宽生产门。

这只是独立源码审查。原 CI11 两次 ACK 失败仍是真实失败，新源尚待统一资格验证；不能以本审查替代运行日志。
