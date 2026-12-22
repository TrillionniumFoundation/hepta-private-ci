# Fixed C v3 聚合独立静态审阅

审阅范围：rog:/home/qian-qi/wsp0b80-neuron-fixedc-controller-v3-preparation/draft_review_v3 的三个完整文件，并与既有 v2 gate/controller_bound_entry 源对照。0模块执行，0实际305数据读取，0模型/DP/LP/拟合。

源 pins：bounded_aggregate.py 10927 B / 5c696ef9db412f0995930560e71a7869d9ea863596b79035bb4b53dd6f7512b2；aggregate.py 13205 B / c8e889551a424c610fe58441be1daf97bde3579797eb552746260db68133cd24；AGGREGATION_REVISION_V3_ZH.md 8806 B / 7d539220be0d209e717458f8f22ea07f7bf83e8c50e9bc6b6a0279b8194bee23。

结论：未发现这三个版本的算术或验收语义阻断项。这是静态审阅，不替代最终 source manifest 核验，不批准科学执行，不保证所有输入在预算内完成。

1. int前每个十进制分量4933位、整体9868字符；Fraction前分子及分母16384 bit并要求正分母。约分后整数与原输入完全相等保证规范性，负零、前导零、分母1的斜线及0/d均拒绝。最多14030所需字段位置与20000缓存上限相容；规范检查不依赖先str一个未知大分数。

2. 加法交叉乘积和的界max(Na+Db,Nb+Da)+1、分母Da+Db；除法Na+Db与Da+Nb；比较两交叉乘积，均在运算前检查。16384 bit输入/累计帽下32770 bit中间保守帽足够，约分不会扩大这些界。结果超累计帽即unsupported，不交换求和顺序或靠未来相消继续。

3. 每次解析/运算/record有预算检查；CPU采用整个进程time.process_time，到50秒停止新工作，仍受原60/61秒硬限。75秒从aggregate.main算起，不包含全部导入；外层90秒timeout仍必要。必需根解析/验收尚未完成时耗尽预算会失败。只有建立完整精确gate后，后续可选统计的UnsupportedAggregate才作为显示状态保留。

4. 原v2先要求all_optimal/all_audited/全部root_gate，再要求IID/OOD×两law×两baseline的平均增益严格正。v3重核规范有理数分子的逐根均值及CVaR符号、两law组合，并对每组要求非空、轴完整、每项非负。此时有限组均值>0等价于至少一个增量>0，因而新门与原门等价。缺根、不可行或负根均不能通过；没有把正负混合项的符号计数误当均值。

5. 原始逐根工件完整pins不变。可选均值/比例的公共分母超限只使该统计unsupported，不产生float近似；minimum独立有界比较。零控制调用比例单列not_applicable；零调用但负增益根明示无非负共同价格，负的非零调用price ceiling也保持负值。CVaR均值只是逐根CVaR均值，不是混合分布CVaR。

6. str前保守预留数字、字段及定义字节；3MiB可选池扣去必需元数据和256KiB结构余量。完整RESULT先编码并检查4MiB，再创建输出。软预留不保证硬终止前完成；正式stdout/CONTROLLER_END和durable终态仍必须检查。

7. 既有entry/global-seal审阅无新增问题：全20构造回执、完整305轴及全部候选字节先seal；UNKNOWN不等于完成，audit只在完整seal验证后读评价输入。本修订不改变科学CODE.zip或候选信息域。

最终freeze仍需逐项核以上hash及其它18份不变源，保留原v2。审阅人：hia_runtime_audit。
