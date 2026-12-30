# 加权全第一层有限扰动界 v2

同一原parent预算、固定h1、全768行W1支持的理想实数族中，新界排除原31条错误全部成为正确argmax。该32行诊断的正确数因此至多1/32，并非每个候选都恰好1/32：原唯一正确行仍可能变错。只需旧错误类保持高于真类，不要求全部预测类别不变。

| 界 | 排除 | 未排除 | 最小 margin/upper | 最小余量 |
| --- | ---: | ---: | ---: | ---: |
| v1_pair_cancellation | 14/31 | 17 | 0.695547568465 | -0.348310928602 |
| weighted_pair_cancellation | 31/31 | 0 | 1.86391218522 | 0.0752332575509 |

原v1每行margin与bound重现误差均0，14/31旧结果保持在原目录；31行新上界均不大于旧上界。逐行weighted_da、Cu/Cw及三项在RESULT.public.json。

## 改进及独立证明

固定parent head项改用||w⊙da||₂，避免低读出权重维度主导最大da。对g(a,t)=GELU(a+t)−GELU(a)先变t再变a，用|∂a g|≤L2|t|及Cauchy得到Cw，再交换j/y取较小输入范数。变量head交叉项仍用原Cu，完整界为U2=R1·Cw+R3||hj−hy||+R1R3·Cu。Cw≤||w||Cu保证U2≤U1。没有遗漏有限步或交叉项。执行前完整推导见DERIVATION_ZH.md，独立源与实际31行复核见INDEPENDENT_REVIEW_ZH.md。

## 范围

参考完整原parent，Eout=0，ACT固定child扣费；层0.005、全局0.0025未改，R1=0.0489818223064849，R3=0.00208218787784436。独立半径是耦合球外矩形，任意全层Frobenius扰动是对原支持/rank2的放宽，不是实际候选或生产资格。

仅W1矩阵和共享PRICE head权重可变，encoder、LayerNorm、bias及捕获h1固定。不涵盖这些上游或bias变更、其他预算、ACT/NDU控制、收益与未见行情。32行全部历史TRAIN/selection暴露。实数合并模型采用exact erf GELU和F64求值；有限CPU基线不是native F32全域舍入证明，也不能把新的encoder前向等同于本证书。

## 执行

作业1a2c5237d69-49c7-1ce82退出0且输出持久化，无stderr。NumPy导入后wall0.302956秒、CPU0.275009秒；峰值107085824B/536870912B，max/OOM/OOM kill均0。EXECUTION.public.json保留1线程环境、请求digest和终态。原输入未变，无候选、训练、encoder或ACT前向、生产写入。

结果75664B，SHAaaa4d878f5854296956aaa510448bed79eb475af078d15c7819406d266cffb37；源SHA703c1f3a1ef27f0e79895171bfd276861b2c213e3208ca87bea4b9388d320834。本地结果与远端精确一致。原v1不改写；本项后没有追加界家族或搜索。
