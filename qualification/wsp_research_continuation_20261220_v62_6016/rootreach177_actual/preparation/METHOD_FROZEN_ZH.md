# 固定177原根的布尔可达性定位：冻结方法

状态：SOURCE_ONLY，0目标函数调用。独立科学key为wsp601614-all177-original-root-reachability-20261221-v1。不是原177 Actor/DP、已完成lazy扫描或旧iid17未知请求的重放。唯一启动由root在完整来源与预算审阅后进行。

## 1. 固定问题

复用原177个已曝光世界和原状态序，共76,984状态，根全部为0；两条原评价law名称仍independent/learned，保留各来源分组的实际law父身份。R3、e6原动作与共同评价环境不变，Fresh6不读。49较早世界是33+16，exposed128是64 IID+64 OOD。

每law计算三种布尔正边图：原R3动作图、原e6动作图、每状态可选这两个父动作的联合图。联合图是逐状态动作并集的图，可能到达两个固定父策略均不可达的状态；它不是两个可达集合简单相加，也不是一个新策略或已实现Actor。

标签来自已完成lazy实际结果：每状态两law的保存精确Δ符号、恢复R3标记、局部冲突标记。只解码保存JSON标签，不重新相减、解析Fraction、计算Γ或评价策略。

## 2. 来源链与复用边界

原bind_saved177.py 7333B/680067e1784d184e44c1367fb5ceb7cb86df8f628f3e11db0fc18a56a91cd2e2逐字复用。它验证两父实际parent/entry/result、E6显式原R3绑定、177完整case、1239原文件4,400,322B。708压缩VALUES文件仍全字读入与核SHA，只作为完整原生产者身份；本次不解压它们，不读取其分子分母作运算。

新bind_lazy177验证原实际parent、entry、RESULT、OUTPUT_INDEX、manifest、原protocol、after-only完整字节审阅。固定747件为177个summary、393个原页面和177个abstract plan。每一件同时核原index、parent retained_outputs、archive manifest及新冻结SHA；原protocol的provenance与data_files必须逐结构等于本次输入。实际SOURCE-only标记只描述原冻结时间，不覆盖其已完成的终态。

已保全原lazy OUTPUTS.zip为17,522,123B/a77d19f74f9d964b6fe39b41509ab691e191b0eb6678114cdb5b045c7ef4d95a；本次仅绑定其身份和既有完整字节审阅，不把17.5MB归档作为需再次解压的科学输入。后继原件来自完整当前目录并独立固定SHA。

reachability_core.py 7819B/336f30aff41942a719ec9275eb48ad022003a5f52ff3cbab313c4761b985319c逐字复用root/W已审源码。不导入或调用旧lazy_exact_core，不使用旧176/177方案作为新部署策略。

## 3. 图语义与完整性

终止动作0、4、5无出边；continuation动作1、2、3取edges[state][action−1]。只对联合图当前可达的状态读取其一或两个不同父动作行。每行最多64个原边，child必须严格大于当前索引、tick恰增1；每行必须至少一条正质量边。每个原质量按同JSON数值到F64语义转换、检查有限且非负，正负零均按零边处理。整数JSON还核F64往返精确，防止悄改质量语义。

原value core先将同F64质量转精确Fraction，再按正总和归一化，因此正支持恰为这些F64质量严格大于0的边。本次只判断支持，不做概率归一化或乘法。fee与reward的数值对布尔支持无影响，仍由同完整world原字绑定。

按原状态升序传播标记，严格child秩使所有父节点已先处理。R3/e6可达集始终包含于联合集，所以只扫描联合可达节点不会漏掉父策略路径。每个首次发现节点保存一个此前已达parent及所用父动作；这证明一条存在路径。完整mark与已经穷尽的正边闭包共同给出不可达结论，不把单路径见证误作占用概率或全部路径贡献。

## 4. 完整输出

每世界输出一个无头部二进制主体，固定顺序为law independent/learned，各自mode r3/e6/union。每个mode依次保存N字节reachable_u8、4N字节discovery_parent_i32le、N字节discovery_action_u8，合计36N；全177主体恰2,771,424B。根parent=−1；未达parent=−2；根与未达action=255。这里255是路径字段哨兵，不是合法动作。原lazy冲突255也不被当作图动作，图始终用两父原合法动作。

每世界summary保存18段准确offset/长度/类型、完整主体pin、两law六组统计、联合图额外可达数。每组统计包含reachable、负保存Δ可达、父动作差异可达、lazy恢复可达、lazy冲突可达。保存所有世界，不按结果选择根或子集。summary≤16KiB；逐文件完整写入、fsync和全字读回沿用原writer。最终index/RESULT/ENTRY与独立parent wait4、manifest/归档联合判断完成。

## 5. 有限调用与成本

最大177次whole-world core调用，融合实现相当于177×2law×3mode=1062个逻辑图结果。该数不是1062次价值DP。固定state轴核76,984次，law-state遍历153,968次。两父每law最多两个不同动作，selected-parent行≤307,936；原边检查/F64质量转换各≤19,707,904，模式边松弛保守≤59,123,712。实际计数逐world保留，不声称这些上界全部执行。

标签JSON行解码76,984次；世界gzip/JSON解码177次，原始输入和结束全SHA读回另计。没有新的VALUES解压、Fraction、Γ、归一化、Actor、hidden特征、native head、训练、solver或参数候选。核心还执行输出打包、完整统计与一致性检查；命名计数不是宿主指令总量，完整CPU/wait4覆盖全部工作。

graph_call_intents是调用前记录，不是已进入函数的证明；graph_calls仅计正常返回的完整world。失败中的核心可能已做部分遍历而未返回其内部计数，必须报告该世界pending及其固定上界，不能将未留存部分记为0。已完成world输出保留，失败或UNKNOWN不自动重投。

子30/31 CPU秒、45 wall秒、512MiB，内alarm40秒/CPU协作28秒、单核0/nice15；父soft8/hard35仅到Popen后降8/10，wall90秒/512MiB。原每文件1MiB、writer64MiB、work68MiB、archive96MiB、输出卷可用≥192MiB门全部保持。V1新输出和claim放自有/tmp，原lazy输出只读。355条phase事件在原512上界内。

## 6. 可解释范围

实际可达负Δ标签能定位原父根差值传播的相关区域；可达lazy修复或冲突说明它可能与某条根路径相关。可达并不证明收益，未达某单父图也不排除在联合动作选择下变得可达。只有联合图也不可达时，任何使用这两个父动作的策略都不能从该law原根到达该状态。

本次不计算占用概率、价值差、Gamma补偿、路径期望或净NDU，不评估共同law以外的部署law，不解决共享神经权重、别名动作或两law共同策略可实现性。原175完整/3局部冲突结论保持；root正在准备的all-legal fallback是独立任务，不并入此预算。
