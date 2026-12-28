# 原 Riccati NDU 的 Q48/Q32 数值核：Root 独立复核

已完成限定原 P/clock/条件law 下的全域数值证明和固定数学向量验证。
这是 Rust 实现的独立数值参考；本目录没有执行生产 Rust 或 owner。
原 profile 为 Q=2^32，a=(4Q−P_L−P_R)/(256Q)，|P_L|,|P_R|≤Q，整数服务时长0≤d≤9。
指数参数精确为 U/2^38，其中 U=(4Q−P_L−P_R)d≤54Q，未先舍入4a。

## 为什么可以使用固定宽度整数

S=2^48。常数项加40个正阶 Taylor 项逐项向外舍入，尾界向上取整：

\[
t_{\rm tail}=\left\lceil\frac{h_{40}U\,42}{41(42\cdot2^{38}-U)}\right\rceil.
\]

首项因为S/2^38=1024而精确；第二项宽度≤1，之后≤2。
全域整数不等式 27^16<2^32·16! 保证lower第16项起为0、upper第17项起为1。
因此 E 的完整累计宽度≤54个Q48 tick，且1≤E/S<5/2。

对同一条件law，正整数质量M≤64，令Z=−sum(count·child_raw)。
保留未舍入的条件均值后，Mobius的Q32幅值为：

\[
\frac{N}{D_f}=\frac{4eZQ}{4SMQ+(e-S)Z}.
\]

分母严格为正；完整域内N<2^124、Df<2^90，包含所有中间乘加和ceil的u128/i128界已逐式审阅。
负输出下界用−ceil(N/Df)，上界用−floor(N/Df)，不使用Rust的负数截零代替floor。
−4与0固定点精确保持，所有结果留在原[-4,0]值域。

## 条件律、递归与动作选择

此核保留mean-before-flow、原held P与服务时钟；不把flow移进期望、不构造边际乘积。
child应已包含正确的完整terminal费用。费用位置的等价变换见相邻cost_location_v1，不能任意改用r+V。

point-child条件均值的一步输出宽度≤2个Q32 tick。
若child本身已是区间，必须传播其条件平均宽度并乘F_y≤E；完整多层根误差不恒为2tick。
只有某合法动作lower严格大于所有其他upper时才可确认数值胜者。
区间重叠、接触、无法区分的相等都返回ambiguity，不能用中点或浮点容差伪造精确argmax。

本冻结数学模块的selector输入上限是4，仅用于其小型独立向量。
生产MP1原菜单为Emit+4Refine共5个动作，必须保留完整菜单；该适配要求已交给生产实现，未静默修改本原包。

## Root 实际复核

Root 已全文审阅证明、参考核与独立checker，核对所有预冻10成员与实际包同字节。
独立验证器完成4,693项检查，重建8组P/clock、280个rounded项、48个完整条件law backup、6个负数舍入与5个选择向量。
另用自身 factorial-series 有理算法重建384个精确Taylor项，核所有原Q96flow端点均被Q32结果包含。
未调用提供者的算子或checker；未运行H、模型、Reader或Rust。

原入口只有一次；原结果保留所有返回向量与计数。
固定点样本最多1tick、区间样本最多2tick是本向量的实际观察，未替代全域证明或递归误差界。
136ms仅为数学入口宿主记录，不构成生产性能结论。

源blob dad3a364e73e9b3bdd7a06118ef256ce4ba1a7bc，完整实际blob 898abbfd779af5b4d34a38006689528d0cb3c239。
UTF8 envelope保留原文本，FIXED_EXPECTED_VECTORS视图便于Rust固定测试接合。
最终生产资格仍需原Rust编译/测试/fix/fmt和owner原子状态检查，不能以该数学包替代。
