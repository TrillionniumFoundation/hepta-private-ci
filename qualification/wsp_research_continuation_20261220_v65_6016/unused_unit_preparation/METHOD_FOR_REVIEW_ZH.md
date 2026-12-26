# River：固定零单元的一次独立直接编辑

状态 SOURCE_ONLY；本次未执行。原三臂已结束且资格失败，完整原件和后置字节核验均保留。本次是新目标、新claim和新目录，不重建或重训三臂，不追认旧guard。

## 来源与唯一问题

绑定原A完整NPZ、368个F64字、TRAIN_Z(32×10)/y、TEST_Z(2172×10)/y、row IDs、Preprocessor、原A测试预测/logits及原FAILED RESULT/ENTRY/PROCESS/retained manifest/after-only review。16件原输入逐字复制；科学算法不读作者历史曲线或测试评分来选参数。

结构仍10→18→8→2、ReLU、368参数。先验证W1[7,:]18字、b1[7]及W2[:,7]两字共21字为正零，只可改这些位置，另外347字必须逐字相同。H的V2核心19,243B/d6cec941b396215ff83859acbd4d51eb52a23c7101b7f7e9945ed73c2685567c，设计3,050B/25c9a7ec614f91dd86c92ad07ff88ca6c9f864e88978ae93e8c16a2389453161，全原字复用。

## 单次流程

1. 原作者MLP.forward对train32调用一次。sys.setprofile只观察同次原MLP.hidden返回并复制H1字节，不额外调用hidden/forward。保存32×18 H1和32×2 logits。
2. 核心只接H1、logits、train labels。固定原顺序首个误分类行；若无错误，0LP、0候选、0test。
3. 最多一次highs-ds：20变量、≤70行，最小19个incoming/bias的L∞半径，输入盒[-4,4]、r∈[0,4]，time_limit2s、maxiter500、原1e−9容差。没有第二点、clip、邻点、重试或测试选点。
4. LP前回调必须已持久写出LP_ASSEMBLED。每个独立阶段快照编号保存，异常/warnings/attempt/return均留存；非有限原solver标量使用其binary64原字标签保存，不让JSON丢掉失败，不改变数值分支。
5. 19个返回值唯一RN32，然后整数精确提升到F64；固定输出[-s/2,s/2]。保存原19个F32字，实际存储门只做整数lift比较，没有第二次F32 cast。
6. 候选最多一个：NPZ保存→重读→全368参数原字核对→347未编辑字完整检查。固定候选之后，至多一次edited train32 forward与实际门。
7. 只有实际train门通过，在同一本地runtime按固定顺序对A和候选各做一次完整test2172 forward。全部logits、预测、每行配对、所有回退/收益保留；测试不能触发新点或重试。

最多4个完整forward、4408行：base train32 + edited train32 + base test2172 + edited test2172。训练门拒绝则两次test均0。第一个forward观察器不替换数值函数。A的每次参数身份均受原完整字节约束。

## 两种门不混淆

核心Fraction后验核的是实际F64装配的LP行/界，保存全部精确残差及负行。它不冒称理想未舍入表达式。

实际分类门独立要求：参数有限、六数组形状/dtype完整、347不变、最多21变、19输入字等于唯一F32的整数提升、输入L∞≤4、输出±0.5、固定首错目标正确、所有原来正确训练行保留。

实际门通过不代表2^-20原LP存储残差全非负，两项必须原样分列。数值LP失败不是严格不可行证明。候选实际门拒绝仍完整保留候选，不测试、不修改。

## 严格同环境测试

当前local已有Python3.12.16、NumPy2.3.5、SciPy1.17.0、threadpoolctl3.6.0；不导入Torch、不安装环境。A与候选测试均在该同进程同库完整执行。原ROG三臂预测只作为历史对照，保存local A与旧ROG logits逐字/预测差异，不把历史预测充作唯一配对基线。

这是独立label-using Hepta编辑，不是作者原WSP方法或无数据编辑。2172测试已曝光，不是新holdout。target只来自train32，test顺序/门预先冻结。

## 原运行时复用及窄caller修复

N的lp_runtime.py原7,778B/9bffa65ae6fcbeaa4fad480681e217fdcc30bc3932d748b4adbee671ead5c522复用；采用N V2已保存4,141件/276,764,065B完整inventory（含16个charset来源），不新枚举环境。实际前后全字核验以及模块/可执行映射/线程库报告仍必须通过；已有元数据不等于本实验已合格。

root已实证该runtime的文件audit把/proc/self/maps canonicalize为/proc/PID/maps，而旧allowed只有字面路径。本caller在装audit前只加入os.path.realpath('/proc/self/maps')，并强制等于当前getpid对应路径；保留字面，不开放/proc目录，不改runtime源、不增加getter或探测。

-I -S -B、单一固定site根、全线程环境1。数值bootstrap前process/network Python audit，之后精确文件集合audit；不声称有额外kernel sandbox。threadpoolctl只绑定已有pinned libc句柄，不改数值函数。FE_TONEAREST、MXCSR无FTZ/DAZ且异常mask保持，前后原文件与输入均核验。

## 有界入口与留存

父CPU8/15至Popen，之后8/10；子10/12，继承上限相容。父地址空间soft512MiB/hard1GiB至Popen，子保持1GiB；Popen成功后父收紧到512MiB/512MiB，避免先降低父hard再让子提升的必然拒绝。子20s wall、父45s；worker协作8CPU/18wall。唯一Popen、真实wait4、stdout/stderr和所有失败前缀。未知/超时不自动重投。

science≤4MiB、64件、单件≤1MiB、events≤96。集合差异先写FILE_SET_CHECK再失败，不删tmp以通过。父retained≤8MiB/96件、ZIP≤16MiB；启动前32MiB空闲门。所有输入/源/解释器前后完整读回，解释器采用其已观察uid/gid/mode与SHA，不误用任务文件owner规则。

调用intent/return分列；LP≤1、RN32≤1/19值、candidate≤1、actual train gate≤1。完整368与347比较、精确残差行、runtime字节、所有durable阶段保留。BLAS内部操作数不冒充已测指令数。parent overall_passed只表示执行/来源/记录闭合；candidate_accepted是独立训练门，负科学结果也可完整结束。

本准备只写源、AST检查、原字绑定和冻结请求，任何forward/LP/目标函数仍0，由root审后唯一正常派发。

