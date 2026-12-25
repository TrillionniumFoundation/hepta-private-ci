# 固定 DAG 增量价值 64 组资格源：独立静态审阅 v1

审阅者 hia_resume20。全文阅读 METHOD_ZH.md、incremental_value.py、qualify_saved_policies.py、PROTOCOL_FROZEN.json 和 READY_FOR_REVIEW.json，并从原包只读取固定 fixed_value_core.py 源成员。没有读取 Fresh16 的实际动作或价值数组内容，没有运行任何递推、参考、模型、argmax、law 生成或 DP。

## 身份

- METHOD_ZH.md：4904 B，7e08a933feb7bda4685b6ee7e3dc3460f76301deb10482af8671fd2b7e41bf8b。
- incremental_value.py：2393 B，2816678e7980c33f8232933246c0cd413f8e8bf9f2a7b698fc2a35c66209451c。
- qualify_saved_policies.py：13957 B，15ad233aa222a19f6b98c6d012f54f8b5eaf644fa2c50a07b387014d82793e17。
- PROTOCOL_FROZEN.json：18762 B，d501f4db829d89ea395c5c377bb9296c1a4f3b36dd5777e750bb1e3fcba9df02。
- 原 fixed_value_core.py：4912 B，b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314。
- 本次静读时 EXECUTION_CLAIM.json 与 output_root 均不存在。没有替 root 执行任何入口。

## 核心正确性：通过

最大编号优先队列以全部动作变化点 D 初始化。候选依赖边均满足 parent<child；弹出 i 后只可能加入小于 i 的前驱。已有堆内节点也小于 i，因此处理顺序严格递减。某个节点第一次入队后即加入 scheduled，后续不会重复入队；当它被处理时，所有可能影响它的后继都已经完成最终更新。

一个候选后继若未改变旧值，就不必继续传播。即使不同后继对某前驱的影响抵消，也只需在其所有更大索引后继处理后计算该前驱一次。对于从未入队的节点，动作未改变，候选非零概率依赖后继均无最终值变化，因此旧缓存仍等于候选递推值。按逆拓扑归纳，最终完整数组与候选完整递推相等。

该证明要求原值缓存确属同一原 law/策略、依赖关系完整、D 覆盖全部算子差异。通用函数本身不验证任意调用者提供的 predecessors 或旧值 Bellman 等式；本次资格由绑定的原存档、原 prepare_law、固定 build_reverse_index 及全状态对照承担这些前提，不能宣传为任意缓存的独立正确性认证。

原 _row 在动作 0/4/5 返回固定终端；1/2/3 返回精确 Fraction 的 sum p*(child_value−fee)。prepare_law 保证严格 DAG、合法 mask、有限值、非负概率，并按原语义精确归一化。因此只索引候选正概率边与原递推一致；零概率边严格无影响。该推论不适用于一般非线性 NDU 的单点零导数或循环 Reset。

## 固定资格合同：通过

源码将三条已保存动作向量与完整 mask 逐字绑定，不重新 argmax；仅两种原 law、两组固定比较。每个世界和 law 只建一个候选反向索引，然后分别从 parent、r3 旧值增量更新。所有状态逐 Fraction 比较原保存候选值，不只比较根或更新子集。

总 32 次原 law 验证、32 个反向索引、64 次增量递推、28560 个完整候选值比较和 48 条保存动作读取在终态核对。新增递推行总上限 28560。发生首次不一致前会先保存当组差异和已更新值，再拒绝。原 evaluate、verify_baseline、Actor、expm、law_graph 和数值框架都没有调用路径。原完整基线 Bellman 等式依赖原存档来源，本文没有把它算作本次重验。

成本说明包含反向索引 O(E')、队列和实际更新边，且不把有理数算术当作单位成本；完整对照读取也计成本。方法没有宣称对所有策略变动必然省算力，也保留原质量负结果。

## v1 失败保全边界：需最小修正

write_new 将普通分组输出、claim 和两份最终 RESULT 都计入 8 MiB 总预算，但没有给两个最终文件预留空间。若普通输出逼近总预算而导致后续普通输出被拒绝，except 虽捕获异常，最终 RESULT 的 write_new 仍可能因总量上限再次失败。应在普通输出限额中预留两份各最多 131072 B 的终态空间，并只让明确的终态写入消耗这份 reserve。该修订不改变科学 key、输入、64 次预算或数学算法；原 v1 应保留为未执行准备。

claim 前或 claim 后但主 try 之前的协议/环境设置失败，本身不保证有 RESULT。此类失败仍可由唯一 claim、工具终态和保留原件对账；报告不应将所有拒绝描述成必有完整科学 RESULT。SIGKILL、硬 CPU、磁盘/传输故障同理，不应通过新 key 自动重试。

本审阅建议先关闭上述 reserve 边界，再由 root 审查最终绑定与执行。静态审阅没有授权执行，亦不代表新泛化或模型质量提升。

