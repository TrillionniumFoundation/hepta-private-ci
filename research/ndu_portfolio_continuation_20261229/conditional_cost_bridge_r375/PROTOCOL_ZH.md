# 固定条件费用接口资格协议（SOURCE_ONLY）

## 冻结范围

本包是新接口资格，未导入/未执行，未做AST或数值预试。继承旧J4–J12的211项实际和R373 coupling的230项实际，不重放两者。原5个运行依赖逐字复用；新代码为conditional_cost/cost_cases/qualify_cost与单入口。最终执行只能由Root审批后单次派发，失败保留，不改菜单求通过。

所有fixtures是人工有限有理数，不是采到的新数据、不是真实校准。新接口的physical_cost_completeness_verified恒false；已有真实生成、NDU训练或费用优势不由这些fixtures证明。

## 完整菜单与计数

按代码固定顺序：
1. J_POSITIVE_COV：相同质量/成本边际，正cov使净值恒定。
2. J_NEGATIVE_COV：负cov使净方差4。
3. J_CONSTANT_COST：常数费用的cash-invariance。
4. M_UNKNOWN_COUPLING：只有边际，费用用-C共同分位；与第2项净law相等但来源状态不同。
5. M_SIXTEEN_SEGMENTS：原质量13段+成本3个新断点，完整16段与每段质量/费用/净值原件。
6. UNIDENTIFIED_COST：仅dense_forward_MAC的partial-meter声明；backward/nonlinear/scan/host_overhead明确未测，真实成本目标null。
7–16. 固定10负例：缺随机费用、unit错、row context错、伪joint来源、负暴露、重复risk外扣费、负beta、边际质量非1、joint费用投影不符、row source错。

每个正例15检查，共75；4跨例/16段检查→79；UNIDENTIFIED 1→80；10负例各3→110；4全菜单门→114。
全部通过时：16cases、114checks；compile15attempt/5complete，net projection5，score5attempt/5complete，原comonotone2，cost overlay18段，Interval.sqrt5（内部固定两次isqrt/次，共10）。
原moment_build=0；旧211/230菜单=0；model/native/backward/H inverse/optimizer/sampling/adoption均0。
guard失败须在score及sqrt前，原输入canonical bytes不变。未获完结时只报告实际前缀，不将计划数写成实际数。

## 数学核验方法

手推期望在HAND_EXPECTED_ZH.md和cost_cases.py独立声明。资格核对所有8个精确scalar moments；同时核直接净方差与cov展开。P160 sqrt结果只用返回端点的有理平方夹住手推radicand，不再调用第二个sqrt oracle。score、net-Y/fee/quality/law-tangent partial用该已包围根的正倒数有理端点独立检查。tape/输入身份完整核对。它不是一般输入全域计算正确性的穷举证明。

## 原核与资源

同一个原Work贯穿所有正、负例和核验：2,000,000 operation calls、4096 retained integer bits、45秒共同单调期限；不为每例重置。原Q预检查大整数乘积；原P160部分检查发生在整数操作之后，不宣称所有瞬时整数分配有预界。超帽就是未完成，不能预跑后调帽。

入口只降低继承限制：CPU soft/hard不高于50/55秒、AS≤256MiB、FSIZE≤4MiB、NOFILE≤64；从已有affinity取1CPU，nice≥15。不提高任何已有hard/soft限制；不创建child，不声称cgroup或aggregate memory已证明。Python版本/实际限制写START及RESULT。

未来外层normal owner须另给65秒wait及自有进程生命周期处理、完整双流/退出证据；建议normal Colab CPU120规格沿用已审公开入口模式，实际provider/profile由Root正常plan确认。本包没有任何H请求，也未假称normal plan就绪。

## 文件与失败保留

入口参数：python -I -S -B QUALIFY_COST_BRIDGE.py --output /absolute/new-owned-output
源目录与output必须分离；output create-only，父目录需由Root创建并拥有。SOURCE_FREEZE.json由外层完整pin；入口依其9项固定顺序核全文后才import。每源≤65536B，总源≤131072B；freeze≤8192B。source首末pin和9字段metadata都保留。

此处明确依赖exclusive owned immutable stage；leaf O_NOFOLLOW及首末identity不是完整对抗恶意祖先目录并发换链证明。不要将其文案升级成该保证。

固定文件帽：START16KiB、TRACE2MiB、RESULT1MiB、FINAL64KiB、异常时STDOUT_FAILURE8KiB。总文件帽3,235,840B；不能借final reserve扩TRACE。TRACE逐行写入/fsync、保存成功字节及完成行数；RESULT包含完整全部case输入、assessment、checks或失败前缀，不能只存PASS。每文件create-only并保短写进度；JSON文件同fd整字读回，close独立错误保留。

首个真实异常对象保留；cleanup错误独立追加；str(exception)失败仅放formatting_error_type。源首末检查和trace关闭分别继续，不覆盖primary。FINAL是在其自身write/close及stdout完成之前的快照，phase已明确。最终stream绑定FINAL pin并要求outer exit0/full capture；FINAL早期科学通过不是完整执行接受。stdout写失败另存STDOUT_FAILURE；其保存也失败时仍exit1/缺外层完整成功，不能据缺失败文件判成功。

未来打包若含全部输出、runtime9源+freeze、≤8KiB stdout及≤256KiB stderr、≤32KiB索引/owner，未压缩正常帽合计低于4MiB（仍须按实际ZIP framing写前核帽）；不得用预计压缩比例。Root外层应把最终owner receipt列为独立真实artifact。本SOURCE_ONLY没有创建实际结果/receipt。

核验独立性限于手推期望/公式与源生产算序分离；有理四则复用同一个已封Q内核，不冒称本轮又实现独立算术oracle。新I/O入口也仍SOURCE_ONLY，未用旧owner通过记录代替其实际资格。
