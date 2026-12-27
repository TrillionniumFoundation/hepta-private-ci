# Joint Q+B：实际浮点合同、闭包允许动作与下一阶段

2026-12-18。本文件区分：数学规划域、实际 F32 存储、真实 Actor 行为，以及固定评价图上的根价值。原2272固定标签/固定B的99支持不可行证明保持原样；本次没有第三次拟合这组标签。

## 1. 实际进展和边界

允许 B49 与 Q147 一起变化，会改变原分离证书的 terminal 常量，因此旧 fixed-B 证明不自动否定 joint Q+B。但 B-only 不改变 WAIT/READ/REPAIR 的相对分数；当前目标有多处必须改变这种排序，不能仅改 B 实现全部目标。

一个具体数值缺口已经关闭：原全196参数 R4 预算内，采用下述向内 RN32 球时，实际 logit 绝对值上界约36.4581432404，小于37和clip阈值700。因此该域内 clipping 不触发。剩余误差问题是实际 NumPy exp 内核，不应把它偷偷替换成正确舍入的理想 tanh。

缺少通用 exp 误差证明，不妨碍对一次预冻结候选做真实 Actor 验证；它只限制我们把连续规划包络称作已经形式保证的实际部署域。

另一路线已得到新结果：补齐 iid17/iid60 原终止捷径跳过的完整 K 后，两根 BP4 WAIT 都真正可存活。两闭包各9状态，共缺16行真实H，尚未捕获。该结果改变了旧99证书正支持中的两根标签，值得准备新标签版本；不能以抽象策略可行代替共享Q可行。

## 2. 原 Actor 的精确语义

原 NumpyPolicy.predict 计算：

out = w2 @ tanh(w1 @ concat(public,mass,bank)+b1)+b2

p = float(1/(1+np.exp(-np.clip(out[3],-700,700))))

六个分数为 (0,out[0],out[1],out[2],1−2p,2p−1)。

编号为 STOP0、WAIT1、READ2、REPAIR3、SUBMIT0=4、SUBMIT1=5；合法 masked argmax 平局取最小编号。h 为原48维 tanh 输出加bias1；前三行参数为Q147，第四行为B49。w1/b1及物理core保持。

源：qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/frozen/inputs/original_sources/joint_deploy.py；SHA256 c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26；Git blob2932f1207d7a4a70e5eaddc976f23d088daa0de6，引用commit dc143b1edb197e07dc3d3c03444af6cb1e0eb05b。

真正调用的是 np.exp，不是 math.exp。NumPy v2.3.5 的 DOUBLE_exp 有 SVML、AVX512 和标量 npy_exp 分支；标量 npy_exp 才映射为 exp。长度1的NumPy输入不能单独证明采用标量libm。原profile冻结Python3.12.3、NumPy2.3.5、SciPy1.17.0、FE_TONEAREST、库文件和affinity0..47，但没有证明实际exp dispatch或ULP界。affinity0..47不是单物理核。

实际两个terminal数值互为相反数；零的sign bit不影响argmax，仍应在参数字节冻结中保留signed zero。

## 3. RN32和线性头误差

令 θ=(Q1,Q2,Q3,B)∈R^196，r为R的准确F32解码，p为BP4。使用绝对参数变量，避免先加delta再cast的形成误差。

记 u32=2^-24、η32=2^-150、γ=100/(2^53−100)。单次round-to-nearest-even满足

|RN32(θ_j)−θ_j|≤u32|θ_j|+η32。

在 ||θ−r||≤t 上，对比较中m个可编辑head行，令

S_m(h)=Σ_{行a,j}|h_j r_a,j|+t sqrt(m)||h||_2。

沿既有γ100执行合同，实际存储并执行的组合与准确连续组合之差可界为

E_m(h)=[u32+γ(1+u32)]S_m(h)
       +(1+γ)η32 m||h||_1。

Q↔Q用m=2合并球支撑，不把球半径独立算两遍；单个Q或B用m=1。若改用旧保存分数作锚，要另加旧dot误差。绝对参数形式没有旧分数锚。

最终F32点固定后，只用准确存储词及γΣ|hq32|执行界，不重复加cast误差。实际参数、范数和比较门应由Fraction解码核验，不以solver的浮点success替代。

原H的二进制网格至少2^-69，F32网格至少2^-149，非零乘积/累加至少2^-218；49×maxFiniteF32<2^134。当前有限域没有F64非零下溢/溢出。这里复用原dot合同，不把一次BLAS对账扩写成所有未来库的普遍证明。

## 4. 向内joint196 R4球与clip界

||RN32(θ)−θ||_2≤u32||θ||_2+14η32。

取有理向上 r_up≥||r||，冻结

t=(4−u32 r_up−14η32)/(1+u32)。

则连续球||θ−r||≤t保证存储R4；最终仍逐词检查准确平方预算。

保存参数的准确常数：

- ||R||²=926496382404221648117/295147905179352825856；
- r_up=2141912199910393015303015/1208925819614629174706176≈1.771748245556682；
- ||R_B||²=107729273086070733129/73786976294838206464，其norm上界约1.208306210777105；
- t=2854495310050083938860592879835985455788064761/713623888888275805646450917646573497162399744≈3.9999996559770166。

|h_j|≤1、||h||≤7。由7(||R_B||_up+t)加B行RN32/γ误差，实际logit界为

52034800820137776788400988841785587547001323471/
1427247692705944035425783116581976427592679424
≈36.458143240353806<37<700。

这是norm-only：0新head/sigmoid/Actor/exp。可冻结Z=37作为后续整个域。

输入R.safetensors：17592B，SHA4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429；COMBINED2272：927081B，SHA03556e8d51d5df67fa319f4bd8ecfd14ce6985ecac2dbe6e1ddf4ca0431eb41a。

原读取同时统计目标WAIT920、READ309、REPAIR136、SUBMIT0 494、SUBMIT1 413，没有STOP目标。工具回执chunk054648 exit0，观察wall0.223915627秒；没有单独测CPU，不能把这个wall写作CPU。原回执保存在伴随证据中；本文件没有把这次已完成读取算作新的Actor实验。


## 5. 实际exp的误差条件

令z=hB，实际dot为z_hat且|z_hat−z|≤E_B。第4节保证不跨clip。若对实际解析出的np.exp内核在[-37,37]另证

exp_impl(x)=exp(x)(1+δ_e)，|δ_e|≤ε_e<1，

则实际terminal t_hat与f(z)=tanh(z/2)满足

|t_hat−f(z)|≤E_B/2+ε_e/[2(1−ε_e)]+4u64/(1−u64)+u64=:E_T，

u64=2^-53。

原因：|f'|≤1/2；exp相对误差对sigmoid概率的影响至多ε_e/[4(1−ε_e)]；一次1+exp加法和一次倒数舍入对概率的绝对影响至多2u64/(1−u64)；乘2准确，最后减1的绝对舍入误差至多u64。该域中exp输入输出均远离上下溢。

这是有前提的定理。目前没有取得实际ε_e资格。FE_TONEAREST、同版本、抽样测试、glibc测试阈值，或NumPy FLOAT32路径的ULP注释，都不是本DOUBLE exp的全域证明。GNU libc不普遍承诺正确舍入或单调性；NumPy exp API也没有给出本合同需要的统一误差界。

## 6. Taylor型joint Q+B凸充分域

因为clip不触发，

f'=(1−f²)/2，f''=−f(1−f²)/2，

故|f''|≤1/(3sqrt3)<1/5。在预冻结ζ_s处令d=hB−ζ_s，有

f(ζ_s)+f'(ζ_s)d−d²/10 ≤ f(hB)
≤ f(ζ_s)+f'(ζ_s)d+d²/10。

ζ_s可选保存BP4 logit词，也可选准确h·B_BP4，二者不可混称。若选择后者，准确参考dot应作为新的准备算术单列，本轮没有执行它。

若f0和g0的有理区间分别为[F_L,F_U]和[g_L,g_U]，取中点f_c、g_c，固定|d|≤D_s，令

R_ref=(F_U−F_L)/2+D_s(g_U−g_L)/2，
A_s(B)=f_c+g_c(hB−ζ_s)，
L_s(B)=A_s−d²/10−R_ref，
U_s(B)=A_s+d²/10+R_ref。

L_s是f的凹下界，U_s是凸上界。这样不会在d正负未知时错误地只取导数上界。

### continuation目标a∈{1,2,3}

与合法竞争者逐项约束：

- continuation j：h(Q_a−Q_j)≥E_2+δ_a,j；
- STOP0：hQ_a≥E_1+δ_a,0；
- SUBMIT1：hQ_a−U_s(B)≥E_1+E_T；
- SUBMIT0：hQ_a+L_s(B)≥E_1+E_T。

δ对较小编号竞争者取预声明正余量；对较大编号允许弱比较。terminal编号4/5晚于continuation，所以continuation对它们允许平局。原协议已冻结的额外数值reserve应继续保留，不在看结果后放宽。

### terminal目标

σ=+1代表SUBMIT1，σ=−1代表SUBMIT0。令

L_sigma(B)=σA_s(B)−d²/10−R_ref。

对每个合法continuation a要求

L_sigma−hQ_a≥E_T+E_1+δ_terminal,a。

它们编号都更早，比较必须严格。对合法STOP0要求L_sigma≥E_T+δ。对另一terminal可利用反相关：若对手编号更早，要求L_sigma≥E_T+δ/2；若更晚，弱条件L_sigma≥E_T即可。STOP合法时其条件通常更强。

所有条件都是凹函数的超水平集，再加joint inward R4球和目标1/2||θ−BP4||²，构成凸QCQP/SOCP。误差E_T若未获得实际exp资格，这个形式只是理想/条件规划域，不能称已经证明的实际部署充分域。

连续最优性、保守内域可行性、实际F32门、真实Actor门分别报告。保守包络无解不等于整个joint Q+B或NDU问题无解。

## 7. 线性包络和参考系数的可证明生成

g(y)=tanh(y/2)在y≥0上凹且递增。对continuation压住两侧terminal，可预固定切点ξ≥0，使用g(y)≤αy+β。向上有理α、β给出q−αz≥β+E和q+αz≥β+E两条线性充分条件。它会比只保护实际合法一侧更保守。

terminal目标可预先限制σhB≥0，再在固定[0,37]节点构造下弦。凹分段线性下弦等于其若干线性延长线的最小值；要求每条下界线均高于竞争分数可保留凸性。

多个切线的最小值上包不能直接当成无选择变量的单个凸约束。要么预固定一条切线，要么要求高于全部切线；“任选一条即可”是析取。

参考f/导数系数可以用有理exp区间生成。对x∈[0,37]，y=x/64，Taylor取N=40，正项余量不超过

(y^41/41!)/(1−y/42)。

先得到exp(y)上下有理界，再平方6次，每次向外舍入到固定dyadic网格；负x用倒数区间。最后通过(exp(x)−1)/(exp(x)+1)生成f区间。这证明的是理想参考系数，不能证明实际np.exp的误差。本轮没有运行这个参考生成器。

若线性QP先省略球，只有返回点准确位于inward球内才有含球问题的对应upper。球内坐标盒可得到更保守线性域。LP可行性目标和最小L2目标不同，必须明说，不能把LP点称为最小权重编辑。

## 8. 实际有限候选的验收路线

不需要等待普遍exp证明的最小路径是：新协议先固定唯一joint196规划规则和端点预算；输出后准确RN32、冻结完整checkpoint；在全部冻结目标闭包上只做一次原Actor验证：

1. w1/b1、物理core/tables/confusion及其他非head字节不变。
2. H、mass、bank逐word等于保存原件。
3. B/logit/belief/terminal是本次允许改变的量；检查有限、合法、实际公式，不再误要求等于BP4。
4. 实际first-legal argmax满足全部目标，准确full196 R4通过。
5. 原两law图不依赖B；匹配闭包策略可继承逐law包络证明。
6. 失败保留候选并回滚BP4，不改动作、节点、margin或预算。
7. Belief校准质量另报告，不能沿用旧fixed-B的“不变”结论；已曝光世界不能称新泛化。

OwnTableLaw只读取部署tables/coordinates和固定confusion；law_graph的terminal reward来自评价oracle posterior，而非神经B输出。它们作为冻结评价环境保持不变。

也可先冻结B32，在原算术路径测定全部terminal词，再构造纯Q凸域，最后Actor核对B/logit/terminal与该测定逐字一致。它是一族按B32索引的凸cells，整体不自动凸；额外B proposal、响应测定、Q求解、最终Actor必须全部计费，不能冒称一次候选。

目前私有HiGHS QP已有kSolveError，其他SOCP库未安装。本文不把尚未资格的后端称作可用solver，不安装或运行它们。一次joint196提案须另冻实现；已经完成的两根Boolean路线不依赖此solver或exp缺口。


## 9. 同一99支持给Belief变化的必要量

保持原正λ，令n=A^Tλ，C和K_up沿用保存的半径证明。将每状态terminal变化系数归并为κ_s，则

C−Σκ_s(t_new,s−t_BP4,s)≤K_up||Q_new−R_Q||。

joint全196 R4给出||Q_new−R_Q||≤4，所以

Σκ_s(t_new,s−t_BP4,s)≥D:=C−4K_up
≈0.01273912677648674。

这里t是实际执行/保存的terminal词；此加权变化必要条件无需exp正确舍入假设，但依赖同H、同标签和原Q-dot合同。

若另有有效实现误差E_old,s、E_new,s，将实际terminal分别界到理想f(hB)，1/2-Lipschitz才给出

||B_new−B_BP4||≥
max(0,D−Σ|κ_s|(E_old,s+E_new,s))/
[0.5Σ|κ_s|||h_s||]。

保存κ与Hnorm界代入得到向上分母L_up≈2.967770538350589，Σ|κ|≈2.3354824895408126。把实现误差假设为0所得比值约0.004292490477908316，明确不是实际np.exp的已证B距离界。若两端每个terminal误差都被另证小于约0.0027273008540071356，则该必要距离界为正。

新增只是一项保存Fraction常量代入：99记录、已有κ归并值，0新乘子搜索。CPU0.003899670秒、wall0.005298174秒，0solver/Actor/head/exp/DP/native/权重。输出TERMINAL_MOVEMENT_SUBSTITUTION.json 2382B，SHA84e4eaae45af68c779d21cc8fca8ecfd21424b88b29b4388d487c850f595806a。输入SUPPORT_MAP SHA cf7ef53f3683571ae4f9eaebdd16b1ba11ec44363c30ddbe608388c9ac001757、原radius JSON SHA669f0627c74862efebc9f438d1438edf3cf24552979c17379d40997929520716。

共享49维B不能独立指定各状态的terminal变化；该必要界不证明joint可行。它仅适用于旧2272固定标签，不能原样扩写成下一版本标签的证书。

## 10. local safe与完整C_K：实际保存结果

| 状态 | 局部共同Q-safe | 完整C_K | BP4-first含义 |
|---|---|---|---|
| iid17/root | WAIT,SUBMIT0 | WAIT,SUBMIT0（本次新证） | 恢复BP4 WAIT，同时需要安全后缀 |
| iid25/s87 | WAIT,READ | WAIT | BP4 READ离开可存活后缀 |
| iid60/root | WAIT,SUBMIT1 | WAIT,SUBMIT1（本次新证） | 恢复BP4 WAIT，同时需要安全后缀 |
| iid43/s9 | WAIT,READ | WAIT | BP4 READ不可直接恢复 |
| iid49/s176 | WAIT,READ | READ | BP4 WAIT不可直接恢复 |
| ood51/s81 | WAIT,READ,SUBMIT1 | WAIT,SUBMIT1 | BP4 READ不在C_K；最小ID仍WAIT |
| ood51/s179 | READ,SUBMIT1 | SUBMIT1 | BP4 READ不可直接恢复 |

旧run_viability.py已有BP4-first；后续三根diagnose_forced_wait.py也如此（28259B，SHA75d87d9bfef090f299f01b31155f02642610f20998ed81974b3571008db6df0a）。所以不能把再跑已有完整K的同一规则包装为新方法。

S-only抽象域还显示iid25/s87、iid43/s9的READ及iid49/s176的WAIT能够进入包含可变terminal选择的闭合策略。这提示固定B限制了未来安全动作集合；它不是某个共享B已经能实现这些terminal选择的证明。

动作集合到权重的实现是多个score cells的并集，通常非凸。BP4-first只减少固定K内逐状态的任意动作改变，不保证最小参数距离、根可达改动总数最少或共享线性可分。

## 11. 当前新增Boolean实验

原frozen协议f01018717630835fece2f45700279d7510f5e31bb631130967b7945f535cda5b已在根审阅和独立WSP审阅后唯一执行exit0。不是“0DP”的保存读取：真实新增2 Boolean passes/1010状态更新/1378动作测试/686后继测试。无新value DP。

- iid17闭包：[0,4,17,43,101,205,250,251,369]。根4→1；相对BP4仅s250的WAIT1→SUBMIT1=5。
- iid60闭包：[0,4,18,62,138,282,581,582,583]。根5→1；相对BP4仅s138的READ2→WAIT1。

两图所有合法动作的两law支持相同，分别根闭包亦相同。各只有root H已捕获；未来缺16行H，本轮没有捕获。没有计算新根收益数值；仅由完整闭包和原保存非负优势，引用有限DAG归纳继承逐law包络下界。

进程CPU0.639920632秒、wall1.238690471秒、RSS26724KiB。4图2276边被校验；构造2条abstract policy/1010uint8词。新Actor/head/H/native/solver/backward/valueDP/world/entropy/weight均0。

RESULT SHA6560332d81f4fbc5d5e2bdb441c6ee91a2ef111fc1dc52768358f0f3e5948440；policy freeze SHAd1612ca90fe14fbe5fa4307063a440de5b6e1585d0f73d428835514ad0e5b0ea；receipt SHAe0e743dfe61d4e4c513c74746a472368dc4aa52dabab2583919c92bcd516ab6e。完整42成员包533833B，SHAb651464216707c5b946ca85f05e944ecfa2b719bdcaa0f09bd571b00d4d7a4e4，Library libfile_fde3_f-f9583200ef308191998ae53b27d9a658_8da960a3c0b48191a74898256d846263 v0。

旧99正支持确涉及两个被改根标签：iid17 row3980 λ=5454147311591369/95108980806186176；iid60 row5117 λ=7555833471408349/380435923224744704。原terminal≥WAIT行不能直接充当新WAIT标签的约束，所以原证书不能原样重用。它仍不证明新系统可行，其他分离证书也可能存在。

下一版本只能独立构造：旧2272仅替换这两根目标并追加16个缺H闭包状态，先真实capture再冻结新2288，不覆盖旧原件；其余世界保护不变。新的捕获、权重求解和实际Actor质量门均需独立协议，目前尚未执行。

## 12. 有限时间与Reset的证明范围

令S_Q为共同包络safe且固定B逐状态Q-only可实现的动作集。K(s)表示存在a∈S_Q，使两law全部正质量后继都在K；C_K保留这些全部动作。任一在C_K内的确定性策略都保持此支持闭包。

本任务的原fixed_value_core实际要求i<child且child.tick=parent.tick+1、tick∈0..6，原law_graph亦断言tick+1。当前展开DAG中的Reset不产生循环。对每固定law分别作逆序数学归纳即可得V_pi,l≥L_l。

若未来Reset能回到同一时间状态，closed K不再足够；必须另证transience/有限期望终止或单调收缩。零收益自环可能满足T L=L，却永不获得终止价值。支持闭包对任意law切换保持，也不代表切换law混合回报超过不同的原L1/L2。

## 13. 可复查来源

项目源引用commit dc143b1edb197e07dc3d3c03444af6cb1e0eb05b：
joint_deploy blob2932f1207d7a4a70e5eaddc976f23d088daa0de6；
planning blob bbed513d90f6a2c49dc21e2631470b21d96bde58；
run_audit blob a713d62f29a0293eae1a69884f1df762bd9ce0ec；
run_viability blob91696b3ceab1f4e48311ac13f86a19ccd16b0fa3；
fixed_value_core blob7f1e94cfa3d78188ea6127893acde8cd15fac72e。

官方资料：
- https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_exponent_log.dispatch.c.src ，blob316b612f1a026ea4b2a3c77421920e1811fe6f39；
- https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/include/numpy/npy_math.h ，blobabc784bc686c18d162a4730a7c60393622023aae；
- https://numpy.org/doc/2.3/reference/generated/numpy.exp.html ；
- https://numpy.org/doc/2.3/reference/simd/how-it-works.html ；
- https://sourceware.org/glibc/manual/latest/html_node/Errors-in-Math-Functions.html 。

本文件新增的joint数值充分域仍明确附有exp资格前提；真实finite endpoint验证可以按新协议独立进行。没有新的joint模型、全局NDU最优或新泛化结论。
