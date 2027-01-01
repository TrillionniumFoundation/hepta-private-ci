# Joint76 stored-F32 实际适配器：完整静态审阅与 R1 终审

## 1. 结论与完整阅读范围

R1 未引用 tree 3378cbaad43df7b1324a0b955500fa40ae633c1f 通过本次独立静态审阅，没有剩余执行阻断。实际准入及唯一运行仍归 Root；本审阅不把静态通过写成预算内运行成功。

先完整逐字阅读原 tree 51a3a47bd19e655ab571e4b11c23ff06e2f79a88 的9件、67532 B：driver437行、outer191行、cleanup102行、纯函数186行、完整原RNE2541 B、固定spec82行、协议与两份manifest。逐文件核UTF-8 bytes/SHA256，原freeze8/8吻合。

随后完整读R1新delta、protocol、freeze，并把delta内精确5处替换应用到已读原driver/outer文本，得到的全部新字节与Git新源完全一致。R1共10件、71588 B，freeze9/9吻合，原输入manifest及数学/spec/cleanup共五件逐字未变。无未说明的数学或预算变更。完整新旧身份见同包JSON。

另只读固定Schur生产源码 blob 28dd1ff473c174bcd5f04c4637d868893a91549c（41922 B，SHA a6ee5d65428334f64036465bc46e5c5d44762a581bfe81193545609c11668826）的lineage、228残差/候选、ExactJSON及summary输出选段；不把这些选段算成该大源重新全文审完。

未读取任何实际witness、summary、archive、NPZ或checkpoint；已读ACTUAL_INPUTS仅是路径/身份manifest。Root报告的rank76/Schur32实际成功属于已有外部证据，本次没有再次计算它。

## 2. V1 中发现的问题及 R1 闭合

### 正常完成也必失败的回执编码

V1 ready()拒绝所有float，但report.compute_cutoff必含wall_seconds/cpu_seconds浮点；encode(report)因此必报JSON_VALUE_TYPE。R1显式通过math.isfinite验证后允许float，NaN/Inf仍拒绝。科学输入和数值核心仍只接受原规范Fraction/整数；此次新增float路径服务耗时metadata，没有把实际残差或能量改成近似浮点。

### 终态观察截止

V1在wait4前检查40秒，正常observe_terminal返回后缺少第二个门，存在跨过截止后仍接受的窗口。R1在terminal为真后检查同一40秒deadline。晚观察仍保存wait4终态/CPU/RSS，但run错误使outer失败；cleanup不会抹去该错误。

### 最终stdout上限

V1只对第一次编码检查65536 B，receipt写失败追加错误再编码后未重查。R1在实际stdout写出前再次检查FINAL_STDOUT_CAP。超过上限仍为失败，不打印超额完整对象；若无法落receipt，Root应保留外部非零终态和已有工件，不能推定有完整自描述receipt。

### 保护比较计数

R1明确192条保护约束有两套各192比较：stored residual门与half-ulp充分门。保留protection_comparisons=192并明确它只指前一套，新增约束数和后一套比较数。没有改变原核心或执行旧控件。

原V1未执行且保留。R1 driver为24688 B/SHA5d553ebbd51337c54c6d3da6a91d1a4c411ad34332caf2b71864272756652ad7；outer为10106 B/SHA6d2da4bbad3c43a077a0847ac9c01e078003e604c922bce597a8c4a6eb789c15，直接driver pin已同步。

## 3. 联合见证、summary 与原输入接线

driver在RNE前验证完整原outer exit0/accepted_scientific_terminal、唯一child、无error/retry、七源前后等于固定Schur freeze、support入口/封装身份、原archive前后相同。summary/witness与outer的两个输出映射相同，witness写入closed/completed及bytes/hash一致。随后要求completed_compatible、原132+新96通过、非新holdout且非native，并逐条读取228个规范分数零记录。

rank门允许0≤Schur rank≤32并按44+rank绑定summary；具体本次32/76还由固定实际输入hash限定。adapter没有重新计算rank。它读取候选3×128绝对Fraction、继承minimum_half_energy与joint_dual_lower一致及增量正交为零，而不重算Schur、stationarity或共同dual。

特别核对same(w.minimum_half_energy,s.minimum_half_energy)：原生产源码summary直接取STATE同一Fraction，witness和summary共用ExactJSON的规范hex分子/分母编码。因此该比较正确。Root后制decimal/bitcount摘要并非原summary字段。相关lineage、228记录及scope字段也与生产源一致。

这条继承依赖固定源码与完整成功文件身份，不能只拿孤立布尔标志当证明。五个实际文件仍须按manifest逐SHA读取，失配/未知/incompatible在RNE前拒绝。

## 4. 只取原archive INPUT、固定列序及精确数值

完整archive先核原bytes/SHA；ZipFile核17成员roster、stored类型/大小/flag/regular属性后只打开prepared/AFFINE_INPUT_V1.json一次。完整有效read由ZipFile核该成员CRC，再核86463 B及固定SHA。其他旧witness、summary、NPZ、checkpoint不打开。finally重读archive仅用于原字节身份，不再次解ZIP或数值。

42008 B capsule一次base64解码，核整体、六段、逐行payload SHA，随后核teacher/protect/new32调用ID、父checkpoint/head metadata与原constraint_order。oldY段只参与字节/hash，不做数值解码，也不重建旧problem hash。

H严格为old protect32、teacher12、exposed parent32。适配器解码9728个feature F32词、3个I64 row ID；核心解码父3×128行384词，输入F32数值词共10112。新增32仍是已曝光开发点，未改名新holdout。

36个固定D从原hex字面值精确构成2^-298整数：53位mantissa、指数-56..-49、左移242..249；符号与移位优先级正确。q=[0_32,D^T,0_32]，没有F64/log/exp/SVD步骤。

analyze_joint_storage只有一个调用位置。rounder就是完整原SHA59b22bce的round_binary32_exact；384次作用于绝对X*，不是先舍入更新再加父行。规范Fraction完整成功路径最多614条解析：228零记录、1正交记录、1能量、384候选词。这里是静态路径计数，不是实际执行记录。

## 5. RNE、残差、半能量与可行性范围

原2541 B RNE与9599 B纯核心逐字不变并已完整再读。精确zero的符号规则、次正规/normal边界、ties-to-even、2^128−2^103溢出中点及输入/派生位数门均正确；overflow在候选成功之前拒绝。

残差单位2^-298、beta单位2^-299、Q单位2^-300、half-energy单位2^-299均一致；2*abs(residual_num)≤envelope_num因子正确。原核心最终门核58368乘积及同数加法、228残差、384实际误差检查。两个保护矩阵各为3×64。

输出完整保留228残差与228包络、逐词half-ulp幂、每行最大精确error、Q、stored/ideal半能量及带符号差。仅全部228等式精确成立时，输出相对理想最优值的非负optimum_gap。保护slab通过或stored能量更低都不替代等式可行性。

teacher tolerance/native margin/argmax/保护/EOS保持null，没有新调容差、F32格点最优或部署结论。父/新行来自实际F32值的精确差；旧历史F64 gamma值不自动认证全词表native margin。任何后续native迁移仍需共同hidden/执行语义、outside真实分数及已验证的误差预算。

## 6. 资源、终态、输出与失败成本

child在preexec/main固定CPU29/30秒、AS512MiB、1CPU、nice≥15、FSIZE1MiB、NOFILE32；alarm35秒。SIGXCPU/ALRM可进入失败记录；硬kill、CPU最后余量不足或介质故障可能使receipt不完整，outer仍保留真实观察，不能把失败写成零计算。此处静态接受资源上限，不保证2.78MiB witness的处理一定能在该预算内结束。

outer只有一次Popen，owned session和同一PID wait4；原helper只清理自有process group并有界reap。Popen尝试后无handle明确为UNKNOWN/whole_child=null，没有调用旧helper中不适用的finalize_cost(None)推论。cleanup得到终态不推定科学成功；R1补的观察时限门仍保留真实晚终态和成本。

wait4 CPU/RSS覆盖完整唯一直接child，child源码未创建其他进程。elapsed_observation_seconds是监督观察窗口，结束点包括少量parent日志关闭及source-after工作，不能当纯child内部墙钟。parent_cutoff也不含最终receipt/stdout/exit；Root必须另外观察outer真实退出。

outer自身/io/cleanup/manifest前后核身份；child四执行源、五实际输入和manifest也前后核验。child每次read返回字节在close前计入；原close后漏计问题没有重现。source freeze/协议身份本轮逐字核验，但不把未执行文档当科学调用。

输出目录与INTENT、候选行、diagnostics、receipt均create-only。三项登记输出的写入状态、bytes/hash进入child receipt，再由outer读取原文件验hash；child非零、receipt不完整、文件身份变化或写失败均使outer失败。完整残差/包络使用signed hex，Fraction规范hex分子/分母，1536 B候选字节单独保存，不把bytes直接送json.dumps。

child16KiB/outer64KiB stdout、1MiB diagnostics等为固定cap；不可捕获故障可只有外部终态和部分工件，不假装每种失败都有完整回执。没有科学重试、自动扩限、旧22控件或重新求解。

## 7. 最终审阅范围

接受R1当前固定来源/单次接线/数值及终态资源语义。V1问题历史保留，R1的四项最小修订均已闭合。未发现需要再修改数学、重跑已有资格或另建框架的事项。

本次0模块import/AST、0资格/测试、0solver/model/NPZ/checkpoint/RNE cast、0commit/ref。Git只新增独立peer及身份文件。所有384/228/192计数在本报告中均为源码所规定的成功路径，实际完成数与费用需唯一运行后另记。
