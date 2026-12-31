# 499/2000 optimal-child 振幅：独立窄审

结论：**ADMIT_CONDITIONAL_PAPER_LEMMA**，`must_fix=[]`。本次没有构图、求根、执行项目/数学函数或调用 H/Git。原数值结果与准入状态不变。

对象为 `THEORY_ZH.md`，16,721 B / `e0d4351dc404d30da67000a2b92a46950e7c8b5b9b1d705e045c9193a51c0dc4`。全文已读以确定范围；本次独立数学准入只覆盖第 1–3 节的振幅引理及其 q/psi 推论，不把后续所有方向常数、cell 实现或实际归档计为已独立审核。

## 1. 真实源与费用前提

完整静读物理源 `physical_model.py`，20,182 B / `2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb`，以及 `dc_contract.py`，3,069 B / `5ced93e1182a183158dc001efd018751362fa2afc4b27015c6b812b988965032`。`dc_control.py` 完整原件已保存，本次语义读取前 125 行的 charge/action_values；没有声称审过其余分解实现。

物理父中的 GAMMA=4/5 是旧元数据；当前 dc 合同明确 gamma=1，风险值不再乘旧折扣。真实 Flow 前置费用为 P+h*C_T，四 post 费为 P/P/P/2P，Stop 费 P，Reset 费 P 且物理时间不增。P=1/2000、h=1/4、beta=1/2。

源固定 n=2、k=1、budget=8。一次 Flow 最多消耗 3 单位；一次 Reset 消耗 1 单位。因此 n=1,k=1 节点剩余预算至少 5；k=0 节点至少 4。一层 Flow 加 terminal Stop 最多需 4；先 Reset 再 Flow 加 Stop 最多需 5。四个 child 虽有不同预算数值，均保留全部一层动作。

T=A、I=V 是 origin、曝光、原子和 transition 的共同不变性。Flow 后 raw=z 是源中的同一计算结果；Reset 只令 z 回同 theta 的 origin，raw 原样保留。这两种语义不能混用。

## 2. 一层净 child 与方差

n=0 时，Reset 保持 raw、之后只能 Stop，所以额外多付 P，被 Stop 严格支配。此处无需假设 raw=z。

因此 n=1 的 Flow 最优 children 都是 Stop。令 u=alpha_a/2、v=alpha_b/2，u+v=1/4，四净值为

\[
Y=C+u\eta+v\xi-P\eta\xi,
\quad C=-1+[(1-\alpha_a)a+(1-\alpha_b)b]/2-2P.
\]

两边际均为 1/2，E(eta*xi)=r。独立展开二阶矩得到

\[
V=(u-v)^2/4+r[2uv-P(u+v)+P^2]-P^2r^2.
\]

11 原子多付 P 的项和均值中的 -Pr 必须保留。u,v>0，且各自不超过 13/64<1/4-P，所以本行最大值减最小值恰为 1/4-P=499/2000。

## 3. 同一个最优 continuation 函数

对动作 A，r=3/16+a/8+theta2/128。V_r=2uv-P/4+P^2(1-2r)>0，可用 2uv>=39/2048、r<1/2 和 P/4=1/8000 直接证明。记 S=sqrt(1+V/h)，实数模型下

\[
\partial_aF_A=(1-x)/2-P/8-V_r/(32S),\qquad
\partial_bF_A=(1-y)/2.
\]

V_r<=1/32+P^2、S>=1 给出论文所列严格正下界；两偏导均小于 1/2。B 交换坐标。

固定 origin、theta2、theta3 时，raw=z 的 n=1 最优值 H_k 是 Stop、两个 Flow，以及 k=1 时 origin 最佳 Flow 减 P 的最大值。Reset 后直接 Stop 已被当前 Stop 严格支配。预算充分使这个表达式对本组所有可达预算相同。Stop 的坐标斜率为 1/2；Reset-Flow 项对当前 a,b 为常数。因此 H_k 逐坐标单调、逐坐标 1/2-Lipschitz；有限 max 的切换点无需普通导数。

## 4. 六对差值完整闭合

根四 child 具有相同 origin/fuel，且 raw=z，因此使用同一个 H_k。记其值 H00,H10,H01,H11，则 H00<=H10,H01<=H11；单坐标增量至多 alpha_a/2 或 alpha_b/2；对角增量至多 1/4。

扣 post 后四值是 H00-P、H10-P、H01-P、H11-2P。00–10 与 00–01 分别受 alpha_a/2、alpha_b/2 控制；00–11 的绝对差至多 max(P,1/4-P)；10–01 至多 max(alpha_a/2,alpha_b/2)；10–11 与 01–11 分别至多 max(P,alpha_b/2-P) 和 max(P,alpha_a/2-P)，也可安全放宽为相应 max(P,alpha/2)。

因为 alpha/2<=13/64<499/2000、P<499/2000，所有六对差值均不超过 **499/2000**。n=1 行已在第 2 节覆盖，n=0 无 Flow，所以结论覆盖此完整图的全部真正 optimal Flow 行与完整 theta 盒。

## 5. q/psi 推论与明确排除范围

对 D=499/2000，|Y_i-m|<=D、S>=1，故 1-beta*D<=q_i/p_i<=1+beta*D，即 3501/4000 与 4499/4000 两界。

概率切向余切可选 delta_i-beta*delta_i^2/(2S)，加共同常数不影响切向配对。delta 区间含 0、长度 D，其平方值跨度至多 D^2；故 span(psi)<=D+beta*D^2/(2S)<=D(1+D/4)=4241001/16000000。

**必要范围：** 四个 child 必须是真正同一最优一层函数的值；任意不同 own 子策略、跨 theta 独立选出的区间端点、未资格的近似数组不满足本证书前提。旧共同域和完整概率约束核在这些位置仍须保留。建议后继证书显式登记 optimal/raw=z/同 origin/预算充分四个条件，不删除原图或修改旧策略。
