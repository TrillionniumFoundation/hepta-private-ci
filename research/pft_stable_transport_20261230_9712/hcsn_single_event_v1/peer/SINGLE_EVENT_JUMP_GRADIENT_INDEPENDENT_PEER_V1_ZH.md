# 单事件 jump/gradient：独立静态接口与数学审阅

**最终八文件静态审阅无阻断。** 绑定作者 tree d95f0bd125b0fa7c0341d8a763244003a9c90745；末节明确原预览与仅留存补丁的区别。以下没有任何新增执行或测试通过声明。

## 1. 阅读范围与执行边界

本审阅先绑定 HCSN 实际接口审计 tree 116bca95f44562a7319bb18c5a9ea3c11ec5355d，完整读取其中文报告、RESET_INTERFACE_MAP 与 AUDIT_STATUS；SOURCE_IDENTITIES 的24项仅用于固定来源定位，不能据此声称独立重读其全部24份原件。另完整读取已发布 commit 5eb0e3aa04fe4f31016dee5ffe851f1334102bc3 的静态θ补充 blob 98acf528915b828a455665cdf5c9109ee6f4c10e（6642 B / SHA256 69a14b1e78d12a3fc32baa2db324725ce552f309c9ea58eb3409f81a63941917），以及原reset理论与合同。

为独立核实实际符号与参数链，全文读取固定76066dd654595b9daaf4cea419ba67f3859df248的三个执行源码：PhaseNetwork 7870a48e…、PhaseAdjoint b6e6e0f3…、FeaturePhaseNetwork fbc1e19b…。此前已全文审阅同提交的binary_stopping field与README，原结论保持。没有重新审全部金融核、SciPy求解器或其依赖闭包。

全部活动限Git文本读取、静态数学推导、UTF-8/SHA元数据及未引用Git交付。没有导入/执行源码，没有ODE求解、数组、模型、资格、云、HIA、旧suite，也没有commit/ref修改。以下手算是独立预期，不是测试通过记录。

## 2. 旧接口到底提供了什么

PhaseNetwork._flow返回f、f_q、f_θ及f_input；连续段输入按外部固定时刻切换。forward没有events参数，既不搜索guard，也不执行reset。原金融继续域强制保留：bounded asset chart下界大于0.01，primitive拒绝asset≤boundary。金融boundary的完整参数导数，不是状态轨迹命中边界时刻的导数。

PhaseAdjoint先保留forward dense path，再从未来观察损失反传。观察jump加入residual/residual.size的正值导数；lambda是正号损失梯度。其反向ODE使用−f_qᵀlambda，参数积分使用−f_θᵀlambda并向过去积分。这与普通正梯度伴随一致。FeaturePhaseNetwork只对每层八列取既定七列、固定coupon坐标；新guard/reset参数若不在该图里，必须单独声明，不能自动塞入原七列。

实际map关于五类不同语义的区分恰当：离散Stem输入推进、固定窗口期望流、连续ODE、Brownian首达分布查询、离散posterior停止格并不等同。新确定性事件核可以使用连续ODE的一侧值与导数；它本身不让其他接口自动具备路径级首达/reset。binary_stopping的terminal observe拒绝既不是连续guard，也不是自循环reset。

## 3. 正梯度lambda与参数事件公式

记A=R_q、n=g_q、γ=g_t+nᵀf⁻、v=f⁺−Af⁻−R_t、b=L⁻−L⁺+ell_t+ell_qᵀf⁻。在固定光滑局部事件分支、γ≠0时：

δτ=−(nᵀz⁻+g_θᵀδθ)/γ，
S=A+vnᵀ/γ，
B_θ=R_θ+vg_θᵀ/γ，
z⁺=Sz⁻+B_θδθ。

δτ是事件时刻导数；z⁻、z⁺是共同参考时刻延拓分支的变分，不是对两条跳跃时刻不同的轨迹在同一时刻直接作差。

令lambda=−p。完整正梯度跳跃及显式参数项为

lambda⁻=Sᵀlambda⁺+ell_q−(b/γ)n，
G_θ=ell_θ+R_θᵀlambda⁺+[(lambda⁺ᵀv−b)/γ]g_θ。

独立核对方式是直接将事件cost变化 ell_qᵀz⁻+bδτ+ell_θᵀδθ 加上 post cost变化 lambda⁺ᵀz⁺；分别收集z⁻和δθ系数恰得以上两式。它也等于原p公式整体变号，并不需要逆R或逆S。n−与n+不同的矩形reset同样成立。

连续段显式参数贡献、初值参数贡献和终端显式参数贡献仍须保留。固定T、同一参数版本、同一policy导数约定是前提；本局部核不能替代它们。已有固定观察jump也不能被新事件式覆盖，事件若恰与输入/观察时钟重合须另定同刻合同。


## 4. 少量独立手算对照

### 4.1 降维reset，同时保留全部成本与参数项

取n−=2、n+=1、参数维数2，名义事件数据为

f⁻=(1,2)，f⁺=5，A=(2,−1)，R_t=3，
n=(1,−1)，g_t=2，g_θ=(3,−2)，
L⁻=7，L⁺=3，ell_q=(4,1)，ell_t=−2，
ell_θ=(−2,5)，R_θ=(6,−1)，lambda⁺=3。

这些值可由局部仿射g/R/ell与常向量场实现，不要求非物理的逆reset。逐式手算给

γ=1，v=2，b=8，
S=(4,−3)，B_θ=(12,−5)，
lambda⁻=(8,0)，G_θ=(10,6)。

另取z⁻=(2,−1)、δθ=(1,2)，则δτ=−2、z⁺=13。直接event cost变分是7−16+8=−1，加post cost变分3×13得到38；反传式给(8,0)·(2,−1)+(10,6)·(1,2)=38。该检查同时区分转置、R_t、g_t、g_θ、R_θ、ell_q f⁻及running两侧差值等漏项。

p⁺=−3、μ=2、p⁻=(−8,0)；原最大化Hamiltonian H⁻=−15、H⁺=−18，且H⁺−p⁺R_t+ell_t−μg_t=−15。这是额外的符号交叉核，不是新求解。

### 4.2 升维reset，具有可直接微分的完整轨迹

取qdot⁻=1，g=q−θ，R(q,θ)=(q,θ)，f⁺=(1,2)，Psi=3q1+4q2，其他成本为0，固定初值x且x<θ<x+T。直接积分给

q1(T)=x+T，q2(T)=2T−θ+2x，
J=11T+11x−4θ。

局部式给S=(1,2)ᵀ、B_θ=(0,−1)ᵀ、lambda⁺=(3,4)，故lambda⁻=11、G_θ=−4，与直接导数一致。这个例子防止接口把reset强制成方阵，或将R_θ与guard参数贡献相互混淆。

### 4.3 guard缩放及拒绝边界

把4.1的guard整体乘−2，n、g_t、g_θ和γ均乘−2，S、B_θ、lambda⁻与G_θ不变；原p约定的μ从2变为−1。若接口还记录穿越方向，该标签须随guard方向一致变化。γ允许负数；不能为方便只接受未声明的正向条件。

g(t,q)=q−t、f⁻=1给γ=0。此仿射例没有孤立横截穿越，必须拒绝该公式，不能夹住分母后冒称原变分。数值给定γ非零只是局部值门；是否首次事件、根定位误差是否受控、邻域内拓扑是否稳定仍是上层合同。原金融继续域检查也须独立保留。

以上仅手算预期，可供作者对照既定有限控制；没有执行这些例子，也不要求扩大已冻结资格范围。


## 5. 新三源码的完整静态审阅

首先完整审阅预览 source tree 4bedb4088225ea5f1c72a380a1cb32b685aeba05。event_pullback.py（blob c957840bbc4b5a79616af6c2928661d1fe167443，11537 B，SHA256 698c281540a3933184b19bf1a6af8614f9911bf7ac951837677a73ad07d275a9）、phase_event_geometry.py及check_literal_controls.py均已全文读取；没有导入或执行。核心与第3节公式逐项一致，未发现必须修补的数学或shape阻断。

### 5.1 event_pullback与参数链

严格JET_FIELDS拒绝缺项或额外项；输入只接受builtin int、finite float、Fraction及list/tuple/dict的规定形状，bool不冒充int。state两侧分别1至8，参数0至32；reset_q是n+×n−，reset_theta是n+×p，无方阵或可逆假设。finite float精确提升到其存储值对应的有理数，只保证对这些输入jet精确，绝不恢复未知真实轨迹。

事件要求segment_left<time<segment_right及guard_value精确为0，再计算γ=g_t+n·f⁻并拒绝γ=0。负γ可正常接收。S、lambda_minus、mu、Btheta、dt_state、dt_theta及事件参数梯度逐式正确。Hamiltonian residual使用p=−lambda、H=p·f−L，Rt和ellt符号正确；返回残差为0只验证代数接线，不能证明输入jet来自同一真实事件。

continuous_parameter_density返回Lθ+fθᵀlambda，没有假称已积分。total_static_gradient只加调用者已给的各段积分、一个event、terminal及q0θᵀlambda0；最多64段，参数/初态shape一致。不能用该汇总器的event_count=1反推真实轨迹只有一次事件。

### 5.2 Phase几何的边界

phase_reset_geometry严格返回新神经guard g=z0−h、reset=(r,a0,z1,a1)。reset Jacobian保留后三个状态，gθ第14列为−1、Rθ第15列仅首行为1。它如实返回实际guard residual，没有把离guard输入投影到阈值，也没有调用Phase模型。

phase_parameter_columns的14个原列恰等于旧FeaturePhaseNetwork的七列与其第二层偏移；随后加h/r两列直接导数0。这只是连续向量场无直接h/r依赖，不能据此删除状态灵敏度、事件时间或事件显式参数项。输出仍为4×16，但坐标语义已不同于原4×16，因此shape本身不能证明来源；上层必须区分raw旧fp与新参数图，不可再次把已重排输出送入同一映射。

该三源码不验证实际g/R源身份、C¹邻域、首次/孤立事件、继续域、reset后继续域或误差区间；对应false/未执行标志正确保留。其scope是单事件jet代数，并非已完成事件定位器或Phase实际适配器。

### 5.3 有界工作与失败计数

Work在每个显式rational primitive前增attempted，超过20000即拒绝；运算返回后增returned，规范结果bit cap核验后增accepted。bit cap失败可出现returned>accepted，且保留maximum_bits_observed。每个输入也分attempted/accepted；输入int过大在构造Fraction前拒绝。普通计算异常将trace标failed并保留已计工作。

8192bit是规范Fraction的分子/分母准入界，不是所有临时整数的界：两个准入数乘除的交叉乘积可达16384bit，加减的未约分分子保守至16385bit。GCD、整数内部循环、容器/拷贝、校验比较、hash、JSON、导入与整个进程资源均不在该显式arithmetic计数内；源码说明准确，不得称20000覆盖全部机器操作。

无效/非空trace在Work建立前拒绝，因此不保证可写入该trace。run最终完成标记、结果装配/trace拷贝，以及进程级资源故障，也不能被扩张成“任何失败都有完整终态记录”的保证。正式执行还需要根节点规定的有界外壳、完整退出状态与部分输出保全；这三份纯核/控制源码自身不是一个新的资源监督器。


## 6. 有限literal资格源码：静态预期与未覆盖项

十个正组覆盖速度改变、阈值/常量reset、显式时间reset、running/junction成本、移动guard、含参数的矩形reset、负横截、实际Phase字段/列映射、连续参数密度、总梯度汇总。Phase组有三次API，其余九组各一次，因此12次预定正常返回。八个负组分别在grazing、off-guard、segment边界、reset shape、参数shape、非有限、bool scalar、输入bit cap处拒绝；合计18组、20 API入口、12返回、8预期拒绝。

正组所有literal预期经独立静态计算一致，特别是第4.1节混合成本矩形例；continuous期望(37,51)，total期望(25,40)均包含原Lθ与初态项。输入deepcopy比较验证正常event函数不修改jet；trace尝试/返回/接受关系及内部时间恒等式另有断言。

这些是源码的预期，不是已通过事实。控制没有重新执行旧模型/ODE/定位器/旧suite；也没有覆盖每个维度上限、全部浮点输入、晚期规范bit cap、进程级中断或输出失败。原预览checker的正常正例trace被检查后未逐API保存，仅凭20/12/8汇总不能声称保留所有原算术trace；此留存缺口已由第8节最终补丁闭合。运行成本仍须从唯一实际外部记录取得。

以m=n−、n=n+、p=参数数、s=已给积分段数计，完整成功event路径显式Work算术次数为
7nm+5np+12m+8n+5p+15≤2063；
continuous density为p(2n+1)≤544；
total gradient为p(2n+s+2)≤2624；
Phase geometry为一次减法，列抽取为零次Work算术。
因此20000门在当前维数内正常不会耗尽，它不是资格已经覆盖的压力失败路径。这个计数来自逐式静态展开，不含任何Python执行或内部GCD操作。

## 7. 接入与解释范围

最小数学接口可以接到同源的一侧f/fq/fθ与正lambda上，前提是来源和坐标同版，外部已确定一个严格位于segment内的孤立横截事件。固定观察jump、输入切换、终端和初态项仍独立保留。事件恰好同时发生、reset后的再次触发、Brownian首次命中、事件次数变化以及真实F32/native误差均不由本核解决。

三源码没有事件搜索、ODE积分、模型前向或历史参数反推。没有实现物理多owner执行，也没有速度实测。即使数学控制后续通过，也只能证明固定有限输入和对应拒绝门的实现一致性，不能把相同guard名称转移给已有的分布级Brownian算子。

截至本静态审阅，固定数学与已读源码无必须修补的实质错误。最终执行入口/冻结文档与源文件读取身份应由根节点的独立准入绑定；本报告不以静态公式正确替代实际进程终态或完整成本。


## 8. 最终留存增量、冻结与准入结论

最终作者tree为 d95f0bd125b0fa7c0341d8a763244003a9c90745，八件完整文本均已读取。两个计算核保持原blob不变。最终checker改为blob6390392f9f7e40f1c0ddf76e90668466e4f8db24，9993 B，SHA256 fd38eb4562efcb9228a8e226b3ad04c36c2eae9299829adcdbe6d1567a7cfab6；原9037 B/c624755e…快照仍保留。

已全文审阅新checker，并以纯文本比较核对check、base、event_case及十个正例函数原字节未变。改动限REPORT新增记录数组与current_group、call保存json_ready完整返回及work、refuse保存预期拒绝trace/意外异常trace、finally增加262144B输出门。没有新增API或案例，18/20/12/8与手计174个check的预期未变。

这闭合了原预览只保存组名/状态、未逐API留存正例结果的缺口。返回记录在后续一致性断言前保存，拒绝记录在检查失败trace前保存；因此这些后续普通断言失败时仍可输出已观察内容。json_ready逐Fraction保留规范分子/分母字符串，没有用浮点打印代替精确结果。

stdout总JSON在序列化后按UTF-8字节计数，超262144B时只写有限failed摘要、numerical_records_retained=false并抛错，不能验收为成功。这个门不是序列化前的内存界，也不保证MemoryError、stdout故障或硬终止时完整fallback；外部有界进程终态与原始日志仍不可省。正常报告不得只凭status字段验收，应合取已知正常退出、源身份、完整JSON、18组/20入口/12返回/8拒绝及12/8原记录齐全。

最终数学/API、SOURCE_BINDINGS、待审protocol、AUTHORING_STATUS及freeze均保持“prepared、未执行”的历史状态，未把静态手算写成实测。协议明确隔离解释器必须先将已冻结可信目录加入sys.path；不能直接假设python -I file.py保留模块目录。建议资源CPU soft10/hard15秒、wall20秒、AS256MiB、一核与stdout cap仍须由根节点真正的准入外壳落实，不能从这份纯控制脚本推定已经限额或测得成本。

**最终意见：数学、实际Phase字段接线、有限控制预期与留存补丁均无剩余静态阻断。** 此准入意见严格限于固定八文件的单事件jet代数及新增有限控制；真正事件位置、连续轨迹、domain、误差、F32/native及模型任务效果仍未通过本次审阅得到执行证据。审阅者0执行、0数组、0模型、0旧suite、0云/HIA、0commit/ref。正式运行与发布仍由根节点单独负责。
