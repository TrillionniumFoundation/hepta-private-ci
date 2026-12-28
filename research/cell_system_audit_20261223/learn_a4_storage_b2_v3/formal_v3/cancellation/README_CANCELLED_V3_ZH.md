# B2 V3：因确定的采用路径接线错配主动停止

正式输入和两个实际 GO 已先发布于 f7dc12ad263a92707018b0baef415d1f02da6990；此记录保留其后的唯一真实运行，原件和来源不改写。

## 实际运行

- ROG 原 job：1a2a696bd16-d253-18a5b。
- 原 request digest：c1a04575f64a8f0aff8b81a904b22888a88639b6267567b4f694782dbdc23d35。
- 创建：1798091226390 ms；权威终态：1798091308674 ms。
- 状态 CANCELLED，exit -15，cancelled=true，timed_out=false；输出完整、持久，stdio 均为 0 B。
- 创建至终态的控制面跨度为 82.284 秒，不能代替正式单元 active 成本、累计 CPU 或所有历史费用。
- 这是 root 主动取消，不是超时、自然完成或自动重试。已经发生的科学操作和最后在途状态需由保留原件统计；未知项不能填 0。

## 确定的源码矛盾

root 全文读取原 selection_coordinator.py、chain_ledger.py、chain_records.py 和 selection_facts.py，身份匹配冻结 source88。

1. selection_coordinator.py（f947577e1f4942feeca2a759bb645d5bef86bc0bfbd2480b232d1a3e9177fb7f）在 NUMERIC_ADMISSIBLE 后固定选取 T2 的首个样本，执行新的真实 next_use。
2. chain_ledger.py（6c7f94cb2c3f922899ede3c73e6afb5e3a534506c5ddb2c926ece693e47d8d94）对 ACCEPT 只传入 V1 与 V2 的 ID 并集。
3. chain_records.py（19963ef259f69c923ed4c6cc4527092b624e0d31b7e64eedfb1dd7bf4ed6c9c8）要求 next_use 唯一 prediction ID 属于该集合。
4. 既定训练、验证 subject 划分互斥。因此合法 T2 next_use 不能通过上述 ACCEPT 记录条件。

这不等于优化器没有产生改善。原 session.host 会将闭合阶段异常保留为 WorkFailure，调用方可将其记成 NO_ADOPTION；若在第一代失败，第二代可能被记成 NOT_STARTED。外层甚至可能继续运行，因此不能仅凭外层 exit 0 或采用次数为 0，把此实现错误解释为学习规则的负效果。这里是源路径证明，不声称本轮已实际运行到该分支。

## 最小修复方向

独立架构复核确认原 PROTOCOL 的 adoption 合同要求真实 reload 与原 consumer，没有硬定 T2。新版本拟仅选取当前代已经固定的 V1 或 V2 首个样本；保持账本白名单、单候选、数值阈值、owner 回读及 invocation/receipt 去重。再次使用相同窗口必须是一次新的真实操作，不能重放已有回执。

原 V3 文件和运行保持原貌。修复必须进入另一个冻结源码版本、独立输入和唯一运行身份；旧 GO 不可直接挪用。后续原件归档将追加到同一历史链，完整历史成本仍不能声称已知。

本轮不是完整学习比较，不作 E 效果、七谱系联合学习或 RSI 判断。
