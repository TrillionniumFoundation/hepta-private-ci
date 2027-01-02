# Gaussian 原 owner 43 源：实际资格与保存件复核

本报告对应固定基线 680b6f780c9f2d2f9d8b8817a6c809cb2caf8abf 上的单次 GitHub R1 资格。原 CI 已成功；独立保存件读者 R3 实际 exit 0，6,128 项检查，19.647 秒。复核未运行候选、编译器、Rust 测试或原生函数。43 份受测末态源码共 842,739 字节，26 个完整原父像和17个新增路径由同目录 source index 固定。生产晋升另由根端按现行父像逐字核对。

## 原实际执行

19 条实际命令均 exit 0：五项工具版本、初次格式化、Bazel lock 更新及检查、正式 HIA 构建、离线 metadata、scoped fix、最终格式化及检查、scoped Clippy、四项注册测试、同源 worker 构建、故障夹具构建、完整测试列表和选定测试。每条原 intent、argv、限时、完整 stdout/stderr 摘要和 receipt 相符；末尾两次观察均保留同一个 zombie leader，随后 reap，原进程组关闭。此观察不证明任意逃逸后代均被隔离。

原 JUnit 有28项 PASS：worker-host 9项、Neuron 19项，无失败或跳过。完整库列表792项，其中本门选定28、表达式排除762、原 ignored 2。完整列表不等于792项执行。四项 Python 注册测试另计，不能把测试项数当作所有原生调用次数。

正式构建实际一次，193个模块和2个平台组件。B1、B2、B3均正常返回，输出机器码各627,843字节，SHA256均为 515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a。后续修正没有改变 HIA 输入，所以使用同一次构建的完整身份；协议中的条件 build_hia_final 没有执行，不称“两次正式构建”。

最终私有 worker 为478,051,136字节，SHA256 b22db19fef45a630127c58e0c161e1e80bc376b0d2a95ae87689882447aa04d3，满足原512MiB产品门。calloc故障SO为15,704字节，SHA256 f7049ba2d96a71822b6a76a12022bde9c2a4a9afd6ff92f9c57536bff6f3e322。产品5秒墙钟、2秒清理门和原断言保持。

## 末态与原件

初次 fmt 改18份源码；Bazel lock无变化；scoped fix仅把 worker cfg(test) 的嵌套条件改为等价 let-chain，最终 fmt只调整该处布局。四阶段完整43文件、所有差异、26父像、全量56,493行 source metadata均重新核对。12份实际 source 守卫与阶段对应；5份 compiler 守卫均对应3,546文件的固定编译器清单。基线行比较与原 CI 当时逐文件读取整个 checkout 的守卫分开表述；本读者没有重新下载未归档的整个基线。

原外层176成员全部CRC通过；内层产品归档2,371成员中2,370 payload逐字SHA/CRC通过，包括原worker、故障SO、两Gaussian静态库与三代编译器产物。测试ELF只保存身份及列表，没有完整测试ELF字节，不能宣称从此归档可完整恢复它们。

原outer exit0、cgroup已关闭且观测为空。CPUUsageNSec和MemoryPeak原值为“not set”，故保持未知；/proc stat读取字节及日志大小不是RSS。独立读者原件前后hash不变。

## 限定范围和保留项

本门覆盖typed forecast、原journal完整状态/单writer/witness、正常Observe→冷reopen，以及原worker取消、绝对D和完整normal-return保管。它不赋予新的模型选择/风险成本采用许可，不证明自然OOM恢复、任意进程组逃逸隔离或所有费用均已量化。

后继tag9故障终态49源仍是另一候选，未借本门获得资格。原调用已取消或超时不能单独证明原进程实际终止，未知CPU/RSS不能写0。

两次只读读者失败原件保留：R1误把初始 SOURCE_EXPECTED 文件当最终阶段；R2误把条件 build_hia_final 当必执行命令。R3依原控制源码分别验证初始快照、四阶段末态和同次正式产物复用后通过。这是读者的修正，不是原CI或候选重跑。
