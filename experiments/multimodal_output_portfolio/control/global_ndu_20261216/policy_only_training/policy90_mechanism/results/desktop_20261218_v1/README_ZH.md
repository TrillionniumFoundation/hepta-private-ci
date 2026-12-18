# Policy90：固定 CPU/F64 机制验收原件

本目录归档一次已经完成的机制运行及其原始输出。源版本为1623d7d57460810f42101669b00e70ed435f0f16，desktop作业为1a287c7a4b0-774e-4702；运行成功，accepted=false、training=false、fresh_quality_evaluation=false。恢复文件、复核有理数和归档没有重跑实验。

## 完成的检查

| 项目 | 实际结果 |
|---|---|
| 代表状态 | 16 prompt × 9 gap × 8 count，共1152态 |
| 调用 | encoder 16；旧policy 1152；新policy 1156 |
| 零交互扩展 | 旧16特征、5 logits、4合法log-probabilities、4 probabilities，各1152次原始F64字一致 |
| 最大绝对差 | 四组均为0 |
| 解析修复 | 另4次lambda40调用，原q外包下误差达到事前冻结的19/193200阈值 |
| 来源 | 11源码、20输入及3元数据文本；前后身份一致 |
| 退出 | parent通过；child exit0；child进程组已消失 |
| 未增加的计算 | 训练、rollout、新Q、CDF、LP、RNG、physical sampler均为0 |

前1152次新policy是原解析lambda500候选的零交互扩展；该旧候选有33个非零系数，不能与原单轮SGD checkpoint混称。额外4态才使用新的lambda40解析修复。当前模块仍独立于原147参数checkpoint，生产接入90+62=152参数布局尚待实现和验收。

ROOT从完整JSONL核对1152行的顺序、gap二进制字、合法动作、所有四组输出字和记录的相等/差值字段。另观察到5760个旧bounded logits恰为±1.5；这是原输出的饱和观察，没有执行或声称完成autograd/backward。

## 四态精确误差

实际F64概率先还原为精确二进制有理权重，再除以其实际权重总和。原q区间按十进制有理数读取，没有先转为浮点。ROOT独立枚举每态14个bounded-odds顶点，得到与原报告一致的最坏盒界：

| prompt, bin, count | normalized partition上界（近似展示） | 严格简单上界 |
|---|---:|---:|
| 0,0,0 | 2.2436151977554393e-7 | 9/40000000 |
| 0,0,1 | 1.0964557172745455e-7 | 11/100000000 |
| 10,0,0 | 1.434302880788766e-7 | 29/200000000 |
| 10,0,2 | 2.5054473332584784e-7 | 251/1000000000 |

完整精确分数在originals/calculation/verification.json、ROOT_REVIEW.json和INDEPENDENT_REVIEW.json。所验证概率类为P_Rhi，Rhi=10043/500。相对P_exp(3)可用单侧上界；没有证明实际F64归一化权重属于P_exp(3)，也没有声称相对该类的regret一定非负。固定q>=1/3、eta=7/10时，CE单侧上界为30/7乘对应partition上界。

这不是有限均匀随机数sampler的law，不是原物理生成核的误差证明。它不证明全部1152态的修复收益、root CE改进、static STOP优势、独立自然任务质量或四模态端到端训练。

## 资源与时间的准确范围

parent记录aggregate CPU 7.9549199999999995秒，其中self 0.221297、reaped child 7.733623。publication前elapsed为14.618227097205818秒；不能把它称为精确最终退出墙钟。child phase自身记录14.492099896073341秒。

parent peak RSS为23,986,176 B，reaped child为242,364,416 B；这些峰值不能相加。child verifier更早快照为242,352,128 B，作用域和采样时点不同。原120秒whole deadline、1 GiB cgroup、CPU quota100000/100000、单核affinity与nice15均有实际记录。CPU30/31秒限制作用于每进程，不是硬性的aggregate CPU30秒上限。

## 原件与恢复

originals/包含7个原文件；artifact_manifest.json覆盖除自身外的6件。states.jsonl为1,440,432 B，SHA256为5b7c38c428bd39d2d977b43b98e89c2e1c73ace2ed42aebbcf0ff29270ec6679，Git blob为0d3b3b8cdb99ecdb426af0bab9b898401fd48c08。

transport/保存原runtime文本与本次22个固定version二进制分块的完整MCP文本；读取失败也另存原文。原文本作为字符串保存，避免u64经JavaScript Number解析后再序列化而损失精度。分块逐件SHA256、连续offset、总大小、整文件SHA256及Git身份全部核对。

stage_bundle.original.json为当时957,720 B stdin的精确恢复。所有源/输入先从已有离线Git对象逐件核身份，再恢复原JSON成员顺序；最终SHA256 fd5d51eba263e4dcbf95699718f1b73f39d8cbc8479965cb909b1e7d71e703de、Git blob c83b2bb37745289e4dcf68da05fc7ad02b1c8df7与实际parent回执完全一致。没有将语义相同但字节不同的重建冒充原stdin。

ROOT_REVIEW.json覆盖全部1152行及四态精确多面体复核。独立审阅文件覆盖其明确列出的原小文件、四态概率和边界，不冒称独立重读完整JSONL。PARENT_RUN_BOUND.json是基于原回执整理的执行身份账本，不是第二次启动请求。

