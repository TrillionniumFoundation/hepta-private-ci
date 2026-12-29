# 公共历史预付款 exact reference：V1 + V2 执行前同行审阅

## 结论

完整源审接受 V2 的唯一参考入口。R1/R2/R3 的固定样例、预期拒绝与公共事件分组未见确定数值或时序错误；V1 的失败前缀丢失问题由 V2 最小差分闭合。这是静态审阅结论，不是实际 PASS。同行未调用任何新旧参考入口，H/Rust/模型/encoder/native/普通 ref 写入均为0。

V1冻结：cddbbda35e8405d51dcafa393a8931a7140d5e1f，11866 B，SHA256 3b3f9a78dd0077f0ff3d1c6caa1223ddcb2e96ff368da013684ff24321063aa8。
V1 source_body：10353 B / 02504b618f778744cedaa73b906d51b92fe673fa2ea0575b26662cb0e16ba110，149行。

V2冻结：b4eaf84b7353b88777428b497650660f6da4bd47，12944 B，SHA256 db37b5d2ab68bf35c14ac60527fbde4797eb433a9e8c90dca46d839d760b2a77。
V2 source_body：10817 B / dcf7bdeafb9fa00386838944724b8ecd96d845665ff93fbb534c13308cf05752，161行。

两份全文及源体均已核定 bytes/SHA256。冻结记录的 syntax_checked=true 属作者既有记录，本同行没有把它冒称自己的语法工具执行；没有执行源函数。引用的 proof blob 164487… 未在此次短审中重新全文读取，以下结论据完整 reference 源及显式数学推导。

## F1：失败记录缺口及最小修复

V1 在入口开始把 consumed 置 true，正确拒绝重入；但 cases/rejections 直到第94行才建立，整个数值工作体没有外层 catch，counters 仅在成功 return 中可见。非预定 ASSERT、分数/node cap 或内部错误会只抛出 Error，丢已完成样例和累计费用计数。七个 expectRejected 的局部 catch 不能覆盖这个问题。

V2 把 cases/rejections、complete/first_error/current_case 放到 try 外；try 包住首个 evaluate 及所有后续数值工作；成功明确 complete=true；catch 仅取原错误 name/message，返回原 cases/rejections/counters。每个拒绝 observation 先保存再做断言，错误预期本身失败也保留真实 observation。catch 不调用 q/phi/pow/evaluate，不重算、不重试。标签记录当前未完成工作；profiles 组未完成时不声称其部分结果是已完成case。这一范围已在 freeze.failure_scope 明示。

逐行LCS差分显示仅上述记录、标签与schema改变；数学函数、输入、断言表达式、费用、clock 与 caps 全部保持。V1原冻结及entry0保留，不能以后继覆盖。

## R1：共同下一时点、先混合后flow

visit 在同一公共prefix的原 membership 上递归。同组所有成员下一事件必须有相同 tick/ordinal；phase/label/fee 可在这个共同瞬间分组，然后按原正整数 membership 数混合child值，再沿父到共同瞬间施加 Phi。因此未公开的不同完成时间不能直接被当成已知条件分支。一个成员终止而另一个仍有事件由 AMBIGUOUS_TERMINAL 拒绝。

此有限格式要求显式记录共同可见检查时点及必要的 StillPending。它不是一般连续完成时间的自动适配器；不同已公开历史后续可有不同检查时点，源码没有强加全局同步。

Phi_E(v)=4Ev/[4-(E-1)v]。E=2时：
- late首个公开tick后的两个续值为 Phi_2(-1)=-8/5、Phi_8(-3)=-96/25；均值为-68/25，再Phi_2得到-68/21。
- early在tick0用明确公开的mark披露分支，值为[Phi_4(-1)+Phi_16(-3)]/2=[-16/7-192/49]/2=-152/49。
- early-late=20/147；错误均时长/均终值 Phi_8(-2)=-32/9，与两者不同。

四个clock为1、17/16、3/2、2。E=1时Phi恒等，early=late；E>1时严格凸且两个条件续值不同，所以early>late。插入无信息的确定等待依半群性保持值。

源、freeze与返回scope都明确这些是声明的有理clock，不是canonical P0的精确指数，不是量化clock的物理标定，不是native Q32/Q48输出。

## R2：私有样例不拆公共key

分组key仅为[tick,ordinal,phase,label,fee]，排除sample_id、evidence、private gross。hidden两行共享ack，在一个叶中先混合：
Phi_2((-1-3)/2)=-8/3。
交换原输入顺序不改变结果。错误逐私有行flow的均值为(-8/5-24/7)/2=-88/35，虚高16/105。

动作A/B的公共均值均-2，按私有样例各选最有利动作才得-1；这两个量是小例子的均值层值，不是另一次根flow实测。early标签含sample_id属于例子主动披露的定义，不能用于仍隐藏ID的场景。

original_sample_count保持原源长度，membership_references只记录多层引用。seen/mass检查保持每父组的原索引分割，没有分age重新fit或制造独立样本。

## R3：零tick原序、费用一次

事件按(tick,ordinal)严格递增，跨tick ordinal重置0；root的(0,0)为约定起点，同tick首事件从ordinal1开始。零tick例保留payment→service→ack的三个公共节点，duration均0，所以flow恒等。fee=1只在prepare累加一次，gross=-2给net=-3；不会在公开fee节点再扣一次。虚加一tick变成-24/7，重复扣费变成-4。

c0与累计fee受[0,4]界，净终值受[-4,0]界；ack唯一且最后。本prepare是固定数学参考的有限校验器，不能据它声明生产owner支付权限、真实receipt或完整service phase状态机已经实现。

## 七个明确拒绝与有限资源

逐条错误顺序正确：
INCOMPLETE_ROW、重复ID的SAMPLE_ID、重复evidence的EVIDENCE、缺共同pending时点的NEXT_PUBLIC_INSTANT_MISMATCH、同ordinal回退的EVENT_ORDER、第二次payment的REPEATED_PREPAYMENT、空源的ROW_DOMAIN。

rows≤64、events/row≤32、递归深度≤32、nodes总数≤4096、checks≤256、q构造≤30000。membership虽无单独帽，但最多64×4096=262144；prefix长度也受32约束。q约分输出≤1024 bits，后续固定算术只组合有限个已受界分数，中间整数仍有有限上界。fraction_operations是结构计数，不是CPU时间或完整GCD步骤账，源码没有性能承诺。

从固定控制流静态推计，成功时应有29次check、108次visit（含一个预定拒绝开始的root）和124次membership引用。这些是执行前预测，非actual，不可代替唯一入口的原回执。

## 执行与证据边界

可按V2原冻结由Root进行唯一入口；失败保原前缀，不能改样例、参数或帽后冒称原入口成功。完成后实际结果应单独封存，保留本同行的entry0身份。本审阅不授予自然law、source admission、模型运行、部署或真实收益资格。
