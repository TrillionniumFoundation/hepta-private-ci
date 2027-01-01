# NDU 总体矩界与全局控制：统一有限组件协议 v2

状态：源码与固定病例准备，未执行。新身份 wsp-bd719729-ndu-moment-control-finite-v2；Root独占正常Colab派发。既有u512的16输入/输出不修改、不扩大、不重放，也不接触任何SDK store/lease。

原矩参考模块10,787 B/SHA5e0c256ccf76a325d7054f085f68378ad5797d5bfc4184b9f1df24ab1d5b98f1保持原字。两数学正文分别SHA a55fdc5bdcdffd30e176933883612f59bd246fd07d747f0d4d70f147313ce4f8和b0164652d1029fe15ae4fd5435d83189aa1c70e110a60481b06a7dd12030f8a3。新增checker不能生成被测expected。

## 83个固定病例

19合法矩域极值、7预期矩域/参数拒绝、2常数收益、24平方根、8 log、9有符号radical、3严格类型、6规范整数运输、2 cluster负对照、2完整控制模型、1精确二项式覆盖诊断，共83。原参数和手工单根expected全部在FIXED_CASES.json。预期拒绝必须保留，不是删掉的失败。

极值覆盖beta为0/阈值及两侧，全部上下分支、驻点端点/内点/D接点、D=0/1、单点、负收益平移缩放。空域不允许推出改善；R=0仅用专门入口。expected用有理常数加单根独立写出，以整数平方化简/有符号根幅值比较，不用被测函数生成。

平方根用平方不等式和宽度核验；log用独立exp有限Taylor和正尾界验证 exp(下端)≤x≤exp(上端)，固定128阶。全部数学值Fraction/整数hex，无binary64目标值近似。标准CPython C实现isqrt/comb会实际执行；HIA/VM/原生目标调用为0。

## 两个完整控制模型

合成beta=4、Delta=1、G∈[0,4]，两个观察分支各1/2，每个二选一。

1. 原四策略反例：A支付0/1，B支付0/4；全局最优(动作1,动作0)，值9/2−2sqrt(5)。条件重选NDU选(1,1)，值13/2−2sqrt(13)，保留负例。
2. 观察累计收益0或2后回到同一物理状态，剩余支付0/2。保留累计收益的(1,0)得到常数完整收益2；仅按物理状态的最佳常动作值7−4sqrt(2)<2。完整反馈类和受限类不能混称相等。

每模型全部4策略的两分支收益/矩/NDU区间及一个预声明uniform四策略混合的8分支都保存。一般随机化保证来自law凸性证明，单个混合测试不替代该证明。

用有理外覆盖D*=[1/2,2]×[0,4]。真实最优域[2/sqrt(5),2]×[0,4]包含其中。在D*上正项−Delta+beta²Delta/(4lambda²)∈[0,15]，E(G−b)²∈[0,16]，两坐标导数绝对值仍≤16；这是专门证明，不能无条件外推原D的界。

每模型固定16×32中心，独立比较完整law F、完成平方F和固定lambda/b的增广状态Bellman。每格上界为中心+7/4。完整策略NDU参考在网格后用于比较，不选择中心；算法可行下界只由已访问中心返回的合法策略提供。最后保存所有格/策略及完整上下界、7/4离散化界、向外求值宽度；粗网格gap可宽，不宣称近最优效率。

## cluster解析负例

(0,1)配对的mean(Y²)=1/2，而mean(Y)²=1/4；uniform成员方差1/4，cluster均值方差0。大小分别1和2的固定组(0)、(1,1)，uniform成员均值2/3而uniform cluster均值1/2；权平方和5/9。它们是代数例，不是样本。

另固定n=64独立cluster，每对成员完全相同且单成员Bernoulli(1/2)，K=1、delta=1/1000，不抽样。正确/错误半径分别sqrt(log4000/128)、sqrt(log4000/256)。向外log/root须证明位于(16/64,17/64)和(11/64,12/64)，于是精确尾分别：
- 2 sum(k=0..15) C(64,k)/2^64；
- 2 sum(k=0..20) C(64,k)/2^64。
checker必须验证前者≤delta、后者>delta；保留全部65个质量，用math.comb与整数递推交叉核。此反例在运行前按解析性质选择，不是实际系统显著性、独立性或抗变量收益结论。

## 计数与独立性

成功计划83/83病例、1180原JSONL记录；原模块显式顶层函数73attempt/61return/12预期raise；显式区间方法29attempt/28return/1预期raise。1024控制中心、4096策略F恒等检查、4096 Bellman状态动作值。独立exp16次/2048项；comb65次/递推65检查。独立整数sqrt调用实报。计数限显式接口/逻辑步，不声称覆盖内部全部Python/大整数操作。原模块内部互调未全插桩。

记录写入attempt/completed和已完成字节分开。失败保留当前前缀，不把完成前缀当所有历史尝试上界。没有优化器、梯度、神经forward、外部数据、RNG、原HIA/Rust/SDK调用。

## 正常路由、入口与限额

Root通过既有正常hepta-compute Colab PUBLIC_ML plan→execute→read→collect→release，实际plan决定资源；现存runtime须走正式显式绑定。不能修改profile/selector/state、轮换账号、复用UNKNOWN或绕过task ownership。本包无H请求/分配。

入口：python -I -B source/run_once.py <ROOT_ADMISSION_SHA256>。工作进程单进程无子进程；55秒停止新数学工作，含打包/末次fsync成功≤60秒、65秒CPython SIGALRM退出触发；CPU45/46秒，AS256MiB，自身affinity限制到一个已允许CPU。外部正常provider覆盖完整启动/运行的总墙时90秒，其真实执行记录由Root建立，worker不自行证明provider约束。

新可移植标准库合同为CPython3.12至3.14、Linux little-endian。记录当前解释器实文件和关键stdlib/动态模块原字，运行前后核；不冒称等于旧ROG/旧Colab或完整stdlib闭包。两原数学源身份保持独立。

单文件/归档各8MiB，raw树32MiB，raw+ZIP+外置packing terminal≤48MiB；最终manifest和terminal也计入。每条记录fsync，源/输入/原结果归档逐成员CRC/SHA核。所有成功终态都在真实退出前，必须另有外部exit0；打包/最终资源失败仍为整体FAIL。CPU从进程起、wall从预算入口起，二者不能相加。

## 前置门及交付

SOURCE_FREEZE绑定全部原数学源、新源码、病例及协议；独立source-review须绑定freeze和FIXED_CASES，Root再create-only生成真正admission。默认模板false。现成数学review不自动授权运行。全部源码/病例在第一次数值前冻结，不自动重试。

完整保留stdout/stderr、原review/admission、runtime观察、全部1180记录或失败前缀、RESULT/manifest/terminal/packing terminal、源与输入和真实外部工具对象。当前未填真实收益L/U、beta/Delta、epsilon/eta，未授生产、ACT、Call-Put或真实收益接受权限。

## v2 生命周期与失败收集修订

保留v1源码、冻结和未执行状态。v1的65秒SIGALRM可能被顶层except捕获后继续失败fsync，不能称为硬终止。v2在SIGALRM交付后直接os._exit(124)，普通异常处理发现已过该时点也直接退出；不进入可被捕获的失败循环。CPython信号交付仍不是独立OS watchdog，65秒不作为全进程硬期限证明。真正覆盖启动、C调用、收尾和退出的90秒上限必须由Root在当前正常provider合同中建立；若实际profile只允许60秒，本计划不兼容，禁止派发，必须另行冻结适配，不能扩大既有profile。

正常collector必须收取actual_once完整原始目录，包含已fsync的RECORDS.jsonl前缀、任何末尾部分记录、INTENT、RUNTIME_OBSERVATION、可能存在的RESULT/manifest/TERMINAL/FAILURE，以及stdout/stderr和外部终态；ZIP不存在不豁免原始前缀收集。SIGALRM直接退出可能没有FAILURE.json，必须记为实际缺失而非补造。归档成功时另收ZIP和PACKING_TERMINAL。collector实际配置与owned环境在Root执行准入前独立绑定；当前模板不声称已完成该绑定。

数学源、固定病例和全部数学计数原字不变。此次没有parse/import/数值或H执行。独立整数sqrt计数在调用前递增，是attempt计数；异常时不能称completed的上界。
