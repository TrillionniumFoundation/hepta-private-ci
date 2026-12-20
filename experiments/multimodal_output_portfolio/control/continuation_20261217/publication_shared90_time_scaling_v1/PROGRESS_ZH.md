# 共享90参数、连续时间NDU与实际运行链：本批进展

状态快照采用用户日期 2026-12-17、America/New_York。原始远端记录中的 UTC/Unix 时间保持原值。本文列本批实际完成、失败和后续条件；不以任务提交或数值候选代替验收。

## 建模结论与新增证明

[Encoder–NDU–Merton完整数学稿](../merton_joint_output_semantics_v2/THEORY_ZH.md)已吸收独立复核：区分同时联合增量与categorical选择，明确预算/停止边界和可用Merton二次规划的条件；给出有限观察树全局期望质量约束的条件承诺双向等价证明；补全固定坐标score/path梯度与continuation group的归一质量链。一般连续状态的质量承诺PDE、真实encoder充分性和共享神经全局最优仍各有独立条件。

## 1. 本批形成的实质结果

全共享90参数的两个训练目标已完成相同固定菜单，导出了27个完整F32头；连续时间NDU的确定性时间尺度实例已完成全20案例的严格有理包围；通用有理区间内核已通过45项固定功能验收。源码全文语义覆盖由544推进至644路径。F32验证的运输链恢复正常，原科学运行失败的18件载体已全量保存并分析。

这些结果保留同一原始生成核、原32条质量约束及24条增强质量门。尚未把数值提案加入严格可行下界，也没有把冻结生成器的控制头优化称作完整四模态大模型训练。

## 2. 全共享参数训练

[完整接收记录](../continuous_policy_shared90_proposal_v2/ROOT_NORMAL.json)独立核验10件共1,420,097字节、3105个F32词的相邻可表示数舍入条件、全部27个候选的box4域与准确共享投影、六组标量/批处理对照和八组方向导数记录。原一次执行正常exit0；CPU5.581241840秒、计时窗口wall5.545984208秒，RSS74,690,560字节。两者计时起点不同，不据此推出并行加速。

两个SLSQP均达到预定80次迭代、status9、success=false。实验菜单完整，但没有收敛或全局最优证明。原始优化器输出与失败标记完整保留。

| 预定对照角色 | 最终头 | 数值 implicit NDU | 当前验收状态 |
|---|---:|---:|---|
| A：mean目标推荐 | 2 | 0.6308899361280813 | 待严格实数法则验算 |
| B：mean完整菜单中NDU最高的数值可行者 | 2 | 0.6308899361280813 | 与A同字节，仍保留独立角色 |
| C：NDU目标推荐 | 15 | 0.6309269315040151 | 待严格实数法则验算 |

完整菜单包括一个共同初值及每目标13个固定端点；三角色没有只挑有利对照。C相对A/B的数值差为约0.0000369954，须由最终F32参数的严格实数区间确认。两组原始全步长端点虽然分数更高，却未通过全部增强质量门，不能直接采纳。参数射线的有限端点通过也不证明整段可行。

原标量v1执行在时间门触发后只保存3件、256,568字节；第二个优化器没有返回。其原件与失败状态保留。[v1接收](../continuous_policy_shared90_proposal_v1/ROOT_PREFIX_RECEPTION.json)。v2仅重构同一数值内核的批量计算，预算、初值、两个目标、80次菜单、质量门、F32导出和模型调用范围保持。六组固定参考中完整4860维Jacobian的最大已记录差不超过6.94e-18；八组原方向检查也完整通过。这里没有真实Torch调用、encoder更新或新的生成器forward。

## 3. 严格区间链

[区间理论](../continuous_policy_shared90_interval_research_v1/STRICT_REAL_LAW_ZH.md)与[误差细节](../continuous_policy_shared90_interval_research_v1/ERROR_DETAILS_ZH.md)将最终F32参数看作准确实数系数，再对原tanh、softmax和递归NDU进行向外包围：

- Q128指数采用固定32项Taylor和8/1次平方，端点不重新归一为新策略；
- 物理73叶law保留两种原chance因子和公开条件分组；
- 全部32条原质量门及24条增强门采用pass/fail/unresolved三态；
- 二阶矩使用平方支持域，保留条件层与根层风险；
- 原隐式三次方程每端点固定80次有理比较；
- 三角色各走完整72节点和三个profile，即使A、B参数相同也不缩减菜单。

[固定功能验收](../continuous_policy_rational_interval_kernel_v1/ROOT_NORMAL.json)正常exit0，5件51,813字节；45项记录包括有理舍入边界、指数/奇对称tanh、概率归一、准确已知局部值、两层递归、原chance结构以及错误输入拒绝。实际40次指数菜单、1280项Taylor、89次平方、36个局部R、28个逆解端点、2240次比较均与预定计数一致。这个功能实验不读取实际候选、原模型或原质量阈值，不能单独更新可行下界。下一步才是绑定真实HEADS、原72行特征及原完整输入的三角色验算。

## 4. 时间细化不能改变偏好强度

[连续时间理论](../continuous_time_ndu_scaling_v2/THEORY_ZH.md)明确：固定总时长时，应使用
\(h_\Delta(y)=(1+\delta\Delta)y+\kappa\Delta y^3\)。
若每一步始终用\(9y/8+y^3/64\)，细化网格会把同一终值反复折减，正确定性终值满足\(V_0\le c(8/9)^N\)。STOP同样应以固定hazard转成\(1-e^{-\lambda\Delta}\)，不能保持正的逐步概率下限却声称时间尺度不变。

[实际v2验算](../continuous_time_ndu_scaling_v2/ROOT_NORMAL.json)完成20案例、4092次递推、8184个端点逆解、523776次中点比较，共8件456,031字节；CPU1.540145583秒、wall2.182506452秒。标度正确的确定性极限约0.5761846554853414，N=1024时误差被严格包围在约[2.1308344595861e-5,2.1308344595910e-5]，并满足预先证明的O(1/N)界。固定步偏好的正上界则约3.1252e-53。

旧v1在3667/4092步时触发共享时间门，8件392,480字节均保留。v2只对同一整数逆解整理常量和循环守卫，原全部比较、输出、输入及10CPU/20wall工作预算不变。[旧失败](../continuous_time_ndu_scaling_v1/ROOT_FAILURE_RECEPTION.json)。这是明确标量模型的数学/数值结果；未知多模态动力学的PDE解性质另需建立。

## 5. 当前严格最优性界保持原结论

| 固定box4精确实数共享类 | 当前近似值 |
|---|---:|
| 已验证最强可行下界 | 0.6269311477944751 |
| 含根层方差扣减的上界 | 0.6437827347073094 |
| 最优性差距上限 | 0.016851586912834303 |

新90参数提案尚未进入本表。原mean强基线、此前NDU训练落后mean的结果、各profile数值以及完整原件全部保留。上述上界覆盖固定类，不自动适用于实际Torch浮点顺序、fine64/Hamilton16、改变encoder/decoder或完整大模型。

## 6. F32实际失败已完整定位到可观测区间

v4通过正常binary_upload、固定wire读取stage和唯一science启动；输入、固定Python、原始checkpoint与25件stage记录均核验。stage CPU约0.703秒、wall约9.612秒，随后唯一科学载体job c66d失败。

[完整失败接收](../continuous_policy_two_stage_torch_observable_transport_v4/ROOT_FAILURE_RECEPTION.json)包含18件41,186字节。37,590项接纳检查通过，最后完整阶段是BEFORE_TORCH_IMPORT；policy进入/返回均0、科学输出0。service报告90.173秒timeout、主进程TERM、CPU2.325秒。外层carrier正常exit1不能改写成科学Python正常exit1；[范围补充](../continuous_policy_two_stage_torch_observable_transport_v4/ROOT_FAILURE_SCOPE_ADDENDUM.json)准确说明两者。

[静态对照报告](../torch_v4_import_failure_diagnosis_v1/REPORT_ZH.md)核出两个事实。第一，旧import-only确曾用相同Python正常导入，但CWD、TMPDIR、stdin、日志、导入前工作及信号均不同，不能指定本次根因。第二，85秒alarm后的失败文件保存仍要过80秒发布门，因而被拒绝且吞掉；这解释没有RESULT文件，却不解释未见导入后日志。未完成区间包含import及紧随其后的日志写出。下一版仅增有界异常栈，原科学源成功路径、候选、72+72策略菜单和预算保持。

旧v2/v3 stage的正式future-fence及历史UNKNOWN继续保留；不将文件缺失解释成从未执行。此前T的22棵实际树、1672次解码、2794事件和44件原件已在父提交全量保存，其使用固定权重和已有embedding，不能替代本次候选F32验收或四模态联合训练。

## 7. 源码审计与HIA

[Batch12](../main_bbe2_remaining_source_audit_v1/batch_12_default_multimodal_research_producers_9b849/REPORT_ZH.md)全文审50文件、34,148行；[Batch13](../main_bbe2_remaining_source_audit_v1/batch_13_media_extensions_native_memory_9b849/REPORT_ZH.md)全文审50文件、13,547行。ROOT独立核验对应字节、完整未截断阅读区间、594条继承路径及50条新路径，当前总644。冻结main共12,636文件的目录清单已完成，语义审阅尚未覆盖全部。原分类仍余3756实现候选、2004测试/支持；其中Hepta目录481实现、571测试/支持。

默认链具有真实图片处理、音频封装、外部ModelClient和扩展安装。AppServer确实安装memory写入和imagegen扩展；这纠正“扩展registry为空就代表主程序没有安装”的推断。但包格式准备、外部模型成功、shadow receipt及预算字段不等于统一learned encoder或实测质量。已审HNMF/资格层仍需生产producer、消费、权重写入及后续重载证据；现有HCSN/有限CTMC研究训练不能直接泛化成原始四模态主链。

[HIA审阅](../hia_recovery_support_audit_v1/REPORT_ZH.md)区分固定源码与实际安装。已核core v9的整数/有界buffer语义及多个后端，当前该core缺少浮点张量、tanh/softmax、伴随和设备数值语义。HIA可先承接动作控制、预算、状态协议和整数执行，完整NDU训练仍需数值后端。编译等价不能代替学习后效用提高。原bf84的正常status/read再次报告job目录不存在，执行结果仍UNKNOWN，缺失原ProcessStart digest时不以HIA worker digest替代恢复身份。

## 8. Colab/Kaggle正常路线

[正常入口复核](../normal_compute_original_reconciliation_v1/RECOVERY_CONTRACT_ZH.md)已补齐实际0.1.7/v14激活版本，未混用旧0.1.6。原Colab提交键查询正常exit0，完整身份、原runner和私有输入协议一致；本地账本仍unknown、submit_attempts=1、cloud_execution_stopped=false、cancel_requested_at=null。该查询未刷新云端。随后原身份fresh status正常exit0、完整stdout1908字节，但内部仍unknown、cloud_observation=unavailable，refresh_error由历史FileNotFoundError变为IntegrityError；仍无停止收据、无产物、submit_attempts=1。错误更细原因尚未观察到。[新鲜状态原件](../normal_compute_original_reconciliation_v1/ROOT_FRESH_STATUS_NORMAL.json)。

Kaggle evaluate也正常exit0；三个已配置账户分别返回HTTP_ERROR、authenticated=false、ready=false。该信息说明此次正常资源查询未取得可用候选，不能据此断言凭据失效或资源已分配。没有新科学提交、账户轮换或借用registered adoption目标。

## 9. 继续闭合的具体条件

| 工作 | 下一项可核验结果 |
|---|---|
| 全90参数严格可行与排序 | 最终115个F32参数准确仿射到原72行特征、三角色/三profile完整有理包围 |
| 固定共享类全局最优性 | 新可行下界和保留共享约束的更紧上界，明确仍未为零的gap |
| F32/fine64实际部署 | 原baseline逐字通过，再取得72候选查询及完整7件正常结果 |
| 四模态训练主链 | 原始encoder输入、真实状态初值、generator消费、全局效用、权重更新/持久化/重载 |
| 停止与reset连续控制 | 与时间步一致的hazard、边界和价值状态，并与实际生成事件对齐 |
| HIA执行 | 当前catalog/工具/后端一致，实际正常终态；所需数值操作有明确实现 |
| 全仓审阅 | 继续未读文件与默认入口，而非把库存文件数计为已审 |
| 云端任务 | 原身份可恢复终态及完整产物，正常可用性通过后再派不同新研究 |

完成项按结果分批发布。失败、负排序和未知状态不删除，不把重复定时任务或延长单个实验当作研究推进。

