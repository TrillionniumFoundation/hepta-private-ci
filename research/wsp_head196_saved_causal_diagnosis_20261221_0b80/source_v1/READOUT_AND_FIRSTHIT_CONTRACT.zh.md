# 固定读出与精确别名证书的范围

本诊断只读取 196-head 比较的封存字节，不执行下述源。源来自 hepta-private-ci commit ee71992b317f7af6de27b6fd554d91e5303804c3，archive SHA 0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641。

head_programs.cached_head 将唯一原 outer AST 中 tanh 表达式替换为同一个保存 hidden，随后严格是 n['w2'] @ hidden + n['b2']。它只从网络取固定 W2/b2；保存 h 必须 shape(48)、F64、contiguous。head_common.out8 只取这四个输出，经固定原 sigmoid 得 p，再组成 [0,out0,out1,out2,1−2p,2p−1,p,out3]。first(q,mask) 是 legal mask 上严格 > 比较的 first-legal argmax。没有 public、mass、bank、posterior 或额外动态输入直接进入该读出；这些量的作用已包含在 h 内。

因此本次固定数值生产合同下，别名 key 是 H48 的完整 384 个原字节，加六个合法动作 bit。不忽略 signed zero、任何 h 分量或 mask。原参数和每个候选的参数在全部世界固定，算序/原 NumPy profile 按已完成事件绑定；别名检查同时要求这八个实际保存策略的 action bytes 完全相同。若此一致性失败，诊断失败，不删除输入量追通过。

对一个相同 key 组取全部 teacher 最优动作集合的交。交为空，则任何只依赖这个 key 的确定性动作函数都不能在该组每个状态同时选择 teacher-optimal 动作。这是比线性末层更宽的有限函数类的全状态见证。最多六个严格缩小集合的状态足够见证空交；初始全集行不需要保存。完整计算冲突组数，只按固定 world/state 顺序最多保存前 512 组见证，截断上限明确记录。

该证书不保证这些状态从 root 可达，不是 root 收益不可能性，不是参数范数约束的特定不可能性，也不是完整 NDU 最优性。没有发现空交不能证明线性/球约束类可表示 teacher。Teacher full optimal sets 均逐状态从已保存 Q/V 和 legal mask 检查，不只取单个 argmax 标签。

firsthit 合同另依赖 exact_graph.posterior_canonical 只改 rewards，不改 edge 概率/支撑。complete_pmf 的 unhit 在 candidate 对 E6 的 changed 状态清零，首次命中前两策略相同，因而已保存 firsthit 可用于两种支付语义的 E6 根值差恒等式；它不直接适用于 R3 比较。
