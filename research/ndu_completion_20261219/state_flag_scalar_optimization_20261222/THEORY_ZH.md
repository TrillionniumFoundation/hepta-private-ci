# 固定完整树的单参数 actor 编辑：梯度、改善界与接受合同

状态：SOURCE ONLY。只读固定源码，没有解码结果数组、运行模型、求导器或优化器。本稿不改变旧 99 格点结果及其 c_accept=0。

## 1. 作用位置与冻结范围

[S1] model.py 的 context/features 给出 96 维特征：0…15 为 h，16…25 为 one-hot token，26…89 为 image，90/91 为 used_T/used_I，92 为剩余预算，93…95 为所选 token 概率与 confidence。actor 三列为 STOP/T/I，三阶段合法集是 {S,T,I}、{S,I}、{S,T}。
[S2] edit_from_original 只改
\[
\alpha_{90,I}(c)=\alpha^0_{90,I}+c\,s_{90},\qquad b_I(c)=b_I^0+c\,m_{90}.
\]
m、s 是固定 mean/scale，b 是 bias。对实数标准化式 l(x)=((x-m)/s)^\top\alpha+b，恰有 Δl_I=c x_90=c used_T。故 root/post-I 不变，post-T 的 I logit 加 c，STOP 不变。
这不是 F64 逐位恒等式；[S2] 单独记录 root/post-I drift、位差和 post-T shift residual。

本子问题冻结 encoder/body、两个 heads/refiners、h/cache、p0/pt/pit、image 表、mean/scale、输入、费用和评分参数。[S2] 每批先建一次树，[S3] 从原 STEP600 副本进行编辑和恢复。
分别讨论该 digits 模型的仿射期望 J 与已声明的全局 CEγ；CE 不是一般递归 NDU 的替代定义。实际搜索 γ=5，一个 c 对所有输入共用，actor 没有读取真标签。

## 2. 充分统计量与完整费用

对输入 b 的 post-T 历史 h=(旧 token i,新 token j)，令
\[
w_{bh}=p_0(i)\pi_0(T|i)p_T(j|i),\quad d_{bh}=l_I(h;0)-l_S(h;0),\quad r_{bh}(c)=\sigma(d_{bh}+c).
\]
w 是进入二选一之前的物理概率，在此子问题不依赖 c；S/I/IT 其余路线固定。
T/TI 净回报 R^S、R^I 含整条路径费用，MAC 为 9568/14496，所以
\[
\Delta R=\Delta G-4928/200000=\Delta G-77/3125.
\]
当前 TI 图像给定 h 后确定。若扩展后仍有物理随机分支，下文必须取条件指数矩，不能用 exp(−γ E[R]) 替代 E[exp(−γR)]。
[S1] 的 G=1_{j=label}(1-weighted_pixel_error)，故错误 token 下 ΔG=0、ΔR=−77/3125。正确 token 的 ΔG 仍须实际叶值，不能由 TI 命中率或总质量推回。

## 3. 两种目标的完整一维导数

仿射期望
\[
J_b(c)=C_b+\sum_h w_h\{R^S_h+r_h(c)\Delta R_h\},\quad
J_b'=\sum_h w_h r_h(1-r_h)\Delta R_h.
\]
J_b'' 的每项再乘 (1−2r_h)，故 |J_b''|≤L_b^{aff}:=¼∑_h w_h|ΔR_h|。ΔR 全同号给单调性；混合符号不保证凹或单峰。

对 γ>0，令 A_h=E[e^{−γR^S}|h]、B_h=E[e^{−γR^I}|h]，O_b 为其余路线指数矩：
\[
M_b=O_b+\sum_h w_h\{A_h+r_h(B_h-A_h)\},\quad C_b=-\log M_b/\gamma.
\]
\[
M_b'=\sum_h w_h r_h(1-r_h)(B_h-A_h),\quad
C_b'=-M_b'/(\gamma M_b),\quad
C_b''=\{(M_b'/M_b)^2-M_b''/M_b\}/\gamma.
\]
M_b'' 每项再乘 (1−2r_h)。目标 f=N^-1∑_b C_b 应平均逐输入导数，不能先平均 M 后取 log，也不能以固定 critic 的 OCE 改善替代 CE 改善。
[S2] coefficients/proposal 已对应这些冻结系数，并保存提案与实际 actor 数值差；原搜索没有用提案值代替实际排名。
令 D_b^±=∑_h w_h r_h(1−r_h)max(±(B_h−A_h),0)，则
\[
f'=(N\gamma)^{-1}\sum_b(D_b^- -D_b^+)/M_b.
\]
错误 token 的 B−A>0，进入 D^+；正确 token 若净增益不足也进入 D^+。只看正确 token 有利分支会漏掉真实费用方向。

## 4. 全域 CE 下曲率界与可验证一步

每路径至多访问一个可编辑 post-T 二元节点。令 V∈{0,1} 标记访问，a=1 表示 I；回报不直接依赖 c，故完整路径 score 及导数为
\[
S_c=V(a-r_h),\qquad S_c'=-V r_h(1-r_h).
\]
以 \widetilde P_b(d)=P_b(d)e^{−γR_b(d)}/M_b 倾斜，直接微分有限和得到
\[
C_b'=-E_{\widetilde P_b}S_c/\gamma,\quad
C_b''=\{E_{\widetilde P_b}[Vr_h(1-r_h)]-\operatorname{Var}_{\widetilde P_b}S_c\}/\gamma.
\]
S_c∈[−1,1] 给 Var≤1，且 0≤Vr_h(1−r_h)≤¼。因此平均逐输入后仍有
\[
-1/\gamma\le f''\le1/(4\gamma),\qquad
f(c+\delta)-f(c)\ge f'(c)\delta-\delta^2/(2\gamma).
\]
若冻结系数的正总质量是与 c 无关的常数，归一化只加常量，导数与改善差不变；这不把数值未归一 law 宣称为精确概率 law。
多次可编辑访问、回报/encoder 变化或菜单切换时，不能直接使用上述常数。

若 |\widehat g-f'(c)|≤ε，则下界
\[
LB(\delta)=\widehat g\delta-\epsilon|\delta|-\delta^2/(2\gamma).
\]
当 |\widehat g|>ε，在预定区间取同号步长 |δ|=min{γ(|ĝ|−ε),该方向剩余区间长度}。只要 δ≠0，就有 LB>0，证明同冻结实数 CE 改善。γ=0 则用 L^{aff}，不把发散的 1/γ 界当有意义极限。

## 5. 最优条件与必要负例

有界闭区间上连续 f 有最大点。内点最大值须 f'=0；左端须右导数≤0，右端须左导数≥0。这些只有必要性。全区间导数同号给端点最优；另证 f''≤0 后驻点才有凹目标的全局结论。
反例：两等概率历史，r_1=σ(c−log3)、r_2=σ(c+log3)，回报分别 (R^S,R^I)=(0,1)、(1,0)。c=0 时 r_1=¼、r_2=¾。
仿射 J(0)=¼，c→±∞ 时 J→½，但 J'(0)=0、J''(0)=3/32>0。
令 t=e^{−γ}，M(0)=(3+t)/4、M(±∞)=(1+t)/2；CE 在 c=0 同样是严格局部极小。此为手算有限反例，不是当前训练数据的运行结果。
故导数零点、网格边界赢家或几步 Newton 都不能证明全局最优。若要求区间 ε_opt 最优性，可分段用中点 x、半宽 h 的上界 f(x)+|f'(x)|h+h²/(2γ) 覆盖整个区间；所有上界与已取点最大值之差≤ε_opt 才有该区间结论。数值包围与计算成本另计。

## 6. 平滑参考、F64、P* 与 q+ 分开验收

P_s 是声明的平滑实数参考 law；实际 F64 编辑与乘法形成 P_F64；P* 是逐保存 binary64 节点精确归一的树；q+ 为每正槽预留一格的新整数 profile。四者不默认为同一对象。
字面 F64 参数程序、q+ counts 没有上述普通平滑导数：分配区间内 counts 可不变，边界处跳变。q+ 不恢复原 F64 softmax 已舍为零的理想支持。
若有可靠界 |CE(P_s(c))−CE(P*(c))|≤e(c)，并有 |CE(q+(c))−CE(P*(c))|≤B(c)，则
\[
\Delta CE_{q+}\ge LB(\delta)-e(c+\delta)-e(c)-B(c+\delta)-B(c).
\]
同一叶 R、支持数≤10/3/10/2 时 TV≤25/Q；γ=5 且 5·span(R)<6 时可取 B≤(728/5)·25/Q。不使用续 actor 非法槽条件则取26/Q。
该界不包括库 exp/log、reward 或 cast 的数值误差。没有经核实 e/数值包围时，F64 指标改善只能称实测接受，不把有限容差检查称为真实实数改善证明。
旧 99 搜索因旧 q 不可用而 c_accept=0 仍是原结果；用 q+ 验收必须标为新 profile/方法。

## 7. 下一项具体实验接口

第一阶段只读取旧512训练输入的保存 BATCH：physical_p0/pt/pit_probability、p0_actions_{0,1,2}、p0_logits_{0,1,2}、quality/reward、ids；正确/错误分组另绑定原 data.npz 的 label/ids。[S3] 确已保存这些 BATCH 字段；本稿没有实际读取数组。
形成冻结系数后保存逐输入 M、D^±、g、上下曲率诊断及正确/错误 token 的贡献。不从概率质量总和反推分支生成质量；已观察 MNIST 也不充当新 holdout。
每 seed 预先固定区间、候选数上限和唯一择点规则。可由 LB 提名保守一步，或仅由缓存曲线提名更大步；无可靠数值误差界时，后者是提案而非保证。
原 edit_from_original 只接受旧 GRID={−32,−30,…,32}。连续新步须独立的新 profile/有限区间入口；若仍用旧 GRID，必须在投影后重算 LB，可能没有非零改善步，不能绕过旧入口或改写旧搜索。
第二阶段仅对原点和唯一提名 c 构造实际权重副本，用同一完整树重算三族 actor logits/概率和 bit drift，分别评分 P_F64、P*、q+。生成器/标准化参数、叶 G/R 首末不变，counts 总质量/支持核对后才接受。
预声明实测规则可要求训练平均 CE5 在 P* 与 q+ 都严格改善；并列、失败、不可计算或非正差则保留原参数。保存 G、MAC、净R、逐输入负差及全部 seed；严格数学接受使用上一节带误差的正余量。
这是0 BP、0新fit的参数方向实验。CPU算术、编译表、actor审计、I/O、wall/CPU全部记账；若需新body/image前向也计入。若在线部署规划，费用与时延须纳入请求账本。尚未固定/执行该实验预算，本稿不预写结果。

## 8. 全模型与一般递归 NDU 不能省的项

c 子问题只有局部 score，因 encoder、物理 kernel、payload 与费用已冻结。训练全部 θ/φ 时，initial encoder 随机项、token、actor、live h/cache/confidence 链，以及 R 的 pathwise/direct 项必须保留。
固定 γ 下完整 CE 梯度为
\[
\nabla_\theta C_b=E_{\widetilde P_b}[\nabla_\theta R_b]
-\gamma^{-1}E_{\widetilde P_b}[\nabla_\theta\log P_b].
\]
确定 encoder 的链进入两项；随机 initial state 还含其 law score。费用直接随参数变时计入第一项，动作选择改变的费用由完整 law 承担。
一般递归 NDU 使用实际聚合器 A_h 的伴随。仅 q_h 二元权重受 c 影响且终端子值冻结时，
\[
dV_{root}/dc=\sum_h\lambda_h r_h(1-r_h)
(\partial_{q_I}A_h-\partial_{q_S}A_h).
\]
λ_h=∂V_root/∂V_h 通常不等于物理到达 w_h。形成状态或其他直接参数也变时另加链；CE 曲率界不能推广为一般递归 NDU 改善界。
固定菜单/支持、可见信息、可付费完成性与版本是前提。共享 c 只给一个可实现网络参数方向，不等于可逐节点拼接的自由策略类。

## 来源与范围

SOURCE_BINDINGS.json 给出 [S1] model.py、[S2] state_flag_kernel.py、[S3] state_flag_runner.py、[S4] torch_objective.py、[S5] state_flag_io.py 的固定只读路径、bytes/SHA 和 q+ 组件身份。
没有修改旧 source/results，没有证明泛化、当前样本 Adam 改善、大模型优势或全神经模型全局最优。
