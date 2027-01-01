# Drift ledger V1：固定资格协议

状态 SOURCE_ONLY。当前没有AST、formatter、编译、测试、采样、候选或模型运行。
本包没有第二套runner，不使用既有回执给新模块执行权。ROOT独审后由Runtime单一绑定实际命令。

## 1. 固定源与依赖

新增一个334行Rust生产模块及一个262行测试模块。
四个旧运行/测试文件逐字保留：research_count_confidence.rs及其_tests.rs、research_time_uniform_confidence.rs及其_tests.rs。
新exports只追加模块与public项，不覆盖实际lib.rs或并发工作。
没有调用旧fixed-n半径；用旧budget helper固定新账本预算，用time-uniform核计算查询统计量。

## 2. 固定十二项

只允许research_drift_ledger::tests::前缀下的12个固定测试，单测试线程、零重试。
具体just/cargo/nextest命令须依据真实crate版本冻结；不将前缀误写成单个完整test的--exact。
不得运行unfiltered整个crate来顺带重复旧测试或其他UNKNOWN实验。

正常三个主入口共55次：new19、advance21、radius15；32返回、23类型化拒绝。
预算helper13次(11 true、1 false、1 FailureBits)，time-uniform核12次，预定搜索89步。
getter、test辅助函数、clone及assertion不混算为数学主入口；实际host费用另记。
前面断言失败会导致后续调用未到达，不能把预注册总数当已执行结果。

private seed只为数值不变量、整数帽和版本边界，不是restore接口。
生产创建只能全零；计数只能通过旧版本的一条观测更新。该资格不采集真实观测。
全部手锚预先写定，不按结果换n/k/s、把未知漂移改0、挑更便宜案例或追加调用。

## 3. 检查与失败

确切类型、返回值和首拒路径写在冻结Rust测试中，不能把任意panic/超时当typed拒绝通过。
原stdout/stderr、实际12个test名和进程终态全部原字节保留。
结果work是已返回路径的helper计数和静态整数界，不是CPU/native/owner或持久化费用。
错误enum不携带虚构partial work；失败成本未知时保持未知。

正常12项全pass、零ignored、exit0、源码前后身份一致，仅构成本组件资格。
编译/运输/资源/容量/首错保留门由未来具体runner另冻结和独审，此处不声称已经接线。
旧半径结果、所有失败及UNKNOWN保持原件。

## 4. 资源与范围

1–64行，每行1–16结果、N≤10^9，共同s≤20；私有不变量避免正常API制造越界状态。
主入口粗整数操作界分别1152、1152、1536，55调用共≤69120，包含嵌套helper、不重复计费。
此界不含测试构造/断言、编译、内存或框架，不是整体成本测量或硬墙钟证明。
资源/文件白名单须在实际RUN另定；本模块没有文件输出、大整数、NN/native/HIA任务。

旧snapshot可被保留/分叉/克隆；epoch/revision只核本次身份，不认证全局防回滚。
新账本实例还需要预声明的共同失败预算，不能反复重启后择优。
真实采样/漂移/代理差距、NDU费用与完整策略误差均是外部前提，当前没有自然校准或训练改进结论。
