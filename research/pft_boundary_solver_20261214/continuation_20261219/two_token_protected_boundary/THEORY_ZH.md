# 同一完整两 token 答案与16行保护：条件构造及新注册方案

2026-12-19。本文件在新的真实18×18求解、候选安装和模型执行之前编写。这里只读取了已完成v1的JSON，没有载入其hidden矩阵或对真实18×18系统作数值试算。旧two_token_boundary的源码、目标与结果全部保留。

## 1. 已观察到的进展与新问题

原v1实际完成了token轨迹[285,0]及父状态恢复，但没有保持全部16行保护top1。这是原已注册的独立诊断结果，不回写成旧实验失败或改旧验收门。原主结果在audit/TWO_TOKEN_BOUNDARY_RESULT.json，22463字节，SHA fd76ec1c17592e268b122d643bb0c96ee18a8dd5dd8dfb0ab873495cd7ad32e2；其科学源码冻结SHA d8829335aba84d38e07fa6170b611f3b2dc25657c659ded40693a7fd3b237bcc。

新问题只增加固定保护等式：同一父模型、同一adaptation row0、同一目标[285,EOS0]、同一protection_calibration前16行，只改token0和285两条untied输出头行。没有新质量集合或未曝光留出集，也不寻找另一组更容易的保护行。

## 2. 固定输出头的实数约束

令H∈R^{2×128}为原prompt与其拼接285之后、预测下一token的最后位置hidden；P∈R^{16×128}为固定保护16行的hidden。它们都来自固定backbone、固定输入embedding、eval及无cache的指定前向路径。

U∈R^{128×2}表示两个可写head行的转置增量。物理列固定为S=[0,285]。对第t个目标prefix，用同一父head的完整词表参考读出z_t，令a_t=max_v z_t(v)+γ_d−z_t(y_t)，γ_d=1，(y_1,y_2)=(285,0)。于是
\[
C=\begin{bmatrix}0&a_1\\a_2&0\end{bmatrix},\qquad
A=\begin{bmatrix}H\\P\end{bmatrix},\qquad
B=\begin{bmatrix}C\\0_{16\times2}\end{bmatrix}.
\]
所需系统为AU=B，即HU=C且PU=0。这里是18个行约束、两列，共36个标量等式；未知数是256个可写权重。

HU=C保持两目标token之间的交叉prefix变化为零。PU=0保持每一保护prefix上两个可写token的logit；其他词表行根本不改，因此在固定实数线性读出中，保护的整个词表logits都保持原值。

## 3. 满行秩构造、最小能量与完整答案

**条件定理。** 若rank(A)=18，则G=AAᵀ为正定矩阵，
\[
U_* = A^\top(AA^\top)^{-1}B
\]
唯一最小化AU=B下的½||U||_F²。

证明：AU_*=B。任一其他可行U=U_*+N满足AN=0，且
\[
\langle U_*,N\rangle_F
=\operatorname{tr}(B^\top G^{-1}AN)=0.
\]
所以||U||_F²=||U_*||_F²+||N||_F²，唯一最小值在N=0取得。其能量为½tr(BᵀG^{-1}B)。

第一prefix中285的logit升至旧全词表最大值+1，EOS0及其他token保持旧值，所以真实greedy第一步唯一生成285。于是第二步的实际prefix恰好是构造H第二行的prefix；EOS0升至该步旧最大值+1，285及其他token保持旧值，第二步唯一生成EOS并停止。保护prefix的完整实数logits保持不变。该证明仍依赖untied head、固定backbone与一致的解码路径。

定理没有求所有greedy不等式可行更新的最小能量，也没有全模型全局最优、历史权重恢复或任意答案泛化结论。已知input和答案本身仍不足以给出H、P及父head；本构造使用真实给定父模型的内部状态。

## 4. 与保护零空间的等价及一般可行性

令Π为ker(P)上的正交投影。一般可写为Π=I−P†P；这里的伪逆只用于陈述理论，新注册求解器不调用伪逆。

PU=0等价于U=ΠU。于是需要HΠU=C。因为C的两列线性独立，给定C的可行性等价于rank(HΠ)=2；此时最小能量解为
\[
U_* = \Pi H^\top(H\Pi H^\top)^{-1}C.
\]

当P满行秩时，Π=I−Pᵀ(PPᵀ)^{-1}P。G的Schur补为
\[
S=HH^\top-HP^\top(PP^\top)^{-1}PH^\top
=H\Pi H^\top.
\]
由块方程GΛ=B，保护块满足Λ_P=−(PPᵀ)^{-1}PHᵀΛ_H，目标块满足SΛ_H=C，代回U=AᵀΛ即得到投影式。因此rank(A)=18等价于P满16行秩且S正定。

这也说明新方案的18行满秩门是一个足够且较严格的实现条件。如果P含冗余行，A可能不满18行秩，但HΠ仍可能满2行秩，保护问题仍可能有解。注册方案遇到这种情况直接记录拒绝，不删保护行、不选择子集、不换伪逆；不能把该拒绝称为所有保护解不存在。

若rank(HΠ)<2，则在本例C满秩的指定四个目标等式下不可行。若ker(P)={0}，非零C更不可能满足。接近不可行时σ_min(HΠ)变小，所需增量可放大：
\[
\|U_*\|_F\le\frac{\|C\|_F}{\sigma_{\min}(H\Pi)}.
\]
这是对某个给定H、P的条件界，不是当前尚未观测的18×18系统已经稳定的证据。

## 5. 保护的能量代价

记同一个H、同一个C下的不带保护最小范数解为U_0=Hᵀ(HHᵀ)^{-1}C。保护缩小可行集，因此E_protected≥E_unprotected。更精确地，H(U_*−U_0)=0，且U_0在H的行空间中，故
\[
E_{\rm protected}-E_{\rm unprotected}
=\tfrac12\|U_*-U_0\|_F^2\ge0.
\]
等号成立当且仅当PU_0=0。投影表达式也给出½tr(CᵀS^{-1}C)≥½tr(Cᵀ(HHᵀ)^{-1}C)，因为0≺S≼HHᵀ。

若实际报告与v1能量比较，必须先验证所用H和C相同；不能仅因目标token和模型名称相同就套用上述差值恒等式。新harness不额外求一个2×2系统作对照；需要的比较可在数据产生后使用已保存的v1提案及已保存矩阵做只读核对。

## 6. F64约束、RN32安装与真实保护门

实际H32、P32和W0,32都先精确提升F64。完整词表目标参考读出只作一次H64@W0,64ᵀ；保护不增加一次P@W0的F64全词表读出，因为其父完整logits已经由实际canonical forward给出。

记提案为Û、实际安装增量为Ũ=Û+E，F64数组对应的实数残差R=AÛ−B。则
\[
A\widetilde U-B=R+AE,
\qquad P\widetilde U=R_P+PE.
\]
每个保护行i、可写列j的参考变化满足
\[
|(P\widetilde U)_{ij}|
\le |(R_P)_{ij}|+\|p_i\|_2\|E_{:,j}\|_2.
\]
即使F64提案PU=0，RN32存储和真实head运算也可能改变实际保护logits。因此记录提案保护残差、有效安装保护残差和真实完整词表漂移；三者不能互相替代。没有引入未取得的整词表严格舍入界。

固定新的实际保护验收：所有16×50304 logits都有限，父／候选最大绝对差≤ε=1e−5，且16行完整词表top1全部保持。目标仍单独要求真实完整[285,0]轨迹和每步margin≥0.5。任何门失败都保留候选与证据，不修复、不调阈值、不选择另一个候选。

## 7. NLL的2ε界及数值一致性

对任一保护行，若||z'−z||_∞≤ε，则
\[
e^{-\epsilon}\sum_v e^{z_v}\le\sum_v e^{z'_v}
\le e^{\epsilon}\sum_v e^{z_v}.
\]
所以|LSE(z')−LSE(z)|≤ε。对任意固定label y，NLL(z,y)=LSE(z)−z_y，得到
\[
|\operatorname{NLL}(z',y)-\operatorname{NLL}(z,y)|\le2\epsilon=2\times10^{-5}.
\]
这也给出16行平均NLL变化的同一绝对上界，不依赖label恰为winner。top1保持仍单独验收：没有父margin前提时不能仅从小漂移推出argmax不变。

上述不等式是对实数logits的数学结论；实际F64稳定NLL统计及漂移比较仍标为数值执行证据。方案同时记录并检查最大绝对NLL变化≤2e−5作为派生一致性门，不将违反情况隐藏为“理论自动通过”。

## 8. 固定执行顺序、成本和完成语义

先做父目标prefix1、父目标prefix2、父保护batch16三次canonical F32 forward，再形成A、B并作唯一18×18直接求解。Gram的数值最小特征值须正、condition≤1e8，||AÛ−B||_F≤1e−8 max(1,||B||_F)。失败不换rank阈值、不移除约束、不加ridge、不再求解。

接受提案后只作一次RN64(parent+delta)再RN32安装。真实greedy与原v1相同，首步错误不teacher-force第二步；之后仍评估同一16行候选保护panel并保留完整logits。完整两步路径仍是6次普通forward、36 prompts、4610 input-token访问；首步失败为5/35/4481；构造门拒绝则为3/18/2305。loader合成parity工作另列。新reverse AD/JVP/全参数J读取均为0。

新的protocol_completed、target_boundary_solved、protected_logit_drift_passed、protected_top1_preserved、protected_nll_consistency_passed、protected_boundary_solved、joint_boundary_solved、parent_restored分别记录。complete仅表示固定协议完成且父恢复，不代替joint_boundary_solved。保护未评估时相关指标为null。

沿用已验证source admission、全父state恢复、4CPU/8GiB/900秒整子组监督、64MiB新输出及4MiB单文件上限。记录完整构造、安装、hash、前向、I/O和恢复成本；不把18×18求解当成全部成本。真实H/P及结果只在本方案预注册并冻结可执行源后由root首次运行取得。
