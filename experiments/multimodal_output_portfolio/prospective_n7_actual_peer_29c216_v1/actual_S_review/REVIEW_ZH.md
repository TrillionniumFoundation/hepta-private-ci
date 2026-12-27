# 新七行 Joint / Direct 与旧四臂实际 S：独立公开原件审阅

## 结论

新 S 正常作业 `1a2b9143004-49c7-e91` 已成功，完整持久 stdout/stderr 为 292/0 字节。**成功执行没有转成主要比较上的收益：joint external CE = 0.7092975779241191，小于预先固定 mask15 的独立 Direct = 0.7167445333863063，差为 −0.00744695546218721。** Joint recursive NDU = 0.6600817943065472，是另列的目标；不能拿它与另一目标作有利混比。

本次只读审阅包括原完整公开 RESULT、SCORING_RETURN、PUBLIC_METRICS、正常请求/START/终态/两流、实际来源及归档准入、全部硬评分与费用、161 个原 native 回调。新公开包 43 成员、648798 字节、SHA256 `f2d2e24906558c36bbe9fc9a79928e9bb347af63c873c11514d26d337640fb6b`，已完整逐成员 SHA/CRC/EOF 及本地同字比较。没有读取新的目标、描述符或媒体正文，没有重跑生成、encoder、评分、CE、native 或优化。

新公开包的本地完整检查分为两部分：原包快照的 JSON 列 291 项，最终 stdout 292 项还包括该报告自身的 create-only 读回；保存词/metadata 审计最终版本列 6454 项。旧 S JSON 列 659 项，最终 stdout 661 项另含两份审计文件自身读回。它们都是独立读回的谓词及文件保全，不是新实验，也不合并冒称同一科学资格矩阵。各过程的完整请求、退出、stdout/stderr 均保留。

## 真实对照与参与者范围

冻结上下文为 P17 的 4 个视频、P37 的 3 个视频。每个 P17 视频权重 1/8，每个 P37 视频权重 1/6，两名参与者各占 1/2。新旧 S 的实际 context log F64 原字相同；新 S 将原字符串分子/分母明确投影为整数，没有重新选窗或改权重。七视频不等于七名独立参与者；以下只能作为这些冻结窗口的描述性结果，不能宣称 IID 泛化或总体胜率。

| 行 | Joint external CE | Direct mask15 | Joint NDU（另列） |
|---|---:|---:|---:|
| P17_01 | 0.700923985890373 | 0.7020847846833925 | 0.6522334554378888 |
| P17_02 | 0.6924987936342177 | 0.6998079270690943 | 0.6442917982401831 |
| P17_03 | 0.6874864658513071 | 0.6947976318367105 | 0.639717688895677 |
| P17_04 | 0.6621683300627743 | 0.6694789600634037 | 0.6166857225740818 |
| P37_101 | 0.6907266651858133 | 0.6980378970257689 | 0.642672092224583 |
| P37_102 | 0.8923347806840176 | 0.9117391850397509 | 0.8235640369637027 |
| P37_103 | 0.6764587109130538 | 0.6837424247362941 | 0.6296947335125884 |

这些数字逐项取自原 `SCORING_RETURN.json`，不是重新求 CE。表中 Direct 是新的独立训练 checkpoint，固定主要菜单为 mask15；每行的其余 15 个静态菜单保留为诊断，没有据测试目标选择最佳菜单。两候选共用旧 base、同一输入和费用合同，但实际计算量不同，不能称为等算力比较。

旧 S 作业 `1a2b913a18f-49c7-e7f` 的四臂是另一组固定静态比较：original mask0 为 0.7168514955134857；shared mask9 为 0.7165154725941151；旧 independent Direct mask9 为 0.7164978869717065；development-selected 与 shared 相同。其 112 载荷、353 named calls、0 native 的结果不得代替新 S 的 1120 载荷，也不得把旧 Direct mask9 与新 Direct mask15 混为同一 checkpoint。

## 七行完整输出、费用和正负叶子

每行 Joint 保存 16 个静态菜单与 8 个付费条件叶子，Direct 保存 16 个静态菜单。总计 280 bundle、1120 个载荷身份、1120 个原 modality 质量分数、280 个 joint 分数。独立有理核对使用已保存分数检验 `sum(q)/8 + min(q)/2`；这没有重新调用 codec 或读取目标。

224 个静态精确净分数、56 个付费叶子与同一 Joint routed Stop 的精确差均已核对。**P17_01 的文本 modality 0 两个符号叶子的净分数高于 routed Stop；另 54 个低于，0 个相等。** 两个正差均为

`17293822569102704089 / 522417556774977536000`。

这个差包含原终端费、current 费、dynamic-root 费与 critic 费；没有用 nominal 价格替换旧 F64 费用。因此，旧 N2 的“所有 paid 路径在收费后均被 Stop 支配”不能迁移到当前表。但发现两个好的条件叶子也不能证明一个可部署策略能看到事后符号或挑到该叶子。

费用按 `REGISTRATION.original.json / per_row_fees` 与原 `mm4_fees.py` 逐行核对。令新规范单位 `p=1/2000`，旧 emit 保留 F64 字 `3f726e978d4fdf3c` 的精确有理值，旧 refine 保留 `3f826e978d4fdf3c`；emit 不等于直接写成实数 9/2000。公共项为 `1/1024 + visible_count/2^24 + 原 extra_root F64 精确值`。静态 mask 总费为 `6p + emit + common + popcount(mask)p`；terminal 为 `emit+p`；current 为旧 refine；dynamic root 为 `11p+common`；critic 为 `p`。

Direct mask15 绕开 critic，因此不收 critic。Joint Stop 收静态 mask15 总费和 critic、不收 dynamic entry。Joint 付费叶子的 external net 为 gross 减 terminal/current/dynamic-root/critic；C0 的孩子仅先减 terminal，C0 返回后再减 current 与 dynamic-root；action CE 之后减 critic。这里分清原词与规范有理价格、路径费用与真实离线工作，不把 7×全部枚举/训练/归档耗时冒充单条在线路径费。

完整逐行原字索引及派生净值表为 `SAVED_TREE_AND_LEAF_VALUES.json`，1384861 字节，SHA256 `4bbe0c439796c07d5aee4cce959667e4af13c131a50919cf92307bbee2e31688`。它明确标记为原保存值的派生投影，不是新 scientific return。

## Native 与 typed 证据边界

新 S 确实执行 7 个独立 scalar worker session、28 LINEARIZE、0 VJP、42 个 wire 请求/返回对、161 个原始回调。逐对核对了完整请求/返回原字、序号、conditioning digest、上下文 handle、13 项返回数值原词、400 状态与 8 特征、原 child/current fee，以及对应的 capture/ACK/durable 身份。没有重新求逆、重算 tanh、exp/log 或调用 native。

原协议有意令 request digest 不含末尾 LF，return digest 含完整 LF；本审查同时保存完整传输摘要与协议摘要，不能混用。28 组 raw two-atom weight 中有 6 个词与 native 归一化返回词不同，均如实保留。原 whole-box certificate 的权重是从 raw F64 两权精确归一化得到的实数 law；它也不能被等同于已保存的 native F64 归一化词。

161 callbacks 通过 `pe7.native_original` 的 `core_snapshot` 保全。通用 phase `native_callbacks` 计数原值为 0，另有明确的 N7 native 计数 161；这并非没有执行 native。十四行的最终 `READBACK_PROOF_*` 包含 typed、native、score、restore 等附加核对，因而不等同于最初 `COMPLETE_TYPED_READBACK` 文件。targets 与 aggregate 的最终证明直接采用 typed 文件，哈希相同。

新 S 要求 28 个保存的 whole-box 局部门通过，其证明仍明确 `input_box_invariance_proved_here=false`、`IEEE_enclosure_proved_here=false`。本报告不把局部固定系数/固定 law 的正性与 contraction 声称为所有可达树状态不变域，亦不声称全 IEEE 数值证明。

本次原始科学 work 为 594.1675583920442 秒，Python CPU 480.492467413 秒，保存的最大 RSS 为 314828 KiB。16 phases，2673 named calls = target 77 + row 2562 + aggregate 34；评分 decode 1120，目标 decode 28，合计 1148。科学上限仍是工作 3600 秒 / normal 4200 秒，未借此次只读审计改预算。目标正文实际读取发生在原 S 中，本审阅为 0。

## 完整归档准入与本审查实际读取层次

原 science ZIP 为 306202091 字节 / `55a081e1ac8c7550a6c83c2ab079ef9d5eac47051ca793eab7fc5b5d9a03371e`，133 成员；control ZIP 为 1087971 字节 / `a11629206d48092e1af3c88a5a9fe27530b25b7b8db06c0bc02a3e71fe270724`，32 成员。原独立完整 admission job `1a2b91ec824-49c7-fb2` 的原 normal 和 64499 字节 `admission/RESULT.json` 均在公开包，且与原 S normal、archive receipt、source-after、input/publication 全部一致。之后 public export job `1a2b923e138-49c7-1027` 成功导出这 43 个公开成员。

**本审阅全读并完整验的是 43 成员公开包。306 MB scientific archive 和含已释放目标的 typed graphs 由上述已绑定独立 admission 全读，本审阅没有重复读取。** 未把仅保留的 16 个 proof 定位当成我亲读了各 proof 的私有正文。原本地归档及 H 身份由根独立核对，全部科学原始文件保持不变。

另有外部 80 位 Decimal saved-number RESULT，报告 28 C0 检查、最大误差约 1.997e−16、门 4e−14。它的输入摘要与本包完全一致；此处只原样保留该结果并对比输入身份，没有再次运行其 primitive，也没有在本包取得它自己的执行源码/normal/归档。它自述不是 outward interval；其归一实数 CE 与原 raw-log F64 主指标应分开，不能把它额外的菜单上界追认为本审阅新 oracle 结果。

## 审计自身失败全部保留

旧 public checker V1 误将字符串分子/分母直接传 Fraction，V2 改为明确十进制整数解析，最终通过 661 项。新 checker V1 误把 `session.phase` 完整对象当字符串；源码核对时同时纠正了 native 独立计数及最终 proof 口径。新 checker V2 又把 request 全行 SHA 当成去 LF 的协议 SHA；V3 按完整冻结 NativeClient 原码分别核验两种身份，最终通过 6454 项。

上述 3 个本地 metadata checker 失败原件、最小修正、全部 stdout/stderr/请求均保留。没有改实际结果或门限，没有重跑科学。最终报告 `NEW_S_PUBLIC_REVIEW.json` 为 630166 字节 / `06840cfb0e62982553dec0c2f95ceed28181327628805ed03c8bfcf72f6a2bf5`。

## 下一步范围

`TREE_FIELD_MAP_ZH.md` 给出 alpha、policy prior、critic prediction、actual Q、原 law、费用和全部叶子的精确读取位置。`FIXED_TREE_ORACLE_SOURCE_ONLY.md` 仅规定后续可执行的固定表诊断与缺少的原字段；本轮没有求新的 oracle、重新训练或挑选候选。其用途是分清控制选择损失与生成输出上限，不改变当前负结果，也不构成新泛化结论。
