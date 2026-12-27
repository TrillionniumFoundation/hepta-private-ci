# 非零递归 saved critic：接口、单位和验收范围

## 1. 本次唯一新增科学工作

使用原 fit64 的256个已保存384维Q24 packet、原 task scores、原已训练P参数及五个history的真实P状态。新增一次冻结的非零递归 teacher、一次稳定200更新 critic、八个 typed head 导出，以及对320个已声明 Ready 状态的量化分数和有限策略审计。原 task/P/encoder 不训练、不调用；CAL/TEST 不读。旧12/60稳定算子检查和8/37递归检查不重放。新科学H及运行库扩展接受槽均为空；本源包不包含执行结果。

原 f0 负结果、稳定拟合及其曝光诊断各自保留。稳定拟合后消除饱和，并不意味着优于廉价baseline；本包不使用CAL/TEST去改变步长、Phi、200更新数或selector。当前新目标是预先声明的有限离散递归profile，不是一般连续NDU求解器。

## 2. 同一条件核和 true P

原冻结算子定义
`Phi(P,y)=y+(4-P_L-P_R)y(y+4)/256`，
其中两坐标P在[-1,1]、y在[-4,0]。写 a=(4-P_L-P_R)/256，则
1/128≤a≤3/128，Phi_y=1+a(2y+4)∈[29/32,35/32]。
Phi(-4)=-4、Phi(0)=0，因而保持完整值盒并保序。每次原Refine只应用一次dt=1映射，不以此宣称任意分割下的连续flow。

prepare_fit_problem 原字调用一次 recursive_catalogue。分组依据完整已观察文本、完整当前384特征、顺序history、true-P、精确预算/clock/paid状态；64根原子同一个均匀law的条件支持与child multiplicity贯穿teacher、actor和双风险。对每个实际child先Phi、再按同一条件核求期望；不改成Phi(E child)，不逐节点重新选择根law。真实P不置零，不将原f0 P0 rollout误作非零目标下的真实P对照。

两个task head原系数相同才沿用原bridge的同words→同score前件。保存task scores仅作离线teacher输入，不传给在线actor。初始及未来潜在文本、标签只用于这个完整离线目录；320行readout是一项离线拟合表审计，不冒作320个新的在线episode或真实paid Emit。

## 3. Q* /64只除一次

bridge输出的 target_rows 已是Q*/64。有意不直接把它交给父critic_fit：父函数内部还要除64。本adapter取teacher原公共未缩放Q*，转为整数分子/分母，逐896个合法槽精确核验 `Fraction(Qstar)/64 == bridge.target_rows`，然后只把未缩放Q*传给原critic_fit与teacher_rounding_certificate。

实际父输入另逐256000个F64特征word、1280个mask与目标word核对。X是两侧完整384加原32controls。Y保持父算序 `(numerator/denominator)/64`；非法动作不成为零标签，而由原mask排除。列计数[320,128,128,320]和896合法目标不变。该F64两次除法与数学一次/64的差额由原精确有理rounding certificate记录，不隐含等同。

## 4. 稳定拟合与typed原件

稳定fit_matrix、exact L1 KKT、L2/偏置约束、逐列Lbar/二幂步长和实际dyadic目标下降门全部原字。原两384 L2半径1/8、32controls L1半径1/2、偏置1/8、200固定更新保持。每步四列实际目标均不增后才共同commit；不凭理想PGD收敛率替代F64实际验收。

原critic_fit内逐项写8个MASTER、8个HEAD、8个EXPORT，再写控制系数CRITIC_Q24。HEAD系数必须与当次实际执行的量化model相同。新的training_source和numeric_epoch、递归objective都以当次实际pin写入provenance；原terminal objective、原task/P原件仍可追溯。

typed_export在调用前记coupled_with_fit_pending。函数返回之前发生错误时不能报告零导出；以CREATED及各文件完整readback保留0/partial/8实际前缀。八个HEAD存在也不能代替八个EXPORT和完整critic pipeline的成功。

## 5. 原量化selector与可验证误差

导出后逐320行调用原critic_projections及critic_scores，沿原Reader整数算序、Q24舍入、±1/16归一化clip和utility_scale64。每行只输入当前两侧feature、history、true-P及原预算controls；不传ID/标签/teacher值。全部合法最大值唯一则取之，否则原action3 Abstain，哪怕Abstain不是并列最大中的一个。显式将selected_rows传入audited_actor，不能使用该API默认最低索引argmax。

对每个可见group s，用实际Q32值算
δ_s=max合法a |Qhat_s(a)-Q*_s(a)|，
α_s=max合法a Qhat_s(a)-Qhat_s(selected)≥0。
δ已经是原utility单位，包含实际拟合、F64目标、量化、clip后的全部误差；本审计不再把25728/Q24重复加到δ。独立量化certificate仍保存，用于分离误差来源，而非重复收费。

设选中action的child核为p，L_s=1+4a_s，则保序性给
E_s=2δ_s+α_s+L_sΣchild p E_child；
终端action没有child项。剩余rank=2−|history|严格下降。精确有理审计另外直接评估candidate与共同付费固定L→R→Emit baseline，核同根law双风险，并逐根核真实oracle−policy在[0,E_root]内。该上界可能很松，质量判定仍使用保存的实际精确gain/risk，不因有误差上界就宣布改善。

baseline是同common-scored-paid程序；它不是原廉价f0 baseline。对原廉价baseline的优胜字段保留null。质量负值是正常科学结果，不能变成技术异常或被自动换策略；无自动采用。

## 6. 工作与收费

| 阶段 | 固定成功路径工作 |
|---|---:|
| 原件首末读取 | 270成员，3385870B，每阶段一遍 |
| 递归teacher | 1次；320 terminal atoms、256 Refine atoms/Phi、1152 risk atoms、98304 feature words、896合法槽 |
| bridge设计 | 320×800整数特征，896缩放目标，640风险原子；group≤320 |
| 单位连接 | 896精确/64比较、3584整数串解析 |
| 设计连接 | 256000 feature-word比较、1280 mask/target-word比较 |
| 稳定拟合 | 200更新×4列；400matmul，409600000逻辑项；800精确目标 |
| typed导出 | 8MASTER＋8HEAD＋8EXPORT；CRITIC_Q24与两certificate |
| 新整数critic读出 | 320行，2560 head，3932160 projection乘法、2560 attention pairs、40960 control乘法 |
| 有限审计 | 1次audit、2个policy value/risk evaluation；最多640评估节点 |

teacher和两次policy各有原Phi256上限，总声明768；实际值另计。大整数最长8192bit、每阶段rational/guard/feature上限保留；这些计数不是机器指令、能耗或价格。Fraction解析/化简、源码/原件读取、数组转换、导出、hash和Python整数reader都是真实新增工作。原nominal每路径encoder/task/decision/P费用仍进入terminal_utility；本次缓存离线审计没有真的运行这些物理调用，因此不把名义费用当实际新增forward，也不把缓存当免费原采集。

## 7. 新runtime扩展和收尾

原NUMERIC_BINDING的182文件不替换、不降门。独立观察已由Root正常发布11c32083aee44949a287bb1afeb5555dbb2d53bb：一次import、0算术/模型/fit，保留143816B原stdout与九份真实分页。Root批准10个原文件281398B；AUTH的fractions_extension只预填这项已接受前件，新的科学批准、数值epoch、teacher和fit结果仍未知。

新entry先核所有local源和原182，再消费三份固定transport旁车；新extra必须恰等于观测并已由Root批准、与旧182不相交。仍由原MiniLmEpoch对合并catalog全文件preflight，之后才import非零adapter/Fraction；再做完整before/after模块、文件、映射及metadata门。没有依赖发现自行准入。所有旁车自身首末完整hash/metadata相同；观察H0不替代本次新的数值epoch。

H600/work540/final580、3GiB/CPU200、主读1GiB、epoch读2GiB、写256MiB、初始free2GiB+剩余写帽、收尾free2GiB保持。同步BLAS/大整数/OS调用不保证每次Python tick前可中断；外层H是有限终止边界。tmpfs容量非reservation。

所有阶段首错不被晚错覆盖；partial teacher/design/fit/export/readout/audit保存。主输出正常40件，包含MF；晚期readback/close/fsync/clock/free/manifest错使最终stdout/H失败，即便先前RESULT写入passed=true。验收必须原H0、完整双流、summary、MF及全部原件共同闭合。
