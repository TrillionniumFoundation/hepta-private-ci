# A3 两代链账本：执行前独立静态复核 V2

结论：GO_STATIC_WITH_LIMITS。已完整只读复核新版 chain_ledger.py、原 chain_records.py、38 案例、人工 fixture、执行 runner、合同与计划；未 import 候选、未执行资格、Reader、HIA、数据集或训练。本结论允许按父代理批准的人工协议进入验证，不是 38 项已经通过。

## 固定输入

SOURCE_MANIFEST_V1.json：3038 B，SHA256 d26b16de98563882809890740987ccb45ad54f7a52a9fa89501203b548252a7a。
chain_ledger.py：13028 B，6c7f94cb2c3f922899ede3c73e6afb5e3a534506c5ddb2c926ece693e47d8d94。
chain_records.py：6840 B，19963ef259f69c923ed4c6cc4527092b624e0d31b7e64eedfb1dd7bf4ed6c9c8。
qualification_chain_fixtures.py：7514 B，dc9d0dee845d6399eb36346f67eb7e765060bcb012fa60c83c05b10b075f196e。
qualification_chain_cases.py：12961 B，f7144463d429ac1b20ae81ad732bcd38df148b1a3f5f0e610ef2185b15ee1159。
qualify_chain.py：5181 B，6aac9921588038eceb5a97d0a857bda531e1a3bbfbf76ac56f06c7c0d15da47e。
合同：4832 B，55b9f3c490f25266ed6f5e13bd00be4f944afd2fbb297ebe4a511400b9e51cd8。
计划：1679 B，e9c3d0520b30d9fb0bcbf9800c9499345ebb568355f67c5be2d31674d57e0435。
exact_metrics.py 的当前文件身份再次只读确认：8094 B，9fc9329c5ea93da762056f4449731c2516bfb1ec041bd40a7715bdc099354441，继承原审查；本轮未重新运行。

## 原 V1 缺口的闭合

CONFIRMED_FAILURE 和 UNRESOLVED 现在把 failure_invocation_id 与 failure_receipt_sha256 加入同一 claims 列表，经 fresh_claims 与全部成功操作共用两个全局去重集合。重复失败 receipt、失败 operation 冒充后来成功均在唯一状态更新之前拒绝。NOT_STARTED 强制没有 operation，且不得同时携带 candidate/load/evaluation/next-use；它的 receipt 只作为因果关闭记录，不增加实际调用数。原 V1 发现及草稿保持原件，不改写为已通过。

新增最后两个案例分别复用了另一单位的失败 receipt、将失败 invocation 放入另一单位成功 next-use；两者会命中跨事件全局检查。refused helper 同时核错误类别/消息及账本前后快照，不以异常数量替代状态不变。

## 其余实质边界

完整父头五种身份、每种子的固定 Q/K、第二代新的 owner-load 与实际保留 payload 相等均仍成立。未知完成将单位封住；第二代只可零工作关闭，E 不得换一个新调用。全部 56 单位的 112 关闭记录先于一次 E 解封。三个相同头的 E slot 仍要求三组独立操作；拒绝候选不得进入 retained slot。缺任一种子不计算八种子完整平均，失败单位保留分母。

38 个固定 case 名称、顺序在 manifest/计划/代码一致。人工正例的分数偏移为 Q/8、Q/4，Brier 的两个差值分别为 7/64、5/64；这些是 fixture 的字面期待，不是实际学习结果。E 每次 288 行、按 64 上界分为 5 批，三 slot 的 15 个投影操作计数吻合。新增两个拒绝案例不改变原 36 案例。

runner 在任何候选 import 前核 GO、全部源、实际 resolved Python 身份，拒绝优化模式，要求 -I -B；输出 create-only，每案留原输入/调用/拒绝，失败不自动重跑。SOURCE manifest/输入 guard 在末端再核。资格只称人工结构检查；BEGIN 前或 import/外部终止等失败仍需外层原始 runtime 日志，不应据缺失 RESULT 推断零成本或完成。

## 不能扩大到的结论

receipt 与 digest 在此是已验证原件的投影，不具备独立真实性认证；phase 顺序不是跨主机物理时间证明。NOT_STARTED 的因果真实性、真实 CURRENT/owner/Reader、调用是否发生和成本必须由 A2 原件与成本账本另行核验。人工数据不能提供新任务收益、独立采纳权限、一般无反向传播训练或 RSI 证明。本轮没有新的静态阻断。
