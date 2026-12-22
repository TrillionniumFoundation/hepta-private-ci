# Native226 保存轨迹解释协议 V1

这是 root 已授权的纯保存数据分析。唯一源是已经完整封存的 native226 结果包（PACKAGE_MANIFEST SHA d546ff42c530da6efdc76a4c13425e8c3ec4cfce760300b9019dbe0128c6c97e）。所有32样本、全部80步与两模型均纳入；不生成目标、不重跑模型、不读取额外数据、不改参数、不选样本。

1. 原样报告32对保存CE、正确性、argmax变化；均值改善不代表每例不退步。
2. 读取完整保存状态/控制/实时23列，计算逐时刻upper boundary差、drive差、49维原生人口L1差及23列最大差。计数为2560条时刻记录、501760个人口分量绝对差、235520个live-feature绝对差。它们是保存native浮点状态的后验描述，不是收缩或反事实单Cell贡献。
3. 核对每组初始pre-step四upper×23列原字组数。只描述这32样本的实际起始观察，不把样本ID、target或future加入特征。
4. 从固定原166读出权重构造 z*=bias+W*phi。对两模型、32例、10logits、8features，使用Fraction精确读取每个binary64，完成5120个有理readout乘积。保存原生logit与精确理想读出的舍入缺陷rho；确切关系为 delta_z=W*delta_phi+rho_new-rho_old。不再求解SSE或重验KKT。
5. 对保存的logits作64次softmax/logsumexp描述性计算（640exp）。令A(z)=logsumexp(z)、p=softmax(z)、d=z_new-z_old，则实数恒等式：
   delta_CE = (p-e_label) dot d + KL(p_old || p_new)
   KL = A(z_new)-A(z_old)-p dot d >= 0。
   记录一阶项及曲率项，并与保存的native CE差核对。固定binary64诊断容差5e-13；它不提供libm区间证明、不重写native CE，也不允许重新选择候选。已知标签只用来解释保存损失，不作新feature/目标。
6. 对真实CE函数，读出舍入引起的两端损失差扰动至多2*(||rho_old||infinity+||rho_new||infinity)。此界可由保存有理数精确给出，但不含native exp/log舍入，也不代表模型总体误差界。
7. 后续结论明确区分同一训练面板、未验证的新输入、各旧任务保护及尚不存在的匹配226参数BP比较。输出之后不再调参数或重跑任何forward。

分析单独create-only目录，CPU30秒/wall30秒/AS512MiB，外层45秒，输出总上限4MiB。失败保留，不改容差重试。保存全部32例、320个精确readout条目和2560条动态差；输出仅派生量，不复制原20MB数组。实际CPU/wall及模型调用0单独记录。
