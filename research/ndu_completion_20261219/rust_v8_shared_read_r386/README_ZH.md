# Rust/V8 只读前置验证与恢复失败的完整记录

冻结构建对象为 6b7376de271895a1e7273f4d6a1ad7b6f987e932。本记录不覆盖后来研究分支新增的源码修复。

## 已完成：共享源码的只读资格验证

固定资格请求 ndu-patch-cancellation-6b737-282018-r384-home-v8-readonly-v2 实际 exit0，完整 stdout/stderr 与源记录均已保存。6 个明确列出的 registry 文件允许按原 inode/link 身份读取；12 个私有前后快照都是新建的单链接文件。默认单链接读取规则保持。

完整 82 成员 ACTUAL 包 2,126,811 字节，独立主审读取全部成员后核对精确纳秒身份、12 个快照、3 个只读查询和完整 478,518 字节 feature stdout。两行 V8 v150.4.0 的特性均包含 default、use_custom_libcxx、pointer compression 与 sandbox。原 486 字节 imbl 警告保留；没有 cargo update 或共享源码写入。该验证是采样前后身份检查，不提供外部写者隔离保证。

## 实际失败：磁盘空间门

随后固定 restore 请求 ndu-patch-cancellation-6b737-282018-r384-home-v8-restore-v1 已执行一次，job 1a2d0e307b0-5600-464，exit1。实际可用 9263063040 字节，低于冻结的 17179869184 字节门槛。在创建目录或读取归档前即停止：归档读 0、写入 0、created_files 为空，没有远端 RESULT 文件。保留完整 59 字节 stderr 与 644 字节 stdout。

ROOT_RESTORE_SOURCE_ADMISSION.original.json 中的 READY 是执行前历史记录；实际终态以 ROOT_RESTORE_FAILURE_JOIN.json 和 RESTORE_FAILED_FULL.original.json 为准。没有重放失败请求，也没有下调空间门。

## 文件

SOURCE_CHECKPOINT_FULL.original.json 和 READONLY_ACTUAL_FULL.original.json 以原文本封装保留完整 48 成员源码/契约包和 82 成员只读实际包；原字节摘要在封装中。RESTORE_FAILED_FULL.original.json 完整保留 10 个失败证据成员。ROOT_READONLY_ACTUAL_JOIN.json 记录主审资格接合。

后续仍需在满足磁盘与依赖条件的位置恢复匹配 V8 pair，执行构建以及规定顺序的 Rust 检查。当前没有本链构建、测试、fix 或 fmt 成功记录。所在机器的本任务候选目录已开展只读空间调查；迁移位置和最新资源可用性继续核实。
