# Attention 等价推导 R1：修订后静态复核

完整读取固定 commit df8c7b0703eb2c117b6fdb949d8778be438441cd 的 theory/attention_parameter_equivalence_v1/THEORY_ZH.md（research/pft_inverse_boundary_20261231_debb7f791085 前缀），Git blob d5ec483907000d057c09df926b7aa85f1cc628f1。本复核没有执行模型、数值实验或代数测试。

R1 已闭合原静态审阅的两项具体问题。第 3 节将轨道明确为 (e^t WQ,e^t bQ,e^{-t}WK,e^{-t}bK,其余不变)，切向量包含 bQ 和 -bK；没有 bias 时省略坐标。于是前文 Q/K 乘积恒等式确实适用于该轨道，精确根处 DT v=v 的收缩障碍推导保持成立。第 4 节明确平均只把未加 M 的点积分数乘以 kappa，固定 mask/位置偏置不变，原无 bias、c=2 的 9/8 反例保持不变。

重新读取 R1 全文后，未发现影响所述显式实数 attention 范围的其它代数错误。Q/K 的 GL 等价、RoPE 交换条件、V/O 块的相消、非正交坐标的 M'=L^{-T}ML^{-1} 均沿用原静态核对。该结论不扩展成所有归一化/共享/量化实现的逐位等价，不否定固定坐标的受限编辑唯一性，也没有把理论推导计作真实去中心化训练或原生运行。

R0 审阅文档原样保留，其要求的条件在本 R1 中已满足；不重写历史审阅为当时已闭合。
