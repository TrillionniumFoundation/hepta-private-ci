# V4 接续使用样本域修复：静态合同

状态：静态候选，无新案例、Reader、native、训练、正式数据读取或 Git ref 写入。原 V3 取消和部分费用由 root 按原运行控制核实；不把取消当科学完成。

## 原合同与缺陷

原 PROTOCOL.json（9605 B，8859070a3894b0fd78a80fe44a82280f35550120a46fbc2cad06a2c2eeea868b）的 adoption 要求真实 original consumer、reload 和 experimental next-use，没有把其样本硬定为 T2。T2 的明确用途是训练池与第二代混合训练。ARM_CONTRACTS_V1.md（7464 B，077faac03db8108f7076c4f75a0111612bd556bb6f3b87cfb219ab5a0bf559d6）要求两代采用各有真实 next-use，也未指定 T2。两文档保持原字节。

原 selection_coordinator.generation 在 NUMERIC_ADMISSIBLE 后取 T2[0]；原 chain_ledger.close_generation 的 ACCEPT 只将 V1、V2 ID 并集传给 chain_records.next_use。后者确实检查唯一预测ID属于允许集。原训练 subject 与 V1/V2 的 rank 分组互斥，合法 T2 ID 无法满足该门。T2 是 coordinator 的实现选择，不是原 PROTOCOL 的 next-use 规定。

异常在实际 selected_next_use 后的 preview closure 才发生。session.host 留存 FAILED 并抛 WorkFailure，failure_bridge 把它记为 NO_ADOPTION，第一代失败会使第二代 NOT_STARTED。因此它不保证外层立即非零，不能用这种实现故障推导方法没有改善。

## 唯一生产改动

原 `probe=curator.rows("T2")[0]` 改为 `probe=curator.rows("V"+str(generation))[0]`。

第1代固定V1第一行，第2代固定V2第一行；不按预测、标签、candidate效用或既有运行结果挑选行。它返回原无标签 Window；原 A2 输入仍不含标签。这是接续使用样本域的语义修复，不称纯身份变更。该次真实next-use的输入与分数可能改变，但它不进入已经完成的parent/candidate V指标，不追加候选、不改变数值采用门。

## 实际消费链和不变量

数值门先完成 → 当前代固定V第一行 → 原 session.a2(next_use, ordinal=1, selected_next_use) → 候选最后一块真实 OWNER_HEAD_SELECTION 的完整payload → 新scope/run/operation的committed axis0 → 原raw_projection容量资格、CURRENT、witness和readback → 原chain_bridge和chain_ledger ACCEPT。

同一V窗可以再次用于独立接续使用；nu/sn/001与验证的vp/vc operation不同。fresh_claims仍按operation和原receipt拒重，不用旧评价结果冒充新调用。每次合法采用仍恰有1次ordinary Reader/commit，原预算、deadline、固定56/112、阈值、V/E划分及72h租约不变。

原88成员只有coordinator一份改变，87份保持，包括原ledger白名单、fresh_claims、数值方法、A2源/ELF/资格、H/W/R/T/O和所有旧来源。V3原目录/清单不覆盖。

已完整读coordinator、selection_facts、chain_bridge、chain_ledger、chain_records、session_runtime、invocations、raw_projection、failure_bridge、curator_inputs与原protocol。该ACCEPT路径未再发现确定接线阻断；这是有限源码审阅，不是实际owner/Reader通过声明。遵循root决定，不新增镜像toy测试或元数据资格层。静态域关系和后续单独授权的新正式实际ACCEPT原件负责验证，不重跑旧资格。
