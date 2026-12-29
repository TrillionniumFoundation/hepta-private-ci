# full20 原始实际结果独立保存数据审阅

## 结论与审阅身份

本次审阅支持以下有界结论：在四个预先固定的两日期控制点上，真实 CPU Torch 终端曲线图已经接到混合 HIA NDU 节点，并由同一次 forward 的保存记录完成一阶反传；20 个控制坐标、4 个初态坐标和4个 alpha 坐标的梯度均实际返回。264 个原定比较全部通过其既定有限容差门。132 个 P160 比较中，48 个严格包含，84 个不严格包含；这84项均原样保留，不能改称严格 Torch 区间证书。

审阅由 initial_actual_peer 独立完成。审阅者先前编写过只读 collector，但没有编写本轮 full20 科学图、执行该科学入口或生成其比较值。这里的独立性是对原始保存字节、参考来源与算术判定的独立复核，不将 collector 作者身份隐藏。

审计源码先冻结并经 immutable Git 全文回读，随后只执行一次新的 stdlib 保存数据审计。结果为1181/1181检查通过，first_error、first_failed_check均为null，cleanup_errors为空。264个比较行与390个 native receipt 全部留在审计 RESULT，未只存汇总。此审阅没有调用候选、Torch、曲线、求根、参考 oracle、FD、native或H；也没有重放 collector。26个保存 Python 源件仅作AST解析。

## 固定来源及完整性

| 原件 | 身份 |
| --- | --- |
| full20科学源码包 | Git 3df14b70b92fd10374e97a2497b0703d9e551ece；1825748 B；SHA256 bb8bd33e048fde60365f3b8ac8798091b98c07e19ddeba3658b4221d0655ac70 |
| 原科学 RESULT.json | 1401529 B；SHA256 e272ba28632f0663660db88ec6db3a3f271df292316b02176615688124afebcf |
| full20 SOURCE_FREEZE.json | 6262 B；SHA256 dc4ba58c1fd6d4a6666e6556d11977804f3533d90fa4c48868aaa4cd17e26057 |
| collector源码包 | Git cd7c0c92d12989696c2b2a358de3e5a74a553382 |
| 原完整 archive | 308372 B；SHA256 43b50cb19a1d48483f2002341f1d3915b41dac387660418e205f0eaba97ff705 |
| 原 collection RESULT | 23290 B；SHA256 4426880da7bd7fc95dbb2108857eadcca2386b1c85bfac241fc9d4b697351953 |
| 本次先冻结的审计源码包 | Git e08619c3cd6c5cbf976fe68cafea90556804ca55；106761 B；SHA256 211e04186d41cd5723304b5891aad0412a3de2b46f18d125027f68a75bbb431d |
| 本次单次审计 RESULT | 1119631 B；SHA256 1fff4815bc240d00b68c6890a0a090d168c7192c549f357821015dee37fb9fde |

Root提供的科学H为rog/1a2c2992c88-49c7-17eef，collector H为rog/1a2c2b004c3-49c7-181de，均报告H0。本审阅没有重新读取H服务终态；独立证据范围是回收的完整RESULT、cases、receipts、源码、collection index及原archive字节。

原archive的53个成员由51原件加collection index/plan组成。51原件为36部署源码/固定输入、10科学输出、5bootstrap件，共9238151 B。审计将已解出的53件逐一核对index、SHA、byte长度和保存metadata，并核archive整件身份；没有再次解压或重压archive。

另从已经回收的dual archive取得四个完整candidate原件，合计1539183 B。它们是独立参考来源，不冒称本次full20 archive中的成员：

- M0_asymmetric_initial.candidate.json：621829 B，e180568226d4f035065d894a5c4f0e7b405c17684d9d6c02d9bbee1b68e60621。
- M1_four_targets_binding.candidate.json：729453 B，48a5028b3ed03cb1df9834c30f5761f197000b7a4d94afd1cb22078124e5b67f。
- M2_overshoot_stop.candidate.json：11801 B，e38678c44a250bb7ba76c1d83fc86ee77e4211968763f7672722e18ae7a620eb。
- M3_distinct_D_L.candidate.json：176100 B，835f00de44c447c2c818631178ce7888a0766642b3c9f1ca97e4c0947b367c19。

P160参考取自archive内完整authority/PARENT_P160_RESULT.original.json：189155 B，a12a9e609d6a86edccb345ade3c9dab9ef7a09844e0008d84387066d5a3d9571，对应原Git 1f537353bf8614eaa87dc8ff78ca7eb67ffdb441。没有用comparison行中的副本替代完整父参考。

59个固定本地输入共11148486 B，两遍总读取22296972 B；本地同fd metadata/hash前后均一致。原远端metadata的接合与新本地metadata分别记录，没有把解包后inode冒称远端inode。

## 264项比较：整数原件与判定均未失真

每个case的33个旧binary64比较包含root value、4 late、4 deadline、20 q梯度和4 z梯度。另33个P160比较包含late0…3/outer五个root、20 q、4 z及4 alpha梯度。

审计从实际observed_tensor_words直接解析符号位、指数和尾数为精确Fraction，并与保存observed数字重新编码的word相接。旧参考从独立完整candidate.final读取；P160端点从完整父RESULT对应case.forward读取。原comparison中的actual/original ratio、未约分差值、整数端点、距离、容差和布尔结论逐一核对。十进制整数采用任意精度Python int，未经过JavaScript Number；本次观察到最大输入整数221 bits，未超过预定4096 bits门。

保留原绝对容差：value为binary64常量3e-12，gradient为binary64常量4e-8，相对容差0。未变更容差，也未因结果通过而补选比较坐标。

| case | 旧binary64通过 | P160有限距离通过 | P160严格包含 | P160不严格包含 |
| --- | ---: | ---: | ---: | ---: |
| M0_asymmetric_initial | 33 | 33 | 19 | 14 |
| M1_four_targets_binding | 33 | 33 | 0 | 33 |
| M2_overshoot_stop | 33 | 33 | 5 | 28 |
| M3_distinct_D_L | 33 | 33 | 24 | 9 |
| 总计 | 132 | 132 | 48 | 84 |

上述数字由原word和端点重新判定，未将Root提供的汇总作为预填期望。特别是M1的全部33项都不严格包含，仍完整保留。

独立得到的最大旧binary64差值为：value 1/2251799813685248，q与z梯度均1/9007199254740992。P160最大区间距离仍以精确分数保存：

| 组 | 最大距离 |
| --- | --- |
| value | 246275521046364858168709150266721 / 730750818665451459101842416358141509827966271488 |
| q与z | 325424837728595891613540560903891 / 1461501637330902918203684832716283019655932542976 |
| alpha | 365381970356377501058122204604183 / 1461501637330902918203684832716283019655932542976 |

这些是已保存点的比较距离，不是重新构造的数值误差上界，更不是对所有输入的机器证明。

## 真实Torch图、alpha分母与费用

graph.py原件为9472 B / cbf1bab28011bffccd26eb36fb70b32a5f71d73911ac007ad1899e07d2f7fe3b。代码实际构造三个requires_grad=True的CPU float64张量：q[5,4]、z[4]、alpha[4]。first_state=z+q[0]，last_state=first_state+q[1:]；同一q[0]和z由四条late分支共同使用。

实际代码为denominator=-torch.expm1(-alpha*length)，quality=-torch.expm1(-alpha*state)/denominator，state分别取first_state与last_state。alpha同时进入分母与两类分子，无detach、clamp或手写曲线backward。实际每case完成3次expm1 API，分别作用4、4、16个元素；四case合计12次API、96元素，调用前后前缀均返回。

deadline为负的四坐标目标平方误差；late_gross同样在本层费用前计算。early_cost=price·q[0]，late_cost_j=price·q[j+1]。每个late节点只通过driver.k=-late_cost_j扣本层一次费用；outer的前四children为deadline，后四为已经经过late节点的值，outer仅以driver.k=-early_cost扣早期一次费用。源与已保存cost/signflip words、children顺序和五节点driver接合，未发现重复扣late fee或遗漏early fee。此审计没有重新算dot product。

每case实际只请求一次torch.autograd.grad，输出为root，seed=1，输入为上述三个张量，allow_unused=False、create_graph=False、retain_graph=False。四case共4张完整图、4次autograd请求、112个梯度坐标。参数的object_id、version、shape、dtype、device及全部words前后相同。

每case5个custom NDU节点按late0、late1、late2、late3、outer前向；每个backward绑定同一forward_id/input_id/source_id/session_id、原输入及完整root trace。每case5个backward的atom数保存为8、1、1、1、1，对应outer后接四个late的反向顺序。39个guard/case全部完成，合计156个。所有case的5项gates合计20项均接合；原integration的486项gates独立重建后完全一致。

这证明了四个固定图的实际一阶接线。它没有在本次重新验证任意cotangent、任意batch、二阶导、训练优化或外部law识别。

## HIA叶、Newton trace与实际计数

全部390个原native receipt逐件重建其保存的四个4096-byte页面。核全页SHA、输入word、输出word、source before/after不变及output范围外canary不变；返回u64均保原十进制字符串并为0，ABI/core status为0。逐件核MXCSR保存值与所要求的rounding/mask位；未重新执行叶的算术或RNE oracle。

| case | Newton更新 | residual trace行 | 已返回native叶 |
| --- | ---: | ---: | ---: |
| M0 | 14 | 19 | 102 |
| M1 | 15 | 20 | 105 |
| M2 | 10 | 15 | 90 |
| M3 | 11 | 16 | 93 |
| 总计 | 50 | 70 | 390 |

20个隐式根各有最后接受的residual行；接受后不再调用该迭代的slope/division。50个未接受的更新行各按原时序进入其slope/division。随后20个backward各在接受点另调用一次slope和一次cotangent/hprime division，这与求根接受门的时序分开。四case的实际native汇总为residual70、slope70、division70、scale7 180，总计390，与240+3×50相符。20个custom forward和20个backward均started/completed，原native_first_error为空。

integration快照中shim_get=903、shim_set=81；最终RESULT中分别为905、83。这个2/2差异属于收口时刻的原始计数边界，审计同时保留两套原值，不将它们错误地要求为同一时刻。两者的390个native intent/return及各kernel数量相同。

原Python有限资格Work合计70553938，包含输入预计1728338及4个case各17206400；guard_spent=160576。它的scope明示不是Rust EpisodeCounter，也不自动代表生成系统的总MAC、实际时延或硬件成本证明。

## before/after、失败前缀与归档边界

36个部署成员逐字匹配SOURCE_FREEZE。BOOTSTRAP.py、REQUEST_STDIN.json、ROOT_ACCEPTANCE.json、SOURCE_FREEZE.json、BOOTSTRAP.json与真实source_before和实际created清单相接。10输出及其RESULT内的before-result索引、各case pins、完整TORCH_INTEGRATION及journal顺序一致。

source、auxiliary、preflight、parent runtime、ELF image身份记录、Torch critical/package身份记录及scientific input的before/after接合均通过。保存runtime route允许的扩展与原before/after正文一致，未将路径集合随import增加误判为原文件改写。原RESULT的first_error/native_first_error为null，late_errors/native_late_errors为空。

本archive没有包含外部ELF或Torch运行库的实际二进制正文。本审阅核的是原执行保存的身份记录与receipts，未新增回收这些二进制，未声明完整Torch transitive byte closure。archive原字节随本次实际审计包再次保存，但未重新解压；另四candidate原文单列其原来源。

审计自身耗时2.5670620269957秒；执行工具记录墙钟4.623083049秒。RESULT内部written_bytes=423是写自身之前的计数；最后原stdout保存written_bytes_including_result=1120054，包括1119631 B的RESULT，二者接合。审计首错、cleanup与全部检查/比较前缀均保留，未对失败进行静默重试；本次没有失败检查。

## 闭合范围及尚未被本结果覆盖的主张

已闭合的是：四个固定两日期控制点上，实际Torch terminal curve及其q/z/alpha共享图，经真实混合HIA节点forward和同forward一阶pullback，回到实际Torch的112个梯度坐标；原浮点参考与P160参考的264个既定有限比较一致，来源和完整页面receipts可追溯。

本结果仍保留以下明确范围：

- full_native_ndu=false：曲线、部分风险/超越函数及调度仍由Python/Torch运行，不能把四种native叶扩大为全NDU原生实现。
- numerical_error_certificate=false：84项P160不严格包含；有限距离门通过不建立全程序严格包围。
- upstream_law_or_encoder_training_qualified=false：公开事件和law在此为固定声明，无真实环境law认证；没有optimizer、waterfill、encoder或生成模型训练入口。
- 本次full20 profiles使用原law分母16及其clock/risk参数；另一shared-encoder四public-context的law分母20、风险域及统一mu定理不是相同对象，不能无声明地套用。
- 真实文本、图像、语音、视频质量、总体训练效率与生产资格没有由本结果建立。当前tiny/shared训练中的负面排序也不因接线通过而被改变。

未发现需要修改原科学结果或源件的确定不一致。所有结论由原始保存材料支持；本次新增的唯一执行是已冻结保存数据审计，科学执行次数为0。
