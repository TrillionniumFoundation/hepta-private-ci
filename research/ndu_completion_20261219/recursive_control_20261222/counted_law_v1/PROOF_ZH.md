# 原整数 count 的 Riccati 包围：独立 counted-law profile

## 1. 要闭合的数值接点

main joint_world_model 保留最多16,384条经验样本和每组最多1,024个已观察atom。
原 uniform64 Riccati profile 的 children≤32、总质量≤64，且质量由具名world mask得到。
把经验律压缩到32槽可能有很大的TV误差；65个等质量结果的例子达到33/65。

本件保留全部原整数count，仅将条件均值向外包围到Q32网格，再复用原纯Riccati端点算术。
这是新的 counted-law 数值profile，具有自己的law、atom、来源、成本、clock和receipt身份。
它不生成world mask，不把人工槽改称真实world，也不改变原profile或其冻结测试。

下述值是调用者声明的经验条件律下的值。真实总体律、状态充分性、跨动作耦合与采样误差仍由外部合同给出。
完整有限支持的统计误差可按 joint_law_confidence_v1 叠加；没有该合同不能把经验最优值称为总体最优值。

## 2. 输入与共同语义

Q=2^32，S=2^48。1≤K≤1024，count c_i为正整数，M=Σc_i≤16384。
保留每个atom的独立身份、原count来源与continuation证据。经验零count不进入正质量求和；
外部完整支持注册仍须保留未观察结果，不能把正质量列表当真实完整支持。

每个后继Q32区间[L_i,U_i]满足-4Q≤L_i≤U_i≤0。
所有后继绑定同一服务完成clock及累积terminal cost；它们已经包含完整终端成本。
父节点不再扣一次同项费用。输入context的P、clock、deadline及fee遵守原整数clock和偏好域。

定义精确整数
\[
A=\sum_i c_iL_i,\quad B=\sum_i c_iU_i,
\qquad -4QM\le A\le B\le0.
\]
真实经验条件均值位于[A/(MQ),B/(MQ)]。

## 3. 均值网格包围

取
\[
\ell=\lfloor A/M\rfloor=-\lceil(-A)/M\rceil,\qquad
h=\lceil B/M\rceil=-\lfloor(-B)/M\rfloor.
\]
则-4Q≤ell≤h≤0，且[ell/Q,h/Q]包含全部真实经验均值。

令原区间宽度加权平均为w=(B-A)/(MQ)，均值额外包围宽度为
\[
d_m=(h-\ell)/Q-w
=\frac{M(h-\ell)-(B-A)}{MQ}.
\]
分子为非负整数，严格小于2M，因此0≤d_m<2/Q。
这一额外量是已知的数值包围误差；没有压缩或重新拟合概率。
若所有后继都是point，A=B，网格宽度为0或1/Q，故d_m≤1/Q。

实现可以保存原A、B、M和这一精确额外分子，后续误差预算无需猜测均值舍入误差。

## 4. 复用的纯 flow

原正Taylor算术给E=e^x的包围[e_lo/S,e_hi/S]，x∈[0,27/32]，
e_hi-e_lo≤54，S≤e_lo≤e_hi<5S/2。这里P在服务内held，信息在完成时刻揭示。

\[
F_E(y)=\frac{4Ey}{4+(1-E)y}, \quad y\in[-4,0].
\]
分母至少4，F_y=16E/[4+(1-E)y]^2∈[1/E,E]；
F对E非增，且|F_E|≤1。

因此对父真值，取下端F_{e_hi/S}(ell/Q)，上端F_{e_lo/S}(h/Q)，再向外舍入到Q32即可包围。
对非负z=-ell或-h，Q32结果的非负幅度由
\[
N=4ezQ,\qquad D=4SQ+(e-S)z
\]
的整数比值N/D得到。下端使用负ceil，上端使用负floor。

调用原纯meanFlow算术时出现的mass=1只表示这个已包围的确定均值参数。
它不是新的一点随机law、不是样本压缩，也不是owner中的一个真实world。
counted receipt仍完整保留原K、M、A、B、atom/count身份和新的profile标签。
Rust 接线应直接复用私有flow_endpoint/exp_bounds，不构造或借用uniform-world context。

## 5. 固定整数范围

M≤2^14、|A|,|B|≤4QM≤2^48，所有输入求和安全落在i128内。
分母M为正，均值负号和ceil/floor以非负幅度运算处理。

z≤4Q且e<5S/2，因而
\[
N<40SQ^2<2^{118},\qquad 0<D<10SQ<2^{84}.
\]
因此复用端点计算比原mass≤64路径具有更小的乘法幅度。
每一步仍用checked arithmetic；证明不允许忽略实际溢出错误或放宽旧整数类型。

原exp核及其40项/尾项上界保持原字节；新路径只改变mean之前的输入聚合和一个确定区间。
最多1024个atom的绑定、求和、去重与证据序列化均有固定帽。
这些计数不是物理MAC、CPU成本或decoder费用。

## 6. 服务宽度与图传播

令kappa=e_hi/S、delta_E=(e_hi-e_lo)/S。
向外Q32舍入两端的总宽度增加严格小于2/Q。故
\[
B_{\rm parent}\le
\kappa\sum_i(c_i/M)B_i+\delta_E+\kappa d_m+2/Q.
\]
可将beta_num=delta_E+kappa*d_m+2/Q接入已有DAG预算。
所有入边权重累计；共享后继不能覆盖掉其他来路的贡献。

若后继都是point，d_m≤1/Q、kappa<5/2，
父区间的Q32宽度严格小于
\[
54/65536+5/2+2<5
\]
个raw tick。实际端点差为整数，所以最多4个raw tick。
这只是单个服务对point后继的数值宽度；图深度、后继误差、统计误差、抽象误差和成本变化必须另行传播。

在同一个M≤64、相同exp包围的可比较数学输入上，新网格包围包含原exact-mean算术得到的父区间。
新方法可能多出少量数值宽度，但移除了压缩原count引入的概率偏差。
计入全过程成本后能否改善决策或NDU需要实际服务比较，不能由该宽度结论直接推出。

## 7. 与统计和决策的接合

若另有共同置信事件保证TV(p,p_hat)≤rho，且续值均在[-4,0]，
额外父值半径仍为向上Q32舍入的4*kappa*rho。
原count完全保留时，有限槽概率压缩项为0；统计误差并不因此为0。

统计事件必须覆盖真正登记的cell/profile和使用的策略类。
新counted profile未提供未知自然支持、同cell漂移、失败删失、reset稳定性或跨动作联合律的证明。
新接口只计算已给定的条件经验law，不替调用者证明所有Bellman状态和动作相容。

strict lower>其他所有upper仍是确定区间或共同置信事件上的采用条件。
当前已发生的求解/验证/数据获取费用与clock继续在原ledger记录；未决不退款、不派新任务。

## 8. 固定参考与实施顺序

固定计划包含18个场景：9个有效、9个拒绝。
有效场景覆盖M=65不压缩、M=16384、K=1024、两端fixed point、
零duration、非point后继、与原M≤64路径比较及接近零的fractional raw均值。
拒绝覆盖空shape、1025atom、超mass、零count、重复atom、反向区间、clock/cost不符及缺失evidence。

原Q48数学factory只在这些新冻结输入上调用；原suite入口不重跑。
参考保留每次输入、加权sum、均值包围、原纯flow中间整数和更紧有理Taylor对照。
source、计划和预算在首次入口前封存，actual另封存；保留首次错误和全部前缀。

本轮没有H、Rust、模型或新样本执行，也没有登记生产profile。
下一步是新Rust子模块的薄接线、原接口保持、固定回归与隔离正常构建门。
