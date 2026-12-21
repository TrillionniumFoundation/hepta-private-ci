# R3新证据与数学限定

THEORY c5870540a4a5c5c1c42f24c1f0a8646bd0771590和FEEDBACK b932d4aad1df86a298e56cbce7fa8b43f451615d冻结时仅有producer结果。“cold尚待”保留当时语义，不覆盖原件。

ROOT随后报告cold normal0：job1a2996c6388-d253-46e7，24档案/3assessment/3endpoint/3cell/decision全字相同。RESULT40ab626c9cb7bbe5cbf14473794a3277313e74b1；manifestf137cb694718f2d707256ac55bbd19b743ce502a；exit ef84512327d989831e8c595f962644942dc531bc。

ROOT独立288质量与216节点/3456整数行重算：source a1042faa371a71522131c88d255791d186084e6c，RESULT8867ec12c318bbce8872781fcd02a74e47091897。作者未重跑。ROOT概况：full93/96，仅context2/video三law失败；half90且legacy32全过；quarter79。固定H/S仍选quarter，full保持被拒绝。

后继可用full作冻结proposal origin ONLY，不能称已采用或可行参考。接受比较仍用ROOT正式retained quarter、原96κ和原θ0球。正式partial receipt由ROOT完成；本稿没有生成新参数。


## 后续独立审阅的两项精确限定

1. fine64 的每节点概率分母可取 2^64；它不是整棵两层树每叶的共同分母。含两个机会因子 1/2 的最深叶可统一写在 2^130 的格上。本文的逐节点 TV 界及两层相加界没有因此改值。
2. 用 atanh 表示理想 preactivation 走廊时，必须先交 [-1,1] 的 raw 域，保留 RN-even 的开闭端点。raw=±1 对应单侧无穷端点，不能调用 math.atanh(±1)。空的缩紧走廊应直接保留无见证失败。理想走廊仍不等于实际 F32 linear/tanh 的字节保证。

## R3 原报告中的模态索引

ROOT 独立结果 8867ec12 的原字段给 half 失败行是 modality=2（audio）的 contexts 0、7，以及 modality=3（video）的 context 2，均为 continuous/fine 两律；legacy 32/32。早前消息中的 image 称呼不沿用。full 的三条失败均为 context2/modality3。此处仅读原 JSON，没有重算原诊断。

## 16×17 零空间的范围

冻结 adapter 后，8 个 context 的首次 video 的 ±innovation private 输入各16维，加 bias 后形成 X∈Q^(16×17)。这些是实际保存 F32 词的精确有理值。rank(X)≤16，所以存在 z≠0 使 Xz=0。在纯实数 affine 层，任何同一输出 row 的修正 ηz 保持这16个 preactivation；不需要假设满秩。

该命题不保证目标改善：最后 video 的输入 Y 可能也满足 Yz=0；全96原κ/其它context共同限制还可能排除有益方向。它也不保证机器不变：z 转 F64、参数写回 F32、linear 的有限精度加法都会破坏 Xz=0 的精确实现。必须同时保存 exact z、represented z64 的 residual、实际 first head/feedback 字节，后者才能给前稿的实际路由不变归纳。nullspace 的维数不能代替这些门。

下一独立提议将固定 full93 为 proposal origin，最多一次方向组成/一个LP/原三λ，不改变已冻结R3。当前尚无新可执行产物或新候选通过声明。

## 审阅范围

P 的意见仅为逐坐标二次端点下界、audio dyadic 求和与配对一步收益的窄纸面核。T 正在全文审两份原理论及实际 codec/model/tree/assessment/CPython 对照。任何作者全文读取/peer意见都不是神经算子或新候选执行。CPython source 是 v3.12.3 的 Python/bltinmodule.c，Git 84fbc33a48ca61043f111f62946dea956b22c616；作者读2492–2640，T报告读至2677。
