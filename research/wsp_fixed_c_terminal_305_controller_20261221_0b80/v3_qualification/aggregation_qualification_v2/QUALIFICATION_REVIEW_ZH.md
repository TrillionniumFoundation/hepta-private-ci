# v3 有界聚合纯合成资格协议说明

本事件只验证新 bounded_aggregate.py 与原字 aggregate.py 中 groups/summaries 两个函数。测试函数从固定源码 AST 原样抽取；不运行 aggregate.main，不构造正式云成功回执，不运行固定 C 科学内核，不读取任何真实 305 图、checkpoint、PMF 或结果。它不能替代实际305构造/审计资格，也不能解除旧 Tomas UNKNOWN。

固定输入包括规范/非法有理数字符串、4根的三值增益笛卡尔积、305行人工标量表。人工305行只用于覆盖全部/3个group/IID/OOD分组及价格分母；与真实305内容没有关系，全部名称使用 synthetic 前缀。没有随机数、生成世界、参数拟合、样本选择或重试。

独立数值参照使用 Python 标准 Fraction 的直接有限求和、除法与 min；对4个根的81个增益向量和 all_optimal 两种标志，共162次比较符号门与直接均值门。实际0/正/负根、空OOD、未审计、风险退化和保存gate不一致均覆盖。原所有根非退化前提保留。

分母膨胀案例用 d1=2^9000-1、d2=2^9001-1。这两分母互素，因为 gcd(2^m-1,2^n-1)=2^gcd(m,n)-1，9000与9001互素。1/d1+1/d2 的最简分母因此超16384 bit；只在独立、固定上界的合成参照中计算它以核对拒绝，生产 helper 必须报告 unsupported。另核固定顺序下先超帽、后相消不会触发换序重算。

CPU=50及wall=75软截止使用该模块的局部模拟时钟验证；不修改生产 source 或常数。操作次数字段设置在边界以验证不会继续增加获准操作；输出预算置零验证 str 前拒绝。所有模拟明确标注。正式资格进程自身仍执行真实10/11CPU、20wall、AS256MiB硬限，不以模拟时钟代替实际资源计量。

固定资源：一进程、单affinity、nice15、nofile64、core0、CPU soft/hard10/11秒、外部 GNU timeout KILL20秒、AS256MiB、单文件FSIZE1MiB。RESULT最多512KiB，START/END各最多64KiB；正式stdout/stderr完整保留，运行一次且失败不可重试同事件。源目录 execution_control 采用新目录排他创建，已有尝试则拒绝。

运行中 Python open边界只允许本资格的固定源码/协议、已加载stdlib源码和 RESULT/END 两个明确输出；网络和子进程派发均拒绝。该边界是固定源路径核验，不宣称OS级隔离。源模块只有有界聚合元数据逻辑，模型/DP/LP/云请求均为0。最终原始输出与实际耗时/RSS保留，不把合成通过写成305改善。

本文件、完整 runner、两个subject原字、launcher和硬限wrapper经源码审阅后才允许唯一执行。此前只允许文件写入、SHA身份核验、AST解析/compile，不能先跑测试再冻结。

## v2 新增独立通道拒绝覆盖

v1 协议 SHA38afce952ad6013d6c12133e3d88f8cdbfea1c1a9c7588ef8232bafc780f76c1 保留未执行。根据独立静审，v2 新增4例，分别针对 learned/e6、learned/r3、independent/e6、independent/r3：仅该通道的 IID 根增益全0，其他 split/law/baseline 通道严格正，每根保存root_gate仍合法为true。完整 strict gate 必须false；同时逐项核8个通道的positive_mean_proved标志只有目标IID通道false，并与独立直接Fraction均值参照一致。真实v3控制器和科学CODE完全不变，预算不扩大。

RESULT的CPU/wall与wrapper END指标都是各自最终JSON序列化、fsync和进程退出之前的快照，不冒称完整进程耗时。完整墙钟硬帽由实际执行的 GNU timeout --signal=KILL 20s 施加；只有真正启动并取得原终态后才可声称已应用这一外层。FSIZE1MiB只约束单文件，不能当作全部文件总帽或整体内存值。资格报告会保留外层原日志及这些计时边界。
