# 固定 HOLD 策略的解析折扣上界

## 范围与状态

本片评价一个固定合法策略：当前执行候选动作 a，随后永远 HOLD。环境仍按声明的被动 tag/event/payload/observation 核演化；“HOLD”只固定实际 MEM，不固定理想目标或外部事件。

实现最多使用 8 个 tag 的三个标准精确线性系统（右端分别为 1、3、2 列），并将这个策略值作为既有无限折扣动作区间的上界。没有通用 POMDP 求解、无限策略树展开、模型估计、训练、D/E、native 或 owner 调用。

以下协议在首轮资格之前固定。本文中的调用数和计数是预注册规格，不是已通过的结果；实际状态、时间、源身份和失败均以 RESULT.json 与原始 CASE_RECORDS.jsonl.gz 为准。

## 1. 当前时刻与条件矩

初始 belief 已包含当前可见信息。根动作改变已知实际 Memory 后，就与当前 ideal belief 比较 loss；只有 t=1 才再沿外生核走一步。折扣矩均包含 t=0。

每个 tag 保存未归一化矩 w、v_f、m_f、s_f、v_l、m_l、s_l；均值/二阶矩把 invalid 值视为 0，并非条件均值。当前合法状态满足 v_f=v_l=v。根总质量为 W，初始 normalized MomentBelief 先乘 W 一次。

HOLD 保留矩；WRITE(p) 更新为：

\[
v'=w,\quad m_f'=m_f+p(w-v),\quad s_f'=s_f+p^2(w-v),
\quad m_l'=pw,\quad s_l'=p^2w.
\]

RESET 清零六个寄存器矩。此闭合依赖核在给定 tag 后不依赖理想 MEM 数值/实际动作，以及 loss 可分为两个槽的平方和 validity 项。内存相关观测、动作相关核或未保留的交叉 loss 不属于该合同。

## 2. 转移矩阵与六个折扣向量

取所有声明 source tag，按列 source、行 target 装配：

- T：全部 edge probability；
- H：只累加理想 HOLD；
- W_j：只累加理想 WRITE 的 probability·payload^j，j=0,1,2；
- A=H+W_0。

T 列随机；H/A 非负列次随机。W_1 可为负；W_2 也不应当作概率矩阵。当前零质量但将来可达的 tag 必须保留；完全不可达的声明类解为零。Model 要求每个 target 也有出边，所选集合对转移封闭。

一步递推为：

\[
w'=Tw,\quad v'=Hv+W_0w,
\]
\[
m_f'=Am_f+W_1(w-v),\quad s_f'=As_f+W_2(w-v),
\]
\[
m_l'=Hm_l+W_1w,\quad s_l'=Hs_l+W_2w.
\]

对 0≤γ<1 定义 Z_x=Σ(t≥0)γ^t x_t。有限 payload 界保证绝对收敛；T/H/A 的列 1-范数≤1，故标准 I−γK 系统可逆。得到：

\[
Z_w=(I-\gamma T)^{-1}w,
\qquad
Z_v=(I-\gamma H)^{-1}(v+\gamma W_0 Z_w),
\]
\[
Z_F=(I-\gamma A)^{-1}\bigl(m_f+\gamma W_1(Z_w-Z_v)\bigr),
\quad
Z_{SF}=(I-\gamma A)^{-1}\bigl(s_f+\gamma W_2(Z_w-Z_v)\bigr),
\]
\[
Z_L=(I-\gamma H)^{-1}(m_l+\gamma W_1Z_w),
\qquad
Z_{SL}=(I-\gamma H)^{-1}(s_l+\gamma W_2Z_w).
\]

实现用普通 Fraction Gauss–Jordan，先解 Zw，再将 Zv/ZL/ZSL 的三列合并求解，最后解 ZF/ZSF 两列。逆记号不是要求显式构造矩阵逆。

Σ_tag Zw=W/(1−γ) 是独立恒等式。Z 是 occupancy moments，不是 normalized MomentBelief；它可大于 1，均值可以为负，不能用 probability validator 或静默截断。

## 3. 固定实际状态的值与根修正

根动作后的实际 Memory 为 x=(x_f,x_l,y)，y 表示 paired validity。其固定状态 query loss 的折扣和是：

\[
L_x(Z)=\frac1{10}\left[
\frac{(x_f^2+x_l^2)\Sigma Z_w-2x_f\Sigma Z_F-2x_l\Sigma Z_L
+\Sigma Z_{SF}+\Sigma Z_{SL}}{B^2}
+2y\Sigma Z_w+2(1-2y)\Sigma Z_v
\right],
\]

其中 B=payload_scale。有效的零值与 invalid 必须区分。

HOLD 每阶段 calls=2，故从 t=0 起固定 HOLD 的值：

\[
J_H(x)=L_x(Z)+(2c/5)\Sigma Z_w.
\]

原 transition 返回根 action a 的 actual-after x_a 与 calls k_a：HOLD=2，WRITE=4 或5，RESET=4。根 action 后恒 HOLD 的完整值：

\[
U_H(a)=J_H(x_a)+Wc(k_a-2)/5.
\]

根修正不乘 γ、不除几何分母，也不再加一次当前 loss。γ=0 时退化为原三动作 immediate 值。

固定未来动作不需要未来真实 event、observation 或 hidden tag；因此可以直接边际化所有可见分支。它是允许信息结构中的合法策略，故每个根动作的无限最优可见策略值 Q*(a)≤U_H(a)。这不等于求出了任意自适应策略的最优值。

## 4. 收紧区间与动作判定

对同一次保留的 generic 子调用区间 [L_a,U_a]：

\[
L'_a=L_a,\qquad U'_a=\min(U_a,U_H(a)).
\]

两者都约束同一 semantic context，所以包含关系保留。新代码检查 upper≥lower；若违反则拒绝，不 clamp。

重新用新界选最小 upper（同值取最小索引）。对比更早候选必须严格 upper<lower，对更晚候选允许 upper≤lower，才证明 HOLD/WRITE/RESET 固定 tie 顺序。否则 gap=U'_candidate−min L'；仅 epsilon>0 且 gap≤epsilon·W 才发行 epsilon_action。未证实时 action=None。

W=0 先验证输入，返回形式零值/HOLD，不代表真实 owner 动作；不除零。无限 API 的 γ=1 一律拒绝，包括 W=0 或 c=0。若每轮实际选择在同一正确模型下均满足统一归一化界 ε，原条件性重复规划界 ε/(1−γ) 可继续使用；模型漂移、owner 失败或采用其他动作时不能套用。

固定 root-HOLD 值已经从 t=0 求到无穷，应直接参与 min；不能再次乘 γ^(h+1) 或再加 finite Q。对固定 generic 区间必然收紧，但解析开销可能减少同总预算下 finite 部分的额度，不声称同 B 支配旧 standalone。

## 5. 一个联合逻辑预算

外层先预留64个后处理单位，给解析 evaluate 上限 B−64。解析实际用 h 后，给原 generic 的上限是 B−64−h；最后总账本为 h+generic 实际工作+新 post 实际工作。没有重新启动一份完整 B。

新后处理的静态控制流计数是 exact=18、nonexact=21、formal_zero=0。资格会分别保存运行时的 post_work_0/18/21 观测；不把手算数字写成实测。

位数上限4096只覆盖输入和指定 checked checkpoints，包括矩阵、RHS、消元和最终结果，不覆盖每个 Fraction 临时整数。逻辑工作不包括所有验证构造器、Python 对象、序列化、独立 oracle 或 wall/CPU/RAM 消耗。系统虽小，接近γ=1或高位输入仍可能合理拒绝。

数值/工作异常不返回计划；不自动改预算、近似或重试。storage_limit 保留原有限有效区间，解析上界仍可收紧，状态也可能 unresolved。

## 6. 冻结资格设计

### 独立固定策略参考

qualification_cases.py 的六个机制覆盖 WRITE/RESET、同可见观测的隐藏机制、当前缺失但随后可达 tag、全部8 tag及正负 payload、最大 scale=2048、不可达声明类。

参考用完整理想 Memory triples 沿被动边做有限闭包，硬限48状态，以独立前向消元/回代计算 occupancy，再按字面 loss/calls 和每个 tag 的原状态汇总矩。它不导入生产 transition/loss、_event 或六矩方程。from_belief 只用于构造被测输入；参考本身直接使用 full belief。因此逐 tag 对照也检查被测输入投影与后续矩传播。

主网格6×4折扣×3成本×4质量=288次；近端γ=2^-20和1−2^-20再12次；6组 observation 双射重命名并逆置 edge 顺序，共12次评价。90次独立参考、312次解析评价，逐次精确比较三个 costs 和全部声明 tag 的七个矩（参考未访问的不可达 tag 以零行对齐）。

### 小类无限最优参考及 adapter

沿用固定的四个静态 ideal、固定可见输入 fixture。其独立 functional-graph oracle 仅有2/3/2/4个实际状态，逐一评价9/27/9/81个 stationary policy 并验证该小类 Bellman 等式。4×4γ×3c=48次，合计1512个 policy；不是通用部分可观测求解器。

adapter 网格：

| 组 | 固定调用数 |
|---|---:|
| 48个参考 × h0/1/2 × 3正质量 × expansions0/1/4/13 | 1728 |
| 上述参考 × h0/1/2 × 3正质量 × epsilon1/100和1，expansions13 | 864 |
| 48个参考 × h0/1/2 × 零质量 | 144 |
| 固定 storage_limit 的3质量×4节点上限 | 12 |

共2748次正常 adapter 调用；检查真实小类无限值包含、严格tie、epsilon/no-action、质量缩放、同context预算前缀和完全有限展开后的h嵌套。其内部 HOLD 值另外与四fixture的字面恒定阶段值及原子矩直接比较。

另20组同总预算比较：四fixture分别使用128/256/512/2048/1M，old generic与new adapter各一次，共40次尝试。完整保留返回结果或 BudgetExceeded，不预设谁更好，也不据此宣称加速。

37个固定拒绝覆盖类型/范围、γ=1且零质量/零cost、原质量/scale/tag绑定、工作/节点/展开参数，以及合法4096-bit输入导出的超宽精确结果。负均值、随后可达tag和8tag属于合法通过组，不作为非法输入拒绝。

完整成功运行预计3261条原始记录。PROTOCOL.json 保存各组公式、常量和期望计数；脚本校验命名case、常量、拒绝清单和完成计数与协议一致。

## 7. 取证、失败与结论限制

执行必须使用新输出目录且禁用 -O，因为独立参考含 assert 边界。入口先核当前七源和所有依赖固定pins，再导入指定路径模块。保存完整当前源、前后身份、每条结果/参数/逻辑计数、JSONL.gz、进度和 RESULT。

普通Python失败保留当前参数、当次已返回结果和 traceback；最后再次核源身份。不会改案例重试或覆盖失败。外部kill可能只留下最后flush的记录/进度，不是PASS，也不声称断电安全。实际runtime原始receipt/log由root另行收集。

本片只给声明模型下一个固定合法策略的精确值及其动作上界用途。没有新增 D/E、训练、模型估计、native、owner、真实任务收益、通用算法或 RSI 结论。
