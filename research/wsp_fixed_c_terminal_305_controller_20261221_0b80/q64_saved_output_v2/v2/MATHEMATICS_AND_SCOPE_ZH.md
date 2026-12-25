# 固定 C 已保存控制的 Q64 向下量化：只读资格草案

只分析已封存的305个候选与其原审计输出。当前未读取真实候选值、执行量化、运行新Actor/DP/LP或路径遍历。它不属于原305科学协议，不修改原候选。

## 保存字段和来源

construct的collection.rows保存mass、correct、fee、key、can_commit；solution.best保存eta、decisions、mean、eta_risk、lambda_value、dual、fractional_cells。own_baselines与own_risk_cap保存原E6/R3/C比较。原字由GLOBAL_SEAL及构造工件绑定。费用是canonical Fraction逐边累计，不把owner浮点累计字当相同。

令μ为终点到达质量、q为原提交方向正确率、f为累计费用、η为原选中阈值、τ=1−α=1/20。enabled cell有 a=μ(2q−1)，d=μ[q(f−1−η)+ +(1−q)(f+1−η)+ −(f−η)+]；disabled cell按原source置a=d=0。原solve_eta只在d>0且a>0项上做分数分配，故唯一0<x<1项必μ>0、enabled、a>0、d>0和λ=a/d>0。此为源码推导，后续仍需逐真实保存witness核验。

## 唯一预定规则及own保证

固定Q=2^64，k=floor(Qx)、x64=k/Q、ε=x−x64，全部用整数乘/整除及Fraction，禁止float、择b、择ceil、另择η或根据independent修改规则。x=0对应k=0；x=1对应k=Q，必须用显式全提交分支，不能把Q截断进64位word。全305原轴纳入，包括原质量门失败世界。

仅唯一分数项改变，精确mean64=mean−aε，eta_risk64=eta_risk−dε/τ=eta_risk−20dε。0≤ε<2^-64，故own固定η风险上界不升，真实CVaR≤eta_risk64≤原cap。这里只核上界，不把它称为新CVaR精确值，也不再生成PMF。对每个b∈{E6,R3}必须核原mean margin≥aε；零余量可被任意正损失破坏。各IID/OOD严格正均值只在全部逐根非负后用至少一项严格正证明，不形成跨世界巨公共分母。

## independent信息不足及可报告界

原audit仅保存最终chosen payoff、逐根统计等，没有保存independent逐cell到达分解。合并PMF不能唯一恢复改变cell的μ′、q′、d′；因此本事件不声称新independent精确均值/CVaR，也不为此重走原图。

在原审核已经验证的同固定C路径、同cell和同费用下，同币耦合只有该cell长度ε的U区间将提交改成STOP。两种支付相差±1，费用相同；总改变概率μ′ε≤ε。因此任意law都有 |Δmean|≤ε，每个η的hinge期望差≤ε；由统一函数差界，|ΔCVaRα|≤ε/τ=20ε。此界不要求independent参数进入构造。

量化记录先封存，再只读原independent均值/风险余量，报告是否分别≥ε、20ε。通过是充分保持条件；不通过只表示该界未能证明，不能当实际量化失败。ε=0时由完全相同策略复用原统计。不能用该报告反选量化方向、位数或只挑通过世界。

## 部署和费用边界

理想U必须均匀于0..Q−1，并在给定停止信息后与尚未兑现支付条件独立；U<k才提交。此事件不产生随机数、不执行HIA/native、不验证真实随机源。RNG/分支/状态表等实际新增价格未注册，不声称生产NDU；固定C终点控制仍增加程序容量，非196权重等价。
