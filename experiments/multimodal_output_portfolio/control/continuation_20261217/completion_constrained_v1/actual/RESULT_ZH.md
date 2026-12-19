# 完成约束四臂实验：内容门阻止零文本增益提案

## 实际结果

固定 A+B 作业 `1a28d6921e7-774e-7d8d` 正常 succeeded / exit 0，stdout 361 B、stderr 0，终态完整持久化，无 timeout/cancel。父进程准入、固定工作量、原件前后核和资源窗口通过。科学结果为 **12 个 gated 提案全部 hold；无门对照接受 4 次，但没有一次满足四模态内容门**。

| 臂 | commit / 提案 | 原严格 CE 门通过 | 四模态内容门通过 |
| --- | ---: | ---: | ---: |
| joint_gated | 0 / 4 | 4 / 4 | 0 / 4 |
| joint_ungated | 4 / 4 | 4 / 4 | 0 / 4 |
| static_gated | 0 / 4 | 4 / 4 | 0 / 4 |
| factorized_gated | 0 / 4 | 4 / 4 | 0 / 4 |

四臂16次提案的 train 固定 μ 文本质量增量都精确为0；全部候选584条规范路径结构完成。三种gated首轮其它三个模态均有严格正增量，因此文本门直接阻止首次commit。hold后，原确定性proposal重新产生相同候选，四轮完整保留，没有追加尝试或更改步长。ungated第四轮音频增量为 `-4962233 / 40130949686400000`，而原CE门仍通过，说明全局标量改善不会自动推出每个模态改善。

三个gated臂保留初始checkpoint `d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348`；ungated最终checkpoint `46e660880e94e2693b705e1b2568f649e1d64fcdef35fade6f7ddfc9eb3e8b27` 与旧未约束版本的对应权重相同。新decoder和目标定义已经改变，不将跨版本CE当同一个指标直接比较。

## 合法输出与实际内容

ROOT正常读取并逐件核对32个代表文本及16个decision；decision与完整verification对应JSON值相同。每臂packet0..7的实际文本都只有一个Unicode码点：

`U+007F, U+01F7, U+01F7, U+8DC0, U+0007, U+0060, U+0009, U+0013`。

payload长度为1、2、2、3、1、1、1、1字节，四臂逐packet原字相同。输出均非空且合法UTF8，却包含控制字符或与目标无关的字符；eval固定μ文本质量在初始/最终四臂均精确为0。该结果验证了结构完成条件，也显示结构条件不足以保证语义内容。

μ事前固定为8个有序train context×73条完整规范路径，分母584，不随STOP概率或策略count改变。原quality非负；在各原评分准确且非负的前提下，有限均值0蕴含集合中各文本分数均为0。这不是外部取得并重评分全部反事实bytes的声明；32代表文本也不能代替17,024次生成的所有原件。

## 方法论结论

A的target-free UTF8构造、公开合法菜单、完整失败概率与B的内容门已经在本固定完整实验中执行。B阻止了文本不改善而只通过标量门的提案。当前关键缺口是提案能否跨越实际合法argmax和EOS的离散边界。

模型、soft surrogate与一次梯度proposal未改，因此本实验没有把代理梯度称为实际byte目标的精确梯度。下一步分析原text head与EOS偏好，在原soft候选之后增加预先定义的logit margin或最小范数头权重编辑；实际CE与四模态严格增量交集、eval隔离、固定轮数继续保留。若线性头条件或实际F32检查不成立，继续记录拒绝。

encoder初值→前向生成过程→动态NDU控制的方向仍可研究；这次结果要求训练提案与实际输出合同共同设计。当前827,123参数实验不等同于foundation encoder训练、自然总体质量优势或共享网络全局最优证明。

## 资源和原件

原四臂各四轮，16提案、17完整checkpoint、224棵树、17,024次head emission和decode、2,016次policy、16,352次规范leaf评分、28严格区间batch、4oracle。内容摘要28次、内容门16次。

child wall 253.56783091044053秒、CPU239.72553200000002秒、process peak RSS521,347,072 B。parent发布前wall256.0950155579485秒，self＋reaped CPU242.46904899999998秒、self peak101,969,920 B。父/子RSS不能相加成并发峰值；原600秒、1GiB、单CPU未增。没有进行速度比较，不能由这些数字宣称加速。

manifest声明490路径、75,797,956 B；三主件完整接收并核原SHA：parent `6c18065c9c753fc95e56330861d5b7ff32310333`（10,242 B）；manifest `cc78e2e454c019b8eab5ccfdee802baafb94dcbe`（73,144 B）；verification `a4bd652b738bf9d422a9ab3c5211ad55246b3dc2`（137,806 B）。

ROOT标准库纯数据检查204项通过，涵盖有理差值、布尔交集、train cohort、checkpoint选择和48小原件完整身份，无候选、模型、AST或科学执行。临时store重置后，32文本依据已观察的严格UTF8码点恢复，16decision依据完整verification及冻结canonical writer恢复；每个恢复文件长度和SHA均等于原manifest，未伪造丢失的H版本/传输元数据。

此快照不声称490原件已全部在接收端保存。远端科学原件完整，两个运行的980份已保存产物正在统一打包保全。旧结果、所有hold、音频负增量和原资源记录均保留。
