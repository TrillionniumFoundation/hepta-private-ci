# HCSN 共同快照缓存：数学 API、受控变化与费用 V2

本包是 hcsn_async_cells_v1 的独立后续源码准备，不修改或重跑基线。本版本新资格、图导入/调用和云执行目前均为0。主线程先审源码和差异，再决定唯一新增资格及以后的一次实际。基线freeze为 f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523。

## 1. 受控方法变化

只有两项方法变化：stamps[j]=7*floor(k/7)的共同快照调度，以及同进程串行、28条、无驱逐的完整观察缓存。原clean_d2、49个A项、原图字节、q=.3、rho=1e-5、epsilon=1e-14、grid48、root_tol=1e-10、130事件、L=13诊断均不变。

CORE_SCHEDULE_ONLY_V2.diff仅有时间戳赋值和profile调度字符串两处；原core另存baseline_reference。不采用可选7m更强界来改变诊断或停止门。不读取基线实际轨迹来调目标、参数、精度或调度。

每次cached返回仍经原core完整reply编码/解析、全七区间、input digest、owner/版本、闭盒和提交误差检查。版本schema、freeze、来源、cache计数与工件变化是对应记录变化，不是数值模型变化。

全130事件的共同输入版本S={0,7,…,126}有19项，诊断D={13,26,…,130}有10项，交集仅91，中心0已在S内，因此至多28个输入版本。逻辑请求仍≤141。串行miss→求值→插入、失败即停止且不重试，是图调用界的执行前提。提前结束只报告真实前缀，不把141、28或113当实测。

## 2. 完整精确key与不可变七区间

构造 WholeObservationCache(oracle, caller_owned_empty_progress)，调用 lookup(seven_fraction_tuple, purpose, identity)。

identity完整含context、profile、graph、arithmetic、precision；context须匹配profile规范摘要。actual填入完整原图/设计身份、当前source freeze、endpoint codec、ObservedPoint、mpmath版本/精度以及完整core profile。输入是盒内固定2^-48网格上的七元Fraction。

key是完整identity规范字节与完整输入规范字节组成的tuple，不依赖摘要相等判断。摘要仅用于报告。purpose和逻辑序号不进入复用key，它们在各次记录保留并由core重新绑定reply。不同完整身份或精确输入不得复用；actual的身份固定。

miss只接受完整返回的七个有序Fraction区间，逐端点检查类型和位长，转换成tuple-of-tuples。caller的list不作为缓存容器保留。hit只返回已验证的完整不可变值，当前请求的core检查全部继续。这里采用可信Python的值语义，不声称能抵抗恶意直接修改对象内部字段。

已开始底层求值的miss异常会将cache置为失败状态，拒绝后续入口；失败值不入缓存且不重试。新dict先准备，异常时按registry对象身份恢复原dict。容量拒绝在底层求值前发生，原条目不驱逐。actual对任一异常停止；合成控制中拒绝后再查旧条目仅用于检查状态保持，不是实际重试策略。

busy gate防止重入；适用范围是可信、串行、同进程。它不是多线程安全共享cache、网络缓存或多运营商实现。区间来源和key身份本身不能证明不可信节点返回值的包含性。

## 3. 有限内存账与成本

硬容量28条，无驱逐；身份规范编码≤65536 B，输入≤8192 B；保留的规范key+payload总量≤4194304 B。这个账不是总Python内存，dict、对象、副本、trace和解释器由实际RSS及512MiB进程限制覆盖。每实例逻辑入口最多141。

分别记录logical attempted/returned、lookup、hit/miss、底层miss attempted/returned、完成/失败miss、插入/回滚、保留条目、规范字节和evictions=0。显式key/payload序列化及SHA调用另计，但不冒充所有Python/整数/内存操作的完整指令计数。

cache body时间含oracle，嵌套oracle时间单列，不能把二者相加。完整child wait4包含cache键构造、哈希、校验、图、消息、算术、诊断、来源读取和最终工件；父封装独立记账。明确instrument的读取字节不是Python和原loader的全物理I/O流量。

## 4. 底层图与逻辑请求分别绑定

ObservedPoint、exact_endpoint_codec、actual_bindings及原图文件逐字复用。ObservedPoint只在miss调用，其point/构造器/资产方法对/区间解码记录是真实底层工作。core的oracle_attempted现在表示逻辑cache请求，不能直接当作图求值数。

正常终态要求logical=中心1+已提交事件+实际诊断，hit+求值miss=logical，每个miss对应一条真实point且source index和输入digest一致；每次逻辑请求的purpose和context独立匹配。完整七观察仍供dense A行使用，不能把不同输入的观察片段拼接。失败时的四资产完成数由原wrapper真实前缀给出，不按正常值推定。

## 5. 资格、云入口与比较范围

QUALIFICATION_PROTOCOL_V2只有六组新增语义，旧八组不执行。通过且主线程审actual后，builder才能生成新的ACTUAL_AUTHORIZATION_V2和单次Colab入口；builder不发plan/execute。

Colab最终可执行.py实际大小必须≤262144 B，先记录bytes/SHA再检查，不能拿通用2MiB归档额度代替。资源和原owned-child cleanup沿用基线。新输出根pft971240_hcsn_coalesced_cells_v2不覆盖基线；CACHE_TRACE.json是新增第四个side artifact，并由public与bundle绑定SHA。

比较应同时给出各自停止事件、严格后验界、logical/hit/miss、真实图与资产工作、缓存内存账、消息字节、CPU/wall和provider身份。同后验门不表示同轨迹、同事件数或同一云硬件。各一次只构成固定实例证据，不证明统计速度优势、物理网络收益、全模型训练或历史权重识别。

q=.3继续依赖原whole-box证据与明确的mpmath显示guard假设，不重算Hessian、不恢复未保留的旧二进制端点、不声称数值库全形式证明。

