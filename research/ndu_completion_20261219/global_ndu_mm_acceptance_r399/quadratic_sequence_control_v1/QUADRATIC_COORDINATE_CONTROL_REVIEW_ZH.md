# 终端 NDU 二次系数坐标：独立审阅

SOURCE_ONLY；0 模型、求解器、资格菜单、H/CI 执行。不修改整数交付或旧实际。

## 1. 既有来源及记号

已全文读取仓内 V2：`785842677cdc0da113c2728b07cd2aea7213e038`。其 §2–3 已证明精确 eta/ell 包络、同一策略类上的 sup 交换及固定参数 Bellman。为避免混名，本文用 ell 表示原无量纲辅助尺度，用 lambda 表示新二次效用系数。

原式为 G=E[Y-beta(Y-eta)^2/(2ell)]+beta*delta-beta*delta*(ell+1/ell)/2。beta>0 时，m=eta、lambda=beta/(2ell) 逐项得到下述 F。表示本身是既有结果的可逆换元；新增算法接口是信息集序列递推和保覆盖 cell 上界，不是另一风险目标。

## 2. 精确恒等式

固定 beta>0、delta>0，同一策略类 Pi 的全部终值共用 [L,U]。令 D=U-L、mu=EY、v=Var(Y)。

    J = mu + beta*delta - beta*sqrt(delta)*sqrt(delta+v)
    F(lambda,m) = beta*delta + E[(1+2lambda*m)Y-lambda*Y^2]
                 -lambda*(m^2+delta)-beta^2*delta/(4lambda), lambda>0
    lambda_star = beta*sqrt(delta)/(2sqrt(delta+v))

展开 E(Y-m)^2=v+(m-mu)^2 后直接配方：

    J-F = lambda*(m-mu)^2
          +(delta+v)/lambda*(lambda-lambda_star)^2 >= 0.       (1)

取 m=mu、lambda=lambda_star 两项同时为零，故 J=max F。beta=0 单独是均值问题，不能把零端点代入含 1/lambda 的公式。此恒等式不要求 beta*D<=1。

由 v<=D^2/4，所有接触点位于

    m in [L,U]
    lambda in [beta/(2sqrt(1+D^2/(4delta))), beta/2].           (2)

D=0 时两坐标可退化为点。新 lambda 的量纲为二次效用系数，不是旧 ell。

## 3. 有理域与旧执行域

若正有理 R 满足 R^2>=1+D^2/(4delta)，可取 lambda_lo=beta/(2R)、lambda_hi=beta/2。外扩不改变最大值，因为 (1) 对全部正 lambda 成立，而接触点仍在覆盖域内。也可纯有理检查

    4*lambda_lo^2*(delta+D^2/4) <= beta^2*delta,
    lambda_lo>0, lambda_hi>=beta/2.

零下端不可用于中心除法。位宽不足应拒绝，不能截分母伪造覆盖。旧 ell∈[1,64] 对应 lambda∈[beta/128,beta/2]，并未因换元消除域限制。全部 law 接触点被覆盖的充分条件仍为 sqrt(1+D^2/(4delta))<=64。某个实际 law 超出时，原单步带 gap 比较仍可 sound，但不能宣称受限域包络精确。

## 4. 政策 sup 和常数

对同一非空 Pi，逐策略恒等式直接给

    sup_pi J(pi) = sup_(lambda,m) sup_pi F_pi(lambda,m).       (3)

这里只交换笛卡尔积上的 sup，不需最优取得或极小极大定理。即使只有逼近序列，逐策略接触点均在 (2)，等式仍成立。

固定参数时 u(y)=(1+2lambda*m)y-lambda*y^2，C=beta*delta-lambda*(m^2+delta)-beta^2*delta/(4lambda)。内层求 E[u(Y)]，C 只加一次。中心上界 Hc 必须包住 **C+sup_pi E[u(Y)]**；若 API 只返回期望效用上界，必须先加 C，不能直接当 F 的上界。

固定参数在整条轨迹保持不变。观察后更新该 u 的条件期望，不等于沿途重选参数以最大化条件 NDU；旧 V2 的严格时间不一致反例保持。共享 NN 类一般不对逐历史自由选择封闭；其无约束 Bellman 仅可能是放松上界，不能回填为原参数族的最优策略。

## 5. 完整 cell 上界及除数更正

若某个 cell 以正有理中心 (lambda_c,m_c) 和半径 (r_lambda,r_m) 覆盖一批策略的接触点，则逐策略应用 (1)：

    J_pi <= F_pi(lambda_c,m_c)
            +lambda_c*r_m^2+((delta+D^2/4)/lambda_c)*r_lambda^2
          <= Hc+lambda_c*r_m^2
               +((delta+D^2/4)/lambda_c)*r_lambda^2.          (4)

m 方向系数是 lambda_c，lambda 方向必须除以 lambda_c。审阅简讯一度漏写此除数；本正式稿保留这项勘误，不采用归一化半径来解释原漏项。

完整反例：Y=±1 各半，beta=1/2，delta=1/3，[L,U]=[-1,1]。则 mu=0，v=1，lambda_star=1/8，J=-1/6。取 m_c=0、r_m=0、lambda_c=3/16、r_lambda=1/16，lambda cell [1/8,1/4] 在真实接触域内。精确 gap 是 (4/3)/(3/16)*(1/16)^2=1/36。漏除数只给 (4/3)*(1/16)^2=1/192，因而低估，即使 beta*D=1 也无效。

完整有限 cell 覆盖 (2) 后，对 (4) 取最大给全局上界。任何属于原 Pi 的可行策略都满足 J>=F，给下界；放松类的最优策略若不在原 Pi，不能拿来作下界。没有最优取得时，先对每条 pi 选包含其接触点的 cell，再取 sup，证明不变。内层数值上包围误差应已计入 Hc。

二分须保完整 leaf cut。只完成一个 child 时，可用其可行策略提升下界，但父 cell 仍保留覆盖。两个 children 均有有效上界后才替换父。全局 Arithmetic/工作预算不随 cell 重置；未知调用或未完成最大值不能作为有效小上界。J<=EY<=U 可提供独立的初始粗上界。

## 6. HJB、belief 与费用前件

Y=g(X_T)-C_T 中，随机累计费用、预算、时钟、版本、未决操作及必要记忆须进入真实状态或 belief。固定 u 是二次函数，一般 E[u(g-C)] 不等于 E[u(g)]-E[C]。未知成本保持 None；声明净终值不构成真实结算证明。

在满足动态规划/可测选择前件的增广 Markov 状态上，固定参数 HJB 是 d_t V+sup_a L^a V=0，终端 V_T=u(g)。风险在终端 u 与外层中，不再叠递归 Phi 的局部风险项。停止/脉冲应使用真实延迟及状态转移，不能把耗时操作改作即时障碍。

部分观察时，belief 须覆盖同一增广状态。终端值是 E_b[u(g(S_T))]，不是 u(E_b[g(S_T)])。已知 Bayes 转移下可在该 belief 上对固定参数递推；连续 belief 空间不自动给出有限精确算法。下篇有限信息树方法无需声称现实 encoder 已提供正确 belief。

对整个输入分布的共同 J，参数固定在初始随机输入之外。逐输入分别优化参数会改变目标；只有原合同本就是条件目标时才可这样做。

结论：精确表示、接触点、gap 和带正确除数的 cell 上界成立。新增信用仅为同一声明策略类的数学与接口条件；没有增加真实 encoder、law、费用或 NN 全局最优的实际信用。
