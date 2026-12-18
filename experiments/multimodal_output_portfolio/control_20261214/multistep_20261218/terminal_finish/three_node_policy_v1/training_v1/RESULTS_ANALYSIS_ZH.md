# 旧8三节点控制器：实际一次拟合及独立审计

本结果绑定科学源 c55224abd408692ab7335276710738d0c22290a4、执行源 332827767c17728f56744cb43878928b7d6bb3a9。只使用旧8同一内容批的12个cohort；未读取新8、未执行模型、未做自动微分或改变原参数。POLICY.json 后由根冻结于95a5dde9715957e275ef58dea984a33b2132ec99。

## 1. 实际执行与身份

2026-12-18 13:05:37.569 至 13:05:48.530 UTC，wrapper exit0，fit/audit子进程各exit0。wall10.962803737秒，子进程user CPU4.214729秒、system CPU0.534177秒，峰值RSS37028KiB。实际仅一次fit、两次固定ridge solve，均rank12；源和旧输入SHA始终不变，无重试。

POLICY文件SHA256为 fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274；head0后接head1的float64 C-order字节SHA256为 a0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16。FIT_ARRAYS.npz保留原始系数与风险训练节点。

独立读者实际4840/4840通过，无fatal、无失败、无近似并列。最大标量差2.2193036093514155e-16。70位Decimal正规方程最大分量：head1为1.235036383995982e-15，head0为1.293900501877308e-16；对应固定设计/固定目标的23000倍Frobenius残差代入分别约5.7484e-11、5.4632e-12。这只核对已定义线性问题的数值解，不是新内容或LLM权重误差界。

## 2. 实际学到的选择

所有144个旧数据预算/风险/cohort决定均在k0选择FINISH，反事实选择费用均2 batch NFE。构造root目标时，768个k1/risk子策略决定全部FINISH1。因此root的short/full两列对应相同实际子策略回报，其微小系数差只是同一线性求解的浮点结果。

本轮没有学出会继续计算的自适应调度。这个结论不通过改alpha、计算折扣、utility费率、risk节点或特征来修饰。现有固定时钟κ=ln2/32、费率1/256及alpha=1/2的任务偏好，使延长计算的质量改善不足以抵偿费用与延迟折扣。

下表为budget16、eta0=1时的原保存经验CE；每个单元只含同一8图批的3个seed回报。

| 条件组 | FINISH0/本策略 | 常量FINISH1 | 常量FINISH7 | 所选批质量均值 |
|---|---:|---:|---:|---:|
| mean / matched |0.486354890933|0.456074609871|0.416270448704|0.515872541193|
| mean / cyclic_shift_1 |0.358245990284|0.333866725067|0.290082550517|0.382091304336|
| sampled / matched |0.485050544868|0.454815709544|0.413908488696|0.514510565089|
| sampled / cyclic_shift_1 |0.358151459727|0.333834194762|0.289893385836|0.381992461035|

全部48个保存CE单元中，策略CE与逐cohort事后最优可行终点的CE相同；这只是旧数据内已完整观察的反事实比较。该事后选择不能部署，固定FINISH0基线已获得相同表现，不能把这个结果称为学习优于常量基线。

## 3. 尚未建立的能力

这些12cohort来自同一旧8图内容批，不是12个独立内容任务；64风险训练点也没有增加内容样本量。训练子策略与root回报使用相同development数据，未建立无偏泛化估计。k0的三项能量统计无法区分同一seed/posterior下matched和循环置换context，已在冻结设计披露。独立审计证明执行符合协议，不能填补信息可识别性或自然分布外风险。

新8仍须保持固定参数、全部144决定先持久化，再读取评分目标与端点；其固定压力组也不是iid随机抽样。所选2/4/16 NFE是反事实单路预算，不能抵扣为收集所有端点实际支付的624 batch NFE。

## 4. 完整记录与解压

PUBLICATION_MANIFEST.json列出30件完整原件或无损压缩件。七个长JSON/JSONL以gzip(level9,mtime0)完整保存；未删除行、四舍五入结果或截断案例。COMPRESSION_RECEIPT.json给出每个原件与压缩件的bytes、SHA256和Git内容身份，所有解压结果均已逐字节核对。

AUDIT_CASES.jsonl原件1010054字节、4840行，SHA256 be4fc9fa1e9f67dbcbf15f074005cd4ebcc361e987f38e9807ade4507b75b9c9；完整AUDIT_CASES.jsonl.gz为189275字节，SHA256 729d6c88f36e37b0bbb96f83cc96cf08551487f0317ea46e38bb4a367efb3ed7。可用Python的gzip.open(path,'rt')逐行json.loads读取；FIT_CONTEXT、RIDGE_STAGE_1/2和全部development标签、决定、评价同法读取。原文件仍在实际执行目录，原执行manifest未改。

核心静态peer为f572f0a01f18d94d9cfbba4fe09ac7f5f0f743a1；执行层独立reader静态peer为ded92ee1f3724f73dce45cba523d3a42fca7d4b9。后者只读源码，实际数值事实由本轮完整执行记录支持。
