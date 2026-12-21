# 单次 saved-model HiGHS-ds LP 独立静态审阅

## 结论

803行 solve_saved_model.py、INPUT、PROCESS、FIXED_MENU、WORK_BUDGET 已完整审阅；四原始数据均正常Git全文取回并核完整字节/SHA256/Git身份。未见需要修改本固定源码才能继续的阻断问题。ROOT可在实际依赖恢复、隔离metadata stage和合同全部前置正常后唯一启动这次data LP。

本结论不是LP执行成功或神经模型质量通过。作者/peer没有执行LP、import/AST、模型、Torch、VJP、codec、H、项目测试或Git ref。独立metadata有1038项正常检查，仅字符串/身份/JSON字段与既有记录一致性，未计算A*c、solver或有理模型残差。

## 固定身份

- source：44272 B，Git31ede930ab32a1a48a7f4a9824b8bf76efbf4330，SHA96376d1ccccb13bb4b0c788de8823f15c335acf6c22ea5195fe6a4062a747474。
- INPUT：5945 B，Git4871412d460c975cecae1f43a2c0ddeca78d715d，SHA777d786718e6afb7d5a2f70f547d30af21d24356347c3ff178b5c73a6b2ca9f9。
- PROCESS：9932 B，Git8a90121783c5dc49e2e886a624ceb79c4e70786f，SHA30c4301d6be2fa32293ba7448667f0b9020e6f2015a4a09056a2f210dd555cd8。
- FIXED_MENU：Git6f88edafe6cb468c5f6315febec2806b46e45076；WORK_BUDGET：Git036184cc80849728db54e44cc6ab78884b10c102。

四数据合计1359709 B：proposal f6703b2dcfb8f9592165a01cf5dba377d5579034；MODEL213df7a02549dcc06d3a8b9fe6c709e6f8d98714；RECEPTION_RESULT a24e93d04a6525ab573894288d92e66f618429d2；manifest70fcff8aa485390980c8b97c2df6e5314d7c8801。完整针与阅读范围在SOURCE_READ_LEDGER及STATIC_METADATA_REVIEW中。

## 原数据和96行

源码282–383与真实四原件schema一致。既有receiver明确记录normal、23279212 checks、PARTIAL_RESTORATION、thetaF=null；该历史不改判。96行按三law/context/modality原顺序重建，24个文本位置保留；fine使用continuous代理的事实显式记录，没有冒充fine/Hamilton实际导数。原signed d=kappa-Q0不先逐行截成正部，dbar的最小向上F64关系另核，没有追加Q>=Q0行。

零solver位置只限精确dbar_i<=-||A_i||infinity。对||c||1<=1、t>=0，原行必成立，故该替换在原模型域内合法；最终证书仍遍历全部96原行，不声称数值轨迹与旧Hildreth相同。

第379行旧两个t_required<=各t0是当前已接收原件中的真实标志，不是有限Hildreth的一般保证。peer确认记录为true；新source仍会重新计算4608个旧primal乘积再逐值比对。本peer只核记录/字段，未重做这些数值运算。原VJP、norm、Gram和方向来源不因此获得新的证明。

## gamma、尺度与实际数值入口

gamma是ceil_pow2(tbar0)，零映射1；非零tau0在(1/2,1]。A/gamma、RHS/gamma和dyadic行除法都通过Fraction反核F64精确性及有限性；不是仅凭2的幂宣称无下溢。质量行提交为[-A/(gamma*s), A/(gamma*s), -1/s]，RHS=-dbar/(gamma*s)。96非负、simplex和两个tau边界共195行/97变量；SciPy bounds显式(None,None)。

source421的RHS单位范围门有依据：正dbar<=tbar0<=gamma，未归零负行满足|dbar|<||A_i||infinity，归零行RHS为0。全部195行的零方向/tau0 anchor精确检查。弹性原模型始终存在该基准，数值infeasible不得变成原模型或完整theta不可行结论。

已完整读官方SciPy v1.17.0两包装器，SHA与源码WRAPPERS一致；固定HiGHS submodule222cce79a2bca866dbfbcd91b55da11336ae88f4声明1.8.0。实际wheel与二进制仍依赖ROOT正常环境回执。所有固定选项处于该版本合法范围，parallel必须Python False。steepest-devex映射Choose，不额外承诺精确pivot轨迹。

仅一次linprog，4秒、10000iter；原始向量、状态、fun字、warnings及call时间均保存。只有status0/success/有限97字/唯一预期passthrough warning才导出candidate。额外警告会保守拒绝candidate，但保留原数值结果。LP非Optimal可返回x=None，此时0字节COEFFICIENTS明确没有新候选；旧/zero只当reference。

## 小项阈值的实质处理

固定C++实际链：HighsLpUtils.cpp89b31e04aa8849cece05dce8b7f18126824d6eeb的37–109；HighsSparseMatrix.cpp a493d2e7ad149be280ee0845240fa379b1d6be31的725–744；HighsMatrixUtils.cpp b55f4df79aa329732a56c5333e05d11c65e1b11c的51–257。最后函数197–212只保留绝对值严格大于small_matrix_value的项并压缩数组。

因此1e-12不等于原矩阵精确模式；小非零警告经C++highsLogUser，不保证进入Python warnings。source独立扫描全部195×97项（含tau列）并保存小项位置，未以Python警告为空声称没有内部删除。后续exact certificate使用完整未删原A。

## 精确L1、primal和dual

cleanup按精确和归一并向下转F64，再对48个实际差值核exact L1<=1，无容差。对非负F64 a,b，|RNE(a-b)|<=max(a,b)<=a+b，与最后实字验算一致；cleanup不被声称保持质量可行。

source分别保存raw x的195行精确残差、清理c在原d/dbar的96行贡献/t_req、两个原t上界标志及两个zero标志。t_req>0只是带elasticity的模型witness，不能称零elasticity质量可行。candidate、旧系数和zero上界各自标明来源；较好旧reference不能记作新candidate改善。

raw质量权重=(-marginal)+/s，没有额外gamma；目标t=gamma*tau与RHS的1/gamma相消。对归零行令权重0合法，再精确归一使w>=0、sum(w)<=1。z=||A^T w||infinity后，对原可行(c,t)有w·d<=z+t，故max(0,w·d-z)是原问题下界；dbar独立算。证明不依赖marginal最优，也不把tau上界或其他乘子称作原最优dual。

两种RHS分别有lower/upper/gap，负gap触发失败而非裁成0。只有exact gap=0才允许保存矩阵模型的精确最优声明。RESULT.original_model_gap是上下界数组；宽度应读CERTIFICATE.original_exact_model_gap_upper，不能把数组误用成标量。

## 有穷预算和失败出口

最大乘积数准确为4608旧primal+18915raw+4608新primal+4608转置+96原d+96dbar=32931。没有试跑来预填结果；缺候选分支保留旧reference/weakdual，有限但不合格raw向量仍可独立核残差。

合同为work12CPU/20wall，publication15CPU/25wall，RLIMIT CPU15/16，1GiB地址空间和真实cgroup内存、swap0、CPU0/nice15；service30s，外层H45s。4秒native选项不替代整个进程预算。正常8件；失败保持INCOMPLETE_DATA_LP_PREFIX和已完成组件，硬终止可能只剩前缀，不转成科学负例。源/输入有后像核对。

实际request完整绑定新unit/key、源和INPUT SHA及隔离SciPy解释器，不重设HOME/home/CODEX_HOME。PROCESS编制时的依赖BLOCKED是保留历史；ROOT必须以真实正常安装和stage回执满足前置，本peer没有臆造它们。

## 后继真实科学边界

本LP只提案保存A/48列/L1帽上的恢复系数。原96kappa、三law和实际模型端点在此执行数为0。两个proxy上界标志只记录，不暗中跳过后继三个lambda实际端点评价，这是已前瞻写明的协议。

后继需另冻结compose与actual评价：同theta0/原48basis、全部3端点、保护字节、F32帽、文本、动作、domain、全部96实际kappa。kappa未全过仍是partial/thetaF=null。heldout、mean/NDU目标臂均为0。正model dual下界只限当前线性子空间和L1帽；model零弹性也不保证非线性codec质量，更不证明global NDU optimal portfolio。

本peer保留两个数学/接口前置文档：OPTIONS_SOURCE_PRECHECK_ZH.md（0d297b86ead1f2893327b6bee3085bdec39e6e1a）和EXACT_CERTIFICATE_PRECHECK_ZH.md（19941fcab785ca01c3dd3dd2474d0c36d7db2a8f）。

意向Library目录：/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_saved_model_lp_peer_v1。本地executor离线，仅声明normal immutable Git保存/回读。实际依赖恢复、LP、其独立接收和后继模型端点继续由ROOT唯一完成；固定source与合同无需为本peer改写。

## 新增四文档的完整补审与两处限定

作者后送THEORY（2ae22d47bb954e6e48277aa5b85d18a64d8545b5）、RECEPTION（4ee2824ff91e825fa5cf8a79e3df0d625e2d398e）、FOLLOWUP（2d84337c794bcb48fa41b4a12617df634e8a9f59）、SCOPE（63bbc1fb3792d44a49c818cb908b78b47128264f）均已正常完整取回并全文读完，其数学/后继范围与source相符。无需因此改变固定source、INPUT或PROCESS。

两点用于接收和引用时的精确限定：

1. RECEPTION“无候选…零weakdual”不可被写成所有无候选出口的硬断言。source的dual_available由完整有限marginals和有效选项决定，与candidate资格相互独立；若x不合格而marginals可用，仍可产生合法非零weak证书。后继接收器必须按实际谓词重建，缺失候选本身不要求w=0。只有dual不可用或权重本来为0时才是零证书。
2. THEORY对旧gamma的“max(原t0,最大A元素)”属于过粗简称；旧已冻结规则是ceil_pow2(max(tbar0,max|A|))。新source明确采用ceil_pow2(tbar0)，无需为修正文档简称修改新数值程序。

这两点不改变本次weak证书合法性或静态执行前审阅结论，也不替实际运行给出成功标记。
