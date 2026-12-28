# 四输出连续资源分配：原 Riccati NDU 下的可完全求解内点基准

这是一个明确声明progress律的数学控制基准。它不重复affine time-sharing的顶点命题：
本例非线性来自每个输出的严格凹progress曲线。该曲线尚未从真实decoder或硬件测得。
所有成本口径、算子位置和预算均预先固定；没有H、模型、Reader、训练或实际新policy运行。

## 1. 状态、控制和目标

K=4，T=1，q(0)=0。控制w为同一Brownian filtration下逐步可测的simplex值过程：
\[
w_i\ge0,\qquad\sum_{i=1}^4w_i=1,\qquad
dq_i=(w_i-w_i^2/2)\,dt.
\]
没有隐藏世界信息或免费随机化优势；允许任意满足上述条件的随机适应控制。

terminal payoff是
\[
G=\sum_iq_i(1)-2.
\]
常数2保持在terminal，未搬到running driver。clock与单位资源总量固定；不优化停止、额外预算或架构。

原Riccati profile取 \(a=1/64\)，
\[
dU_s=-aU_s(U_s+4)\,ds+Z_s\,dB_s,\qquad U_1=G,
\]
以及
\[
F(E,y)=\frac{4Ey}{4+(1-E)y},\qquad E=e^{4ah}.
\]
同样的flow算子、value box、late-reveal含义保留。新q律不是原FIT64任务law的经验结论。

## 2. progress律给出严格内点最优

令r(w)为总progress rate。因为sum w=1，
\[
r(w)=1-\frac12\sum_iw_i^2
=\frac78-\frac12\sum_i(w_i-\tfrac14)^2.
\]
故 \(1/2\le r(w)\le7/8\)，最大值仅在四个分量均1/4时取得。

对任意样本路径，
\[
G=-\frac98-D,\qquad
D=\frac12\int_0^1\sum_i(w_i-\tfrac14)^2\,ds\ge0.
\]
因此 \(G\in[-3/2,-9/8]\)，uniform控制逐路径达到最大terminal值。
随机适应控制不能突破逐路径上界。

本例内点来自声明的凹progress律。单调NDU不改变这个terminal排序；
不能将内点归因于Riccati非线性本身。NDU改变根值和regret的动态运输，这些将在下文精确计算。

## 3. BSDE存在、值域与比较

在全实轴定义
\[
f_{\rm ext}(u)=a\,\mathrm{clip}_{[-4,0]}(u)
       [\mathrm{clip}_{[-4,0]}(u)+4].
\]
它全局Lipschitz常数为4a=1/16，且有界。其在[-4,0]内就是原driver。

在完成的Brownian filtration（具有所需martingale representation）下，
对有界terminal G考虑
\[
{\cal T}(Y)_s=E_s[G+\int_s^1 f_{\rm ext}(Y_r)\,dr].
\]
在有界适应过程的sup范数中它的收缩系数最多1/16；得到唯一固定点。
对应有界terminal加有界积分的martingale具有Brownian表示，从而给出BSDE的Z。
这是存在性论证，不是另一次数值Picard实验。

对两个解，driver差用有界差商k线性化。积分因子给
\[
U_s^{(2)}-U_s^{(1)}
=E_s\left[e^{\int_s^1 k_rdr}(G_2-G_1)\right].
\]
因此同driver下terminal有序则值有序。常数-4和0均是f_ext的零driver解；
与它们比较保证U留在[-4,0]。于是实际解仍使用原Riccati driver，没有对域内模型作改动。

由G的逐路径上界和比较，uniform控制是全部上述随机适应控制中的全局最优。
它的martingale部分为0，根值为
\[
V^*(0,0)=F(e^{1/16},-9/8)
=-\frac{36e^{1/16}}{23+9e^{1/16}}.
\]

## 4. 条件状态值与HJB

令t∈[0,1]、h=1-t，当前q是由合法历史得到的可达状态。
其sum q位于[t/2,7t/8]。uniform continuation的terminal值为
\[
y^*(t,q)=\sum_iq_i-2+\frac78h,
\]
仍在[-3/2,-9/8]。候选值函数
\[
V(t,q)=F(e^{4ah},y^*(t,q)).
\]

写L=F_y=16E/[4+(1-E)y]^2>0，
H=F_E=4y(y+4)/[4+(1-E)y]^2。
代数恒等式 \(4aE H=f(F(E,y))\) 给
\[
V_t=-f(V)-\frac78L,\qquad V_{q_i}=L.
\]
因此任意控制的HJB residual为
\[
V_t+\sum_i(w_i-w_i^2/2)V_{q_i}+f(V)
=L[r(w)-7/8]\le0.
\]
uniform时等号成立，所以
\[
V_t+\sup_{w\in\Delta_4}\sum_i(w_i-w_i^2/2)V_{q_i}+f(V)=0,
\qquad V(1,q)=\sum_iq_i-2.
\]

这里q没有Brownian扩散项；随机控制也仅通过有界适应drift改变q。
没有添加不存在的state diffusion/Hessian项。可达状态足够支撑本命题；
域外若y不在原value box，不能继续无条件使用同一限定结论。

## 5. 真正的NDU regret，而非terminal差的别名

给定时间t和F_t，固定相同的当前q_t。
定义反事实uniform continuation：从该状态起未来持续uniform。
它的terminal
\(G^*=\sum q_t-2+(7/8)h\) 是F_t可测。
任意实际continuation有
\[
G^w=G^*-D_{t,1},\qquad
D_{t,1}=\frac12\int_t^1\sum_i(w_i-\tfrac14)^2ds.
\]

比较这两个从同一状态出发的BSDE解。用于线性化的benchmark过程是
该反事实uniform continuation的解，**不是**沿实际q_s运行的potential V(s,q_s)。
两者的terminal差才是D。

在原box内，差商可明确取
\[
k_s=a(U_s^*+U_s^w+4)\in[-4a,4a].
\]
故精确regret为
\[
V(t,q_t)-U_t^w=
E_t\left[e^{\int_t^1k_sds}D_{t,1}\right].
\]
D和k通常相关，不能把该式拆成两个期望的乘积。
因为D≥0，立即得到
\[
e^{-4ah}E_tD_{t,1}
\le V(t,q_t)-U_t^w
\le e^{4ah}E_tD_{t,1}.
\]

h>0时值相等只可能E_tD=0；非负性继而给D=0，控制在未来dt×概率意义下
几乎处处uniform。唯一性以这些零测集修改为商，h=0时控制不再影响目标。
这也是对随机适应类的严格结论，不是仅对网格常控制的观察。

## 6. 固定vertex comparator

取恒定vertex控制(1,0,0,0)。四输出terminal progress为(1/2,0,0,0)，
G_vertex=-3/2，D=3/8。uniform每个输出为7/32，G_star=-9/8。
令E=e^{1/16}，则
\[
U_{\rm vertex}=-\frac{12E}{5+3E},\qquad
V^*-U_{\rm vertex}=\frac{96E}{(23+9E)(5+3E)}>0.
\]
这和 \((3/8)E^{-1}\)、\((3/8)E\) 两界接合。

根计算复用已接受的48项Taylor/尾界和原Q96 outward Mobius流程，
即原纯函数flow([0,0],1,terminal_interval)。它是本数学例的两次求值，
不是原owner的新运行。E只计算一个参数，uniform/vertex共享该包围。
不会把有理E的局部HJB测试假称为真实硬件时长。

## 7. 冻结验证与独立真值

固定分母16的全部simplex点共有C(19,3)=969个。
对ni≥0、sum ni=16，checker独立使用整数式
\[
r=(512-\sum n_i^2)/512,\quad
D_{\rm rate}=\sum(n_i-4)^2/512
\]
核源返回，全部点唯一覆盖，唯一最大为(4,4,4,4)，四个vertex为最小。
连续域的结论来自第2节代数证明，不从969点外推。

另固定E∈{1,129/128,65/64}、y∈{-5/4,-19/16,-9/8}，九个有理HJB点。
每点核uniform、vertex、two-way三个控制的27个精确residual。
E≤65/64意味着h=16log E<1/4；这些y也满足可达target-sum范围，
不只是碰巧落入[-4,0]。

独立checker核4aE F_E=f(F)、时间导数、residual与正F_y。
根值另用第6节闭式端点核Q96包围。gap闭式在E∈[1,9/8]递增，
因为其导数分子115-27E²>0；因此可精确包围真实gap，
并验证它位于comparison给出的保守指数上下界。

## 8. 接口、工作帽与真实适用边界

源使用972次rate计算（969网格+3固定控制profile）、9个HJB点、27residual、
2个原interval service、一个exp参数48Taylor项。无RNG/模型/Reader。

复用exact算术的8192/16386-bit与既有固定帽，不修改其数学函数。
新核心rate最多1000、grid969、HJB9/27、interval service2。
独立checker最多50000有理结果、500000 guards/GCD、4096/8194bits。
冻结之后一次入口，全部原结果及失败前缀保留；不根据结果换progress曲线、
控制集、预算、精度或expected。

本基准说明：在一个明确非线性progress控制模型中，四个输出同时取得正资源比例
可以严格全局最优，并可给真正NDU regret。它没有证明真实文字、音频、图像、视频
decoder共享该曲线，也没有测量硬件资源单位或自然生成收益。
若真实P、law、成本、deadline或decoder响应改变，应使用其真实模型重新求解；
不能把此处uniform比例直接部署为“全模态最优比例”。
