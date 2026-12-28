# 局部参数场实际执行器冻结前独立审阅

结论：未发现阻止这组源码进行一次已冻结实际评测的实错。审阅未运行模型、拟合或第三面板分词，未改变候选或任何科学门。

## 冻结身份

| 文件 | SHA256 |
|---|---|
| actual_v1/run.py | 9e804bee70d09b14be74425ea01b67e495c3f46ea401f8e9f4359ffff7f1b81b |
| actual_v1/observations.py | 83e8226871c24ffcaf51a02e1e6aa7662d74c58768bcc8bda070e9a6122a2f11 |
| actual_v1/prepare_data.py | f7cffea4265897f8873dfb3ee645f59488d16ac4dd22e00ad6fdbb4090d00ec8 |
| actual_v1/ACTUAL_PROTOCOL.json | 6ccf9aa38b6ce2c7dd241e388a6b446134b5c53f9c33f3dbcb5b1f44d6286dc7 |

fit 的四源身份见 FIT_SOURCE_REVIEW_ZH.md；候选 FIELD.npz 为 14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c。210 项独立候选核验见 FIT_RESULT_REVIEW.json。其含有限浮点诊断，不能称整个云任务成功：provider failed、post-input unconfirmed、缺少声明的 FAILURE.txt 均保留。

## 已逐段检查的实际机制

执行器重新使用完整原 batch 的父 head，随后显式应用状态依赖 field；没有替换模块、安装 hook、改写基础权重或自动微分。每次 apply 后拒绝非有限或非 F32 输出。零门行保留同次父输出位型；几何和点积仍全部执行，计时包括这些工作及失败调用。

生成函数仅接收 prompt、field、最大步数与 EOS。每次后继 prefix 来自实际 edited argmax，目标序列不进入循环，也不因目标失配提前停止。baseline 和 field 各自进行完整 free rollout，停止只允许 EOS 或 33 步；随后独立比较目标。teacher-forced 路径另外记录，二者不能互相替代。

第三面板固定取完整已知语料的第三个 64 KiB 段，候选身份检查在分词之前。没有替换或搜索 offset。64 个 context 对全部 250 个既有 context 及内部重复做检查；过去两次 64 行只属于已暴露面板。该检查拒绝精确重复，不代表语义独立或总体分布独立。

原科学门保持路径 0.95、保护最大 logit 变化 1e-5、保护最大绝对 NLL 变化 2e-5、保护 top1 改变为 0；旧 96 行风险为 sum(Δlogit²)/(2×96)≤2.5e-5；六个有限质量面板平均 ΔNLL≤0.01。设计路径 0.951 没有替代实际 0.95 门。

完整词表统计保留 hidden、可写列、冻结 logmass、完整 log_partition、真实标签 logit、冻结最大值及原 token ID。冻结列重建失配时，完整父/候选 logits 先落盘再抛错；压缩成功条件仍依赖执行器的完整数组比较及哈希，离线压缩数据无法独立恢复所有原始 logits。

## 最后两处修订的有界复核

finally 对 tensor readback 与 route/gradient 元数据 readback 分别捕获异常，任何一类未确认不变均尝试 restore_all，并记录恢复后状态与 route。原失败检查保持失败，恢复尝试不会将科学失败改为成功。末尾再核验源、输入、候选、模型文件及已经打开的语料 SHA；任一异常也进入结果。

free_greedy 异常分支保留已经完成的真实 prefix、generated token、hidden 与完整父/候选 logits，并保留当前失败 prefix；外层将该证据与 runtime 的部分 batch、field 失败数组一并写入 PARTIAL_FAILURE。正常完成和科学门通过分开记录。

## 可核验成本及局限

令 baseline 与 field 生成长度分别为 Lb、Lf。正常完成的 backbone/head 调用各为 52+Lb+Lf，输入行数为 337+Lb+Lf；输入 token 数为 43664+128(Lb+Lf)+[Lb(Lb−1)+Lf(Lf−1)]/2。局部 field 调用为 7+Lf、处理行为 337+Lf，来自六个面板、一次 teacher 合并 apply 及每个真实生成步骤。

此实现没有网络 callback 或多个物理 owner；不能据此报告去中心化训练的速度收益。生成长度不同的 wall time 也不能直接当等工作量速度比较。新的局部函数族与旧固定 head 问题不同；有限面板全部通过仍不等价于全模型逆解、改写泛化或总体质量闭合。

独立验收器将不导入本执行器、field 或 fit；仅读取冻结输出，以独立完整词表公式、原始 F32 位型、实际前缀递推及逐阶段计数复核。
