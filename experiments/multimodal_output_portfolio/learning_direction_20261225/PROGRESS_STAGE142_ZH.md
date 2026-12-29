## 二十、两种子完整结果与方法修订

更新至源码 `2531ad1589a69720d3383c1db568cb4ba6c966e7`。前十九节保留历史时点，旧“运行中”和资源阻断状态以本节为准；原目标与二十小时要求仍未宣称完成。

### 20.1 四十四模型完成，匹配Direct基线改变比较

All8的32模型、64原训练段，连续份额的12模型、48原训练段均完成，每模型新增240接受更新。每seed分别验证完整117和37候选，保留全部轨迹、拒绝提案和实际媒体。当前517行没有确认前向或评分。

| 研究 | seed17开发验证root CE | seed71开发验证root CE | 实际选择 |
| --- | ---: | ---: | --- |
| All8 | 0.786210073380173 | 0.798020983329097 | 静态Emit，生成器分别来自warm static_B、warm joint |
| 连续份额 | 0.733811635248300 | 0.753460452540897 | mapped_no_update；feedback模型固定AA |
| Direct总480更新 | 0.789690607648319 | 0.798319540895856 | 固定基线，无新选择 |

All8的optimizer秒数合计4881.614852266；连续份额2963.512077414，包括3779提案、2880接受和899拒绝。这些计算时间不等于研究持续时间。

Direct旧checkpoint缺少Adam moments，所以追加240步明确零优化器状态warm restart，没有伪称精确resume。总480与warm Hepta的Direct240+Hepta240在更新次数上对齐，计算量和参数仍不同。两个Direct都超过相应最强All8静态；原Direct240不足训练不能继续作为架构优势证据。

[All8原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2531ad1589a69720d3383c1db568cb4ba6c966e7/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225/results/colab_cohort_v1)、[连续份额原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2531ad1589a69720d3383c1db568cb4ba6c966e7/experiments/multimodal_output_portfolio/continuous_allocation_20261225/results/colab_cohort_v1)、[Direct研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b195dc3e553b2f4bc69cd13e410e54190a56060e/experiments/multimodal_output_portfolio/direct_restart_20261225)。

### 20.2 风险critic完成，付费树开始执行

两个固定warm joint生成器用15个可见根特征拟合风险矩差/均值损失差，各96系数、30归一化量、ridge=0.01；384 fit、128校准、256开发验证，每critic解15×15六右端系统，新增生成器更新为零。

| seed | 校准选择 | 静态Emit验证CE | 风险critic验证CE | 均值critic验证CE |
| --- | --- | ---: | ---: | ---: |
| 17 | static_Emit | 0.782208661788530 | 0.780056036263660 | 0.780056036263660 |
| 71 | static_Emit | 0.798020983329097 | 0.796343332302064 | 0.795445010136258 |

seed71风险目标比均值目标高0.000898322165806098，仍比静态Emit低0.0016776510270328。每seed保留全部九候选、7040 PNG、3456 UTF8 token；新增tick-examples分别110688、111808，历史生成器训练成本单列。毫秒级critic求解不等于取代全模型BP。首次资格的210原子、独立ridge、完整状态/路线和16拒绝通过；总体条件矩误差仍未知。[完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52f19fedc39a70414924611246f42e031ba1df19/experiments/multimodal_output_portfolio/hepta_risk_advantage_critic_20261225/RESULTS_ZH.md)。

新收费树把每实际内部比较计一单位，无测试叶额外收费零；depth4、min_leaf16，费用直接进入分裂目标，合法阈值逐候选math.fsum。旧银行/九候选只读复用，新两树各128校准+256开发行，十一候选校准只选择一次。首次合成资格已通过：26拒绝、16在物理初始化前，七静态叶路线误差0，mixed全状态最大1.665e-16，cap39与552份PNG/UTF8保全；源码不变，真实两seed尚待执行。[冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2531ad1589a69720d3383c1db568cb4ba6c966e7/experiments/multimodal_output_portfolio/hepta_fee_aware_tree_20261225/PROTOCOL.json)。

### 20.3 有限终端求解及联合律完整梯度

给定有限联合目标律，新终端求解器执行固定次数风险加权迭代，回传真实有限图对初值、目标律、support与可见输入的完整梯度；全部候选、最后残差和扫描费用计入。首次92项差分通过，最大缩放误差1.30016997168525e-10；24项预核拒绝、4项数值拒绝及完整原子结算保留。省略迭代链、非驻点错用IFT、遗漏输入到目标律链都有可测负对照。32维固定例阻尼实数收缩上界向外舍入为0.20000000000000007，12步点误差约5.78e-10。实际decoder可达集合、媒体codec和学得总体目标律仍须连接。[首次资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bcd18d8f6d0f285f0612d12f6d206acc2943141/experiments/multimodal_output_portfolio/finite_terminal_solver_20261225/RESULTS_ZH.md)。

动态NDU还必须对Bayes更新求导。联合律mu(y,e)给边缘q(e)及后验beta(y|e)。若子价值v_e依赖后验，记d_e(y)为对beta的导数，a_e为父算子对子值的导数，b_e为固定子值下对概率的导数，则

\[
\frac{\partial U}{\partial\mu_{ye}}
=b_e+\frac{a_e}{q_e}\left[d_e(y)-\sum_{y'}\beta_e(y')d_e(y')\right].
\]

只计算分支概率偏导会遗漏posterior链。当前monotone weighted cubic的a_e含q_e因子，可在合成式中先消去显式稀有概率除数；精确零分支必须单独处理，不赋予未定义反事实导数。后续仍须接mu、物理state与偏好对实际参数的导数。

概率加权posterior新界为

\[
\sum_e q_e\,\mathrm{TV}(\beta_e,\widehat\beta_e)
\le\mathrm{TV}(\mu,\nu)+\mathrm{TV}(q,r)
\le2\mathrm{TV}(\mu,\nu).
\]

无需统一正分支概率下界。若子值belief Lipschitz常数K、父子导数满足0<=partial_v Phi<=Bq、固定子值概率TV常数C，则声明域内一步值误差由(2BK+C)乘联合律TV控制。当前cubic盒B=67/42、C=963/560、子值总credit上界20/21；belief误差合成系数并不自动收缩。正值EZ另需gamma>0、psi>0、delta在[0,1]的假设，已有明确例子子credit总和大于1。推导已发布，独立joint/Bayes有限接口正在编写，尚未声称新数值资格。[完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed5ede486195d9a7411b47143862baf5f7c835d8/experiments/multimodal_output_portfolio/dynamic_ndu_interface_20261225/DYNAMIC_NDU_INTERFACE_ZH.md)。

### 20.4 原生对照扩大，HIA有具体接入位置

350测试和72请求之外，新完成1024真实原生请求：两个已训练seed17 checkpoint、各256输入、sampled/greedy。独立NumPy比较1580928标量条目，最大缩放误差6.439293542825908e-15、绝对误差1.1546319456101628e-14，低于固定1e-10阈值；routes、depth、token、64 uint8像素、费用和调用次数完全一致，包含实际深度1和2推进。结论绑定原二进制与初态/访问决策态/终态，不扩展为每内部tick或其他版本。[原生结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55c3875765df7440e949500c7d255a39871418e0/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225/native_validation_replay_v1/RESULTS_ZH.md)。

实际HIA catalog以61325aad开头，后端是整数/Boolean scalar direct x86-64；独立native refinement限一个无环函数、64ops、16blocks、6个ABI words。新源码catalog/asm.v2不等于已安装。两个核已冻结并开始实际资格：cap39路线收费核、保留F64原位字的有限binary64比较核。后者用整数排序key实现有限数<=、统一正负零、拒绝NaN/Infinity，无浮点乘加；各256case，前者穷举u8、后者仅固定边界集合。本节未声称资格结果。[部署合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb54ecc552673217187653f366c7cb8f9cb4c265/experiments/multimodal_output_portfolio/hia_risk_control_20261225/DEPLOYMENT_MAPPING_ZH.md)。

完整F64训练与400状态消费者尚未被该HIA profile覆盖。原生接口需prepare一次Prepared400、只读根特征、消费同一carry完成路线；Python初始化后Rust再初始化会重复成本，不能称为一次初始化闭环。

### 20.5 自然四模态的真实阻断在认证层

核心memory/copy和重新拆分执行源已冻结。单候选四份原输入共6120430字节，符合原8MiB聚合上限，旧容量问题已处理。仍保留8训练+8开发上下文，数据早已使用，不称为未见验证。首次合成资格完成：12差分最大1.3985e-11、18原子结算、22 checkpoint数组恢复一致，区分pooled CE与逐输入CE；约21.3秒资格没有运行真实bank、encoder或新自然训练。[执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2531ad1589a69720d3383c1db568cb4ba6c966e7/experiments/multimodal_output_portfolio/natural_memory_execution_20261225)。

13:58 UTC首次prepare-v2在allocation前返回NO_READY_ACCOUNT；正式发现三个Colab账户AUTH_KEYRING_LOCKED、三个Kaggle路由HTTP_ERROR。后者未给HTTP状态码，不能补写401；allocation、kernel、science均为零。已请求在HeptaRuntime设备解锁正常keyring，原请求保留，其他推导、源码和公开数据本地资格继续。[原回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/974eed25a1a7a8be7a7279114084d5221d802479/experiments/multimodal_output_portfolio/hepta_risk_advantage_critic_20261225/CLOUD_RESOURCE_UNAVAILABILITY.json)。

### 20.6 模块字段、CI与开放问题

固定main的40模块都有source root。MODULES.json的objective.compiler、cognitive.store两项production_implementation为true；两者IMPLEMENTATION_MAP.json的productionImplementation仍false，保留未激活/外部bootstrap状态。utility.ndu已有request-local只读源，authenticated owner、durable writer及目标主机实际运行仍未闭合。不同字段和范围不能任取一个当作生产全成。旧utility.ndu/STATUS.md的404引用已更正为实际IMPLEMENTATION_MAP.json。[字段核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52f19fedc39a70414924611246f42e031ba1df19/experiments/multimodal_output_portfolio/audit_20261225_root/MODULE_STATUS_FIELD_RECONCILIATION.json)。

固定main102项CI为34成功、36失败、13跳过、19取消，不归因于本研究。PR的bb54ecc快照9项queued，draft/open、mergeable=true但mergeable_state=blocked，不等于required CI通过。所有并发远端提交保留，推送使用expected_sha而不force。[固定main CI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c74858bd4bd4e1b933d964fba7a1389d5d1a12cd/experiments/multimodal_output_portfolio/audit_20261225_418/MAIN_CI_OBSERVATION.json)。

仍须推进实际净控制收益与未见验证、可校准联合目标/观测律、完整动态root梯度和实际生成反馈、自然四模态实验、同一Prepared400原生接口、真实硬件成本、普通入口与required CI。局部实现、数值对照和负结果各自关闭具体问题，整体工作继续。
