# 同一生成图的 forward 与五列 adjoint

## 1. 真正消费的对象

固定旧base23块、kernel、原4×768 unit-F32 promoted输入、eta4、价格、支持。
活动布局保持proposals.NAMES：8生成块16,120词，drive20，critic115，共16,255。
另返回gain/duration bar，但它们不加入这16,255词。

prepare_root实际消费embedding/input/initial并产生parent400/readout/head；
common_static实际做四个root actuator。root_from_actual取得真实raw，不用atanh。
current raw与current output是独立持久变量，不能在carry时偷偷重算numeric output。

每行Stop加八个paid child。每个m/sign：
原kernel读共同parent的readout boundary8、encoded5和原depth/CAP两clock特征；
drive=encoded+OFFSET*tanh(drive_raw[m]+sign*DELTA)；
从同一parent400实际执行16次q.step；新compose得到子state的新cache；
携共同parent当前raw/output到新cache；
实际ActiveStep(mask=1<<m)产生一个candidate与gain flow；
physical/cache/flow/raw/output/budget/time全部绑定node身份。
旧paid_branch的overwrite输出没有被拿来冒充新child。

分别记录16×DT的物理时钟、flow duration1、native C0 reference h1；不将它们自动认作同一小步尺度。kernel旧reference clock与新实际path budget也分开保存。

## 2. Flow与carry

active支持上，alpha=1-exp(-g*tau)，R'=R+alpha(C-R)。
text O'=R'；numeric O'=tanh(R')。inactive R/O各自保留原对象。

给raw seed与output seed，lambda=bar_R'+bar_O'*sigma'(R')：
bar_C=alpha*lambda；bar_R=(1-alpha)*lambda；
bar_g=tau*exp(-g*tau)*sum(lambda*(C-R))；
bar_tau=g*exp(-g*tau)*sum(lambda*(C-R))。
active旧output bar清零；inactive raw/output各自identity carry。
numeric导数只在最终新raw→output链乘一次，不能对已raw的未来bar再乘tanh。

candidate_raw_pullback返回8生成块及feature bar；本图每child恰一个active，原参数返回逐字复制。每列恰一次child readout PB，将其state bar与terminal直达physical seed相加，再穿真实16步trace回parent400/encoded/drive。sign位于drive_raw+sign*DELTA内，故drive_raw偏导没有额外sign因子。
fixed old head参数不训练，但仍传递feature/state/embedding bar；不物化无用的大head参数矩阵。

## 3. 同一实际child进入J

terminal只接当前node，不接live adapter/native能力。J terminal t在[0,1]。
q0=t_stop-static_total[15]；
qm=C0_state(t_minus-terminal_m,t_plus-terminal_m,p_m)-current_m-dynamic_root；
rowJ=rawCE(log_policy,q)-critic；
J使用原machine -log(2)两行rawCE。

原C0负风险号不变：
(1+rho)y+kappa*y^3 = mean-A*tanh(Z)^2。
fresh原NativeClient/ModalNativeAdapter实际执行；每N2图8 LINEARIZE；中心各handle一次VJP。无伪造handle/旧tape reset。

rho/kappa/A仍由固定psi(state)映射产生。固定参数不等于冻结节点系数；
native full_state已含psi与2/SPAN归一化链。coefficient_derivatives只作诊断，不再加一次。

价格/visible/support/mask固定。terminal的P就是新profile完整candidate+flow规范价P，不再另扣active P，不随gain缩小。每个候选本来计算的tanh和每次fixed head仍有实际成本；“导数只穿new_raw”不等于跳过这些forward。

## 4. 四H和shared actor/value

H_m在同一八child上依次做event、action、context normalized CE；没有从scalar joint倒推四hard quality。
负指数规范化CE：
C(ell,v)=-(log sum exp(ell-eta*v)-log sum exp ell)/eta。
posterior∝exp(ell-eta*v)，prior∝exp ell；
bar_v=seed*posterior；
bar_ell=seed*(prior-posterior)/eta；
partial_eta=(posterior·v-C)/eta（ell/v固定）。
rawCE的bar_ell=-seed*posterior/eta。

模块完整保存raw、zero两个原返回后相减；上述是real-expression derivative，不声称F64每指令可微。
critic.pullback_log_policy的actor路与terminal/C0的value路共同累加。
J native p导数含归一law与increments(p)两路；
H的event pbar=-bar_log_minus/(1-p)+bar_log_plus/p。
同一p合并后，每行每列kernel PB一次。

provider必须固定定义/数据，只通过声明的output/raw/physical边界依赖当前参数。
若另直接依赖theta/gain/budget/eta/可学utility，必须新增直接adjoint，不能默认为零。
hard_constant不提供硬codec straight-through梯度。当前probe仅读outputs，满足局部接口，但不是quality。

## 5. Root合流和encoder截止

汇总八child previous R/O、trace initial state、kernel/critic feature、native psi state及Stop seed。
common_static selected位置按candidate raw PB一次；未选位置走原fixed head的raw/output两路。
合全部feature后每行每列恰一次root readout、一次initial、一次input PB。
embedding bar=initial直接embedding路+input fusion路。

该bar止于已保存promoted unit-F32坐标，不包含F32量化、L2 normalization或foundation tower PB。
旧23参数/旧head保持固定，相关返回诊断全部保留，不能称它们已训练。

GraphTape由实际forward weak registry发放，seal覆盖terminal所有导数词、五标量cell、native返回及费用。
reverse前逐row核parent/cache/原词；16个ActiveStep context一次移交固定5列transaction后失效。
一次移交不等于对旧单列能力反复reset；实际数学PB对五seed独立算，完整返回皆保全。

## 6. 资格和未来接受

固定FD只针对这两输入、两方向、步长与经验容差；不是统一Jacobian/曲率界。
此包0optimizer。缺统一梯度误差不排除未来任意proposal加严格actual endpoint比较：
需候选owner/output/law/psi/fees完整绑定，以及J_trial.lo>J_current.hi、各H_trial.lo>=H_initial.hi与完整资源。
这不由本次probe资格自动获得，也不推出收敛、全局最优或hard收益。

