# 第二个 anchored 轮的独立接收：固定差分与证明边界

本文件只定义数据核验。第一轮独立接收 RESULT 15ffd5caac3e08cc78a5fca72d86539a72bae335 与 ROOT 接收 42e44bf0795ce7676421c8d5e733faa2bffb031a 已正常，half/index1 是本轮固定生成锚；原 theta0 始终为677d…。当前没有本轮科学结果，INPUT 是不可执行模板。

## 1. 三个不同身份

原始 theta0 的 SHA 是677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
上一轮生成与filter锚是0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2。
本轮生成与filter锚是d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。
本轮从第一轮 PARAMETERS.endpoints[1]接收距离，不把其中 original_to_anchor 的更早距离混入。核验器重新读取原始与本轮锚的827123个F32字，严格以整数2^-149单位计算原点距离平方；保护四块逐字比较，含负零。n是满足 n²·denominator >= numerator·2^20 的最小非负整数，rho=(127-n)/1024；这是同一原点的余量，绝非每轮新开1/8。

## 2. 新参数与真实媒体

每个lambda均从当前锚执行保存D的规定F64乘加、box投影、独立F32 ties-even重建；保护词直接copy。全部2481369候选词与原始theta0距离重算，不因名义三角界而跳过实际半径门。
固定五cohort共40档案：theta0、本轮锚与三个端点。重新解码3040个实际payload及32个train target，计算字节编辑/MSE质量及原feedback；不把媒体未变化或前驱曾通过当新端点证据。共享actor表在同一checkpoint跨8context共享，不跨theta共享。原公共root/跨context child等价类按字面字节核验，不能拆alias来造可用递归域。

## 3. 原96行与历史比较

每个候选都保留3law×8context×4modality，文本kappa=1保留等号；额外baseline nonregression为诊断而非新硬门。新候选不可用域、codec失败、cell exit与parameter norm状态分别保留，不能假装成功。
第一轮half的96原坐标、kappa和theta0 Q0逐行重连，旧filter参照0f54与本轮d082明确区分。新的prior reference对象与原producer同一精确字典比较，包含received_index=1、label=lambda_1_2。H/S仍按当前d082筛选及排序，历史origin用round2/previous_anchored_proxy_round区分。通过条数不替代H/S排序；未满足全部96门不能成为thetaF。

## 4. 代表性矩阵、阶段观测与未证部分

保留已审模型数据核：保存A的96×48=4608有理乘积、精确系数L1、d/dbar两套primal flags。没有重新执行VJP、norm、Gram、D来源或weak dual算法；它们的保存身份与完整48原生文件双hash不能冒称数学正确性证明。
phase只改变producer schema以接round2；215scopes/430boundaries/432snapshots、56×1495bins形状与原日程保持。bins不加权求和；累计/嵌套计时并非独占阶段时间，RUSAGE_SELF不含LP child。正常phase不是候选科学可行证据。

## 5. 有限资源与接收出口

上一同规模receiver实际完成42.205917352CPU、45.21007045870647wall秒，读取530338510B；本轮保留90CPU/140wall工作与1GiB实际内存/总读量、64M检查帽，publication99/100CPU150wall、service155秒。只更新准入、索引与历史关系；没有缩减任何实际媒体或质量菜单。
normal exit仅证明完整固定数据接收，科学结果可为partial/无选点。输入、字节、schema、资源不符时保存FAILURE/manifest；失败前缀不改原producer终态，也不重新执行模型。只有ROOT可绑定真实终态、唯一启动和采纳结果。
