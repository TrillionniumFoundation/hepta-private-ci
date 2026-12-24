# 固定 3×32 稀疏零空间构造与独立等式核验（SOURCE ONLY）

## 输入与唯一选择规则
只接受显式有理文档 {schema,B,b0}；B恰3×32、b0恰32。每个数为最简[num,den]整数对、den>0，拒绝bool、float、非最简或超4096 bit输入。本包没有文件读取、模型、NPZ、网络、进程、随机数或自动执行入口；不消费任何真实E96输出。
solve(document)按j=0..31贪心取首个独立列集I，再在B[:,I]按行0..2取首个独立行集J；零秩自然得到空I/J。固定矩阵A=B[J,I]一次求逆，用同一逆计算全部32列c_j。逐列保存tau=b0_j−b0_I·c_j、M=max(1,||c_j||∞)、gamma=|tau|/M；只在严格更大时更新best，故同gamma保留最小j。
正gamma时保存z=sign(tau)(e_j−sum_i c_i e_i)/M，完整核Bz=0、root=gamma>0、norm∞=1、support≤rankB+1。三约束都按非减方向给定，本包不猜变量单位或行语义。
全部tau为0时返回complete=true/status=inconclusive，并保存lambda使lambda^T B=b0^T。它只确认当前零空间方法没有正方向；绝不写Gamma=0、无全局增益或实际模型接受。预算耗尽返回complete=false/status=incomplete；输入拒绝或内部错误另外标记，partial与首错保留。

## 完整保存证书
certificate包含rank、I/J、A的逆、三行在J行基上的坐标、row_span_lambda、全部32个j/c/tau/M/gamma、唯一selected_j、完整32维z、3维Bz、root/norm/support/gamma及范围标记。basis列也保存其单位c和零tau。rank0/b0=0有单独诚实inconclusive输出。
没有输出一个已采用模型或F64参数步。本构造的gamma只给固定参考问题下界；不同参数块盒界、严格裕量、储存F64误差和实际五门仍是后继工作。Gamma_determined=false表示没有求出完整Gamma值；positive证书可按原定理给Gamma>=gamma>0。

## 独立checker不再求rank/LP
check(document,saved)只导入共同的计费有理原语，不导入构造器、不做消元。先核A*saved_inverse=I，全部B_I c_j=B_j，再核c_j[k]=0（当I[k]>j）。可逆子块证明这些列独立，完整分解给rank上界，零系数证明每个非基列早已由其之前的基列张成；故同时证明rank与原序列基。
对行同理：保存d_i满足d_i A=B[i,I]，J[k]>i时d_i[k]=0，独立核原序行基。它再核完整tau/M/gamma、最大值/最小j规则、规范化方向和全Bz/root/norm/support。零秩时全列等式直接要求B=0；inconclusive时另核完整lambda^T B=b0^T。
checker验证数学证书和自己的费用，不声称独立验证构造器的历史耗时/费用；constructor_cost_verified明确false。失败不重跑求解器。

## 显式计费与资源提案
每个模块的一个API调用各有独立Book：最多50000次Fraction构造/算术尝试，故成功返回数也≤50000；200000注册操作；输入与所有成功Fraction返回的num/den各≤4096 bit；10 s cooperative期限。预算不加入任何已冻结E96请求。
所有Fraction构造、+、−、×、÷、取负、abs都经Book；先计attempt，实际返回后计return并更新最大num/den bit，超限返回仍计入观测后停止。每个有理运算/比较前后检查单调时钟；shape/语义检查、编码、basis向量和inverse pivot也分别登记。report保存各kind、总操作、attempt/return、最大位数、checkpoint数、实际elapsed和首错。
注册操作不是Python字节码、CPU指令、GCD内部步骤或完整bit complexity。输入/结果整数最高4096 bit；乘法与Fraction规范化内部临时整数不冒充已逐项计费。循环维度均由3×32及已核证书固定，实际总wall/CPU须由未来Root任务另计。
独立提案为单输入solve+check外层30 s / 128MiB / CPU100，调用者输入与两结果合计≤4MiB。该外层只是待Root冻结的资源提案，本包不创建owner/runner/H请求，也没有已运行预算事实。7个手算输入的任何批量资格须另定总预算，不能套单输入30 s。

## 失败与未执行范围
异常保留first_error及已完成列，预算/时间未知不能改写inconclusive。零空间不存在正方向也不能跳过后续Gamma方法。证书保存格式、实际H日志/EOF、进程清理由未来Root选定的已有正常入口承担，本包没有伪造这些回执。
MANUAL_EXAMPLES.json只含7个事前字面输入与手算预期；MANUAL_EXPECTED_ZH说明推导和拒绝对照，没有自动运行。源码未import、未AST、未求rank、未解LP、未执行资格、模型或新梯度。
