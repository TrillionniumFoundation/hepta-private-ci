# 固定策略 NDU 链的 interval-input 验证器：预实现合同与归纳证明

## 版本边界

这是在 c767 单节点资格之后拟构造的独立验证器。c767 的 6 文件冻结、15 次实际求根与两个数值拒绝均不改。新验证器只复用其已固定的向外 Decimal 算术、原 F64 word 准入和稳定系数公式，不调用其 point 求根过程。

已封存 c767 value/JVP 仅作为有限点提议。向父节点传递的是新构造的 U/Z 区间，不能用 child midpoint 或旧 F64 返回值冒充精确 child 状态。本协议规定独立验证器的目标、准入、预算和通过条件；实际是否通过须由另存的执行原件决定，源码存在本身不代表通过。

## 1. 所认证的数学对象

固定有限 topology、策略、槽数和一条参数方向 t。每个叶节点给出区间 U_i 和 Z_i，包含真实终值 V_i(0) 与该同一方向上的导数 V_i'(0)。叶值为非正；Z 可以有任意符号。

各节点的 h,rho,lambda,beta,c、rates、fees 与它们对 t 的总导数由调用者给定。数值词义为原 finite F64 word 的精确有理值，h>0、rho>=lambda>=0、beta,c>=0、rates/fees>=0，且 exact h*sum(q)<=1。未来参数扰动的可行性由调用方证明；固定原三时期夹具和单侧零-rate 资格会另给明确邻域。

本验证器不认证条件律统计校准、不求解控制 argmax、不认证 argmax 的可微性，也不推导新的 Bellman 最优性。它验证这一固定问题的递归 value/JVP 包含。

## 2. 每个 Euler mark 的联合输入

对 event mark m：

- p_m=h*q_m，dp_m=dh*q_m+h*dq_m；
- p_0=1-sum(p_m)，dp_0=-sum(dp_m)；
- event Y_m=U_dest(m)-fee_m，DY_m=Z_dest(m)-dfee_m；
- no-event Y_0=U_source，DY_0=Z_source。

p/dp 全为 Fraction，精确满足 p>=0、sum(p)=1、sum(dp)=0。一次事件费用只减一次，不另乘 h。running cost 另由 h*c 和 c*dh+h*dc 表示。

每个 Y 的上端必须 <=0。区间类型必须有限、有序；source/destination 排除 bool，且在范围内。不得按 p_m=0 删除 mark，因为其 dp_m 可以非零。

## 3. 成对方差及其方向导数

对点值 y,z，有精确恒等式：

v = sum_(i<j) p_i*p_j*(y_i-y_j)^2，

dv = sum_(i<j) [(dp_i*p_j+p_i*dp_j)*(y_i-y_j)^2
               +2*p_i*p_j*(y_i-y_j)*(z_i-z_j)]。

证明由 sum(p)=1、sum(dp)=0，展开成 E[y^2]-mu^2 及其导数即可。均值和其导数为 mu=sum(p_i*y_i)、dmu=sum(dp_i*y_i+p_i*z_i)。

对区间差 DeltaY 使用专门的 square enclosure。区间跨 0 时平方下界为 0；否则取两个端点平方的向下最小值；上界为端点平方的向上最大值。不能用一般区间乘法的负下界冒充平方下界。dv 中 dp_i*p_j+p_i*dp_j 可带符号，按有符号区间乘法计算；不能沿用方差的非负权逻辑。

当两个 marks 指向同一个 child id 时，共享 child 值和导数可作精确符号消元：

DeltaY = fee_j-fee_i，
DeltaDY = dfee_j-dfee_i。

这只消共享状态，不合并不同费用 marks。不同 child id 即使当前区间或中点相同，也不能擅自宣称它们是同一个变量。

所得 mu、dmu、v、dv 区间可忽略剩余相关性而形成保守外包围。v 的下界由非负权与平方构造保证非负；dv 不作非负截断。

## 4. 父根与父 JVP 的包围

继续使用 exact m=1+h*(rho-lambda)、A=h*lambda、dm=(rho-lambda)*dh+h*(drho-dlambda)、dA=lambda*dh+h*dlambda、d(hc)=c*dh+h*dc。

L(u)=log((1+exp(2u))/2)，H(u)=m*u+A*L(u)，D(u)=m+A*L'(u)>=m>=1。

从 S=sqrt(1+v) 的向外区间和 risk=v/(S+1)，构造 RHS=mu-beta*risk-h*c。由于净 atom<=0、beta,c>=0，真实 RHS<=0，故真实父根非正。

有限提议 uhat 只给一个候选点。独立向外残差 R=H(uhat)-RHS_interval 包含所有允许 child 真值产生的残差。由 H'>=m，所有真实父根都在

[uhat-maxabs(R)/m_lower, uhat+maxabs(R)/m_lower]。

再与全局界 [RHS_lower/m_lower, RHS_upper/(m+A)_upper] 及 u<=0 相交，得到父 U。运算均向外；舍入门使用向下容差，不信点残差为零。

用子区间的 mu/dmu/v/dv、父 U 和同一 profile 构造

N = dmu-beta*dv/(2*S)-risk*dbeta-d(hc)-U*dm-L(U)*dA，
Z = N/(m+A*L'(U))。

D 下界须严格正；否则带真实 work 拒绝。依赖性丢失只能扩大包围，不允许用中点回填来收窄它。

## 5. 递归归纳

叶 U/Z 的包含为基础。若每个 child 的真实 V,V' 已包含，则第 2–3 节给出的 law moments 区间包含父节点所用真实 moments 与总导数。第 4 节的单调 H 残差界包含真实父根；隐式微分公式与有正下界的 D 给出真实父 JVP 包含。

反向归纳覆盖全部有限层，最终区间包含真实固定策略整条链在 t=0 的 value/JVP。这里用的是 H 对自身 u 的严格递增性；不需要声称 Phi 对各 child 分量处于控制单调域。

若某层输入非法、门不足、算术失败或工作预算耗尽，则停止该链，保留所有已发生工作和部分记录；不能继续把未认证中点作为已认证 child。

## 6. 工作与资格

每个节点只作一次给定提议的验证，不搜索提议、不调用 c767 point inverse、不自动升精度。固定 96 位向外 Decimal，逐节点与最终的误差门为：

- max_distance(uhat,U) <= 2^-45*(1+abs(uhat))；
- max_distance(zhat,Z) <= 2^-42*(1+abs(zhat))。

相对于给定提议报告真实 value/tangent 包围，门不过即拒绝。node_enclosure_attempts、通过/拒绝、interval H/JVP、实际 exp/ln/sqrt、word 转换、pair 数与时间分开记录；不把无提议迭代误写成无计算。

本轮资格限定为 8 个新 node-enclosure attempts：原三期两状态链 6 节点、zero-rate 但 dq!=0 的闭式边界 1 节点、合法宽 child 区间应拒绝 1 节点。另两项纯矩检查覆盖跨零平方和同 child 的随机 fee；它们不调用 H 根检查。原五组/170 参考逆根不重跑，旧 Decimal80 只作诊断。

原三时期叶区间从原 F64 words 精确取得，提议来自已封存 c767 6 节点；最终对旧 forward 和 8 个差分记录作有限诊断，不把旧 Decimal80 点值称为严谨参考区间。新增闭式例用 Fraction 直接验证。

新源码、这些夹具、每层/最终阈值和完整调用上限须在实际运行前冻结，并先获独立数学与源码审阅。本协议不记录实际执行成功；实际状态只由单独的资格回执给出。


## 7. 固定执行、失败和费用合同

SOURCE_FREEZE.json 固定 9 件内容：interval_law.py、interval_node.py、chain_cases.py、qualify_chain.py、BASIS_PINS.json、本文件及 basis/ 下 c767 的 directed_decimal.py、exact_law.py、unscaled_jvp_v2.py 原字节。全部源和两个输入先核身份，再导入候选。组装辅助脚本不属于数学执行包；它只把这 9 件按同一冻结复制到新的目录。历史 c767 或 v1 源及结果不修改。

两个只读输入是 c767 原 RESULT.json 和原 JVP_QUALIFICATION.json，准确 bytes/SHA 见 BASIS_PINS。c767 原结果只提供 6 个给定 value/JVP 提议和夹具，原参考仅供有限诊断；本验证器不重新调用它们的逆求解器。所有 forward/root/residual 运算均只属于本次声明的 interval enclosure 检查。

若所有预声明分支按预期完成，工作为 10 次 law 构造、8 次 node enclosure（7 接受、1 预期拒绝）、22 个成对矩项、8 次同 child 符号消元、2 次含零概率的 pair 访问、22 次平方包围、188 次 F64 word 转换、36 次 child interval 检查、8 次 H residual 包围和 7 次 JVP 包围。两项额外纯矩检查各构造一次 law，不新增 H/JVP 资格。准入在 node 计数前失败时，已发生的 law 工作仍记录；不能把它当作零成本。

方差跨零和同 child 随机费用各保留完整矩记录；零-rate 边界保留非零 dp 对方差导数的贡献。宽 child 输入预期只触发 parent_value_error_gate，此时 guard_jvp_evaluations 必须为 0。任何意外拒绝、计数不符、超时或算术失败均使本次总资格失败，保留部分记录且不自动重试、不降低阈值。

所有 exp/ln/sqrt 计数来自真正调用处；代数分支不冒记未调用函数。law_seconds、node_seconds、node_call_seconds 分开报告，其中 node_call_seconds 覆盖该节点的 law 与包围过程，三者有重叠，不相加当总墙钟。总 elapsed_seconds 另覆盖资格、诊断、前后身份核验；进程外监督再报告整进程墙钟和退出状态。

内部 SIGALRM 上限 60 秒，外层监督上限 70 秒；单进程、1 CPU affinity、无线程池、无子进程、无模型/native/HIA/owner 调用。输出文件 create-only；已有同名结果时拒绝覆盖。信号中断保留实际发生的 law/node work，既不吞掉中断也不把未完成步骤记成接受。源码和两个输入运行后重核；已发生数值拒绝是该冻结执行的原始结果。

## 8. 可行方向与递归范围

原三期夹具逐项用精确 Fraction 检查两侧 |t|<=1/16：h、rho-lambda、lambda、beta、running cost、rates、fees 的相应正值边界以及 h*sum(q)<1 都保持，叶终值仍严格负；sum(dh)=0，因此总时域固定为 1。新边界例 q=0、dq=1 只证明右侧 t∈[0,1/16] 合法，不能把单侧导数资格改称双侧方向资格。

逐层 U/Z 是数值和输入误差的保守外包围，不能作为额外随机 latent、概率样本或统计风险重新加到 v 中。pairwise v 使用原冻结 p；区间宽度只影响该有限问题的算术包含界。最后一层给出整条固定策略链的包含，是因为实际沿每一层传递 child U/Z 并完成归纳；若把它们换成 midpoint，便退回 c767 的单节点给定 F64 输入范围。

本协议不声称有限 fixture 覆盖所有条件律、所有 profile、控制策略最优性或完整多模态模型训练闭合。计算预算、精度或门不能支持的合法输入应带成本拒绝。
