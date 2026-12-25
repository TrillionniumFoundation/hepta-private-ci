# Mixed96 父端保存核验接线（源码）

本批在原 baseline-reuse 保存父核上作明确差异，不执行模型、AD、q+ 编译、exp/log、LP 或 sparse。原所有 trial 行/负项/物理数组/整数路径/MAC/原区间汇总仍逐项复核；新增两块参数和完整96维Armijo只消费保存值。

## 双参数字节及拷贝事件

e96_saved_roles.Checker独立核21角色的完整原身份和两个候选SHA。实际旧64字、新32字分别对应image_refiner_2_bias.npy与image_refiner_0_bias.npy；其余19角色必须与实际E96同STEP600模型完全相同。候选NPZ恰有两个member，<f8、形状(64,)/(32,)、全部有限，payload逐字等于已独立核验的候选字。不调用原仅识别一个bias的candidate_bytes。

读取和NPZ展开复用已经修正的baseline_io.Reads，使用本批较小独立帽：最多24档案/48 member；每档案不超过8192 B；实际输入字节帽24×8193=196632 B；展开返回字节帽24×(768+2×2061)=117360 B，包括每member的单字节EOF预留。read前预约、实际返回量、close主错/cleanup和未释放预约沿原实现记录；没有新IO框架。

所有成功role events按原10 witness、512行origin或hit、最后baseline恢复的真实顺序独立构造。它要求每次role都有按固定64→32顺序的两项attempted/returned/validated，phase_before与前一个角色一致，最终poisoned=false/phase=baseline；不是只看汇总数。完整origin是2069次role/4138次copy，hit是1045次role/2090次copy。两块copy payload总字节另为768×实际role数，不并入物理MAC。技术失败不进入成功父核；原child失败原件仍由原owner保存，不能伪造成功的角色序列。

## 完整96维斜率与原五门

e96_saved_reference.slope独立读取保存的full96实际signed root、directional root与四分之一阈值；三个有理数先通过原有界Work/read_record。它重新计算p/4，要求p>0和两根预测一致，再按相同登记操作路径与child decision_reference_observation的非时间账本比较。parent/child各自实际耗时与返回Fraction计数单列，不能认为保存复核免费。

父端不调用child assess来决定接受；e96_saved_rows继续用全512保存exact cheap均值、全部CE行和原区间减法独立构造五门。Armijo用实际root增益区间下端与这个完整96阈值比较。cheap false时CE/Armijo为None，CE行未执行；全cheap true才要求完整512 CE行和原逐行向外取整汇总。decision包含reference_parameter_dimension=96并作严格类型递归比较。mean与pointwise负项全部保留，不把三均值/五门当Pareto。

原saved_outputs.py中的fraction/interval/minus/over原函数保持原字节，由8行新router显式加载；collector仅一行将父检查路由到新文件。它的实际子进程wait、SIGTERM/后代回收、ECHILD、双端文件、原runtime/source首末及最后文件数量/字节/期限门不改。

## 同运行缓存和历史比较的边界

原baseline_saved与saved_hard_mac_arrays继续核实际origin完整物理数组、row key、同21角色/语义状态、hit来源、所有数组及count limbs、物理期望MAC窄恒等式和全叶绑定。原fixed表24项全qualified，因此完整搜索仍有3个origin；物理工作/refold计数公式不变。父端独立消费同104文件重新做原proof和新word verification，不能仅相信child给出的qualified。

旧缓存性能实验的16个candidate历史逐字相等检查被明确移除，因为本次两个参数块改变了candidate；既不复制旧历史数据，也不将缺失TRACE当已验证。输出historical_same_candidate_comparison_applicable=false。保留真实同运行baseline-origin验证。原外部USPS全部负结果不变、不进入参数选择。

## 失败记录、文件集合和费用

父端finally分别保存PARENT_BASELINE_RESULT、PARENT_MIXED_ROLE_RESULT与PARENT_MIXED_REFERENCE_RESULT。数组关闭/保存错误另列，primary不被cleanup覆盖；实际部分role/参考IO记录留在对应结果。完整返回仍由原collector实际H0、全部关流/身份和最后帽决定，各局部complete字段不是H终态替代。

原两个HISTORICAL_COMPARISON文件被两个PARENT_MIXED文件替换，父附加文件数保持10；child文件集合不新增，CANDIDATE_BIAS档案从一成员变为两成员。搜索控制独立复核同k-major/first-feasible以及两个候选SHA。有限表来源/全角色模型绑定均与新准入结果严格相等。

物理forward/CE/缓存计数仍沿原注册表；上游两批reverse明确4608+4608=9216，本轮0。每trial新增参考核验Book仍10秒/50k Fraction/200k操作/32768位上限；其余原父exact均值/区间算术仍按原作用域，不冒称全部Fraction新增统一计数。copy字节、压缩/读取、父端复核耗时与路径MAC独立报告。

本批没有新owner/实际运行。原3000秒、2GiB、CPU200、24trial与最终4GiB帽不变，最终装配/源码映射/输入104件及相应contract尚须由后继闭合。AST和字节作者不会执行这些函数；Root独占资格/科学/Git。
