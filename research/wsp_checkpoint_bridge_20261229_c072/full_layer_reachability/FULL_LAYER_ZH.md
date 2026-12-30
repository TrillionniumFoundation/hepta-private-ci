# 全第一层放宽族 v1：14 条排除、17 条未排除

在原 parent 层预算和全局预算下，将 scorer.1 可变支持放宽到全部 768 行、参考设为完整 parent、ACT 固定 child。本次两种界都排除原31条错行中的14条，17条未被排除。未排除不证明存在可行权重或rank2 adapter，也不能把此前top4支持族的31/31直接外推到本族。

| v1 上界 | 排除 | 未排除 | 最小 margin / upper | 最小 margin − upper |
| --- | ---: | ---: | ---: | ---: |
| pair_cancellation | 14/31 | 17 | 0.695547568465 | -0.348310928602 |
| triangle | 14/31 | 17 | 0.121760773195 | -1.07687498092 |

## 原预算与范围

每层相对界0.005、全局0.0025保持原定义。S为0–767，Eout=0、M=完整parent；原child对应D=Wchild−Wparent。固定child ACT仍扣费。R1=0.0489818223064849、R3=0.00208218787784436；parent完整head范数0.416437575568871。两半径是耦合全局球的外矩形，不能同时用满而称为真实候选。任意全层Frobenius扰动放宽支持和rank2，仅作安全上界，不是部署资格。

配对有限扰动上界完整保留表示项、head项与交叉项；推导见DERIVATION_ZH.md，原冻结公式和门见PROTOCOL.declared.public.json，逐31行见RESULT.public.json。独立审查见INDEPENDENT_REVIEW_ZH.md。

本模型固定原h1、LayerNorm、encoder与bias，使用捕获F32有效权重作为实数参考、exact erf GELU、F64求值。parent和child基线各32/32 argmax匹配capture；h3最大差2.41011474e−5、logit最大差约7.25e−6，因子合并有效权重差0。这些有限检查不构成native F32全域舍入证书。

## 执行与保留

作业1a2c512ff4e-49c7-1cc86退出0，完整输出持久化，无stderr。NumPy导入后wall0.235240秒；cgroup峰值105381888 B/536870912 B，max事件、OOM与OOM kill均0。原输入结束时未变，本地结果与远端文件SHA/大小完全相同。

结果66606 B，SHA180f1e9a33b459d9f6685304cf19dabcc21ed090846dcef79cb615460873aa96；执行源SHA8b0e31c576e860f93159081f229158cdc9dd6107f0420ce1441496c8102359e0。权威终态与请求digest在EXECUTION.public.json。

无encoder、ACT前向、训练、候选、生产写入或新观察。32行均历史已见/参与过训练和选择。本包保留v1的14/31与17未排除。另行预声明的weighted_full_layer_v2独立保存更紧界，不改写本包。
