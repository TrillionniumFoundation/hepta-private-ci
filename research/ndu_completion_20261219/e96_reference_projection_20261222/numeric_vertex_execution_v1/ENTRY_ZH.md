# 固定污染顶点：数值提案及原有理数包含核的薄入口

## 固定问题、原件与变化
本包继承原十件 INPUT_PLAN、512 ID、三个种子、96 坐标顺序、epsilon=1/512、eta=5、无穷范数单位盒及未来 s=t z/16、t=2^-k(k=0..7)。原2048约束和均匀根目标不变；不加 Bz=0、均值等式或L1限制。
旧 exact H1a2a8a6c9c0-d253-1db2b 位长失败全部保留，33504是被检查后拒绝的位长，不是成功返回。当前不重放其字典，也不提高32768上限。
唯一新提案依赖是已固定NumPy2.3.5，原runtime声明的4个NumPy文件、解释器/标准库/RNG清单仍首末完整核字节；不声称全部动态链接库或整个NumPy包均已逐文件封闭；没有SciPy/highspy安装或导入。数值线程环境先保存原值，再明确设五个固定键为1，作用域只本进程；不把环境变量当实际硬件线程证明。
直接复用原 execution_review_v2 的 ReadSet/Lines、origin准入、Calls保存/反读、LPOutput、bootstrap、Metadata、source/runtime和最终库存门。本包新增子类只适配新完整bounds组与数值费用，没有新owner或子进程。

## 两个独立阶段
qualification必须先由Root完整发布、单独签发，实际H0/持久确认/双EOF和全部保存结果通过后，Root才能另签actual；入口无自动派发。
固定10几何各运行2个数值提案+1个独立包含核，另6个返回边界及9个拒绝，共25结果、45 API。
20个正常数值提案、16个正常独立核；拒绝由1个专用callback、7个独立核输入拒绝和1个注册乘法越界组成。全局deadline/IO/真实费用cap不得被预期拒绝吞掉；拒绝后必须再过真实checkpoint。
额外弱hard案例H=(e1,-e1)、g=R=e2显示primary边界方向可核通过，即使strict_interior数值kappa为0；后者不能排除原弱hard问题。
实际固定每seed先uniform_root数值提案，再strict_interior数值提案，最后一次独立核：全三seed上限6数值API+3核验API，不看USPS，不重选参数。
仅已保存的 NumericalUnresolved 允许把该提案作为None并继续预先列明的下一API；这一范围包含数值轮数/pivot/浮点预约等局部未决。不会重试该调用，不把它记为零最优或不可行。
若出现全局时间、源/输入/runtime/字节、原有理cap或cleanup失败，立即停止，后继not_run；任一独立核未完成也停止。
实际 passed 仅表示三组有界分类完整结束。positive_seed_count、all_numeric_proposals_completed与各原失败分别输出；没有正见证也可完整报告“未证实”，不冒充方向成功。

## 保存、包含和界
每数值提案都先独占写JSON、flush/fsync/close，并由原Book全文SHA反读，独立核仅消费恢复对象。
核验器不调用NumPy或任何求解器：重新解压原gzip、重新解析完整2049行，对全部1536 H上界<=0、512 R下界>0、g下界>0及原无穷盒作严格有理包含门。
每项原分数乘以保存dyadic点后，使用精确整数floor/ceil到2^-160网格；没有把浮点容差带进准入。分母累积改成固定网格，以避免旧精确消元的位数增长。
非负dyadic lambda/nu给U=||g-H^T lambda+R^T nu||1的外向上界；L取已核见证的g下界。L>0和全部门成立才给严格参考见证，U-L是gap上界；只有相同精确L=U才声称闭集最优。
区间跨零、恰零hard被外包成跨零、数值容差内真违反、或数值停止，都不产生可行/不可行/驻点结论。零方向从来不是严格根改善。
primary若不合格而独立interior合格，固定2^-20网格只尝试一个预先定义的内点混合，重核全部原行；不合格则保留原已核interior。该选择不称均匀根最优。
每份CHECK保存header、完整选中1536 H bounds、512 R bounds与96 residual bounds到共享CHECK_PRODUCTS。无正见证时H/R组显式缺席，失败扫描的全部索引、极值与目标bounds仍在observation中；96 residual始终完整。
每份header固定同流起止位置与组大小，最终完整gzip的SHA来自最终MANIFEST；截断流或只保存header不算完整依据。

## 费用和有限上限
原每API700m注册scalar上限、输入16384bit、检查32768bit均不变。独立核最多3遍完整扫描+一次稀疏dual，614784 interval products、少于4m注册scalar；新整数shift/divmod另记，不冒充所有Python整数/GCD工作。
每次完整扫描包含2048约束及g，共196704 coordinate products，五次注册scalar每项，共983520。原589824是旧exact dot口径，不能拿来替代新bounds工作。
数值每API另预先持久预约2,000,000,000 dense element上界，至多4096 pivot、32轮、256 active。内部事件在API产物完整保留，不能把它们与整API预约重复相加为费用。它们不是测得FLOPs。
核心METHOD第2节“每轮最多四条”的准确作用域是每组最多四条；代码逐五组处理，一轮可能加入多组。原冻结文字不覆盖，以本处勘误明确。
数值转换的exact_work、独立Bounds的Arithmetic、directed整数和浮点预约分列；失败/溢出也保留attempted/returned，不把检查后拒绝的位长当成功返回。
十输入两遍正常122925428B，原硬帽128MiB/32读/32MiB每文件保持。固定实际最多9个独立gzip replay，继承12流硬帽；每流返回128MiB加最多1B EOF，单行1MiB。原压缩SHA完整核，解压内部工作不伪称已计返回量。
原Book512MiB/4000读、bootstrap13132B+失败哨兵2B、184MiB data+8MiB metadata、单JSON8MiB、单文件64MiB、最终192MiB/64件均保持。资格完整56件，实际完整19件。
输出CHECK_PRODUCTS raw仍256MiB，普通事件raw32MiB。所有实际bytes/原首错/close错误及finally计时都沿原入口保留；强杀后不保证完成写盘，真实H终态不可由RESULT替代。
qualification H300s/1GiB/CPU100、work240/final280；actual H900s/4GiB/CPU100、work840/final880。最终库存、stdout flush后继续核同一截止；迟到错误仍真实非零。
本包0模型、AD、NPZ、候选字形成、端点评价、Native、Git、网络或科学dispatch。完成参考见证仍须实际binary64八步与原五门；零hard裕量不能保证任何有限步。当前有限输入污染域不能外推全状态递归NDU或未暴露数据。
