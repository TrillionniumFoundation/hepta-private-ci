# 两代实际采用与最终 E 的离线顺序账本

本模块负责固定协议的原件投影之间的顺序与数值一致性。真实 A2 owner、CURRENT、三份 payload、原 Reader、Cell/witness、调用身份与源码身份必须先由其原始验证器确认。本模块不把 JSON 中的 CONFIRMED 标记当作这些原件的真实性证明，也不授予执行或采用权限。成本由已冻结的 cost_ledger 独立核对。所有汇总始终返回 actual_runtime_provenance_verified=false、cost_limits_verified=false、rsi_verified=false。

## 固定输入

七臂、八种子、两代、三个 E slot 与已冻结 PROTOCOL.json 一致。全部臂对同一种子从相同完整头字节开始；固定 profile 身份绑定共同 cell ID、六编码、T1 normalizer、modality/attention/shape，另以 qk24 digest 固定每个种子的24项 Q/K。JSON 全字节、语义、49个数、24个 Q/K、共同 profile 五种身份分别保存。不同合法 scope 可以读取同一完整头；scope不进入头文件身份。

评价集预先固定 role、窗口原顺序、subjects、exact_metrics 的集合身份。V1、V2、E subjects 必须不交；每批1至64窗，使用预先固定的64窗分块上界。实际 Reader 与实际已提交 axis0逐窗相等后，调用原字节 exact_metrics.measure；不在本模块重写 Brier、balanced accuracy 或阈值。原 exact_metrics.py SHA256为9fc9329c5ea93da762056f4449731c2516bfb1ec041bd40a7715bdc099354441。

## 顺序与失败

每单位只有 generation1→generation2，两代各一个关闭记录；不允许新增候选或重做一代。ACCEPT须同时满足完整父/候选V原预测、严格Brier提升>1/512、balanced accuracy下降不超过1/50、实际numeric参数改变，以及新候选原next-use。generation2必须有新原owner读取，且完整payload等于第一代真正保留的头。数值相同但JSON全字节不同不能偷偷替代parent；候选Q/K不能变化。

frozen每代仍有真实V读取，但只记NO_UPDATE，不自动成功。REJECT保留parent；优化器无候选、采用失败或预算失败保留原失败receipt并维持parent。NOT_STARTED不能同时带任何实际工作。UNRESOLVED将该单位封住，后续代只可记NOT_RUN_BLOCKED，不能补一个伪新调用；最终E缺失仍留在八种子分母。确认失败且旧parent仍合法的单位可以在E真实评价保留parent，失败不改写为优化成功。

所有原操作 invocation_id与raw receipt身份在整个账本中只使用一次；同一窗口可以在不同阶段真实执行，但不能把一次结果复制成另一次。任何检查失败先于唯一内存状态更新；失败不会消耗一个合法slot。真实调度器仍应对原科学调用使用其不可重试合同，而不能把离线拒绝解释成科学重跑许可。

## E与报告

全部56单位的112个关闭记录存在后才能做唯一E解封。解封后禁止新的选择。每单位E按theta0/adopted1/adopted2依次各一次；即使头相同也需独立实际调用。未被采用的candidate不能进入这三个slot。相应完整窗口/原顺序必须匹配冻结集合，实际预测缺失不能补0。

每臂只在8种子各有三个完整E时报告两个平均增益。少任一种子即INCOMPLETE，原complete_seed_chain_gains不删失败分母。至少6条double-accept且两个完整E平均增益为正只形成预先声明的descriptive_chain_success；它不代表固定学习器已递归改善自身的改进算法，不产生显著性、跨任务或RSI结论。

## 条件不变量

对所有合法关闭记录归纳：状态中的heads[g]等于该代ACCEPT的候选或此前parent；因此第二代输入与第一代保留头逐字节相同。phase只从SELECTIONS到E一次，且转换要求112项，所以任何已接收E记录都排在全部关闭记录之后。两个不变量是这个有限状态检查器的结论，前提是原件投影经真实A2验证、单一调度器记录顺序属实；不能将其扩展为跨主机物理时间顺序或底层存储原子性。

本片冻结前仍0候选模块import、0人工资格、0 Reader/HIA/官方HAR/训练。人工资格将独立冻结，不会把人工head或预测当作真实任务证据。

## 执行前独立审查修订

CONFIRMED_FAILURE与UNRESOLVED必须带原failure_invocation_id与原failure_receipt_sha256，两者与成功load/forward共用全局占用表；不得跨单位复用失败原件，也不得把同一失败operation重新计作成功。NOT_STARTED没有实际operation，failure_invocation_id必须为null；其receipt是保留的因果/关闭记录，可以引用原失败，不能计入实际调用。新增两个固定人工拒绝案例分别覆盖失败receipt跨单位复用和失败operation冒充后续成功。原V1静审与未执行草稿保留。
