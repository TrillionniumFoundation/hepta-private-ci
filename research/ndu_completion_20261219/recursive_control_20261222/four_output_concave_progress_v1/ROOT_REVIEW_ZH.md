# 连续四输出 portfolio：Root 独立复核

本结果给出一个保留原 Riccati NDU 的可完全求解连续控制基准。
假设的 progress 律是 dq_i=(w_i-w_i²/2)dt，w_i≥0、sum w_i=1，K=4、T=1，q(0)=0。
terminal payoff 为 sum q_i(1)-2，原 driver 为 f(u)=u(u+4)/64。
这条凹 progress 律是数学假设，尚未作为真实 decoder 或硬件响应规律测量。

## 严格最优解及其原因

直接展开平方有 r(w)=7/8−(1/2)sum(w_i−1/4)²。
任意随机适应控制逐路径满足 G=−9/8−D，其中 D≥0。
全局 Lipschitz 扩展与标量 BSDE 比较保证原解留在[-4,0]，所以 uniform 控制在完整随机适应类上全局最优。
除 dt×概率零测集变化外，正剩余时长的最优 continuation 唯一。

内点来自所声明的严格凹 progress；Riccati NDU 的单调性保持该 terminal 排序。
不能把该模型的 uniform 比例推广为真实多模态通用最优比例。

## 值函数、HJB 与真实 regret

h=1−t，E=exp(h/16)，y=sum q−2+7h/8。值函数：

\[
V(t,q)=F(E,y),\qquad F(E,y)=\frac{4Ey}{4+(1-E)y}.
\]

实际 HJB residual 为 F_y[r(w)−7/8]，其中 F_y>0，uniform 时为0，其他控制为负。
这里的 q 无 Brownian diffusion；随机控制只进入有界适应 drift，不能添加不存在的 Hessian 项。

同一当前 q_t 下，反事实 uniform continuation 与实际 continuation 的 NDU 差是

\[
V(t,q_t)-U_t^w
=\mathbb E_t[e^{\int_t^1 k_sds}D_{t,1}],
\quad k_s=(U_s^*+U_s^w+4)/64\in[-1/16,1/16].
\]

这是加权联合期望，k 与 D 可以相关。它不能拆成两个期望，也不能把反事实最优过程换成实际轨迹上的 V(s,q_s)。
因此 exp(−h/16)E_t D ≤ V−U ≤ exp(h/16)E_t D。

恒定 vertex comparator 的 G 为−3/2、D=3/8。
令 E=exp(1/16)，uniform 值为−36E/(23+9E)，vertex 值为−12E/(5+3E)，
真实 NDU regret 为 96E/[(23+9E)(5+3E)]，约0.38281503035182674。
对应约值为−1.176220720334666与−1.5590357506864927；精确端点在 ROOT_ACCEPTANCE.json 和完整原 RESULT 内。

## 独立复核与实际范围

Root 全文审阅完整证明和三个新数学源，并逐字核对预冻结10成员与实际包。
独立验证器完成35,821项检查：969个不同den16 simplex点、9个有理HJB点/27个residual。
Root 另用自身有理算术从 factorial-series 重建48个正阶项及几何尾界，核出与原算子完全相同的 Q96向外端点、闭式gap及比较界。
没有调用提供者的 evaluator/checker，没有执行 H、模型、Reader、训练或实际新 policy。

原数学入口仅一次，原2次interval flow、一个exp参数48项、固定全部源/计划/原结果均保留。
969点用于实现核对；连续最优性来自平方恒等式和 BSDE 比较，未从网格外推。
宿主206ms记录不构成模型或硬件性能结论。

本目录的完整原 source/actual UTF8 envelopes 保持原字节和SHA。
源 blob 67ef6704f6e5ea1009723494495617e6d6273120；实际 blob cffb0d8c0e090b4c338197e63601e51b70e83b29。
这与先前已存在的 affine time-sharing 顶点结论不同：本例明确增加并声明凹 progress，证明其导致严格内点；未把旧结论重命名为新研究。
