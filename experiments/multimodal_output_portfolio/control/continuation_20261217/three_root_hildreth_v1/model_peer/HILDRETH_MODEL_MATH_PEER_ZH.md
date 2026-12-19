# Pair-dual 方法与模型独立静态审阅
结论：在下列方法／模型范围内，未发现剩余数学或源码静态阻断。此结论不是整套运行准入、QP收敛保证或实际F32成功记录。
固定模型 b004898b17f7009d9dc299ac0dde498530b3bf6e：648行、33294B，SHA256 98c4fe96963c4080cf0f8707a786ec8b1c9df44cc49b03a02213977ba4241943。
方法 ec9095ef7f352e01007e719779e79dc46d6b1737：75行、10665B，SHA256 5ca539b4defae9829025654b7fa617bd2dc16a93b2213abb40ce441b14aee684。
完整九替换 957b039c466a19402790d08e73f0ca9871d3834c 正反逐字恢复原模型51e8c4b80df465cacc44ff2edecbdcd6e32762f7。新648行与方法75行全文已读；原冻结codec和旧worker只复核本次必要接口；最终整包8edd16e65b89f1fd09bf3d08b315070252776c0c、29行合同7c339c727988b2bb7986da9f9bb0f18b460eff37和128行微例5ae228799abf48730841e4136f9bb4c362843542已全文读取。
审阅只使用Git原件、纯文本／JSON／hash与手工代数，0 AST、0候选导入／运行、0新优化或数值试验、0 H、0 ref变更。

## 1. 原空间符号与两行实现
1. 记center=S、work=B、x=B−S、residual=v。源码初始化x=v=λ=0；soft参数在[-4,4]，故0属于edit box [−4−S,4−S]。
2. 分裂dual为 λ·b−½||Aᵀλ−v||²−h_box(v)，λ≥0；理想实数关系是work−center+residual=Aᵀλ。
3. 当前deficit=β−A_jB=b_j−A_jx。两rhs加回G·oldλ，恰为b_J−A_J(x−A_Jᵀoldλ_J)；没有把旧block重复加进新乘子。
4. 互反法向量为(a−b)⊗z及(b−a)⊗z2，故G12=−2 z·z2，更新token行Δλ1 z−Δλ2 z2，rival行相反，源码符号一致。
5. first_y=work+residual+change=S+Aᵀλ_new；对绝对参数clamp[-4,4]等价对edit box投影。v_new=first_y−first恢复不变量。
6. block只触两个token行；其余行的λ合力未变，且此前已满足对应box坐标最优条件，故只更新两行box残差在精确实数模型下等价。
7. 不再执行无记忆radial rescale；R8只在原实际F32终检强制，未假称生成轨迹始终在球内。

## 2. NNQP 与退化分支
8. SPD情形归一化rho和det=(1−rho)(1+rho)正确；内点公式、两条非负边解、原点覆盖二维NNQP最小值，另加入当前可行oldλ不改变精确最小值。
9. F64 score用fsum汇总五项，过滤非有限项；它仍是浮点比较。当前点被纳入只能说明所比较的F64分数不更坏，不能证明真实dual每步严格上升。
10. det≤2^-40、非有限或非法输入返回None；在本模型中转单坐标Hildreth。奇异可行face和奇异矛盾都不被误标为Farkas或不可行。
11. 实际g11/g22来自两倍17维增广范数，已核有限且2≤gii≤34；独立helper不宜被解释为任意尺度浮点矩阵的精确求解器。
12. 原近反向例G=[[1,−1],[−1,17/16]],b=(1/16,1/16)的手工解α=(33/16,2)、x=(1/16,1/2)正确。两margin均为1/16，½||x||²=65/512。
13. 最终微例9条记录／11次helper调用已全文静读：五个手算SPD KKT点、旧λ去除、非pair active λ下降、box记忆、奇异／非法输入。helper全文与本模型同字，SHA78031cfa17bab1aa9904e489abf26035cf717ec03f84734c2551a6d4ba97ba23；预期分数和补条件可手工核，本peer未运行微例。

## 3. 持久共享乘子与完整合法竞争集
14. 每个原group只有一个以rival索引的λ字典；重叠pair读写同一表，没有为不同pair复制相互矛盾的λ。
15. 伙伴必须同slot、target等于当前rival，且反向target也是其合法竞争者；最近特征距离和group索引仅决定有限访问顺序。
16. 每次访问对该group所有合法rival计算deficit。λ>0使用abs(deficit)，故负梯度可向下修正；λ=0只响应正deficit。
17. 单坐标手例a=1,b=1、oldλ=2、x=2得到λ_new=1。该例直接区分新实现与只处理正违约的旧投影。
18. 带旧λ例取第12项G/b、oldλ=(1,1/2)、x=(1/2,1/8)，两rhs仍恰等于(1/16,1/16)；不先去旧贡献会得到不同问题。
19. active支持至多每个有变block增加两项；23616次group访问给47232支持上界。每个SPD比较至多五候选，故至多118080次候选分数比较。
20. group访问数与constraints_scanned只计完整rival separation，不代表全部浮点操作；partner额外dot、box和最终重构均由实际CPU／wall记账。
21. stationary_complete_sweep不等于精确KKT或全局最小范数；浮点Q平手可能返回old点。源码没有据该标签绕过末端真实F32门，也未宣称最优。

## 4. 重构、诊断与最终接受门
22. 所有持久λ按固定group/rival顺序重构Aᵀλ；原target行加和、rival行index_add减和，方向正确。输入rival不等于target，两个写入行不别名。
23. 漂移核对work−center+residual−rebuilt，超过2^-32(1+max|rebuilt|)则有限拒绝；通过后从clip(center+rebuilt)生成最终参数。
24. 该相对漂移门是数值诊断，不是对所有margin的严格误差上界；在大乘子／抵消情形不能把它单独当可行性证明。
25. boxed_dual_f64_point等于浮点版本 λb+½||clip(y)||²−y·clip(y)。这里只存support hash、不存所有λ原值，不能从该hash独立重建严格dual下界。
26. multiplier_values_saved=false、dual_lower_bound_certified=false、exact_floating_dual_invariant_claimed=false均准确保留；未以该浮点值>32判R8不可行。
27. 从combined构造开始到repair返回的整个旧终检正文逐字不变：F32转换、全部text参数finite/box、25×257×17词精确R8、其余39槽和非文本参数原字、fresh initial同值、24实际head与66027合法rival和真实UTF8 target逐字核。
28. R8相对本次soft候选S，不是相对先前已接受checkpoint的总proposal半径。原soft STEP1/8仍存在，total_proposal_norm_certified=false保留。
29. head0只改有限25槽；根三视图通过不推广为反馈后全部状态可行。57/73路径结论仍需原target-free decoder／完整字节和树条件；最终CE∧四模态门独立不变。
30. 局部budget、退化、重构失败或实际F32不通过都返回未修改soft候选；共享外层deadline和未分类Torch异常继续原失败出口，不能概括成所有异常都软回退。

## 5. 计量与工件范围
31. 4 CPU秒／8 wall秒从setup开始计入，64扫／369组／66027竞争者原界保留。checkpoint在group及重构边界协作检查，非硬抢占4秒；末端probe/精确F32核计入原repair/外层600秒。
32. 最终重构也在同一局部窗，允许已做完64扫但重构耗尽后fallback；不存在额外求解预算。
33. 完整新information静态键、所有直接写键、14 counters、16 gradient blocks及原两checkpoint SHA的compact JSON联合shape上界为28499B，距32768B余4269B。
34. 该纯数据投影用48 probe行、每payload≤63B、85字符signed margin、98字符平方范数、25槽，互斥成功／失败字段也同时计；不是实际proposal或模型运行结果。
35. 本28499B投影以模型字段及原两checkpoint SHA、compact JSON为范围；作者最终整包另保更宽的28665B并集（余4103B）。该作者上界和完整新worker918b／parent21d8／96MiB总计划由repo_audit_v2独审，本peer未冒领其逐字段或生命周期覆盖。
36. 已读旧c6eb worker要求旧schema和halfspace_updates，不能直接与本模型混配。最终8edd整包已提供新worker918b9ac785932df0dc97e65e075d972037c5792b、parent21d8a51d85ecda8c7c1d9ee8e6c6b8da1aa886ab及closure；其运行接线仍以另一独立peer和ROOT原件核对为准。

## 6. 结论与保留
37. 本轮没有要求修改b004算法；方法中的必要半径数字、最近pair数据仅为已有特定joint soft诊断来源，未在本peer重算，也不能外推所有新round。
38. 有限greedy访问、阈值fallback、F64舍入和4/8秒窗没有收敛／可行发现保证；最终试验可全fallback，不能据此判完整不等式域不可行。
39. 本peer仅封方法／模型、微例静态数学和上述单proposal形状范围。微例尚未执行；worker、parent、normal请求、实际收益与原件接收均不因此获得执行或成功状态。
