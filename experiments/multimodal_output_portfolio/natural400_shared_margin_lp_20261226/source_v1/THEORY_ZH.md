# 固定 shared8 的分类裕量鲁棒性提案

## 1. 独立合同
起点是实际接受的完整 owner 8b9cfa4476bea723c77ee18f8aed2ed2f61e951c2b4ae0073eedc3a339705842，
不是原运行的输入 d891bc，也不是历史 C。原成功与 root 65 项核验保持。
本包不要求或声称质量增益：全部8×4 hard payload、精确四质量、费用和净收益必须相同。
采用依据是共同分类裕量下界与固定权重特征误差半径严格改善。原严格 CE 增益合同不改。

原8行 readout F64 原字、j=1、标签(97,105,105,101,116,97,110,112) 预先固定。
只允许94个ASCII列的16权重+bias，共1598词，盒[-4,4]；其余823729词、kernel和物理状态不变。
无标签搜索、位置搜索、eval、rank/求逆或旧资格重放。

## 2. 精确有限 LP
phi_i=(x_i,1)，x_i为保存F64的精确有理值。完整问题：
max gamma，phi_i·(w_yi-w_c)>=gamma (c!=yi)，每个17维w_c在[-4,4]。
零向量使gamma=0可行，附gamma>=0不改变最优值。

目标只含6类U={97,101,105,110,112,116}，另88类从不为目标。
将任意可行解的88个unused向量平均，仍在凸盒；逐样本平均其88条margin约束，gamma不减。
反向复制一个unused向量88次得到完整可行解。所以7×17=119权重+gamma的120变量、
48=8×(5+1)条约束与完整LP最优gamma相同。没有平均同标签的不同样本行。
本等价依赖没有class-specific unused anchor/trust/成本；本profile确实没有。

实现直接用原119变量/原48行，不手工缩放或重参数化。HiGHS内部正常presolve属于固定浮点实现。
highs-ds仅一次：20s建议时限、10000迭代、1线程、两可行性容差固定1e-9。
原alpha约1e-13及严重病态性说明这些容差绝不是小margin有效性的证明。
status只用于提案分支，不证明最优/可采用；不换solver、不调容差重试、不clip。

## 3. 精确原词与 RN 证书
当前和合法候选各消费完整94×17参数与8×16特征，得到752个精确logit和744个精确margin。
实际owner由原合法工厂构造；所有17块及±4原词再次核验。

u=2^-53，g17=17u/(1-17u)。标准RN binary64的16项dot加bias中，每项最多17次舍入，
共最多32次乘加；FMA不需更大界。gradual-underflow的绝对余量取
omega=33*2^-1075/(1-17u)。
一个logit误差界为E_ic=g17 sum_k|phi_ik w_ck|+omega。
明确条件为RN/binary64/gradual-underflow/无降精度近似GEMM。
|x|<=2、|w|<=4，后述r<=1时绝对dot和至多196，无overflow。
同机实际752个matmul词逐一对照该界；这仅是该点实测，不证明任意BLAS或任意扰动语义。

L_ic=m_ic-E_iy-E_ic，L=min L_ic>0。
对表示为F64词、权重和bias固定的16维扰动||dx||inf<=r，margin损失界为r D_ic，其中
D_ic=||w_y[0:16]-w_c[0:16]||1+g17(||w_y[0:16]||1+||w_c[0:16]||1)。
D=0且L>0不限制半径，不能除0。
r_open=min(1,min_{D>0}L_ic/D_ic)只为开放球严格保正；
闭球报告r_closed=r_open/2。L<=0则半径0。采用须候选L、r_closed均严格改善。
这是自由特征证书，不是full400可达扰动、encoder稳定性、F32或泛化结论。

每份消费者命名算术cap100000、Fraction4096bit。正常上界98295：
1726词解码+3008范数操作+52640 dot/误差操作+至多40920比较对操作+1折半。
该命名计数不冒称解释器/转换/比较/IO全部工作，CPU/wall另实记。
每行返回先保存，再检查下一计算的deadline。

## 4. 无条件 exact dual 上界
写原48行为a_j·w>=gamma且|w_k|<=4。任意lambda>=0、sum lambda=1给
gamma<=sum lambda_j a_j·w<=4||sum lambda_j a_j||1。
取原返回48个inequality marginal的max(0,-mu_j)，按精确F64有理值归一化。
原建议、完整归一化、48行累加前缀及U全部保存。全零建议明确无上界提案，不另解LP。
不要求stationarity；回到原119变量/原48行/原盒，没有样本平均替代。
正常最多3007命名操作，全零分支96。与候选exact最小margin或保守L形成区间。
只有有理gap真为0才记0，solver optimal本身不是证明。

## 5. 原件、目标时序、硬门
分别恢复历史C与实际8b9c完整owner，核原normal终态和source/executor/science全文件。
原完整ZIP的成功核验继承固定收据，不声称此次重新读整个ZIP。
ROOT handoff在准入保持opaque，RESULT.selected_input_gate仍指旧d891，不当8b9c身份。
新的current完整static8与全部emission保存后才解码旧质量、通过正常Bank读取原train targets。
固定旧标签/feature/B是预注册输入。
current的94 logits、32payload、质量费用和原C readout必须复现。

一次LP正常无可用向量则保留current；合法向量最多再做一次完整candidate static8。
检查所有32payload、精确质量/fee/net/target/observation相同，初态/readout/kernel不变，
CE/NDU实际F64词相同并达到固定B，实际matmul与精确证书通过。
全部8精确net相同把原已认证real-CE门转移给新候选，不再跑26包络，不以F64点追认实数证明。
普通未改善/输出拒绝是非采用；身份、源、deadline、IO或封口故障使整个新运行失败。
只有child0、完整内外归档和normal完整日志后才能使用新owner。

## 6. SciPy 返回与固定资源
OptimizeResult是dict子类；原Store的vars路径会漏mapping内容。
本包不改共享格式，先做完整递归mapping结构投影（类型/所有keys/全部数组/F64原字），
完整投影retained后才取status或x。NaN/Inf也保存原词，不伪装合法提案。
实际returned和retained分开，warnings和整个native stdout/stderr保留。
意外类型/保全失败fail-closed，只报告已发生前缀，不声称完整成功。

沿原shared资源：work300、childwait420、outer480、normal510秒，一核，normal4GiB，
childAS3GiB，raw1GiB，childZIP2GiB/outerZIP4GiB，预留8GiB，nice15。
这是工程拒绝/终止界，不保证所有机器完成。无旧pure8/transport4/47/39树/35SMT/1152重跑。
