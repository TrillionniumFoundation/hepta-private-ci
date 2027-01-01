# Gamma 有限历史控制：完整源码方法与有限界

状态：SOURCE_ONLY。作者没有执行 AST、import、模型、候选、参考、ordinary、provider 或 Git ref 操作。本文的次数、费用、位宽和字节数是逐源码推导；实际返回、耗时和策略收益仍未知。
本包落实设计 b0a2b3a1c6d3695d84f11b08e5a9c962d4ac485b、接口 d222b734ab9165aacf97c61f4a4e10acf62d725c12591、ROOT 接受 19f261f1c1a7432fd97c16efde4a7ec3361fad42；保留旧候选预览及 R1–R4 审阅，不覆盖历史。
原 Gamma model 086e29f9f2e8e348a93a7fe2db5ec6f400f7d085、477 B weights、九份原 M9 运行依赖逐字继承；只将模块放进显式的新导入目录。新参考不调用这些原数值核。

## 1. 唯一固定问题

隐藏速率按原 Gamma(shape=2, rate_ticks=16)，初相位四等分；事件使相位 i→i+1 mod 4，原传感器似然仅依当前相位。物理 tick=1/8 秒；这不是一般自然输入校准声明。
可见历史每步记录 sensor、duration、outcome。传感器固定 0、2；正时长固定 1、4 ticks；观测轴严格 (-1,+1)。最多两次观测。
完整决策历史数 1+8+64=73；9 个非终端历史各另存两个正预测状态，故原返回 State 共 91。所有分支保留，没有只沿选中轨迹计算。
每个历史有 STOP_MINUS、STOP_PLUS；未到 depth=2 时另有四个观察动作。固定 tie 顺序即原 ACTION_IDS。
STOP_MINUS 在 (-,+) 上的分数为 (0,-1/4)；STOP_PLUS 为 (-1,0)。先在真实二点相位律上算风险，不能先把隐藏终值平均成确定叶。
观察费 c(s,d)=d/256+1[s=2]/64，STOP 费为 0。费用是本新有限问题的冻结效用参数，非已测物理采集费或实际 owner 收费。
目标严格沿原 unit-step M9：Phi_beta(v)=E v−beta(sqrt(1+Var(v))−1)，h(u)=(1+rho)u+lambda logcosh(u)，Q=h^{-1}(Phi−c)。
rho/lambda/beta 等按原 PROFILE_WORDS 的 binary64 字精确解释，不用显示小数替代。原 h 的 Delta=1 不随 physical duration 改变。
每个 STOP 仍有一次原 h 逆；总候选备份是 146 STOP+36 OBS=182。原 optimize、训练、cap 扩张调用均为 0。

## 2. 值域、同一政策与区间

原参数满足 rho>lambda≥0、9 beta<1。固定概率下 Phi 对共同 [-9,0] 盒中的各坐标单调，sup 范数 Lipschitz 常数≤1；h^{-1} 的常数 C=(1+rho−lambda)^{-1}<1。
r 次剩余观测时，全部可行政策值落在 B_r=[−1−r/32,0]。STOP 风险值不小于其最小终值，h^{-1}(x)≥x 对 x≤0；观察每次费≤1/32，归纳得该盒。
二元真实正概率 p 被 [p_lo,p_hi] 包含时，名义 q=(p_lo+p_hi)/2，tau=(p_hi−p_lo)/2，TV((1-p,p),(1-q,q))≤tau。
原 moment 对同一值向量的概率扰动满足 |Phi_p−Phi_q|≤K9 tau，K9=9+beta·81/2。因此本次逆后概率项只加 C K9 tau。
孩子 lower 是各自已保存完整子政策的 lower，孩子 upper 是各自完整合法目录的 upper。每个 OBS 的 lower 对应同一可见历史政策拼接，不能将另一个政策的 lower/upper 当其真实值。
完整孩子端点先在共同盒内；原 Phi 及全部 raw rhs 先经过原 inverse 门。返回 raw inverse 后再加 TV 外包围，并与 B_r 相交；空交或反序失败，不预先裁 rhs。
选最大 lower 的动作并固定 tie 顺序；父 lower 为该动作 lower，父 upper 为全部动作 upper 的最大值。由单调性得到完整选中政策可行 lower 与全有限目录 upper，gap=U−L。
该结论只属于本冻结两次观测问题。不能升级为一般连续历史、自然采集最优、全部神经参数最优或真实多模态系统全局结果。

## 3. 原 Gamma 证据桥与所有原字

原 State 保留 ticks、两份 (25,4) readonly little-endian binary64 数组及 D/C 四个 scalar words；每件 1640 B，91 件原字总计 149240 B，统一放在文档中，非逐 scalar 文件。
原 summarize 的全部字段逐字保留。父完整证据区间 E_h=S_h+D_h；两个孩子的完整证据用于二元条件概率，不使用只归一化 retained 的伪后验。
观察 p_lo=max(0,E_+lo/E_hhi,1−E_-hi/E_hlo)，p_hi=min(1,E_+hi/E_hlo,1−E_-lo/E_hhi)。要求父证据严格正、完整行有序。
phase STOP 使用原 p_plus_interval。全部 73 phase 行和 36 observation 行均保留 q、tau、原证据及索引；没有丢掉未选动作。
F64 原字用整数解码成 Fraction。原字≤2 时分母≤2^1074；证据和、比值及 midpoint/radius 的规范位宽保守≤3072；每个未约分加/乘/除的位宽门为4096。
一次同分母 F64 和的规范位宽≤1082，除法约分后的比值仍≤1082；midpoint/radius 的交叉积≤2165；再乘固定 C K9 仍低于3072。原 P256 rational 的 n·2^256 仍在原4096位门内。
这条二元桥不放宽原 public Problem 的32位概率/权重门，也不制造名义 JointLogLeaf 绕过原 admission。

## 4. 独立完整概率与 count 参考

参考只接受原477 B weights与已封存73个合法动作ID。它不接收候选概率、Q、误差或孩子数值；所有概率和备份自行计算。
采用 ROOT 79行推导3f22adcb56e1ac50eaf72f50adc98d68e2ac9f95的列向量约定。原 Q=S−I，K(d)=256(16I−dQ)^{-2}。
按 count mod4 的独立有限式：p=16/(16+d), q=d/(16+d)，第 j 个 residue 质量为 p² q^j[(j+1)+(3−j)q^4]/(1−q^4)^2，j=0..3。
初相位 uniform 使第一段后 (R,phase) 仍 priorGamma×uniform；首个 phase-only 观测不更新 R，后验 phase 只依 sensor/outcome，与首 duration 无关。count 轴不具有这个不变量。
第二观测用 D2 K(d2) D1 u；预观察状态用 K(d2)D1u。不存在第三段；不得把原先验 K 连乘推广到第三个自适应观察。
两段固定 count n1,n2、总 n≤24 的积分项为 256(n+1)·binom(n,n1)·d1^n1 d2^n2/(16+d1+d2)^(n+2)，再乘初相位1/4及原两段似然。
所有100个 count-phase cell 从该正项展开直接累加，未调用旧 nb_kernel、Model 或候选递推。缺失发射按1处理。
原发射可落在2^-27格上，统一分母 (16+t)^26·2^56，t≤8。初相位的4已计入2^56；该分母及正项/累计分子均<2^176。
full-phase 分母保守<2^92；D=E−S、D/E及其余规范概率可用512位门。参考与原 F64 比较保留 subnormal 字，交叉整数门4096位。
预先构造325个有限 Pascal 系数，先收费65536；每个 direct count term 单独32预留。项数：4+8·100+64·1300+2·100+16·1300=105004。
原各 sensor/outcome 在uniform phase下证据恰1/2，参考同时检查该原字等式。U(t)=q(t)^25[1+25p(t)]。
一段的 C=U(d1)；两段的 C=[U(d1)+U(d1+d2)]/2，第二观察不更改 C。它保留首次退出前缀，不能误作当前 D。
首证据恰1/2，第二似然严格大于1/16，故 E_2>1/32；D≤U(8)。深度二条件遗漏质量<32 U(8)=1696/3^26；本源码逐历史计算实际 E、D、D/E 并比较，不用无条件 tail 直接冒充条件误差。

## 5. 独立 P512 与所有 h 调用

独立参考另写 P512 向外算术，sqrt 使用 integer isqrt 并检查平方不等式；不调用旧 P256 h、inverse、Phi、sqrt 或 quadrature。
规范输入 Fraction≤512位；P512整数端点绝对值<16·2^512。转换分子≤1024位，乘法/除法/平方根原始整数≤1032位；统一硬门4096位。
在 x∈[-2,0]，cosh用 n=0..64 正项，加正尾2^-359。首遗漏项≤2^130/130!<2^-360，后续比率<2^-12；独立有向舍入另计入。
cosh2≤11/3+(4/45)/(1−1/14)<4，故 z=(cosh−1)/(cosh+1)≤3/5。log用2atanh的256项，加正尾2^-373；(3/5)^7<2^-5给出该尾界。
每一步均向外回P512，不累积任意长的 Taylor Fraction。中间 c/z 域门明确检查；尾界不冒充全部数值误差。
所有参考 rhs 要求在[-3/2,0]，由 B_r和费用已覆盖。h(-2)≤−2(1+rho−lambda)<−2、h(0)=0 直接证明，因此没有额外端点/域 h 调用。
每个逆的两个端点各至多128次中点 h；target=0直接返回精确0。h(mid)跨目标时用严格正导数下界作 outward root enclosure，不判等为精确根。
参考计算182个最优Q；另计算36个OBS，以候选纯动作ID确定的完整子政策为续行。STOP参考复用，总218备份、436端点、h≤55808。
h非零分支的显式 local tick 上界1318<1536；备份外层最多2166<4096，内部 h 块不重复计入外层local debit。整套计量见 WORK_LEDGER。
所有数值/partial结果在末检查前保留，completed/returned只在对应检查后写。参考控制文档仍标 provisional，实际完成还需外层trace及执行回执。

## 6. 只读关系核验

完整 candidate文档、live trace 和seal落盘后，才导入/调用参考。完整 reference文档与trace再封存后，关系reader只读这两份已保存字节。
Reader无候选/参考调用，独立最多60秒、262144个显式关系检查；其数据处理成本属于外层真实开销，不能标成免费科学或新Work续跑候选。
核全部91×100 retained系数、D/C原字、完整证据及条件tail；核109行概率、182个最优Q外包及73个完整policy lower/目录upper。
必须核全部36个OBS lower与独立完整子政策Q的关系，不仅最终选中的73行。
同sensor/outcome首duration不同的独立最优continuation应完全相同。根OBS长时长的 rhs比短时长多减3/256；非线性inverse后的Q差不声称等于3/256。
只有区间完全包含或有证明的lower/upper关系才PASS。区间相交但无法判定为INCONCLUSIVE；分离违反为FAIL。不得改cap、时长、精度或增加数值调用补跑。
Reader解析的3072位规范有理数交叉比较可达6144位；这是只读checker的独立8192位分析界，不扩大候选/参考算术门。
本reader不证明transport完成、真实退出0或当前进程来源；Runtime仍须绑定原输入/source/module/环境、封存顺序、stdout/stderr与实际终态。

## 7. R1–R4及失败

R1：原source/weights读取要求canonical绝对regular文件，O_NOFOLLOW、前后fstat及路径版本相等，保存原read/close首错。原Model的第二次477 B读取前后绑定同文件版本，内部仍校验原SHA。
该版本检查不等价对任意Python globals/defaults、恶意换回inode或外部内存篡改的认证；要求隔离进程及无并发源码/输入修改。
R2：调用原snapshot前先严格检查原Work类型、有限字段/maps、sum(by_kind)=units和预算/时钟；结束再核同limit/start/deadline、旧计数和ledger不回退。
work_before是在65536 entry预留后；另保存entry_units_before，完整总费不得漏掉entry。原 f/e counter schema 有限准入、不重置。
R3：原inverse返回及raw外包围先保存；动作local_returned可为真而最终completed为假。末deadline失败不留假completed动作。
R4：未准入Work的错误处理不调用其snapshot；已准入Work在失败时再次过有限字段门才snapshot。诊断逐项best-effort，不替换原primary/tb。
普通用例的retain/write/close仍可能失败；只保留已有prefix与原primary，不能补成功。完整输出容量、期限和原件名单均在首次执行前冻结。

## 8. 执行范围

候选成功固定预留79661904；参考13690240+1536·h_calls≤99411328，均不修改原100M、300s。
这些是源级reservation，非物理CPU费用或保证300秒内成功。NumPy/解释器/浮点与缓存状态须由Runtime如实绑定；缓存命中也不退款。
普通计划仅6方法：一个完整候选、一个独立完整参考，6个候选前数值拒绝，1个参考前count拒绝，1个明确合成的晚返回边界检查。
原 exogenous Gamma 实验不算本新 history-adaptive 控制实际通过。本包没有预先给出策略、数值gap、严格观察收益或自然校准结果。
