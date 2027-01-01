# H36 完整图仿射包络与有界细化：独立数学审阅 V1

结论：PASS_MATHEMATICS_WITH_DECLARED_SCOPE。未发现需要修改 449a26cac7306bf67eef88f57bdf7f55e1ba50a1 正文的数学必修项。
本接受限于原 H36 冻结、服务成功条件、记录质量的确定性模型。它不是新求解器实现接受、完整图实际执行或 owner 采用许可。
审阅者为 General；作者 ROOT。原稿与所有旧源码均未修改。

## 1. 原件及阅读范围

主稿 H36_FULL_GRAPH_ENCLOSURE_V1_ZH.md：449a26cac7306bf67eef88f57bdf7f55e1ba50a1，8663 B，131 行。
SHA256：823e25d3f68696dbe1ee2a7f9de9f4a96ff2c7554fe49e54fda15c2337fd8430。
逐字阅读主稿全部章节，并重新全文阅读以下 12 个原运行模块；独立 Git 回读与原 source96 对应正文相同：
graph_input、policy、numerics、common、interval_fixed、elementary、tree_contract、tree_solver、four_contract、quality_contract、quality_graph、controller_state。
全部精确路径、Git、UTF8 bytes、SHA256 和行数见同包 SOURCE_IDENTITY_READBACK_V1.json。
source96 为 a0fb7a73cc3b3f2bf14faedb8f2163214840c7fa；本次未重新声称全 96 件 fresh 语义审阅。
旧 H36 source96 独审及其容量文字修正仍保留；本稿未改变其生产、测试、原件容量或调用数。

## 2. 三个需要明确保留的证明细节

### 2.1 负值方向和程序域

原参数字为 rho=3f947ae147ae147b、lambda=3f747ae147ae147b；二者尾数相同而指数差 2，所以精确 rho=4lambda。
lambda 的正规数指数为 -8 且尾数严格大于 1，故 lambda>1/256；没有把显示十进小数当精确参数。
对 u<=0，a_plus*u<=h(u)<=a_minus*u。两次除数均正，因此 y/a_minus<=g(y)<=y/a_plus；负值顺序正确。
h'(u)=1+rho+lambda*tanh(u)>=1+rho-lambda>1，且 h 在两端无界，所以数学逆及其单调性成立。
h(-4)<-4-4(rho-lambda)=-4-12lambda<-4-3/64<-4-1/32。
因而真实 terminal/child 在[-4,0]、fee在[0,1/32]时，整段 v-c 落在 h([-4,0]) 内。
这证明实数不变域，不替代原程序 inverse 对实际向外 target 的准入；其数值门仍可拒绝并必须保留失败。
graph_input 对 fee 的原宽门不足；正文已要求新入口核真实 ticks 及完整转换区间，不能把 tree_contract 的相交归一化当成坏输入修复。

### 2.2 TAIL 按实际 slot 计费

four_contract.slot_fee(p,"wait")=DISPATCH_TICKS+holding(p)，WAIT 不增加 progress，故固定 p 的后缀 fee 恒定且非负。
但真实 slot 每次 WAIT 增加 1；controller_state 校验 tail_remaining=36-slot，TAIL 不等于瞬时 Emit/Stop。
因此 n 必须取 36-实际slot；进入 TAIL 之后禁止用 36-sum(progress) 重算。
负终值 G 已包含一次终止损失及 cleanup/close；WAIT 后缀只再扣各时隙 fee，不重复终值。
q=1/a，P_{n+1}=q P_n、S_{n+1}=q(S_n+1) 恰给 P_n=q^n、S_n=sum_{j=1}^n q^j。
因此 Phi_n=P_n G-c S_n，n=0 返回原 G；不是少扣或多扣一次 WAIT。
即使未经截取的线性下界低于 -4，数学归纳仍成立：它保持非正，式(1)在整个非正实数域成立。
该数学扩展不许可在程序中用域外点调用原 inverse。按已证不变域截取界仍然合法。

### 2.3 细化区间与下界政策必须配对

设孩子记录满足 L_c<=V_c(pi_c)<=V_c^*<=U_c，并保留 pi_c 的完整版本。
原 horizon-one 单动作求解接孩子区间 [L_c,U_c]，不仅包住 g(V_c^*-c)，也给出
returned.lo<=g(V_c(pi_c)-c)<=g(V_c^*-c)<=returned.hi。
这是同一个单调算子、同一真实 fee 下的两条关系；没有把最优孩子冒称低界政策的真实值。
若新返回区间与旧动作区间相交，下界取两者 lower 的最大值，但必须保留取得这个 lower 的旧或新完整政策。
例如旧 lower 较大时不能把该下界直接改标为新孩子政策。正文“每条低界保留可行政策”及“保存当时子版本”足以要求这一点。
上界无此政策选择歧义：两份上界均覆盖同一动作的最优续程值，故取最小仍有效。
记录的孩子 L 只升、U 只降；旧父界仍由当时的有效孩子界及政策支持。因此延迟向父传播只损失紧度，不损失正确性。
若要输出一张当前统一 DAG 政策，可按当前每节点下界见证向后重建；或保留完整旧政策版本。
不能只更新数值标签而丢掉政策依赖，也不能把完整图上界改称该低界政策的精确值。

## 3. 逐项审查

| ID | 结论 | 独立核查点 |
|---|---|---|
| M01 | PASS | 来源是明确 source96 和同版本质量目标；未将旧 binary64 plan 值用作 P256 端点。 |
| M02 | PASS | 原 rho/lambda 字严格满足 rho=4lambda，a_minus/a_plus 为正且均可精确落在 P256 网格。 |
| M03 | PASS | h 全实数严格单调及满射，数学 inverse 存在；实现仍限原 M4 域。 |
| M04 | PASS | 0<=logcosh(u)<=-u 在 u<=0 成立；a_plus*u 是下侧，a_minus*u 是上侧。 |
| M05 | PASS | 解 y=h(u) 后式(1)的两侧方向正确，未因负 y 把上下界颠倒。 |
| M06 | PASS | 唯一确定成功后继的真实方差为零；不授权跳过原 tree solver 的 p=1 向外矩运算。 |
| M07 | PASS | h(-4)<-4-1/32 的严格余量和共同域证明成立。 |
| M08 | PASS | 原 graph fee 宽门与新 c<=1/32 门被明确区分，原真实 ticks/完整转换区间均须检查。 |
| M09 | PASS | 原 div 接受严格正分母区间；a 两端为点值，式(2)可直接向外舍入。 |
| M10 | PASS | 未进 TAIL 时 slot=sum(progress)；已进 TAIL 时必须使用真实 slot。 |
| M11 | PASS | 固定 progress 的 WAIT fee 恒定，但每个 WAIT 仍有 dispatch/holding 费用且占一槽。 |
| M12 | PASS | G 包含终值 cleanup/close 一次；TAIL 展开不再重复扣终值。 |
| M13 | PASS | Phi_n 的几何和指数、费用系数和 n=0 情形正确。 |
| M14 | PASS | 线性下界域外时的归纳仅使用全非正数学式(1)，未据此扩大旧 inverse 程序域。 |
| M15 | PASS | P/S 递推各多乘一次 q 的位置正确；分别预计算两组 n=0..36 即可。 |
| M16 | PASS | G/c/q 的区间相关性只带来外包围变宽；完整 interval 乘加减不会把相关角误作精确值。 |
| M17 | PASS | 每个服务状态服务动作与 TAIL 的完整合法目录由原合同固定；零剩余槽直接终值。 |
| M18 | PASS | 服务边严格推进层数，TAIL 为吸收后缀；完整有限图反向 Bellman 最大值取得。 |
| M19 | PASS | 在该确定、状态充分、费用/终值固定的模型内，历史依赖选择不能超过 Bellman 值。 |
| M20 | PASS | 原动作顺序 firstargmax 下界可给完整取得政策；不是每条区间各自事后选择。 |
| M21 | PASS | 共享子节点的同一后继/费用/终值允许一致 DAG 反馈政策；没有概率耦合行的问题。 |
| M22 | PASS | [-4,0] 截取以已证不变域为前提，下界截高或上界截低仍覆盖真实值。 |
| M23 | PASS | 真实 owner 可行集仅为图政策子集时，图 U 仍给上界；图下界政策不自动获得真实可行性。 |
| M24 | PASS | family 下界只有在同目标/费用且实际可行时才并入 L_best，所选完整政策身份保留。 |
| M25 | PASS | 孩子最优区间与低界政策可同时用于一次 h1 细化；完整配对推导见§2.3。 |
| M26 | PASS | 动作界相交、节点 max lower/min upper 必须保留下界来源政策版本，正文明确要求保存。 |
| M27 | PASS | 由旧有效证据取 max lower/min upper 得单调细化；尚未传播的父界仍有效。 |
| M28 | PASS | max_a g(z_a)=g(max_a z_a) 仅用于共同 g 的同层一槽预像；正文正确排除 TAIL 宏及异 profile。 |
| M29 | PASS_WITH_IMPLEMENTATION_PENDING | 没有已兑现的全图 Work/容量/CPU 上界，也没有静默修改 100M/期限/200000 原 reservation。 |
| M30 | PASS_WITH_SCOPE | 原质量是 OFFLINE_REPLAY_SUPERVISION_ONLY；自然条件校准、失败模型、图外动作、owner 新采用及收益均未宣称闭合。 |

## 4. 接受范围与后续实现义务

接受式(1)–(6)、TAIL 闭式区间、全图反向下/上界及取得政策、原 family 合并与保留证据的单调细化。
“完整政策上界”限定同一已声明 H36 图及冻结成功条件模型；不包含一般神经参数最优或真实在线自然输入的条件价值。
如果 owner 施加了历史依赖的额外限制，仍可用放宽图 U，但任何实际 L 候选必须独立核其整条未来路径可行性。
如果实际已在 TAIL，当前值使用其真实剩余槽直接算后缀；不得重新启用该 progress 对应服务态的服务动作。

实现阶段仍须明确：
1. 原 graph/read-only owner/source 与每条 terminal/fee 的全量先准入；不要依靠数值区间相交把坏费用修回域内。
2. 所有行动上下界与下界政策版本成对保存；取交后仍保留真正支持新 lower 的政策。
3. 原 p=1 h1 solver 的完整数值痕迹、reservation、首错及晚检查失败保留；不因实数方差为零自动跳过运算。
4. 真实 Work 原语/表/图/细化/原件费用表和硬容量先冻结；不得把原 family 的 180 次或原 8MiB 帽冒充全图成本。
5. 原 100M、绝对 deadline、已尝试不退款和 owner pending/ack 恢复不变；本稿不给 dispatch 或重规划许可。

这些是正文已有界限在源码中的落实条件，不是本轮发现的新数学反例或扩大范围要求。
没有要求增加实验案例或更改任何旧冻结包；代码实现与普通测试尚待独立分配。

## 5. 本次操作范围

实际操作仅 Git immutable 原文读取、文本身份比较、UTF8 字节数/SHA256/Git blob 元数据计算，以及创建本审阅原件。
主稿 1 件和本轮相关原运行源 12 件均独立 Git 逐字读回；全部 12 件与 source96 中已保存正文匹配。
0 Python AST、import、fixture、candidate、reference、根求解、模型、native、测试、provider、owner 观察、Git ref 修改。
不把 ROOT 提供的旧实际接纳消息升级为本审阅者重新验证实际结果；旧实际及 UNKNOWN 状态原样保留。
