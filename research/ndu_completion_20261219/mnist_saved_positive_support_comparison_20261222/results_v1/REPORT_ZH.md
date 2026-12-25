# MNIST 已保存 post-T 概率：新正支持 profile 的实际比较

## 实际完成范围

固定源码发布dc43bd99599cd902a769f197f941b9c12c97c7a6；原H1a2a2cb5b00-d253-12d2c实际succeeded/exit0，无timeout/cancel，complete/durable/terminal-confirmed均真，stdout2192B、stderr0B双EOF。
比较原seed7103的三个已失败批起点4320、7680、9280，每批32个输入、baseline c=0与edited c=-10两臂，每臂100个post-T(i,j)节点：共19,200局部核。它们是既有结果的事后固定子集，不是新的抽样、调c或训练。

实际19,200次编译全部返回，0拒绝；12具名检查逐行全部true，共230,400项。六个批×臂组各3,200行，没有筛掉负面或不利位置。完整精确局部TV及各组首个最大位置保留原RESULT和归档全部记录；本次没有运行旧compiler，不能声称TV优于旧q。
原20坏节点分布7/10/3，来自3个输入2004327、2007695、2009294。新q+在这20行的保存counts均为(Q−1,0,1)，Q=2^52。原96输入整批q缺失不改写成“96输入各自失败”，也不因新局部核通过而回填旧q或改旧评分。

## 目标与支持边界

新P*先把保存binary64 p各项解释为精确有理数，再精确归一；q+由每个正槽预留一格和剩余midpoint分配得到。它是独立的新profile，不是旧浮点P或旧q52的字面同一。
保存检查覆盖P*、整数总格数、原零支持、精确dyadic mass/CDF、正宽度、支配/TV界与工作数量。固定三分类接口中的T槽非法为0。K=Q边界在此前组件资格中检查，本次Q=2^52的三槽数据不重新覆盖该边界。
这不是30,000个输入×政策的全量评价，不是320叶完整路径law、CE收益、随机生成或端到端加速验证。原checkpoint、c、任务质量、MASK、旧评分及全部失败保留。

## 原实际费用

| 原运行窗口 | wall秒 | CPU秒 |
|---|---:|---:|
| main起点至RESULT/MANIFEST完成 | 2.663307921 | 2.607859913 |
| 其中compile_only，19,200次 | 0.205399016 | 0.206714395 |
| 独立Fraction归一参照 | 0.187950503 | 0.189112748 |
| 比较检查 | 0.764786442 | 0.765968571 |
| 逐行序列化/写入 | 0.816219748 | 0.816253652 |

整体包含各阶段，不把这些行相加到整体。整体窗口不含最后stdout写入、解释器启动/退出与H调度；原stdout完整保留所有分项。RESULT里的较早cost_before_result_seal为另一截点，保持原值而不覆盖。
原运行峰值RSS为53,796KiB；3次NPZ容器解码、21成员解码、1,162,368解码数组字节；输出39数组、3,360,768数组payload字节。首末各读取1,944,115输入字节。三类compiler逻辑操作各57,600，不是全部CPU指令或模型MAC。
原model forward、旧compiler、select_cell、叶评分、RNG和optimizer均0；这不等于零服务成本。此次封存的读取、JSON审读、哈希与压缩是另一次字节后处理，没有再调用这些科学函数或解码NPZ。

## 独立保存记录审读及归档

原9文件完整bytes/SHA核验，SOURCE_FREEZE及6源、12原输入当前字节与原首末记录相同；本次只哈希NPZ字节。流式读取所有19,200条gzip JSON，核固定顺序/坐标、12检查全集、全量20坏节点和原完整对照记录一致；未重算Fraction TV或调用compiler。
COMPLETE_RESULTS.tar.xz按固定名字顺序、USTAR、uid/gid/mtime=0、mode0644、XZ CRC64 preset6生成；全部9成员逐一解压流式散列，与原bytes/SHA256/GitblobSHA1完全一致。压缩无损，原84,872B坏点JSON只在完整归档保留，没有再全文复制。
所选RESULT、INPUT_IDENTITIES、START、原MANIFEST与原双流逐字复制。ACTUAL_EXIT_RECEIPT是实际原H观察的明确派生投影，不伪称工具原回包；完整工具回包留private metadata目录。
PUBLIC_MANIFEST列各交付文件bytes/SHA256/GitblobSHA1；ORIGINAL_MEMBER_IDENTITIES列全部9原件。所有完整文件留ROG，原run_v1不修改。

## 后继完整路径评价的必要条件

须先固定同一已保存有限树的每个共享prefix核，分别构造精确P*与q+，验证S/T/TI/I/IT的10/100/100/10/100叶及共同Q^4分母总质量。不能把不一致的重复prefix叶值静默归一。
逐节点q+≥alpha·P*只推得同一树的路径支配/TV；使用续actor正槽K≤2时最长路径K和25，通用不使用非法槽信息时是26，不能沿用旧11/Q。完整叶净回报必须相同后才能使用TV/有界CE界。
按原逐输入CE再平均，不能改为跨输入混合指数矩；每叶先算原净回报再取law期望。新q+全路径若失败需保留整批缺失与独立P*结果，不重写旧q接受/失败或重新选c。新增编译/评分成本另列；此处未执行该后继评价。
