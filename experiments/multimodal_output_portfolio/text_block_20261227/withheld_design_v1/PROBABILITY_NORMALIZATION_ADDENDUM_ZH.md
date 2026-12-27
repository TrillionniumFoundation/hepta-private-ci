# 可选 population 矩界的正规化条件

不改原封存正文／源码／T v2 绑定。本附注明确正文第5节可选统计命题的量词：由全部 path 净收益 Y∈[a,b] 得 M∈[exp(−4b),exp(−4a)]，要求 M 是**正规化条件概率**下的指数期望。仅有收益区间，不足以给未正规化保存 log-mass 同样的两个端点。

若选择 raw 对象 M(x)=Σ_h exp(L_h(x)−4Y_h(x))，另需对两比较对象及全部待声明 context 有效的共同界 0<w_lo≤W(x)=Σ_h exp(L_h(x))≤w_hi。矩区间改为 [w_lo exp(−4b),w_hi exp(−4a)]，Hoeffding 中的 R 改为 w_hi exp(−4a)−w_lo exp(−4b)。双方矩同在该区间才有差 D∈[−R,R]。两对象质量范围不同时先取覆盖双方的共同区间。

当前两条保存输入的 W 已证区间不能推出 population 全域 W 界。本稿没有新 cohort、iid 证明或全域 W 输入，也没有计算统计置信界。有限测试的确定性 NDU/CE 区间证书与 population 推断保持分开。
