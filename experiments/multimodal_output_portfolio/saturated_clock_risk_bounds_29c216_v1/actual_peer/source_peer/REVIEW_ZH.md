# 严格饱和风险与有限网格全局界：独立源码和数学审阅

## 结论和实际范围

对冻结 MF `498120a1a256c2badea97157ba48463e6485068250bff87ef6a25005585d391f` 的 12 个成员、单文件入口 `1339d6d00098265954f1d2e2aa4d7f0173c66bc6ea8592bf146db74f3ab758f6` 完成独立静读。在本协议明确的精确有理输入、固定六案和保全合同内，**未发现确定的数学或执行接线阻断**。

此处没有导入候选或调用 sqrt、strict_exp、risk、QP、qualify。仅做源码读取、JSON/AST、SHA256，以及入口中源代码压缩载荷的 base64/zlib 解码和原字比较。35 个 metadata 谓词通过；8 个 Python 文件只解析 AST。未使用 H、Git、网络、模型、native、codec 或目标。

根已报告唯一 ROG 作业 `1a2b93706da-49c7-11db` 成功及归档 SHA。本报告首先关闭源与推导审阅，**不以根的消息代替本线对实际归档和返回的独立验收**。实际证据另行只读审查并另版保存，不修改本目录或冻结源。

### 逐字覆盖

完整读取新 `risk_bounds.py`、`experiment.py`、`run_once.py`、`ENTRY_TEMPLATE.py`、`build_entry.py`、原 `allocator.py`、完整 `kl_portfolio_once.py`，以及理论、两个协议和来源/静态审查 metadata。旧 KL 文件完整读取，但本任务只对被新运行路径消费的 `Interval`、rational、outward、strict_exp、project/unproject 建立数学和 ABI 结论；不把未调用的旧 KL solver、资格矩阵或多进程 runner 再次批准为本次科学工作。

13 个嵌包成员（12 源成员加 MF）逐字等于冻结目录；单文件入口严格等于模板仅替换三个字面量。没有执行 builder、入口或 source runner。详见 `SOURCE_IDENTITY_REVIEW.json`。

## 1. sqrt 与 exp 的包含关系

`risk_bounds.py:38–51` 对精确 `s=n/d` 先求 `N=floor(n*2^384/d)`，再取整数平方根 m。由 `m²≤N<(m+1)²` 可得 `m/2^192≤sqrt(s)<(m+1)/2^192`；仅当 `m²*d=n*2^384` 才合并上下端。判断 exact 不使用近似比较。s∈[0,1024] 保证上端≤32，指数参数 `2*x_hi≤64`，与原 strict_exp 门一致。

s>0 而下端为零的风险调用会在 **sqrt 返回已同步保全之后**拒绝。固定 s=2^-386 的 sqrt 为 2^-193；其相邻 dyadic 端点是 [0,2^-192]。拒绝这个输入而不提高精度是既定合同，不是数值失败后缩小科学矩阵。

原 `kl_portfolio_once.py:152–181` 的正指数先二分到 y≤1/2，按 192-bit 定点上下取整递推 64 项。下端有限和不超过真值，上端第 65 项由上一项上界推出；尾部每步比率≤y/66，故使用 `T65_hi/(1-y/66)` 是完整解析尾界。最多七次平方始终正，向外取整保持包含关系。负输入倒数交换两端；本新 risk 实际只需要非负指数端点。

`outward` 与新 `_out` 对负数采用 floor / ceil，不是向零截断；当上下端精确相等时直接保留原有理数仍严格，不要求必须是 dyadic。没有调用浮点 sqrt/exp，也没有将区间中点当真值。

## 2. g、g′ 与曲率

令 x=√s、t=tanh x、c=1−t²、φ(s)=tanh²√s。正 s 上

\[
 \phi'(s)=\frac{tc}{x},\qquad
 -\phi''(s)=\frac{cN}{2x^3},\qquad
 N=t-x+3xt^2.
\]

直接求导得 `N′=2t²+6xtc`。利用 0≤t≤x、0≤c≤1，得到 `0≤N′≤8x²`、`0≤N≤8x³/3`，所以

\[
 0\le-\phi''(s)\le\frac43,
 \quad 0\le g''(s)\le\frac{4A}{3},
 \quad g=-A\phi.
\]

零点可由上述可去奇点或 Taylor 极限得到 φ′(0)=1、φ″(0)=−4/3；源码解析分支 `g=0, g′=−A, g″=4A/3` 正确。A=0 分支在整个能量域恒为零，不需要做两个指数调用。

原 exp 返回给出 E=e^(2x) 的包围，再使用在 E>0 上递增的 `(E−1)/(E+1)` 得 t 的区间；c 的上下端必须反向取 `1−t_hi²`、`1−t_lo²`。源码随后把两个非负区间相乘，**没有错误地假定 t(1−t²) 在 [0,1] 单调**。除以严格正的 x 区间时下端用 x_hi、上端用 x_lo。乘 −A 时再次交换端点。

从曲率界及零点初值积分得到

\[
 \max(0,s-2s^2/3)\le\phi(s)\le\min(s,1),
\]

\[
 -A\le g'(s)\le\min(0,-A+4As/3).
\]

`risk_bounds.py:98–101` 与这些解析区间相交有效；交集空时原 `Interval` 构造拒绝，未调宽。原 primitive 保留 g/g′、sqrt、两 exp 原返回和所有中间区间，不只是一个预测误差大小。

## 3. 有限 q 网格为什么能给全域界

明确条件为 `d_i,k_i>0`、`u_i,v_i,B,A≥0`，可行集 `0≤r≤u, kᵀr≤B`；数学本身可取任意有限维，这个执行器沿用原 QP 的 1–4 维、256-bit 输入门和固定矩阵。仅 a 可带负号。源不是对任意未验证 dict 的新公共通用求解服务。

所有可行能量满足

\[
0\le v^Tr\le\bar S=
\min\{v^Tu,\ B\max_{u_i>0}v_i/k_i\}.
\]

active 为空时上界为零，源码另走解析退化。对正域，g 是凸函数，因此它在 q∈[0,Sbar] 上的切线的上确界等于自身。在 `q=vᵀr` 达到等号，从而在两个紧集间交换 max 得

\[
J^*=\max_q\{c(q)+W(a+g'(q)v)\},\qquad c(q)=g(q)-qg'(q),
\]

W 是原对角预算 QP，不含启动费。这是全域恒等式，不是“找到一个不动点就最优”的陈述。

源码在每节点用 `g′_hi` 形成 marginal。因 v、r 非负，W 对各 marginal 单调，且 q≥0，`g_hi−q*g′_lo+W(a+g′_hi*v)` 是该节点真值的上界。原 QP 返回的 price μ 又代入独立的分离式对偶表达，验证 primal=dual；这一步没有第二次搜索最优 r。

对真实最优 r*，选择最近网格 q，使 `|vᵀr*−q|≤δ`。积分曲率余项给

\[
g(v^Tr^*)-[g(q)+g'(q)(v^Tr^*-q)]\le M\delta^2/2,
\quad M=4A/3.
\]

于是 max(node_upper)+Mδ²/2 是全局 upper。源码 δ=Sbar/[2(count−1)] 与含两端点的等间隔网格相符。

第二种 cell upper 也有效：`c′(q)=−qg″(q)≤0`，而 W(a+g′(q)v) 随 q 非减。因此一个 cell 内可用左端 c 的 upper 加右端 W 的 upper。第三种二次 upper 利用 g≤0、只保留 r_i≥0 并放宽箱/预算约束，得到 `Σ max(a_i,0)²/(2d_i)`。取三者最小仍是 upper。

每个候选 r 是原 QP 的完整可行返回；在其真实能量再次调用 risk 后用 `quadratic+g_lo` 得 lower。0 也可行，额外见证事前固定。最终 lower 是这些可行下界的最大值；upper−lower **包含** primitive 区间误差，不只计网格 Taylor 项。所有 case 原返回保存后才验证顺序、KKT、对偶和可行性。

## 4. 非凹零锚反例、退化与 K

R01/R02 的 risk 恒为零，原 QP 的解 `(1/2,1/3)` 消耗 5/6<1，值为 13/72。此处省去重复网格由解析恒等式支持，不是按结果早停。

R03 的充分严格凹性门 `χ=1−(4A/3)Σv_i²/d_i=91/96>0` 正确。对 R04，χ=−1/3 本身只表示这个充分门不成立，但该例的实际 `H″(0)=−d+4Av²/3=1/12>0` 另行证明非凹；同时 `H′(0)=a−Av=−1/4096`，零锚 QP 返回零并不能认证全域最优。

固定见证 r=1/16 的正下界也有完整解析依据。在 x≤1/4 上 `t≥(47/48)x`、c≥15/16，代入 N′ 并积分给 `−φ″≥21385/18432>9/8`。因此 `H1(r)=r−r²/2−φ(r)` 满足 H1(1/16)≥1/4096；R04 的 H=(H1−r/1024)/4，得 **3/65536**。无风险二次上界严格小于 1/8。它们支持 R06 的给定粗区间，不能代填实际 risk/solver 返回。

R05 的 a 均负且 g≤0，r=0 的全局最优值确为零。

`experiment._qp` 构造原 Problem 时 activation_fee 固定为零，并使用 `continuous_rates`；K 仅在 `startup` 对最终 `[L,U]` 应用一次 `max(0,J−K)`。U≤K 给 idle（含相等），L>K 给正候选，其余 unresolved。R06 的三个状态只检验同一个预先证明的粗区间与三个固定 K 的逻辑，不是宣称实际求解后仍 unresolved。sunk 或别的现金位置费用不能借这个公式抹去。

## 5. 完整原请求和返回的保全

新 `Trace.call` 的实际顺序是：append call metadata → 完整 request 写入/fsync/字节读回 → function → 完整 return 写入/fsync/字节读回 → returned/retained/last_return → 后续域检查。sqrt、两个 exp、risk、QP、startup、matrix 和完整 case 都通过这条边界。case 检查在完整 case 返回保全之后。

原 Fraction、tuple、list、Interval 带不同 tag；反向还原后重新投影的全字节往返与 EOF 是最终门。浮点返回先保留 hex（NaN/Inf 仅语义，不冒称 payload 原字）再拒绝。一个原函数正常返回但未如期抛异常，也先保存完整返回再判失败。R06 的 expected ValueError 要求 `operator_returned_before_error=false`；内层 sqrt 返回和异常均保存，不发生 exp 调用。

原 QP 的内部 KKT 检查仍在它自身函数内，不会凭外层保全合同声称一个尚未返回的内部对象已保存；其完整正常返回则在新的外层检查前保存。新对偶表达、网格组合和普通有理算术不是另一个 QP 请求。

静态计数：133 QP，266 risk requests（265 正常返回加 1 预设拒绝），sqrt≤261，exp≤520，startup8，matrix1，case6，named总≤1195；Trace 的硬限仍是1300。每个正能量正 A 的完整风险返回恰有两个 exp，sqrt 数还多出那个故意拒绝的前缀。`whole_qualification` 另有总请求事件，不冒充 named function call。

真实 exp/sqrt 数由保留的零分支确定，不能把上限写成实际值。源码中的完整计数门及 `no_unretained_return` 只在六案执行完成后检查；提前失败不补齐、不重跑、不缩小矩阵。

## 6. 单进程资源与最终成功合取

入口 create-only 安装全部 13 源成员、逐字验证、限权，再在同一进程用 runpy 执行原字 runner。它把真实准备起点传给110/140秒wall合同；CPU100/120秒与512MiB在准备阶段已设，未另给 child 预算。旧 KL vendor 虽有多进程代码，新链没有调用其 runner 或 solver。

新 runner 的数学错误会写失败前缀，finally 完整关闭/读回 journal、保留 CALLS/INDEX/READBACK、核 source-after，再写 RESULT 和完整 ZIP。归档将所有 raw originals 流式写入，核全成员 SHA/CRC/EOF，并重新盘点源目录不变。最终 receipt 在 ZIP 外，避免自引用。

`RESULT.passed_before_archive` 不是最终成功。必须同时要求：原 body 完整返回、无错误、typed全读回、源码不变、ZIP完整验证、最终 sibling receipt 成功，以及实际 normal exit0。若 receipt 写后读回出错，磁盘上早先的 true 也不能越过 normal 的失败退出。ZIP+receipt 合计≤25MiB，raw+ZIP+receipt+3MiB预留≤64MiB；collector只收ZIP和receipt，不重复raw目录。

极端硬kill/存储失败不保证生成最终ZIP，协议已明确；不能把部分归档或早期RESULT提升为成功。入口在源身份/资源准入阶段的失败可能尚未建立完整 raw 目录，这些也是“无成功证据”的失败，并非数学被执行后省略返回。

## 7. 接口结论

该新片严格处理的是固定输入的独立 clock 径向风险与局部率分配全局包络。它没有替换旧 C0/MM4/B2/N7 的 law、目标、价格或样本，没有学习/验证真实 a、v，没有全模型/硬输出质量/IEEE 全图结论。

数值上下界若要给后续控制器消费，必须保留输入/source/normal/完整返回绑定，以及实际 `[L,U]` 和 K 的同一现金位置。此处的“正候选”是已证明的局部数学问题收益，不是自然任务或部署收益。没有需要更改冻结源的确定问题；实际六案输出及最终 normal/receipt 仍按独立证据层验收。
