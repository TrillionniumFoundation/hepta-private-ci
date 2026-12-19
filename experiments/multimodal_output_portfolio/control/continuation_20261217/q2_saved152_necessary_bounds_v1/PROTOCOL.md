# Q2 保存 152 个特征的 R8 必要界：固定数据诊断合同

状态：源码静态准备，未运行任何候选/模型/优化器/AST/H/ref；实际界、观察列零词计数和逐字段结果均未预填。
源 5db706b5955e7fc3baf5a828eb421877dbd7bc14，470 行 / 29,364 B / SHA256 9c7ff2c108c1ad4b6b1d1f79aa7b0aab4f828025e46e721fabc1d541f63a699e。

## 输入、变量与三个独立结论域

1. 固定 Q2 原目录 /home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-fixed-feedback-head-20261218-v1/run_01；外 manifest Git0d3bf1350b5b8287ff17d3aa81ecc66abc1474be，20,281 B，SHA256 c393b7879d53cf2049f22dff49cd335be48acd329ec227b6e1fde881efc0da14。
2. 本程序只读39个固定原件共8,041,094 B：seed/candidate完整 checkpoint及layout，152 private词和view_map，8个seed及8个candidate train树，原proposal/距离/decision/parent/invariance，以及Q2 M/codec/SOURCE_MANIFEST/RUN。后四件只读字节与SHA，不import或执行。
3. 半径中心始终为拒绝seed95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2；accepted ef11b38c…不变。当前candidate60851288…的实际范数只作单点事实，不能据其超8断言没有别的R8候选。
4. exact-affine模型用保存的16个private F32词加bias=1；所有词解释为精确dyadic，epsilon=2^-149。S为seed前25个head0槽，每槽257行、每行17个参数，|S|<=4；z前16分量|z|<=1。只讨论这个固定反馈/固定域，不重算tanh、h、actor、codec或梯度。
5. 保留三个预定域，绝不根据算得的界选阈值：exact-affine单条margin1/256；exact-affine生成目标1/128；actual F32门gamma=1/256在另行证明全候选域每logit误差E<=1/8192后所必需的exact-affine单条margin15/4096。
6. 第三个域只是条件命题；当前backend/RNE/归约/DAZ/FTZ符合性未知。无论程序算出什么，actual_F32_infeasibility/actual_F32_excluded始终null。前两个域的无解也不能直接提升成真实F32 decoder或任意共享网络无解。
7. 同一槽各目标来自已冻结8个train context，view_map校目标SHA/长度/ID、节点/sigma/payload/private SHA和原seed public词；sigma0另逐字核private=public。非零sigma的tanh不重做，其来源依赖原Q2原件与绑定源码。
8. 所有目标为已冻结ASCII且最长24字节，故前25槽的合法前缀均neutral。合法集精确为bytes0..127及194..244，位置0无EOS，其余加256。源中这一数据子集对应已审codec1e6ede的utf8_allowed；它不是替代生产decoder。

## 必要界与更强的固定组合

9. 写x=B-S。单约束为A x>=b，其中A=(e_a-e_r)⊗z、b=m-(S_a-S_r)z。若b>0，||x||²>=b²/(2||z||²)。
10. 同槽两个不同目标a,b且互为合法竞争者，d=z_i-z_k。两约束相加给A=(e_a-e_b)⊗d、b=2m-(S_a-S_b)d，因此||x||²>=b_+²/(2||d||²)。d=0且b>0给exact-affine矛盾；bias分量在d中为0。盒还要求2m<=8||d||1。
11. 对每个域/槽固定遍历全部互反pairs，仅对rhs>0者取非负乘子1；分别形成“全部正rhs pairs”及按无序target标签对的组合。它们是同时必要不等式的有限相加，没有求解、线搜索、调参或最优乘子声明。重复使用原约束等于增加其非负乘子，仍有效。
12. 写组合A=epsilon Y、b=epsilon² C，M=||Y||²。先验位移盒l=-4-S、u=4-S非空且含0。若M=0,C>0或C大于精确盒support，则该exact-affine域不可行。
13. M>0,C>0时固定alpha=C/M>=0。Lagrange下界给||x||²>=2alpha b+||clip(alpha A,l,u)||²-2alpha A·clip(alpha A,l,u)。
14. 将盒端点也写成epsilon整数，令X=clip(CY,Ml_int,Mu_int)，上式严格等于epsilon²*(C²M+sum(X-CY)²)/M²。它至少为无盒Cauchy界；此alpha是显式一次构造，不求最优dual。源码以整数计算并保存Y/C/M、规则/terms哈希及所选单pair的显式视图/token。
15. 槽内取：最大单约束Cauchy所选项的夹盒界、最大pair Cauchy所选项的夹盒界、上述固定组合的夹盒界，另保最早pair盒矛盾。不是全部dual枚举，未找到排除不能证明可行。
16. 不同槽参数不相交，故25个所选必要平方范数界可以相加；槽内重叠pairs没有直接相加平方界。为限制有理分母增长，各槽最终界向下截为Q64再求和，所得仍为严格下界，距这25个所选界的精确和小于25/2^64。
17. 仅总下界严格大于64（或已有盒矛盾）才报告该指定affine域排除R8。等于/小于64统一是未排除、不是可行性结论。不存在把有限求解失败、rank17或本次candidate范数约156当无解证明的分支。

## 额外保存数据核与语义边界

18. 全827,123个seed/candidate词按精确F32整数检查box及距离；候选只允许前25个head0槽变化，并逐整数核原distances记录。这是重算保存数，不是训练、forward或候选接受。
19. 另逐原词读取flow1_w的32×16观察列（输入21..36），分别报告seed/candidate数值零、原字+0、非零数、最大绝对整数及SHA。头输出相同不用于推导h相同。
20. 两组8棵原树逐节点比较完整字段，分列h F32词、p F32词、public_history_sha与leaf counts，并与已保存seed_invariance交叉核。不会codec重评分456个非文本输出，也不从该JSON替代其原字验收。
21. 若观察列全零，只能据矩阵确认该保存权重的精确线性层忽略这一输入块；实际h/p以保存字段对照为准。它不证明所有训练历史的权重始终零，亦非joint-vs-static不同训练checkpoint的因果或全局最优结论。
22. 条件F32域还要求实际head线性核使用的private词与这里的保存词相同；重复tanh代码或deterministic设置不能代替这一事实与全候选误差界。当前所有这些后端义务未认证。
23. 全部选择只描述固定train保存数据；无eval树输入、无新参数提议、无门阈值更改。旧CE∧B决定和accepted checkpoint不变。

## 资源、出版与独立核范围

24. 新正常数据作业拟desktop /usr/bin/python3.12 -I -S -B -u，CPython3.12.3，120秒/256MiB/CPU100/nice15；不是延长原科学作业。
25. 同一进程从模块计时起以105wall/100CPU协作检查；110秒alarm覆盖计算及出版，降低继承CPU到最多100/101、AS256MiB、单文件4MiB、core0。不提高任何已更低限额；无抢占单次整数/IO调用保证。
26. 准确完整单约束418,171，所有无序视图pair访问145,939（包括同目标跳过），共564,110事件，小于1,000,000访问门。每事件的固定维度17与三个域不另称单CPU指令；CPU/墙钟另受限。
27. 留存整数与约分分子/分母门4096bit。由输入box和每槽至多11,476 pairs，可界|Y|<2^164、C<2^321、M<2^336、夹盒分子<2^979；跨比较临时乘积约1651bit亦在4096内。一般受检操作前的Python临时值不声称硬bit内存隔离。
28. 槽内只记录最强所选界及首盒矛盾，不出版数十万重复pair；每个组合保存准确Y/C/M、非负选择规则、项数与索引流SHA。验证者可从同39输入按固定规则逐项重建，无需模型/优化器。
29. 输入逐组件O_NOFOLLOW，普通单链接文件、精确size/SHA、前后fstat与命名stat同；结束再次完整读39件和自身，并核绝对TASK目录inode。是顺序观察，不是原子snapshot/租约。总两遍固定输入16,082,188B，自身两读另计；不宣称已独立读全148或拥有owner权限。
30. 新源 /home/qian-qi/HeptaRuntimeTasks/ndu-q2-fixed152-r8-bounds-20261218-v1.py；新输出同stem目录以mkdir exclusive。只四件：bounds.jsonl≤4MiB（单行≤256KiB、失败尾留16KiB），input_observations≤64KiB，summary≤256KiB，manifest≤64KiB；总cap4,587,520B<5MiB。
31. 完整结果须normal exit0、summary.complete=true、manifest与全部输出完整SHA/readback。超域/超时/位长/不符输入返回unknown和实际prefix；I/O、alarm、CPU硬杀可能无最终manifest。不能把缺少排除误写成可行或把partial当完整计算。
32. source/contract/process/四字段CREATE均只准备Git原件；ROOT全文审与独立peer后才正常运行。当前具体下界、实际零词/字段差、耗用、完成及新输出身份全部null。

## 引用与已知事实

33. 配对/槽界沿5706ecbb81a5efed9fa5b144214befdde1b51cdc；条件浮点界沿1a2181a74baf747a098c07471e5abf185e119e66（其实际backend未核）。本合同第13–14段是新增显式夹盒dual构造，已由runtime作不执行的符号互核，正式源码peer仍待。
34. Q2 M5619316db09fa2d7ae4e907d5b47ad8d66a55568与W95345bc8eb7165ce2e390977aa8d938e9b7da862、原T a7a224d1490d709f61f760cd1213bbcb05403793和codec1e6ede5207f0a41ab642e5d551460e025e1b5f97只用于源级核对。Q2执行成功、科学HOLD来自固定parent/decision；不据它预填诊断。
