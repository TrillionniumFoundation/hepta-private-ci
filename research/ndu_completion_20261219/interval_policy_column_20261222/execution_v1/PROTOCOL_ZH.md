# 固定22项 interval consumer 资格：最小有界入口

## 来源和执行范围

本目录是独立 source-only 后继；没有 H、import、AST、fixture、LP、模型、AD、exp/log 或 Git 执行。Root 才能按 REQUEST.json 唯一派发。固定 core_v1 六件、其八个旧依赖及原 fixture_execution_v2 的 read/put 入口都完整读、按 SHA 接入；所有数学核原字节不变。新源码只包含一份薄入口、22例 progress 副本和59行只观测 Work 的 helper。

被复用原入口属于已实际40例的 exporter 资格。它的 H0 不认证本次新 LP profile、22例、观测helper或新源码；本次只继承已读源码/费用/失败处理模式。运行解释器固定 /usr/bin/python3.14，版本3.14.4，7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，-I -S -B、optimize=0。不依赖 NumPy/Torch，也不安装东西。

运行时范围是解释器原字节首末相等，以及实际 Python 模块来源只能在冻结源码路径或 /usr/lib/python3.14。输出保存 before/after 模块路径；新合法标准库模块可在后半出现。这不是158个标准库原件或全部 native mappings 的完整身份认证。

## 不变的数学和案例

原22项顺序、10返回/12指定拒绝及每个数学 assert 全部不变。progress副本只是 start/return 通知，2 hunks +12/−3；独立 CASE_ORACLE.json 给完整姓名/结果/拒绝码，并列出10正例的手算值。数学正确性仍由原固定函数体逐项 assert 和独立 primal/dual verify 决定。

两端区间问题使用上成本认证候选、下成本形成乐观最优下界；保留原160位叶和未投影全根折叠。旧 exact128 文件和 interval 拒绝门不变。数据全部 synthetic_fixture，不认证真实模型/decoder/数值 verifier/完整可见历史公开性。结果明确 synthetic_only、authority=deny_all，不能用于改变物理策略。

正常路径是18次新 LP solve、各自原 verify，另1次旧 solve/verify。新LP Work 19个（9完整双问题和10被拒路径），旧LP Work 1个；完整 exporter Work 7个，另一次改字节请求在创建Work之前拒绝。全部19+1+7实例要匹配，不把重复policy/跨epoch失败之前已做的导出隐去。

## Work观测和费用边界

新 helper 仅派生原 Work 类型、调用原 __init__ 和原方法，未改 q/op/add/mul、seal/result 的算术体、原数值帽或 return 值。它在原导入顺序中先注册类型，然后后继模块导入该观察类型；数学源仍原字节。每个实例保存构造尝试/返回、创建案例、全部原counts、原primitive attempted/returned/failed、首错以及deadline检查失败数。LP的q/op、exporter的q/add/mul分别记数，输入/oracle裸Fraction构造与整数比较不冒充已登记指令。

原 LP fraction_returns 在 seal 检查前增加，因此包含可能被位帽拒绝的候选；新 wrapper 的 returned 另表明原 primitive 的返回已被观察。若异步截止发生于返回与记账之间，primitive_in_flight 及 owner_interruption 保留未闭合状态，不能把它填成成功或已知失败。普通格式/IO异常由 owner primary_error 保留，即使所有 Work.first_error 都为空。

每个新/旧LP维持50000检查结果和20秒deadline；新profile输入4096/返回16384位，旧profile128/4096位。exporter维持250000次/4096位。实例数上界19/1/7在创建前执行，因此已检查候选总量的粗界≤20×50001+7×250000=2750020；此处50001只容纳最后一个已检查后拒绝值，不是提高成功返回帽。正常新双问题每8列保守≤2019个 LP检查结果。本固定22例只用1或2列，仍保留通用原帽，未把当前小值当新算法定理。操作外的输入构造和fixture手算纳入真实 wall/CPU，未声称该总量覆盖所有CPU指令。

## 输入、输出和截止

沿用 work20 / final27 / H30 秒、512MiB、CPU100%。正常输入24件首末完整读取：解释器1、入口freeze+7个payload为8、core MF+5payload为6、旧依赖8、原read/put父入口1。模块加载12个：11个原数学/fixture模块（最后一个是progress副本）加只观测helper；只compile已经完整读并核SHA的raw，无隐式candidate源复读。

原 read/put、O_NOFOLLOW、regular single-link、whole SHA/EOF、首末自然metadata、close首错保存、O_EXCL新输出及fsync均不变。source/core/依赖首末 pin 与metadata必须完全相同。受保护工具控制侧件既不读取也不删除，不作为模块或业务输入。

保持32MiB总read reservation/request/return帽、8MiB单文件、128次整读、2048底层read、65536B块；4MiB累计写、6次put、4096底层write，并预留512KiB失败输出。正常24×2+3=51次整读含51个最多1B EOF探针；每侧源码总量另有精确计算文件，并验证≤8MiB，所以总正常reservation≤2×8MiB+4MiB+51=20971571 B<32MiB。部分系统调用额外requested字节仍受原独立累计帽限制，不假设每次os.read必满。

正常输出仅 FIXTURE_RESULT.json、RESULT.json、OUTPUT_MANIFEST.json。两完整结果保留全部已完成例的数学细节、22行状态及全部Work快照；后者不能被原 successful-only LP_work替代。结果写完后全部反读SHA/EOF并核完整输出集合/总字节，stdout flush后再核27秒。结果内pre_finalization_ok不是H0；Root还须确认实际exit0、持久终态和双EOF。

任何异常锁存原首错。后续case保持not_run，当前case若开始而未完成则failed；final_source/close等错误作为cleanup追加。deadline不能被预期ValueError/ColumnError吞掉，指定拒绝码不包括budget或timeout。迟到失败不覆盖既有完整/部分文件，以保留512KiB和最多6次create尝试尽力保存缺失结果与 FINALIZATION_FAILED.json，并真实非零；不能把晚失败改成成功。

## 根抽签不能稀释成可行：与真实像素修复的边界

对同一已冻结模型、输入、信息、物理律及成本口径，并假设抽签自身开销为零、共同抵消或已以相同方式计入两列，令单个候选相对baseline的逐输入hard增量为 d，固定鲁棒集合 W 的支持 S=sup_w w·d>0。若在看到隐藏输入/噪声前，以固定α∈[0,1]独立抽签选择候选或baseline，则每输入hard增量恰为 αd。故支持 sup_w w·(αd)=αS；每个α>0仍违约，α=0与baseline完全相同，没有严格root改善。该结论只针对baseline加同一个违约候选，不否定多个真正可比较候选可能相互抵消的组合。

这里是完整策略的根抽签，不是参数线段、latent平均或局部行动CE平均。当前三seed及不同权重端点并不是本消费者可直接拼接的同epoch完整策略列；model_sha/完整scope/联合律不等会拒绝，不能借混合算法绕过真实producer、可比较性或原像素门。所有历史五门、固定ε、八槽和真实失败记录保持原含义，22个oracle未为本引理改变。
