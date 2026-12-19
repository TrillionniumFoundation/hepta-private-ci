# Margin 490 原件：完整收件与保存字段分层分析
本报告只分析已经保存的字节、身份和有理 quality 字段；没有重新运行模型、decoder、质量函数或区间核。
输入ZIP为12110766 B，SHA256 adffd3ed75b4535d6e28ec2fd2cdd2fa0f1508fd25d2d04295b571d73007280e，ROOT原字Git0e57f1977e51e75a978d7e6193076e76dbda32ad。
实际调用已审03f1886181b77319ac4e5ee7b51a69d43a365c88数据分层器；它先核源SHA和完整ZIP SHA，再在新的actual_490_v1目录输出。进程exit0，纯数据用时约3.234秒，332447项检查全部通过。
完整268成员CRC、265对象、8 XOR重建及490路径的size/fullSHA闭合；原路径总76191937 B。INDEX为283046 B/SHA8386c23c05aeddfd54becfa5732809ac5a2e105842dd4bd09c619ad1688f9859。
这验证归档中各路径指定内容，不声称原远端目录全集原子快照、目录无extra、持续immutable lease或新科学执行。
完整结果f09a957f5b5041577279d6e2488d96c070ecc4e7，140422 B/SHA8a23ba55a82b59d750d9ec15f9df53adcd245da4094cbb971d8f113bd8ade4e0。
完整检查原JSON为20109609 B/SHAf4baec36a9b701f0a9526ea24163d323093cdfb83ec4323697b3537ec1682197；以可逆gzip/base64保存，未删检查。
压缩原件8ce295dd1a09c3abe71ea0ed9586154cff5fd902，159341 B；编码说明2f6af0c085e73c637dd39ab57ed621a6d140b850。解码/解压本地逐字等于完整JSON。

## 1. Eval分层：重复caption与其余七个context
以下数值均为每context完整73条路径、固定均匀μ上的已存text quality均值，不是policy加权CE，也不是新的自然总体估计。
四臂对同一eval context的text均值逐个相同；初始全部为0，故下表也就是各自增量。

| Eval context | 最终text质量精确值 | 小数 | 原caption重复层 |
|---|---:|---:|---|
| P03_26 | 4039/20878 | 0.193457227704 | 否 |
| P26_30 | 503/1241 | 0.405318291700 | 否 |
| P28_23 | 1723/10950 | 0.157351598174 | 否 |
| P32_07 | 191/1387 | 0.137707281903 | 否 |
| P02_13 | 1111/6132 | 0.181180691455 | 否 |
| P11_21 | 14107/76650 | 0.184044357469 | 否 |
| P04_26 | 11111/29200 | 0.380513698630 | 否 |
| P07_18 | 98523/332150 | 0.296622008129 | 与train P14_03完整caption重复 |

排除P07_18后，七context精确均值为1857511427/7930466544≈0.234224735291；八context原均值为54839038931/226584758400≈0.242024394395。
这次可以据逐context保存字段说其余七项text均值各自都正增；不能说每一条canonical path都正增，也不能把编辑距离分数等同自然语言语义完成。
去掉一个完整重复caption只消除了这一个已知分层混合；不证明其余七条与训练统计独立、无部分词语重合或无预训练污染。
各臂“其余七个context”的三个numeric平均增量如下；精确分数和全部逐context数值保存在结果JSON。

| Arm | Image平均增量 | Audio平均增量 | Video平均增量 |
|---|---:|---:|---:|
| joint_gated | 5.80255492832e-8 | 1.98898543168e-10 | 3.01491858719e-8 |
| joint_ungated | 4.42328478083e-7 | 1.24080617765e-9 | 2.13980846502e-7 |
| static_gated | 5.80255492832e-8 | 1.98954075655e-10 | 3.01491858719e-8 |
| factorized_gated | 1.51701102592e-7 | 8.22556875164e-11 | 3.75554521656e-8 |

平均为正不意味着每context四模态均改善。例如joint/static的P03_26 image、video均下降，P04_26 image、video均下降，重复层P07_18 audio下降。
factorized在P03_26/P28_23/P02_13及重复层P07_18的audio下降；它在七context层audio平均为正，不能拿这个分层替换原八context结果。
这些小数只方便阅读；比较与汇总均来自保存的精确有理字段，未重评分。

## 2. Train round01 actual → round02 actual：精确退化路径
这里比较第一轮已接受checkpoint与第二轮实际proposal；第二轮joint/static/factorized后来均HOLD，不能把其proposal当最终保留模型。
joint_gated和static_gated各有152个可定位text emission slots；其中150个SHA/size相同，恰2个changed且quality下降，无quality上升或改字但同质量。
两臂的两个变化都在train P16_02（walk into the kitchen），均是最后一次text为innovation+1的二次refinement。

| Canonical index | 保存的path | 原text quality | 新text quality | 对全584路径μ的贡献 |
|---:|---|---:|---:|---:|
| 39 | [2,-1,0,+1]：audio−1 → text+1 | 5/21 | 4/21 | −1/12264 |
| 48 | [2,+1,0,+1]：audio+1 → text+1 | 5/21 | 4/21 | −1/12264 |

两条的old/new policy count都为9，都是原1024总count中的正概率叶。每条text长度仍为14 B，结构完整保持true。
这两次text身份由a70e8708fe5aba042837470dfaef79f6d68aadd3084243a7316a916687aaecb5变为ca9c483e4638598564b787740b54df6d8f9259444416950df58f3db9cbe8623f。
P16_02自身均值从197/292降到4129/6132，差−2/1533；再除8正好给全train平均−1/6132，其余七个train context的text均值不变。
路径39/48的payload_id分别42/51；首次audio payload_id分别40/49。完整old/new音频SHA、feedback F64 hex、后继公开state F32 hex、text-head SHA均在结果JSON逐条保留。
两臂在对应路径上都观察到首次audio bytes/feedback变化、后继公开state变化以及text-head SHA变化。它们是记录中的共变关系，不是干预式因果分解。
尤其static的advance在源码中忽略feedback；所以“记录的audio feedback改变”不能被直接命名为static文本退化的原因。proposal同时改变shared状态参数与text head，需要新的受控干预才能分离它们。
字段emission_public_state_f32_hex只保存传给emit/head的公开base h；非零innovation内部还执行tanh(h+σd)。本报告没有将其冒称实际private feature，更没有从head SHA还原竞争logits。
归档未保存这些counterfactual text的全部原payload；因此只能报告14 B内容身份和保存的quality，不能凭SHA编造哪一个字符发生改变。
同理，归档没有全部visited logits原字，不能据本数据指出是哪一个合法竞争者或EOS margin跨界。

## 3. Factorized零增究竟表示什么
factorized_gated的round01→round02，全部152个text emission slots的SHA/size逐项相同；所有584个路径的text quality相同，整体差精确0。
因此这次零增不是正负文本质量抵消，也不是改字后恰好保持同一平均质量；在保存的内容身份层面，所有可定位text输出槽均未改变。
这里“相同”限于完整SHA/size承诺；归档没有每个counterfactual payload独立正文，不声称逐byte重新比较了全部152个payload。
这一现象与原B的严格text增益要求直接冲突，即使原CE门和另外三个质量增量通过，仍须HOLD。

## 4. 对后继方案的约束
新三根视图设计已在本次分层执行前独立冻结为de176f0dc96cfa9efd558ab1dcaec83084b78124，model草稿51e8c4b80df465cacc44ff2edecbdcd6e32762f7。
其train-only 24视图、γ=1/256、R8、generation margin1/128、generation radius8191/1024、64 sweeps、4CPU秒/8wall秒局部协作上限均已固定；完整worker/parent资源闭包仍待审。
本次eval分层不会用于调整这些选择。源码尚未科学执行，有限失败仅报告未通过，不证不可行。
观测到的退化位于second-refinement text，三根视图并不直接覆盖这两条后继state；它的已证作用仍是全train text μ至少57/73的条件下界，不能冒称已修复这两个具体logit边界。
原完整CE∧四质量门、四臂四轮、old实验/B原件、600秒/1GiB/96MiB全部保留。数据分析不为新候选增加执行授权或成功结论。
