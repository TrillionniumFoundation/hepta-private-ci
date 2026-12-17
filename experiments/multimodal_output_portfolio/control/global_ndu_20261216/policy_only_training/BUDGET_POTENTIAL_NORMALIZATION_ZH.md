# 预算势归一化：费用 Bellman 的非放大误差传播

## 1. 固定目标与源码范围

本页研究 gamma=1、固定 eta>0 的完整费用终端 entropic partition；当前 teacher 的理想参数取 eta=7/10。
没有 AST/import、RNG、轨迹、积分、HIA 或训练执行，也不改已冻结首轮的 accepted=False。
变换把费用因子移到终端余额中，保持目标、动作和费用；不证明共享85参数全局最优。

本次实际读取的源锚：

- actor 39a098712a83959c9484a92588299a60b7d1aa37：BudgetProfile、fees、_run、static_stop。
- 实际单轮入口 f4bb6270d3d64887a20a66021149886129a082c5：ETA=0.7、BudgetProfile(gamma=1.0)。
- collector ab1ab98344b197e59ffae591afb2c5a2ec3bfba3：由实际 trace 重组费用，弃用旧自评分。
- policy 接口 e608fb62e6bfd9df7615c1b3eb3be48bbd24cae5：外部质量减累计费用。
- FINISH budget a98a8f811ffd4295b7ae9dc4b674e40a09a74356、execution 2e380e522a828b3a3d104eae350a8a2fe69c3ff2。
- 已审 Bellman 22d32dd71c6577bab5549bf122c6cc9559d7b5e9；量化证明 cc8f57e164865b94dc454e368417bdab0e8abe4c。

## 2. 两套账本、两个余额约定

原 actor 的 remaining 是排除 decoder reserve 的整数自由余额 r。
为得到下文 [0,1] 终值，本文主变量 b=r+d **包括尚未支付的 decoder reserve d**。
b 只排除已支付工作；在每个合法终止入口 b>=d，不只是 b>=0。

理想统一单价 rho=1/100，工作费用 c 对应效用费用 f=rho*c；记 h=eta*rho。
势为 Y=exp(-h*b)Z，工作费用因子为 exp(h*c)。
质量 Q 的系数仍是 eta，不能把质量也乘 h。

更一般地，设精确费用余额 beta，包括尚未支付的终端费用 reserve。
核心条件是每条转移逐点满足
\[
\beta'=\beta-f,\qquad f\ge0.                              \tag{1}
\]
可以取 beta=rho*b。异价时须另建精确 fee ledger，原整数 r/b 仍独立决定可行性。
BudgetProfile 允许不同价格，FINISH Fees 也独立于整数 work；共同单价不是这些一般 API 的自动性质。
随机费用允许，但 f 与 beta' 必须来自同一个真实 joint 转移；不先各自取均值。

状态仍须含 prompt、充分物理/信息状态、访问数和决定合法动作的历史；预算势不替代信息充分性。

## 3. 精确消因子与路径恒等式

初始化已付费后的 partition 记为 Z。对 action a，
\[
q_a[Z]=\mathbb E_a[e^{\eta f_a}Z(s',\beta')].
\]
定义 Y=e^{-eta*beta}Z。由 (1) 逐样本有
\[
e^{-\eta\beta}e^{\eta f_a}e^{\eta\beta'}=1,\qquad
e^{-\eta\beta}q_a[Z]=\mathbb E_aY(s',\beta').              \tag{2}
\]
不要求费用与 next-state 独立。所有事件、终止和存活分支须属于同一完整条件概率 law。

固定 policy 的混合、逐动作最小值及 T_R 的正齐次性给
\[
\mathcal B_RY=T_R\big((\mathbb E_aY_{\rm child})_a\big).   \tag{3}
\]
把各状态的最小值拼成 Bellman 需要策略类可按历史拼接。
原 shared85 类没有这项自动闭合性；每个固定 policy 的 (2) 仍成立，inf_phi 不能擅自移进每个状态。

若终止时剩余 beta_terminal 包含尚未付的 reserve f_d，终端质量为 Q，
\[
H(s,\beta)=e^{-\eta[Q(s)+\beta-f_d]},\qquad
Y^\pi=\mathbb E^\pi H(s_{\rm terminal},\beta_{\rm terminal}). \tag{4}
\]
因为非reserve已付费用和为 beta_start-beta_terminal。
未花余额仍在终端；该恒等式没有免除真实费用。

## 4. teacher 的全部费用时点

令 e=cost_init、p=cost_policy、d=cost_decoder，c_j 为 refinement 工作费用。
状态取在下一次 policy 调用之前。原程序先检查 H 与是否存在 p+c_j<=r=b-d。
若到 H 或无可行 refinement，直接解码：无 policy 调用、无 STOP 概率、无 policy 费。
否则先扣 p，再将扣后 remaining 传给 _policy；mask 为 STOP 加扣后可负担的 refinement。
显式 STOP 已付这次 p；refine 额外支付 c_j，更新一次选中 count/gap 并增加 step。
decoder reserve 在真正终止时消费且只消费一次。

在统一单价模型下，forced terminal 的规范化值为
\[
H(s,b)=\exp[-\eta Q(s)-h(b-d)].
\]
paid state 的 action-values 是
\[
v_{\rm STOP}=\exp[-\eta Q(s)-h(b-p-d)],\qquad
v_j=\mathbb E_jY(s',b-p-c_j),\qquad Y=T_R(v).              \tag{5}
\]
使用 after-policy 状态也可，但不能重复扣 p。
真正 static_stop 跳过整个 policy loop，值为 H(s,b)；显式 STOP 仍比它多乘 exp(h*p)。

当前 B=14、e=d=2、p=1、c=(2,3,3,4)，所以 r0=10、b0=B-e=12、h=7/1000。
初始化在进入 (5) 前已支付，完整根 partition 恢复为
\[
Z_{\rm root}=e^{he}Z(s_0,B-e)=e^{hB}Y(s_0,B-e).           \tag{6}
\]
根公共系数为 exp(49/500)=exp(.098)，初始化后的 Z 则只乘 exp(h*b0)。
encoder 不能同时在 action-value 和根因子中重收。

同一 Q 下，static 总费用4/100、首个 paid STOP 总费用5/100；
三次 TEXT 后 forced terminal 总费用13/100，最后 b=3、reserve=2、未花余额1。
(5)-(6) 恢复全部三项，不虚构第四次 policy 或免除 decoder。

若改用源代码的自由余额 r，不含 reserve，须改写 Y_free=exp(-h*r)Z。
其终端为 exp[-eta Q-h(r-d)]，且 Y_free=exp(h*d)Y；
根系数为 exp[h(B-d)]。两个约定各自正确，不能混用其终端与根系数。
collector 在 gamma=1 时重组 init+decoder+每个实际 event 的 policy/refine 费用；本页不改 trace/score/特征。

## 5. FINISH 的独立合同

FINISH 拓扑 reserve 一次真实终端 field 与 output，d_work=field+output。
进入 voluntary 节点须能再支付 policy+一次 CONTINUE field；否则 forced FINISH。
observation 使用扣 policy 前 remaining；callback 在 policy 已收费之后调用。保持该原观测约定。

CONTINUE 支付 policy+field，保留终端 reserve，前进到下一个 grid 点。
voluntary FINISH 支付 policy，再消费 reserve 的 field+output。
forced FINISH 无 policy 调用，仍支付 field+output；已有 u=1 不新增 field 查询。
fixed_plan 绕过 policy；offline_bank 的全枚举及多次 output 费用有独立账本，不能算一次在线费用。

若 common-price 合同确已成立，b 为包括 reserve 的总工作余额，强制终端值为
\[
H_F(s,b)=\mathbb E_{\rm FINISH}
 \exp[-\eta Q(s_{\rm end})-h(b-d_{\rm work})].             \tag{7}
\]
voluntary FINISH 用 b-p；CONTINUE 用 b-p-c_field；forced FINISH 不补 p。
若 field 与终端质量相关，保留完整条件期望，不能用 exp(-eta E Q) 代替。
式(7)限定 canonical 的 k<grid_steps 终止，确实消费一次 field+output；独立 u=1 低级接口须改用其实际终端费用，不能再收未调用的 field。

当前 Fees 直接给独立的每调用有理费用；一般应使用 (1) 的 beta 而不是强套共同价格。
可预先取 beta0=f_field+f_output+D(f_policy+f_field)，D 为可发生 voluntary decision 的上界，
另保留原整数工作预算；终端应用 (4)，其中 f_d=f_field+f_output。
该上界只是精确辅助费用账本，不增加实际调用预算、不免费获得未来 bank/target。

## 6. 统一值域和可编码尺度

若 Q∈[0,1]，费用非负，reserve 足额且未重复支付，则终端 beta>=f_d，
故 0<H<=1。完整概率平均、固定混合及 T_R 都保持这一范围。

对 teacher 的所有初始化后可达状态，d<=b_terminal<=B-e=12，因此
\[
e^{-\eta-h(B-e-d)}=e^{-77/100}\le Y\le1.                 \tag{8}
\]
它给一个无需数值积分的更粗有理外包 [1/3,1]：77/100<1 且 e<3。
这是理想共同费用与完整合法 law 下的解析范围，尚非 F64 程序误差证明。

有效规范化 action-value 区间可与 [1/3,1] 相交。
取共同 Delta=1/65535，所有合法槽可向外编码为
21845<=l_i<=u_i<=65535；T_21(l)*Delta>=1/3，避免量化制造零下界。
inactive 槽仍须满足既有五槽 u16 合同。真实 producer 与原范围不相交时应报不一致，不能裁成伪成功。
自然 FINISH 或不同 B/价格/Q 范围须重新推自己的正下界，不能照搬1/3。

## 7. 非扩张与有限 rank 误差

完整条件概率核质量为1。真实截尾的未归一子核质量<=1；遗漏尾部须另有边界。
对同一状态、合法动作、账本和 kernel，
\[
\|\mathcal B_RY-\mathcal B_RW\|_\infty
 \le\max_a\|\mathbb E_a(Y-W)\|_\infty
 \le\|Y-W\|_\infty.                                      \tag{9}
\]
固定 policy 同理。原 Z 空间相当于加权范数 sup exp(-eta beta)|Z-W|。
这是势变换本身给出的非扩张；共同终端误差可原样传到根，不推出无条件严格收缩。

设 rank0 是终端、所有 continuation 降 rank。终端误差<=epsilon0，
rank j 的统一 one-step residual<=epsilon_j，覆盖相应全合法状态/动作/历史，则
\[
\|\widehat Y-Y\|_{\infty,\ {\rm rank}\le D}
 \le\epsilon_0+\sum_{j=1}^D\epsilon_j.                    \tag{10}
\]
不额外乘 D，也不补早停后的费用。
当前可取 rank=min(H-step,floor((b-d)/(p+min c_j)))，初值不超过3。
所以统一 residual epsilon 时为 epsilon0+3epsilon；完整根 Z 误差再乘 (6) 的 exp(.098)。

若有正外包 [L_Y,U_Y]，恢复 Z 的公共因子在 eta^{-1}log(U_Y/L_Y) 中抵消。
实际入口只构造一次 BudgetProfile(gamma=1.0)，未覆盖默认 B=14、e=d=2 或价格，
并把同一个 profile 传给全部 train/heldout prompt 的 incumbent、candidate 与 static 调用；
本轮16个 heldout prompt 因而确有同一 exp(hB) 根因子。
一般 prompt x 必须恢复 Z_joint=sum_x omega_x*exp(h_x B_x)*Y_x；
若 B_x 或价格映射不同，不能直接对 Y 无权平均再乘一个共同因子。
若仅 e_x 改变而统一价格及总 B 不变，根因子仍为 exp(hB)，初始化差异留在 b0,x=B-e_x；
异价初始化则必须回到 (1) 的真实费用账本，而不是沿用该简化式。

## 8. 量化、odds 与层间宽度

量化器须接 (5) 的规范化 action-values，不能漏费后直接借用旧 q。
已审精确 helper 对五槽公共 Delta 给
\[
L=\Delta T_{21}(l)\le T_{e^3}(q)\le U=\Delta T_{20}(u),
\quad U-L\le\Delta\max_{i\in A}(u_i-l_i)
              +\Delta\,\operatorname{span}_A(l)/150.     \tag{11}
\]
u16/有理域、原件来源及 native 正确性条件仍独立存在。

若下一层统一宽度为 w，完整 kernel/终端处理额外引入 action 区间宽度<=nu，
则 max_i(b_i-a_i)<=w+nu，一般区间向外舍入给
\[
w_{\rm parent}\le w+\nu+2\Delta+
                  \Delta\,\operatorname{span}_A(l)/150. \tag{12}
\]
各层可按 (10) 累加；同一 R 的点量化宽<=Delta 不能代替混 R21/R20 的全部宽度。
按 (8) 剪入合法范围时，最后 odds 项还不超过1/225，但 producer 原区间宽度仍须计入。

probability-box LP 的 mass 必须是未加权概率，并与 tail 联动覆盖完整质量；
payoff-weighted M 不是概率，随意重归一截尾 kernel 会改变目标。
原129项固定候选图不覆盖完整 statewise Bellman，不能只换其 policy 系数就得到全类下界。
R21 的放松下界可作原85类乐观界；R20 statewise 上界不自动是 shared85 最优值上界。
类内 gap 仍须结合原类中一个真实候选的上界；本页不填补其状态覆盖/物理积分缺口。

## 9. 额外 STOP 前提与失效边界

若终端 H 精确固定、范数只度量未知 continuation，STOP 始终合法且 p∈P_R、K<=5，
则 p_STOP>=1/[1+(K-1)R]，可额外得到 continuation 系数<=1-1/(1+4R)。
R21 给84/85；forced terminal 系数0。这依赖精确势差、uniform STOP mass、固定终端三项条件，
不是预算变换单独保证的全问题严格收缩；终端误差变化须另计。本文主结论保留 (10)。

必须保留以下反例/限制：

1. eta=1、初始费用余额 beta=1、Q=0、reserve=0：立刻 STOP 的 Z=1，先付1再终止的 Z=e。
正确终端 Y 分别为e^{-1}和1；若两者都写成1，就错误消除了费用差。
2. 势符号改为正会留下 exp(2eta f)。混用含 reserve 与不含 reserve 的余额也会错误收/免终端费。
3. work 与 fee 单位不能混；gamma!=1 时须另用根单位折扣费用、时间状态和 terminal discount 证明。
4. 实际 actor fees() 是 Python F64 乘法，collector 又作 F64 累加/减法。
binary64 .01 的精确数 rho_F=5764607523034235/2^59；
RN(3rho_F)=17293822569102704/2^59，比3rho_F少2^{-59}。
故理想共同有理价的抵消不是旧 F64 forward 的逐字身份；累计费用/质量舍入还须另界。
5. 若 d_error=f+beta'-beta 不为0，规范化后的 kernel 因子是 exp(eta*d_error)；
只能按 sup_a E exp(eta*d_error) 控制。|d_error|<=delta 时可放大到 exp(eta*delta)。
独立 fee ledger 也须精确更新，或保留该残差；不能自动覆盖旧 forward 的全部舍入。
6. 物理时长不是费用/折扣；encoder 跨 replicas 缓存不取消每轨迹 logical init fee。
失败若未事前定义完整 totalized payoff，不能丢弃失败路径再声称原概率 kernel 完整。
7. 加权误差恢复到 Z 单位仍可能放大；归一化不凭空提升 q producer 精度、不解决共享参数表达或自然任务最优性。
eta=0 需独立均值极限；连续 prompt 泛化、未知 law 数值偏差和本轮 accepted 状态均未由此改变。
