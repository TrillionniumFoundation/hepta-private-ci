# 有限参数控制：独立云运输协议

固定科学 worker 为 65,661 bytes，SHA256 `2b484ee60e956f053ffcb3a5209fa4324696f572ba967f2903bcf5db2f2d3cdb`。它包含 root 已冻结的有限 CTMC 源码、固定输入、协议与原来源清单，没有本地结果。全部 6 个 payload 已与共享仓库逐字节核对。

薄外层 `finite_control_package_task.py` 只把上述原字节写入独立 `finite_control/` cwd 后调用一次。科学 worker 的超时仍为 120 秒，外层对子进程给 150 秒，provider wall 为 240 秒；不改阈值、科学源、输入或结果字段。外层声明 3 个非空 provider 产物：`finite_control_package.zip`、`finite_control_package_manifest.json`、`finite_control_summary.json`。ZIP 保存原 6 产物（包括可能为空的原日志）、展开科学源、内外层 worker 与原捕获日志，逐项记录 SHA 和 bytes。

额外只读记录 `rustc` 与 `cargo` 的 PATH 查找和文件 metadata。没有执行这些命令，也不把 PATH 存在当作已验证可用 toolchain；不调用 rustup、不安装依赖或改环境。

此任务与被 Kaggle `datasets.get` 拒绝的原生二进制私有运输请求互相独立。它使用完整无附件代码，不引用该数据集、二进制或私有输入，不换身份恢复那项被拒任务。优先选择新鲜 official evaluate 判为 ready 的 Colab CPU，计划后保持原 source/request/account，不重派未知科学执行。

本地仅进行 AST 与内嵌字节核验，没有重新执行科学 worker。云结果回收后，按原 source/protocol/hash 校验，并对比 `results.first.json`：仅排除顶层 execution 与每 case elapsed_seconds，其余科学字段全部比较。计算终态、完整收集与资源释放分别记录。
