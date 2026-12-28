# 两个保存 owner 的严格值桥：独立源码审阅

## 结论和身份

**V1 保持 HOLD；V1R1 在声明的有限 word-real 数学及源码范围内 ADMIT。** V1 把普通 Python float 送入仅允许显式词／整数的 canonical_json，数学即使成功也无法正常封口。V1R1 将五个计时／CPU 测量值保全为 binary64 little-endian Word，关闭了这项确定阻断；严格数值类型门没有放宽。没有执行候选导入、区间 primitive、measurement_word、原输入扫描器、模型或实际 reader。本报告不是数值资格收据。

V1 MF 为 4,215 B / 45305736dcf10baedb70b63cf527d4c3240f5bf95c1347cb6cf4edf97cb40996；V1R1 MF 为 5,285 B / ddd9f6a2c5014f9c4c8de708ad7a85e64fa4042093d4f0416254fb27c9b12f4b。已完整核 V1 的26 payload／27 ZIP成员及 V1R1 的32 payload／33 ZIP成员：完整原字、SHA、ZIP namespace／CRC／EOF、磁盘／source packet同字。两版各15 Python仅AST／compile通过。精确差分是README、profile唯一key、run_once、RUN_BINDING.template；22旧payload原字不变，6新增revision文件保留旧包和修复证据。

九运行模块、理论、协议、资源、input pins及模板已全文审。包内原 model／protocol／experiment／records／normalized_log_ce、光滑参照证明与域补充也已全文核对。细粒度pins、完整ZIP清单和实际元数据验证见STATIC_REVIEW.json与SOURCE_METADATA_TOOL.original.json。

## 1. 有限参考问题与原程序的区别

固定选择仅为raw_aware初始owner和第16次固定更新后owner，原48个even-parity训练contexts。没有选择evaluation、coarse、schedule或DP，也不根据将来结果更换输入。

115参数词、22特征词和LOW／SPAN／ETA／KAPPA／PRICE都解释为原binary64字的精确实数。线性系数a明确为源表达式1.0+RHO的RN-even binary64值：word(RN64(1+rho_word))。coefficient_data保留rho、未舍入有理值、推导a词及其精确差；未冒称a来自独立typed capture。

J的Stop／leaf gross取原forward保存的float(g)词；continuation先三次逆后扣PRICE_word，节点动作CE后再扣actor PRICE_word，warmup_n×PRICE_word在整棵行递归外扣。H使用原hard-net保存词，原Fraction gross／fee／net和word-minus-Fraction分列；H不另重复扣费。两者最后以eta4按原48行等权context CE聚合。

新affine／sigmoid／CE／三次逆是实数函数的区间包含；原程序是机器运算和64次二分。reference_minus_original_machine_point仅为已定义有限参考值与一个保存机器词的差，不能外推全IEEE图、梯度误差、任意owner或Armijo认证。

## 2. 原始数据和实际owner的准入

load_inputs按八原件bytes／SHA准入，并计划全扫22,294,597 B stream：11,084帧的offset／完整SHA／typed词分区／backward receipt、5,537唯一请求返回闭合及concat raw SHA／EOF。此次只审源码，没有执行该扫描。

原FD endpoint也使用phase=initial；新reader还要求parameter_original对应真正actor.initial_owner的record_id，以及parameter_field、row_original、context完整顺序，因此不会仅凭phase误纳FD点。step_index15的update.after通过实际receipt选入。两组各48forward、48metrics、两类context；共同顺序必须覆盖唯一固定48行。492个选定frame静态分解为96个row请求返回、协议／owner4、forward192、metrics192、context8。

graph_input核21节点／576原词／固定preorder和offset，核±1输入／row身份、保存公开identity-task目标、4字节payload与exact gross算术关系；不重新量化。特征按原raw和公式核词。两owner的state／feature／terminal／fee必须同字；保存probability／log-probability仅留在原frame，不能替代新参考law。

H路径law由当前owner在5决策节点的严格sigmoid／normalized prior形成，完整21终止路径乘积全部保存。实数mass=1，但区间numerator和denominator两路仍保留。费用Fraction门为原(warmup+refinements+actor_calls)/2000；不会把已付prefix穿入子三次逆或重扣。

## 3. 共同域和三次逆

准入核每节点gross_word∈[49/100,1]，raw∈[-1,1]且与输入同号，并核payload／Fraction／word对应。原refine从零出发的可达闭包是应用前提，任意raw盒不能替代它。系数门为a≥209/200、0≤kappa≤1/32、a+kappa≤11/10、0≤P≤1/1000。

在[0,1]，F严格递增且F逆(v)≥(10/11)v；normalized CE位于动作最小／最大值之间。因此双步最小节点值至少(49/100)(10/11)^2−(2/1000)(1+10/11)>0，上界≤1。每次与[0,1]相交有独立实数域依据，不是观察点clip。根外warmup不进入子inverse。

inverse要求a、kappa在2^-192网格为精确点。对rhs两个端点各固定192步，从[0,S]二分，整数a_I M S^2+kappa_I M^3−R S^3正是F(M/S)−R/S乘S^4。保留192分支位、最终两端与精确差分分子，检查fl≤0≤fh且hi−lo≤1。低rhs根下界和高rhs根上界组合正确，包括rhs=0／1端点。

## 4. 区间primitive的包含性

加减、乘法四角积、正分母除法四角比、整数除法均正确外舍入；负scale交换端点。word解码及RN-even转换覆盖normal／subnormal，并以显式bit门拒绝overflow。没有libm／Decimal值充当严格参考。

exp包含常数项及j=1…128正项。t=|x|/64≤1，第129项之后的相邻比≤1/130，故余项≤(130/129)×next_term。代码用逐步外舍入next_term.hi计算向上tail，包含累计截断；再六次外舍入平方，负x用正倒数，区间输入取单调两端包络。完整t／partial／末项／next／tail／base／六次平方均进入trace。

log由bit_length精确选择k，mantissa外包；atanh级数j=0…127循环后的power为t^257，余项上界2t^257/[257(1−t^2)]。代码使用power.hi和正的1−t.hi^2下界；ln2用同源t=1/3、同128项，仅初始化一次。k<0经scale交换端点。两个单调endpoint合成完整区间。未见确定的符号、尾指标或累计外舍入缺口。

exp域±64、log域[2^-128,2^128]、endpoint384bit／中间整数4096bit是拒绝门；失败不扩大precision／项数，不删返回。本审阅未执行这些primitive，也不声称实际值门已通过。

## 5. 完整矩阵、保全及接受门

独立静态计数：96rows×21=2016nodes；5decision/row共480。每decision有5sigmoid、5logit、5action exp，共7200interval；48table另1008，4context另192，合8400interval／16800endpoint。每row的CE及H共12log，96row与4context合1160interval／2320endpoint。每row20cubic，合1920interval及双端各192步，共737280步。ln2一次。顶层1admission+1ln2+48table+96row+4context+1comparison=151calls／302records。

durable单位是完整admission／table／row／context／comparison。内部primitive trace在有界内存积累，不声称各自独立fsync。完整request先保存；return+trace的create-only写、文件／目录fsync、全字读回先于ACK。可捕获异常保留已完成trace及pending；写盘／资源／不可捕获deadline失败只能保已有前缀，不能补造缺失返回。

MATRIX_RETURN先于最终计数断言保存。成功要求数学无异常、closing_errors空、matrix已返回、journal完整回读通过、唯一archive完整SHA／CRC／EOF通过。改善或floor的阴性／inconclusive不算执行失败，也不自动重跑。verify_saved的声明正确限于保存结构／计数／原字检查，未冒称自己重证所有区间。

严格接受门仅J_after.lo>J_initial.hi且H_after.lo≥H_initial.hi。反向分离可证门不满足，其余inconclusive；没有梯度包络就不能认证Armijo。

## 6. V1R1修复和执行前条件

五处measurement_word调用对应math_wall、closing_deadline_offset、user/system CPU、receipt elapsed。struct.pack('<d')保存原测量词，Word拒绝非有限；没有放开canonical_json，也没有把计时测量当严格数值区间。精确差分已独立逐字重建核同，原数学五模块／journal／reader完全不变。

原480数学／60关闭／540总wall，CPU500/540、AS512MiB、起跑free512MiB不变。关闭统一min(entry+540,math_end+60)，到期直接os._exit(124)，无ZIP unwind宽限。records80／evidence96／archive112MiB是保守上限与失败门，不是实际耗用或完成承诺；112MiB不能冒充旧art32／art96合法契约。

模板默认普通脚本目录导入。如果root选-I，必须显式把已核source目录加入导入路径，不能导入stdlib同名profile。root已说明会用显式bootstrap；该外部执行控件仍须由root实际绑定，未在本次作者源内执行。

run_once仍有finally内return。Python3.14可能给SyntaxWarning，须保留原stderr，不能静默屏蔽。当前合同未声明零stderr门，因此本报告不凭该警告添加新HOLD，也不冒称3.14实际运行已通过。根已明确接受原字保留warning；异常与退出仍按实际receipt／normal如实记录。

## 7. 最终适用范围

源码准入覆盖两个保存owner、固定48训练行、21节点／21路径、同来源偏好／费用／law、固定严格算术与保全合同。实际区间结果、改善门、机器全图误差、梯度、全局优化、自然任务泛化、其他深度／状态域、云profile资格均未由本报告证明。原V1 HOLD、本次V1R1源码准入、后续唯一实际数值评估必须分列。
