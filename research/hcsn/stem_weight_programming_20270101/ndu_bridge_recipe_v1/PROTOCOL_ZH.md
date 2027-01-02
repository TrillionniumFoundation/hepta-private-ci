# NDU 原生构建配方修复合同

## 实际首错与范围

固定基线为 `0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171`。原正常 PR 作业 run 53258592674 / job 164932149682 / attempt 1 在 hia/build.py 的分配器合同处退出 2；Rust 协议测试未启动。79,852 字节原始作业日志的 Git 对象为 `fc6b61be661f253b55ef1a03c52499b3fb0c4714`。本候选不修改该失败，也不手动重跑原作业。

NDU 的 Cargo 功能闭包不包含 Gaussian，但当前 build.py 没有模块切片参数：它实际构建锁中的全部 192 个模块和两个平台组件。因此，全局锁选择的 `libc-calloc-free-v1` 确实适用于本次完整构建，原分配器拒绝不能删除。只删锁中模块或伪造切片报告也不成立。

## 唯一生产改动

只修改 `.github/workflows/hia-ndu-bridge.yml` 的构建和验收配方。采用现有构建器支持的 `native-selfhost` 路径，保留实际 B1/B2/B3 重建，使用明确记录的 GNU 归档、符号改名和共享链接后处理。移除不兼容的五项选择参数及对应的冷 CLI 准备步骤；不再声称此模式运行了源 CLI、HIA 归档器、命名器或共享链接器。

完整构建后直接复用既有 `hia/tests/test_network_host_abi.py::native_inputs` 的 `current-locked` 验收。该入口逐项绑定当前锁、三代实际编译器、全部 192 模块的源、编译输入、对象、库、归档及原有链接回执；其既有 Gaussian 分支核对三个 helper、七节 ELF、精确分配器导入、重定位、分配域及独立 owned 回执。没有新增平行验收器。

新 custody 回执保留该入口实际读取的全部输入摘要，并在返回后再次检查这些字节一致。显式要求三项后处理标识等于现有 GNU 后端，只有验收成功后才向后续 Cargo 导出原生库目录。失败仍写出部分 custody 记录和完整构建日志。

随后调用原有 `hia/tests/test_current_build_admission.py`，对本次真实产物执行既有正控制及损坏拒绝控制。此入口复制产物作控制，不修改原产物。没有减少原始 Rust 协议测试、功能闭包检查、可执行文件身份核验或真实 typed transport 请求。

## 保留的边界

- PR/push 触发规则、权限、编译器精确锁、Rust 版本、超时、required 规则均不变。
- hia/build.py、toolchain.json、allocator helper、Cargo 验收器、原始 reader 和控制测试源码均不变。
- 源与产物清单、实际 Rust 测试日志、typed transport 结果、always 上传以及工作树检查保留。
- 两个平台组件仍由原构建器生产并保留完整产物；本改动不新增它们的独立行为资格。
- 库存绑定和分配器检查不是通用模型或业务能力证明，完整原生交付资格仍为 false。

## 待执行门

本地只做 YAML 解析、内嵌 Python 语法解析及两段 shell 的语法检查；没有执行新原生构建、Rust 协议或设备任务。下一次正常 PR 事件必须实际运行新配方、原控制和原 Rust/transport 门，才可判断首错之后是否还有阻塞。不得把源相同、语法通过或旧面板成功当成本候选已运行。
