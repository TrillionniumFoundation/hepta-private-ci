# 保存工件因果诊断草案（未执行）

状态：仅静态方案；必须先冻结完整源码、输入身份与资源合同并获根审阅。完成比较 Git 为 ee71992b317f7af6de27b6fd554d91e5303804c3，完整包 SHA256 0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641。七参数 seal 6b5bdd12dec92c9bec8534f46bcd162752eacc490dbcaf3852fdf71ede68671f；不改变任何候选、阈值、预算或世界。

## 问题与固定范围

覆盖原 305 世界、134211 状态、七臂，按 development177 / previous_validation64 / new_confirmation64 原分组单列。只读已保存 H48、OUT0、TARGET、TAIL8、动作、own-C 全最优集合/Q/V、两 law 的既有 value、完整 PMF、firsthit、occupancy 和 C regret。0 Actor、0 hidden/head重建、0 tanh/sigmoid、0 fit、0优化器、0新world、0新的策略DP/PMF。所有结果为已曝光数据上的诊断，不能改变七臂拒绝决定。

## A. 同状态误差与动作排序

逐字核原 manifests 和 seals；保存 F64 word 解码为精确 dyadic Fraction。Q1–Q3 的逐行平方残差以既有封存 TARGET 的 F64 字为参照，因而是有界 dyadic 算术；belief logit 同样对比 TARGET 第4列。own-C exact Q 仅用于全最优集合/已保存 regret 和每状态 target 舍入差的比较，不对所有 exact Q 平方差作巨型公分母求和。实际终点 Q4/Q5 另对比 teacher对应Q，不能把logit误差直接称作终点价值误差。保留 legal mask、canonical first-legal tie 规则和完整最优动作集合。

为每臂统计：选中动作是否在 teacher全最优集合；父与候选选择margin；同状态 teacher regret；Q残差的符号、绝对值及平方和；从parent到candidate的选中/原选中 pairwise margin变化。每world先报计数和精确 dyadic 残差和，再按原分组汇总计数与明确标识的F64显示均值；不会把这个显示均值称作新的精确聚合目标。所有exact身份按world检查，不把305个复杂分母强制合并。明确这些诊断统计不是重新定义原拟合F目标。按固定类别拆分 STOP、SUBMIT4/5、CONTINUE1/2/3；只作保存值比较，不组合出新策略。

## B. 首个分歧与收益差的精确核对

现有 complete PMF 的 firsthit 是以候选动作相对 E6 的 changed set 定义。它只用于 E6 比较，绝不能直接拿来对 R3 作first-divergence证书。对每世界/臂/law核对：Delta V(root) = sum_s firsthit(s) [V_candidate(s) − V_E6(s)]。分别使用既有 legacy 与 canonical value数组，首分歧概率沿同一冻结转移核。此步骤只对保存概率和保存价值做有理数乘加，不再传播图或重算DP。

按首分歧动作类型报告正/负贡献，区分终点标签翻转、终点变继续、继续变终点、继续动作之间切换。首分歧条件价值包含其后的整个候选策略，不能把该总差全部归因于那一个即时动作。固定列出贡献最负的20个完整见证，作为审计例证而非后续拟合或挑选候选。

## C. Own-C regret 与风险暴露

复用已保存的候选 C_REGRET total/terminal/continuation，核对其固定语义。对 E6/R3 仅用已保存 parent occupancy、动作、teacher Q/V构成同一占用加权 regret 和，核对 V_C(root)−V_parent(root)，无需重新评价策略。由此分解 candidate-parent 根差的 terminal/continuation regret变化。只在own-C=learned已逐字绑定的图上使用此最优性结论；independent law不借用own-C最优性。

CVaR只引用既有完整支付PMF和风险结果，并报告首分歧/占用与坏风险世界的共同出现。CVaR非线性，不伪造按状态可加的CVaR归因；不新增价格或lambda。

## D. 可证明的表示边界与不能推出的结论

可做精确别名检查：对实际保存的 H48 原字及相同合法掩码分组。如果源码确认六Q仅由该h、固定参数和固定读出规则决定，则相同输入组若存在不相交的teacher最优动作集合，构成任何该确定性末层都无法同时teacher-optimal的有限见证。若六Q还依赖额外动态量，必须将其原字加入key或停止该证书。未发现冲突不能证明类可表示。

保存QP已有近最优性证书，足以排除当前存储目标的明显求解未收敛。其正残差/正目标本身不能证明不存在更好的同形状策略；正则项和浮点Gram还禁止把它直接当原实数行SSE的下界。此诊断不做新秩分解/线性求解/LP，不声称整个固定核心类或NDU目标不可能改善。

## 执行准备与资源草案

先准备 stdlib-only 只读脚本、逐项输入manifest和源码hash；不得导入模型类、NumPy或旧evaluate模块。逐world流式读入，不同时展开所有Fraction数组。建议单CPU、nice15、512MiB、90 CPU / 120 wall、每文件8MiB、输出总128MiB写前预扣；具体上限须经源码审计确认后冻结，一次事件、失败原样保留。所有缺失/身份变化/firsthit恒等式失败均中止而不放宽容差。对非dyadic Fraction的分子/分母设置预先固定65536-bit上限，并在乘加前按操作数位数保守拒绝溢出合同；超限明示unsupported，不改浮点近似追通过。

优先核已有可控 Colab/Kaggle CPU 会话。此诊断无BLAS或原@重建，不再以旧NumPy epoch为排除云的理由；若既有云路由不能正规取得或转移工件不适用，再使用已有ROG私有/home目录并单列原因和profile。准备/传输/诊断成本与之前46.516s续接科学事件分开。

本草案未运行数据计算，也没有启动或生成新实验数据。

## v2草案差异

仅收紧诊断算术，不执行数据计算：残差平方聚合使用已保存的F64 target；own-C exact Q只保留逐状态比较/现有精确证书用途。跨world汇总使用清楚标识的显示均值，精确因果身份限定逐world。增加大整数位数边界，避免因exact Q分母混合引起无界资源。原v1草案原样保留。
