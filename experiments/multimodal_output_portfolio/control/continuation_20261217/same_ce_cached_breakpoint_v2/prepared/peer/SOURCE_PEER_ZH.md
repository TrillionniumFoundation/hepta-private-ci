# Cached breakpoint v2：独立全源码数学与接线审阅

最终 SOURCE 5669be05d043fa7e2dd25fa329e985b760b68ace（668行、34462 B、SHA256 4605f7f23d3e32d06192c4b87a1eb9a5d98c150ae66a2dbb88973d456f4d3d8e），INPUT 21464ac3129a2104e35fed9e26953054eee9aa2e。完整读初稿667行、修后全部3组5位置，并精确正反恢复；INPUT仅 sourceSHA 改变。当前科学 caller 范围无剩余静态数学／接口阻断。本 peer 尚不覆盖未交付的父 launcher，不代表新科学已运行。

## 1. 两项负审与修复

初稿7990fa 的三个 primal 点积把 split_matrix 已解析的二元项传给原三元项 sdot，第一次 baseline primal 即会解包失败。修后仅三处改为按 `(j, coefficient)` 用原 O.total/O.mul 累加，原算子与矩阵不改。此问题由本独审发现；没有执行旧稿来复现。

ROOT 另指出 operand/temp 位限应为资源 UNKNOWN。修后保留非 Fraction 类型 Rejected，把超过512位 operand 或2048位临时界改为 O.Limited；原 B.keep 的约分后512位检查仍在。精确delta为295ad5e6de8b440a37c85dca958845dddf83e567，原负记录独立保留，不将旧源码写成通过。

## 2. 原算子、输入与目标

固定3b017旧算子和e51区间核均只以非main模块名装载定义；caller未调用旧 main/run/admit/coefficients/core_call，也未调用 exp_negative/enclose/模型/codec。复用的是已审数学、逐列验证、固定JSON与出版定义；新模块显式绑定同一 B、264 DP cap、512位及输出限制，四则包装不改变数学值。

11件所需原件逐 bytes/SHA/Git 对旧actual原字核同。明确没有读取旧manifest全部13个成员。408保存区间按原chance组装360个conditional成本，使用原 center、固定677d及原95899的32κ；baseline partition两端原字有理相等，未重跑exp/log验证旧端点。

public每根14个E、feature每根29个E；均45变量、49个F。原 split_matrix 给出的feature别名、条件根质量1以及统一1/8范围保持，未来count≤10或strict-ratio新类未混入本次矩阵。

## 3. 查询、交点与全约束闭合

每次 O.propose_dual 内部确调用原 verify_dual_and_witness，完整验证45个原列、E/F乘子符号、原dual目标、P0 witness与modified目标相等。新 line 再核 A=c^-u、g=κ_m−Q_m、唯一固定活动行和 A+λg=D；未经完整验证和保存的结果不更新 best。

端点仅保留原极端D16 witness。g_L>0>g_H、λ_I=(A_H−A_L)/(g_L−g_H)及原bracket包含关系均用精确Fraction核；两旧线在λ_I精确同值V。新D>V触发内部错误；D<V才按g方向替换原端点；g=0单独验全部floor。重复点、无bracket、其它floor失败和32步耗尽都保持UNKNOWN而不推不可行。

D=V后使用θ=−g_H/(g_L−g_H)，混合全部45个occupancy，再按原E、minmass、alias及四quality行重算。close_root同时要求全部四floor、c^-primal=原dual、质量互补松弛及无既有valid bound高于新primal。λ0可行闭合不用强行要求某一floor等号。没有把局部count插值冒作相同路径law。

## 4. 可独立重验的记录

每个正常返回查询以共同分母、整数数值字典及原E/F索引无损保存完整dual，并保存45个分母512的极端occupancy坐标。public为63个乘子，feature为78个；最多47个不同整数值的结构界成立：public≤32非零minmass+8flow+5alias+λ/0，feature≤20非零minmass+5flow+20alias+λ/0。

查询先完成原列验证、编码和SEARCH保存，再更新best。entered/verified-and-saved/returned计量分开；中途资源停止的已进入但未完成查询不会被补写成完整证据。历史旧算子异常文案仍有“1264”，实际可执行MAX_DP_CALLS已覆盖为264，不能按旧文案扩大预算。

## 5. 位长、全局区间与UNKNOWN

caller四则前核Fraction类型及512位operand，临时二元算术保守界≤2048；原结果 B.keep仍核512。285/320/497是已声明域的结构断言，未用舍入规避。query记录超过7168 B明确走Limited，保留此前已验证状态。

aggregate将每根lo/hi相对S的分母因子作同一个lcm，核t≤2H、非任务根t=1，再构造8S∏t并核497位；闭合根的lo/hi来自同一mixture，未闭feasible只来自原baseline或已核极端候选，避免任意连续primal交叉分母。精确核聚合lower、upper及width都在此域。

每根L为valid dual，U为同原floor可行occupancy的c^+成本。未闭root不会把违反floor的trial拿作U。close强制使用本次闭合primal，因此all-closed时U−L确只剩保存exp系数外包宽度；并未把c^-最优当真exp精确最优。

成本只在aggregate除8一次；两域分别用 c0−log_upper(U) 与 c0−log_lower(L)。旧已实现NN下端只用于gain upper，另保未量化reward两侧2^-32误差。计数为一次log(2)+两个域四端，至多5次、480 terms；零新exp。e51既有4096位区间核防线保留，B的peak统计不冒称追踪其全部内部运算。

## 6. 有界执行与剩余载体范围

16个zero和16个final先纯保存数据核；两域各固定四任务，high65536一次、最多32交点，总entered≤264。所有新任务共用8M work、150 soft CPU、165 softwall、160/161 CPU内核限额、170中断与175自退出、AS256MiB。main clock含其后的预读／装载／验算／出版，不含此前stdlib导入；父进程180秒观察须另核，不能声称本source单独覆盖整个进程树。

20件声明cap总和4178398 B<4MiB。SEARCH上界264×7168+16×1024+1024=1909760 B<2MiB，其余有逐件和累计限制及完整回读。资源停止可保已验证prefix；输入/内部错误exit1，资源UNKNOWN可exit0，故不能只凭exit0宣布闭合或完整数值结果。

90项独立纯文本／JSON／原字身份／有限整数检查全部通过；没有AST、编译、导入候选、DP、exp/log、模型、H、CI或ref操作。源码、INPUT、原矩阵及旧actual均未由本审修改。后续父launcher的真实父子成本和返回记录待其冻结后独立补审。
