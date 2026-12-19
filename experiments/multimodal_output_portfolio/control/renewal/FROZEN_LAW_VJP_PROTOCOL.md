# 冻结 reset 计数 law 参数 VJP：前瞻验证协议 v1

本协议冻结后才执行科学验证。目标是标量常系数 reset 条件 law 的解析参数导数，
不修改原 Hepta forward，不训练、不读取新 heldout，也不重复原 renewal 蒙特卡洛。
本协议的全部配置均须保留；不依据差分结果改网格、步长、截断精度或通过阈值。

## 被验证对象与冻结输入

参数顺序为 (v,mu,sigma,b,t)，r 和 eta 在物理参数求导时固定。
源 frozen_count_law_vjp.py 使用解析 H 导数、加权尾和、可计算导数截断界；
值的分母只调用原 frozen renewal_risk.count_ce。
该依赖所用 renewal_reference.py 原字节保留，不调用已发现 cancellation 的旧 Laplace 函数。
运行前对以下文件逐 SHA256、Git blob 绑定：

- frozen_count_law_vjp.py：daafb3d9d6b7479cfb297e0db99cf9862bf66d07。
- FROZEN_LAW_VJP_ZH.md：c9a61dd45e0ac09d5efd36d32fe7f8874ac2c93b。
- renewal_risk.py：2af635d167860590a96f7db864511bd57ed78f99。
- renewal_reference.py：f86da7fdcb20d38844240b1882a36d458a77c72d。
- 本协议与独立 verifier 的最终 blob 同时记入 source manifest。

原科学源一律不覆盖；如预飞或科学执行出现错误，新版本、原因及失败证据均另存。

## 80 格，800 个物理参数差分比较

基础 8 个几何为 Cartesian
v∈{-0.2,0.2}，mu∈{-0.6,0.8}，sigma∈{0.4,0.9}，
b=0.9，t=0.8。
额外两格分别为 (0,0,0.7,1,1) 和 (0,1.2,0.1,1,1)；
前者覆盖零漂移，后者预先展示 sigma 导数没有普遍正号。
全部十个几何分别交叉 r∈{-0.6,0.6} 和 eta∈{0,1e-12,0.7,4}，共80格。

F64 源固定 tolerance=1e-10、value_tolerance=1e-13、max_terms=100000。
截断只由已证明的解析尾界停止，不能使用 verifier 的数值误差停止。

独立参考使用 mpmath 90 位精度，用原始反射公式和 erfc 直接计算 H，
不使用生产实现的 erfcx/signed-log 导数、风险值实现或其解析 VJP。
固定保留 n=0,...,128 的直接概率 p0=1−H1、pn=Hn−Hn+1。
近零 eta 使用 sum pn*expm1(−eta*r*n)；eta0 使用 sum n*pn。
参考尾部用高精度 Gaussian / geometric 上界独立控制。
每个实际输入 float 转换成对应精确二进制实数，不能悄悄换成近似十进制参数。

每个五参数方向使用两个预定高精度中心差分步长
h=1e-18*(1+abs(x_j))、h=1e-22*(1+abs(x_j))。
共80×5×2=800次导数比较。
同几何的高精度概率表跨 r/eta 重用；仍完整保存全部80格和800个差分结果。
参考 CE 截断误差除以 h 后必须小于 1e-40；
两个高精度差分的差必须 <=1e-28*(1+abs(较小步长参考))。
此为高精度数值见证，不将有限差分的有限网格声称为全域导数定理。

解析梯度与每个参考差分的容差为：
生产实现所报该分量实数截断界 + 2e-11*(1+abs(参考导数))。
值的差异容差为所报值截断宽度 + 2e-12*(1+abs(参考值))。
所有精确误差、截断界、额外浮点容差分开报告，不把它们合称 outward-rounded 证书。

## 不依赖差分的约束

每格计算以下两个残差及各自按系数传播的导数截断界：

v*Cv + mu*Cmu + sigma*Csigma + b*Cb = 0，
t*Ct − mu*Cmu − sigma*Csigma/2 = 0。

允许量为传播尾界 + 2e-11*(1+相加项绝对值和)。
Cv、Cmu、Ct 与 r 同号，Cb 与 r 反号；可容许相应尾界和同一浮点余量。
不对 sigma 强加全域正号。
预定 (0,1.2,0.1,1,1)、r=+0.6 的四个 eta 值均报告 sigma 导数；
其负号应由参考差分同步验证，而不据此筛选其它格。

另保留 r=0、eta∈{0,4} 的两个零物理梯度验证。
这不表示对 reward 自身的导数为零。
不把结构性零梯度、未实现的 reward/eta/state-law 链式项当作已覆盖。

## 成本、输出及失败处置

ROG 已有隔离 CPU venv，单线程，禁止安装或升级依赖。
运行前只检查 numpy/scipy/mpmath 存在并 compile；不执行科学格。
预算：科学300秒、外部durable330秒、1GiB、CPUQuota100%。
记录 wall/CPU/RSS、实际 CDF 调用、参考概率表数、生产项数和比较次数；
没有神经 Linear / GPU / 训练成本，不能报成0总计算成本。

输出 analysis.json、partial.json、summary.json、artifact-manifest.json。
全部结果、未通过格和异常保留；summary.complete 只有所有格实际走完才为真，
passed 只有固定计数和全部预定门均满足才为真。
出现源缺陷时不改该冻结源，不复用新身份重试一个 launch_unknown 作业；
先 reconcile 原 job，再另行冻结有明确 lineage 的修正版。

解释范围严格限于本文冻结一维 law；实际网络的自适应系数、多神经元联合状态、
下游 utility 与 learned policy/posterior 的其它导数仍须各自闭合。
