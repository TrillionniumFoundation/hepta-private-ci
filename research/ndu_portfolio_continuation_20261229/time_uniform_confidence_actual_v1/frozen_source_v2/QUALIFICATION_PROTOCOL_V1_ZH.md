# Time-uniform u64：固定边界资格协议

状态：SOURCE_ONLY，尚未编译、测试、运行数据或激活 provider。本文预声明下一次限定测试，不构成执行授权。Runtime 是唯一实际执行者，ROOT 独立审阅与具体 RUN 门在前。

## 1. 唯一源码目标

新增 production 模块 research_time_uniform_confidence.rs 和对应测试文件；LIBRARY_EXPORTS_V1.rs.fragment 只建议新增 mod/pub use。它不是已改好的 lib.rs，也不指定尚未核验的 Cargo 目标。

原 research_count_confidence.rs 与其原测试文件按 basis/fixed_n 原字节复用，不改现有类型、错误名、固定 n 函数或失败预算函数。执行前必须绑定真实 crate/lib.rs/Cargo.toml/Cargo.lock/toolchain 的原件和实际最小集成 diff；任何格式化派生须保存原稿及精确差分。

所有原数学稿和旧审阅作为历史依据保存。新的动态采样保证不能只引用旧 fixed-n 函数注释，也不能把新包叫作旧包的重新执行。

## 2. 固定调用与过滤范围

只运行本包八个测试，过滤前缀为 research_time_uniform_confidence::tests::，并用单测试线程。不能使用 --exact 把这个前缀误当完整测试名；最终命令须由 Runtime 依据真实 crate 冻结。

正常8项全部通过时：23次新半径调用、4次原预算调用，合计27；不调用旧 fixed-n 半径，不运行旧六个 fixed-n 测试。旧测试代码可能随 lib test 二进制编译，但不得把“编译”计作它们已运行。

固定新半径结果为16次合法返回与7次拒绝，原预算为2次布尔返回与2次拒绝。正常搜索步数合计121。原stdout/stderr须保留八个实际测试名、通过/失败/忽略数量及进程终态；失败导致后续调用未到达时照实报告，不把源码期望数当实测计数，不重试获取好看的结果。

独立检查只用预先写定的整数锚和测试局部 u128 交叉乘积，不增加模型、浮点根、统计采样、原生 solver 或 HIA 调用。 测试输入是预声明的合成计数，不能作为真实观测或统计校准证据。

## 3. 资源与失败保留提案

具体 RUN 冻结前的固定资源提案：1 CPU，test-threads=1；编译加限定测试最多240秒，监督整树270秒，外层300秒；每进程 AS16GiB，owned aggregate memory2GiB。这些是请求与待证实际资源边界，不是已经观测的环境事实。若路线不能兑现，不执行并报告缺口，不静默放宽。

原stdout/stderr每件最多4MiB，公开回执/身份/资源记录每件最多1MiB；本次运输公开交付合计含manifest最多16MiB。具体文件名、完整 source/lock/toolchain 前后身份与自身计容须在真实运输源中冻结后再执行。此包不宣称已经实现监督、ECHILD 或归档器。

保留编译错误、panic、超时、信号、未知状态和部分日志。若超出输出上限，记录失败与已保存原件，不能截断后仍声称完整成功。单次实际 key、资源观察、ECHILD 后收取和任何清理错误的 primary/secondary 语义由后续受审运输门负责。

## 4. 成功标准与限制

需要原 source 身份一致、确定集成 diff、编译成功、正好8个指定测试通过且0 ignored、进程 exit0，以及后续运输自己的终止/容量/身份门。函数输出、源码操作界与测试通过分别报告；源码操作界157/3624不是实测 CPU/native/owner 费用。

这次不能证明真实计数独立或条件律稳定，不能证明潜状态标签、用户输入分布、encoder、critic 或自然目标已校准。也不把测试成功推广为改变采样版本后仍可合并旧数据的保证。

## 5. 当前作者活动

只有文本编写、人工推导、UTF-8/行数/SHA256 和 immutable blob 逐字核对。0 AST，0 rustfmt，0 cargo，0测试，0候选调用，0数值参考执行，0模型，0 Git ref 修改。完整源正文先缓存再封存；W 当前离线，不声称本地文件已写入或 after-hash。

