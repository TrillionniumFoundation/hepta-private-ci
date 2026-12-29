# 有界 quadratic 证书库的精确范围

## 1. 输入及返回

`source/allocation_certificate.py` 是独立标准库函数，不含 normal/模型入口。`certify(payload)` 只接固定 12 字段 schema：`schema,g,gram,diagonal,lower,upper,cost,budget,allocation,lambda,mu,nu`。每个标量为 JSON 风格的两个整数 `[numerator,denominator]`，分母正；普通 float、bool、未知字段被拒绝。

维数为 1–4，Gram 行数为 0–8。由输入构造 `M=gram.T@gram+diag(diagonal)`，非负 diagonal 给出 PSD 的代数证明。函数不接一个未经核验的“PSD=true”声明，也不认证这些量来自真实 Hamiltonian。cost 各分量正，budget 非负，`0<=lower<=upper`；allocation 可以不合格，此时返回 `accepted=false` 和完整有理残差。

精确判断包括 box/预算可行性、λ/μ/ν 非负、stationarity、全部互补乘积。全过时依据主稿命题 3 认证**该声明二次式**的最大值。所有 diagonal 严格正是附加的全空间严格凹充分条件；该字段为 false 不表示不存在其他唯一性证明，例如活动预算面上的正曲率。

返回完整 M、r、quadratic value、梯度、slack、stationarity/互补和操作数。没有真实动态调用、参数更新、采样、codec、收费认证、全局 NDU 认证或自动采用。

## 2. 先验有限界

输入整数每个不超过 256 bit；每一次 Fraction 加/减/乘归一化后立即检查分子/分母不超过 4096 bit。单次操作的未约分整数乘积至多约 8192 bit，加法分子至多 8193 bit；不允许一连串无界分母增长后才检查。

以 n=4、Gram 行 m=8 为极端，受计数器记录的算术最多 356 次：矩阵 260、Mr 32、梯度 4、预算 9、上下界 slack 8、stationarity 16、互补 9、目标 18。实际硬 cap 为 1024 次，留有显式余量但不改变矩阵维度。循环的次数均由已验 n/m 决定，没有搜索、收敛循环或数值求根。

输出至多 16 个矩阵元素加有限向量/残差；按所有可输出有理数都用 4096-bit 分子/分母计，标准紧凑 JSON 小于 192 KiB（实际字段数低于 70 个有理数，每个少于 2,480 个十进制字符，再给字段/布尔量余量）。这是保守字节上界，未测实际运行 wall/CPU/RSS。本库无 standalone normal，不能用上述算术界声称某个部署进程有 deadline。

本包只做 AST/compile 和原件身份检查。没有调用 `certify` 或任何数学资格；没有把手算示例伪装成程序实测。

## 3. 可手核的三个证书形状

以下是证明中的静态示例，不是新增已执行资格。统一 n=2、cost=(1,1)、budget=1、lower=(0,0)、upper=(1,1)。

|情形|g/Gram/diagonal|r,λ,μ,ν|可以证明什么|
|---|---|---|---|
|互相抵消的共同风险|g=(1,1)，一行 Gram=(1,−1)，diagonal=0|r=(1/2,1/2)，λ=1，μ=ν=0|KKT 精确；全域最优，唯一性由预算活动面证明|
|线性优势行动|g=(2,0)，Gram 为空，diagonal=0|r=(1,0)，λ=2，μ=(0,2)，ν=0|边界最优；同时投入不是普遍结论|
|完全相同噪声|g=(1,1)，一行 Gram=(1,1)，diagonal=0|r=(1/2,1/2)，λ=0，μ=ν=0|该点最优，但所有总投入1的配置同值；共同噪声不自动给唯一分散配置|

同一证书如将第一个 r 改成 (1/4,3/4) 而保持 λ=1、μ=ν=0，stationarity 不为零，应被拒绝。这个负例是手算命题，不冒充作者调用检查器的结果。

## 4. 实际接口尚未提供的输入

真实 Hamiltonian 的 g/M、联合协方差/曲率、状态充分性、全段近似界、实际 owner/graph/费用/codec 来源，以及 profile 的环境/资源/normal 都不是本库输入所能自行证明的事实。未来接入须将这些来源保持显式，不能只因为此函数返回 accepted 就执行部署或称全局最优。
