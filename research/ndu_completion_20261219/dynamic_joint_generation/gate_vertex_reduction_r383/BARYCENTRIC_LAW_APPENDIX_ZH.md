# 多仿射 raw law 的整体角点分解

补充GATE_VERTEX_REDUCTION_DRAFT_ZH.md第3–4节；仍为SOURCE_ONLY。

五个gate坐标的非退化盒区间为[l_i,u_i]，令t_i=(g_i-l_i)/(u_i-l_i)。角点v以bits b_i∈{0,1}标识，lambda_v=Π_i(t_i若b_i=1，否则1-t_i)。退化维只保留bit0并贡献因子1。

所有lambda_v非负，Σlambda_v=Π_i((1-t_i)+t_i)=1。每个raw mask概率q_j(g,x)对g的五个坐标分别仿射，因此逐维插值得到整个恒等式
q_j(g,x)=Σ_v lambda_v*q_j(v,x)。
固定budget与active支持过滤后仍成立，Z_g=Σ_v lambda_v*Z_v>0。定义alpha_v=lambda_v*Z_v/Z_g，则alpha_v>=0、Σalpha_v=1，且
p_j(g,x)=Σ_v alpha_v*p_j(v,x)。
这里conditional混合系数通常不同于raw的lambda；若直接以lambda混合各角点的条件law，budget1通常会给错误概率。

F_delta及线性rate对law的凸性给
F_delta(p_g;y)+delta*r(p_g)<=Σalpha_v*(F_delta(p_v;y)+delta*r(p_v))
<=max_v(F_delta(p_v;y)+delta*r(p_v))。
共同H逆递增，所以Q(g,x)<=max_v Q(v,x)。这同时给全部角点的直接证明，不需要假设某个贪心坐标序列找到全局最佳顶点。

gate_vertex_law.py只实现这个精确law恒等式：每个盒最多32个角点，先计算一个base law，再保留全部角点law、lambda、alpha、完整原序mask及失败前缀；输出不包含任何NDU值。它调用已实际验证的allocation_control.mask_law，最多33次有限有理运算，无risk/H/模型/provider。外部Fraction限2048bits，合成后的已约分中间Fraction限131072bits；达到资源门则拒绝并保留前缀，不补近似结果。全部工作还需要独立CPU/内存/产物监督。

该模块不是实际torch gate、sigmoid或softmax的替代执行。真实logit盒端点、相同continuation及setup、共同逆域、机器误差和共享权重可实现性仍遵守主文前件。
