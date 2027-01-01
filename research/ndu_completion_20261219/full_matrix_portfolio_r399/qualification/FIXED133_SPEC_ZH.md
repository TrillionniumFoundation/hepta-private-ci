# Full-matrix 与同事件 affine portfolio：固定 133 项资格规格
状态：SOURCE_ONLY。本文冻结有限菜单，不宣称任何候选、参考、owner 已运行。旧 e938 草稿保持 UNRUN；唯一待审源码为 final_v2/qualify_full_portfolio.py。

## 1. 范围、身份和调用约定
本资格只验证明确给定的有限原子 law 上的精确有理算术、完整交叉矩、费用接合与一项 N32 内层优化。它不建立真实 encoder、生成器、在线统计校准、费用测量、HIA 执行或共享参数训练的准入。
四个 runtime 的顺序是 joint_moment_state、full_matrix_state、risk_interval、qualify_full_portfolio。前三件原字不改。入口只有 qualify(report)，report 必须是新的 exact dict。
公共调用计数为 133 entered、102 returned、31 exact ValueError。正常/拒绝按函数分别为 reduce 11/13、evaluate 46/6、risk 43/9、difference 2/3。101 条独立参考记录为 11 条逐原子全有序矩、46 条逐原子 payoff 与中心方差、43 条已保存根整数的平方见证与端点、1 条独立 sqrt(17) 整数根。参考 sqrt 仅最后一条实际调用 isqrt；不调用旧资格。43 个正常 risk 各应为 13 Work.op 和 1 次候选 isqrt。九个 risk 拒绝都必须停在 root_witness 为空的位置。
所有数值常量使用 Fraction。三个特意错误的 float 输入 1.0/0.5/0.5 只作为拒绝材料，原始类型和 repr 单独保留，不作精确数值接纳。dataclass 在 journal/prepared_result 与返回对象中递归转为 type/fields；Fraction 本身留给 owner 的十六进制无损 JSON 编码。

## 2. 正常菜单与独立期待
下列 count 均为整数 multiplicity，未写的 fee 为零。Γcomp 是逐坐标上界，ΓΣ 是总 exposure 上界；二者不可互换。每条被调用函数及其完整输入、journal、返回、参考先保留，再做断言。

| 家族 | 原子、支持与 continuation | 期待及调用 | 累计 |
|---|---|---|---:|
| F01 | count=1 的 X=(1/2,0),C=1/4 与 X=(0,1),C=0；Γcomp=(1,1),ΓΣ=1,Cmax=1/4；v=(-1,-1/2) | reduce/evaluate/risk；μ=-5/8,q=13/32,var=1/64；β=1/4,δ=1/192，ψ=2，F=-481/768 | 3 |
| F02 | count=1 的 X=(0,0),(1/2,1/2)；Γcomp=(1,1),ΓΣ=1,Cmax=0；v=(-1,-1) | reduce/evaluate/risk；μ=-1/2,q=1/2,var=1/4；β=1,δ=1/12，F=-7/12 | 6 |
| F03 | count=1 的 X=(1/2,0),(0,1/2)，支持与 v 同 F02 | reduce/evaluate/risk；μ=-1/2,q=1/4,var=0，F=-1/2。与 F02 相同 m 和 A 对角，A12 分别为 1/8、0；H(u)=2u 专门例的值差 1/24 | 9 |
| F04 | difference(F02,F03,value_box=(-1,0),β=1) | payoff box=[-1,0]；mean_error=0,centered_second_error=1/4,variance_error=1/4,risk_function_error=1/8。错漏上三角 offdiag×2 会给 1/16，小于真实 F 差 1/12 | 10 |
| F05 | 确定 X=(1,1),Γcomp=(1,1),ΓΣ=2,Cmax=0；v=(0,0) 与 (1/4,1/4) | reduce、两个 evaluate；triple 为 (0,0,0)、(1/2,1/4,0)。H=2u 增益 1/4；误把 ΓΣ 当逐分量 1 仅得 1/8。这里没有 H 求值调用 | 13 |
| F06 | 公平 X=0,1；真实 fee C=X，ΓΣ=Cmax=1，v=1；另以相同 X 错冻 C=0 | 真实 reduce/evaluate 得净 payoff 恒零；错误费用 law reduce/evaluate/risk 得 μ=1/2,q=1/2,var=1/4,β=1,δ=1/12,F=5/12。共5调用，不能把数值 fee=0 当真实账单已付零 | 18 |
| F07 | u=0 与 u=1 各为确定 X=u,C=0,Γ=1,v=1 | 两组 reduce/evaluate/risk，F=0 和1；中点复用 F06 的公平 law 值5/12<1/2，显示 law 随 allocation 改变时不能外推凹性；不增加中点调用 | 24 |
| F08 | 共同 law X=(0,1),(1,0)，各count1，Γcomp=(1,1),ΓΣ=1,Cmax=0 | reduce一次；v=(0,1),(1/2,1/2),(1,0) 各 evaluate/risk。β=1,δ=1/12，F 为5/12,1/2,5/12；中点严格优于端点平均 | 31 |
| F09 | 共同 law X=(1,0),(1,1)，各count1，Γcomp=(1,1),ΓΣ=2,Cmax=0 | reduce一次；j=0..32 每项 evaluate/risk，详见下一节。67调用 | 98 |
| F10 | 64个相同count1原子，d=8，X=(1/8,...,1/8),C=1/4；Γcomp=(1,...,1),ΓΣ=1,Cmax=1/4；v=(-1,...,-1) | reduce/evaluate/risk，再同 moments difference、box=(-1,0),β=1/2；μ=-5/4,q=25/16,var=0，risk用β=1/2,δ=1/8，F=-5/4；difference payoff box=[-5/4,0]，四误差全零。四 Work.op 精确为7634/320/13/464 | 102 |

独立 reduction reference 不调用 full.evaluate 或候选公式：对原 atom/count 逐项累加 m、完整有序 d×d 的 A、b、c0、d0，再逐项比对返回的 lexicographic 上三角。独立 evaluation reference 先构造每原子的 Y=X·v-C，计算均值、二阶矩，再第二遍计算 Σp(Y-μ)^2；不把 q-μ² 复用为其方差参考。
43条根参考不调用候选 root 或新的 isqrt：读取已保存 floor k，再从输入 variance/δ 重新构造 n,d,S，并核 k²d≤nS²<(k+1)²d，以及 exact-square 分支、全部根字段、目标身份和有向 F 端点。该有限见证不是用 overlap 代替包围证明。

## 3. N32 的解析与离散选择规格
w=j/32，v=(-11(1-w)/20,-w)。每个 j 的精确均值 μ=-11/20+j/640，var=j²/4096，q=μ²+var，β=1/2，δ=1/8，precision=32。
F(w)=-11/20+w/20-(sqrt(1+2w²)-1)/16；
F'(w)=1/20-w/(8sqrt(1+2w²))；
F''(w)=-1/[8(1+2w²)^(3/2)]。
唯一连续最优 w*=2/sqrt(17)，F*=-(39+sqrt(17))/80。曲率绝对值≤1/8，故 continuous-to-grid gap≤1/(64·32²)=2^-16。
每个候选返回 [L_j,U_j] 严格包围 F(j/32)，宽≤βδ2^-32=2^-36。j=0 的 exact-square 根允许区间宽为零，不能错误要求所有点严格正宽。选最大 L，遇平手取最小 j；另独立按 U 选择，二者都必须为16，且 L_16>max_{j≠16}U_j。
N32.rows 必须完整保存33行；selection 字段为 max_lower_j、max_upper_j、selected_lower、maximum_upper、curvature_grid_bound、epsilon_opt、optimization_gap_upper_bound。最后一个量是 2^-16+max_jU_j-L_selected；它≤epsilon_opt=2^-16+2^-36=1048577/68719476736，不命名为真实全模型最优结果。
独立参考只调用一次 isqrt(17·2^128)，保存 k、scale=2^64、k²、(k+1)²，并核严格 k²<17·2^128<(k+1)²。由其有理根带构造 w* 与 F* 外包围，再核 15/32<w*<1/2、U_16≤F*_lower 和 F*_upper-L_16≤epsilon_opt。全部计算不用 float。
如另接共同 H，仅在 H 不依赖 w、相关根存在、整个连接域 H'≥m_H>0 时，可将该 F 单位误差上界除以 m_H。此资格本身 H_calls=0，未认证实际 R381 的非线性 H 或任何机器浮点求逆。

## 4. 31项精确拒绝
以下全部要求 type(error) is ValueError、完整 exact message、journal.status=REFUSED、journal.first_error 同一 type/message。异常返回、不同异常或任何断言失败均使整次资格 FAILED；不跳例、不重试、不修改门。

| ID | 输入变化 | exact message | 必须保留的前缀 |
|---|---|---|---|
| N01 | atoms=() | finite atom count bound | admission.rows=[] |
| N02 | Γcomp=() | component dimension bound | support.stage=DIMENSION |
| N03 | count=-1 | nonnegative integer count bound | 首原子 COUNT、accepted=0 |
| N04 | count=True | nonnegative integer count bound | 同 COUNT，bool不作int接纳 |
| N05 | 两有效原子X=0/1，count全零 | zero total count | accepted=2,total=0,current=None,witness=2 |
| N06 | count=0，X=(1,1),ΓΣ=1 | atom outside total exposure support | count0仍核支持；sum2，TOTAL_EXPOSURE，accepted0 |
| N07 | X=2,Γcomp=1,ΓΣ=4 | atom outside component exposure support | EXPOSURE_SUPPORT，accepted0 |
| N08 | C=-1 | atom outside fee support | FEE_SUPPORT，accepted0 |
| N09 | d=1但exposure=() | atom exposure tuple shape | EXPOSURE_SHAPE |
| N10 | component=1.0 float | exact Fraction required | component0,current_value=None；type/repr原值 |
| N11 | 65原子 | finite atom count bound | rows=[]；全部65原始输入仍保留 |
| N12 | count500001、500000 | total count bound | 第一原子accepted/witness=1,total500001；当前index1，proposed1000001 |
| N13 | N32 moments的A_upper长度2 | full moment tuple shape | m两项已收，A空，VECTOR_SHAPE/A_upper |
| N14 | N32的A12伪造为0，v=(-11/40,-1/2) | negative variance: supplied full moments lack a valid witness | 保存variance=-3/40，variance_clamped=False |
| N15 | d2 values长度1 | continuation dimension | admitted values=[]，current_index=None |
| N16 | values=(0,5) | continuation outside [-4,4] | 第一值0已收，第2index1 |
| N17 | values=(-11/40,0.5 float) | exact Fraction required | 第一值保留，第2current_value=None；type/repr |
| N18 | Moments用dict | exact FullMoments required | validator TYPE |
| N19 | difference的有效d1与d2 moments | common exposure coordinates required | 两validator均COMPLETE，维数1/2 |
| N20 | value_box为list | two endpoint value box required | bound_inputs仅current_field=value_box |
| N21 | difference β=-1 | value box or beta outside fixed bounds | beta=-1,current_field=beta |
| N22 | D=2^255-19，公平X=1/D与0 | fraction bit bound | 两原子均accepted；atoms_completed0；当前原子0/SECOND/index0；m=1/(2D)，A=0；失败乘法operands原字 |
| N23 | risk evaluation为dict | exact Evaluation required | root_witness={} |
| N24 | risk β=0.5 float | exact Fraction required | root={}；type/repr |
| N25 | risk δ=0 | beta or delta outside fixed support | root={} |
| N26 | precision=True | precision bit bound | root={} |
| N27 | precision=65 | precision bit bound | root={} |
| N28 | Evaluation(0,0,-1) | negative variance | root={} |
| N29 | Evaluation(1,0,0) | inconsistent evaluation moments | stages mean_square=1,recomputed_variance=-1；root={} |
| N30 | Evaluation(2^128,0,0) | fraction bit bound | 失败μ²为257bits，mul两operand保存，stages={}，checked_operations=1，root={} |
| N31 | risk β=-1 | beta or delta outside fixed support | root={} |

N22的两个支持输入均在256bits内，已累加的1/(2D)仍合法；首个A项1/(2D²)的denominator是511bits，必须在计算结果位宽门拒绝。maximum_fraction_bits=511，checked_operations=6。此测试明确区分合法输入与中间精确有理运算的拒绝，不放宽原256bits结果门，也不把门说成零临时分配。

## 5. 完整记录与owner接合
Run.call 在候选入口前挂row与journal、增加entered；函数返回后先保存result/returned再转换或断言。reference行在其计算前挂caller-owned report，逐原子累加和当前阶段可在失败后取得。完整输入、返回、journal、101 reference与所有检查记录均保留，不用摘要替代。固定实际还未发生，所有计数在此只是预声明。
最终必要键：calls长度133、calls_entered133、calls_returned102、expected_refusals31、status=PASS、first_error/current_case=None；h_calls/model_calls/provider_calls/hia_calls/old_qualification_replays全0。N32.rows33与两个selection j=16接root exact owner的既有门。
root exact owner 13392B/SHA256 0b68038dcb91cff4cf1e0fe751e729f4d9387e04dd486c1a54c843d61ac923a7；多一个LF的旧本地副本不作source。当前包不启动owner，不生成伪实际结果。

## 6. 防误读
矩阵支持条件和某一v的非负方差不能证明任意直接输入moments有共同合法原子law；reduce才给此菜单的有限witness。固定共同law的affine portfolio与随机路由/随w改变law分开。费用错误样例是显式反例，不授权漏掉真实费用。βD≤1只在需要保序、同盒Bellman传递时另验；risk_interval算术本身不提供该准入。物理输入、参数代、隐藏信息、真实模型与全部费用仍为外部前件。
