# 动态 NDU 分配 V1 / V2：独立数学审阅

**最终结论：V2 在已声明条件下通过；没有剩余必修项。**
原 V1 的两项域合同缺口及反例完整保留。作者 V2 只作五块文字变更，没有修改原求解器、四模态合同或既有实际结果。
本轮完整阅读原稿、V2、四份直接依据；V1 有32项手审（30项条件成立、2项必修），V2 有10项差异复核全部通过。
身份记录含五原件的24项字节/哈希/引用检查。全程无候选、参考数值、Python AST、导入、测试、模型、provider 或 ref 操作。

## 1. 原件身份

| 原件 | Git blob | 字节 |
| --- | --- | ---: |
| 动态稿 V1 | 6ed67b0be52da33c19c7791b11e1c2b45614d4e5 | 12858 |
| 动态稿 V2 | 490c2dab518bf279505052069543728b5cea6e98 | 14153 |
| tree_solver.py | ddcd7f372c5e8a67538e31d65bfdde720f3dc1f1 | 5034 |
| four_contract.py | 2a81319695a53f1fccffd69c459e0a35b0b17ed3 | 8695 |
| 静态联合控制 V2 | b74e607d1c0854f802c4c4b433bbafd5dd8e9cf3 | 9672 |
| 终值族接口设计 | af014dc7de1dad3f44fac1ae1fc6a2bec664d321 | 16732 |

V2 SHA256：16b5c1b198a080d509c8318ffadad0c2fb9fa09de930d08b3ad887d710f2cff5。
V1 身份、完整审阅和反例分别保存在 INDEPENDENT_REVIEW_V1.json 与 INDEPENDENT_SOURCE_IDENTITY_V1.json；V2 差异保存于 DELTA_REVIEW_V2.json。

## 2. 已关闭的两项问题

**R1：lambda 的非负前提。**
原实际 profile 是 rho=0.02、lambda=0.005、beta=0.1，正 lambda 成立。V1 仅展示 beta 范围和 rho-lambda 下界，不足以在一般参数域推出其 C。
纸面反例取 lambda=-1、rho=0、beta=0，仍满足 V1 展示的不等式，但 h(u)=u-logcosh(u)、C=1/2。
令 z=h(-1)=-1-logcosh(1)，有 -2<z<-1、g(z)=-1。
因 logcosh(1)<1，|g(z)-g(0)|=1>C|z|，故原参数泛化不成立。反例不涉及数值求根。
V2 显写 lambda>=0；实际正 lambda 原字继续固定，R1 关闭。

**R2：返回包围须交盒后递推。**
若精确备份为0，l_B=-5、u_B^+=0 仍满足 V1 的向外不等式，但直接取 lower 会失去下一层的 M4 前提。
原 tree_solver._backup 已执行 intersect(inverse(target), VALUE_BOX)，不是旧源码错误。
V2 明确先保存原端点，核完整原 rhs，再把返回包围交 [-4,0]；空交/反序拒绝，以交后端点递推。不能先裁非法 rhs。
真实备份与政策值本就在盒内，合法输出交域不排除真值、不增加宽度，也不改变 lower 的政策见证。R2 关闭。

## 3. 风险算子、费用和 TV 常数

原算子保留 delta=1、h(u)=(1+rho)u+lambda logcosh(u) 及 R_p=m-beta(sqrt(1+variance)-1)。
固定 p 的坐标导数为 p_i[1-beta(x_i-m)/sqrt(1+v)]。M4 盒与 beta<=1/4 使其非负，导数之和为1，零质量坐标亦成立。
沿盒内线段积分得到 sup 范数1-Lipschitz；常数保持与单调性给 min x<=R_p(x)<=max x。

lambda>=0 时 h'>=1+rho-lambda>1，所以 g 递增且 C-Lipschitz。
logcosh(4)<=4 给 h(-4)<=-4-4(rho-lambda)<=-4-1/32；因此全部真实 rhs[-4-1/32,0] 合法。
非负确定费用及费用上限不可省略；随机费用和相关性需要另一个明确共同 law 合同。

TV 定义为半 L1。沿 p_t=(1-t)p+tq，均值变化率<=4TV。
v_t'=sum(q_i-p_i)(x_i-m_t)^2，中心变化的额外项为0；平方范围[0,16] 给 |v_t'|<=16TV。
sqrt 导数<=1/2，故 A=4+8beta 成立。该常数安全，不声称最紧。
共同有序语义轴不可省略，零质量项保留。于是共同盒上的联合界为
|B_p,c(x)-B_q,d(y)|<=C[||x-y||inf+A TV(p,q)+|c-d|]。

## 4. 静态参数、动态动作与完整政策

固定完整图、政策域、预留后预算和 n 个真实备份时，K_n<=C(K_(n-1)+A L_P+L_c)。
解为 K_n=C^n L_G+(A L_P+L_c)sum_(j=1..n)C^j；对同一政策集合取 max 非扩张。
这不使 max 政策目标变凹。若参数改变硬预算、合法动作或 owner，必须重新绑定问题。

有限状态、非空紧动作域、连续 p/c 使逐状态最大值取得。
“真实状态”必须按全文可见状态要求解释：actor 可取得的受控充分状态或可实现信念；不可见 latent 只可用于分析。
动态政策类须允许条件拼接；共享 DAG 应保持同一版本后继政策表。共享神经权重的非拼接政策族不自动覆盖。

固定子值向量的动作 Lipschitz 常数 alpha=C(A L_P+L_c) 正确。
完成点 lower 必须绑定真实动作与全部后继政策；全目录 upper 覆盖所有单元，未处理和剪枝区域不能消失。
先保存子覆盖后替换父，所有实际工作和失败成本保留，失效 lower 不得跨资源版本继续参加 max。

命题4成立时，eta_n 应表示同点两侧总数值增宽：
(B(L)-l_B)+(u_B^+-B(U))<=eta_n。
每个完成单元的上下差因此<=C D_(n-1)+eta_n+alpha_n r_B。全部相关单元完成后，取最大 upper 得全局递推。
若分别给两侧各一个 eta，需计2eta。未知0上界的未完成覆盖不满足该小 gap 前提。

## 5. 一次终值量化与模型误差

完整 G 仅做一次 floor(TG)/T，raw/tick 均合法，终点差在[0,1/T)。
相同 w、law、fee、政策下，单调性和 C 收缩给 J_tick<=J_raw<=J_tick+C^n/T。
随机支路不破坏证明。要求所有路径恰 n 次真实备份，包括真实 WAIT；早停或不等深须使用节点递推。

完整共同域上的终值、law TV、费用误差给
E_n=C^n epsilon_G+(A epsilon_P+epsilon_c)sum_(j=1..n)C^j。
该界同时适用于相同政策及共同最优值。若来自统计校准，须有覆盖相关行、动作、版本及自适应选择的共同事件。

同一点估计 tick 图给 l_tick、u_tick 及完整政策后，
真实 raw lower=max(-4,l_tick-E_n)，真实单元 upper=min(0,u_tick+C^n/T+K_hat r_B+E_n)。
模型误差两侧通常表现为2E_n，tick 只有一份单侧误差。
未知条件律、费用、未来漂移或自然校准不能填0，也不能由访问均值替代完整域界。

## 6. W1 替代的条件

对任意耦合，令 Delta=V(Y)-V(X)、Z_t=V(X)+t Delta。
风险导数为 E[(1-beta(Z_t-E Z_t)/sqrt(1+Var Z_t))Delta]，系数绝对值<=1+4beta。
若 V 是 K-Lipschitz，则风险差<=(1+4beta)K E d(X,Y)；对耦合取下确界即得 W1 界，再乘 C。
不要求最优耦合取得，但须有有限距离界和已证明的子价值正则性。

相同动作域及统一状态常数给 K_n<=C[(1+4beta)K_(n-1)L_P^s+L_c^s]；动作方向同理。
状态依赖动作集、reset/first-passage、硬预算跳变、编码抽象仍需另证。
有限视界允许常数增长；没有无限时域收缩或一般平滑 HCSN 保证。

## 7. 接受范围

V2 保留原 profile、旧 horizon<=4 API、原 H36 成功商图及旧实际。
本审阅接受条件性的有限动态控制与误差传播数学，不接受真实模型/概率/费用已经校准、owner 已接通或全部神经权重全局最优的结论。
固定 P256、输入位宽、100M、截止和存储帽均不因数学收敛而改变。
V1 和两项反例留作历史；V2 本次没有新增实验或实现。
