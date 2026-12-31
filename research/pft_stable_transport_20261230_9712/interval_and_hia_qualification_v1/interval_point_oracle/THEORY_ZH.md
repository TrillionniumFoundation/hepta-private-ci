# Binary64 区间点查询条件定理 V1

## 对象、执行模型与接口范围

G 是 (a0,a1,v) 的精确 Gram，七个非空 principal minor 均≥0，g=G22>0，
c=Σwj²>0。定义 h_j=max(0,max affine)，ell_j=−wj(G02+uG12)/g，
k_j=max(h_j,ell_j)，
φ(u)=Σj||wj(a0+u a1)+v k_j||²+c(1/u−1)²，0<u≤1。
不要求 a/v 正交。ownership 完整互斥；context 必须由调用者绑定 G/w/h、ownership、协议与源码。
同步摘要不证明节点诚实。

条件：每个独立 binary64 加/乘/除正确 RN-ties-even，nextafter 返回相邻数，
gradual underflow 有效，不存在 FTZ/DAZ、融合或不可见额外精度。
不使用 dot/einsum/BLAS reduction；合成资格不是 NumPy/硬件全实现验证。
本分支不修改旧 exact core、不读取真实 NPZ、不构造候选、不跑模型。

## 区间原语

Fraction q 转换有限 f 后，精确比较 Fraction.from_float(f) 与 q。
相等得 [f,f]；否则取朝 q 方向相邻数，精确复核两端包含 q。
无法包含、非有限或位数越界即拒绝。零可精确表示；tiny nonzero 可由零与最小 subnormal 包围。

每个有限端点运算结果 r 用 [nextafter(r,−∞),nextafter(r,+∞)] 包住。
加法取有序端点和；乘/除检查四种端点组合。除数区间含零拒绝。
中间结果或外扩端点非有限拒绝，即使真实内点可能有限也不放宽。
negation 精确；平方用 multiplication 后与非负半轴相交。
每个中间区间必须 finite 且 lower≤upper。

向量化仅批处理独立标量运算；每个元素都有外扩。
求和采用显式两两树，每层调用相同 add，不能用未逐步外扩的 np.sum/reduce。
比较、max/min、复制不舍入；掩码哨兵不参与算术。

## 点值及活动面

q=G00+2uG01+u²G11，d=G02+uG12，aq=G01+uG11。
每列加入零线、全部约束线、energy 线 ell；ell 两系数在准备阶段精确计算并计成本。
各线值 [L_l,U_l] 给 k∈[max L_l,max U_l]。
真实活动线必有 U_l≥max L_r；从这个可能活动集合取 beta 下界最小/上界最大，
同时包住真实左右斜率。可能活动不冒充确定活动，允许两侧共用保守范围。

E=wj²q+2wj d k+gk²；
B=2[wj²aq+wj G12 k]；T=2[wj d+gk]。
交叉项全部保留。PSD 得 E≥0；k≥ell 得 T≥0。
区间可与非负半轴相交；若原 upper<0 必须拒绝。
左右导由 B+T*k' 包围；内部点真实 max-affine 左/右斜率为活动 beta 的 min/max。
u=1 仅使用域内左导数，right=null。删除仅在端点出现的线不改变左导数；
不得用 canonical 线外推域外右导数。

## 强凸性及聚合

固定 u，k 是 κ≥h(u) 下列二次能量的唯一最小点。
联合能量关于 (u,κ) 凸，约束是凸 polyhedron；partial minimization 得 body 凸。
head''=2c(3−2u)/u⁴≥2c，故 φ 是 2c 强凸。
head 在 u→0 发散，故最小点存在且唯一。

节点显式 interval 树求和。聚合端精确提升有限 float 端点到 Fraction，
固定 worker 顺序相加，再精确加 head=c(1/u−1)² 和 head'=2c(u−1)/u³。
得到 F∈[FL,FU]、左导∈[a,b]、内部右导∈[c1,d]。
缺失/重复/未知 worker 或 context/round/u 错全部拒绝，缺失不计零。

## 从导数区间建立支撑

真实单侧次梯度 s∈[a,b] 给
φ(y)≥φ(x)+s(y−x)+c(y−x)²。
t=y−x 时 st≥min(at,bt)。
因此包含最小点的 [lo,hi] 上，下式是合法最小值下界：
FL+min_{t∈[lo−x,hi−x]}[ct²+min(at,bt)]。

负半轴用 bt，正半轴用 at；各自把顶点 −s/(2c) 裁剪到对应非空区间，
精确求两段二次最小值并取 min。分别使用左右导数区间，所得下界再取 max 与零。
不从区间中任选数字充当真实次梯度。

lower=max(历史下界,新支撑,0)，upper=min(历史 upper,FU)，保留对应 best_u。
历史 best_u 可在最终 bracket 外。gap=upper−lower≥0；
强凸性给 |best_u−u*|²≤gap/c。

## 完整正域截断及安全停止

先查 u=1。若左导 upper≤0，端点最优成立；
lower=max(0,F1L)，upper=F1U，bracket=[1,1]，不得把能量区间强置为单值或 gap=0。
否则 N=1+ceil(F1U/c)，u_min=1/(1+N)。
F1U≥0 保证 cN²>F1U；0<u<u_min 时 head 更大，不能优于已查询点。
截断不依赖左导严格为正。

内部 x 仅在 right.upper<0 时 lo=x，在 left.lower>0 时 hi=x；
其余不删半区间。更新后计算支撑。
gap 达标可 target_gap；否则方向不能确定即 derivative_uncertain，保留完整 gap/bracket。
不得伪报零梯度或静默 exact fallback。
最多96中点，用完为 round_budget。默认精确 Fraction(1,10**6) 是绝对理想能量 gap，
不是 F32 存储误差或去中心化实际性能结论。

## 预算、消息与证据

上限768列/8worker/8192显式线（每列另加零线及energy线）/8192分数位/96中点/32768B消息。
拟定 exact_ops5M、float_endpoint_ops50M，所有 cap 只允许降低。
端点操作按标量元素数计，不把一次 vector call 伪报为一次标量运算。
与旧 exact 核心计数单位不同，不能直接按次数比较速度。

准备 PSD/c/ell、每次 Fraction 转换和 worker 初始表示序列化均保留 attempted/completed。
初始转换 wall/CPU 包括在 whole-child；逻辑初始分发 actual bytes/SHA 单列，不归零。
查询逻辑 bytes×worker 数；response actual bytes/SHA。
单进程 logical workers 无实际网络，未测物理传输时间不填零成本测量。
失败保留部分 work。实际输入/协议由 root 审阅后另行唯一执行。

