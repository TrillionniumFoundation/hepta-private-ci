# old33_08 保存 H48 的复用边界与单 Q 两聚合二分准备

2026-12-21。本文只记录原件字节/源码审计与下一次执行合同设计。没有新 forward、解析通道、H/tanh、DP、BFS、Bellman backup或原生头。本目录与已 retire-unobserved 的 iid17 请求完全不同；不复用其缺失结果。

## 1. 三个模型身份不能混用

本次初始参数族是原563a父模型的Q147坐标56族。e6候选只把该父模型的坐标56改为字bbddf92c。它已通过原46686和参数域，但这个结论与价值保留仍分开。

保存H的实际生产者是e6完整Actor，不能将文件名改成“实际重算R3 H”。已读原 joint_deploy.py：represent使用public/state、core/tables、confusion/coordinates，产生pub43、mass33、bank9；H=tanh(W1·[pub,mass,bank]+b1)。Q147仅出现在其后的前三个readout，不反馈给represent、W1、b1或Belief头。

原 single_candidate_binding.py实际执行时把e6前三Q行和前三偏置替回R3，再将完整canonical JSON与R3比较。已完成的 INPUT_AND_RUNTIME_QUALIFICATION.json确认所有非Q字段相同；该比较包括解析core、W1/b1、B49和其他JSON字段，不只是4324个主网络数值。family实际binding另证563a→e6只改坐标56。因此，在固定原source/public/state和数值语义时，这些Q编辑不改变隐藏表示。新head-only任务可以直接使用e6保存H，不需再跑body或解析通道。

R3价值floor仍是原R3策略在两固定law下的完整保存VALUES。新catalog已实际通过638个Bellman equality；绝不把e6、563a或native的值换成R3基线。该floor是环境价值目标，使用它不要求把R3头重新实现成新seq48策略。

## 2. 已回收原件的精确格式

固定case old33_08_train_07，ordinal8，N=319，root0。状态顺序为原world.states列表顺序。

| 工件 | 字节 | SHA256 |
|---|---:|---|
| world INPUTS.json.gz | 9972 | f9f118b5931dd7f1e57854c8b02893d08b9fe9657cd6a95c60bc84fc6b67206f |
| H48_IDENTITY.json | 1184 | ffe7ba89882b014f3fe787d04d11ce43b1a110945efe294f2db75d8be1e3b85a |
| candidate_H48.f64le | 122496 | 9ddbf252b21a1d1268279c99503bfc33693d146a2885f702a83f73f9a30dd556 |
| candidate_FORWARD.f64le | 127600 | 209e5663b987b05e53d7c6ba9c4efa722972e3eacc1a3a9d890dae7dba0553b8 |
| candidate_ACTIONS.u8 | 319 | e8147d7e5da861462e9ac88acffda03b9f40c2554a456d63a4c7c340185f8de0 |
| CASE_SUMMARY.json | 4136 | 26537c21815790110a99f1780bcdad9764eed95377cd7fdb7be679926d17bb9f |

H48为319×48 little-endian F64，逐行384 B，尚未附bias。capture_observer实际保留同次np.tanh返回的原array，并由finish_row取其原字节；没有第二次tanh或forward。暂存Z未写入最终H原件。本次新输入可按ABI追加固定+1 F64字，它是协议常量，不是重新计算隐藏状态。

forward为319×50 little-endian F64，逐行400 B：q6、belief、logit、mass33、bank9。只需复制原q0/q4/q5作为STOP/两个终端分数；不能从logit再算sigmoid。原保存q1/q2/q3来自NumPy/BLAS，不能假设与新的literal seq48逐字相同。

完整原177归档32723568 B /9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe已经恢复、逐成员验证并Library保全。新任务将绑定其实际RESULT、entry、独立wait4 parent、完整manifest和本case身份，不能只信H文件单独的声明。

## 3. 原生复用的最小依赖

使用已经保全的42664 B ELF a9198b3b9a10478897af5bdf5d51de48dab1a6f176da563efef495fd65d0e49d；ABI文档9805 B/febd1e6c423288df6d115839edba34c10679f763b8004f0604657fe1d993176c。新的全状态轴就是319，不称为实际全13452资格。

每个完整策略查询使用一个N=319的原生head调用，输入147个F64 Q字，以及每行H48、正一bias、原STOP/Call/Put和mask。输入header含五项真实承诺，其中checkpoint必须是该查询实际完整gzip SHA。不得将e6原gzip SHA填给改过坐标的probe，也不得把完整checkpoint承诺换成head-only。

本次使用完整319状态，0BFS/闭包预选。输出每行六分数由整数词比较实现first-legal，0native argmax。每次与首个合格查询比较五个非READ分数逐字恒定。新seq48的固定Q1/Q3与旧NumPy保存分数的差异另报；差异不通过“复制旧Q”隐藏。整个安全区间首先是新seq48策略的区间，最终NumPy Actor/NDU资格另行处理。

执行前完整验证有限H、|H|≤1、参数有限和ABI幅度、mask、body与其他参数身份。运行环境须Linux x86_64 little-endian LP64，RN、FTZ/DAZ关闭，六类SSE异常均屏蔽，且保留原完整fenv前后字及恢复门。不因两次端点成功推断未知内点的fenv。source通过已核真实origin的固定字节加载，不普通import新本地模块，不借pycache或虚构文件名取源。

新环境允许重用保存字节而不声称重现旧NumPy平台。JSON→F64解析以及实际head所有字仍由该次冻结解释器、整数exact-lift及读回门约束。

## 4. 原始rank编码必须继承

原 family56 的真实rank为1134692051…1134696389，共4339个值，对应字bbddf92c…bbdde83a。rank不是简单对F32原字做sign-bit排序。

已完整静读原 f32_coordinate_interval.py，7973 B/6681695be2b6a718f525db6381bc363c4595e33dae5b4e81333dd49f1d6e8894。它令K=0x7f7fffff，负数rank=K−magnitude，非负rank=K+magnitude，零只有一个数值rank；反变换在rank<K时为SIGN|(K−rank)，否则为rank−K。本段全为负，正负零展开没有实际分支。

新源码只复用这段整数rank编码，不调用原球/线性区间编译、不重新求4339域、不重新量化或寻找更有利的坐标。原563a完整model、Q147和family结果均保持输入身份；e6仅作为同族实际基点和保存H生产者。

## 5. 复用真实Bellman安全集

peer的实际handoff为8032 B/5467d1a3a5cb8443353ba144145748192639a5b94739337866e89ac2dee6ca61。实际 COMMON_TWO_LAW_SAFE_ACTIONS.json 为18471 B/d40a5193976989df2c7f3d6de9a50aa9e3efe949b36e0378623b272a44dcccf8，含319集合/403动作，逐状态保留原R3动作。

新binder必须连接该handoff、实际RESULT/entry/parent/manifest、world与两law identity、原R3动作/两份完整VALUES及638个equality原件。仅检查完整字节/身份与资格，不再执行backup、law归一化、BFS或DP。安全集是fixed sufficient Bellman集合，不是必要外域，也不是原Q族资格。

根节点新增必要动作外包围理论已独立审阅，但不把新的U* DP或54次两层夹逼偷偷加入本次28次源合同。若决定改变研究范围，需单独冻结新source、成本和准入。

## 6. 最小有限执行范围

只求该固定安全动作集合在4339字族上的完整逆像。两个端点加两个聚合二分，最多28个唯一rank、28次完整319行head、8932条head行。每个二分最多13步，全部rank通过原整数codec解释；共用cache只减少次数。失败或UNKNOWN立即停止，任何尝试过的rank不可重发。

每查询仍有3×319个Q点积、144×319乘法和147×319加法。最坏合计26796点积、1286208乘法、1313004加法；这些是新原生运算预算，不声称无计算。host argmax对全部查询至多8932状态，另可明确一次319保存q6的整数一致性门；按每行最多5次比较，合计上界46255比较。实际mask计数单列。

每个被查询rank都会写一份真实完整gzip探针并读回，最多28份；它们不是优化/部署候选，但不能称为“0新checkpoint文件”。保留全部gzip、147/196字读回、native原输入/expected/output前后守卫、完整动作与二分轨迹。最终不选“最佳候选”，不追加第三种算法，不根据结果改floor/坐标/状态。

保存预算须逐工件绑定。初拟每query≤768 KiB、4query一packet≤3.5 MiB，共7个固定packet；另global结果包≤1 MiB与监督器结果，完整collect≤32 MiB。单gzip初拟≤256 KiB，超过即保留失败，不重新序列化绕限。科学CPU45/46、wall60、AS1GiB为可审上限草案，实际venue和封套仍待正常资源入口与最终准入；当前没有提交运行。

## 7. 公平成本和结论边界

本实验复用已经产生的H及catalog优势，不能将上游费用写成从未发生。应分列旧fullActor/H捕获、旧638equality/优势导出、新probe/原生head/argmax/二分/身份/回收成本，并另报共享输入复用后的增量成本。

先前1000步Adam使用原硬标签目标；本任务使用固定两law的价值充分条件，二者不构成同目标的新公平优劣实验。此处不新增训练，也不把“无梯度”当作“没有搜索”。

若安全段为空，只报告outside_sufficient_safe_inner_domain，真实价值可行族仍未排除。若非空，只保证固定seq48动作落在已证明的安全集；不宣称新NumPy完整Actor、全部177世界、Fresh6、candidate-owned law、全局NDU或部署已通过。原iid17未知及原已完成负结果均不改写。
