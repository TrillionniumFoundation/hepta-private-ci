# 唯一可行 STOP 时的 query 短路

[analyze_query_shortcircuit.py](analyze_query_shortcircuit.py) 绑定[原结果](results/original/result.json)（4b2f011a…）和[因果结果](results/causal/result.json)（6aadc70c…），只读重放3,072个请求、3,191个guard调用。原始trace的成本重算0不一致，0合法生成动作被删除，0反事实预算越界。

guard判断剩余预算能否在预留输出、支付critic后仍支付最便宜动作。当前reserve=0、C=1,632、minA=2,352。119个query发生时所有refine都已不合法，因此可在查询前直接结束请求。**省下预算不再使用**。每个受影响请求减少1,632 dense MAC，固定输出条件下净增κC=0.000890052356。guard的整数/分支工作不属于此dense MAC口径，未宣称零时延。

| causal模式 | 分割 | seed11/23/37可省query | 短路后平均净差vs fixed | 正seed |
| --- | --- | --- | ---: | ---: |
| Hepta | IID | 4/2/0 | −0.000794524 | 0/3 |
| Ordinary | IID | 4/3/0 | −0.000711416 | 0/3 |
| Hepta | OOD | 0/18/0 | +0.001166834 | 1/3 |
| Ordinary | OOD | 0/25/0 | +0.002112687 | 1/3 |

原feedback和新old_feedback短路后仍在全部模式/分割/seed弱于fixed。新两阶段策略的IID负结论不变；OOD正均值仍由seed23驱动。

这是固定轨迹的条件反事实，不是新runner执行或bitwise GPU复验。删除critic batch行可能改变浮点内核路径；不声称实测speedup或全局元控制最优。原冻结源和新residual协议未改。

可选`--library PATH --native-sha SHA`先绑定共享库字节，再经ctypes的`can_refine_after_query(4×u64)→u64`逐一核验所有guard调用。[基础 JSON](results/query_shortcircuit_analysis.json.gz)明确`native.checked=false`；原生验证须由实际附加收据证明，不能把零native调用记为验证通过。

随后已执行原生复核，另存 [query_shortcircuit_native_analysis.json](results/query_shortcircuit_native_analysis.json.gz)：库 SHA256 `1a704ead2ee6d3a8db7689377301f58be96e78a37fa65c0a0014ea4024a41e37`，13,728 bytes；3,191 个实际 native guard 调用全部与参考一致，0 mismatch。3,072 请求原账本与119次可省查询结论不变。这验证了这些输入上的原生guard行为，没有把反事实升级为新GPU runner或实测速度结论。独立512边界fixture与原生证明由runtime另行保留，未在此重复运行或混计。

两个完整 JSON 以 gzip 无损保留；[压缩与原字节身份](results/query_shortcircuit_integrity.json)列出双重 SHA256。解压后仍是原始 JSON，不改变任何分析记录。
